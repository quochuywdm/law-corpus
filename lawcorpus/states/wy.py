"""Wyoming Statutes from the Legislature's title PDFs (wyoleg.gov/statutes/compress/title01.pdf), turned into text with poppler's pdftotext.

Layout mode keeps "1-1-101.   Catchline." on one indented line and indents the first line of each paragraph; CHAPTER and ARTICLE lines are headings.
Page breaks leave blank lines inside paragraphs, so wrapped lines are joined back by indentation, not by blank lines.
"""
import re
import shutil
import subprocess
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, title_case

PDF = "https://wyoleg.gov/statutes/compress/title{n:02d}.pdf"
SOURCE = "https://wyoleg.gov/StateStatutes/StatutesDownload (Wyoming Legislature)"
TITLES = range(1, 46)
CHAPTER = re.compile(r"^CHAPTER (\S+) - (.+)$")
ARTICLE = re.compile(r"^ARTICLE (\S+) - (.+)$")
SUBHEAD = re.compile(r"^\s{3,}((?:Division|Subarticle|Part) [0-9A-Z]+\. [A-Z][^.]{0,80})$")
GONE = re.compile(r"^(Repealed|Renumbered|Superseded|Reserved|Expired|Transferred)", re.IGNORECASE)


def pdftotext():
    found = shutil.which("pdftotext") or ("/opt/homebrew/bin/pdftotext" if Path("/opt/homebrew/bin/pdftotext").exists() else None)
    if not found:
        raise SystemExit("pdftotext (poppler) is needed for Wyoming")
    return found


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    tool = pdftotext()
    for n in TITLES:
        target = dest / f"title{n:02d}.txt"
        if target.exists():
            continue
        pdf = dest / f"title{n:02d}.pdf"
        try:
            get(PDF.format(n=n), pdf, delay=2.0, tries=2)
            if pdf.read_bytes()[:4] == b"%PDF":
                subprocess.run([tool, "-layout", "-enc", "UTF-8", str(pdf), str(target)], check=True, capture_output=True)
        except Exception as error:
            # Title numbers with no title (there are gaps) answer an error page; they are skipped.
            print(f"title {n}: {error}")
        finally:
            pdf.unlink(missing_ok=True)


def chapters(raw, title):
    """Yields (chapter heading, items) for each chapter of a title's text (pdftotext -layout)."""
    header = re.compile(r"^\s+(" + re.escape(title) + r"-\d+(?:\.\d+)?-\d+(?:\.\d+)?)\.\s+(.*)$")
    lines = raw.replace("\f", "\n").splitlines()
    chapter, items, current, i = "", [], None, 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        match = header.match(line)
        if CHAPTER.match(stripped):
            if items:
                yield chapter, items
            found = CHAPTER.match(stripped)
            chapter, items, current = f"Chapter {found.group(1)}. {title_case(found.group(2))}", [], None
        elif ARTICLE.match(stripped):
            found = ARTICLE.match(stripped)
            items.append(Group(f"Article {found.group(1)}. {title_case(found.group(2))}"))
            current = None
        elif SUBHEAD.match(line):
            items.append(Group(SUBHEAD.match(line).group(1)))
            current = None
        elif match:
            catch = match.group(2).strip()
            # A long catchline wraps onto the next unindented line(s) and ends with a period.
            while not catch.endswith(".") and i + 1 < len(lines) and lines[i + 1].strip() and not header.match(lines[i + 1]):
                i += 1
                catch += " " + lines[i].strip()
            current = {"sid": match.group(1), "title": catch.rstrip("."), "lines": []}
            items.append(current)
        elif current is not None:
            # An indented line starts a paragraph; an unindented one goes on with the last. Blank lines are page breaks, not paragraph ends.
            if current["lines"] and not line.startswith("   "):
                current["lines"][-1] += " " + stripped
            else:
                current["lines"].append(re.sub(r"\s{2,}", " ", stripped))
        i += 1
    if items:
        yield chapter, items


def build(source, out):
    corpus = Corpus(out, "us-wy", "Wyoming law", SOURCE)
    for path in sorted(Path(source).glob("title*.txt")):
        n = int(path.stem[len("title"):])
        raw = path.read_text(encoding="utf-8", errors="replace")
        first = raw.strip().splitlines()[0] if raw.strip() else ""
        title_name = title_case(first.split(" - ", 1)[1]) if " - " in first else ""
        for chapter, raw_items in chapters(raw, str(n)):
            items = []
            for item in raw_items:
                if isinstance(item, Group):
                    items.append(item)
                    continue
                # A repealed number has no text; lines after it are a wrapped note or a heading, never law.
                if GONE.match(item["title"]) and (not item["lines"] or re.search(r"\b(Laws|ch\.)", item["title"])):
                    continue
                sid = item["sid"]
                items.append(Section(sid, item["title"], item["lines"], f"Wyo. Stat. § {sid}", PDF.format(n=n)))
            while items and isinstance(items[-1], Group):
                items.pop()
            if not any(isinstance(item, Section) for item in items):
                continue
            number = re.match(r"Chapter (\S+)\.", chapter)
            stem = f"title{n:02d}/ch-{number.group(1) if number else '0'}"
            doc_title = f"Wyoming Statutes Title {n}" + (f" ({title_name})" if title_name else "") + (f", {chapter}" if chapter else "")
            meta = {"title": doc_title, "title_number": str(n), "source": PDF.format(n=n)}
            corpus.add(stem, doc_title, meta, items, label=f"Title {n} {chapter}".strip(), extent="Wyoming")
    return corpus.finish({"attribution": "Wyoming Statutes, from the Wyoming Legislature (wyoleg.gov)."})


SAMPLES = [
    ("Wyo. Stat. § 1-1-101", "liberally construed to promote its object"),
]
MIN_SECTIONS = 10000
