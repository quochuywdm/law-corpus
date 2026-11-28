"""Florida Statutes from the Legislature's "Entire Chapter" pages (leg.state.fl.us), one request per chapter.

Each section is a div.Section with SectionNumber, CatchlineText and SectionBody; the History and Note divs after it are editorial and left out.
Chapters that do not exist answer a page with no sections and are skipped.
"""
import html
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL="
SOURCE = "https://www.leg.state.fl.us/statutes (Florida Statutes, Florida Legislature)"
LAST_CHAPTER = 1013
MARKERS = re.compile(r'<div class="Section">|<div class="PartNumber">|<div class="ChapterTitle">', re.IGNORECASE)
LEVEL_START = re.compile(r'(<(?:span|div) class="(?:Subsection|Paragraph|SubParagraph|SubSubParagraph)">)', re.IGNORECASE)
EDITORIAL = re.compile(r'<div class="(?:History|Note)">.*?</div>', re.DOTALL | re.IGNORECASE)


def chapter_path(chapter):
    low = chapter // 100 * 100
    return f"{low:04d}-{low + 99:04d}/{chapter:04d}/{chapter:04d}.html"


def fetch_one(dest, chapter):
    target = dest / f"{chapter:04d}.html"
    if target.exists():
        return
    try:
        page = get(SITE + chapter_path(chapter), delay=1.0)
    except Exception as error:
        # The site answers 503 when busy; one chapter must not stop the rest, and the next run fetches what is missing.
        print(f"chapter {chapter}: {error}")
        return
    if b'class="Section"' in page:
        target.write_bytes(page)


def fetch(dest, first=1, last=LAST_CHAPTER, workers=3):
    """Three requests at a time: big chapters take over ten seconds each, and one at a time took more than an hour."""
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda chapter: fetch_one(dest, chapter), range(first, last + 1)))


def body_lines(fragment):
    fragment = EDITORIAL.sub("", fragment)
    pieces = LEVEL_START.split(fragment)
    lines = []
    for piece in pieces:
        line = text(piece)
        if line and not LEVEL_START.match(piece):
            lines.append(line)
    return lines


def chapter_items(page, chapter):
    items = []
    starts = [m.start() for m in MARKERS.finditer(page)] + [len(page)]
    for begin, end in zip(starts, starts[1:]):
        chunk = page[begin:end]
        if chunk.startswith('<div class="PartNumber">'):
            # The part list at the top of a chapter has no PartTitle; only the real part headings do.
            name = re.search(r'class="PartTitle">(.*?)</span>', chunk, re.DOTALL)
            if not name:
                continue
            number = text(re.search(r'<div class="PartNumber">(.*?)</div>', chunk, re.DOTALL).group(1))
            roman = number.split()[-1] if number else ""
            items.append(Group(f"Part {roman} — {title_case(text(name.group(1)))}"))
            continue
        if not chunk.startswith('<div class="Section">'):
            continue
        number = re.search(r'<span class="SectionNumber">(.*?)</span>', chunk, re.DOTALL)
        if not number:
            continue
        sid = text(html.unescape(number.group(1))).strip()
        catch = re.search(r'class="CatchlineText">(.*?)</span>', chunk, re.DOTALL)
        heading = text(catch.group(1)).rstrip(".") if catch else ""
        body = re.search(r'<span class="SectionBody">(.*)', chunk, re.DOTALL)
        lines = body_lines(body.group(1)) if body else []
        low = chapter // 100 * 100
        url = f"{SITE}{low:04d}-{low + 99:04d}/{chapter:04d}/Sections/{chapter:04d}.{sid.split('.', 1)[1] if '.' in sid else sid}.html"
        items.append(Section(sid, heading, lines, f"Fla. Stat. § {sid}", url))
    return items


def build(source, out):
    corpus = Corpus(out, "us-fl", "Florida law", SOURCE)
    for path in sorted(Path(source).glob("*.html")):
        chapter = int(path.stem)
        page = path.read_text(encoding="utf-8", errors="replace")
        name = re.search(r'<div class="ChapterTitle">.*?class="ChapterName">(.*?)</', page, re.DOTALL)
        title = f"Florida Statutes, Chapter {chapter}" + (f". {title_case(text(name.group(1)))}" if name else "")
        items = chapter_items(page, chapter)
        if not any(isinstance(i, Section) for i in items):
            continue
        meta = {"title": title, "chapter": chapter, "source": SITE + chapter_path(chapter)}
        corpus.add(f"ch-{chapter:04d}", title, meta, items, label=f"Chapter {chapter}", extent="Florida")
    return corpus.finish({"attribution": "Florida Statutes, from the Florida Legislature's Online Sunshine."})


SAMPLES = [
    ("Fla. Stat. § 83.49", "security deposit"),
    ("Fla. Stat. § 61.052", "irretrievably broken"),
    ("Fla. Stat. § 784.03", "battery"),
]
MIN_SECTIONS = 15000
