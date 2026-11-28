"""Ohio Revised Code from codes.ohio.gov, where each chapter page holds the full text of all its sections.

A section is a table cell: the link "Section 5321.16 | Procedures for security deposits." and the text in <section class="laws-body">; the effective-date block and the "Last updated" notice are left out.
codes.ohio.gov's robots.txt shuts out every crawler today ("User-agent: * Disallow: /" on one line), so fetch stops until that changes. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text

SITE = "https://codes.ohio.gov"
CODE = SITE + "/ohio-revised-code"
SOURCE = "https://codes.ohio.gov/ohio-revised-code (Ohio Legislative Service Commission)"
DELAY = 1.5
TITLE_LINK = re.compile(r'href="/?(ohio-revised-code/(?:title-\d+|general-provisions))"')
CHAPTER_LINK = re.compile(r'href="(?:/?ohio-revised-code/)?(chapter-[0-9A-Za-z.\-]+)"')
CELL = '<td class="name-cell">'
HEAD = re.compile(r'<span class="content-head-text">\s*<a href="([^"]+)">(.*?)</a>', re.DOTALL)
LABEL = re.compile(r"^Section\s+([0-9A-Za-z.\-]+)\s*\|?\s*(.*)$")
BODY = re.compile(r'<section class="laws-body">(.*?)</section>', re.DOTALL)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
GONE = re.compile(r"^\[?(Repealed|Expired|Reserved|Renumbered)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def blocked(robots):
    """True when robots.txt shuts out every crawler, whether the rule is on one line or two."""
    flat = " ".join(robots.split()).lower()
    return re.search(r"user-agent: \* disallow: /(?: |$)", flat) is not None


def fetch(dest):
    robots = get(SITE + "/robots.txt", delay=DELAY).decode("utf-8", errors="replace")
    if blocked(robots):
        raise SystemExit(f"codes.ohio.gov/robots.txt asks every crawler to stay out ({' '.join(robots.split())!r}), so Ohio is not fetched")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    toc = get(CODE, delay=DELAY).decode("utf-8", errors="replace")
    titles = list(dict.fromkeys(TITLE_LINK.findall(toc)))
    print(f"{len(titles)} titles, first: {titles[:5]}")
    chapters = []
    for title in titles:
        try:
            page = get(f"{SITE}/{title}", delay=DELAY).decode("utf-8", errors="replace")
        except Exception as error:
            print(f"{title}: {error}")
            continue
        # A page that already holds section text is kept as it is, in case General Provisions lists sections, not chapters.
        if '<section class="laws-body">' in page:
            (dest / f"{title.rsplit('/', 1)[-1]}.html").write_text(page, encoding="utf-8")
            continue
        found = [c for c in dict.fromkeys(CHAPTER_LINK.findall(page)) if c not in chapters]
        if not found:
            print(f"{title}: no chapter links")
        chapters += found
    print(f"{len(chapters)} chapters, first: {chapters[:5]}")
    for chapter in chapters:
        target = dest / f"{chapter}.html"
        if target.exists():
            continue
        try:
            page = get(f"{CODE}/{chapter}", delay=DELAY)
        except Exception as error:
            print(f"{chapter}: {error}")
            continue
        if b'<section class="laws-body">' in page:
            target.write_bytes(page)
        else:
            print(f"{chapter}: no section text")


def chapter_sections(page):
    items = []
    for cell in page.split(CELL)[1:]:
        head = HEAD.search(cell)
        label = LABEL.match(text(head.group(2))) if head else None
        if not label:
            continue
        sid, heading = label.group(1), label.group(2).strip().rstrip(".")
        body = BODY.search(cell)
        inner = body.group(1).split('<div class="laws-notice"', 1)[0] if body else ""
        inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.IGNORECASE)
        lines = [line for line in (text(p) for p in PARAGRAPH.findall(inner)) if line]
        if not lines and text(inner):
            lines = [text(inner)]
        # A repealed or moved number keeps only a note saying so, which is not law.
        if not lines or (GONE.match(heading) and all(GONE.match(line) for line in lines)):
            continue
        url = f"{CODE}/{head.group(1).rsplit('/', 1)[-1]}"
        items.append(Section(sid, heading, lines, f"Ohio Rev. Code § {sid}", url))
    return items


def build(source, out):
    corpus = Corpus(out, "us-oh", "Ohio law", SOURCE)
    for path in sorted(Path(source).glob("*.html"), key=lambda p: natural(p.stem)):
        page = path.read_text(encoding="utf-8", errors="replace")
        items = chapter_sections(page)
        if not items:
            continue
        name = re.search(r"<h1>(.*?)</h1>", page, re.DOTALL)
        chapter = text(name.group(1)).replace(" | ", ": ") if name else path.stem
        title = re.search(r'<a href="/ohio-revised-code/title-\d+">(.*?)</a>', page, re.DOTALL)
        doc_title = "Ohio Revised Code " + (f"{text(title.group(1))}, " if title else "") + chapter
        number = path.stem.replace("chapter-", "")
        meta = {"title": doc_title, "chapter": number, "source": f"{CODE}/{path.stem}"}
        corpus.add(f"ch-{number}", doc_title, meta, items, label=chapter.split(":", 1)[0], extent="Ohio")
    return corpus.finish({"attribution": "Ohio Revised Code, from codes.ohio.gov (Ohio Legislative Service Commission)."})


SAMPLES = [
    ("Ohio Rev. Code § 5321.16", "within thirty days after termination of the rental agreement"),
]
# Vaquill-AI/open-us-law built 33,161 sections from the same chapter pages in 2026; this floor is about 70% of that.
MIN_SECTIONS = 23000
