"""West Virginia Code from the Legislature's code site (code.wvlegislature.gov): chapter pages list articles, article pages list sections, one page per section.

Chapters come from the site's chapter menu (select#sel-chapter). A section page holds div.sectiontext with <h4>§37-6A-2. Security deposits.</h4> and the text in <p> tags; the site shows no history notes.
The site's network did not answer GitHub's machines in a first probe, so fetch stops early with a clear message when the menu page cannot be read. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import time
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://code.wvlegislature.gov"
SOURCE = "https://code.wvlegislature.gov (West Virginia Legislature)"
OPTION = re.compile(r"<option value='([0-9]+[A-Z]?)'>(.*?)</option>", re.IGNORECASE)
PART = r"[0-9]+[A-Z]?"
SECTION_TEXT = re.compile(r"<div class='sectiontext[^']*'>(.*?)</div>", re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"<h4[^>]*>(.*?)</h4>", re.DOTALL | re.IGNORECASE)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
SID = re.compile(r"^§+\s*(" + PART + "-" + PART + r"-[0-9A-Za-z.]+?)\.?(?:\s+(.*))?$")
GONE = re.compile(r"^(Repealed|Reserved|Expired|Renumbered|Transferred)\b", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def robots_rules():
    """Crawl-delay and Disallow prefixes that apply to "*"; an unreadable robots.txt means none."""
    try:
        lines = get(SITE + "/robots.txt", delay=1).decode("utf-8", errors="replace").splitlines()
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
            disallow.append(value)
    return delay, disallow


def page(path, delay):
    return get(SITE + path, delay=delay).decode("utf-8", errors="replace")


def article_links(html_page, chapter):
    return list(dict.fromkeys(re.findall(r"href='(?:" + re.escape(SITE) + r")?/(" + re.escape(chapter) + "-" + PART + r")/'", html_page)))


def section_links(html_page, article):
    return list(dict.fromkeys(re.findall(r"href='(?:" + re.escape(SITE) + r")?/(" + re.escape(article) + r"-[0-9A-Za-z.]+)/'", html_page)))


def fetch_chapter(dest, chapter, delay):
    """Saves the chapter's article pages and every section page; files already saved are skipped."""
    try:
        articles = article_links(page(f"/{chapter}/", delay), chapter)
    except Exception as error:
        print(f"chapter {chapter}: {error}")
        return 0
    saved = 0
    for article in articles:
        listing = dest / "articles" / f"{article}.html"
        try:
            if not listing.exists():
                get(f"{SITE}/{article}/", listing, delay=delay)
            sections = section_links(listing.read_text(encoding="utf-8", errors="replace"), article)
        except Exception as error:
            print(f"article {article}: {error}")
            continue
        for sid in sections:
            target = dest / "sections" / f"{sid}.html"
            if target.exists():
                continue
            try:
                get(f"{SITE}/{sid}/", target, delay=delay)
                saved += 1
            except Exception as error:
                print(f"section {sid}: {error}")
    return saved


def fetch(dest, workers=3):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    (dest / "articles").mkdir(parents=True, exist_ok=True)
    (dest / "sections").mkdir(parents=True, exist_ok=True)
    crawl_delay, disallow = robots_rules()
    delay = max(1.0, crawl_delay)
    print(f"robots.txt: crawl-delay {crawl_delay or 'none'}, disallow {disallow}; waiting {delay} s per request")
    try:
        menu = page("/", delay)
    except Exception as error:
        raise SystemExit(f"{SITE} did not answer ({error}); its network may refuse this machine")
    chapters = list(dict.fromkeys(value for value, _ in OPTION.findall(menu.split("sel-chapter", 1)[-1].split("</select>", 1)[0])))
    names = {value: text(name) for value, name in OPTION.findall(menu)}
    (dest / "chapters.tsv").write_text("".join(f"{c}\t{names.get(c, '')}\n" for c in chapters), encoding="utf-8")
    print(f"{len(chapters)} chapters: {chapters[:5]}")
    started = time.time()
    with ThreadPoolExecutor(max_workers=workers if delay <= 1.0 else 1) as pool:
        counts = list(pool.map(lambda c: fetch_chapter(dest, c, delay), chapters))
    print(f"saved {sum(counts)} new section pages in {int(time.time() - started)} s")


def section_from_page(html_page, sid):
    """The Section of one section page, or None for a repealed or empty number."""
    block = SECTION_TEXT.search(html_page)
    if not block:
        return None
    head = HEAD.search(block.group(1))
    match = SID.match(text(head.group(1))) if head else None
    heading = (match.group(2) or "").rstrip(".").strip() if match else ""
    lines = [text(p) for p in PARAGRAPH.findall(block.group(1))]
    lines = [line for line in lines if line]
    if GONE.match(heading) and all(not line or GONE.match(line) or line.startswith("Acts") for line in lines):
        return None
    if not lines and not heading:
        return None
    return Section(sid, heading, lines, f"W. Va. Code § {sid}", f"{SITE}/{sid}/")


def build(source, out):
    source = Path(source)
    corpus = Corpus(out, "us-wv", "West Virginia law", SOURCE)
    names = {}
    if (source / "chapters.tsv").exists():
        for row in (source / "chapters.tsv").read_text(encoding="utf-8").splitlines():
            chapter, _, name = row.partition("\t")
            names[chapter] = name
    by_chapter = {}
    for listing in (source / "articles").glob("*.html"):
        chapter = listing.stem.split("-", 1)[0]
        by_chapter.setdefault(chapter, []).append(listing)
    for chapter in sorted(by_chapter, key=natural):
        items = []
        for listing in sorted(by_chapter[chapter], key=lambda p: natural(p.stem)):
            html_page = listing.read_text(encoding="utf-8", errors="replace")
            name = re.search(r"class='art-head'[^>]*>(?:<a[^>]*>)?(.*?)<", html_page, re.DOTALL)
            sections = []
            for sid in section_links(html_page, listing.stem):
                path = source / "sections" / f"{sid}.html"
                if path.exists():
                    section = section_from_page(path.read_text(encoding="utf-8", errors="replace"), sid)
                    if section:
                        sections.append(section)
            if sections:
                items.append(Group(text(name.group(1)).rstrip(".") if name else f"Article {listing.stem.split('-', 1)[1]}"))
                items += sections
        if not items:
            continue
        name = re.sub(r"^CHAPTER\s+\S+\.\s*", "", names.get(chapter, ""), flags=re.IGNORECASE).rstrip(".")
        doc_title = f"West Virginia Code chapter {chapter}" + (f". {title_case(name)}" if name else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}/{chapter}/"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="West Virginia")
    return corpus.finish({"attribution": "West Virginia Code, from the West Virginia Legislature (code.wvlegislature.gov)."})


SAMPLES = [
    ("W. Va. Code § 37-6A-2", "any security deposit held by the landlord"),
]
# About 70% of the 25,460 sections Vaquill-AI/open-us-law published for West Virginia in 2026 (its own estimate is 27,000 to 30,000).
MIN_SECTIONS = 18000
