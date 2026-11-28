"""Minnesota Constitution from the Revisor of Statutes' one-page copy (revisor.mn.gov/constitution/).

Each article is a div.article with its number and name in h2 tags; each section is a div.section whose h3 holds "Sec. 3." and a headnote.
The amendment notes in div.note ("[Amended, November 8, 1988]") are left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus
from ..states.common import text
from .common import add_articles, arabic, div_end, drop_divs, fetch as polite, heading_case, html_lines, section

PAGE = "https://www.revisor.mn.gov/constitution/"
SOURCE = "https://www.revisor.mn.gov/constitution/ (Minnesota Office of the Revisor of Statutes)"
ARTICLE = re.compile(r'<div class="article" id="article_(\d+)">')
SECTION = re.compile(r'<div class="section" id="(section_[0-9A-Za-z_]+)">')


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "constitution.html"
    if target.exists():
        return
    page = polite(PAGE, delay=2)
    if b'class="section"' not in page:
        raise RuntimeError("the Minnesota Constitution page has no sections")
    target.write_bytes(page)


def sections(chunk, art):
    for match in SECTION.finditer(chunk):
        # A repealed section is bare text between two section divs, so a section ends where its own div closes.
        part = chunk[match.start():div_end(chunk, match.start())]
        anchor = SECTION.match(part).group(1)
        head = re.search(r'<h3 class="section_no">(.*?)</h3>', part, re.DOTALL)
        if not head:
            continue
        note = re.search(r'<span class="headnote">(.*?)</span>', head.group(1), re.DOTALL)
        number = re.search(r"(?:Section|Sec\.)\s*([0-9]+[A-Za-z]?)", text(head.group(1)))
        if not number:
            continue
        sid = number.group(1)
        lines = html_lines(drop_divs(part[head.end():], ["note"]))
        if not lines:
            continue
        yield section(f"Art. {art}, Sec. {sid}", text(note.group(1)) if note else "", lines, f"Minn. Const. art. {art}, § {sid}", f"{PAGE}#{anchor}")


def parse(page):
    page = page.split("<footer", 1)[0]
    articles = []
    pre = re.search(r"<h2>\s*Preamble\s*</h2>(.*?)<div", page, re.DOTALL)
    if pre:
        articles.append(("00", "Preamble", [section("Preamble", "", html_lines(pre.group(1)), "Minn. Const. pmbl.", PAGE)], PAGE))
    starts = [m.start() for m in ARTICLE.finditer(page)] + [len(page)]
    for begin, end in zip(starts, starts[1:]):
        chunk = page[begin:end]
        number = re.search(r"<h2>\s*ARTICLE\s+([IVXL]+)\s*</h2>", chunk)
        if not number:
            continue
        art = number.group(1)
        name = re.search(r'<h2 class="header">(.*?)</h2>', chunk, re.DOTALL)
        heading = f"Article {art}" + (f". {heading_case(text(name.group(1)))}" if name else "")
        anchor = ARTICLE.match(chunk).group(1)
        articles.append((f"{arabic(art):02d}", heading, list(sections(chunk, art)), f"{PAGE}#article_{anchor}"))
    return articles


def build(source, out):
    corpus = Corpus(out, "us-mn-constitution", "Minnesota Constitution", SOURCE)
    page = (Path(source) / "constitution.html").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Minnesota Constitution", parse(page), "Minnesota", PAGE)
    return corpus.finish({"attribution": "Constitution of the State of Minnesota, from the Minnesota Office of the Revisor of Statutes (revisor.mn.gov)."})


SAMPLES = [
    ("Minn. Const. art. I, § 3", "all persons may freely speak, write and publish their sentiments on all subjects"),
    ("Minn. Const. art. I, § 2", "No member of this state shall be disfranchised"),
]
MIN_SECTIONS = 110
