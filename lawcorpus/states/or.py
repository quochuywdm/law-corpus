"""Oregon Revised Statutes from the Legislature's Word-made chapter pages (oregonlegislature.gov/bills_laws/ors/ors090.html).

A section starts with a paragraph in bold "90.300 Security deposits; prepaid rent." and ends with its history in brackets, which is left out with the notes and quoted session laws after it.
There is no chapter list to read, so the fetch tries every number and finds lettered chapters (659A) in the chapter list at the top of each title's first chapter.
"""
import re
import urllib.error
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://www.oregonlegislature.gov/bills_laws/ors/"
SOURCE = "https://www.oregonlegislature.gov/bills_laws/Pages/ORS.aspx (Oregon Revised Statutes, Oregon Legislative Counsel)"
LAST_CHAPTER = 850
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
BOLD_JOIN = re.compile(r"</b>((?:\s|&nbsp;|<(?!/?b\b)[^>]*>)*)<b>", re.IGNORECASE)
LEAD_BOLD = re.compile(r"^(?:\s|&nbsp;|<(?!b\b)[^>]*>)*<b>(.*?)</b>(.*)$", re.DOTALL | re.IGNORECASE)
SECTION = re.compile(r"^(\d+[A-C]?\.\d+)\s+(\S.*)$")
CHAPTER_HEADING = re.compile(r"^Chapter\s+(\d+[A-C]?)\s+[—–-]+\s+(.+)$")
LISTED_CHAPTER = re.compile(r"^(?:Chapter\s+)?(\d{1,3}[A-C])\.\s+\S")
HISTORY = re.compile(r"\s*\[(?:[^\[\]]*\b(?:19|20)\d\d\b[^\[\]]*|Formerly[^\[\]]*|Amended[^\[\]]*)\]\s*$")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def file_name(chapter):
    number, letter = re.match(r"(\d+)([A-C]?)$", chapter).groups()
    return f"ors{int(number):03d}{letter}.html"


def paragraphs(page):
    return [BOLD_JOIN.sub(r"\1", p) for p in PARAGRAPH.findall(page)]


def listed_letters(page):
    """Lettered chapters named in the list of a title's chapters at the top of its first chapter page."""
    found = []
    for paragraph in paragraphs(page):
        line = text(paragraph)
        if CHAPTER_HEADING.match(line):
            break
        match = LISTED_CHAPTER.match(line)
        if match:
            found.append(match.group(1))
    return found


def fetch_chapter(dest, chapter):
    """Saves one chapter page; returns it, or None when the chapter number is not used."""
    target = dest / file_name(chapter)
    if target.exists():
        return target.read_bytes().decode("cp1252", errors="replace")
    url = SITE + file_name(chapter)
    try:
        try:
            data = get(url, delay=1.0, tries=1)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            data = get(url, delay=1.0)
        except Exception:
            data = get(url, delay=1.0)
    except Exception as error:
        print(f"chapter {chapter}: {error}")
        return None
    page = data.decode("cp1252", errors="replace")
    if "MsoNormal" not in page:
        return None
    target.write_bytes(data)
    return page


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pages = list(pool.map(lambda n: fetch_chapter(dest, str(n)), range(1, LAST_CHAPTER + 1)))
    letters = sorted({c for page in pages if page for c in listed_letters(page)}, key=natural)
    print(f"{sum(1 for p in pages if p)} numbered chapters; lettered chapters listed: {letters}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda c: fetch_chapter(dest, c), letters))


def is_heading(line):
    """A group heading between sections: upper-case words, or a short phrase in parentheses."""
    if line.startswith("["):
        return False
    if re.search(r"[A-Z]", line) and not re.search(r"[a-z]", line):
        return True
    return line.startswith("(") and line.endswith(")") and len(line) < 100 and "ORS" not in line and not re.match(r"^\(\w{1,4}\)", line)


def group_text(line):
    return title_case(line) if not re.search(r"[a-z]", line) else line


def chapter_items(page):
    """The chapter name and its items: groups for headings, and sections from their bold start to their history."""
    name, items, before, current, ended = "", [], [], None, True
    for paragraph in paragraphs(page):
        line = text(paragraph)
        if not line or set(line) <= {"_"}:
            continue
        heading = CHAPTER_HEADING.match(line)
        if heading and not name:
            name = heading.group(2)
            continue
        lead = LEAD_BOLD.match(paragraph)
        # A bold number with only a bracket after it (repealed) or with a period (a later version in a note) has no catchline, so it starts nothing.
        start = SECTION.match(text(lead.group(1))) if lead else None
        if start:
            if current is None:
                items += [Group(group_text(h)) for h in before]
            body = text(lead.group(2))
            current = {"sid": start.group(1), "title": start.group(2).rstrip("."), "lines": []}
            items.append(current)
            ended = HISTORY.search(body) is not None
            body = HISTORY.sub("", body)
            if body:
                current["lines"].append(body)
            continue
        if current is None:
            # Only the headings right before the first section are kept; the table of contents in front is skipped.
            before = before + [line] if is_heading(line) else []
            continue
        if line.startswith("Note:") or (lead and text(lead.group(1)).startswith("Note")):
            ended = True
            continue
        if ended:
            if is_heading(line):
                items.append(Group(group_text(line)))
            continue
        ended = HISTORY.search(line) is not None
        line = HISTORY.sub("", line)
        if line:
            current["lines"].append(line)
    return name, items


def to_items(raw, chapter):
    out = []
    for item in raw:
        if isinstance(item, Group):
            if out and isinstance(out[-1], Group) and out[-1].text == item.text:
                continue
            out.append(item)
            continue
        if not item["lines"]:
            continue
        sid = item["sid"]
        out.append(Section(sid, item["title"], item["lines"], f"Or. Rev. Stat. § {sid}", SITE + file_name(chapter)))
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-or", "Oregon law", SOURCE)
    for path in sorted(Path(source).glob("ors*.html"), key=lambda p: natural(p.stem)):
        number, letter = re.match(r"ors(\d+)([A-Za-z]?)$", path.stem).groups()
        chapter = f"{int(number)}{letter.upper()}"
        name, raw = chapter_items(path.read_bytes().decode("cp1252", errors="replace"))
        items = to_items(raw, chapter)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"Oregon Revised Statutes, Chapter {chapter}" + (f". {name}" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": SITE + file_name(chapter)}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Oregon")
    return corpus.finish({"attribution": "Oregon Revised Statutes, from the Oregon Legislature (oregonlegislature.gov)."})


SAMPLES = [
    ("Or. Rev. Stat. § 90.300", "a landlord may require a tenant to pay a security deposit"),
    ("Or. Rev. Stat. § 90.105", "Residential Landlord and Tenant Act"),
]
# coverage.yml of Vaquill-AI/open-us-law counts 36,202 Oregon statute sections; the floor is about 70% of that.
MIN_SECTIONS = 25000
