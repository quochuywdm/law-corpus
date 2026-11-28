"""New Jersey Statutes from the Legislature's daily download (pub.njleg.state.nj.us/statutes/STATUTES-TEXT.zip), read from the STATUTES.RTF inside it.

Each RTF paragraph has a style: \\s2 starts a title, \\s3 is a section headnote ("46:8-21.1 Return of deposit; ..."), and the section body follows with \\line breaks.
The source note that ends a section ("L.1971, c.223, s.3; amended ...") is left out. Reading the RTF styles follows Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import zipfile
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, title_case

ZIP = "https://pub.njleg.state.nj.us/statutes/STATUTES-TEXT.zip"
SOURCE = "https://pub.njleg.state.nj.us/statutes/ (New Jersey Legislature, Office of Legislative Services)"
# The Legislature has no page per section; this is the statutes viewer its own site links to.
VIEWER = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1?f=templates&fn=default.htm&vid=Publish:10.1048/Enu"
TOKEN = re.compile(r"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|([\r\n]+)|([^\\{}\r\n]+)", re.DOTALL)
STYLE = re.compile(r"\s*(?:\\plain)?\s*\\s(\d+)\b")
# "46:8-21.1 Return …", "1:1-1.  General …", "14:8-22(1). …", "C.52:16A-132 …", "App.A:3-1. …"
HEADNOTE = re.compile(r"^(?:C\.\s*)?(App\.\s?A|\d+[A-Za-z]?):(\d[0-9A-Za-z.\-]*?(?:\(\d+\))?)[.,]?(?:\s+(.*))?$")
MISTYPED = re.compile(r"^(\d+[A-Za-z]?)-(\d+[A-Za-z]?-[0-9A-Za-z.]+)\s+(.*)$")
TITLE_HEAD = re.compile(r"^(?:TITLE\s+(\S+)|APPENDIX\s+(A))\s+(.*)$")
NJ_HISTORY = re.compile(r"^\(?(L\.\s?\d{4}|amended\b|Repealed by|Deleted by|Source:)", re.IGNORECASE)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "STATUTES-TEXT.zip"
    if not target.exists():
        get(ZIP, target, delay=1.0)


def rtf_text(chunk):
    """Plain text of one RTF paragraph: \\line and \\par become line breaks, raw line ends are only wrapping."""
    out, depth, hidden = [], 0, 0
    for match in TOKEN.finditer(chunk):
        word, number, hexa, symbol, brace, wrap, plain = match.groups()
        if brace == "{":
            depth += 1
            if not hidden and chunk.startswith("{\\*", match.start()):
                hidden = depth
        elif brace == "}":
            if hidden == depth:
                hidden = 0
            depth -= 1
        elif hidden or wrap:
            continue
        elif word:
            if word in ("line", "par"):
                out.append("\n")
            elif word == "tab":
                out.append(" ")
            elif word == "u" and number:
                code = int(number)
                out.append(chr(code + 65536 if code < 0 else code))
        elif hexa:
            out.append(bytes([int(hexa, 16)]).decode("cp1252", errors="replace"))
        elif symbol in ("{", "}", "\\"):
            out.append(symbol)
        elif plain:
            out.append(plain)
    return "".join(out)


def one_line(value):
    return " ".join(value.split())


def finish(sid, heading, lines):
    """The section's lines, without the repeated number at the start and the source note at the end."""
    lines = list(lines)
    if lines and lines[0].startswith(sid):
        rest = lines[0][len(sid):].lstrip(". ")
        if not rest or rest.rstrip(".").lower() == heading.rstrip(".").lower():
            lines.pop(0)
        else:
            lines[0] = rest
    while lines and NJ_HISTORY.match(lines[-1]):
        lines.pop()
    return lines


def sections(rtf):
    """Yields (title name, sid, heading, lines) in the order of the file."""
    title, title_name, head, body = "", "", None, []

    def start(match):
        number = match.group(1).replace(" ", "")
        return (title_name if number == title else "", f"{number}:{match.group(2)}", (match.group(3) or "").strip())

    for chunk in rtf.split("\\pard"):
        style = STYLE.match(chunk)
        style = int(style.group(1)) if style else 0
        if style == 4:
            # "Heading 2" holds a missed headnote now and then, but more often a body paragraph that starts with its own number.
            match = HEADNOTE.match(one_line(rtf_text(chunk)))
            if match and match.group(3) and (not head or start(match)[1] != head[1]):
                if head:
                    yield head + (finish(head[1], head[2], body),)
                head, body = start(match), []
                continue
        if style not in (2, 3):
            if not head:
                continue
            for line in (one_line(x) for x in rtf_text(chunk).split("\n")):
                match = HEADNOTE.match(line) if body and NJ_HISTORY.match(body[-1]) else None
                # Some headnotes lack the headnote style; one right after a source note starts a new section.
                if match and match.group(3):
                    yield head + (finish(head[1], head[2], body),)
                    head, body = start(match), []
                elif line:
                    body.append(line)
            continue
        line = one_line(rtf_text(chunk))
        if style == 2:
            match = TITLE_HEAD.match(line)
            if match:
                title, title_name = match.group(1) or "App.A", title_case(match.group(3))
            continue
        match = HEADNOTE.match(line) or MISTYPED.match(line)
        if not match:
            # A few body paragraphs carry the headnote style by mistake; an upper-case line is an editor's note.
            if head and line and not line.isupper():
                body.append(line)
            continue
        if head:
            yield head + (finish(head[1], head[2], body),)
        head, body = start(match), []
    if head:
        yield head + (finish(head[1], head[2], body),)


def read_rtf(source):
    for archive in sorted(Path(source).glob("*.zip")):
        with zipfile.ZipFile(archive) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".rtf")]
            print(f"{archive.name}: {z.namelist()}")
            if names:
                return z.read(names[0]).decode("cp1252", errors="replace")
    raise SystemExit(f"no zip with an .rtf file in {source}")


def build(source, out):
    corpus = Corpus(out, "us-nj", "New Jersey law", SOURCE)
    chapters, names = {}, {}
    for title_name, sid, heading, lines in sections(read_rtf(source)):
        if not lines or heading.startswith("Repealed"):
            continue
        number, rest = sid.split(":", 1)
        names.setdefault(number, title_name)
        chapter = rest.split("-", 1)[0]
        section = Section(sid, heading.rstrip("."), lines, f"N.J. Stat. Ann. § {sid}", VIEWER)
        chapters.setdefault((number, chapter), []).append(section)
    for (number, chapter), items in chapters.items():
        folder = "appendix-a" if number == "App.A" else f"title{number}"
        part = "Appendix A" if number == "App.A" else f"Title {number}"
        doc_title = f"New Jersey Statutes {part}" + (f" ({names[number]})" if names[number] else "") + f", Chapter {chapter}"
        meta = {"title": doc_title, "title_number": number, "chapter": chapter, "source": ZIP}
        corpus.add(f"{folder}/ch-{chapter}", doc_title, meta, items, label=f"{number}:{chapter}", extent="New Jersey")
    return corpus.finish({"attribution": "New Jersey Statutes, from the New Jersey Legislature's statutes download (pub.njleg.state.nj.us)."})


SAMPLES = [
    ("N.J. Stat. Ann. § 46:8-21.1", "Within 30 days after the termination of the tenant's lease"),
    ("N.J. Stat. Ann. § 2C:11-3", "purposely causes death or serious bodily injury resulting in death"),
]
# A test build of the 6 November 2026 file gave 56,304 sections; this floor is about 70% of that.
MIN_SECTIONS = 39000
