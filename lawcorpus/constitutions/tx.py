"""Texas Constitution from the Texas Legislative Council's download (tcss.legis.texas.gov/resources/Zips/CN.htm.zip), one HTML file per article.

Each section is a paragraph that starts with a bold link "Sec. 3a.  EQUALITY UNDER THE LAW."; the date line after it ("(Added Nov. 7, 1972.)") and the † footnotes are editorial and left out.
The appendix of temporary provisions is left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import zipfile
from pathlib import Path

from ..fmt import Corpus, Group
from ..states.common import text
from .common import add_articles, fetch as polite, heading_case, roman, section

ZIP = "https://tcss.legis.texas.gov/resources/Zips/CN.htm.zip"
PAGE = "https://statutes.capitol.texas.gov/Docs/CN/htm/CN.{key}.htm"
SOURCE = "https://statutes.capitol.texas.gov (Texas Legislative Council, Texas Constitution)"
PARAGRAPH = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.DOTALL | re.IGNORECASE)
SECTION_LINK = re.compile(r"<a\b[^>]*>\s*Sec\.\s+([0-9A-Za-z-]+?)\.\s*(.*?)</a>(.*)$", re.DOTALL | re.IGNORECASE)
ANCHOR = re.compile(r'<a name="([0-9A-Za-z.-]+)"')
# A paragraph wholly in parentheses is a date or repeal note, never law: "(Repealed Aug. 5, 1969.)".
NOTE = re.compile(r"^\(.*\)$", re.DOTALL)
VERSION = re.compile(r"^\(?Text of (section|subsection)", re.IGNORECASE)


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    if (dest / "CN.1.htm").exists():
        return
    archive = dest / "CN.htm.zip"
    polite(ZIP, archive, delay=2)
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if re.match(r"^(CN\.\d+|cn\.pr)\.htm$", name, re.IGNORECASE):
                (dest / name).write_bytes(z.read(name))
    archive.unlink()


def paragraphs(page):
    for attrs, inner in PARAGRAPH.findall(page):
        yield attrs, inner, text(inner).replace("\u2020", "").replace("\u00a0", " ").strip()


def article_items(page, number):
    """The sections of one article file, with an "Art. N" block for words that come before its first section."""
    art = roman(number)
    url = PAGE.format(key=number)
    paras = [p for p in paragraphs(page) if p[2] or ANCHOR.search(p[1])]
    items, current, intro, pending = [], None, [], []
    for i, (attrs, inner, line) in enumerate(paras):
        centered = "center" in attrs
        if not line:
            continue
        if centered and (line.upper() == "THE TEXAS CONSTITUTION" or line.upper().startswith("ARTICLE ")):
            continue
        if centered and line.startswith("As of the date this document was last updated"):
            continue
        if centered and VERSION.match(line):
            # Two texts of one section (or subsection) stand side by side; the note says which proposal each one is.
            note = line if line.startswith("(") else f"({line}.)"
            if line.lower().lstrip("(").startswith("text of section"):
                pending.append(note)
            elif current is not None:
                current["lines"].append(note)
            continue
        if centered:
            following = next((p for p in paras[i + 1:] if p[2]), None)
            starts_section = following is not None and (following[2].startswith("Sec.") or VERSION.match(following[2]))
            if starts_section or current is None and not intro:
                items.append(Group(heading_case(line)))
                current = None
                continue
        link = SECTION_LINK.search(inner)
        if link and line.startswith("Sec."):
            sid = link.group(1)
            anchor = re.search(r'href="[^"]*#([^"]+)"', inner)
            current = {"sid": sid, "heading": heading_case(text(link.group(2)).rstrip(". ")), "lines": list(pending), "anchor": anchor.group(1) if anchor else f"{number}.{sid}"}
            pending = []
            first = text(link.group(3)).replace("\u2020", "").strip()
            if first and not NOTE.match(first):
                current["lines"].append(first)
            items.append(current)
            continue
        # Lines in plain "left" paragraphs with no indent are dates, footnotes and notes; the law is always indented, except quoted notices.
        plain = "text-indent" not in attrs and "padding-left" not in attrs and not centered
        if plain and (NOTE.match(line) or "\u2020" in inner[:20]):
            continue
        if current is None:
            if not any(isinstance(item, dict) for item in items):
                intro.append(line)
            continue
        current["lines"].append(line)
    out = []
    if intro:
        out.append(section(f"Art. {number}", "", intro, f"Tex. Const. art. {art}", url))
    for item in items:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = [line for line in item["lines"] if not VERSION.match(line)]
        # A repealed, expired or blank number keeps only its note, which was dropped above.
        if not lines:
            continue
        out.append(section(f"Art. {number}, Sec. {item['sid']}", item["heading"], item["lines"], f"Tex. Const. art. {art}, § {item['sid']}", f"{url}#{item['anchor']}"))
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def preamble(page):
    lines = [line for _, _, line in paragraphs(page) if line and line.upper() not in ("THE TEXAS CONSTITUTION", "PREAMBLE")]
    return [section("Preamble", "", lines, "Tex. Const. pmbl.", PAGE.format(key="PR") + "#PR.1")] if lines else []


def build(source, out):
    corpus = Corpus(out, "us-tx-constitution", "Texas Constitution", SOURCE)
    source = Path(source)
    articles = []
    pre = next(iter(source.glob("[cC][nN].[pP][rR].htm")), None)
    if pre:
        articles.append(("00", "Preamble", preamble(pre.read_text(encoding="utf-8-sig", errors="replace")), PAGE.format(key="PR")))
    files = sorted(source.glob("CN.*.htm"), key=lambda p: int(p.stem.split(".")[1]) if p.stem.split(".")[1].isdigit() else 999)
    for path in files:
        key = path.stem.split(".")[1]
        if not key.isdigit():
            continue
        page = path.read_text(encoding="utf-8-sig", errors="replace")
        name = re.search(r"<title>.*?ARTICLE\s+\d+\.\s*(.*?)</title>", page, re.DOTALL | re.IGNORECASE)
        heading = f"Article {key}" + (f". {heading_case(text(name.group(1)))}" if name else "")
        articles.append((f"{int(key):02d}", heading, article_items(page, int(key)), PAGE.format(key=key)))
    add_articles(corpus, "constitution", "Texas Constitution", articles, "Texas", "https://statutes.capitol.texas.gov/Docs/CN/htm/")
    return corpus.finish({"attribution": "Texas Constitution, from the Texas Legislative Council (statutes.capitol.texas.gov)."})


SAMPLES = [
    ("Tex. Const. art. I, § 3a", "Equality under the law shall not be denied or abridged because of sex"),
    ("Tex. Const. art. I, § 8", "Every person shall be at liberty to speak, write or publish his opinions"),
]
MIN_SECTIONS = 330
