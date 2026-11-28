"""Iowa Code from the Legislature's chapter pages (legis.iowa.gov/docs/code/<year>/<chapter>.html).

The chapter list comes from the sixteen title pages. In a chapter page each section is a div.x-codeSection: the x-heading holds the number and headnote, the body follows, and the x-history after it is editorial and left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text

TITLES = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI"]
TITLE_PAGE = "https://www.legis.iowa.gov/law/iowaCode/chapters?title={title}"
CHAPTER_PAGE = "https://www.legis.iowa.gov/docs/code/{year}/{chapter}.html"
SOURCE = "https://www.legis.iowa.gov/law/iowaCode (Iowa Legislature)"
CHAPTER_LINK = re.compile(r"/docs/code/(\d{4})/([0-9A-Z]+)\.pdf")
SECTION_START = '<div class=" x-codeSection-'
HEADNOTE = re.compile(r'<div class=" x-headnote-[^"]*"[^>]*>(.*?)</div>', re.DOTALL)
HEADING = re.compile(r'<div class=" x-heading-[^"]*"[^>]*>(.*?)<div class=" x-headnote', re.DOTALL)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    seen = []
    for title in TITLES:
        page = get(TITLE_PAGE.format(title=title), delay=1).decode("utf-8", errors="replace")
        for year, chapter in CHAPTER_LINK.findall(page):
            if (year, chapter) not in seen:
                seen.append((year, chapter))
    for year, chapter in seen:
        target = dest / f"{chapter}.html"
        if not target.exists():
            target.write_bytes(get(CHAPTER_PAGE.format(year=year, chapter=chapter), delay=1))
    (dest / "year").write_text(seen[0][0] if seen else "")


def section_from(chunk, year, chapter):
    chunk = chunk.split('<div class=" x-history-', 1)[0]
    heading = HEADING.search(chunk)
    note = HEADNOTE.search(chunk)
    if not heading:
        return None
    sid = text(heading.group(1).replace("&nbsp;", " "))
    if not re.match(r"^\d", sid):
        return None
    title = text(note.group(1).replace("&nbsp;", " ")).rstrip(".") if note else ""
    body_html = chunk[note.end():] if note else ""
    # x-new-line divs are printed line breaks inside a sentence, not new paragraphs.
    body_html = re.sub(r'<div class=" x-new-line[^"]*"\s*>\s*</div>', " ", body_html)
    lines = []
    # The page wraps long lines in its own source, so whitespace is joined before each <div> starts a line.
    body_html = re.sub(r"\s+", " ", body_html)
    for piece in body_html.replace("<div", "\n<div").split("\n"):
        line = text(piece.replace("&nbsp;", " "))
        if line:
            lines.append(line)
    url = f"https://www.legis.iowa.gov/docs/code/{year}/{sid}.pdf"
    return Section(sid, title, lines, f"Iowa Code § {sid}", url)


def build(source, out):
    corpus = Corpus(out, "us-ia", "Iowa law", SOURCE)
    year = (Path(source) / "year").read_text().strip() if (Path(source) / "year").exists() else ""
    for path in sorted(Path(source).glob("*.html"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.stem)]):
        chapter = path.stem
        page = path.read_text(encoding="utf-8", errors="replace")
        name = re.search(r'x-codeChapter[^>]*>.*?x-headnote[^>]*>(.*?)</div>', page, re.DOTALL)
        doc_title = f"Iowa Code chapter {chapter}" + (f". {text(name.group(1).replace('&nbsp;', ' ')).title()}" if name else "")
        items = []
        for chunk in page.split(SECTION_START)[1:]:
            section = section_from(chunk, year, chapter)
            if section:
                items.append(section)
        if not items:
            continue
        meta = {"title": doc_title, "chapter": chapter, "source": CHAPTER_PAGE.format(year=year, chapter=chapter)}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Iowa")
    return corpus.finish({"attribution": "Iowa Code, from the Iowa Legislature (legis.iowa.gov)."})


SAMPLES = [
    ("Iowa Code § 598.5", "petition for dissolution of marriage"),
    ("Iowa Code § 562A.12", "rental deposit"),
]
MIN_SECTIONS = 15000
