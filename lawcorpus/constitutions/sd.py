"""South Dakota Constitution from the Legislature's statute API, which serves it as title 0N (sdlegislature.gov/api/Statutes/Constitution/<article>).

One request returns an article as HTML documents joined by <hr>: the article's own page (its name and contents list, or its whole text when it has no sections), then one page per section starting "§ 3. Catchline.".
The "History:" line after each section is editorial and left out; articles II and XXII have no sections and become one block each.
"""
import json
import re
import urllib.error
from pathlib import Path

from ..fmt import Corpus
from ..states.common import text
from .common import add_articles, fetch as polite, heading_case, html_lines, roman, section

API = "https://sdlegislature.gov/api/Statutes/Constitution/{key}"
PAGE = "https://sdlegislature.gov/Constitution/{key}"
SOURCE = "https://sdlegislature.gov/Constitution (South Dakota Legislature)"
LAST_ARTICLE = 40
SECTION_START = re.compile(r"^§\s*(\d+[A-Za-z]?)\.\s*(.*)$")
GONE = re.compile(r"^\[?(Repealed|Superseded|Omitted|Rejected)\b[^\]]*\]?\.?$")


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for key in ["Preamble"] + [str(n) for n in range(1, LAST_ARTICLE + 1)]:
        target = dest / f"{key}.json"
        if target.exists():
            continue
        try:
            data = polite(API.format(key=key), delay=1)
        except urllib.error.HTTPError as error:
            # Articles are numbered without gaps, so the first number the API does not know is the end.
            if error.code == 404:
                break
            print(f"article {key}: {error}")
            continue
        if b'"Html":"' in data:
            target.write_bytes(data)


def documents(page):
    return [doc for doc in re.split(r"<hr\b[^>]*>", page or "") if doc.strip()]


def catchline(doc):
    """The section's catchline from the page title, which both page styles carry."""
    found = re.search(r'<meta property="og:title" content="SD 0N-[0-9A-Z-]+ - (.*?)"', doc) or re.search(r"<title>0N-[0-9A-Z-]+ (.*?)</title>", doc, re.DOTALL)
    return text(found.group(1)) if found else ""


def body(lines):
    out = []
    for line in lines:
        if line.startswith("History:"):
            break
        out.append(line)
    return out


def article_items(data, n):
    art = roman(n)
    docs = documents(data.get("Html"))
    if not docs:
        return "", []
    head = html_lines(docs[0])
    name = data.get("CatchLine", "").strip()
    items = []
    for doc in docs[1:]:
        lines = html_lines(doc)
        first = next((i for i, line in enumerate(lines) if SECTION_START.match(line)), None)
        if first is None:
            continue
        found = SECTION_START.match(lines[first])
        sid, rest = found.groups()
        catch = catchline(doc)
        prefix = catch.rstrip(". ")
        if prefix and rest.startswith(prefix):
            # The page title can cut a long catchline short, so the catchline in the text runs to its own full stop.
            end = rest.find(". ", len(prefix) - 1)
            end = len(prefix) if end < 0 or end - len(prefix) > 80 else end
            catch, rest = rest[:end], rest[end:].lstrip(". ").strip()
        lines = body([rest] + lines[first + 1:] if rest else lines[first + 1:])
        # A repealed section keeps only its number, catchline and a note like "Repealed by SL 1895, ch 36".
        if not lines or len(lines) == 1 and GONE.match(lines[0]):
            continue
        items.append(section(f"Art. {art}, Sec. {sid}", catch, lines, f"S.D. Const. art. {art}, § {sid}", PAGE.format(key=f"{n}-{sid}")))
    if not items:
        # An article with no sections has its text on its own page, after "ARTICLE II" and its name.
        lines = [line for line in body(head) if not re.match(r"^(0N-\d+\b|ARTICLE [IVXL]+$)", line) and line.upper() != name.upper()]
        if lines and not (len(lines) == 1 and GONE.match(lines[0])):
            items.append(section(f"Art. {art}", "", lines, f"S.D. Const. art. {art}", PAGE.format(key=n)))
    return name, items


def preamble(data):
    docs = documents(data.get("Html"))
    lines = [line for line in body(html_lines(docs[0])) if line.upper() != "PREAMBLE"] if docs else []
    return [section("Preamble", "", lines, "S.D. Const. pmbl.", PAGE.format(key="Preamble"))] if lines else []


def build(source, out):
    corpus = Corpus(out, "us-sd-constitution", "South Dakota Constitution", SOURCE)
    source = Path(source)
    articles = []
    if (source / "Preamble.json").exists():
        articles.append(("00", "Preamble", preamble(json.loads((source / "Preamble.json").read_text(encoding="utf-8"))), PAGE.format(key="Preamble")))
    for path in sorted(source.glob("[0-9]*.json"), key=lambda p: int(p.stem)):
        n = int(path.stem)
        name, items = article_items(json.loads(path.read_text(encoding="utf-8")), n)
        heading = f"Article {roman(n)}" + (f". {heading_case(name)}" if name else "")
        articles.append((f"{n:02d}", heading, items, PAGE.format(key=n)))
    add_articles(corpus, "constitution", "South Dakota Constitution", articles, "South Dakota", "https://sdlegislature.gov/Constitution")
    return corpus.finish({"attribution": "Constitution of the State of South Dakota, from the South Dakota Legislature (sdlegislature.gov)."})


SAMPLES = [
    ("S.D. Const. art. VI, § 5", "Every person may freely speak, write and publish on all subjects"),
    ("S.D. Const. art. VI, § 18", "No law shall be passed granting to any citizen, class of citizens or corporation, privileges or immunities"),
]
MIN_SECTIONS = 210
