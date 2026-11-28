"""Nebraska Revised Statutes from the Nebraska Legislature's print-friendly chapter pages (nebraskalegislature.gov/laws/display-chapters.php?chapter=76).

That link redirects to laws/laws-index/chap76-full.html, where each section is a div.printwidth: "<strong>76-1416. Security deposits; prepaid rent.</strong>", the text in <p> tags, then div.source, div.cross and div.anno notes, which are left out.
robots.txt asks for 3 seconds between requests. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import codecs
import html
import re
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text, title_case

SITE = "https://nebraskalegislature.gov"
SOURCE = "https://nebraskalegislature.gov/laws/browse-statutes.php (Nebraska Legislature)"
INDEX = SITE + "/laws/browse-statutes.php"
CHAPTER_ROW = re.compile(r'browse-chapters\.php\?chapter=([0-9A-Za-z]+)"[^>]*>.*?</a>\s*</span>\s*<span[^>]*>(.*?)</span>', re.DOTALL)
BLOCK = '<div class="printwidth">'
HEAD = re.compile(r"<strong>(.*?)</strong>", re.DOTALL)
SID = re.compile(r"^(\d+[A-Z]?-[0-9A-Za-z.,]+?)\.\s+(.*)$")
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
NOTES = re.compile(r'<div class="(?:source|cross|anno)"')
DELAY = 3


def _cp1252(error):
    return error.object[error.start:error.end].decode("cp1252", errors="replace"), error.end


# The pages are UTF-8 with a stray Windows-1252 byte here and there ("FedNow\xae").
codecs.register_error("ne-cp1252", _cp1252)


def decode(data):
    return data.decode("utf-8", errors="ne-cp1252")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = get(INDEX, delay=DELAY).decode("utf-8", errors="replace")
    chapters = [(number, text(name)) for number, name in CHAPTER_ROW.findall(index)]
    chapters = list(dict.fromkeys(chapters))
    print(f"Nebraska: {len(chapters)} chapters on the index, first {chapters[:3]}")
    if not chapters:
        # The index listed chapters 1 to 90 in 2026, so a changed index page does not stop the run.
        chapters = [(str(n), "") for n in range(1, 91)]
    (dest / "chapters.tsv").write_text("".join(f"{n}\t{name}\n" for n, name in chapters), encoding="utf-8")
    for number, _ in chapters:
        target = dest / f"ch-{number}.html"
        if target.exists():
            continue
        page = None
        # The print link redirects to the static page; the static name is the fallback when the redirect fails.
        urls = [f"{SITE}/laws/display-chapters.php?chapter={number}"]
        if number.isdigit():
            urls.append(f"{SITE}/laws/laws-index/chap{int(number):02d}-full.html")
        for url in urls:
            try:
                data = get(url, delay=DELAY)
            except Exception as error:
                print(f"chapter {number}: {url}: {error}")
                continue
            if BLOCK.encode() in data:
                page = data
                break
            print(f"chapter {number}: {url} has no sections ({len(data)} bytes): {text(decode(data))[:120]!r}")
        if page:
            target.write_bytes(page)


def paragraph_lines(fragment):
    # A form drawn as a table inside a paragraph keeps one line per row.
    rows = re.split(r"</tr>", fragment, flags=re.IGNORECASE)
    return [line for line in (text(row) for row in rows) if line]


def chapter_sections(page):
    items = []
    for block in page.split(BLOCK)[1:]:
        head = HEAD.search(block)
        if not head:
            continue
        match = SID.match(text(head.group(1)))
        if not match:
            continue
        sid, title = match.group(1), match.group(2).rstrip(".")
        rest = block[head.end():]
        notes = NOTES.search(rest)
        body = rest[:notes.start()] if notes else rest
        lines = [line for p in PARAGRAPH.findall(body) for line in paragraph_lines(p)]
        if not lines and text(body):
            # A few short sections are bare text with no <p>.
            lines = [text(body)]
        # A repealed, moved or expired number has only its heading ("Repealed. Laws 1969, c. 614, § 1."), which is not law.
        if not lines:
            continue
        url = f"{SITE}/laws/statutes.php?statute={sid}"
        items.append(Section(sid, title, lines, f"Neb. Rev. Stat. § {sid}", url))
    return items


def build(source, out):
    source = Path(source)
    names = {}
    if (source / "chapters.tsv").exists():
        for row in (source / "chapters.tsv").read_text(encoding="utf-8").splitlines():
            number, _, name = row.partition("\t")
            names[number] = html.unescape(name).strip()
    corpus = Corpus(out, "us-ne", "Nebraska law", SOURCE)
    for path in sorted(source.glob("ch-*.html"), key=lambda p: natural(p.stem)):
        number = path.stem[len("ch-"):]
        items = chapter_sections(decode(path.read_bytes()))
        if not items:
            print(f"chapter {number}: no sections")
            continue
        name = title_case(names[number]) if names.get(number) else ""
        doc_title = f"Nebraska Revised Statutes Chapter {number}" + (f". {name}" if name else "")
        meta = {"title": doc_title, "chapter": number, "source": f"{SITE}/laws/browse-chapters.php?chapter={number}"}
        corpus.add(f"ch-{number}", doc_title, meta, items, label=f"Chapter {number}", extent="Nebraska")
    return corpus.finish({"attribution": "Nebraska Revised Statutes, from the Nebraska Legislature (nebraskalegislature.gov)."})


SAMPLES = [
    ("Neb. Rev. Stat. § 76-1416", "in excess of one month's periodic rent"),
]
# A build from archived copies of all 90 chapter pages (May to September 2026) gave 35,830 sections; 25,000 is about 70% of that.
MIN_SECTIONS = 25000
