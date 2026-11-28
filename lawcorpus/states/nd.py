"""North Dakota Century Code from the Legislative Assembly's chapter PDFs (ndlegis.gov/cencode/t47c16.pdf), which the site calls the official version.

The 2,500-odd chapter files are all linked from one index page. Each PDF is turned into text with poppler's pdftotext when it is downloaded, and only the text is kept.
In the text a section starts with "47-16-07.1. Catchline." (a long catchline wraps onto the next line); "Page No." footers are dropped and wrapped lines are joined back.
"""
import re
import shutil
import subprocess
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, title_case

SITE = "https://ndlegis.gov"
INDEX = SITE + "/general-information/north-dakota-century-code/index.html"
SOURCE = "https://ndlegis.gov/general-information/north-dakota-century-code (North Dakota Legislative Branch)"
PDF_LINK = re.compile(r'href="(/cencode/(t[0-9-]+c[0-9.-]+)\.pdf)')
SID = r"\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?"
FOOTER = re.compile(r"^Page No\. \d+$")
ITEM_START = re.compile(r"^(\d+\.|[a-z]\.|\(\d+\)|\([a-z]{1,4}\))\s")
GONE = re.compile(r"^(Repealed|Superseded|Reserved|Expired|Transferred|Renumbered)", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def pdftotext():
    found = shutil.which("pdftotext") or ("/opt/homebrew/bin/pdftotext" if Path("/opt/homebrew/bin/pdftotext").exists() else None)
    if not found:
        raise SystemExit("pdftotext (poppler) is needed for North Dakota")
    return found


def fetch_one(dest, path, name, tool):
    target = dest / f"{name}.txt"
    if target.exists():
        return
    pdf = dest / f"{name}.pdf"
    try:
        get(SITE + path, pdf, delay=1.0)
        subprocess.run([tool, "-enc", "UTF-8", str(pdf), str(target)], check=True, capture_output=True)
    except Exception as error:
        print(f"{name}: {error}")
        target.unlink(missing_ok=True)
    finally:
        pdf.unlink(missing_ok=True)


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    tool = pdftotext()
    index = get(INDEX, delay=1).decode("utf-8", errors="replace")
    files = list(dict.fromkeys(PDF_LINK.findall(index)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda pair: fetch_one(dest, pair[0], pair[1], tool), files))


def chapter_sections(raw, name):
    lines = [line.strip() for line in raw.replace("\f", "\n").splitlines()]
    lines = [line for line in lines if line and not FOOTER.match(line)]
    # The first chapter of a title starts with "TITLE n" and its name before the "CHAPTER n" line.
    heading = next((lines[i + 1] for i in range(min(len(lines) - 1, 6)) if lines[i].upper().startswith("CHAPTER ")), "")
    header = re.compile(r"^(" + SID + r")\.\s+(.*)$")
    items, current, i = [], None, 0
    while i < len(lines):
        line = lines[i]
        match = header.match(line)
        # A wrapped line can start with a cross-reference ("…under section / 12.1-23-05. In all other cases…").
        # A real heading follows the end of a sentence and comes after the section before it.
        if match and current is not None:
            ends_sentence = re.search(r"[.:;]$|^CHAPTER|^\[", lines[i - 1]) is not None
            if not ends_sentence or natural(match.group(1)) <= natural(current["sid"]):
                match = None
        if match:
            title = match.group(2)
            # A long catchline goes on over up to two more lines until it ends with a period.
            extra = 0
            while not title.endswith(".") and extra < 2 and i + 1 < len(lines) and not header.match(lines[i + 1]):
                i += 1
                extra += 1
                title += " " + lines[i]
            current = {"sid": match.group(1), "title": title.rstrip("."), "lines": []}
            items.append(current)
        elif current is not None:
            if current["lines"] and not ITEM_START.match(line):
                current["lines"][-1] += " " + line
            else:
                current["lines"].append(line)
        i += 1
    pdf = f"{SITE}/cencode/{name}.pdf"
    sections = []
    for item in items:
        if not item["lines"] and GONE.match(item["title"]):
            continue
        sid = item["sid"]
        sections.append(Section(sid, item["title"], item["lines"], f"N.D. Cent. Code § {sid}", f"{pdf}#nameddest={sid.replace('.', 'p')}"))
    return heading, sections


def build(source, out):
    corpus = Corpus(out, "us-nd", "North Dakota law", SOURCE)
    for path in sorted(Path(source).glob("t*.txt"), key=lambda p: natural(p.stem)):
        heading, items = chapter_sections(path.read_text(encoding="utf-8", errors="replace"), path.stem)
        if not items:
            continue
        chapter = items[0].sid.rsplit("-", 1)[0]
        doc_title = f"North Dakota Century Code chapter {chapter}" + (f". {title_case(heading)}" if heading else "")
        meta = {"title": doc_title, "chapter": chapter, "source": f"{SITE}/cencode/{path.stem}.pdf"}
        corpus.add(f"ch-{chapter}", doc_title, meta, items, label=f"Chapter {chapter}", extent="North Dakota")
    return corpus.finish({"attribution": "North Dakota Century Code, from the North Dakota Legislative Branch (ndlegis.gov)."})


SAMPLES = [
    ("N.D. Cent. Code § 47-16-01", "temporary possession and use of"),
]
MIN_SECTIONS = 15000
