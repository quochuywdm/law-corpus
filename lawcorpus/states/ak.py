"""Alaska Statutes from the Legislature's BASIS statutes pages (akleg.gov/basis/statutes.asp), one print page per chapter.

Chapters come from statutes.asp?media=js&type=TOC&title=34; a chapter's print page (media=print&secStart=34.03&secEnd=34.03.999) has <h7> article headings and each section as <b>Sec. 34.03.070. Security deposits and prepaid rent.</b> with its text split by <BR>, and no history notes.
robots.txt allows these pages but its Content-Signal says ai-train=no. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text

BASE = "https://www.akleg.gov/basis/statutes.asp"
SOURCE = "https://www.akleg.gov/basis/statutes.asp (Alaska Legislature, Legislative Affairs Agency)"
TITLE_LINK = re.compile(r"loadTOC\(\s*(\d+)\s*\)")
CHAPTER_LINK = re.compile(r'loadTOC\("(\d+\.\d+)"\);[^>]*>(.*?)</a>', re.DOTALL)
BOLD = re.compile(r"<b>(.*?)</b>", re.DOTALL | re.IGNORECASE)
SEC = re.compile(r"^Sec\.\s+(\d+\.\d+\.\d+[A-Za-z]?)\.\s*(?:-\s*\d+\.\d+\.\d+[A-Za-z]?\.\s*)?(.*)$")
BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
GONE = re.compile(r"\[(Repealed|Renumbered|Reserved|Expired|Transferred)\b", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def decode(data):
    """Pages come as Windows-1252, sometimes already re-encoded as UTF-8; both end up as plain Unicode."""
    try:
        page = data.decode("utf-8")
    except UnicodeDecodeError:
        page = data.decode("cp1252", errors="replace")
    return re.sub("[\x80-\x9f]", lambda m: bytes([ord(m.group())]).decode("cp1252", errors="replace"), page)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    try:
        titles = sorted(set(int(t) for t in TITLE_LINK.findall(decode(get(BASE, delay=1.0)))))
    except Exception as error:
        print(f"title list: {error}")
        titles = []
    titles = titles or list(range(1, 48))
    print(f"Alaska: {len(titles)} titles")
    for title in titles:
        toc = dest / f"toc-{title:02d}.html"
        if not toc.exists():
            try:
                toc.write_bytes(get(f"{BASE}?media=js&type=TOC&title={title:02d}", delay=1.0))
            except Exception as error:
                print(f"title {title}: {error}")
                continue
        chapters = list(dict.fromkeys(c for c, _ in CHAPTER_LINK.findall(decode(toc.read_bytes()))))
        print(f"title {title}: {len(chapters)} chapters, first {chapters[:3]}")
        for chapter in chapters:
            target = dest / f"print-{chapter}.html"
            if target.exists():
                continue
            try:
                page = get(f"{BASE}?media=print&secStart={chapter}&secEnd={chapter}.999", delay=1.0)
            except Exception as error:
                print(f"chapter {chapter}: {error}")
                continue
            if b'class="statute"' in page:
                target.write_bytes(page)
            else:
                print(f"chapter {chapter}: no statute text ({len(page)} bytes)")


def chapter_items(page):
    """Returns (chapter heading, items) for one print page."""
    body = page.split('class="statute"', 1)[-1]
    parts = BOLD.split(body)
    heading, items, current = "", [], None
    # parts alternates: text, bold, text, bold, …
    for index, part in enumerate(parts):
        if index % 2 == 0:
            if current is not None:
                current["raw"] += part
            continue
        if re.search(r"<h6>", part, re.IGNORECASE):
            heading = text(part).rstrip(".")
            current = None
            continue
        if re.search(r"<h7>", part, re.IGNORECASE):
            items.append(Group(text(part).rstrip(".")))
            current = None
            continue
        match = SEC.match(text(part))
        if match:
            current = {"sid": match.group(1), "title": match.group(2).strip(), "raw": ""}
            items.append(current)
        elif current is not None:
            # Bold words inside a section's text stay part of that text.
            current["raw"] += part
    sections = []
    for item in items:
        if isinstance(item, Group):
            sections.append(item)
            continue
        lines = [line for line in (text(chunk) for chunk in BREAK.split(item["raw"])) if line]
        if GONE.search(item["title"]) and all(GONE.match(line) or line.startswith("[") for line in lines):
            continue
        if not lines:
            continue
        sid = item["sid"]
        sections.append(Section(sid, item["title"].rstrip("."), lines, f"Alaska Stat. § {sid}", f"{BASE}#{sid}"))
    while sections and isinstance(sections[-1], Group):
        sections.pop()
    # An article heading followed straight by another heading has no sections of its own.
    sections = [s for i, s in enumerate(sections) if not (isinstance(s, Group) and isinstance(sections[i + 1], Group))]
    return heading, sections


def build(source, out):
    source = Path(source)
    corpus = Corpus(out, "us-ak", "Alaska law", SOURCE)
    title_names = {}
    for toc in source.glob("toc-*.html"):
        first = re.search(r">(Title \d+\..*?)<", decode(toc.read_bytes()))
        if first:
            title_names[int(toc.stem[4:])] = text(first.group(1)).rstrip(".")
    for path in sorted(source.glob("print-*.html"), key=lambda p: natural(p.stem)):
        chapter = path.stem[len("print-"):]
        heading, items = chapter_items(decode(path.read_bytes()))
        if not any(isinstance(i, Section) for i in items):
            continue
        title = int(chapter.split(".")[0])
        name = re.sub(r"^Chapter\s+\d+\.\s*", "", heading)
        doc_title = f"Alaska Statutes Chapter {chapter}" + (f". {name}" if name else "")
        if title in title_names:
            doc_title += f" ({title_names[title]})"
        meta = {"title": doc_title, "chapter": chapter, "source": f"{BASE}?media=print&secStart={chapter}&secEnd={chapter}.999"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Alaska")
    return corpus.finish({"attribution": "Alaska Statutes, from the Alaska Legislature (akleg.gov)."})


SAMPLES = [
    ("Alaska Stat. § 34.03.070", "in excess of two months' periodic rent"),
]
# Vaquill counted 17,935 Alaska sections; 12,500 is about 70% of that.
MIN_SECTIONS = 12500
