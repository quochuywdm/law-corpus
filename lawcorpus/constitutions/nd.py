"""North Dakota Constitution from the Legislative Branch's article PDFs (ndlegis.gov/constit/a01.pdf), all linked from ndlegis.gov/constitution.

Each PDF is turned into text with poppler's pdftotext -layout when it is downloaded; a section starts with a "Section 4." line and has no catchline.
"Page No." footers are dropped; repealed sections and the Enabling Act (a federal law) are left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus
from .common import add_articles, arabic, fetch as polite, heading_case, pdf_to_text, section

INDEX = "https://ndlegis.gov/constitution"
SITE = "https://ndlegis.gov/constit/"
SOURCE = "https://ndlegis.gov/constitution (North Dakota Legislative Branch)"
PDF_LINK = re.compile(r'href="(?:https://ndlegis\.gov)?/constit/([a-z0-9_]+)\.pdf"')
FOOTER = re.compile(r"^\s*Page No\. \d+\s*$")
HEAD = re.compile(r"^(\s*)Section (\d+(?:\.\d+)?)\.(?:\s+(.*))?$")
ITEM = re.compile(r"^(\d+\.|[a-z]\.|\(\d+\)|\([a-z]{1,4}\))\s")
GONE = re.compile(r"^(Repealed|Superseded|Reserved)\b[^.]*\.?$", re.IGNORECASE)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = polite(INDEX, delay=1).decode("utf-8", errors="replace")
    for name in dict.fromkeys(PDF_LINK.findall(index)):
        if name == "theenablingact":
            continue
        target = dest / f"{name}.txt"
        if target.exists():
            continue
        pdf = dest / f"{name}.pdf"
        polite(f"{SITE}{name}.pdf", pdf, delay=1)
        pdf_to_text(pdf, target, "-layout")


def join(lines):
    """Joins wrapped lines into paragraphs, for both layouts the PDFs use.

    Most paragraphs indent their first line and wrap to the margin; numbered items ("1. …") instead hang, with their wrapped lines indented further.
    """
    out, hanging, first = [], False, 0
    for line in lines:
        indent, words = len(line) - len(line.lstrip()), line.strip()
        if not out or ITEM.match(words):
            new = True
        elif hanging:
            new = indent <= first and (indent >= 3 or out[-1].endswith((".", ":", ";")))
        else:
            new = indent >= 3
        if new:
            out.append(words)
            hanging, first = bool(ITEM.match(words)), indent
        else:
            out[-1] += " " + words
    return [re.sub(r"\s{2,}", " ", line) for line in out]


def parse(raw, name):
    lines = [line.rstrip() for line in raw.replace("\f", "\n").splitlines() if not FOOTER.match(line)]
    titles = [line.strip() for line in lines if line.strip()][:2]
    url = f"{SITE}{name}.pdf"
    found = re.match(r"^ARTICLE ([IVXL]+)$", titles[0]) if titles else None
    if found:
        art = found.group(1)
        sid, cite, joiner = f"Art. {art}", f"N.D. Const. art. {art}", ", "
        heading = f"Article {art}. {heading_case(titles[1])}" if len(titles) > 1 else f"Article {art}"
        key = f"{arabic(art):02d}"
        skip = 2
    elif titles and titles[0] == "PREAMBLE":
        sid, cite, heading, key, skip = "Preamble", "N.D. Const. pmbl.", "Preamble", "00", 1
    elif titles and titles[0] == "TRANSITION SCHEDULE":
        sid, cite, joiner, heading, key, skip = "Trans. Sched.", "N.D. Const. trans. sched.", " ", "Transition Schedule", "99", 1
    else:
        return None
    intro, current, items = [], None, []
    body = [line for line in lines if line.strip()][skip:]
    for line in body:
        found = HEAD.match(line)
        if found:
            current = {"sid": found.group(2), "lines": [found.group(1) + found.group(3)] if found.group(3) else []}
            items.append(current)
            continue
        (current["lines"] if current is not None else intro).append(line)
    paragraphs = join(intro)
    for item in items:
        item["lines"] = join(item["lines"])
    out = []
    if sid == "Preamble":
        return key, heading, [section("Preamble", "", paragraphs, cite, url)], url
    # The schedule opens with "Sections 1 to 25. Repealed.", which is a note, not law.
    paragraphs = [line for line in paragraphs if not re.match(r"^Sections? [0-9 ,toand]+\. Repealed\.$", line)]
    if paragraphs:
        out.append(section(sid, "", paragraphs, cite, url))
    for item in items:
        text_lines = item["lines"]
        if not text_lines or len(text_lines) == 1 and GONE.match(text_lines[0]):
            continue
        out.append(section(f"{sid}, Sec. {item['sid']}", "", text_lines, f"{cite}{joiner}§ {item['sid']}", url))
    return key, heading, out, url


def build(source, out):
    corpus = Corpus(out, "us-nd-constitution", "North Dakota Constitution", SOURCE)
    articles = []
    for path in Path(source).glob("*.txt"):
        parsed = parse(path.read_text(encoding="utf-8", errors="replace"), path.stem)
        if parsed:
            articles.append(parsed)
    add_articles(corpus, "constitution", "North Dakota Constitution", sorted(articles, key=lambda a: a[0]), "North Dakota", INDEX)
    return corpus.finish({"attribution": "Constitution of North Dakota, from the North Dakota Legislative Branch (ndlegis.gov)."})


SAMPLES = [
    ("N.D. Const. art. I, § 4", "Every man may freely write, speak and publish his opinions on all subjects"),
    ("N.D. Const. art. I, § 1", "All individuals are by nature equally free and independent"),
]
MIN_SECTIONS = 155
