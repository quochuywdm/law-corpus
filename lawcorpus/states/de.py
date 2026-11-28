"""Delaware Code from Delaware Code Online (delcode.delaware.gov), which the state calls an official version.

Each chapter page (or subchapter page, when a chapter is split) holds its sections as div.Section: a SectionHead "§ 5501. Tenant obligations; rent." and the text in <p> tags.
The session law links after the paragraphs are the history, outside the <p> tags, so they are left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text

SITE = "https://delcode.delaware.gov/"
SOURCE = "https://delcode.delaware.gov (Delaware Code Online, Delaware Legislative Council)"
TITLES = range(1, 32)
LINK = re.compile(r'href="\s*(?:\.\./)*((?:title\d+/)[0-9a-z_/]+/index\.html)\s*"', re.IGNORECASE)
SECTION_START = '<div class="Section">'
HEAD = re.compile(r'<div class="SectionHead"[^>]*>(.*?)</div>', re.DOTALL)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
GONE = re.compile(r"^\[?(Repealed|Reserved|Transferred|Renumbered|Expired)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def stem_for(path):
    # "title6/c018/sc01/index.html" → "title6-c018-sc01"
    return path.rsplit("/index.html", 1)[0].replace("/", "-")


def fetch_page(dest, path, depth=0):
    """Saves a page that holds sections; a page without them is a list, so its deeper links are followed."""
    target = dest / f"{stem_for(path)}.html"
    if target.exists():
        return
    try:
        page = get(SITE + path, delay=1.0).decode("utf-8", errors="replace")
    except Exception as error:
        print(f"{path}: {error}")
        return
    if SECTION_START in page:
        target.write_text(page, encoding="utf-8")
        return
    if depth >= 3:
        return
    base = path.rsplit("/index.html", 1)[0] + "/"
    for link in dict.fromkeys(LINK.findall(page)):
        if link.startswith(base) and link != path:
            fetch_page(dest, link, depth + 1)


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    chapters = []
    for title in TITLES:
        page = get(f"{SITE}title{title}/index.html", delay=1.0).decode("utf-8", errors="replace")
        for link in LINK.findall(page):
            if link.startswith(f"title{title}/") and link != f"title{title}/index.html" and link not in chapters:
                chapters.append(link)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda path: fetch_page(dest, path, 1), chapters))


def page_sections(page, title_number, path):
    items = []
    for chunk in page.split(SECTION_START)[1:]:
        head = HEAD.search(chunk)
        if not head:
            continue
        line = text(head.group(1)).lstrip("§ ").strip()
        # A few heads cover two numbers ("126, 127. …"); the section is filed under the first.
        match = re.match(r"^([0-9A-Za-z.\-]+)((?:,\s*[0-9A-Za-z.\-]+)*)\.\s*(.*)$", line)
        if not match:
            continue
        sid, title = match.group(1), match.group(3).rstrip(".")
        if match.group(2):
            title = f"(§§ {sid}{match.group(2)}) {title}"
        lines = [text(p) for p in PARAGRAPH.findall(chunk[head.end():])]
        lines = [line for line in lines if line]
        # A repealed or moved number keeps only its heading and a "Repealed by …" note, which is not law.
        gone = GONE.match(match.group(3)) or re.search(r"\[(Repealed|Transferred|Reserved|Expired|Renumbered)", title)
        if gone and all(GONE.match(line) for line in lines):
            continue
        url = f"{SITE}{path}#{sid}"
        items.append(Section(sid, title, lines, f"Del. Code tit. {title_number}, § {sid}", url))
    return items


def build(source, out):
    corpus = Corpus(out, "us-de", "Delaware law", SOURCE)
    for file in sorted(Path(source).glob("title*.html"), key=lambda p: natural(p.stem)):
        page = file.read_text(encoding="utf-8", errors="replace")
        path = file.stem.replace("-", "/") + "/index.html"
        title_number = re.match(r"title(\d+)", file.stem).group(1)
        items = page_sections(page, title_number, path)
        if not items:
            continue
        # The heading block holds title, subtitle and part names in varying tags; only the chapter and subchapter lines name this page.
        block = page.split('<div id="TitleHead">', 1)[-1].split('<div id="CodeBody">', 1)[0]
        names = [text(h) for h in re.findall(r"<h\d>(.*?)</h\d>", block, re.DOTALL)]
        chapter = next((n for n in names if n.upper().startswith("CHAPTER")), "")
        subchapter = next((n for n in names if n.upper().startswith("SUBCHAPTER")), "")
        named = [re.sub(r"^(CHAPTER|SUBCHAPTER)\b", lambda m: m.group(1).title(), n) for n in (chapter, subchapter) if n]
        doc_title = ", ".join([f"Delaware Code Title {title_number}"] + named)
        meta = {"title": doc_title, "title_number": title_number, "source": SITE + path}
        corpus.add(file.stem, doc_title, meta, items, label=file.stem, extent="Delaware")
    return corpus.finish({"attribution": "Delaware Code, from Delaware Code Online (delcode.delaware.gov)."})


SAMPLES = [
    ("Del. Code tit. 25, § 5501", "consideration for rent"),
]
MIN_SECTIONS = 15000
