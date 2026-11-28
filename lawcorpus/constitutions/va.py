"""Constitution of Virginia from the Legislative Information System's full-text page (law.lis.virginia.gov/constitutionfull/).

Articles are <h2> headings, sections are <h5>Section 8-A. Heading.</h5> followed by p.section-text paragraphs; the p.amendment notes are editorial and left out.
robots.txt asks for 10 seconds between requests, and the whole text is one request. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus
from ..states.common import text
from .common import add_articles, arabic, fetch as polite, section

SITE = "https://law.lis.virginia.gov"
PAGE = SITE + "/constitutionfull/"
SOURCE = "https://law.lis.virginia.gov/constitution (Virginia Legislative Information System)"
# Some sections are lists (<ul class="section-outline"><li>…</li>) instead of paragraphs.
TOKEN = re.compile(r"<h2\b[^>]*>(.*?)</h2>|<h5\b[^>]*>(.*?)</h5>|<(p|li)\b([^>]*)>(.*?)</\3>", re.DOTALL | re.IGNORECASE)
SCHEDULE = 13


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "constitution.html"
    if target.exists():
        return
    page = polite(PAGE, delay=10)
    if b"va_constitution" not in page:
        raise RuntimeError("the Virginia Constitution page has no text")
    target.write_bytes(page)


def parse(page):
    body = page.split("va_constitution", 1)[-1].split("footer-links", 1)[0]
    articles, current = [], None
    for h2, h5, _, attrs, para in TOKEN.findall(body):
        if h2:
            name = text(h2)
            found = re.match(r"^Article\s+([IVXL]+)\.?\s*(.*)$", name)
            if found:
                art, title = found.groups()
                number = arabic(art)
                article = {"key": f"{number:02d}", "heading": f"Article {art}. {title}".rstrip(". "), "sid": f"Art. {art}", "cite": f"Va. Const. art. {art}", "url": f"{SITE}/constitution/article{number}/", "items": [], "intro": []}
            elif name.startswith("Schedule"):
                article = {"key": f"{SCHEDULE:02d}", "heading": "Schedule", "sid": "Sched.", "cite": "Va. Const. sched.", "url": f"{SITE}/constitution/article{SCHEDULE}/", "items": [], "intro": []}
            else:
                continue
            articles.append(article)
            current = None
            continue
        if not articles:
            continue
        article = articles[-1]
        if h5:
            found = re.match(r"^Section\s+([0-9]+(?:-[A-Z])?)\.\s*(.*)$", text(h5))
            if not found:
                current = None
                continue
            sid, heading = found.groups()
            current = {"sid": sid, "heading": heading, "lines": []}
            article["items"].append(current)
            continue
        if "amendment" in attrs:
            continue
        line = text(para).replace("\u00a0", " ").strip()
        if not line:
            continue
        if current is None:
            # Article I opens with words of its own: "A DECLARATION OF RIGHTS made by the good people of Virginia…".
            article["intro"].append(line)
        else:
            current["lines"].append(line)
    out = []
    for article in articles:
        items = [section(article["sid"], "", article["intro"], article["cite"], article["url"])] if article["intro"] else []
        number = int(article["key"])
        for item in article["items"]:
            if not item["lines"]:
                continue
            sid = item["sid"]
            cite = f"{article['cite']} § {sid}" if article["sid"] == "Sched." else f"{article['cite']}, § {sid}"
            items.append(section(f"{article['sid']}, Sec. {sid}", item["heading"], item["lines"], cite, f"{SITE}/constitution/article{number}/section{sid}/"))
        out.append((article["key"], article["heading"], items, article["url"]))
    return out


def build(source, out):
    corpus = Corpus(out, "us-va-constitution", "Constitution of Virginia", SOURCE)
    page = (Path(source) / "constitution.html").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Constitution of Virginia", parse(page), "Virginia", SITE + "/constitution/")
    return corpus.finish({"attribution": "Constitution of Virginia, from the Virginia Legislative Information System (law.lis.virginia.gov)."})


SAMPLES = [
    ("Va. Const. art. I, § 12", "any citizen may freely speak, write, and publish his sentiments on all subjects"),
    ("Va. Const. art. I, § 1", "all men are by nature equally free and independent"),
]
MIN_SECTIONS = 105
