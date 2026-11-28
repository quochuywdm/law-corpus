"""Delaware Constitution of 1897 from the Delaware Code Online (delcode.delaware.gov/constitution/), one page per article.

In a page each section starts with <p class="section-label">§ 5. Heading.</p> and its text is the <p> paragraphs after it; the session law links after the text are its history and are left out.
Sections that keep only "[Repealed.]" are left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus
from ..states.common import text
from .common import add_articles, arabic, fetch as polite, heading_case, section

SITE = "https://delcode.delaware.gov/constitution/"
SOURCE = "https://delcode.delaware.gov/constitution (Delaware Code Online, Delaware Legislative Council)"
PAGE_LINK = re.compile(r'href="(?:\./)?constitution-(\d+)\.s?html')
PARAGRAPH = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.DOTALL | re.IGNORECASE)
LABEL = re.compile(r"^§\s*([0-9]+[A-Za-z]?(?:-[0-9A-Za-z]+)?)\.?\s*(.*)$")
GONE = re.compile(r"^\[?(Repealed|Reserved|Transferred|Expired)\b", re.IGNORECASE)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = polite(SITE + "index.html", delay=1).decode("utf-8", errors="replace")
    for number in sorted(set(PAGE_LINK.findall(index)), key=int):
        target = dest / f"constitution-{number}.html"
        if target.exists():
            continue
        page = polite(f"{SITE}constitution-{number}.html", delay=1)
        if b"<h2>" in page:
            target.write_bytes(page)


def content(page):
    """The text between the article heading and the site footer."""
    start = page.find("</h2>")
    end = page.find("<footer", start)
    return page[start:end if end > start else len(page)]


def parse_page(page, number):
    heading = re.search(r"<h2>(.*?)<span", page, re.DOTALL)
    name = text(heading.group(1)) if heading else ""
    url = f"{SITE}constitution-{number}.html"
    found = re.match(r"^ARTICLE\s+([IVXL]+)\.?\s*(.*)$", name)
    if found:
        art = found.group(1)
        sid, cite, title = f"Art. {art}", f"Del. Const. art. {art}", f"Article {art}. {heading_case(found.group(2))}".rstrip(". ")
    elif name.upper().startswith("SCHEDULE"):
        sid, cite, title = "Sched.", "Del. Const. sched.", "Schedule"
    elif name.upper().startswith("PREAMBLE"):
        sid, cite, title = "Preamble", "Del. Const. pmbl.", "Preamble"
    else:
        return None
    items, current, intro = [], None, []
    for attrs, inner in PARAGRAPH.findall(content(page)):
        line = text(inner).replace("\u00a0", " ").strip()
        if not line:
            continue
        if "section-label" in attrs:
            label = LABEL.match(line)
            anchor = re.search(r'<a id="([^"]+)"', inner)
            current = None
            if label:
                current = {"sid": label.group(1), "heading": label.group(2), "lines": [], "anchor": anchor.group(1) if anchor else ""}
                items.append(current)
            continue
        if current is None:
            intro.append(line)
        else:
            current["lines"].append(line)
    out = []
    if intro:
        out.append(section(sid, "", intro, cite, url))
    for item in items:
        lines = [line for line in item["lines"] if not GONE.match(line)]
        if not lines:
            continue
        joiner = " " if sid == "Sched." else ", "
        anchor = f"#{item['anchor']}" if item["anchor"] else ""
        out.append(section(f"{sid}, Sec. {item['sid']}", item["heading"], lines, f"{cite}{joiner}§ {item['sid']}", url + anchor))
    return title, out, url, sid


def build(source, out):
    corpus = Corpus(out, "us-de-constitution", "Delaware Constitution", SOURCE)
    articles = []
    for path in sorted(Path(source).glob("constitution-*.html"), key=lambda p: int(p.stem.split("-")[1])):
        number = path.stem.split("-")[1]
        parsed = parse_page(path.read_text(encoding="utf-8", errors="replace"), number)
        if parsed:
            title, items, url, sid = parsed
            key = "00" if sid == "Preamble" else "99" if sid == "Sched." else f"{arabic(sid.split()[1]):02d}"
            articles.append((key, title, items, url))
    add_articles(corpus, "constitution", "Delaware Constitution", articles, "Delaware", SITE)
    return corpus.finish({"attribution": "Constitution of the State of Delaware, from the Delaware Code Online (delcode.delaware.gov)."})


SAMPLES = [
    ("Del. Const. art. I, § 5", "any citizen may freely speak, write and print on any subject"),
    ("Del. Const. art. I, § 21", "Equality of rights under the law shall not be denied or abridged on account of"),
]
MIN_SECTIONS = 160
