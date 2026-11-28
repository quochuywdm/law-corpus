"""South Dakota Codified Laws from the Legislature's statute API (sdlegislature.gov/api/Statutes/Statute/<chapter>).

The chapter list comes from the official sitemap (sdlegislature.gov/Statutes.xml). One request returns a whole chapter as HTML converted from Word: a table of contents first, then each section as a "1-1-1. Catchline." paragraph, its text, and a "Source:" line that is editorial and left out.
"""
import json
import re
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text, title_case

SITEMAP = "https://sdlegislature.gov/Statutes.xml"
CHAPTER_API = "https://sdlegislature.gov/api/Statutes/Statute/{chapter}"
SOURCE = "https://sdlegislature.gov/Statutes (South Dakota Legislature)"
LOC = re.compile(r"<loc>([^<]+)</loc>")
CHAPTER_URL = re.compile(r"/Statutes/([0-9]+[A-Z]?-[0-9A-Z.]+)$")
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def chapters_from_sitemap():
    index = get(SITEMAP, delay=1).decode("utf-8", errors="replace")
    found = []
    for part in LOC.findall(index):
        for url in LOC.findall(get(part, delay=1).decode("utf-8", errors="replace")):
            match = CHAPTER_URL.search(url)
            if match and match.group(1) not in found:
                found.append(match.group(1))
    return sorted(found, key=natural)


def fetch_one(dest, chapter):
    target = dest / f"{chapter}.json"
    if target.exists():
        return
    try:
        data = get(CHAPTER_API.format(chapter=chapter), delay=1.0)
    except Exception as error:
        # A busy answer for one chapter must not stop the rest; the next run fetches what is missing.
        print(f"chapter {chapter}: {error}")
        return
    if b'"Html":"<' in data:
        target.write_bytes(data)


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    chapters = chapters_from_sitemap()
    (dest / "chapters.txt").write_text("\n".join(chapters) + "\n")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda chapter: fetch_one(dest, chapter), chapters))


def chapter_sections(page_html, chapter):
    body = page_html.split("<body", 1)[-1]
    header = re.compile(r"^(" + re.escape(chapter) + r"-[0-9A-Z.]*[0-9A-Z])\.\s+(.*)$")
    items, current = [], None
    for raw in PARAGRAPH.findall(body):
        line = text(raw)
        if not line:
            continue
        match = header.match(line)
        if match:
            # A repealed group repeats its numbers before the note ("13-7-28, 13-7-29. Repealed by …").
            title = re.sub(r"^[0-9A-Z.\-]+(?:,\s*[0-9A-Z.\-]+)*\.\s+", "", match.group(2))
            current = {"sid": match.group(1), "title": title.rstrip("."), "lines": [], "closed": False}
            items.append(current)
            continue
        if current is None or current["closed"]:
            continue
        if line.startswith("Source:"):
            current["closed"] = True
            continue
        current["lines"].append(line)
    sections = []
    for item in items:
        # Some tables of contents print "24-4-7. Catchline." like a real heading; those entries have no text, and neither do repealed numbers.
        if not item["lines"]:
            continue
        sid = item["sid"]
        sections.append(Section(sid, item["title"], item["lines"], f"S.D. Codified Laws § {sid}", f"https://sdlegislature.gov/Statutes/{sid}"))
    return sections


def build(source, out):
    corpus = Corpus(out, "us-sd", "South Dakota law", SOURCE)
    for path in sorted(Path(source).glob("*.json"), key=lambda p: natural(p.stem)):
        chapter = path.stem
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        items = chapter_sections(data.get("Html") or "", chapter)
        if not items:
            continue
        name = title_case(text(data.get("CatchLine") or ""))
        doc_title = f"South Dakota Codified Laws chapter {chapter}" + (f". {name}" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"https://sdlegislature.gov/Statutes/{chapter}"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="South Dakota")
    return corpus.finish({"attribution": "South Dakota Codified Laws, from the South Dakota Legislature (sdlegislature.gov)."})


SAMPLES = [
    ("S.D. Codified Laws § 1-1-1", "sovereignty and jurisdiction of this state"),
]
MIN_SECTIONS = 15000
