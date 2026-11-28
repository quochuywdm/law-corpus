"""Code of Federal Regulations, from the eCFR's full-title XML (ecfr.gov/api/versioner/v1/full/<date>/title-N.xml), public domain.

One file per part. A part is a DIV5; subparts (DIV6) and subject groups (DIV7) become group lines; each section is a DIV8 with a "§ 1604.10   Catchline." HEAD, and appendices (DIV9) are kept as sections named after the appendix.
Amendment citations (CITA), authority and source notes, editorial and effective-date notes are left out so the text is the regulation itself.
"""
import gzip
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from .fmt import Corpus, Group, Section

API = "https://www.ecfr.gov/api/versioner/v1/"
SOURCE = "https://www.ecfr.gov (Electronic Code of Federal Regulations, Office of the Federal Register)"
AGENT = "law-corpus/1.0 (+https://github.com/zauberberglab/law-corpus)"
SKIP = {"CITA", "AUTH", "SOURCE", "EDNOTE", "EFFDNOT", "SECAUTH", "CROSSREF", "APPRO"}
LINE_TAGS = {"P", "FP", "LI", "HD1", "HD2", "HD3", "HED", "NOTE", "FTNT", "EXAMPLE", "PSPACE", "TCAP", "CAPTION", "BCAP"}
SPACES = re.compile(r"\s+")
# Indented paragraph variants ("P-1", "FP-2", "FP1-2", "FP-DASH") are paragraphs too.
PARAGRAPH_VARIANT = re.compile(r"^F?P[-0-9]")


def line_tag(tag):
    return tag in LINE_TAGS or bool(PARAGRAPH_VARIANT.match(tag))


def download(url, tries=3):
    """The eCFR API answers only to clients that accept compression."""
    last = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(request, timeout=600) as response:
                data = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
            time.sleep(2)
            return data
        except Exception as error:
            last = error
            time.sleep(10 * (attempt + 1))
    raise last


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    titles = json.loads(download(API + "titles.json"))
    date = titles["meta"]["date"]
    for title in titles["titles"]:
        if title.get("reserved"):
            continue
        n = title["number"]
        target = dest / f"title-{n}.xml"
        if not target.exists():
            target.write_bytes(download(f"{API}full/{date}/title-{n}.xml"))
    (dest / "date").write_text(date)


def clean(value):
    return SPACES.sub(" ", value or "").strip()


def element_lines(element):
    """The text lines of a section or appendix: one per paragraph, one per table row, editorial parts left out."""
    lines = []

    def walk(node):
        for child in node:
            tag = child.tag
            if tag in SKIP:
                continue
            if tag == "TR":
                cells = [clean("".join(cell.itertext())) for cell in child]
                if any(cells):
                    lines.append(" | ".join(cells))
            elif line_tag(tag) and not any(line_tag(sub.tag) or sub.tag in ("TABLE", "EXTRACT") for sub in child):
                line = clean("".join(part for part in itertext_skipping(child)))
                if line:
                    lines.append(line)
            else:
                walk(child)

    walk(element)
    return lines


def itertext_skipping(node):
    if node.tag in SKIP:
        return
    if node.text:
        yield node.text
    for child in node:
        yield from itertext_skipping(child)
        if child.tail:
            yield child.tail


def part_items(part, title):
    items = []

    def walk(node):
        for child in node:
            tag = child.tag
            if tag in ("DIV6", "DIV7"):
                head = clean("".join(child.findtext("HEAD") or ""))
                if head and "[Reserved]" not in head:
                    items.append(Group(head))
                walk(child)
            elif tag == "DIV8":
                sid = clean(child.get("N"))
                head = clean("".join(child.find("HEAD").itertext())) if child.find("HEAD") is not None else ""
                heading = re.sub(r"^§+\s*[^\s]+\s*", "", head).rstrip(".")
                lines = element_lines(child)
                lines = [line for line in lines if line != head]
                if sid and lines:
                    items.append(Section(sid, heading, lines, f"{title} C.F.R. § {sid}", f"https://www.ecfr.gov/current/title-{title}/section-{sid}"))
            elif tag == "DIV9":
                name = clean(child.get("N"))
                head = clean("".join(child.find("HEAD").itertext())) if child.find("HEAD") is not None else name
                lines = [line for line in element_lines(child) if line != head]
                part_number = clean(part.get("N"))
                if name and lines:
                    items.append(Section(name, head.split("—", 1)[1].strip() if "—" in head else "", lines,
                                         f"{title} C.F.R. pt. {part_number}, {name}", f"https://www.ecfr.gov/current/title-{title}/part-{part_number}"))
            elif tag.startswith("DIV"):
                walk(child)

    walk(part)
    while items and isinstance(items[-1], Group):
        items.pop()
    return items


def build(source, out):
    corpus = Corpus(out, "us-cfr", "Code of Federal Regulations", SOURCE)
    files = sorted(Path(source).glob("title-*.xml"), key=lambda p: int(p.stem.split("-")[1]))
    for path in files:
        title = path.stem.split("-")[1]
        title_name = ""
        # Parts are read one at a time so a big title (Title 40 is over 100 MB) never sits in memory whole.
        for event, element in ET.iterparse(path, events=("end",)):
            if element.tag == "HEAD" and not title_name:
                title_name = clean("".join(element.itertext()))
            if element.tag != "DIV5" or element.get("TYPE") != "PART":
                continue
            number = clean(element.get("N"))
            head = clean("".join(element.find("HEAD").itertext())) if element.find("HEAD") is not None else f"PART {number}"
            items = part_items(element, title)
            element.clear()
            if not any(isinstance(item, Section) for item in items):
                continue
            name = head.split("—", 1)[1].strip() if "—" in head else head
            doc_title = f"{title} CFR Part {number}: {name}"
            meta = {"title": doc_title, "cfr_title": title, "part": number, "source": f"https://www.ecfr.gov/current/title-{title}/part-{number}"}
            corpus.add(f"title-{title}/part-{number}", doc_title, meta, items, label=f"{title} CFR {number}", extent="United States")
    date = (Path(source) / "date").read_text().strip() if (Path(source) / "date").exists() else ""
    return corpus.finish({"attribution": f"Code of Federal Regulations, from the eCFR (ecfr.gov), current as of {date}; public domain." if date else "Code of Federal Regulations, from the eCFR (ecfr.gov); public domain."})


SAMPLES = [
    ("29 C.F.R. § 1604.10", "pregnancy, childbirth or related medical conditions"),
]
MIN_SECTIONS = 180000
