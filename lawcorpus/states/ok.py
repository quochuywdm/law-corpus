"""Oklahoma Statutes from the Legislature's complete-title PDFs (oklegislature.gov/OK_Statutes/CompleteTitles/os<title>.pdf), turned into text with poppler's pdftotext.

A title opens with a table of contents (lines with dot leaders, skipped); each section then starts "§41-115. Damage or security deposits.", its text is wrapped at the page width, and its history ("Added by Laws 1978, …") ends it and is left out.
oklegislature.gov's robots.txt asks every crawler to stay out; it is read anyway since 29/11/2026.
"""
import re
import shutil
import subprocess
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get

SITE = "https://www.oklegislature.gov"
INDEX = SITE + "/osstatuestitle.html"
SOURCE = "https://www.oklegislature.gov/osstatuestitle.html (Oklahoma Statutes, Oklahoma Legislature)"
PDF_LINK = re.compile(r'href="(?:https?://www\.oklegislature\.gov)?/OK_Statutes/CompleteTitles/os([0-9]+[A-Z]?)\.pdf"', re.IGNORECASE)
START = re.compile(r"^§\s?([0-9]+[A-Z]?)-([0-9A-Za-z.\-]+?)\.(?:\s+(.*))?$")
LEADER = re.compile(r"\.{6,}\s*\d*\s*$")
PAGE_HEAD = re.compile(r"^(Oklahoma Statutes - Title \S+.*|Page \d+|OKLAHOMA STATUTES|TITLE \d+[A-Z]?\. .*)$")
HISTORY = re.compile(r"^(Added by|Amended by|Laws \d{4}|R\.\s?L\.|Renumbered|Repealed by|NOTE:|St\.\s?Supp\.|Comp\.\s?St\.|R\.\s?S\.|S\.\s?L\.|Code \d{4}|Mansf\.|Gen\.\s?St\.|Okl\.\s?St\.|Ind\.\s?T\.|Wilson|Sess\. Laws)")
GONE = re.compile(r"^(Repealed|Renumbered|Reserved|Expired|Superseded)", re.IGNORECASE)
ITEM_START = re.compile(r"^(\(?\d+[a-z]?[.)]|\(?[A-Z]{1,2}[.)]|\(?[a-z]{1,3}[.)]|\([ivx]+\))(\s|$)")
PREV_END = re.compile(r"([.:;]|[;,]\s*(and|or),?)$")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def pdftotext():
    found = shutil.which("pdftotext") or ("/opt/homebrew/bin/pdftotext" if Path("/opt/homebrew/bin/pdftotext").exists() else None)
    if not found:
        raise SystemExit("pdftotext (poppler) is needed for Oklahoma")
    return found


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    tool = pdftotext()
    index = get(INDEX, delay=1).decode("utf-8", errors="replace")
    titles = list(dict.fromkeys(PDF_LINK.findall(index)))
    print(f"Oklahoma: {len(titles)} title PDFs, first {titles[:5]}")
    if len(titles) < 80:
        raise SystemExit(f"only {len(titles)} title PDFs linked on {INDEX}")
    for title in titles:
        target = dest / f"os{title}.txt"
        if target.exists():
            continue
        pdf = dest / f"os{title}.pdf"
        try:
            get(f"{SITE}/OK_Statutes/CompleteTitles/os{title}.pdf", pdf, delay=2)
            subprocess.run([tool, "-enc", "UTF-8", str(pdf), str(target)], check=True, capture_output=True)
        except Exception as error:
            print(f"title {title}: {error}")
            target.unlink(missing_ok=True)
        finally:
            pdf.unlink(missing_ok=True)


def text_lines(raw):
    """Non-empty lines without page headers; a list number left alone on its line joins the line after it."""
    lines = []
    for row in raw.replace("\f", "\n").splitlines():
        row = row.strip()
        if not row or PAGE_HEAD.match(row):
            continue
        if lines and re.fullmatch(r"\(?\d{1,3}[a-z]?[.)]|\(?[A-Za-z]{1,2}[.)]", lines[-1]):
            lines[-1] += " " + row
            continue
        lines.append(row)
    return lines


def paragraphs(lines):
    out = []
    for line in lines:
        # A wrapped line joins the one before; only a list mark after the end of a clause starts a new paragraph.
        if out and not (ITEM_START.match(line) and PREV_END.search(out[-1])):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def title_items(raw, title):
    lines = text_lines(raw)
    # The text starts at the first section number with no dot leader on its line or the two after it; everything before is the table of contents.
    begin = next((k for k, line in enumerate(lines) if START.match(line) and not any(LEADER.search(row) for row in lines[k:k + 3])), 0)
    lines = [line for line in lines[begin:] if not LEADER.search(line)]
    found, current = [], None
    i = 0
    while i < len(lines):
        line = lines[i]
        match = START.match(line)
        if match and match.group(1) == title:
            heading = match.group(3) or ""
            # Some numbers stand alone on their line, with the heading on the next one.
            if not heading and i + 1 < len(lines) and lines[i + 1].endswith(".") and len(lines[i + 1]) < 200 and lines[i + 1][:1].isupper() and not START.match(lines[i + 1]):
                i += 1
                heading = lines[i]
            # A long heading wraps; its next lines start in lower case or with a dash.
            while heading and not heading.endswith(".") and i + 1 < len(lines) and re.match(r"^[a-z\-–(]", lines[i + 1]) and len(heading) < 400:
                i += 1
                heading += " " + lines[i]
            current = {"sid": f"{title}-{match.group(2)}", "heading": heading.rstrip("."), "lines": [], "gone": False}
            # A repealed number can come out of the PDF as "§12-21." / "1980." / "Repealed by Laws 1980, …".
            if not heading and any(re.search(r"\b(Repealed|Renumbered|Superseded) (by|as)\b", row) for row in lines[i + 1:i + 4]):
                current["gone"] = True
            found.append(current)
        elif current is not None:
            current["lines"].append(line)
        i += 1
    items = []
    for item in found:
        body = item["lines"]
        cut = next((k for k, line in enumerate(body) if HISTORY.match(line)), len(body))
        body = paragraphs(body[:cut])
        if not body or item["gone"] or GONE.match(item["heading"]):
            continue
        number = item["sid"].split("-", 1)[1]
        items.append(Section(item["sid"], item["heading"], body, f"Okla. Stat. tit. {title}, § {number}", f"{SITE}/OK_Statutes/CompleteTitles/os{title}.pdf"))
    return items


def build(source, out):
    corpus = Corpus(out, "us-ok", "Oklahoma law", SOURCE)
    for path in sorted(Path(source).glob("os*.txt"), key=lambda p: natural(p.stem)):
        title = path.stem[2:]
        raw = path.read_text(encoding="utf-8", errors="replace")
        items = title_items(raw, title)
        if not items:
            continue
        name = re.search(r"^TITLE\s+" + re.escape(title) + r"\.\s+(.+)$", raw, re.MULTILINE)
        doc_title = f"Oklahoma Statutes Title {title}" + (f" ({name.group(1).strip().title()})" if name else "")
        meta = {"title": doc_title, "title_number": title, "source": f"{SITE}/OK_Statutes/CompleteTitles/os{title}.pdf"}
        corpus.add(f"title-{title}", doc_title, meta, items, label=f"Title {title}", extent="Oklahoma")
    return corpus.finish({"attribution": "Oklahoma Statutes, from the Oklahoma Legislature (oklegislature.gov)."})


SAMPLES = [
    ("Okla. Stat. tit. 41, § 115", "Any damage or security deposit required by a landlord of a tenant must be kept in an escrow account"),
    ("Okla. Stat. tit. 25, § 1", "Words used in any statute are to be understood in their ordinary sense"),
]
MIN_SECTIONS = 24000
