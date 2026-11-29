"""Kansas Statutes from the Legislature's pages (kslegislature.gov/b2025_26/laws/): the index lists chapters, each chapter page its articles, each article page its sections, and each section has its own page.

A section page holds <span class="stat_5f_number">58-2550.</span> <span class="stat_5f_caption">heading</span> and the text in <p> paragraphs of several classes inside div.statute-body; the "History:" paragraph and anything after it are left out.
Cloudflare sits in front of the site and puts hidden trap links (/cdn-cgi/…) in pages; only chapter, article and section links are followed, and a browser check stops the fetch instead of being worked around.
"""
import json
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SESSION = "b2025_26"
SITE = "https://www.kslegislature.gov"
LAWS = f"{SITE}/{SESSION}/laws/"
SOURCE = f"{LAWS} (Kansas Statutes, Kansas Legislature, Revisor of Statutes)"
CHAPTER = re.compile(r'href="(\d{3}[a-z]?_000_0000_chapter)/"><b>(.*?)</b>', re.DOTALL)
ARTICLE = re.compile(r'href="(?:[^"]*/)?(\d{3}[a-z]?_\d{3}[a-z]?_0000_article)/"><b>(.*?)</b>', re.DOTALL)
SECTION = re.compile(r'href="[^"]*?(\d{3}[a-z]?_000_0000_chapter/\d{3}[a-z]?_\d{3}[a-z]?_0000_article/[0-9a-z_]+_section/[0-9a-z_]+_k)/"')
NUMBER = re.compile(r'<span class="stat_5f_number">(.*?)</span>', re.DOTALL)
CAPTION = re.compile(r'<span class="stat_5f_caption">(.*?)</span>', re.DOTALL)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL)
BODY = re.compile(r'<div class="statute-body">(.*?)<aside class="statute-sidebar">', re.DOTALL)
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Transferred|Renumbered)", re.IGNORECASE)
CHALLENGE = (b"Just a moment...", b"cf-challenge", b"challenge-platform", b"cf_chl_")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def page(url):
    data = get(url, delay=1.5)
    if len(data) < 20000 and any(mark in data for mark in CHALLENGE):
        raise SystemExit(f"Cloudflare asks for a browser check at {url}; Kansas stops here instead of working around it")
    return data.decode("utf-8", errors="replace")


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    plan_file = dest / "plan.json"
    if plan_file.exists():
        plan = json.loads(plan_file.read_text())
    else:
        index = page(LAWS)
        chapters = list(dict.fromkeys(CHAPTER.findall(index)))
        print(f"Kansas: {len(chapters)} chapters, first {[c for c, _ in chapters[:5]]}")
        if len(chapters) < 80:
            raise SystemExit(f"only {len(chapters)} chapter links on {LAWS}")
        plan = {"chapters": [], "sections": []}
        for chapter, chapter_name in chapters:
            listing = page(f"{LAWS}{chapter}/")
            articles = list(dict.fromkeys(ARTICLE.findall(listing)))
            entry = {"dir": chapter, "name": text(chapter_name), "articles": []}
            for article, article_name in articles:
                art_page = page(f"{LAWS}{chapter}/{article}/")
                sections = list(dict.fromkeys(SECTION.findall(art_page)))
                entry["articles"].append({"dir": article, "name": text(article_name), "sections": sections})
                plan["sections"] += sections
            plan["chapters"].append(entry)
        plan_file.write_text(json.dumps(plan))
    print(f"Kansas: {len(plan['sections'])} sections")

    def one(path):
        target = dest / "sections" / f"{path}.html"
        if target.exists():
            return
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(page(f"{LAWS}{path}/"), encoding="utf-8")
        except SystemExit:
            raise
        except Exception as error:
            print(f"{path}: {error}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, plan["sections"]))


def section(html, path):
    number = NUMBER.search(html)
    if not number:
        return None
    sid = text(number.group(1)).rstrip(".")
    caption = CAPTION.search(html)
    heading = text(caption.group(1)).rstrip(".") if caption else ""
    # Fractions are set as 1<span class="T1">1</span>/<span class="T2">2</span>, which must read "1 1/2".
    html = html.replace('<span class="T1">', ' <span class="T1">')
    body = BODY.search(html)
    lines = []
    for paragraph in PARAGRAPH.findall(body.group(1) if body else html):
        line = text(NUMBER.sub("", CAPTION.sub("", paragraph)))
        if line.startswith("History:"):
            break
        if line:
            lines.append(line)
    if not lines or GONE.match(heading):
        return None
    return Section(sid, heading, lines, f"K.S.A. {sid}", f"{LAWS}{path}/")


def clean_name(name, kind):
    """"Article 25. - LANDLORDS AND TENANTS" → "Article 25. Landlords and Tenants"."""
    match = re.match(rf"^({kind}\s+\S+?)\.?\s*-\s*(.*)$", name)
    return f"{match.group(1)}. {title_case(match.group(2))}" if match else name


def build(source, out):
    corpus = Corpus(out, "us-ks", "Kansas law", SOURCE)
    source = Path(source)
    plan = json.loads((source / "plan.json").read_text())
    for chapter in plan["chapters"]:
        items = []
        for article in chapter["articles"]:
            found = []
            for path in article["sections"]:
                file = source / "sections" / f"{path}.html"
                if file.exists():
                    item = section(file.read_text(encoding="utf-8", errors="replace"), path)
                    if item:
                        found.append(item)
            if found:
                items += [Group(clean_name(article["name"], "Article"))] + found
        if not items:
            continue
        name = clean_name(chapter["name"], "Chapter")
        number = chapter["dir"].split("_")[0].lstrip("0") or "0"
        doc_title = f"Kansas Statutes {name}"
        meta = {"title": doc_title, "chapter": number, "source": f"{LAWS}{chapter['dir']}/"}
        corpus.add(f"ch-{number}", doc_title, meta, items, label=f"Chapter {number}", extent="Kansas")
    return corpus.finish({"attribution": "Kansas Statutes, from the Kansas Legislature (kslegislature.gov); the site shows \"© 2026 Revisor of Statutes, State of Kansas\"."})


SAMPLES = [
    ("K.S.A. 58-2550", "A landlord may not demand or receive a security deposit for an unfurnished dwelling unit"),
    ("K.S.A. 44-1009", "unlawful employment practice"),
]
MIN_SECTIONS = 17000
