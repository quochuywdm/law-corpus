"""Maine Revised Statutes from the Revisor of Statutes' chapter Word files (legislature.maine.gov/statutes/14/title14ch710-B.docx).

The State of Maine claims copyright in its codified statutes but lets anyone republish them with its disclaimer, which goes into the attribution below.
In a chapter file each section starts with a "§6041.  Catchline" paragraph; bracketed amendment notes ("[PL 2007, c. 57, §1 (AMD).]") and the SECTION HISTORY block are editorial and left out.
"""
import html
import re
import zipfile
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, title_case

SITE = "https://legislature.maine.gov/statutes/"
SOURCE = "https://legislature.maine.gov/statutes (Maine Office of the Revisor of Statutes)"
TITLE_LINK = re.compile(r'href="([0-9]+(?:-[A-Z])?)/title\1ch0sec0\.html"')
CHAPTER_LINK = re.compile(r'href="\./title([0-9]+(?:-[A-Z])?)ch([0-9]+(?:-[A-Z])?)sec0\.html"')
PARAGRAPH = re.compile(r"<w:p[ >].*?</w:p>", re.DOTALL)
RUN_TEXT = re.compile(r"<w:t[^>]*>([^<]*)</w:t>")
HEADER = re.compile(r"^§\s*([0-9]+(?:-[A-Z]+)?(?:\.[0-9]+)?)\.\s+(.*)$")
NOTE = re.compile(r"\s*\[(?:PL|RR|IB|P&SL|PL\d|RR\d)[^\]]*\]")
GROUP = re.compile(r"^(SUBCHAPTER|ARTICLE|PART)\s+\S+$")
GONE = re.compile(r"^\(?(REPEALED|REALLOCATED|RENUMBERED|TRANSFERRED|Repealed|Reallocated)", re.IGNORECASE)
DISCLAIMER = "All copyrights and other rights to statutory text are reserved by the State of Maine."


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch_one(dest, title, chapter):
    target = dest / f"title{title}-ch{chapter}.docx"
    if target.exists():
        return
    try:
        get(f"{SITE}{title}/title{title}ch{chapter}.docx", target, delay=1.0)
    except Exception as error:
        print(f"{title} ch {chapter}: {error}")
        return
    if not zipfile.is_zipfile(target):
        target.unlink()


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    home = get(SITE + "homepage.html", delay=1).decode("utf-8", errors="replace")
    pairs = []
    for title in dict.fromkeys(TITLE_LINK.findall(home)):
        page = get(f"{SITE}{title}/title{title}ch0sec0.html", delay=1).decode("utf-8", errors="replace")
        for t, chapter in CHAPTER_LINK.findall(page):
            if t == title and chapter != "0" and (title, chapter) not in pairs:
                pairs.append((title, chapter))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda pair: fetch_one(dest, *pair), pairs))


def paragraphs(docx_path):
    with zipfile.ZipFile(docx_path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    for raw in PARAGRAPH.findall(xml):
        # The files use non-breaking hyphens ("17‑A"); plain ones match what people and Claude type.
        line = re.sub(r"\s+", " ", html.unescape("".join(RUN_TEXT.findall(raw)))).replace("\u2011", "-").strip()
        if line:
            yield line


def chapter_items(lines, title):
    items, current, heading, skip = [], None, [], False
    pending_group = None
    for line in lines:
        if line.startswith("The State of Maine claims a copyright"):
            break
        if line == "SECTION HISTORY":
            skip = True
            continue
        match = HEADER.match(line)
        if match:
            skip = False
            current = {"sid": match.group(1), "title": match.group(2).rstrip("."), "lines": []}
            items.append(current)
            continue
        if skip:
            continue
        if current is None:
            heading.append(line)
            continue
        if GROUP.match(line):
            pending_group = line.title()
            continue
        if pending_group:
            items.append(Group(f"{pending_group}. {title_case(line)}"))
            pending_group, current = None, {"sid": None, "lines": []}
            continue
        text = NOTE.sub("", line).strip()
        if text and current.get("sid"):
            current["lines"].append(text)
    out = []
    for item in items:
        if isinstance(item, Group):
            out.append(item)
            continue
        if not item.get("sid"):
            continue
        if not item["lines"] and GONE.match(item["title"]):
            continue
        sid = item["sid"]
        out.append(Section(sid, item["title"], item["lines"], f"Me. Rev. Stat. tit. {title}, § {sid}", f"{SITE}{title}/title{title}sec{sid}.html"))
    while out and isinstance(out[-1], Group):
        out.pop()
    name = title_case(heading[1]) if len(heading) > 1 and heading[0].upper().startswith("CHAPTER") else ""
    return name, out


def build(source, out):
    corpus = Corpus(out, "us-me", "Maine law", SOURCE)
    for path in sorted(Path(source).glob("title*.docx"), key=lambda p: natural(p.stem)):
        match = re.match(r"title(.+)-ch(.+)$", path.stem)
        if not match:
            continue
        title, chapter = match.groups()
        try:
            name, items = chapter_items(paragraphs(path), title)
        except (zipfile.BadZipFile, KeyError):
            continue
        if not any(isinstance(item, Section) for item in items):
            continue
        doc_title = f"Maine Revised Statutes Title {title}, Chapter {chapter}" + (f". {name}" if name else "")
        meta = {"title": doc_title, "title_number": title, "chapter": chapter, "source": f"{SITE}{title}/title{title}ch{chapter}sec0.html"}
        corpus.add(f"title{title}/ch-{chapter}", doc_title, meta, items, label=f"Title {title} chapter {chapter}", extent="Maine")
    return corpus.finish({"attribution": f"Maine Revised Statutes, from the Maine Office of the Revisor of Statutes. {DISCLAIMER} The text has not been officially certified by the Secretary of State; refer to the Maine Revised Statutes Annotated and supplements for certified text."})


SAMPLES = [
    ("Me. Rev. Stat. tit. 14, § 6041", "multiple dwelling unit"),
]
MIN_SECTIONS = 15000
