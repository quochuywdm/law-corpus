"""Iowa Constitution from the Legislative Services Agency's codified PDF (linked as "Iowa Constitution - Codified" on legis.iowa.gov/law/statutory/constitution).

The PDF is read with pdftotext -bbox-layout, which gives each line's position and height: the law is set in 9-point type and the amendment and Code notes in 6-point type, so the notes are left out by size.
A paragraph starts on an indented line; centred lines are article and subarticle headings. Superseded, repealed and omitted sections ("[* * *]") are left out when they have no text.
"""
import html
import re
import subprocess
from pathlib import Path

from ..fmt import Corpus, Group
from .common import add_articles, fetch as polite, heading_case, pdftotext, section

INDEX = "https://www.legis.iowa.gov/law/statutory/constitution"
SITE = "https://www.legis.iowa.gov"
SOURCE = "https://www.legis.iowa.gov/law/statutory/constitution (Iowa Legislative Services Agency, codified Iowa Constitution)"
CODIFIED_LINK = re.compile(r'href="([^"]+\.pdf)"[^>]*>\s*Iowa Constitution - Codified', re.IGNORECASE)
LINE = re.compile(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', re.DOTALL)
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)" yMax="[\d.]+">(.*?)</word>', re.DOTALL)
HEAD = re.compile(r"^(?:Section|Sec\.)\s+(\d+[A-Z]?)\.\s+(.*)$")
# The codified text marks omitted words "[* * *]"; a section that is only that mark has no text.
OMITTED = re.compile(r"\[[\s*]+\]")
GONE = re.compile(r"^(\[…\]|Repealed by Amendment \d+ \(\d{4}\)\.?|\[Repealed\])$")
ORDINAL = {"1ST": ("1st", "1st"), "2ND": ("2nd", "2d")}


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "constitution.bbox.html"
    if target.exists():
        return
    page = polite(INDEX, delay=1).decode("utf-8", errors="replace")
    link = CODIFIED_LINK.search(page)
    if not link:
        raise RuntimeError("no link to the codified Iowa Constitution")
    url = link.group(1) if link.group(1).startswith("http") else SITE + link.group(1)
    pdf = dest / "constitution.pdf"
    polite(url, pdf, delay=1)
    try:
        subprocess.run([pdftotext(), "-bbox-layout", str(pdf), str(target)], check=True, capture_output=True)
    finally:
        pdf.unlink(missing_ok=True)
    (dest / "url.txt").write_text(url + "\n")


def words_text(inner):
    """The words of a line; small capitals come as separate boxes that touch, so touching boxes are joined without a space."""
    out, last = "", None
    for x0, x1, word in WORD.findall(inner):
        word = html.unescape(word)
        if last is not None:
            out += "" if float(x0) - last < 0.8 else " "
        out += word
        last = float(x1)
    return out


def lines(bbox):
    """Yields (x, words) for each 9-point line from the preamble on; running heads and notes are smaller."""
    started = False
    for x0, y0, x1, y1, inner in LINE.findall(bbox):
        words = words_text(inner).strip()
        if not started:
            started = words.startswith("Preamble.")
            if not started:
                continue
        if float(y1) - float(y0) < 8.5 or not words:
            continue
        yield float(x0), words


def parse(bbox, url):
    paragraphs = []
    for x, words in lines(bbox):
        if x > 150:
            paragraphs.append(("head", words))
        elif x > 68 or not paragraphs or paragraphs[-1][0] == "head":
            paragraphs.append(("para", words))
        else:
            paragraphs[-1] = ("para", paragraphs[-1][1] + " " + words)
    articles, preamble, current, ordinal = [], [], None, None
    expect_name = False
    for kind, words in paragraphs:
        if kind == "head":
            words = words.rstrip("*").strip()
            found = re.match(r"^ARTICLE ([IVX]+)\.$", words)
            if found:
                articles.append({"art": found.group(1), "name": "", "items": []})
                ordinal, current, expect_name = None, None, True
                continue
            if not articles:
                continue
            if expect_name:
                articles[-1]["name"] = heading_case(words.rstrip(". "))
                expect_name = False
                continue
            found = re.match(r"^(1ST|2ND)\.\s*(.*)$", words)
            if found:
                ordinal = ORDINAL[found.group(1)]
                articles[-1]["items"].append(Group(f"{ordinal[0]}. {heading_case(found.group(2).rstrip('. '))}"))
                current = None
            continue
        words = re.sub(r"\s+([,.;:])", r"\1", words)
        if not articles:
            preamble.append(re.sub(r"^Preamble\.\s*", "", words).replace("*", ""))
            continue
        found = HEAD.match(words)
        if found:
            sid, rest = found.groups()
            # The catchword runs to the first full stop that ends a phrase; the law starts after it.
            parts = re.split(r"(?<=\.)\s+(?=[A-Z“\"(\[])", rest, maxsplit=1)
            heading, body = (parts[0], parts[1]) if len(parts) == 2 else (rest, "")
            current = {"sid": sid, "ordinal": ordinal, "heading": heading.replace("*", "").rstrip("."), "lines": [body] if body else []}
            articles[-1]["items"].append(current)
        elif current is not None:
            current["lines"].append(words)
    out = [("00", "Preamble", [section("Preamble", "", preamble, "Iowa Const. pmbl.", url)], url)] if preamble else []
    for n, article in enumerate(articles, 1):
        art = article["art"]
        items = []
        for item in article["items"]:
            if isinstance(item, Group):
                items.append(item)
                continue
            body = [OMITTED.sub("[…]", line).replace("*", "").strip() for line in item["lines"]]
            body = [line for line in body if line and not GONE.match(line)]
            if not body:
                continue
            sid, part = item["sid"], item["ordinal"]
            sid_label = f"Art. {art}, {part[0]}, Sec. {sid}" if part else f"Art. {art}, Sec. {sid}"
            cite = f"Iowa Const. art. {art}, {part[1]}, § {sid}" if part else f"Iowa Const. art. {art}, § {sid}"
            items.append(section(sid_label, item["heading"], body, cite, url))
        while items and isinstance(items[-1], Group):
            items.pop()
        out.append((f"{n:02d}", f"Article {art}. {article['name']}".rstrip(". "), items, url))
    return out


def build(source, out):
    corpus = Corpus(out, "us-ia-constitution", "Iowa Constitution", SOURCE)
    source = Path(source)
    url_file = source / "url.txt"
    url = url_file.read_text().strip() if url_file.exists() else INDEX
    bbox = (source / "constitution.bbox.html").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Iowa Constitution", parse(bbox, url), "Iowa", url)
    return corpus.finish({"attribution": "Constitution of the State of Iowa (codified), from the Iowa Legislative Services Agency (legis.iowa.gov)."})


SAMPLES = [
    ("Iowa Const. art. I, § 7", "Every person may speak, write, and publish his sentiments on all subjects"),
    ("Iowa Const. art. I, § 1A", "The right of the people to keep and bear arms shall not be infringed"),
]
MIN_SECTIONS = 135
