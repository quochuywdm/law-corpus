"""Nevada Revised Statutes from the Legislature's chapter pages (leg.state.nv.us/NRS/NRS-<chapter>.html).

A page opens with a table of contents (COLeadline lines, skipped), then each section is <p class="SectBody"> with span.Section "118A.242" and span.Leadline as its heading, followed by more SectBody paragraphs.
The SourceNote paragraph after each section is its history and is left out; DocHeading paragraphs are the group headings.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://www.leg.state.nv.us/NRS/"
SOURCE = "https://www.leg.state.nv.us/NRS/ (Nevada Legislature, Legislative Counsel Bureau)"
CHAPTER_LINK = re.compile(r'href="(?:https?://www\.leg\.state\.nv\.us)?(?:/NRS/)?(NRS-[0-9]+[A-Z]?)\.html"', re.IGNORECASE)
PARAGRAPH = re.compile(r"<p\b[^>]*?class=[\"']?([\w-]+)[\"']?[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
SECTION_SPAN = re.compile(r"<span\s+class=[\"']?Section[\"']?\s*>(.*?)</span>", re.DOTALL | re.IGNORECASE)
LEADLINE = re.compile(r"<span\s+class=[\"']?Leadline[\"']?\s*>(.*?)</span>", re.DOTALL | re.IGNORECASE)
ANCHOR = re.compile(r"<a\s+name=[\"']?(NRS[\w]+)[\"']?", re.IGNORECASE)
# The Wingdings arrow marks text that runs on flush left after a list; it is a layout sign, not text.
WINGDINGS = re.compile(r"<span[^>]*Wingdings[^>]*>.*?</span>", re.DOTALL | re.IGNORECASE)
BODY = ("SectBody", "NRStable", "Level")
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Transferred|Renumbered)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = get(SITE, delay=1).decode("cp1252", errors="replace")
    chapters = list(dict.fromkeys(CHAPTER_LINK.findall(index)))
    print(f"Nevada: {len(chapters)} chapters in the index, first {chapters[:5]}")
    if not chapters:
        raise SystemExit(f"no chapter links found on {SITE}")

    def one(name):
        target = dest / f"{name}.html"
        if target.exists():
            return
        try:
            get(f"{SITE}{name}.html", target, delay=1)
        except Exception as error:
            print(f"{name}: {error}")

    # robots.txt sets no crawl delay and the pages are static files, so two workers are polite enough.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, chapters))


def chapter_of(stem):
    # "NRS-001A" → "1A", "NRS-000" → "0"
    return re.sub(r"^0+(?=\d)", "", stem[len("NRS-"):])


def parse(page, stem):
    items, current = [], None
    for kind, inner in PARAGRAPH.findall(page.split("<body", 1)[-1]):
        if kind.startswith("DocHeading"):
            name = text(inner)
            if name:
                items.append(Group(title_case(name)))
            current = None
        elif kind == "SourceNote":
            current = None
        elif kind.startswith(BODY):
            inner = WINGDINGS.sub("", inner)
            number = SECTION_SPAN.search(inner)
            if number:
                lead = LEADLINE.search(inner)
                anchor = ANCHOR.search(inner)
                rest = inner[lead.end():] if lead else inner[number.end():]
                current = {"sid": text(number.group(1)), "title": text(lead.group(1)).rstrip(".") if lead else "",
                           "anchor": anchor.group(1) if anchor else "", "lines": []}
                items.append(current)
                first = text(rest)
                if first:
                    current["lines"].append(first)
            elif current is not None:
                line = text(inner)
                if line:
                    current["lines"].append(line)
    return to_items(items, stem)


def to_items(raw, stem):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
            continue
        # A repealed number keeps a heading and at most a pointer to the repealing act, which is not law.
        if GONE.match(item["title"]) and all(line.startswith(("(", "[")) for line in item["lines"]):
            continue
        sid = item["sid"]
        url = f"{SITE}{stem}.html" + (f"#{item['anchor']}" if item["anchor"] else "")
        out.append(Section(sid, item["title"], item["lines"], f"Nev. Rev. Stat. § {sid}", url))
    # Headings left with no section after them say nothing.
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-nv", "Nevada law", SOURCE)
    for path in sorted(Path(source).glob("NRS-*.html"), key=lambda p: natural(p.stem)):
        page = path.read_text(encoding="cp1252", errors="replace")
        items = parse(page, path.stem)
        if not any(isinstance(i, Section) for i in items):
            continue
        chapter = chapter_of(path.stem)
        # The <title> reads "NRS: CHAPTER 118A - LANDLORD AND TENANT: DWELLINGS".
        found = re.search(r"<title>(.*?)</title>", page, re.DOTALL | re.IGNORECASE)
        name = text(found.group(1)).split(" - ", 1)[-1] if found and " - " in text(found.group(1)) else ""
        doc_title = f"Nevada Revised Statutes Chapter {chapter}" + (f" ({title_case(name)})" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}{path.stem}.html"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="Nevada")
    return corpus.finish({"attribution": "Nevada Revised Statutes, from the Nevada Legislature (leg.state.nv.us)."})


SAMPLES = [
    ("Nev. Rev. Stat. § 118A.242", "The landlord may not demand or receive a security deposit or a surety bond"),
]
# The index lists 824 chapters; Vaquill-AI/open-us-law estimates 24,000-28,000 distinct sections, and 70% of the low end is about 16,000.
MIN_SECTIONS = 16000
