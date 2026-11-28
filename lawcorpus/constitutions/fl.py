"""Florida Constitution from the Florida Senate's one-page copy (flsenate.gov/Laws/Constitution).

Each article is a div.Article and each section a div.Section with SectionNumber, CatchlineText and SectionBody, as in the Florida Statutes pages.
The History and Note divs and the footnote numbers are editorial and left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus
from ..states.common import text
from .common import add_articles, arabic, drop_divs, fetch as polite, heading_case, html_lines, section

PAGE = "https://www.flsenate.gov/Laws/Constitution"
SOURCE = "https://www.flsenate.gov/Laws/Constitution (The Florida Senate)"
ARTICLE = re.compile(r'<div class="Article">')
SECTION = re.compile(r'<div class="Section">')
REFERENCE = re.compile(r'<span class="Reference">.*?</span>', re.DOTALL)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "constitution.html"
    if target.exists():
        return
    page = polite(PAGE, delay=2)
    if b'class="Section"' not in page:
        raise RuntimeError("the Florida Constitution page has no sections")
    target.write_bytes(page)


def sections(chunk, art):
    starts = [m.start() for m in SECTION.finditer(chunk)] + [len(chunk)]
    for begin, end in zip(starts, starts[1:]):
        part = REFERENCE.sub("", chunk[begin:end])
        number = re.search(r'<a name="(A\w+)">SECTION\s+([0-9A-Za-z-]+)\.?</a>', part)
        if not number:
            continue
        anchor, sid = number.groups()
        catch = re.search(r'class="CatchlineText">(.*?)</span>', part, re.DOTALL)
        body = part.split('<span class="SectionBody">', 1)
        lines = html_lines(drop_divs(body[1], ["History", "Note"])) if len(body) > 1 else []
        # A repealed section keeps its number and history but no text.
        if not lines:
            continue
        yield section(f"Art. {art}, Sec. {sid}", text(catch.group(1)) if catch else "", lines, f"Fla. Const. art. {art}, § {sid}", f"{PAGE}#{anchor}")


def parse(page):
    # The constitution is a document embedded in the site's page; the site footer after it is not law.
    page = page.split("<footer", 1)[0]
    articles = []
    pre = re.search(r'<div class="Preamble">(.*?)</div>', page, re.DOTALL)
    if pre:
        lines = [line for line in html_lines(pre.group(1)) if line.upper() != "PREAMBLE"]
        articles.append(("00", "Preamble", [section("Preamble", "", lines, "Fla. Const. pmbl.", PAGE)], PAGE))
    starts = [m.start() for m in ARTICLE.finditer(page)] + [len(page)]
    for begin, end in zip(starts, starts[1:]):
        chunk = page[begin:end]
        number = re.search(r'<div class="ArticleNumber">(?:<a name="A\d+">)?\s*ARTICLE\s+([IVXL]+)', chunk)
        if not number:
            continue
        art = number.group(1)
        name = re.search(r'<div class="ArticleName">(.*?)</div>', chunk, re.DOTALL)
        heading = f"Article {art}" + (f". {heading_case(text(name.group(1)))}" if name else "")
        anchor = re.search(r'<a name="(A\d+)"', chunk)
        url = f"{PAGE}#{anchor.group(1)}" if anchor else PAGE
        articles.append((f"{arabic(art):02d}", heading, list(sections(chunk, art)), url))
    return articles


def build(source, out):
    corpus = Corpus(out, "us-fl-constitution", "Florida Constitution", SOURCE)
    page = (Path(source) / "constitution.html").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Florida Constitution", parse(page), "Florida", PAGE)
    return corpus.finish({"attribution": "Constitution of the State of Florida, from the Florida Senate (flsenate.gov)."})


SAMPLES = [
    ("Fla. Const. art. I, § 2", "All natural persons, female and male alike, are equal before the law"),
    ("Fla. Const. art. I, § 4", "Every person may speak, write and publish sentiments on all subjects"),
]
MIN_SECTIONS = 170
