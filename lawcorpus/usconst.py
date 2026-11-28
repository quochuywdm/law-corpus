"""The Constitution of the United States, from the National Archives' transcriptions (archives.gov/founding-docs).

Three pages: the Constitution (Preamble and Articles), the Bill of Rights (Amendments I–X) and Amendments XI–XXVII.
The transcription keeps the original text; where a later amendment changed a passage, the page links it, and a "(Changed by Amendment …)" line follows that paragraph here.
Ratification dates, notes and the signatures are left out.
"""
import html
import re
from pathlib import Path

from .fmt import Corpus, Group, Section
from .states.common import get, text

SITE = "https://www.archives.gov/founding-docs/"
PAGES = {"constitution": "constitution-transcript", "bill-of-rights": "bill-of-rights-transcript", "amendments": "amendments-11-27"}
SOURCE = "https://www.archives.gov/founding-docs (U.S. National Archives transcription)"
TOKEN = re.compile(r"<h([234])[^>]*>(.*?)</h\1>|<p\b([^>]*)>(.*?)</p>", re.DOTALL)
CHANGED = re.compile(r'href="/founding-docs/amendments-11-27#toc-amendment-([a-z]+)"')


def fetch(dest):
    Path(dest).mkdir(parents=True, exist_ok=True)
    for name, page in PAGES.items():
        get(SITE + page, Path(dest) / f"{name}.html", delay=1)


def body(page):
    """The transcription itself, without the site's menus and footer."""
    start = page.find("<h1>")
    end = page.find("On This Page", start)
    return page[start:end if end > 0 else len(page)]


def constitution(page):
    items, current = [], None
    article = ""
    url = SITE + PAGES["constitution"]
    for level, head, attrs, para in TOKEN.findall(body(page)):
        if head:
            name = text(head).rstrip(".")
            found = re.match(r"^Article\.?\s+([IVX]+)$", name)
            if found:
                article = found.group(1)
                items.append(Group(f"Article {article}"))
                current = {"sid": f"Art. {article}", "cite": f"U.S. Const. art. {article}", "url": f"{url}#{roman(article)}", "lines": []}
                items.append(current)
                continue
            found = re.match(r"^Section\.?\s+(\d+)$", name)
            if found and article:
                n = found.group(1)
                if items and isinstance(items[-1], dict) and not items[-1]["lines"]:
                    items.pop()  # an Article heading with sections has no text of its own
                current = {"sid": f"Art. {article}, Sec. {n}", "cite": f"U.S. Const. art. {article}, § {n}", "url": f"{url}#{roman(article)}-{n}", "lines": []}
                items.append(current)
            continue
        line = text(para)
        if not line:
            continue
        if line.startswith("We the People"):
            items.append({"sid": "Preamble", "cite": "U.S. Const. pmbl.", "url": url, "lines": [line]})
            continue
        if current is None:
            continue
        # After Article VII's ratification sentence come notes on the parchment and the signatures, which are not law.
        if current["sid"] == "Art. VII" and current["lines"]:
            break
        current["lines"].append(line)
        for amendment in dict.fromkeys(CHANGED.findall(para)):
            current["lines"].append(f"(Changed by Amendment {amendment.upper()}.)")
    return items


def roman(numeral):
    values = {"I": 1, "V": 5, "X": 10}
    total = 0
    for i, ch in enumerate(numeral):
        v = values[ch]
        total += -v if i + 1 < len(numeral) and values[numeral[i + 1]] > v else v
    return total


def amendments(page, page_name):
    items, current, amendment = [], None, ""
    url = SITE + PAGES[page_name]
    for level, head, attrs, para in TOKEN.findall(body(page)):
        if head:
            name = text(head).rstrip(".")
            found = re.match(r"^AMENDMENT\s+([IVX]+)$", name, re.IGNORECASE)
            if found:
                amendment = found.group(1).upper()
                anchor = f"amendment{amendment}" if page_name == "bill-of-rights" else amendment.lower()
                items.append(Group(f"Amendment {amendment}"))
                current = {"sid": f"Amend. {amendment}", "cite": f"U.S. Const. amend. {amendment}", "url": f"{url}#{anchor}", "lines": []}
                items.append(current)
                continue
            found = re.match(r"^Section\s+(\d+)$", name)
            if found and amendment:
                n = found.group(1)
                if items and isinstance(items[-1], dict) and not items[-1]["lines"]:
                    items.pop()
                current = {"sid": f"Amend. {amendment}, Sec. {n}", "cite": f"U.S. Const. amend. {amendment}, § {n}", "url": f"{url}#{amendment.lower()}{n}", "lines": []}
                items.append(current)
            continue
        if current is None:
            continue
        line = text(para)
        # Ratification dates ("smaller" paragraphs), notes and footnotes are the Archives' own words.
        if not line or "smaller" in attrs or line.startswith(("Note:", "*", "The Preamble", "The Conventions")):
            continue
        # The page ends with links back to the other pages, which are not part of the text.
        if line.startswith(("Back to", "Return to", "Amendments 11-27")):
            break
        current["lines"].append(line)
    return items


def to_items(raw):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
        elif item["lines"]:
            out.append(Section(item["sid"], "", item["lines"], item["cite"], item["url"]))
    return out


def build(source, out):
    corpus = Corpus(out, "us-constitution", "Constitution of the United States", SOURCE)
    pages = {name: (Path(source) / f"{name}.html").read_text(encoding="utf-8", errors="replace") for name in PAGES}
    corpus.add("constitution", "Constitution of the United States: Preamble and Articles",
               {"title": "Constitution of the United States: Preamble and Articles", "source": SITE + PAGES["constitution"]},
               to_items(constitution(pages["constitution"])), label="Constitution", extent="United States")
    corpus.add("amendments", "Constitution of the United States: Amendments",
               {"title": "Constitution of the United States: Amendments", "source": SITE + PAGES["bill-of-rights"]},
               to_items(amendments(pages["bill-of-rights"], "bill-of-rights") + amendments(pages["amendments"], "amendments")),
               label="Amendments", extent="United States")
    return corpus.finish({"attribution": "Constitution of the United States, transcription by the U.S. National Archives (public domain)."})


SAMPLES = [
    ("U.S. Const. amend. XIV, § 1", "equal protection of the laws"),
    ("U.S. Const. art. I, § 8", "To regulate Commerce"),
    ("U.S. Const. amend. I", "freedom of speech"),
]
MIN_SECTIONS = 70
