"""Wisconsin Statutes from the Legislature's document viewer (docs.legis.wisconsin.gov/statutes/statutes/704); URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).

A chapter page shows about 60 blocks at a time, so the fetch follows each window's "Down" link and keeps every block once, in order, in one file per chapter.
qsatxt_* divs hold a section's text (data-section names it); qsnote_* divs hold history, cross-references and case notes, which are left out.
"""
import html
import re
import urllib.parse
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://docs.legis.wisconsin.gov"
SOURCE = "https://docs.legis.wisconsin.gov/statutes (Wisconsin Statutes, Wisconsin Legislative Reference Bureau)"
CHAPTER_LINK = re.compile(r'href="/document/statutes/(\d+[a-z]?)"')
DOWN = re.compile(r"<div class='navigation'><a href='([^']+\?down=1)'>Down</a>")
NODE_START = re.compile(r'(?=<div class="qs)')
PATH = re.compile(r'data-path="([^"]+)"')
CLASS = re.compile(r'<div class="([^"]+)"')
SECTION_ATTR = re.compile(r'data-section="([^"]+)"')
REFERENCE = re.compile(r'<a class="reference"[^>]*>.*?</a>', re.DOTALL)
SECTION_NUMBER = re.compile(r'<span class="qsnum_sect">.*?</span>\s*</span>', re.DOTALL)
SECTION_TITLE = re.compile(r'<span class="qstitle_sect">(.*?)</span>\s*</span>', re.DOTALL)
GONE = re.compile(r"^[\[(]?(Repealed|Reserved|Expired|Renumbered)", re.IGNORECASE)
MAX_WINDOWS = 1500


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def nodes(page):
    """(data-path, div html) for each block of a viewer page, without the Up and Down links."""
    start = page.find('id="document"')
    if start < 0:
        return []
    down = DOWN.search(page, start)
    end = down.start() if down else page.find('<div class="hidden">', start)
    out = []
    for chunk in NODE_START.split(page[start:end if end > 0 else len(page)])[1:]:
        path = PATH.search(chunk[:500])
        if path:
            out.append((path.group(1), chunk.strip()))
    return out


def fetch_chapter(dest, chapter):
    target = dest / f"{chapter}.html"
    if target.exists():
        return
    url = f"{SITE}/statutes/statutes/{chapter}"
    blocks, last = {}, None
    try:
        for _ in range(MAX_WINDOWS):
            page = get(url, delay=1.0).decode("utf-8", errors="replace")
            found = nodes(page)
            # Each window starts before the block its Down link named, so a gap means a block was missed.
            if last and found and last not in dict(found):
                print(f"chapter {chapter}: window at {url} does not overlap the last one")
            new = 0
            for path, chunk in found:
                if path not in blocks:
                    blocks[path] = chunk
                    new += 1
            down = DOWN.search(page)
            following = SITE + urllib.parse.quote(html.unescape(down.group(1)), safe="/?=&_.-") if down else None
            if not following or following == url or not new:
                break
            last = found[-1][0] if found else None
            url = following
    except Exception as error:
        print(f"chapter {chapter}: {error}")
        return
    if any('class="qsatxt_' in chunk for chunk in blocks.values()):
        target.write_text('<div id="document">\n' + "\n".join(blocks.values()) + "\n</div>\n", encoding="utf-8")


def fetch(dest, workers=2):
    """Chapters in parallel, two at a time; the windows of one chapter are read in order."""
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    toc = get(SITE + "/statutes/statutes", delay=1.0).decode("utf-8", errors="replace")
    chapters = list(dict.fromkeys(CHAPTER_LINK.findall(toc)))
    print(f"statutes table of contents: {len(chapters)} chapters, first {chapters[:5]}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda chapter: fetch_chapter(dest, chapter), chapters))


def first_word_title(words):
    # "SUBCHAPTER II" → "Subchapter II": title_case would turn the Roman numeral into "Ii".
    head, _, rest = words.partition(" ")
    return (head[:1].upper() + head[1:].lower() + (" " + rest if rest else "")).strip()


def chapter_items(page):
    """The chapter heading and its items: groups for subchapter headings, sections built from their qsatxt blocks."""
    number = name = ""
    items, sections, pending = [], {}, None
    for _, chunk in nodes(page):
        kind = CLASS.match(chunk)
        kind = kind.group(1).split()[0] if kind else ""
        if kind == "qsnum_chap":
            number = text(chunk)
        elif kind == "qstitle_chap":
            name = text(chunk)
        elif kind.startswith("qsnum_"):
            pending = text(chunk)
        elif kind.startswith("qstitle_"):
            label = text(chunk)
            items.append(Group(f"{first_word_title(pending)} — {title_case(label)}" if pending else title_case(label)))
            pending = None
        elif kind.startswith("qsatxt_"):
            if pending:
                items.append(Group(first_word_title(pending)))
                pending = None
            sid = SECTION_ATTR.search(chunk[:500])
            if not sid:
                continue
            sid = sid.group(1)
            body = REFERENCE.sub("", chunk)
            current = sections.get(sid)
            if current is None:
                heading = SECTION_TITLE.search(body)
                current = {"sid": sid, "title": text(heading.group(1)).rstrip(".") if heading else "", "lines": []}
                sections[sid] = current
                items.append(current)
            line = text(SECTION_TITLE.sub("", SECTION_NUMBER.sub("", body)))
            if line:
                current["lines"].append(line)
    return number, name, items


def to_items(raw):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = item["lines"]
        if not lines and (GONE.match(item["title"]) or not item["title"]):
            continue
        if lines and all(GONE.match(line) for line in lines) and len(" ".join(lines)) < 80:
            continue
        sid = item["sid"]
        out.append(Section(sid, item["title"], lines, f"Wis. Stat. § {sid}", f"{SITE}/document/statutes/{sid}"))
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-wi", "Wisconsin law", SOURCE)
    for path in sorted(Path(source).glob("*.html"), key=lambda p: natural(p.stem)):
        chapter = path.stem
        number, name, raw = chapter_items(path.read_text(encoding="utf-8", errors="replace"))
        items = to_items(raw)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"Wisconsin Statutes, Chapter {chapter}" + (f". {title_case(name)}" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}/statutes/statutes/{chapter}"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Wisconsin")
    return corpus.finish({"attribution": "Wisconsin Statutes, from the Wisconsin Legislature (docs.legis.wisconsin.gov)."})


SAMPLES = [
    ("Wis. Stat. § 704.01", "holds possession without a valid lease"),
    ("Wis. Stat. § 704.07", "Keep in a reasonable state of repair portions of the premises"),
]
# coverage.yml of Vaquill-AI/open-us-law counts 18,158 Wisconsin statute sections; the floor is about 70% of that.
MIN_SECTIONS = 12500
