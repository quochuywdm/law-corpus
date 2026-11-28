"""Pennsylvania Consolidated Statutes (Pa.C.S.) from palegis.us, one HTML page per title.

Only the consolidated statutes: the unconsolidated acts (Purdon's) have no official compiled text.
In a title page each section follows a marker like <div class="Comment">23c3301s</div> and starts with "§ 3301. Grounds for divorce."; the notes after the law (Cross References, amendment notes, history lines) are left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

TITLE_PAGE = "https://www.palegis.us/statutes/consolidated/view-statute?txtType=HTM&ttl={title}&iFrame=true"
PUBLIC_PAGE = "https://www.palegis.us/statutes/consolidated/view-statute?txtType=HTM&ttl={title}"
SOURCE = "https://www.palegis.us/statutes/consolidated (Pennsylvania General Assembly)"
LAST_TITLE = 79
MARKER = re.compile(r'<div class="Comment">\s*(\d+)c([0-9A-Za-z.]+?)s\s*</div>')
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
SECTION_HEAD = re.compile(r"^§\s*([0-9A-Za-z.]+)\.\s*(.*)$")
HISTORY_LINE = re.compile(r"^\((Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)[a-z]*\.? \d{1,2}, \d{4}, P\.\s?L\.")
NOTES = re.compile(r"^(Cross References|\d{4} (Amendments?|Repeal|Partial Repeal|Unconstitutionality)|Effective Date|Suspension by Court Rule|References in Text|Saved from Suspension|Applicability|Special Provisions in Appendix|Code Commission Comment|Official Comment|Comment|Prior Provisions|Expiration|Transfer of)\b")
CHAPTER_HEAD = re.compile(r"^CHAPTER\s+([0-9A-Z]+)$")


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for title in range(1, LAST_TITLE + 1):
        page = get(TITLE_PAGE.format(title=title), delay=2)
        if MARKER.search(page.decode("utf-8", errors="replace")):
            (dest / f"title-{title:02d}.html").write_bytes(page)


def title_items(page, title):
    """(chapter, chapter name, items) per chapter, in order."""
    chapters = {}
    order = []
    marks = list(MARKER.finditer(page))
    chapter_names = {}
    head_paras = [text(p) for p in PARAGRAPH.findall(page[: marks[0].start()])] if marks else []
    for i, line in enumerate(head_paras):
        match = CHAPTER_HEAD.match(line)
        if match and i + 1 < len(head_paras):
            chapter_names.setdefault(match.group(1), title_case(head_paras[i + 1]))
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(page)
        paras = [text(p) for p in PARAGRAPH.findall(page[mark.end():end])]
        paras = [p for p in paras if p]
        if not paras:
            continue
        head = SECTION_HEAD.match(paras[0])
        if not head:
            continue
        sid = head.group(1).rstrip(".")
        heading = head.group(2).strip().rstrip(".")
        body = []
        for line in paras[1:]:
            if NOTES.match(line):
                break
            if HISTORY_LINE.match(line) or CHAPTER_HEAD.match(line):
                continue
            body.append(line)
        digits = re.match(r"\d+", sid)
        chapter = digits.group(0)[:-2] if digits and len(digits.group(0)) > 2 else "0"
        if chapter not in chapters:
            chapters[chapter] = []
            order.append(chapter)
        chapters[chapter].append(Section(sid, heading, body, f"{title} Pa.C.S. § {sid}", PUBLIC_PAGE.format(title=title)))
    return [(c, chapter_names.get(c, ""), chapters[c]) for c in order]


def build(source, out):
    corpus = Corpus(out, "us-pa", "Pennsylvania law", SOURCE)
    for path in sorted(Path(source).glob("title-*.html")):
        title = int(path.stem.split("-")[1])
        page = path.read_text(encoding="utf-8", errors="replace")
        for chapter, name, items in title_items(page, title):
            doc_title = f"{title} Pa.C.S. Chapter {chapter}" + (f". {name}" if name else "")
            meta = {"title": doc_title, "title_number": title, "chapter": chapter, "source": PUBLIC_PAGE.format(title=title)}
            corpus.add(f"title-{title:02d}/ch-{chapter}", doc_title, meta, items, label=f"{title} Pa.C.S. Ch. {chapter}", extent="Pennsylvania")
    return corpus.finish({"attribution": "Pennsylvania Consolidated Statutes, from the Pennsylvania General Assembly (palegis.us).",
                          "note": "Unconsolidated statutes are not included."})


SAMPLES = [
    ("23 Pa.C.S. § 3301", "grounds for divorce"),
    ("18 Pa.C.S. § 2701", "simple assault"),
]
MIN_SECTIONS = 8000
