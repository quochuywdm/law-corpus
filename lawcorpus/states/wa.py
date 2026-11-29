"""Revised Code of Washington from app.leg.wa.gov, where "default.aspx?cite=<chapter>&full=true" shows a whole chapter.

Each section starts at <a name='49.60.180'>, then its caption in the second <h3>, its text as <div> paragraphs, and its history in brackets, which is left out with the notes after it.
app.leg.wa.gov's robots.txt asks every crawler to stay out; it is read anyway since 29/11/2026.
"""
import json
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://app.leg.wa.gov/RCW/"
SOURCE = "https://app.leg.wa.gov/RCW/ (Revised Code of Washington, Washington State Legislature)"
TITLE_LINK = re.compile(r"default\.aspx\?Cite=([0-9]+[A-Z]?)['\"]")
CHAPTER_ROW = re.compile(r"cite=([0-9]+[A-Z]?\.[0-9]+[A-Z]?)'>\1</a></td><td[^>]*>(.*?)</td>", re.DOTALL)
START = re.compile(r"<a name='([0-9]+[A-Z]?\.[0-9]+[A-Z]?\.[0-9]+[A-Z]?)'\s*></a>")
CAPTION = re.compile(r"<h3>(?!<a)(.*?)</h3>", re.DOTALL)
HISTORY = re.compile(r'<div style="margin-top:15pt|<h3>NOTES:', re.IGNORECASE)
LEAF = re.compile(r"<div\b[^>]*>((?:(?!<div\b).)*?)</div>", re.DOTALL | re.IGNORECASE)
ROW = re.compile(r"<tr\b.*?</tr>", re.DOTALL | re.IGNORECASE)
CELL = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
GONE = re.compile(r"^\[?(Repealed|Expired|Reserved|Recodified|Decodified)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    names_file = dest / "chapters.json"
    names = json.loads(names_file.read_text()) if names_file.exists() else {}
    if not names:
        top = get(SITE + "default.aspx", delay=1).decode("utf-8", errors="replace")
        titles = list(dict.fromkeys(TITLE_LINK.findall(top)))
        print(f"Washington: {len(titles)} titles, first {titles[:5]}")
        if len(titles) < 80:
            raise SystemExit(f"only {len(titles)} title links on {SITE}default.aspx")
        for title in titles:
            page = get(f"{SITE}default.aspx?Cite={title}", delay=1).decode("utf-8", errors="replace")
            listing = page.split('class="list-heading">Chapters', 1)[-1]
            for chapter, name in CHAPTER_ROW.findall(listing):
                if chapter.split(".")[0] == title:
                    names[chapter] = text(name).rstrip(".")
        names_file.write_text(json.dumps(names, ensure_ascii=False, indent=0))
    print(f"Washington: {len(names)} chapters")

    def one(chapter):
        target = dest / f"{chapter}.html"
        if target.exists():
            return
        try:
            get(f"{SITE}default.aspx?cite={chapter}&full=true", target, delay=1)
        except Exception as error:
            print(f"{chapter}: {error}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, sorted(names, key=natural)))


def body_lines(fragment):
    lines = []
    for row in ROW.findall(fragment):
        cells = [text(cell) for cell in CELL.findall(row)]
        if any(cells):
            lines.append(" | ".join(cells))
    fragment = ROW.sub("", fragment)
    for inner in LEAF.findall(fragment):
        line = text(inner)
        if line:
            lines.append(line)
    return lines


def parse(page):
    items = []
    starts = list(START.finditer(page))
    for index, start in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(page)
        chunk = page[start.end():end]
        sid = start.group(1)
        caption = CAPTION.search(chunk)
        heading = text(caption.group(1)).rstrip(".") if caption else ""
        rest = chunk[caption.end():] if caption else chunk
        stop = HISTORY.search(rest)
        lines = body_lines(rest[:stop.start()] if stop else rest)
        # Part headings sit at anchors like 26.26A.09999 with no caption; they become headings, not sections.
        if not heading and lines and len(lines) <= 3:
            items.append(Group(". ".join(title_case(line) if line.isupper() else line for line in lines)))
            continue
        if GONE.match(heading) and not lines:
            continue
        if not lines:
            continue
        items.append(Section(sid, heading, lines, f"RCW {sid}", f"{SITE}default.aspx?cite={sid}"))
    return items


def build(source, out):
    corpus = Corpus(out, "us-wa", "Washington law", SOURCE)
    source = Path(source)
    names = json.loads((source / "chapters.json").read_text()) if (source / "chapters.json").exists() else {}
    for path in sorted(source.glob("*.html"), key=lambda p: natural(p.stem)):
        items = parse(path.read_text(encoding="utf-8", errors="replace"))
        if not items:
            continue
        chapter = path.stem
        name = names.get(chapter, "")
        doc_title = f"RCW Chapter {chapter}" + (f" ({title_case(name) if name.isupper() else name})" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}default.aspx?cite={chapter}&full=true"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Washington")
    return corpus.finish({"attribution": "Revised Code of Washington, from the Washington State Legislature (app.leg.wa.gov)."})


SAMPLES = [
    ("RCW 49.60.180", "It is an unfair practice for any employer"),
    ("RCW 59.18.260", "If any moneys are paid to the landlord by the tenant as a deposit or as security"),
]
MIN_SECTIONS = 40000
