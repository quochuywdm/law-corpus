"""Revised Statutes of Missouri from revisor.mo.gov, one "View entire chapter" page (ViewChapter.aspx) per chapter; URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).

Each section is a div.norm: a bold "441.005. Definitions. — " head, the text in p.norm, then div.foot with the history and case notes, which are left out.
A chapter whose page fails is rebuilt from its section list and one OneSection.aspx page per section, which use the same div.norm block.
"""
import re
import time
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text

SITE = "https://revisor.mo.gov/main/"
SOURCE = "https://revisor.mo.gov (Revised Statutes of Missouri, Missouri Revisor of Statutes)"
CHAPTER_LINK = re.compile(r'<a[^>]*href="[^"]*OneChapter\.aspx\?chapter=(\d+)"[^>]*>(.*?)</a>', re.DOTALL)
TITLE_GROUP = re.compile(r"<summary>(.*?)</summary>(.*?)</details>", re.DOTALL)
SECTION_LINK = re.compile(r"[?&]section=(\d+\.\d+[A-Za-z]?)")
BLOCK = '<div class="norm"'
HEAD_START = '<span class="bold">'
HEAD_END = re.compile(r"—\s*</span>")
SID_HEAD = re.compile(r"^(\d+\.\d+[A-Za-z]?)\.\s*(.*)$")
VERSION = re.compile(r"-{5,}\s*(\d+\.\d+[A-Za-z]?)\s+(\d{1,2}/\d{1,2}/\d{4})\s*-{5,}")
PIECE = re.compile(r"<p\b[^>]*>|<div\b[^>]*>|<tr\b[^>]*>|<br\s*/?>", re.IGNORECASE)
GONE = re.compile(r"^(Repealed|Transferred|Expired|Reserved|Renumbered)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def clean(fragment):
    # The site pads some paragraphs with soft hyphens.
    return text(fragment).replace("\xad", "").strip()


def chapters(home):
    """(number, name, title) for every chapter linked from Home.aspx, grouped under its title."""
    found = {}
    for summary, body in TITLE_GROUP.findall(home):
        # The summary is "Chs. 441-448" then the title, each in its own span.
        spans = re.findall(r"<span[^>]*>(.*?)</span>", summary, re.DOTALL)
        title = clean(spans[-1]) if spans else clean(summary)
        for number, name in CHAPTER_LINK.findall(body):
            found.setdefault(number, (clean(name).split(" ", 1)[-1] if clean(name).startswith(number) else clean(name), title))
    for number, name in CHAPTER_LINK.findall(home):
        found.setdefault(number, (clean(name).split(" ", 1)[-1], ""))
    return [(n, name, title) for n, (name, title) in sorted(found.items(), key=lambda kv: int(kv[0]))]


def has_sections(page):
    return BLOCK in page and '<span class="bold">' in page


def chapter_from_sections(number):
    """Fallback: the chapter's section list, then each section page, joined into the same div.norm blocks."""
    toc = get(f"{SITE}OneChapter.aspx?chapter={number}", delay=1.0).decode("utf-8", errors="replace")
    numbers = [s for s in dict.fromkeys(SECTION_LINK.findall(toc)) if s.split(".")[0] == number]
    blocks = []
    for sid in numbers:
        try:
            page = get(f"{SITE}OneSection.aspx?section={sid}", delay=1.0).decode("utf-8", errors="replace")
        except Exception as error:
            print(f"section {sid}: {error}")
            continue
        start = page.find(BLOCK)
        end = page.find('<div class="foot"', start)
        if start >= 0:
            blocks.append(page[start:end if end > 0 else len(page)] + "</div>")
    print(f"chapter {number}: rebuilt from {len(blocks)} of {len(numbers)} section pages")
    return "\n".join(blocks)


def fetch_chapter(dest, number):
    target = dest / f"{number}.html"
    if target.exists():
        return
    try:
        page = get(f"{SITE}ViewChapter.aspx?chapter={number}", delay=2.0).decode("utf-8", errors="replace")
        if not has_sections(page):
            print(f"chapter {number}: entire-chapter page has no sections, using section pages")
            page = chapter_from_sections(number)
    except Exception as error:
        print(f"chapter {number}: {error}")
        return
    if has_sections(page):
        start = page.find(BLOCK)
        end = page.find('id="BOTTOM"', start)
        target.write_text(page[start:end if end > 0 else len(page)], encoding="utf-8")


def fetch(dest, hours=4.5):
    """One request at a time with two seconds between them: the site warns that a whole chapter takes a while to build."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    stop = time.time() + hours * 3600
    home = get(SITE + "Home.aspx", delay=2.0).decode("utf-8", errors="replace")
    found = chapters(home)
    print(f"Home.aspx: {len(found)} chapters, first {[n for n, _, _ in found[:5]]}")
    (dest / "chapters.tsv").write_text("".join(f"{n}\t{name}\t{title}\n" for n, name, title in found), encoding="utf-8")
    left = 0
    for number, _, _ in found:
        if not (dest / f"{number}.html").exists() and time.time() > stop:
            left += 1
            continue
        fetch_chapter(dest, number)
    # Section pages, used when a chapter page fails, are slow; the INCOMPLETE file tells the GitHub workflow to keep what was fetched and run again.
    if left:
        print(f"Missouri: time budget reached with {left} chapters left; run fetch again to go on")
        (dest / "INCOMPLETE").write_text(f"{left} chapters left\n")
    else:
        (dest / "INCOMPLETE").unlink(missing_ok=True)


def split_head(chunk):
    """The bold head of a section block and the rest; the head ends with " — " and holds one spacer span."""
    start = chunk.find(HEAD_START)
    if start < 0:
        return None, chunk
    end = HEAD_END.search(chunk, start, start + 3000)
    if end:
        return chunk[start:end.start()], chunk[end.end():]
    closes = [m.end() for m in re.finditer(r"</span>", chunk[start:start + 3000])]
    if len(closes) < 2:
        return None, chunk
    return chunk[start:start + closes[1]], chunk[start + closes[1]:]


def body_lines(fragment):
    lines = []
    for piece in PIECE.split(fragment):
        line = clean(piece)
        if line:
            lines.append(line)
    return lines


def chapter_sections(page, chapter):
    raw = []
    for chunk in page.split(BLOCK)[1:]:
        head, rest = split_head(chunk)
        match = SID_HEAD.match(clean(head)) if head else None
        if not match:
            continue
        sid = match.group(1)
        heading = re.sub(r"\s*—\s*$", "", match.group(2)).strip().rstrip(".")
        # The text ends at the history box or, when there is none, at the dashed line naming the version.
        version = VERSION.search(rest)
        body = rest[:version.start()] if version else rest
        body = body.split('<div class="foot"', 1)[0]
        raw.append((sid, heading, body_lines(body), version.group(2) if version else ""))
    counts = {}
    for sid, _, _, _ in raw:
        counts[sid] = counts.get(sid, 0) + 1
    items = []
    for sid, heading, lines, effective in raw:
        if not lines and GONE.match(heading):
            continue
        if not lines:
            continue
        # A section with more than one version in force or pending shows each one; the date tells them apart.
        if counts[sid] > 1 and effective:
            heading = f"{heading} (version effective {effective})"
        items.append(Section(sid, heading, lines, f"Mo. Rev. Stat. § {sid}", f"{SITE}OneSection.aspx?section={sid}"))
    return items


def build(source, out):
    source = Path(source)
    names = {}
    listing = source / "chapters.tsv"
    if listing.exists():
        for row in listing.read_text(encoding="utf-8").splitlines():
            parts = row.split("\t")
            if len(parts) >= 2:
                names[parts[0]] = parts[1:]
    corpus = Corpus(out, "us-mo", "Missouri law", SOURCE)
    for path in sorted(source.glob("*.html"), key=lambda p: natural(p.stem)):
        chapter = path.stem
        items = chapter_sections(path.read_text(encoding="utf-8", errors="replace"), chapter)
        if not items:
            continue
        name, title = (names.get(chapter, []) + ["", ""])[:2]
        doc_title = f"Revised Statutes of Missouri, Chapter {chapter}" + (f". {name}" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "rsmo_title": title, "source": f"{SITE}OneChapter.aspx?chapter={chapter}"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Missouri")
    return corpus.finish({"attribution": "Revised Statutes of Missouri, from the Missouri Revisor of Statutes (revisor.mo.gov)."})


SAMPLES = [
    ("Mo. Rev. Stat. § 535.300", "security deposit in excess of two months' rent"),
    ("Mo. Rev. Stat. § 441.005", "the owner or lessor of the premises"),
]
# coverage.yml of Vaquill-AI/open-us-law counts 29,296 Missouri statute sections; the floor is about 70% of that.
MIN_SECTIONS = 20000
