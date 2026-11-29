"""Colorado Revised Statutes from the Office of Legislative Legal Services' yearly download (olls.info/crs/crs<year>-htm.zip): one Word-made HTML file per title.

Each section opens with a paragraph whose bold number "38-12-103." is followed by its bold heading; its text runs to the "Source:" paragraph, and the editor's notes, cross references and annotations after it are left out.
Centered paragraphs mark "ARTICLE 12" (its name in the next centered paragraph) and "PART 1<br>SECURITY DEPOSITS"; the list of sections under them is not bold and is skipped.
Since 4 March 2016 the Committee on Legal Services claims no copyright and charges no fee, but C.R.S. 2-5-118 asks anyone who republishes the statutes to send the Committee a statement of what they publish.
"""
import datetime
import re
import zipfile
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://olls.info/crs/"
SOURCE = "https://content.leg.colorado.gov/agencies/office-legislative-legal-services/colorado-revised-statutes (Colorado Revised Statutes, Office of Legislative Legal Services)"
TITLE_FILE = re.compile(r"crs(\d{4})-title-(\d+(?:\.\d+)?)\.htm$")
PARAGRAPH = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.DOTALL | re.IGNORECASE)
BOLD = re.compile(r"<b>(.*?)</b>", re.DOTALL | re.IGNORECASE)
NUMBER = re.compile(r"^(\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?)\.(?:\s|$)")
ARTICLE = re.compile(r"^ARTICLE (\d+(?:\.\d+)?)$")
PART = re.compile(r"^PART (\d+(?:\.\d+)?)\s+(.+)$")
STOP = re.compile(r"^(Source:|Editor's note|Cross references|Law reviews|ANNOTATION|Am\. Jur|C\.J\.S\.)")
GONE = re.compile(r"^\(?(Repealed|Reserved|Transferred|Relocated|Recodified)", re.IGNORECASE)
TITLE_NAME = re.compile(r"<title>Title [0-9.]+ - (.*?) - Colorado Revised Statutes", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    if list(dest.glob("crs*-title-*.htm")):
        return
    archive = dest / "crs.zip"
    year = datetime.date.today().year
    for candidate in (year, year - 1):
        try:
            get(f"{SITE}crs{candidate}-htm.zip", archive, delay=1)
            break
        except Exception as error:
            print(f"crs{candidate}-htm.zip: {error}")
    else:
        raise SystemExit(f"no crs<year>-htm.zip on {SITE} for {year} or {year - 1}")
    with zipfile.ZipFile(archive) as bundle:
        names = [n for n in bundle.namelist() if TITLE_FILE.search(n) and not TITLE_FILE.search(n).group(2) == "00"]
        print(f"Colorado: {len(names)} title files, first {names[:3]}")
        if len(names) < 40:
            raise SystemExit(f"only {len(names)} title files in {archive.name}")
        for name in names:
            (dest / Path(name).name).write_bytes(bundle.read(name))
    archive.unlink()


def heading_and_rest(raw, plain, sid):
    """Heading and any text that follows it in the section's opening paragraph."""
    bolds = [text(b) for b in BOLD.findall(raw)]
    first = bolds[0] if bolds else ""
    if first.startswith(sid) and first[len(sid) + 1:].strip():
        heading = first[len(sid) + 1:].strip()
    else:
        heading = next((b for b in bolds[1:] if b), "")
    rest = plain[len(sid) + 1:].strip()
    if heading and rest.startswith(heading):
        rest = rest[len(heading):].strip()
    return heading.rstrip("."), rest


def title_items(page, title, url):
    """(article number, article name, items) for each article of one title."""
    articles, current, collecting = [], None, False
    awaiting_name = False
    for attrs, raw in PARAGRAPH.findall(page):
        plain = text(raw)
        if not plain:
            continue
        centered = "center" in attrs.lower()
        if centered:
            current, collecting = None, False
            if awaiting_name:
                articles[-1][1] = plain
                awaiting_name = False
                continue
            article = ARTICLE.match(plain)
            if article:
                articles.append([article.group(1), "", []])
                awaiting_name = True
                continue
            part = PART.match(plain)
            if part and articles:
                articles[-1][2].append(Group(f"Part {part.group(1)}. {title_case(part.group(2))}"))
            continue
        number = NUMBER.match(plain)
        if number and raw.lstrip().lower().startswith("<b>") and articles:
            sid = number.group(1)
            heading, rest = heading_and_rest(raw, plain, sid)
            current = Section(sid, heading, [rest] if rest else [], f"Colo. Rev. Stat. § {sid}", url)
            current.gone = bool(GONE.match(heading) or GONE.match(rest))
            articles[-1][2].append(current)
            collecting = True
            continue
        if current is None or not collecting:
            continue
        if STOP.match(plain):
            collecting = False
            continue
        current.body.append(plain)
    found = []
    for number, name, items in articles:
        items = [i for i in items if isinstance(i, Group) or (i.body and not i.gone)]
        while items and isinstance(items[-1], Group):
            items.pop()
        # A part heading with no sections under it is dropped.
        items = [i for k, i in enumerate(items) if not (isinstance(i, Group) and isinstance(items[k + 1], Group))]
        if any(isinstance(i, Section) for i in items):
            found.append((number, name, items))
    return found


def build(source, out):
    corpus = Corpus(out, "us-co", "Colorado law", SOURCE)
    source = Path(source)
    for path in sorted(source.glob("crs*-title-*.htm"), key=lambda p: natural(p.stem)):
        match = TITLE_FILE.search(path.name)
        title = match.group(2).lstrip("0") or "0"
        page = path.read_bytes().decode("cp1252", errors="replace")
        name = TITLE_NAME.search(page)
        title_name = text(name.group(1)) if name else f"Title {title}"
        url = SITE + path.name
        for number, article_name, items in title_items(page, title, url):
            doc_title = f"Colorado Revised Statutes Title {title}, Article {number}" + (f" ({article_name})" if article_name else "")
            meta = {"title": doc_title, "title_name": title_name, "article": number, "source": url}
            corpus.add(f"t{title}/art-{number}", doc_title, meta, items, label=f"Title {title}, Article {number}", extent="Colorado")
    return corpus.finish({"attribution": "Colorado Revised Statutes, from the Office of Legislative Legal Services (olls.info); not the official statutes of the State of Colorado."})


SAMPLES = [
    ("Colo. Rev. Stat. § 38-12-103", "A landlord shall, within thirty days after the termination of a lease or surrender of a premises"),
    ("Colo. Rev. Stat. § 24-34-402", "It is a discriminatory or an unfair employment practice"),
]
MIN_SECTIONS = 26000
