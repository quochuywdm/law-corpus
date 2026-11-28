"""Vermont Statutes from the General Assembly's full-chapter pages (legislature.vermont.gov/statutes/fullchapter/<TT>/<CCC>).

Each section is an <li> holding a bold "§ 4461. Security deposits" paragraph and the text paragraphs; the history is a parenthesis at the end of the last paragraph ("(Added 1985, No. 175 …)"), so it is cut off.
URL patterns follow Vaquill-AI/open-us-law (Apache-2.0). robots.txt asks for 30 seconds between requests, so the run stops after a time budget and goes on where it left off next time.
"""
import re
import time
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text

SITE = "https://legislature.vermont.gov"
SOURCE = "https://legislature.vermont.gov/statutes/ (Vermont General Assembly, Vermont Statutes Online)"
DELAY = 30
TITLE_LINK = re.compile(r'href="/?statutes/title/(\d{2}[A-Z]?)"')
CHAPTER_LINK = re.compile(r'<a href="/statutes/chapter/(\d{2}[A-Z]?)/([0-9A-Za-z]+)">(.*?)</a>', re.DOTALL)
# A chapter whose name ends in "[Repealed.]" holds nothing but repeal notes; "[Repealed effective …]" is still in force.
CHAPTER_GONE = re.compile(r"\[(Repealed|Reserved|Expired)\.?\]\s*$", re.IGNORECASE)
TOKEN = re.compile(r"<i>\s*<strong>(.*?)</strong>\s*</i>|<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"^§§?\s*([0-9A-Za-z.\-]+?)(?:\s*,\s*\S+?|\s+(?:to|through|and)\s+\S+?)?\.(?:\s+|$)(.*)$")
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Transferred|Renumbered|Recodified|Omitted)", re.IGNORECASE)
HISTORY_START = re.compile(r"(Added|Amended|Derived|Formerly|Former|Recodified|Renumbered|Redesignated|\d{4},\s+No\.)")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest, hours=4.5):
    """Saves each chapter as <dest>/<TT>-<CCC>.html; stops after `hours` and resumes next run."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    stop = time.time() + hours * 3600
    toc = dest / "toc"
    toc.mkdir(exist_ok=True)

    def page(url, cache):
        # Title pages are kept too, so a resumed run does not spend 30 seconds on each again.
        if not cache.exists():
            get(url, cache, delay=DELAY)
        return cache.read_text(encoding="utf-8", errors="replace")

    index = page(f"{SITE}/statutes/", toc / "statutes.html")
    # The appendices hold executive orders, municipal charters and other texts that are not codified statutes.
    titles = list(dict.fromkeys(TITLE_LINK.findall(index)))
    print(f"Vermont: {len(titles)} titles on /statutes/, first {titles[:5]}")
    if not titles:
        raise SystemExit(f"no title links found on {SITE}/statutes/")
    chapters = []
    for title in titles:
        if time.time() > stop:
            break
        try:
            listing = page(f"{SITE}/statutes/title/{title}", toc / f"title-{title}.html")
        except Exception as error:
            print(f"title {title}: {error}")
            continue
        for found_title, chapter, name in CHAPTER_LINK.findall(listing):
            if found_title == title and not CHAPTER_GONE.search(text(name)) and (title, chapter) not in chapters:
                chapters.append((title, chapter))
    print(f"Vermont: {len(chapters)} chapters in force, first {chapters[:5]}")
    left = 0
    for title, chapter in chapters:
        target = dest / f"{title}-{chapter}.html"
        if target.exists():
            continue
        if time.time() > stop:
            left += 1
            continue
        try:
            get(f"{SITE}/statutes/fullchapter/{title}/{chapter}", target, delay=DELAY)
        except Exception as error:
            print(f"title {title} chapter {chapter}: {error}")
    # The INCOMPLETE file tells the GitHub workflow to keep what was fetched and run again instead of building.
    if left:
        print(f"Vermont: time budget reached with {left} chapters left; run fetch again to go on")
        (dest / "INCOMPLETE").write_text(f"{left} chapters left\n")
    else:
        (dest / "INCOMPLETE").unlink(missing_ok=True)


def cut_history(line):
    """Drops the history parenthesis at the end of a section's last paragraph."""
    stripped = line.rstrip()
    if not stripped.endswith(")"):
        return line
    depth = 0
    for i in range(len(stripped) - 1, -1, -1):
        if stripped[i] == ")":
            depth += 1
        elif stripped[i] == "(":
            depth -= 1
            if depth == 0:
                return stripped[:i].rstrip() if HISTORY_START.match(stripped[i + 1:]) else line
    return line


def short(number):
    # "09A" → "9A", "082A" → "82A"
    return re.sub(r"^0+(?=\d)", "", number)


def section_url(title, chapter, sid):
    # Section pages pad the number to five digits ("/statutes/section/09/137/04461"); other numbers point at the chapter.
    found = re.match(r"^(\d+)([a-z]*)$", sid)
    if found:
        return f"{SITE}/statutes/section/{title}/{chapter}/{int(found.group(1)):05d}{found.group(2)}"
    return f"{SITE}/statutes/fullchapter/{title}/{chapter}"


def parse(page, title, chapter):
    body = page.split('class="item-list statutes-detail"', 1)[-1]
    body = re.split(r'<div class="sidebar"', body, maxsplit=1)[0]
    items, current = [], None
    for group, paragraph in TOKEN.findall(body):
        if group:
            # "Subchapter 001: General" → "Subchapter 1: General"
            name = re.sub(r"^(Subchapter|Article|Part)\s+0*(?=\d)", r"\1 ", text(group))
            if name:
                items.append(Group(name))
            current = None
            continue
        line = text(paragraph)
        if not line:
            continue
        head = HEAD.match(line) if re.match(r"\s*<b>\s*§", paragraph) else None
        if head:
            current = {"sid": head.group(1), "title": head.group(2).strip().rstrip("."), "lines": []}
            items.append(current)
        elif current is not None:
            current["lines"].append(line)
    out = []
    for item in items:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = list(item["lines"])
        if lines:
            lines[-1] = cut_history(lines[-1])
        lines = [line for line in lines if line]
        # A repealed number keeps only "§ 4466. Repealed. 1987, No. 74, § 2(b).", which is not law.
        if not lines and GONE.match(item["title"]):
            continue
        sid = item["sid"]
        out.append(Section(sid, item["title"], lines, f"{short(title)} V.S.A. § {sid}", section_url(title, chapter, sid)))
    # Headings left with no section after them say nothing.
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-vt", "Vermont law", SOURCE)
    for path in sorted(Path(source).glob("*-*.html"), key=lambda p: natural(p.stem)):
        found = re.match(r"^(\d{2}[A-Z]?)-([0-9A-Za-z]+)$", path.stem)
        if not found:
            continue
        title, chapter = found.groups()
        page = path.read_text(encoding="utf-8", errors="replace")
        items = parse(page, title, chapter)
        if not any(isinstance(i, Section) for i in items):
            continue
        heading = re.search(r'<h2 class="statute-title">(.*?)</h2>', page, re.DOTALL)
        sub = re.search(r'<h3 class="statute-chapter">(.*?)</h3>', page, re.DOTALL)
        title_name = text(heading.group(1)).split(":", 1)[-1].strip() if heading else ""
        chapter_name = text(sub.group(1)).split(":", 1)[-1].strip() if sub else ""
        doc_title = f"Vermont Statutes Title {short(title)}" + (f" ({title_name})" if title_name else "") + f", Chapter {short(chapter)}" + (f". {chapter_name}" if chapter_name else "")
        meta = {"title": doc_title, "title_number": short(title), "chapter": short(chapter), "source": f"{SITE}/statutes/fullchapter/{title}/{chapter}"}
        corpus.add(f"title{short(title)}/ch-{short(chapter)}", doc_title, meta, items, label=f"{short(title)} V.S.A. chapter {short(chapter)}", extent="Vermont")
    return corpus.finish({"attribution": "Vermont Statutes, from the Vermont Statutes Online of the Vermont General Assembly (legislature.vermont.gov), an unofficial copy of the Vermont Statutes Annotated."})


SAMPLES = [
    ("9 V.S.A. § 4461", "A security deposit is any advance, deposit, or prepaid rent"),
]
# About 1,480 chapters are in force (title pages seen in 2025) and a sample of 14 averaged 13.5 section numbers, so about 20,000 numbers, some repealed.
# Vaquill-AI/open-us-law counted 23,521 including the appendices and repealed numbers; 70% of about 18,500 kept sections is about 13,000.
MIN_SECTIONS = 13000
