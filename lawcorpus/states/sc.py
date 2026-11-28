"""South Carolina Code of Laws from the Legislative Services Agency's chapter pages (scstatehouse.gov/code/t<NN>c<NNN>.php).

The text sits in div#contentsection as lines split by <br />: centred divs name the chapter and articles, a bold span "SECTION 27-40-410." starts a section with its heading after it, then the text.
The "HISTORY:" line and the editor's notes after it are left out. The site says the code text may be copied without asking. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import html
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, title_case

SITE = "https://www.scstatehouse.gov"
SOURCE = "https://www.scstatehouse.gov/code/statmast.php (South Carolina Legislative Services Agency)"
TITLE_LINK = re.compile(r'href="/code/title(\d+)\.php"')
CHAPTER_LINK = re.compile(r'href="/code/(t(\d+)c([0-9A-Za-z]+))\.php"')
CENTRE = re.compile(r"<div[^>]*text-align:\s*center[^>]*>(.*?)</div>", re.DOTALL | re.IGNORECASE)
BOLD_SECTION = re.compile(r"<span[^>]*font-weight:\s*bold[^>]*>\s*(SECTIONS?\s.*?)</span>", re.DOTALL | re.IGNORECASE)
TAG = re.compile(r"<[^>]+>")
HEAD = re.compile(r"^SECTIONS?\s+([0-9A-Za-z.\-]+?)(?:\s*,\s*\S+?|\s+(?:to|through|and)\s+\S+?)?\.(?:\s+|$)(.*)$", re.IGNORECASE)
LABEL = re.compile(r"^(ARTICLE|Subarticle|PART|Subpart|SUBCHAPTER)\s+[0-9A-Za-z.\-]+$", re.IGNORECASE)
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Transferred|Renumbered|Recodified|Omitted)", re.IGNORECASE)
CENTRE_MARK = "\x01"
SECTION_MARK = "\x02"


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    master = get(f"{SITE}/code/statmast.php", delay=1).decode("cp1252", errors="replace")
    titles = list(dict.fromkeys(TITLE_LINK.findall(master)))
    print(f"South Carolina: {len(titles)} titles on statmast.php, first {titles[:5]}")
    if not titles:
        # The master page listed titles 1 to 63 when it was last seen.
        titles = [str(n) for n in range(1, 64)]
    chapters = []
    for title in titles:
        try:
            page = get(f"{SITE}/code/title{title}.php", delay=1).decode("cp1252", errors="replace")
        except Exception as error:
            print(f"title {title}: {error}")
            continue
        chapters += [stem for stem, _, _ in CHAPTER_LINK.findall(page)]
    chapters = list(dict.fromkeys(chapters))
    print(f"South Carolina: {len(chapters)} chapter pages, first {chapters[:5]}")

    def one(stem):
        target = dest / f"{stem}.html"
        if target.exists():
            return
        try:
            get(f"{SITE}/code/{stem}.php", target, delay=1)
        except Exception as error:
            print(f"{stem}: {error}")

    # robots.txt sets no crawl delay, so two workers keep the run short without pressing the site.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, chapters))


def lines_of(page):
    """The content area as text lines; centred lines and section heads carry a mark in front."""
    body = page.split('id="contentsection"', 1)[-1]
    body = re.split(r'<div id="footer"|<!--\s*mainwidepanel', body, maxsplit=1)[0]
    body = CENTRE.sub(lambda m: "<br />" + CENTRE_MARK + m.group(1) + "<br />", body)
    body = BOLD_SECTION.sub(lambda m: "<br />" + SECTION_MARK + m.group(1), body)
    for raw in re.split(r"<br\s*/?>", body, flags=re.IGNORECASE):
        line = re.sub(r"\s+", " ", html.unescape(TAG.sub("", raw))).strip()
        if line.strip(CENTRE_MARK + SECTION_MARK + " "):
            yield line


def parse(page, url):
    """Returns (chapter name, items) for one chapter page."""
    chapter_name, items, current, label, after_history = None, [], None, None, False
    for line in lines_of(page):
        centred, bold = line.startswith(CENTRE_MARK), line.startswith(SECTION_MARK)
        line = line.lstrip(CENTRE_MARK + SECTION_MARK + " ")
        # Only the bold span starts a section, so a text line that begins "Section 12-36-920" stays text.
        head = HEAD.match(line) if bold else None
        if label and not centred:
            items.append(Group(label))
            label = None
        if head:
            current = {"sid": head.group(1), "title": head.group(2).strip().rstrip("."), "lines": []}
            after_history = False
            items.append(current)
        elif centred:
            if label:
                items.append(Group(f"{label}. {line}"))
                label = None
            elif LABEL.match(line):
                label = title_case(line.split()[0]) + " " + line.split()[1]
            elif re.match(r"^CHAPTER\s", line, re.IGNORECASE):
                chapter_name = ""
            elif chapter_name == "":
                chapter_name = line
            current = None
        elif line.upper().startswith("HISTORY:"):
            # Everything from the history line to the next section is history and editor's notes.
            after_history = True
        elif current is not None and not after_history:
            current["lines"].append(line)
    if label:
        items.append(Group(label))
    return chapter_name or "", to_items(items, url)


def to_items(raw, url):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
            continue
        if not item["lines"] and GONE.match(item["title"]):
            continue
        sid = item["sid"]
        out.append(Section(sid, item["title"], item["lines"], f"S.C. Code Ann. § {sid}", url))
    # Headings left with no section after them say nothing.
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-sc", "South Carolina law", SOURCE)
    for path in sorted(Path(source).glob("t*c*.html"), key=lambda p: natural(p.stem)):
        found = re.match(r"t(\d+)c([0-9A-Za-z]+)$", path.stem)
        if not found:
            continue
        title, chapter = found.group(1), re.sub(r"^0+(?=\d)", "", found.group(2))
        url = f"{SITE}/code/{path.stem}.php"
        name, items = parse(path.read_text(encoding="cp1252", errors="replace"), url)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"South Carolina Code Title {title}, Chapter {chapter}" + (f" ({name})" if name else "")
        meta = {"title": doc_title, "title_number": title, "chapter": chapter, "source": url}
        corpus.add(f"title{title}/ch-{chapter}", doc_title, meta, items, label=f"Title {title} Chapter {chapter}", extent="South Carolina")
    return corpus.finish({"attribution": "South Carolina Code of Laws (unannotated), from the South Carolina Legislative Services Agency (scstatehouse.gov); the site's online version is not the official code."})


SAMPLES = [
    ("S.C. Code Ann. § 27-40-410", "property or money held by the landlord as security must be returned"),
]
# Vaquill-AI/open-us-law counted 29,947 sections in 63 titles, repealed numbers included; with up to a fifth repealed, 70% of the rest is about 17,000.
MIN_SECTIONS = 17000
