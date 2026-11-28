"""Michigan Compiled Laws from the Legislature's XML files, one per MCL chapter (legislature.mi.gov/documents/mcl/), which its data policy points crawlers to.

Each UTF-16 file nests acts (MCLStatuteInfo) and divisions around sections (MCLSectionInfo); a section's BodyText is escaped markup of <Paragraph-Number> and <P> paragraphs.
History, editor's notes and repealed sections are left out, and the policy allows one request per second. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, title_case

SITE = "https://www.legislature.mi.gov"
INDEX = SITE + "/documents/mcl/"
SOURCE = "https://www.legislature.mi.gov/documents/mcl/ (Michigan Legislative Service Bureau, MCL XML files)"
CHAPTER_FILE = re.compile(r"Chapter%20([0-9A-Za-z.]+)\.xml", re.IGNORECASE)
CONTAINERS = ("MCLStatuteInfo", "MCLDivisionInfo")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    listing = get(INDEX, delay=1.0).decode("utf-8", errors="replace")
    chapters = list(dict.fromkeys(CHAPTER_FILE.findall(listing)))
    print(f"{len(chapters)} chapter files listed, first: {chapters[:5]}")
    for name in chapters:
        target = dest / f"ch-{name}.xml"
        if target.exists():
            continue
        try:
            get(f"{INDEX}Chapter%20{name}.xml", target, delay=1.0)
        except Exception as error:
            print(f"chapter {name}: {error}")


class BodyText(HTMLParser):
    """Turns a section's BodyText markup into one line per paragraph, its number in front."""

    BREAKS = {"paragraph", "p", "tr", "br", "div", "li", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.current, self.number = [], [], []
        self.in_number = False
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag == "section-number":
            self.skip += 1
        elif tag == "paragraph-number":
            self.in_number = True
        elif tag in self.BREAKS:
            self.flush()
        elif tag == "td":
            self.current.append(" ")

    def handle_endtag(self, tag):
        if tag == "section-number":
            self.skip = max(0, self.skip - 1)
        elif tag == "paragraph-number":
            self.in_number = False
        elif tag in self.BREAKS:
            self.flush()

    def handle_data(self, data):
        # "Sec. 2." repeats the act's own section number, which the MCL number already gives.
        if not self.skip:
            (self.number if self.in_number else self.current).append(data)

    def flush(self):
        line = " ".join("".join(self.current).split())
        if line:
            number = " ".join("".join(self.number).split())
            self.lines.append(f"{number} {line}" if number else line)
            self.number = []
        self.current = []


def body_lines(markup):
    parser = BodyText()
    parser.feed(markup)
    parser.close()
    parser.flush()
    return parser.lines


def is_true(node, tag):
    return (node.findtext(tag) or "").strip().lower() == "true"


def heading(node):
    if node.tag == "MCLStatuteInfo":
        name = " ".join((node.findtext("Name") or "").split())
        words = " ".join((node.findtext("Heading") or node.findtext("ShortTitle") or "").split())
    else:
        name, words = "", " ".join((node.findtext("DivisionTitle") or "").split())
    if words.isupper():
        words = title_case(words)
    return f"{name}: {words}" if name and words else (name or words)


def make_section(node):
    sid = " ".join((node.findtext("MCLNumber") or "").split())
    if not sid or is_true(node, "Repealed"):
        return None
    lines = body_lines(node.findtext("BodyText") or "")
    if not lines:
        return None
    title = " ".join((node.findtext("CatchLine") or "").split()).rstrip(".")
    url = f"{SITE}/Laws/MCL?objectName=mcl-{sid.replace('.', '-')}"
    return Section(sid, title, lines, f"Mich. Comp. Laws § {sid}", url)


def walk(node, level, pairs):
    """Collects (depth, item) pairs; a repealed act or division is skipped whole."""
    for child in node:
        if child.tag == "MCLDocumentInfoCollection":
            walk(child, level, pairs)
        elif child.tag in CONTAINERS:
            if is_true(child, "Repealed"):
                continue
            name = heading(child)
            if name:
                pairs.append((level, Group(name)))
            walk(child, level + 1, pairs)
        elif child.tag == "MCLSectionInfo":
            section = make_section(child)
            if section:
                pairs.append((level, section))


def used_items(pairs):
    """Drops headings with no section under them, such as an act whose sections are all repealed."""
    items = []
    for i, (level, item) in enumerate(pairs):
        if isinstance(item, Group):
            used = False
            for later_level, later in pairs[i + 1:]:
                if isinstance(later, Section):
                    used = True
                    break
                if later_level <= level:
                    break
            if not used:
                continue
        items.append(item)
    return items


def build(source, out):
    corpus = Corpus(out, "us-mi", "Michigan law", SOURCE)
    for path in sorted(Path(source).glob("ch-*.xml"), key=lambda p: natural(p.stem)):
        try:
            root = ET.fromstring(path.read_bytes())
        except ET.ParseError as error:
            print(f"{path.name}: {error}")
            continue
        if is_true(root, "Repealed"):
            continue
        pairs = []
        walk(root, 0, pairs)
        items = used_items(pairs)
        if not any(isinstance(i, Section) for i in items):
            continue
        name = (root.findtext("Name") or "").strip() or path.stem[len("ch-"):]
        title = " ".join((root.findtext("Title") or "").split())
        doc_title = f"Michigan Compiled Laws Chapter {name}" + (f": {title_case(title)}" if title else "")
        meta = {"title": doc_title, "chapter": name, "source": f"{INDEX}Chapter%20{name}.xml"}
        corpus.add(f"ch-{name}", doc_title, meta, items, label=f"Chapter {name}", extent="Michigan")
    return corpus.finish({"attribution": "Michigan Compiled Laws, from the Michigan Legislature (legislature.mi.gov)."})


SAMPLES = [
    ("Mich. Comp. Laws § 554.602", "shall not exceed 1 1/2 months' rent"),
]
# Vaquill-AI/open-us-law built 40,658 sections from the same XML files in 2026; this floor is about 70% of that.
MIN_SECTIONS = 28000
