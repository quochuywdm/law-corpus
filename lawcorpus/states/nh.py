"""New Hampshire Revised Statutes Annotated from the General Court's merged chapter pages (gencourt.state.nh.us/rsa/html/<TITLE>/<CHAPTER>/<CHAPTER>-mrg.htm).

Each section is a bold head "540-A:6 Procedure. –", the text in <codesect> split by <br>, and the history in <sourcenote>, which is left out; centred <h2> lines after the chapter name are group headings.
URL patterns follow Vaquill-AI/open-us-law (Apache-2.0). robots.txt asks for 11 seconds between requests, so one page is fetched per chapter and the run stops after a time budget, to go on where it left off next time.
"""
import re
import time
from pathlib import Path
from urllib.parse import urljoin

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://www.gencourt.state.nh.us/rsa/html"
SOURCE = "https://www.gencourt.state.nh.us/rsa/html/NHTOC.htm (New Hampshire General Court)"
DELAY = 11
TITLE_LINK = re.compile(r'href="NHTOC/NHTOC-([A-Z]+(?:-[A-Z])?)\.htm"', re.IGNORECASE)
MERGED_LINK = re.compile(r'href="([^"]*-mrg\.htm)"', re.IGNORECASE)
TOKEN = re.compile(r"<h2>(.*?)</h2>|<b>([^<]*)</b>\s*<codesect>(.*?)</codesect>", re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"^(\d+(?:-[A-Z]+)?:[0-9A-Za-z.\-]+)\s*(.*?)[\s\-–—]*$")
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Transferred|Renumbered|Recodified)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest, hours=4.5):
    """Saves each chapter's merged page as <dest>/<TITLE>/<CHAPTER>/<CHAPTER>-mrg.htm; stops after `hours` and resumes next run."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    stop = time.time() + hours * 3600
    toc = dest / "toc"
    toc.mkdir(exist_ok=True)

    def page(url, cache):
        # The table-of-contents pages are kept too, so a resumed run does not spend 11 seconds on each again.
        if not cache.exists():
            get(url, cache, delay=DELAY)
        return cache.read_text(encoding="cp1252", errors="replace")

    master = page(f"{SITE}/NHTOC.htm", toc / "NHTOC.htm")
    titles = list(dict.fromkeys(t.upper() for t in TITLE_LINK.findall(master)))
    print(f"New Hampshire: {len(titles)} titles in NHTOC.htm, first {titles[:5]}")
    if not titles:
        raise SystemExit(f"no title links found on {SITE}/NHTOC.htm")
    chapters = []
    for roman in titles:
        if time.time() > stop:
            break
        try:
            listing = page(f"{SITE}/NHTOC/NHTOC-{roman}.htm", toc / f"NHTOC-{roman}.htm")
        except Exception as error:
            print(f"title {roman}: {error}")
            continue
        # Chapter links are "NHTOC-LV-540-A.htm"; the title prefix is cut off because a title can carry a letter too ("XIX-A").
        found = re.findall(rf'href="NHTOC-{re.escape(roman)}-([0-9][0-9A-Za-z\-]*)\.htm"', listing, re.IGNORECASE)
        chapters += [(roman, chapter) for chapter in dict.fromkeys(found)]
    print(f"New Hampshire: {len(chapters)} chapters, first {chapters[:5]}")
    left = 0
    for roman, chapter in chapters:
        target = dest / roman / chapter / f"{chapter}-mrg.htm"
        if target.exists():
            continue
        if time.time() > stop:
            left += 1
            continue
        try:
            get(f"{SITE}/{roman}/{chapter}/{chapter}-mrg.htm", target, delay=DELAY)
        except Exception as error:
            # The merged page's address was guessed from the chapter number, so the chapter's own contents page is asked for the real link.
            try:
                listing = get(f"{SITE}/NHTOC/NHTOC-{roman}-{chapter}.htm", delay=DELAY).decode("cp1252", errors="replace")
                link = MERGED_LINK.search(listing)
                if not link:
                    raise ValueError(f"no merged page linked ({error})")
                get(urljoin(f"{SITE}/NHTOC/", link.group(1)), target, delay=DELAY)
            except Exception as again:
                print(f"chapter {chapter} (title {roman}): {again}")
    # The INCOMPLETE file tells the GitHub workflow to keep what was fetched and run again instead of building.
    if left:
        print(f"New Hampshire: time budget reached with {left} chapters left; run fetch again to go on")
        (dest / "INCOMPLETE").write_text(f"{left} chapters left\n")
    else:
        (dest / "INCOMPLETE").unlink(missing_ok=True)


def parse(page, roman, chapter):
    """Returns (chapter name, items) for one merged chapter page."""
    name, items, seen_chapter = "", [], False
    for h2, head, body in TOKEN.findall(page):
        if h2:
            parts = [text(p) for p in re.split(r"<br\s*/?>", h2, flags=re.IGNORECASE)]
            if not seen_chapter and parts[0].lower().startswith("chapter"):
                name, seen_chapter = " ".join(parts[1:]), True
            elif any(parts):
                items.append(Group(title_case(" ".join(p for p in parts if p))))
            continue
        match = HEAD.match(text(head))
        if not match:
            continue
        sid, title = match.group(1), match.group(2).strip().rstrip(".")
        lines = [text(line) for line in re.split(r"<br\s*/?>|</?p\b[^>]*>", body, flags=re.IGNORECASE)]
        lines = [line for line in lines if line]
        # A repealed number keeps only "540:6 Repealed by 1985, 249:10…" and an empty text, which is not law.
        if not lines and GONE.match(title):
            continue
        url = f"{SITE}/{roman}/{chapter}/{sid.replace(':', '-')}.htm"
        items.append(Section(sid, title, lines, f"N.H. Rev. Stat. Ann. § {sid}", url))
    # Headings left with no section after them say nothing.
    while items and isinstance(items[-1], Group):
        items.pop()
    return name, items


def build(source, out):
    corpus = Corpus(out, "us-nh", "New Hampshire law", SOURCE)
    pages = [p for p in Path(source).glob("*/*/*-mrg.htm") if p.parent.parent.name != "toc"]
    for path in sorted(pages, key=lambda p: (natural(p.parent.name), p.parent.parent.name)):
        roman, chapter = path.parent.parent.name, path.parent.name
        name, items = parse(path.read_text(encoding="cp1252", errors="replace"), roman, chapter)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"New Hampshire RSA Title {roman}, Chapter {chapter}" + (f" ({title_case(name)})" if name else "")
        meta = {"title": doc_title, "title_number": roman, "chapter": chapter, "source": f"{SITE}/{roman}/{chapter}/{chapter}-mrg.htm"}
        corpus.add(f"title-{roman}/ch-{chapter}", doc_title, meta, items, label=f"RSA {chapter}", extent="New Hampshire")
    return corpus.finish({"attribution": "New Hampshire Revised Statutes Annotated, from the New Hampshire General Court (gencourt.state.nh.us)."})


SAMPLES = [
    ("N.H. Rev. Stat. Ann. § 540-A:7", "a landlord shall return a security deposit to a tenant"),
]
# Vaquill-AI/open-us-law counted 25,375 sections in 67 titles, repealed numbers included; with about a quarter repealed, 70% of the rest is about 13,000.
MIN_SECTIONS = 13000
