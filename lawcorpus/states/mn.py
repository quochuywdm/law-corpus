"""Minnesota Statutes from the Revisor of Statutes' "Full Chapter Text" pages (revisor.mn.gov/statutes/cite/<chapter>/full).

The chapter list comes from the 100 part pages linked on revisor.mn.gov/statutes. In a chapter page each section is a div.section with an h1.shn "504B.178 SECURITY DEPOSITS." and subdivisions with an h2.subd_no; h1.fgh lines are headings between sections.
div.history after each section and div.sr (renumbered or repealed numbers) are left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://www.revisor.mn.gov"
SOURCE = "https://www.revisor.mn.gov/statutes (Minnesota Office of the Revisor of Statutes)"
PART_LINK = re.compile(r'href="(?:https://www\.revisor\.mn\.gov)?(/statutes/part/[^"]+)"')
CHAPTER_ROW = re.compile(r'href="(?:https://www\.revisor\.mn\.gov)?/statutes/cite/([0-9A-Z]+)">[^<]*</a>\s*</td>\s*<td>(.*?)</td>', re.DOTALL)
MARKER = re.compile(r'<h1 class="fgh">|<div class="section"|<div class="history"|<div class="sr"')
PIECE = re.compile(r'<h2 class="subd_no">(.*?)</h2>|<p\b[^>]*>(.*?)</p>', re.DOTALL)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def chapters():
    """Chapter number → name, from the part pages (the chapter pages themselves do not print the name)."""
    found = {}
    index = get(SITE + "/statutes/", delay=1).decode("utf-8", errors="replace")
    for part in dict.fromkeys(PART_LINK.findall(index)):
        page = get(SITE + part, delay=1).decode("utf-8", errors="replace")
        for chapter, name in CHAPTER_ROW.findall(page):
            found.setdefault(chapter, text(name))
    return dict(sorted(found.items(), key=lambda item: natural(item[0])))


def fetch_one(dest, chapter):
    target = dest / f"{chapter}.html"
    if target.exists():
        return
    try:
        page = get(f"{SITE}/statutes/cite/{chapter}/full", delay=1.0)
    except Exception as error:
        print(f"chapter {chapter}: {error}")
        return
    if b'<div class="section"' in page:
        target.write_bytes(page)


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    found = chapters()
    (dest / "chapters.tsv").write_text("".join(f"{number}\t{name}\n" for number, name in found.items()))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda chapter: fetch_one(dest, chapter), found))


def chapter_items(page):
    items = []
    starts = [m.start() for m in MARKER.finditer(page)] + [len(page)]
    for begin, end in zip(starts, starts[1:]):
        chunk = page[begin:end]
        if chunk.startswith('<h1 class="fgh">'):
            name = text(chunk[len('<h1 class="fgh">'):chunk.find("</h1>")])
            if name:
                items.append(Group(title_case(name)))
            continue
        if not chunk.startswith('<div class="section"'):
            continue
        head = re.search(r'<h1 class="shn">(.*?)</h1>', chunk, re.DOTALL)
        if not head:
            continue
        match = re.match(r"^([0-9A-Z]+\.[0-9A-Za-z]+)\s+(.*)$", text(head.group(1)))
        if not match:
            continue
        sid, title = match.group(1), title_case(match.group(2).rstrip("."))
        lines = []
        for subd, paragraph in PIECE.findall(chunk[head.end():]):
            # The subdivision number and its headnote span touch in the HTML ("Subd. 2.<span>Interest."), so a space goes between.
            line = text(subd.replace("<span", " <span") if subd else paragraph)
            if line:
                lines.append(line)
        url = f"{SITE}/statutes/cite/{sid}"
        items.append(Section(sid, title, lines, f"Minn. Stat. § {sid}", url))
    return items


def build(source, out):
    corpus = Corpus(out, "us-mn", "Minnesota law", SOURCE)
    names_file = Path(source) / "chapters.tsv"
    names = dict(line.split("\t", 1) for line in names_file.read_text().splitlines() if "\t" in line) if names_file.exists() else {}
    for path in sorted(Path(source).glob("*.html"), key=lambda p: natural(p.stem)):
        chapter = path.stem
        page = path.read_text(encoding="utf-8", errors="replace")
        items = chapter_items(page)
        if not any(isinstance(item, Section) for item in items):
            continue
        doc_title = f"Minnesota Statutes chapter {chapter}" + (f". {title_case(names[chapter])}" if names.get(chapter) else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}/statutes/cite/{chapter}"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Minnesota")
    return corpus.finish({"attribution": "Minnesota Statutes, from the Minnesota Office of the Revisor of Statutes (revisor.mn.gov)."})


SAMPLES = [
    ("Minn. Stat. § 504B.178", "deposit"),
]
MIN_SECTIONS = 15000
