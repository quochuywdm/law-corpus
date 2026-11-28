"""Wyoming Constitution from the Legislature's PDF of it as Title 97 (wyoleg.gov/statutes/compress/title97.pdf), turned into text with poppler's pdftotext -layout.

An article starts with "ARTICLE 1 - DECLARATION OF RIGHTS" and a section with an indented "Article 1, Section 8   Catchline." line; paragraphs are separated by blank lines.
Bracketed notes ("[Repealed.]", "[Superseded by …]") and the signatures after "Done in open convention" are left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus
from .common import add_articles, fetch as polite, heading_case, pdf_to_text, section

PDF = "https://wyoleg.gov/statutes/compress/title97.pdf"
SOURCE = "https://wyoleg.gov/StateStatutes/StatutesDownload (Wyoming Legislature, Title 97 Wyoming Constitution)"
ARTICLE = re.compile(r"^\s*ARTICLE (\d+) - (.+)$")
HEAD = re.compile(r"^\s+Article (\d+), Section (\d+[A-Za-z]?)\b\s*(.*)$")
NOTE = re.compile(r"\s*\[[^\]]*\]")


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "title97.txt"
    if target.exists():
        return
    pdf = dest / "title97.pdf"
    polite(PDF, pdf, delay=2)
    pdf_to_text(pdf, target, "-layout")


def parse(raw):
    lines = raw.replace("\f", "").splitlines()
    articles, current, block = [], None, []

    def flush():
        if current is not None and block:
            current["lines"].append(" ".join(block))
        block.clear()

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        i += 1
        if stripped.startswith("Done in open convention"):
            break
        found = ARTICLE.match(line)
        if found:
            flush()
            name = found.group(2).strip()
            # A long article name goes on in an indented capital line: "… PROMOTION OF HEALTH" / "AND MORALS; PUBLIC BUILDINGS".
            if i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and lines[i].strip() == lines[i].strip().upper() and not HEAD.match(lines[i]):
                name += " " + lines[i].strip()
                i += 1
            articles.append({"number": found.group(1), "name": heading_case(name), "items": []})
            current = None
            continue
        found = HEAD.match(line)
        if found and articles:
            flush()
            catch = found.group(3).strip()
            extra = 0
            # A long catchline wraps onto the next lines until its full stop; a blank line always ends it.
            while not catch.rstrip("]").rstrip().endswith(".") and extra < 4 and i < len(lines) and lines[i].strip() and not HEAD.match(lines[i]):
                catch += " " + lines[i].strip()
                i += 1
                extra += 1
            current = {"sid": found.group(2), "heading": NOTE.sub("", re.sub(r"\s{2,}", " ", catch)).strip(), "lines": []}
            articles[-1]["items"].append(current)
            continue
        if not stripped:
            flush()
            continue
        block.append(re.sub(r"\s{2,}", " ", stripped))
    flush()
    out = []
    for article in articles:
        n = article["number"]
        items = []
        for item in article["items"]:
            body = [line for line in item["lines"] if not re.fullmatch(r"\[[^\]]*\]", line)]
            if not body:
                continue
            items.append(section(f"Art. {n}, Sec. {item['sid']}", item["heading"], body, f"Wyo. Const. art. {n}, § {item['sid']}", PDF))
        out.append((f"{int(n):02d}", f"Article {n}. {article['name']}", items, PDF))
    return out


def build(source, out):
    corpus = Corpus(out, "us-wy-constitution", "Wyoming Constitution", SOURCE)
    raw = (Path(source) / "title97.txt").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Wyoming Constitution", parse(raw), "Wyoming", PDF)
    return corpus.finish({"attribution": "Constitution of the State of Wyoming, from the Wyoming Legislature (wyoleg.gov)."})


SAMPLES = [
    ("Wyo. Const. art. 1, § 20", "Every person may freely speak, write and publish on all subjects"),
    ("Wyo. Const. art. 1, § 2", "all members of the human race are equal"),
]
MIN_SECTIONS = 245
