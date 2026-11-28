"""North Carolina General Statutes from the General Assembly's chapter pages (ncleg.gov/EnactedLegislation/Statutes/HTML/ByChapter/Chapter_<N>.html).

A chapter page is a flat run of <p> tags: centred "Article 6." and "Tenant Security Deposit Act." lines, a bold "§ 42-50. Deposits from the tenant." line, then the text paragraphs.
The history is a parenthesis at the end of a section's last paragraph ("(1977, c. 914, s. 1.)"), so it is cut off; robots.txt asks for 2 seconds between requests.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text

SITE = "https://www.ncleg.gov"
SOURCE = "https://www.ncleg.gov/Laws/GeneralStatutes (North Carolina General Assembly)"
TOC = SITE + "/Laws/GeneralStatutesTOC"
CHAPTER_LINK = re.compile(r"ByChapter/Chapter_([0-9A-Za-z]+)\.html")
STYLE = re.compile(r"\.([A-Za-z][\w-]*)\s*\{([^}]*)\}")
TOKEN = re.compile(r"<(p|h[1-6])\b([^>]*)>(.*?)</\1>", re.DOTALL | re.IGNORECASE)
CLASS = re.compile(r'class="([^"]+)"')
# "§ 42-36.1A. Judgments…", "§ 42-37: Repealed by…", "§§ 42-47 through 42-49: Reserved…"; the number ends where a period or colon meets a space.
HEAD = re.compile(r"^§§?\s*(\d+[A-Z]*-[0-9A-Za-z.\-]*?[0-9A-Za-z])(?:\s+(?:through|to|and)\s+\S+?)?\s*[.:](?:\s+|$)(.*)$")
LABEL = re.compile(r"^(Article|Part|Subpart|Subchapter|Division)\s+[0-9A-Za-z.\-]+\.?$", re.IGNORECASE)
LABEL_WITH_NAME = re.compile(r"^(Article|Part|Subpart|Subchapter|Division)\s+[0-9A-Za-z.\-]+\.\s+\S", re.IGNORECASE)
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Recodified|Transferred|Renumbered|Omitted)", re.IGNORECASE)
# A history parenthesis starts with a year, an old code ("Code,", "C.S.", "Rev.") or an English act ("4 Anne,") and cites chapters or sessions.
HISTORY_START = re.compile(r"(\d{4}\b|\d+ [A-Z][a-z]+\.?,? |Code,|C\.\s?S\.|Rev\.,|R\.\s?C\.|P\.\s?R\.|Pub\. Loc\.|Ex\. Sess)")
HISTORY_CITES = re.compile(r"\b(c|cc|s|ss)\.\s|\d{4}-\d+")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = get(TOC, delay=2).decode("utf-8", errors="replace")
    chapters = list(dict.fromkeys(CHAPTER_LINK.findall(index)))
    print(f"North Carolina: {len(chapters)} chapters in the table of contents, first {chapters[:5]}")
    if not chapters:
        raise SystemExit(f"no chapter links found on {TOC}")
    for chapter in chapters:
        target = dest / f"Chapter_{chapter}.html"
        if target.exists():
            continue
        try:
            get(f"{SITE}/EnactedLegislation/Statutes/HTML/ByChapter/Chapter_{chapter}.html", target, delay=2)
        except Exception as error:
            print(f"chapter {chapter}: {error}")


def cut_history(line):
    """Drops the history parenthesis at the end of a section's last paragraph."""
    stripped = line.rstrip()
    if not stripped.endswith(")"):
        return line
    depth = 0
    for i in range(len(stripped) - 1, -1, -1):
        if stripped[i] == ")":
            depth += 1
        elif stripped[i] == "(":
            depth -= 1
            if depth == 0:
                inner = stripped[i + 1:]
                if HISTORY_START.match(inner) and HISTORY_CITES.search(inner):
                    return stripped[:i].rstrip()
                return line
    return line


def styles(page):
    """The page's generated class names that make text bold and that centre a paragraph."""
    bold, centre = set(), set()
    for name, rules in STYLE.findall(page.split("</style>", 1)[0]):
        rules = rules.replace(" ", "").lower()
        if "font-weight:bold" in rules:
            bold.add(name)
        if "text-align:center" in rules:
            centre.add(name)
    return bold, centre


def parse(page, chapter):
    """Returns (chapter name, items) for one chapter page."""
    bold, centre = styles(page)
    name_parts, items, current, label = [], [], None, None
    for tag, attrs, inner in TOKEN.findall(page.split("<body", 1)[-1]):
        line = text(inner)
        if not line:
            continue
        match = CLASS.search(attrs)
        span = CLASS.search(inner)
        centred = tag.lower().startswith("h") or bool(match and match.group(1) in centre)
        is_bold = bool(span and span.group(1) in bold) or "<b>" in inner.lower() or not bold
        head = HEAD.match(line) if line.startswith("§") and is_bold and not centred else None
        if label and not centred:
            items.append(Group(label))
            label = None
        if head:
            current = {"sid": head.group(1), "title": head.group(2).strip().rstrip("."), "lines": []}
            items.append(current)
        elif centred and label:
            items.append(Group(f"{label}. {line.rstrip('.')}"))
            label, current = None, None
        elif centred and LABEL.match(line):
            label, current = line.rstrip("."), None
        elif centred and LABEL_WITH_NAME.match(line):
            items.append(Group(line.rstrip(".")))
            current = None
        elif centred and not items:
            name_parts.append(line)
        elif current is not None:
            current["lines"].append(line)
    name = " ".join(name_parts[1:] if len(name_parts) > 1 else name_parts).rstrip(".")
    return name, to_items(items, chapter)


def to_items(raw, chapter):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = list(item["lines"])
        if lines:
            lines[-1] = cut_history(lines[-1])
        lines = [line for line in lines if line]
        # A repealed, expired or reserved number keeps only its heading, which is not law.
        if not lines and GONE.match(item["title"]):
            continue
        sid = item["sid"]
        url = f"{SITE}/EnactedLegislation/Statutes/HTML/BySection/Chapter_{chapter}/GS_{sid}.html"
        out.append(Section(sid, item["title"], lines, f"N.C. Gen. Stat. § {sid}", url))
    # Headings left with no section after them say nothing.
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-nc", "North Carolina law", SOURCE)
    for path in sorted(Path(source).glob("Chapter_*.html"), key=lambda p: natural(p.stem)):
        chapter = path.stem[len("Chapter_"):]
        name, items = parse(path.read_text(encoding="utf-8", errors="replace"), chapter)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"North Carolina General Statutes Chapter {chapter}" + (f" ({name})" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}/EnactedLegislation/Statutes/HTML/ByChapter/Chapter_{chapter}.html"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="North Carolina")
    return corpus.finish({"attribution": "North Carolina General Statutes, from the North Carolina General Assembly (ncleg.gov)."})


SAMPLES = [
    ("N.C. Gen. Stat. § 42-50", "shall be deposited in a trust account"),
    ("N.C. Gen. Stat. § 42-51", "Damage to the premises"),
]
# The table of contents lists 395 chapters; Vaquill-AI/open-us-law estimates 26,000-30,000 sections, and 70% of the low end is about 18,000.
MIN_SECTIONS = 18000
