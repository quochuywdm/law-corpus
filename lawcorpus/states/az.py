"""Arizona Revised Statutes from azleg.gov: the title pages (arsDetail?title=41) list chapters, articles and section links, and each section is its own page (ars/41/01463.htm).

A section page opens with <p><font color=GREEN>41-1463</font>. <font color=PURPLE><u>heading</u></font></p>, and every <p> after it is the text.
azleg.gov's robots.txt asks for 120 seconds between requests, which would take a month, so since 29/11/2026 it is read at the usual pace.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://www.azleg.gov"
SOURCE = "https://www.azleg.gov/arstitle/ (Arizona Revised Statutes, Arizona Legislature)"
TITLE_LINK = re.compile(r'href="[^"]*arsDetail/?\?title=([0-9]+[A-Z]?)"', re.IGNORECASE)
SECTION_LINK = re.compile(r'docName=https://www\.azleg\.gov/(ars/[0-9A-Z]+/[0-9A-Za-z.\-]+\.htm)"', re.IGNORECASE)
TOKEN = re.compile(r'<div id="chapter[^"]*" class="accordion"><h5[^>]*><a[^>]*>(Chapter [^<]+)</a><div class="two-thirds">(.*?)</div>'
                   r'|<div class="article"><a[^>]*>(Article [^<]+)</a><span[^>]*>(.*?)</span>'
                   r'|docName=https://www\.azleg\.gov/(ars/[0-9A-Z]+/[0-9A-Za-z.\-]+\.htm)"', re.DOTALL | re.IGNORECASE)
TOP_TITLE = re.compile(r'<h1 class="topTitle">(.*?)</h1>', re.DOTALL | re.IGNORECASE)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
NUMBER = re.compile(r"<font color=\"?GREEN\"?>(.*?)</font>", re.DOTALL | re.IGNORECASE)
# Some pages never close the PURPLE font, so the heading runs to the end of the paragraph.
HEADING = re.compile(r"<font color=\"?PURPLE\"?>(.*)", re.DOTALL | re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def decode(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def fetch(dest, workers=3):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = decode(get(SITE + "/arstitle/", delay=1))
    titles = list(dict.fromkeys(TITLE_LINK.findall(index)))
    print(f"Arizona: {len(titles)} titles, first {titles[:5]}")
    if len(titles) < 40:
        raise SystemExit(f"only {len(titles)} title links on {SITE}/arstitle/")
    paths = []
    for title in titles:
        target = dest / f"title-{title}.html"
        if not target.exists():
            get(f"{SITE}/arsDetail/?title={title}", target, delay=1)
        paths += SECTION_LINK.findall(decode(target.read_bytes()))
    paths = list(dict.fromkeys(paths))
    print(f"Arizona: {len(paths)} sections")

    def one(path):
        target = dest / path
        if target.exists():
            return
        try:
            get(f"{SITE}/{path}", target, delay=1)
        except Exception as error:
            print(f"{path}: {error}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, paths))


def section(page, path):
    """The Section on one page, or None for an empty or repealed number."""
    body = page.split("<BODY", 1)[-1] if "<BODY" in page else page.split("<body", 1)[-1]
    paragraphs = PARAGRAPH.findall(body)
    if not paragraphs:
        return None
    number = NUMBER.search(paragraphs[0])
    if not number:
        return None
    sid = text(number.group(1)).rstrip(".")
    heading = HEADING.search(paragraphs[0])
    lines = [line for line in (text(p) for p in paragraphs[1:]) if line]
    if not lines:
        return None
    return Section(sid, text(heading.group(1)).rstrip(".") if heading else "", lines, f"A.R.S. § {sid}", f"{SITE}/{path}")


def build(source, out):
    corpus = Corpus(out, "us-az", "Arizona law", SOURCE)
    source = Path(source)
    for listing in sorted(source.glob("title-*.html"), key=lambda p: natural(p.stem)):
        title = listing.stem[len("title-"):]
        page = decode(listing.read_bytes())
        top = TOP_TITLE.search(page)
        title_name = text(top.group(1)) if top else f"Title {title}"
        chapter, chapter_name, items = None, "", []

        def flush():
            if chapter and any(isinstance(i, Section) for i in items):
                while items and isinstance(items[-1], Group):
                    items.pop()
                number = chapter.split(" ", 1)[-1]
                doc_title = f"Arizona Revised Statutes Title {title}, Chapter {number}" + (f" ({title_case(chapter_name)})" if chapter_name else "")
                meta = {"title": doc_title, "title_name": title_name, "chapter": number, "source": f"{SITE}/arsDetail/?title={title}"}
                corpus.add(f"t{title}/ch-{number}", doc_title, meta, list(items), label=f"Title {title}, Chapter {number}", extent="Arizona")

        for token in TOKEN.finditer(page):
            if token.group(1):
                flush()
                chapter, chapter_name, items = text(token.group(1)), text(token.group(2)), []
            elif token.group(3):
                items.append(Group(f"{text(token.group(3))}. {text(token.group(4))}"))
            else:
                path = token.group(5)
                file = source / path
                if not file.exists():
                    continue
                found = section(decode(file.read_bytes()), path)
                if found:
                    items.append(found)
        flush()
    return corpus.finish({"attribution": "Arizona Revised Statutes, from the Arizona Legislature (azleg.gov)."})


SAMPLES = [
    ("A.R.S. § 41-1463", "It is an unlawful employment practice for an employer"),
    ("A.R.S. § 33-1321", "A landlord shall not demand or receive security"),
]
MIN_SECTIONS = 16000
