"""Utah Code from the XML file for each title (le.utah.gov/xcode/Title<N>/C<N>_<version>.xml) of the Office of Legislative Research and General Counsel, the code's official publisher.

A title or a section can have two versions (a title in the code index, a section by its <effdate> and <enddate>); the one in force on the build day is kept.
History blocks are left out, and robots.txt asks for 10 seconds between requests. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import datetime
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get

SITE = "https://le.utah.gov/xcode/"
SOURCE = "https://le.utah.gov/xcode/code.html (Utah Office of Legislative Research and General Counsel)"
DELAY = 10
VERSION_DEFAULT = re.compile(r'versionDefault\s*=\s*"([^"]+)"')
VERSION_FILE = re.compile(r"""\[\s*['"]([^'"]+\.html)['"]""")
# "Title16/16.html?v=C16_2026050620261001": the last eight digits are the day this version takes effect.
TITLE_LINK = re.compile(r'href="Title([0-9A-Za-z]+)/[0-9A-Za-z]+\.html\?v=(C[0-9A-Za-z]+_\d{8}(\d{8}))"')
SKIP = {"histories", "catchline", "effdate", "enddate"}
GONE = re.compile(r"^\(?(Repealed|Reserved|Renumbered)\b", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def current_titles(index, today):
    """Maps each title to its version in force on the given day ("YYYYMMDD"): the latest one already in effect."""
    chosen, waiting = {}, []
    for title, token, effective in TITLE_LINK.findall(index):
        if effective > today:
            waiting.append(token)
        elif title not in chosen or effective > chosen[title][1]:
            chosen[title] = (token, effective)
    if waiting:
        print(f"not in force yet, left out: {waiting}")
    return {title: token for title, (token, _) in chosen.items()}


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    wrapper = get(SITE + "code.html", delay=DELAY).decode("utf-8", errors="replace")
    # The index page is a shell; its versionArr names the file that holds the list of titles.
    default = VERSION_DEFAULT.search(wrapper)
    files = VERSION_FILE.findall(wrapper)
    version = default.group(1) + ".html" if default else (files[0] if files else "")
    if not version:
        raise SystemExit("le.utah.gov: no versionArr on code.html, so the list of titles cannot be found")
    index = get(SITE + version, delay=DELAY).decode("utf-8", errors="replace")
    titles = current_titles(index, datetime.date.today().strftime("%Y%m%d"))
    print(f"{len(titles)} titles from {version}, first: {list(titles.items())[:3]}")
    for title, token in titles.items():
        target = dest / f"title{title}.xml"
        if target.exists():
            continue
        try:
            get(f"{SITE}Title{title}/{token}.xml", target, delay=DELAY)
        except Exception as error:
            print(f"title {title}: {error}")


def parse_date(value):
    try:
        month, day, year = (int(x) for x in (value or "").strip().split("/"))
        return datetime.date(year, month, day)
    except ValueError:
        return None


def in_force(section, today):
    start, end = parse_date(section.findtext("effdate")), parse_date(section.findtext("enddate"))
    return (start is None or start <= today) and (end is None or end > today)


def flat(element):
    return " ".join("".join(element.itertext()).split())


def section_lines(section):
    """One line per subsection, "(2)(a) text" shown as "(a) text"; forms and tables keep their own lines."""
    lines = [section.text or ""]

    def newline():
        if lines[-1].strip():
            lines.append("")

    def walk(element):
        for child in element:
            tag = child.tag
            if tag in SKIP:
                pass
            elif tag == "subsection":
                newline()
                number = child.get("number", "")
                label = number.rsplit("(", 1)[-1].rstrip(")") if "(" in number else ""
                lines[-1] += (f"({label}) " if label else "") + (child.text or "")
                walk(child)
                newline()
            elif tag == "eol":
                newline()
            elif tag in ("center", "format", "tbl"):
                newline()
                lines[-1] += child.text or ""
                walk(child)
                newline()
            elif tag == "row":
                newline()
                lines[-1] += " | ".join(cell for cell in (flat(c) for c in child) if cell)
                newline()
            elif tag == "tab":
                lines[-1] += " "
            else:
                lines[-1] += child.text or ""
                walk(child)
            lines[-1] += child.tail or ""

    walk(section)
    return [" ".join(line.split()) for line in lines if line.strip()]


def section_url(sid):
    # "57-17-3" is shown at Title57/Chapter17/57-17-S3.html.
    parts = sid.split("-", 2)
    if len(parts) < 3:
        return f"{SITE}Title{parts[0]}/{parts[0]}.html"
    title, chapter, number = parts
    return f"{SITE}Title{title}/Chapter{chapter}/{title}-{chapter}-S{number}.html"


def collect(container, items, today):
    for child in container:
        if child.tag == "section":
            if not in_force(child, today):
                continue
            sid = child.get("number", "").strip()
            title = flat(child.find("catchline")) if child.find("catchline") is not None else ""
            lines = section_lines(child)
            if not sid or not lines or (GONE.match(title) and all(GONE.match(line) for line in lines)):
                continue
            items.append(Section(sid, title.rstrip("."), lines, f"Utah Code § {sid}", section_url(sid)))
        elif child.tag in ("part", "subpart"):
            number = child.get("number", "").rsplit("-", 1)[-1]
            name = flat(child.find("catchline")) if child.find("catchline") is not None else ""
            before = len(items)
            items.append(Group(f"{child.tag.title()} {number}: {name}".rstrip(": ")))
            collect(child, items, today)
            # A part whose sections are all out of force leaves no heading behind.
            if not any(isinstance(i, Section) for i in items[before:]):
                del items[before:]


def build(source, out):
    today = datetime.date.today()
    corpus = Corpus(out, "us-ut", "Utah law", SOURCE)
    for path in sorted(Path(source).glob("title*.xml"), key=lambda p: natural(p.stem)):
        try:
            root = ET.fromstring(path.read_bytes())
        except ET.ParseError as error:
            print(f"{path.name}: {error}")
            continue
        number = root.get("number") or path.stem[len("title"):]
        title_name = flat(root.find("catchline")) if root.find("catchline") is not None else ""
        for chapter in root.findall("chapter"):
            items = []
            collect(chapter, items, today)
            if not any(isinstance(i, Section) for i in items):
                continue
            chapter_number = chapter.get("number", "")
            short = chapter_number.split("-", 1)[-1]
            name = flat(chapter.find("catchline")) if chapter.find("catchline") is not None else ""
            doc_title = f"Utah Code Title {number}" + (f" ({title_name})" if title_name else "") + f", Chapter {short}" + (f": {name}" if name else "")
            meta = {"title": doc_title, "title_number": number, "chapter": chapter_number, "source": f"{SITE}Title{number}/Chapter{short}/{chapter_number}.html"}
            corpus.add(f"title{number}/ch-{short}", doc_title, meta, items, label=f"Title {number} Chapter {chapter_number}", extent="Utah")
    return corpus.finish({"attribution": "Utah Code, from the Utah State Legislature (le.utah.gov)."})


SAMPLES = [
    ("Utah Code § 57-17-3", "the balance of any deposit"),
]
# Vaquill-AI/open-us-law built 25,880 sections from the same title files in 2026; this floor is about 70% of that.
MIN_SECTIONS = 18000
