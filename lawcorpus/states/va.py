"""Code of Virginia from the Legislative Information System's full-text title pages (law.lis.virginia.gov/vacodefull/title<N>/).

One page holds a whole title: <h3>Chapter …</h3> and <h3>Article …</h3> headings, then each section as <b>§ 55.1-1226. Security deposits.</b> followed by <p> paragraphs.
The last paragraph of a section is its history ("1974, c. 680, § 55-248.15; …"), which is editorial and left out. robots.txt asks for 10 seconds between requests, so titles are fetched one at a time.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import HISTORY, get, text

SITE = "https://law.lis.virginia.gov"
SOURCE = "https://law.lis.virginia.gov/vacode (Virginia Legislative Information System)"
TITLE_LINK = re.compile(r"href='/vacode/title([0-9.]+)/'")
TOKEN = re.compile(r"<h2>(.*?)</h2>|<h3>(.*?)</h3>|<b>(§.*?)</b>|<p\b[^>]*>(.*?)</p>", re.DOTALL)
VA_HISTORY = re.compile(r"^(Code \d{4}|\d{4}(, | Sp\. Sess| Ex\. Sess| Spec\. Sess)|Acts \d{4})")
NOTE = "This section has more than one version"
GONE = re.compile(r"^(Repealed|Reserved|Expired|Not set out|Superseded)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    index = get(SITE + "/vacode/", delay=10).decode("utf-8", errors="replace")
    for title in dict.fromkeys(TITLE_LINK.findall(index)):
        target = dest / f"title{title}.html"
        if target.exists():
            continue
        try:
            page = get(f"{SITE}/vacodefull/title{title}/", delay=10)
        except Exception as error:
            print(f"title {title}: {error}")
            continue
        if "<b>§".encode() in page:
            target.write_bytes(page)


def documents(page):
    """Yields (chapter heading, items) for each chapter of a title page."""
    # Some sections hold their own <article> tags, so the page body ends at the last </article>, not the first.
    body = page.split("id='va_code'", 1)[-1].rsplit("</article>", 1)[0]
    chapter, items, current = "", [], None
    for h2, h3, head, paragraph in TOKEN.findall(body):
        if h3 and text(h3).startswith("Chapter "):
            if items:
                yield chapter, items
            chapter, items, current = text(h3).rstrip("."), [], None
        elif h3 or h2:
            name = text(h3 or h2).rstrip(".")
            if name and (h3 or name.startswith(("Subtitle", "Part"))):
                items.append(Group(name))
            current = None
        elif head:
            match = re.match(r"^§\s*([0-9A-Za-z.:\-]+)\.\s*(.*)$", text(head))
            if not match:
                current = None
                continue
            current = {"sid": match.group(1), "title": match.group(2).rstrip("."), "lines": []}
            items.append(current)
        elif current is not None:
            line = text(paragraph)
            if line and not line.startswith(NOTE):
                current["lines"].append(line)
    if items:
        yield chapter, items


def to_items(raw):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = list(item["lines"])
        # The history paragraph comes last; a section with only that paragraph keeps nothing.
        while lines and (VA_HISTORY.match(lines[-1]) or HISTORY.match(lines[-1])):
            lines.pop()
        if not lines and GONE.match(item["title"]):
            continue
        sid = item["sid"]
        out.append(Section(sid, item["title"], lines, f"Va. Code § {sid}", f"{SITE}/vacode/{sid}/"))
    # Headings left with no section after them say nothing.
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-va", "Virginia law", SOURCE)
    for path in sorted(Path(source).glob("title*.html"), key=lambda p: natural(p.stem)):
        title = path.stem[len("title"):]
        page = path.read_text(encoding="utf-8", errors="replace")
        name = re.search(r"<h2>(.*?)</h2>", page.split("id='va_code'", 1)[-1], re.DOTALL)
        title_name = text(name.group(1)) if name else ""
        for chapter, raw in documents(page):
            items = to_items(raw)
            if not any(isinstance(i, Section) for i in items):
                continue
            number = re.match(r"Chapter ([0-9A-Za-z.:]+)", chapter)
            stem = f"title{title}/ch-{number.group(1).replace(':', '_').rstrip('.') if number else '0'}"
            doc_title = f"Code of Virginia Title {title}" + (f" ({title_name})" if title_name else "") + (f", {chapter}" if chapter else "")
            meta = {"title": doc_title, "title_number": title, "source": f"{SITE}/vacode/title{title}/"}
            corpus.add(stem, doc_title, meta, items, label=f"Title {title} {chapter}".strip(), extent="Virginia")
    return corpus.finish({"attribution": "Code of Virginia, from the Virginia Legislative Information System (law.lis.virginia.gov)."})


SAMPLES = [
    ("Va. Code § 55.1-1226", "two months' periodic rent"),
]
MIN_SECTIONS = 20000
