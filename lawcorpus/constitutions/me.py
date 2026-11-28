"""Maine Constitution from the Legislature's Laws of Maine page (legislature.maine.gov/ros/LawsOfMaine/#Const), whose text is one HTML view file.

Articles are <h3> headings, parts and names <h4>; each section is a paragraph that starts with a bold "Section 3. Heading." and may go on in the paragraphs after it.
"Note:" and "SECTION HISTORY" paragraphs are editorial and left out. The page makes no copyright claim, unlike the Revisor's statute files.
"""
import re
from pathlib import Path

from ..fmt import Corpus
from ..states.common import text
from .common import add_articles, arabic, fetch as polite, section

VIEW = "https://legislature.maine.gov/ros/LawsOfMaine/App/views/constitution.html"
PAGE = "https://legislature.maine.gov/ros/LawsOfMaine/#Const"
SOURCE = "https://legislature.maine.gov/ros/LawsOfMaine/#Const (Maine State Legislature)"
TOKEN = re.compile(r"<h3\b[^>]*>(.*?)</h3>|<h4\b[^>]*>(.*?)</h4>|<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"^\s*<strong>(.*?)</strong>(.*)$", re.DOTALL)
NUMBER = re.compile(r"^Section\s+([0-9]+(?:-[A-Z]+)?)\.?\s*(.*)$")
PARTS = {"First": 1, "Second": 2, "Third": 3, "Fourth": 4}


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "constitution.html"
    if target.exists():
        return
    page = polite(VIEW, delay=1)
    if b"Article" not in page or b"Section 1." not in page:
        raise RuntimeError("the Maine Constitution view has no text")
    target.write_bytes(page)


def parse(page):
    page = page.split('class="const-footer"', 1)[0]
    groups, current = [], None
    for h3, h4, para in TOKEN.findall(page):
        if h3:
            name = text(h3).rstrip(".")
            found = re.match(r"^Article\s+([IVXL]+)$", name)
            if found:
                art = found.group(1)
                # Articles in parts repeat their heading before each part, so a repeat only starts a new part.
                if not groups or groups[-1]["art"] != art or groups[-1]["part"]:
                    groups.append({"art": art, "part": None, "name": "", "items": [], "lines": []})
            elif name.upper() == "PREAMBLE":
                groups.append({"art": None, "part": None, "name": "Preamble", "items": [], "lines": []})
            current = None
            continue
        if h4 and groups:
            name = text(h4).rstrip(".")
            found = re.match(r"^Part\s+(First|Second|Third|Fourth)$", name)
            group = groups[-1]
            if found:
                if group["part"] is not None or group["items"]:
                    groups.append({"art": group["art"], "part": None, "name": "", "items": [], "lines": []})
                    group = groups[-1]
                group["part"] = PARTS[found.group(1)]
            elif not group["name"]:
                group["name"] = name
            continue
        if not para or not groups:
            continue
        line = text(para).replace("\u00a0", " ").strip()
        if not line or line.startswith(("Note:", "SECTION HISTORY")):
            continue
        group = groups[-1]
        head = HEAD.match(para)
        found = NUMBER.match(text(head.group(1)).replace("\u00a0", " ")) if head else None
        if found:
            rest = text(head.group(2)).replace("\u00a0", " ").strip()
            current = {"sid": found.group(1), "heading": found.group(2), "lines": [rest] if rest else []}
            group["items"].append(current)
        elif group["art"] is None:
            group["lines"].append(line)
        elif current is not None:
            current["lines"].append(line)
    articles = []
    for group in groups:
        if group["art"] is None:
            lines = group["lines"]
            heading = ""
            if lines and lines[0].startswith("Objects of government."):
                heading, lines = "Objects of government", [lines[0][len("Objects of government."):].strip()] + lines[1:]
            articles.append(("00", "Preamble", [section("Preamble", heading, lines, "Me. Const. pmbl.", PAGE)], PAGE))
            continue
        art, part = group["art"], group["part"]
        sid = f"Art. {art}, Pt. {part}" if part else f"Art. {art}"
        cite = f"Me. Const. art. {art}, pt. {part}" if part else f"Me. Const. art. {art}"
        label = f"Article {art}" + (f", Part {part}" if part else "") + (f". {group['name']}" if group["name"] else "")
        items = [section(f"{sid}, Sec. {item['sid']}", item["heading"], item["lines"], f"{cite}, § {item['sid']}", PAGE) for item in group["items"] if item["lines"]]
        articles.append((f"{arabic(art):02d}" + (f"-{part}" if part else ""), label, items, PAGE))
    return articles


def build(source, out):
    corpus = Corpus(out, "us-me-constitution", "Maine Constitution", SOURCE)
    page = (Path(source) / "constitution.html").read_text(encoding="utf-8", errors="replace")
    add_articles(corpus, "constitution", "Maine Constitution", parse(page), "Maine", PAGE)
    return corpus.finish({"attribution": "Constitution of the State of Maine, from the Maine State Legislature (legislature.maine.gov)."})


SAMPLES = [
    ("Me. Const. art. I, § 4", "Every citizen may freely speak, write and publish sentiments on any subject"),
    ("Me. Const. art. IV, pt. 3, § 1", "The Legislature, with the exceptions hereinafter stated"),
]
MIN_SECTIONS = 120
