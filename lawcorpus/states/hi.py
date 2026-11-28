"""Hawaii Revised Statutes from the Legislature's file tree (data.capitol.hawaii.gov/hrscurrent/), one Word-made HTML page per section.

www.capitol.hawaii.gov sits behind a Cloudflare rule that blocks GitHub's machines, so pages are read from data.capitol.hawaii.gov, the Legislature's own host for the same files, whose robots.txt allows them; citations link to the www address readers use.
A page holds "§521-44  Security deposits." in bold, the text, a "[L 1972, c 132, …]" history and red notes (class XNotes…); the history and notes are left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import time
import urllib.parse
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://data.capitol.hawaii.gov"
PUBLIC = "https://www.capitol.hawaii.gov"
SOURCE = "https://www.capitol.hawaii.gov/hrscurrent (Hawaii State Legislature), read from data.capitol.hawaii.gov"
VOLUME = re.compile(r'HREF="(/hrscurrent/Vol[^"/]+/)"', re.IGNORECASE)
CHAPTER = re.compile(r'HREF="(/hrscurrent/Vol[^"/]+/HRS\d+[A-Z]*/)"', re.IGNORECASE)
PAGE = re.compile(r'HREF="(/hrscurrent/Vol[^"/]+/HRS\d+[A-Z]*/HRS_[^"/]+\.htm)"', re.IGNORECASE)
PARAGRAPH = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.DOTALL | re.IGNORECASE)
# A bold heading can be cut in pieces ("<b>§1</b>-<b>2 Certain laws…</b>"), so a few characters may sit between bold runs.
BOLD_START = re.compile(r"^\s*((?:<b>.*?</b>(?:[^<\w()]{0,3}(?=<b>))?\s*)+)(.*)$", re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"^\[?\s*(§§?)\s*([0-9][0-9A-Za-z:.\-]*?)\.?\]?(?:\s+(.*))?$")
# Used only when a page has no bold heading: the catchline runs to the first period.
PLAIN_HEAD = re.compile(r"^\[?\s*§§?\s*([0-9][0-9A-Za-z:.\-]*?)\.?\]?\s+([^.]{1,200})\.\s+(.*)$")
# The history is the last bracket of a section, such as "[L 1972, c 132, pt of §1; am L 2015, c 29, §3]".
HISTORY_TAIL = re.compile(r"\s*\[\s*(?:(?:am|ren|gen ch|Am)\s+)?(?:L|PC|CC|RL|RLH|SLH|CL|OL|HRS|Act|Laws)\b[^\[\]]*\d{4}[^\[\]]*\]\s*$")
GONE = re.compile(r"^(?:to\s+\S+\s+)?\[?(REPEALED|RESERVED|RENUMBERED|TRANSFERRED|EXPIRED|OMITTED|DELETED)\b", re.IGNORECASE)
# A repealed section keeps only its history, sometimes without brackets ("L 1976, c 77, §1.").
HISTORY_LINE = re.compile(r"^\[?\s*(?:(?:am|ren|gen ch)\s+)?(?:L|PC|CC|RL|RLH|SLH|CL|OL)\b[^a-z]*\d{4}")


def clean(fragment):
    # Word pages use non-breaking hyphens in section numbers ("§521‑69.5").
    return text(fragment).replace("\u2011", "-").replace("\u00ad", "")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def robots_rules(site):
    """Crawl-delay and Disallow rules for "*" from a robots.txt; an unreadable file means no rules."""
    try:
        lines = get(site + "/robots.txt", delay=1).decode("utf-8", errors="replace").splitlines()
    except Exception as error:
        print(f"robots.txt: {error}")
        return 0.0, []
    delay, disallow, agents, in_rules, applies = 0.0, [], [], False, False
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if key.lower() == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
            applies = "*" in agents or "law-corpus" in agents
            continue
        in_rules = True
        if applies and key.lower() == "crawl-delay":
            try:
                delay = max(delay, float(value))
            except ValueError:
                pass
        elif applies and key.lower() == "disallow" and value:
            disallow.append(re.compile(re.escape(value).replace(r"\*", ".*").replace(r"\$", "$")))
    return delay, disallow


def listing(path, delay):
    return get(SITE + path, delay=delay).decode("utf-8", errors="replace")


def fetch_chapter(dest, chapter, delay, disallow):
    """Saves every page of one chapter folder; pages already saved are skipped, so a second run fills the gaps."""
    try:
        pages = list(dict.fromkeys(PAGE.findall(listing(chapter, delay))))
    except Exception as error:
        print(f"{chapter}: {error}")
        return 0
    saved = 0
    for path in pages:
        target = dest / path.lstrip("/")
        if target.exists() or any(rule.match(path) for rule in disallow):
            continue
        try:
            get(SITE + urllib.parse.quote(path), target, delay=delay)
            saved += 1
        except Exception as error:
            print(f"{path}: {error}")
    return saved


def fetch(dest, workers=3):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    crawl_delay, disallow = robots_rules(SITE)
    delay = max(1.0, crawl_delay)
    print(f"robots.txt: crawl-delay {crawl_delay or 'none'}, {len(disallow)} disallow rules; waiting {delay} s per request")
    volumes = list(dict.fromkeys(VOLUME.findall(listing("/hrscurrent/", delay))))
    print(f"{len(volumes)} volumes: {volumes[:3]}")
    chapters = []
    for volume in volumes:
        try:
            chapters += [c for c in dict.fromkeys(CHAPTER.findall(listing(volume, delay))) if c not in chapters]
        except Exception as error:
            print(f"{volume}: {error}")
    print(f"{len(chapters)} chapters: {chapters[:3]}")
    started = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        counts = list(pool.map(lambda c: fetch_chapter(dest, c, delay, disallow), chapters))
    print(f"saved {sum(counts)} new pages in {int(time.time() - started)} s")


def paragraphs(page):
    body = page.split("WordSection1", 1)[-1].split("id='pageLinks'", 1)[0]
    return PARAGRAPH.findall(body)


def chapter_name(page):
    """The second centered bold line of the chapter's index page ("RESIDENTIAL LANDLORD-TENANT CODE")."""
    names = [text(inner) for attrs, inner in paragraphs(page) if "center" in attrs.lower() and "<b" in inner.lower()]
    names = [n for n in names if n and not n.upper().startswith("CHAPTER")]
    return names[0] if names else ""


def page_items(page, url):
    """Groups and sections of one section page; notes after the history are not law and are left out."""
    items, current, joined = [], None, False
    for attrs, inner in paragraphs(page):
        line = clean(inner)
        # Notes may also follow a part heading, before the section starts; those are skipped, not an end.
        if "xnotes" in attrs.lower():
            if current is not None:
                break
            joined = False
            continue
        if not line:
            joined = False
            continue
        bold = BOLD_START.match(inner)
        head = HEAD.match(clean(bold.group(1))) if bold else None
        plain = PLAIN_HEAD.match(line) if current is None and not head else None
        if plain:
            current = {"sid": plain.group(1), "heading": plain.group(2).strip("[] "), "lines": [plain.group(3)], "gone": bool(GONE.match(plain.group(2)))}
            items.append(current)
        elif head:
            sid, rest = head.group(2), (head.group(3) or "").strip()
            heading = rest.strip("[] ").rstrip(".").strip()
            current = {"sid": sid, "heading": heading, "lines": [], "gone": bool(GONE.match(rest.lstrip("[ ")))}
            items.append(current)
            first = clean(bold.group(2))
            if first:
                current["lines"].append(first)
        elif current is None:
            # A part name centred over two lines in a row is one heading.
            if "center" in attrs.lower() and joined:
                items[-1] = Group(f"{items[-1].text} {line}")
            elif "center" in attrs.lower():
                items.append(Group(line))
                joined = True
        else:
            current["lines"].append(line)
    out = []
    for item in items:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = item["lines"]
        if lines:
            lines[-1] = HISTORY_TAIL.sub("", lines[-1]).strip()
        lines = [line for line in lines if line]
        if item["gone"] and all(HISTORY_LINE.match(line) for line in lines):
            continue
        sid = item["sid"]
        out.append(Section(sid, item["heading"], lines, f"Haw. Rev. Stat. § {sid}", url))
    return out


def build(source, out):
    corpus = Corpus(out, "us-hi", "Hawaii law", SOURCE)
    folders = [p for p in Path(source).glob("hrscurrent/*/HRS*") if p.is_dir()]
    for folder in sorted(folders, key=lambda p: natural(p.name)):
        number = re.sub(r"^HRS0*", "", folder.name)
        files = sorted(folder.glob("HRS_*.htm"), key=lambda p: natural(p.stem))
        name, items = "", []
        for file in files:
            page = file.read_text(encoding="utf-8-sig", errors="replace")
            rel = file.relative_to(source).as_posix()
            if file.stem.endswith("-"):
                name = chapter_name(page)
                continue
            items += page_items(page, f"{PUBLIC}/{rel}")
        # A group left with no section after it says nothing.
        while items and isinstance(items[-1], Group):
            items.pop()
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"Hawaii Revised Statutes chapter {number}" + (f". {title_case(name)}" if name else "")
        index = f"{PUBLIC}/{folder.relative_to(source).as_posix()}/HRS_{folder.name[3:]}-.htm"
        meta = {"title": doc_title, "chapter": number, "source": index}
        corpus.add(f"ch-{number}", doc_title, meta, items, label=f"Chapter {number}", extent="Hawaii")
    return corpus.finish({"attribution": "Hawaii Revised Statutes, from the Hawaii State Legislature (capitol.hawaii.gov)."})


SAMPLES = [
    ("Haw. Rev. Stat. § 521-44", "one month's rent"),
    ("Haw. Rev. Stat. § 521-1", "Residential Landlord-Tenant Code"),
]
# About 70% of the 22,973 section pages the file tree listed in November 2026; a few percent of those are repealed numbers.
MIN_SECTIONS = 15000
