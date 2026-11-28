"""Canadian federal Acts from a checkout of justicecanada/laws-lois-xml (Open Government Licence – Canada).

Reads eng/acts/*.xml, the consolidated Acts in English, and writes one file per Act with one block per <Section>.
Historical notes and footnotes are editorial, so they are left out and Claude quotes only the law.
Schedules are not included yet.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .fmt import Corpus, Group, Section, one_line

SOURCE = "https://laws-lois.justice.gc.ca (via github.com/justicecanada/laws-lois-xml), Open Government Licence – Canada"
ATTRIBUTION = "Contains information licensed under the Open Government Licence – Canada."
SKIP = {"HistoricalNote", "Footnote", "FootnoteRef", "MarginalNote", "Label", "ImageGroup", "Image"}
LEVELS = {"Subsection", "Paragraph", "Subparagraph", "Clause", "Subclause", "Subsubclause", "Definition", "ContinuedSectionSubsection",
          "ContinuedParagraph", "ContinuedSubparagraph", "ContinuedClause", "ContinuedDefinition", "Provision", "List", "Item"}
LIMS = re.compile(r"\{[^}]+\}")


def local(tag):
    return LIMS.sub("", tag)


def words(elem):
    """The text of an element without notes, labels or nested levels, with spaces kept between inline parts."""
    parts = [elem.text or ""]
    for child in elem:
        tag = local(child.tag)
        if tag not in SKIP and tag not in LEVELS:
            parts.append(words(child))
        parts.append(child.tail or "")
    return one_line("".join(parts))


def label(elem):
    found = elem.find("Label")
    return one_line(found.text if found is not None else "")


def level_lines(elem, depth):
    """Markdown list lines for a subsection, paragraph or definition and everything under it."""
    lines = []
    text = words(elem)
    mark = label(elem)
    line = " ".join(p for p in (mark, text) if p)
    if line:
        lines.append("  " * depth + "- " + line)
    for child in elem:
        if local(child.tag) in LEVELS:
            lines += level_lines(child, depth + 1)
    return lines


def section_body(section):
    lines = []
    lead = words(section)
    if lead:
        lines.append(lead)
    for child in section:
        if local(child.tag) in LEVELS:
            lines += level_lines(child, 0)
    return lines


def act_items(root, title, number):
    items = []
    body = root.find("Body")
    if body is None:
        return items
    for elem in body.iter():
        tag = local(elem.tag)
        if tag == "Heading":
            title_text = elem.find("TitleText")
            text = words(title_text) if title_text is not None else ""
            if text:
                items.append(Group(text))
        elif tag == "Section":
            sid = label(elem)
            if not sid:
                continue
            note = elem.find("MarginalNote")
            heading = words(note) if note is not None else ""
            items.append(Section(sid, heading, section_body(elem), f"{title}, s. {sid}", f"https://laws-lois.justice.gc.ca/eng/acts/{number}/section-{sid}.html"))
    return items


def fetch(dest):
    """A shallow, sparse git checkout of justicecanada/laws-lois-xml, holding only the English consolidated Acts."""
    import subprocess
    from pathlib import Path
    dest = Path(dest)
    if (dest / ".git").is_dir():
        subprocess.run(["git", "-C", str(dest), "pull", "-q", "--depth", "1", "--rebase=false"], check=True)
        return
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", "https://github.com/justicecanada/laws-lois-xml.git", str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "sparse-checkout", "set", "--no-cone", 'eng/acts/'], check=True)


def build(source, out):
    """Converts every English consolidated Act in the checkout at `source` into the shared format in `out`; returns the manifest."""
    corpus = Corpus(out, "ca-federal", "Canadian federal law", SOURCE)
    skipped = 0
    for path in sorted((Path(source) / "eng" / "acts").glob("*.xml")):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            skipped += 1
            continue
        ident = root.find("Identification")
        short = ident.find("ShortTitle") if ident is not None else None
        long_title = ident.find("LongTitle") if ident is not None else None
        title = words(short) if short is not None else (words(long_title) if long_title is not None else "")
        number_elem = ident.find("Chapter/ConsolidatedNumber") if ident is not None else None
        number = one_line(number_elem.text) if number_elem is not None else path.stem
        items = act_items(root, title, number)
        if not title or not any(isinstance(i, Section) for i in items):
            skipped += 1
            continue
        meta = {"title": title, "consolidated_number": number, "source": f"https://laws-lois.justice.gc.ca/eng/acts/{number}/", "current_date": root.get("{http://justice.gc.ca/lims}current-date", "")}
        corpus.add(f"acts/{number}", title, meta, items, label=number, extent="Canada")
    return corpus.finish({"skipped": skipped, "attribution": ATTRIBUTION})


SAMPLES = [
    ("Canada Labour Code, s. 239", "medical leave"),
    ("Canadian Human Rights Act, s. 3", "pregnancy"),
    ("Criminal Code, s. 265", "assault"),
]
MIN_SECTIONS = 20000
