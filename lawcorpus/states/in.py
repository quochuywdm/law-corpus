"""Indiana Code from the General Assembly's bulk download (iga.in.gov/ic/<year>/<year>-Indiana-Code-html.zip), one HTML file per title.

Headings are flat divs, <div class="title|article|chapter|section" id="35-42-1-1"> holding span#ic_number and span#shortdescription, each followed by its <p> paragraphs; a section in two versions gets an id ending "-a", "-b". The closing "As added by P.L. …" lines are history and are left out.
iga.in.gov sends the file only to US addresses (others get the site's 691-byte app page), so fetch checks for a real zip. URL and format follow Vaquill-AI/open-us-law (Apache-2.0); they were not checked against a real file here.
"""
import re
import time
import zipfile
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://iga.in.gov"
ZIP_URL = SITE + "/ic/{year}/{year}-Indiana-Code-html.zip"
SOURCE = "https://iga.in.gov/laws/ic/downloads (Indiana General Assembly, Indiana Code bulk HTML)"
STRUCT = re.compile(r'<div class="(title|article|chapter|section)" id="([^"]+)"')
DESCRIPTION = re.compile(r'<span id="shortdescription"[^>]*>(.*?)</span>', re.DOTALL)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
LEVEL_WORD = re.compile(r"^(TITLE|ARTICLE|CHAPTER)\s+[0-9.A-Z]+\.?\s*", re.IGNORECASE)
# History and editor's notes close a section; a version note can sit anywhere.
HISTORY = re.compile(r"^(As added by|As amended by|Amended by|Formerly:|Repealed by|Pre-\d{4} Recodification)", re.IGNORECASE)
NOTE = re.compile(r"^Note: This version", re.IGNORECASE)
GONE = re.compile(r"^\(?(Repealed|Expired|Renumbered|Vacated|Reserved)\b", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest):
    """One request for a ~43 MB zip (the current edition, else last year's); under a minute from a US address."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.glob("*-Indiana-Code-html.zip")):
        return
    year = time.gmtime().tm_year
    for edition in (year, year - 1):
        url = ZIP_URL.format(year=edition)
        try:
            data = get(url, delay=1.0)
        except Exception as error:
            print(f"{url}: {error}")
            continue
        if data[:4] == b"PK\x03\x04":
            (dest / f"{edition}-Indiana-Code-html.zip").write_bytes(data)
            return
        print(f"{url}: not a zip ({len(data)} bytes); iga.in.gov sends the file only to US addresses")


def name_of(block):
    match = DESCRIPTION.search(block)
    name = LEVEL_WORD.sub("", text(match.group(1)) if match else "").rstrip(".")
    return title_case(name) if name.isupper() else name


def title_documents(page, year):
    """Yields (title, title name, article, article name, items) for each article of one title file."""
    marks = list(STRUCT.finditer(page))
    title = title_name = article = article_name = ""
    items = []
    for i, mark in enumerate(marks):
        kind, ident = mark.group(1), mark.group(2).strip()
        block = page[mark.start():marks[i + 1].start() if i + 1 < len(marks) else len(page)]
        if kind == "title":
            title, title_name = ident, name_of(block)
        elif kind == "article":
            if items:
                yield title, title_name, article, article_name, items
            article, article_name, items = ident.split("-")[-1], name_of(block), []
        elif kind == "chapter":
            name = name_of(block)
            items.append(Group(f"Chapter {ident.split('-')[-1]}" + (f". {name}" if name else "")))
        else:
            section = section_of(ident, name_of(block), block, year)
            if section:
                items.append(section)
    if items:
        yield title, title_name, article, article_name, items


def section_of(ident, heading, block, year):
    parts = ident.split("-")
    version = parts.pop() if len(parts) == 5 and re.fullmatch(r"[a-z]", parts[-1]) else ""
    sid = "-".join(parts)
    lines = [line for line in (text(p) for p in PARAGRAPH.findall(block)) if line and not NOTE.match(line)]
    while lines and HISTORY.match(lines[-1]):
        lines.pop()
    if GONE.match(heading) or not lines or all(GONE.match(line) for line in lines):
        return None
    # "Sec. 1. A person who …" repeats the section number that the block heading already gives.
    lines[0] = re.sub(r"^Sec\.\s*[0-9.]+\.\s*", "", lines[0])
    if version:
        heading = f"{heading} (version {version})".strip()
    url = f"{SITE}/laws/{year}/ic/titles/{parts[0]}#{sid}"
    return Section(sid, heading, [line for line in lines if line], f"Ind. Code § {sid}", url)


def title_pages(source):
    """(year, [(name, html)]) from the newest zip in source, or from title files already unpacked there."""
    zips = sorted(Path(source).glob("*-Indiana-Code-html.zip"))
    if zips:
        year = zips[-1].name.split("-", 1)[0]
        with zipfile.ZipFile(zips[-1]) as archive:
            names = sorted((n for n in archive.namelist() if n.lower().endswith(".html")), key=lambda n: natural(Path(n).stem))
            return year, [(n, archive.read(n).decode("utf-8", errors="replace")) for n in names]
    files = sorted(Path(source).rglob("*.html"), key=lambda p: natural(p.stem))
    return str(time.gmtime().tm_year), [(p.name, p.read_text(encoding="utf-8", errors="replace")) for p in files]


def build(source, out):
    corpus = Corpus(out, "us-in", "Indiana law", SOURCE)
    year, pages = title_pages(source)
    for _, page in pages:
        for title, title_name, article, article_name, items in title_documents(page, year):
            # A chapter heading with no section after it (all repealed) says nothing.
            items = [item for i, item in enumerate(items) if not (isinstance(item, Group) and (i + 1 == len(items) or isinstance(items[i + 1], Group)))]
            if not any(isinstance(i, Section) for i in items):
                continue
            doc_title = f"Indiana Code Title {title}" + (f" ({title_name})" if title_name else "") + f", Article {article}" + (f". {article_name}" if article_name else "")
            meta = {"title": doc_title, "title_number": title, "article": article, "source": f"{SITE}/laws/{year}/ic/titles/{title}"}
            corpus.add(f"title-{title}/art-{article}", doc_title, meta, items, label=f"Title {title} Article {article}", extent="Indiana")
    return corpus.finish({"attribution": "Indiana Code, from the Indiana General Assembly (iga.in.gov)."})


SAMPLES = [
    ("Ind. Code § 35-42-1-1", "knowingly or intentionally kills another human being"),
]
# Vaquill-AI/open-us-law found 83,148 section blocks with text in the 2026 file, repealed ones included; guessing a quarter are repealed leaves about 60,000, and 70% of that is 42,000. Not checked against a real file.
MIN_SECTIONS = 40000
