"""Pennsylvania Constitution from the General Assembly's consolidated statutes viewer, where it is title 0 (palegis.us, view-statute?ttl=0).

The page marks each section with a hidden comment like <div class="Comment">00c107s</div>; a "…v" comment after it starts the amendment notes, which are left out, and "…h" comments start article headings.
The schedules (to Article V, No. 1 and No. 2) are kept; the appendix of supplementary provisions is left out.
"""
import re
from pathlib import Path

from ..fmt import Corpus, Group
from ..states.common import text
from .common import add_articles, arabic, fetch as polite, heading_case, section

PAGE = "https://www.palegis.us/statutes/consolidated/view-statute?txtType=HTM&ttl=0"
SOURCE = "https://www.palegis.us/statutes/consolidated (Pennsylvania General Assembly, Constitution of Pennsylvania)"
MARKER = re.compile(r'<div class="Comment">\s*(00c[0-9a-z]*)\s*</div>')
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"^§\s*([0-9]+[A-Za-z.]*?)\.\s*(.*)$")
NOTE_LABEL = re.compile(r"^<b>\s*([^<]{2,60}?)\.\s*</b>")
TOC_LABELS = {"Sec", "Article", "Schedule"}


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "constitution.html"
    if target.exists():
        return
    page = polite(PAGE + "&iFrame=true", delay=2)
    if not MARKER.search(page.decode("utf-8", errors="replace")):
        raise RuntimeError("the Pennsylvania Constitution page has no section markers")
    target.write_bytes(page)


def caps(line):
    return any(c.isalpha() for c in line) and line == line.upper()


class Article:
    def __init__(self, key, heading, sid, cite):
        self.key, self.heading, self.sid, self.cite = key, heading, sid, cite
        self.items, self.intro = [], []


def start(line, title):
    """The article a heading line opens, or None: "ARTICLE V", "SCHEDULE TO JUDICIARY ARTICLE", "SCHEDULE NO. 1"."""
    found = re.match(r"^ARTICLE ([IVX]+)$", line)
    if found:
        n = found.group(1)
        heading = f"Article {n}. {heading_case(title)}" if title else f"Article {n}"
        return Article(f"{arabic(n):02d}", heading, f"Art. {n}", f"Pa. Const. art. {n}")
    if line == "SCHEDULE TO JUDICIARY ARTICLE":
        return Article("05-schedule", "Schedule to the Judiciary Article", "Art. V Sched.", "Pa. Const. sched. to art. V")
    found = re.match(r"^SCHEDULE NO\. (\d+)$", line)
    if found:
        n = found.group(1)
        name = heading_case(title.strip("()"))
        return Article(f"sched-{n}", f"Schedule No. {n}" + (f" ({name})" if name else ""), f"Sched. {n}", f"Pa. Const. sched. {n}")
    return None


def header_block(paragraphs, articles, state):
    """Reads an "…h" block: article headings, the article's own words before its first section, and group headings."""
    toc = False
    group = []
    i = 0
    while i < len(paragraphs):
        raw, line = paragraphs[i]
        nxt = paragraphs[i + 1][1] if i + 1 < len(paragraphs) else ""
        i += 1
        label = NOTE_LABEL.match(raw.strip())
        if label and label.group(1) in TOC_LABELS or line in TOC_LABELS:
            toc = True
            continue
        if label:
            toc = False
            continue
        if line in ("CONSTITUTION", "of the", "COMMONWEALTH OF PENNSYLVANIA", "SCHEDULES TO", "CONSTITUTION OF PENNSYLVANIA"):
            continue
        if line == "PREAMBLE":
            state["preamble"] = True
            toc = False
            continue
        # The caps line after "ARTICLE II" or "SCHEDULE NO. 1" is its name; after the Judiciary schedule it is already a group heading.
        named = line.startswith(("ARTICLE ", "SCHEDULE NO. "))
        title = nxt if named and caps(nxt) and not start(nxt, "") else ""
        article = start(line, title)
        if article:
            articles.append(article)
            state["preamble"] = False
            toc = False
            if title:
                i += 1
            continue
        if toc:
            continue
        if caps(line):
            group.append(line)
            if not (caps(nxt) and not start(nxt, "") and nxt != "PREAMBLE"):
                heading = Group(heading_case(" ".join(group)))
                items = articles[-1].items
                # The page repeats a group heading after the article's notes; one is enough.
                if not (items and isinstance(items[-1], Group) and items[-1].text == heading.text):
                    items.append(heading)
                group = []
            continue
        if state.get("preamble"):
            state.setdefault("preamble_lines", []).append(line)
        elif articles:
            articles[-1].intro.append(line)


def section_block(paragraphs, article):
    lines, heading, sid = [], "", None
    for raw, line in paragraphs:
        if sid is None:
            found = HEAD.match(line)
            if not found:
                continue
            sid, heading = found.group(1).rstrip("."), found.group(2)
            continue
        # A long heading goes on in the next paragraph: "twice in jeopardy;" then "eminent domain."
        if not lines and heading and not heading.endswith(".") and len(line) < 90:
            heading += " " + line
            continue
        label = NOTE_LABEL.match(raw.strip())
        if label and re.match(r"^(\d{4} (Amendments?|Repeal)|Constitutionality|Cross References|Interpretation|Prior Provisions|Adoption|Effective Date|References in Text|Suspension|Partial Repeal)", label.group(1)):
            break
        lines.append(line)
    if sid is None or not lines:
        return
    cite = f"{article.cite}, § {sid}"
    article.items.append(section(f"{article.sid}, Sec. {sid}", heading, lines, cite, PAGE))


def parse(page):
    articles = [Article("00", "Preamble", "Preamble", "Pa. Const. pmbl.")]
    state = {}
    parts = MARKER.split(page)
    for i in range(1, len(parts), 2):
        marker, chunk = parts[i], parts[i + 1]
        if marker.endswith("x"):
            break
        paragraphs = []
        for raw in PARAGRAPH.findall(chunk):
            line = text(raw).replace("\u00a0", " ").strip()
            if line:
                paragraphs.append((raw, re.sub(r"\s+", " ", line)))
        if marker.endswith("h"):
            header_block(paragraphs, articles, state)
        elif marker.endswith("s") and len(articles) > 1:
            section_block(paragraphs, articles[-1])
    preamble = state.get("preamble_lines", [])
    articles[0].items = [section("Preamble", "", preamble, "Pa. Const. pmbl.", PAGE)] if preamble else []
    out = []
    for article in articles:
        items = list(article.items)
        if article.intro:
            # Words before the first section (Article I's "That the general, great and essential principles…") belong to the article itself.
            items.insert(0, section(article.sid, "", article.intro, article.cite, PAGE))
        while items and isinstance(items[-1], Group):
            items.pop()
        out.append((article.key, article.heading, items, PAGE))
    return out


def build(source, out):
    corpus = Corpus(out, "us-pa-constitution", "Pennsylvania Constitution", SOURCE)
    page = (Path(source) / "constitution.html").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Pennsylvania Constitution", parse(page), "Pennsylvania", PAGE)
    return corpus.finish({"attribution": "Constitution of Pennsylvania, from the Pennsylvania General Assembly (palegis.us)."})


SAMPLES = [
    ("Pa. Const. art. I, § 7", "every citizen may freely speak, write and print on any subject"),
    ("Pa. Const. art. I, § 28", "Equality of rights under the law shall not be denied or abridged"),
]
MIN_SECTIONS = 190
