"""UK legislation from a checkout of legalize-dev/legalize-uk (CLML from legislation.gov.uk, Open Government Licence v3.0).

Only primary legislation: UK Public General Acts (ukpga), Acts of the Scottish Parliament (asp), Welsh Acts and Measures (asc, anaw, mwa) and Acts of the Northern Ireland Assembly (nia).
In the source a heading whose text is a section number (`1`, `12A`, `A1`) starts a section, or a paragraph inside a Schedule; its level varies with how deep the Act nests, so the number decides, not the level.
Other headings are Parts and Schedules (`##`) and Chapters or cross-headings (deeper).
Amendment footnotes are editorial, so they are left out and Claude quotes only the law.
"""
import re
from pathlib import Path

from .fmt import Corpus, Group, Section

TYPES = ("ukpga", "asp", "asc", "anaw", "mwa", "nia")
FOLDERS = {"ukpga": "uk", "asp": "uk-sct", "asc": "uk-wls", "anaw": "uk-wls", "mwa": "uk-wls", "nia": "uk-nir"}
FRONT_LINE = re.compile(r'^([A-Za-z_]+):\s*"?(.*?)"?\s*$')
FOOTNOTE_REF = re.compile(r"\[\^[^\]]+\]")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
SCHEDULE = re.compile(r"^SCHEDULE\s*([0-9A-Z]*)\b", re.IGNORECASE)
SECTION_NUMBER = re.compile(r"^[A-Z]{0,2}\d+[A-Z]*$")
SOURCE = "https://www.legislation.gov.uk (via github.com/legalize-dev/legalize-uk), Open Government Licence v3.0"
ATTRIBUTION = "Contains public sector information licensed under the Open Government Licence v3.0."


def read_front(lines):
    """The frontmatter as a dict, and the line where the body starts."""
    values = {}
    if not lines or lines[0].strip() != "---":
        return values, 0
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return values, i + 1
        match = FRONT_LINE.match(lines[i])
        if match:
            values[match.group(1)] = match.group(2)
    return values, len(lines)


def clean(line):
    return LINK.sub(r"\1", FOOTNOTE_REF.sub("", line)).rstrip()


def heading_text(line):
    return clean(line.lstrip("#")).strip()


def act_items(lines, start, title, base):
    """Groups and Sections of one Act, in order."""
    items = []
    section = None
    schedule = None
    crossheading = ""

    def close():
        if section is not None:
            items.append(section)

    for raw in lines[start:]:
        if raw.startswith("[^"):
            continue
        line = clean(raw)
        if line.startswith("##") and SECTION_NUMBER.match(heading_text(line)):
            close()
            number = heading_text(line)
            if schedule is None:
                sid, cite, url = number, f"{title}, s. {number}", f"{base}/section/{number}"
            else:
                label = f"Sch. {schedule} para. {number}" if schedule else f"Sch. para. {number}"
                sid, cite, url = label, f"{title}, {label}", f"{base}/schedule/{schedule + '/' if schedule else ''}paragraph/{number}"
            section = Section(sid, crossheading, [], cite, url)
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            text = heading_text(line)
            if level == 1:
                continue
            close()
            section = None
            if level == 2:
                match = SCHEDULE.match(text)
                if match:
                    schedule = match.group(1)
                crossheading = ""
            else:
                # The deepest heading above a section is the nearest thing it has to a title.
                crossheading = text
            if text:
                items.append(Group(text))
            continue
        if section is not None:
            section.body.append(line)
    close()
    return items


def fetch(dest):
    """A shallow, sparse git checkout of legalize-dev/legalize-uk, holding only the primary legislation folders."""
    import subprocess
    from pathlib import Path
    dest = Path(dest)
    if (dest / ".git").is_dir():
        subprocess.run(["git", "-C", str(dest), "pull", "-q", "--depth", "1", "--rebase=false"], check=True)
        return
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", "https://github.com/legalize-dev/legalize-uk.git", str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "sparse-checkout", "set", "--no-cone", 'uk/ukpga-*', 'uk-sct/asp-*', 'uk-wls/asc-*', 'uk-wls/anaw-*', 'uk-wls/mwa-*', 'uk-nir/nia-*'], check=True)


def build(source, out):
    """Converts every primary Act in the checkout at `source` into the shared format in `out`; returns the manifest."""
    corpus = Corpus(out, "uk", "U.K. law", SOURCE)
    skipped = 0
    for kind in TYPES:
        folder = Path(source) / FOLDERS[kind]
        for path in sorted(folder.glob(f"{kind}-*.md")):
            lines = path.read_text(encoding="utf-8").splitlines()
            front, start = read_front(lines)
            title = front.get("title", "").strip()
            year, number = front.get("year", ""), front.get("number", "")
            if not title or not year or not number or "repealed" in front.get("status", "").lower():
                skipped += 1
                continue
            base = f"https://www.legislation.gov.uk/{kind}/{year}/{number}"
            items = act_items(lines, start, title, base)
            if not any(isinstance(i, Section) for i in items):
                skipped += 1
                continue
            extent = front.get("restrict_extent", "")
            meta = {"title": title, "type": kind, "year": year, "number": number, "extent": extent, "source": base, "last_updated": front.get("last_updated", "")}
            corpus.add(f"{kind}/{year}-{number}", title, meta, items, label=f"{kind} {year}/{number}", extent=extent)
    return corpus.finish({"skipped": skipped, "attribution": ATTRIBUTION})


# Known sections that must be present and say what they say, checked before a build is published.
SAMPLES = [
    ("Equality Act 2010, s. 13", "less favourably"),
    ("Equality Act 2010, s. 18", "pregnancy"),
    ("Employment Rights Act 1996, s. 94", "not to be unfairly dismissed"),
    ("Consumer Rights Act 2015, s. 9", "satisfactory"),
]
MIN_SECTIONS = 20000
