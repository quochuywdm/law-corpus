"""Rhode Island General Laws from the General Assembly's statutes pages (webserver.rilegislature.gov/Statutes/), one page per section.

TITLE34/INDEX.HTM lists chapters, TITLE34/34-18/INDEX.htm lists sections ("§ 34-18-19. Security deposits.") or, for a few chapters, articles that list sections.
A section page has the heading in bold, the text in <p> tags (older pages split lines by <br>), then "History of Section.", which is left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text

BASE = "https://webserver.rilegislature.gov/Statutes"
SOURCE = "https://webserver.rilegislature.gov/Statutes/ (State of Rhode Island General Assembly)"
INDEXES = [BASE + "/", BASE + "/Statutes.html"]
# Used only when the master page cannot be read; it lists these titles.
KNOWN_TITLES = [str(n) for n in range(1, 48)] + ["6A", "40.1"]
TITLE_LINK = re.compile(r'(?:^|/|")TITLE([0-9A-Za-z.\-]+)/INDEX\.HTM', re.IGNORECASE)
SUB_LINK = re.compile(r'href="([^"/]+)/INDEX\.htm"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
SECTION_LINK = re.compile(r'href="([^"/]+\.htm)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
LABEL = re.compile(r"^§+\s*([0-9A-Za-z.\-]+)\.\s*(.*)$")
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
GONE = re.compile(r"^\[?(Repealed|Reserved|Expired|Renumbered|Transferred|Omitted|Superseded|Obsolete)\b", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", value)]


def decode(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def plain(fragment):
    return text(BREAK.sub(" ", fragment))


def sub_pages(page):
    """Chapter or article links of an index page as [(folder, name)]."""
    return [(folder, plain(name)) for folder, name in SUB_LINK.findall(page)]


def section_links(page):
    """Section links of an index page as [(file, label)], without the index pages themselves."""
    return [(href, plain(label)) for href, label in SECTION_LINK.findall(page) if href.upper() != "INDEX.HTM"]


def gone(label):
    match = LABEL.match(label)
    return bool(match and GONE.match(match.group(2)))


def save(url, target):
    """Downloads url to target unless it is there; returns its text or "" when it fails."""
    if not target.exists():
        try:
            get(url, target, delay=1.0)
        except Exception as error:
            print(f"{url}: {error}")
            return ""
    return decode(target.read_bytes())


def fetch(dest, workers=3):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    titles = []
    for url in INDEXES:
        try:
            page = decode(get(url, delay=1.0))
        except Exception as error:
            print(f"{url}: {error}")
            continue
        titles = list(dict.fromkeys(TITLE_LINK.findall(page)))
        if titles:
            break
    print(f"Rhode Island: {len(titles)} titles on the master page, first {titles[:3]}")
    titles = titles or KNOWN_TITLES
    (dest / "titles.txt").write_text("\n".join(titles) + "\n", encoding="utf-8")

    def chapter(path):
        """Saves a chapter (or article) index and returns the section files under it, following article links once."""
        page = save(f"{BASE}/{path}/INDEX.htm", dest / path / "INDEX.htm")
        files = [f"{path}/{href}" for href, label in section_links(page) if not gone(label)]
        if path.count("/") < 2:
            for folder, _ in sub_pages(page):
                files += chapter(f"{path}/{folder}")
        return files

    chapters = []
    for title in titles:
        page = save(f"{BASE}/TITLE{title}/INDEX.HTM", dest / f"TITLE{title}" / "INDEX.HTM")
        found = [f"TITLE{title}/{folder}" for folder, _ in sub_pages(page)]
        if not found:
            print(f"title {title}: no chapters found")
        chapters += found
    print(f"Rhode Island: {len(chapters)} chapters")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        files = [f for found in pool.map(chapter, chapters) for f in found]
        print(f"Rhode Island: {len(files)} section pages")
        list(pool.map(lambda f: save(f"{BASE}/{f}", dest / f), files))


def section(page):
    """Returns (sid, heading, lines) from a section page; lines is empty for a repealed number."""
    body = page.split("History of Section", 1)[0]
    banner = re.search(r"R\.I\. Gen\. Laws[^<]*</\w+>", body)
    if banner:
        body = body[banner.end():]
    units = PARAGRAPH.findall(body) if re.search(r"<p\b", body, re.IGNORECASE) else BREAK.split(body)
    lines = [line for line in (text(unit) for unit in units) if line]
    sid, heading = "", ""
    if lines and lines[0].startswith("§"):
        match = LABEL.match(lines.pop(0))
        if match:
            sid, heading = match.group(1), match.group(2).rstrip(".")
    if GONE.match(heading) and all(GONE.match(line) for line in lines):
        lines = []
    return sid, heading, lines


def chapter_items(source, path):
    """Sections of one chapter folder, with article headings, in index order."""
    page = decode((source / path / "INDEX.htm").read_bytes())
    items = []
    for href, label in section_links(page):
        file = source / path / href
        if not file.exists():
            continue
        sid, heading, lines = section(decode(file.read_bytes()))
        match = LABEL.match(label)
        sid = sid or (match.group(1) if match else href.rsplit(".", 1)[0])
        heading = heading or (match.group(2).rstrip(".") if match else "")
        if not lines:
            continue
        items.append(Section(sid, heading, lines, f"R.I. Gen. Laws § {sid}", f"{BASE}/{path}/{href}"))
    for folder, name in sub_pages(page):
        if (source / path / folder / "INDEX.htm").exists():
            inner = [i for i in chapter_items(source, f"{path}/{folder}") if isinstance(i, Section)]
            if inner:
                items += [Group(name)] + inner
    return items


def build(source, out):
    source = Path(source)
    corpus = Corpus(out, "us-ri", "Rhode Island law", SOURCE)
    titles = (source / "titles.txt").read_text(encoding="utf-8").split() if (source / "titles.txt").exists() else KNOWN_TITLES
    for title in sorted(titles, key=natural):
        index = source / f"TITLE{title}" / "INDEX.HTM"
        if not index.exists():
            continue
        page = decode(index.read_bytes())
        heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.IGNORECASE | re.DOTALL)
        title_name = re.sub(r"^title\s+\S+\s*", "", plain(heading.group(1)), flags=re.IGNORECASE) if heading else ""
        for folder, name in sub_pages(page):
            path = f"TITLE{title}/{folder}"
            if not (source / path / "INDEX.htm").exists():
                continue
            items = chapter_items(source, path)
            if not items:
                continue
            chapter_name = re.sub(r"^chapter\s+\S+\s*", "", name, flags=re.IGNORECASE)
            doc_title = f"Rhode Island General Laws Title {title}" + (f" ({title_name})" if title_name else "") + f", Chapter {folder}" + (f". {chapter_name}" if chapter_name else "")
            meta = {"title": doc_title, "title_number": title, "chapter": folder, "source": f"{BASE}/{path}/INDEX.htm"}
            corpus.add(f"title{title}/ch-{folder}", doc_title, meta, items, label=f"Chapter {folder}", extent="Rhode Island")
    return corpus.finish({"attribution": "Rhode Island General Laws, from the State of Rhode Island General Assembly (rilegislature.gov)."})


SAMPLES = [
    ("R.I. Gen. Laws § 34-18-19", "may not demand or receive a security deposit, however denominated"),
]
# Vaquill counted 21,107 Rhode Island sections and estimates 20,000-25,000; 14,500 is about 70% of the count.
MIN_SECTIONS = 14500
