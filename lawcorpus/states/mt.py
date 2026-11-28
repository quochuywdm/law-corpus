"""Montana Code Annotated from the Legislature's web edition (mca.legmt.gov/bills/mca).

The site has one page per section under title → chapter → part index pages, and no larger free unit (the bulk database is sold), so fetch walks the indexes and saves the content part of every page.
A section page holds div.section-content, whose first <p> opens with the catchline span "70-25-201. Security deposit -- …."; the history in div.history-content is left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://mca.legmt.gov/bills/mca/"
SOURCE = "https://mca.legmt.gov/bills/mca (Montana Code Annotated, Montana Legislative Services Division)"
# Title 0 is the Constitution, which is not statute law.
TITLE_LINK = re.compile(r'href="\./(title_(?!0000)\d+)/chapters_index\.html"')
CHAPTER_LINK = re.compile(r'href="\./(chapter_\d+)/parts_index\.html"')
PART_LINK = re.compile(r'href="\./(part_\d+)/sections_index\.html"')
SECTION_LINE = re.compile(r'<a href="\./(section_\d+/[0-9-]+\.html)"><span class="citation">([^<]+)</span>(.*?)</a>', re.DOTALL)
CONTENT_START = '<div class="mca-content'
# Index lines for numbers with no law ("Repealed", "Terminated", "through 15-30-2109 reserved") are not fetched.
GONE = re.compile(r"^(repealed|reserved|terminated|expired|void|omitted|renumbered|transferred)\b|^through .*reserved$", re.IGNORECASE)
CATCHLINE = re.compile(r'<span class="catchline">\s*<span class="citation">([^<]+)</span>(.*?)</span>', re.DOTALL)
BLOCK_END = re.compile(r"</p>|</tr>|</li>|</div>|<br\s*/?>", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def trimmed(page):
    """The page's content part; the navigation and footer around it are the same on every page."""
    start = page.find(CONTENT_START)
    end = page.find("<footer", start)
    return page[start:end] if start >= 0 and end > start else None


def page_at(dest, rel):
    """A saved page, or the page downloaded and saved; None (after printing why) when it fails."""
    target = Path(dest) / rel
    if target.exists():
        return target.read_text(encoding="utf-8")
    try:
        page = trimmed(get(SITE + rel, delay=1.0).decode("utf-8", errors="replace"))
    except Exception as error:
        print(f"{rel}: {error}")
        return None
    if page is None:
        print(f"{rel}: no content part")
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return page


def fetch(dest, workers=3):
    """About 30,000 requests (~85 title, ~900 chapter and ~3,200 part indexes, then ~25,000 live sections); 4 to 6 hours with 3 workers, so a run cut short is simply started again."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = get(SITE + "index.html", delay=1.0).decode("utf-8", errors="replace")
    titles = list(dict.fromkeys(TITLE_LINK.findall(index)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        def children(rel_pages, pattern, child_index):
            found = []
            for rel, page in zip(rel_pages, pool.map(lambda rel: page_at(dest, rel), rel_pages)):
                base = rel.rsplit("/", 1)[0]
                found += [f"{base}/{name}/{child_index}" for name in dict.fromkeys(pattern.findall(page or ""))]
            return found

        chapters = children([f"{t}/chapters_index.html" for t in titles], CHAPTER_LINK, "parts_index.html")
        parts = children(chapters, PART_LINK, "sections_index.html")
        sections = []
        for rel, page in zip(parts, pool.map(lambda rel: page_at(dest, rel), parts)):
            base = rel.rsplit("/", 1)[0]
            for link, _, name in SECTION_LINE.findall(page or ""):
                if not GONE.match(text(name)):
                    sections.append(f"{base}/{link}")
        list(pool.map(lambda rel: page_at(dest, rel), sections))


def heading_of(page, cls):
    match = re.search(r'class="%s"[^>]*>(.*?)</h\d>' % cls, page, re.DOTALL)
    return text(match.group(1)) if match else ""


def lines_of(fragment):
    fragment = re.sub(r"</t[dh]>", " ", fragment, flags=re.IGNORECASE)
    return [line for line in (text(piece) for piece in BLOCK_END.split(fragment)) if line]


def page_sections(page, url):
    """The sections on one section page (usually one; a page may hold more than one version)."""
    found = []
    for doc in page.split('<div class="section-doc"')[1:]:
        # The text runs to the history block; a table inside it may bring its own divs.
        content = doc.split('<div class="history-doc"', 1)[0].split('<div class="section-content">', 1)[-1]
        match = CATCHLINE.search(content)
        if not match:
            continue
        sid = text(match.group(1))
        heading = text(match.group(2)).lstrip(". \u2003").rstrip(".").strip()
        if GONE.match(heading):
            continue
        lines = lines_of(content[:match.start()] + content[match.end():])
        if lines:
            found.append(Section(sid, heading, lines, f"Mont. Code Ann. § {sid}", url))
    return found


def build(source, out):
    corpus = Corpus(out, "us-mt", "Montana law", SOURCE)
    source = Path(source)
    for chapter in sorted(source.glob("title_*/chapter_*"), key=lambda p: natural(str(p.relative_to(source)))):
        items, names = [], {}
        for part in sorted(chapter.glob("part_*"), key=lambda p: natural(p.name)):
            index = part / "sections_index.html"
            if not index.exists():
                continue
            page = index.read_text(encoding="utf-8")
            for cls in ("section-title-title", "section-chapter-title"):
                names.setdefault(cls, heading_of(page, cls))
            sections = []
            for link, _, _ in SECTION_LINE.findall(page):
                file = part / link
                if file.exists():
                    rel = file.relative_to(source).as_posix()
                    sections += page_sections(file.read_text(encoding="utf-8"), SITE + rel)
            if sections:
                items += [Group(heading_of(page, "section-part-title"))] + sections
        if not items:
            continue
        # "TITLE 70. PROPERTY" and "CHAPTER 25. RESIDENTIAL TENANTS' SECURITY DEPOSITS" give the numbers and names.
        title_match = re.match(r"TITLE\s+([0-9A-Z]+(?:[.\-][0-9A-Z]+)*)\.?\s*(.*)$", names.get("section-title-title", ""), re.IGNORECASE)
        chapter_match = re.match(r"CHAPTER\s+([0-9A-Z]+(?:[.\-][0-9A-Z]+)*)\.?\s*(.*)$", names.get("section-chapter-title", ""), re.IGNORECASE)
        title = title_match.group(1) if title_match else chapter.parent.name
        number = chapter_match.group(1) if chapter_match else chapter.name
        doc_title = f"Montana Code Annotated Title {title}"
        if title_match and title_match.group(2):
            doc_title += f" ({title_case(title_match.group(2))})"
        doc_title += f", Chapter {number}" + (f". {title_case(chapter_match.group(2))}" if chapter_match and chapter_match.group(2) else "")
        rel = chapter.relative_to(source).as_posix()
        meta = {"title": doc_title, "title_number": title, "chapter": number, "source": f"{SITE}{rel}/parts_index.html"}
        corpus.add(f"title-{title}/ch-{number}", doc_title, meta, items, label=f"Title {title} Chapter {number}", extent="Montana")
    return corpus.finish({"attribution": "Montana Code Annotated, from the Montana Legislature (mca.legmt.gov). Mont. Code Ann. § 1-11-304: the code may not be copyrighted."})


SAMPLES = [
    ("Mont. Code Ann. § 70-25-201", "may deduct from the security deposit a sum equal to the damage alleged"),
    ("Mont. Code Ann. § 1-11-304", "may not be copyrighted"),
]
# Vaquill-AI/open-us-law counted 30,514 index lines; in Titles 1 and 70, 83% of lines had text (1,033 of 1,239), so about 25,000 sections, and 70% of that is 17,500.
MIN_SECTIONS = 17500
