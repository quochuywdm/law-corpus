"""Federal court rules from the US Code appendices (uscode.house.gov USLM XML): Appellate, Civil, Evidence (Title 28a), Criminal (18a) and Bankruptcy (11a).

Each rule is a courtRule element; its subdivisions become numbered lines. Advisory committee notes, footnotes and source credits are left out so the text is the rule itself.
The release (for example 119-142) is read from the download page, like the US Code build in AI-Judge.
"""
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from .fmt import Corpus, Group, Section
from .states.common import get

SITE = "https://uscode.house.gov/"
SOURCE = "https://uscode.house.gov (Office of the Law Revision Counsel, US Code appendices)"
TITLES = ("28a", "18a", "11a")
# Rule set → (citation prefix, official page on uscourts.gov).
SETS = {
    "FEDERAL RULES OF APPELLATE PROCEDURE": ("Fed. R. App. P.", "federal-rules-appellate-procedure"),
    "FEDERAL RULES OF CIVIL PROCEDURE": ("Fed. R. Civ. P.", "federal-rules-civil-procedure"),
    "FEDERAL RULES OF EVIDENCE": ("Fed. R. Evid.", "federal-rules-evidence"),
    "FEDERAL RULES OF CRIMINAL PROCEDURE": ("Fed. R. Crim. P.", "federal-rules-criminal-procedure"),
    "FEDERAL RULES OF BANKRUPTCY PROCEDURE": ("Fed. R. Bankr. P.", "federal-rules-bankruptcy-procedure"),
}
SKIP = {"note", "notes", "sourceCredit", "toc", "ref"}
LEVELS = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "item", "subitem", "level"}
SPACES = re.compile(r"\s+")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def clean(value):
    return SPACES.sub(" ", value or "").strip()


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    page = get(SITE + "download.html", delay=1).decode("utf-8", errors="replace")
    for title in TITLES:
        link = re.search(rf'download/releasepoints/[^"]*xml_usc{title}@([0-9-]+)\.zip', page)
        if not link:
            raise SystemExit(f"no xml_usc{title} link on {SITE}download.html")
        get(SITE + link.group(0), dest / f"usc{title}.zip", delay=1)
        (dest / "release").write_text(link.group(1))


def words(elem):
    """The text of an element without its notes and footnote marks."""
    parts = [elem.text or ""]
    for child in elem:
        if local(child.tag) not in SKIP:
            parts.append(words(child))
        parts.append(child.tail or "")
    return clean("".join(parts))


def level_lines(elem):
    """One line per subdivision: its number, heading and words, then its own subdivisions."""
    lines, head = [], []
    for child in elem:
        tag = local(child.tag)
        if tag in SKIP:
            continue
        if tag in LEVELS:
            if head:
                lines.append(" ".join(head))
                head = []
            lines += level_lines(child)
        elif tag in ("num", "heading", "chapeau", "content", "continuation", "p"):
            text = words(child)
            if text:
                head.append(text)
    if head:
        lines.append(" ".join(head))
    return lines


def rule_section(rule, prefix, url):
    number = (rule.find("{*}num").get("value") if rule.find("{*}num") is not None else "") or ""
    heading = words(rule.find("{*}heading")) if rule.find("{*}heading") is not None else ""
    lines = []
    for child in rule:
        tag = local(child.tag)
        if tag in SKIP or tag in ("num", "heading"):
            continue
        if tag in LEVELS:
            lines += level_lines(child)
        else:
            text = words(child)
            if text:
                lines.append(text)
    if not number or not lines or re.match(r"^\[?(Abrogated|Reserved|Transferred)", heading + " " + " ".join(lines[:1]), re.I):
        return None
    return Section(number, heading.rstrip("."), lines, f"{prefix} {number}", url)


def sets_in(root):
    """(rule set name, element) for each courtRules container in a title."""
    for elem in root.iter():
        if local(elem.tag) == "courtRules":
            heading = elem.find("{*}heading")
            name = words(heading).upper() if heading is not None else ""
            if name in SETS:
                yield name, elem


def build(source, out):
    corpus = Corpus(out, "us-rules", "Federal court rules", SOURCE)
    release = (Path(source) / "release").read_text().strip() if (Path(source) / "release").exists() else ""
    for title in TITLES:
        with zipfile.ZipFile(Path(source) / f"usc{title}.zip") as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".xml"))
            root = ET.fromstring(z.read(name))
        for set_name, container in sets_in(root):
            prefix, page = SETS[set_name]
            url = f"https://www.uscourts.gov/rules-policies/current-rules-practice-procedure/{page}"
            items = []
            # Articles, titles and parts inside a rule set become group lines; rules sit at any depth below them.
            for elem in container.iter():
                tag = local(elem.tag)
                if tag in ("article", "title", "part", "chapter") and elem is not container:
                    group = " ".join(words(elem.find(f"{{*}}{key}")) for key in ("num", "heading") if elem.find(f"{{*}}{key}") is not None)
                    if group:
                        items.append(Group(group.title() if group.isupper() else group))
                elif tag == "courtRule":
                    section = rule_section(elem, prefix, url)
                    if section:
                        items.append(section)
            cleaned = []
            for item in items:
                if isinstance(item, Group) and cleaned and isinstance(cleaned[-1], Group):
                    cleaned[-1] = item
                else:
                    cleaned.append(item)
            while cleaned and isinstance(cleaned[-1], Group):
                cleaned.pop()
            stem = page.replace("federal-rules-", "")
            title_case = set_name.title().replace(" Of ", " of ")
            corpus.add(stem, title_case, {"title": title_case, "source": url, "release": release}, cleaned, label=title_case, extent="United States")
    return corpus.finish({"attribution": f"Federal court rules from the US Code appendices, Office of the Law Revision Counsel (release {release}); public domain."})


SAMPLES = [
    ("Fed. R. Civ. P. 26", "Duty to Disclose"),
    ("Fed. R. Evid. 801", "hearsay"),
]
MIN_SECTIONS = 450
