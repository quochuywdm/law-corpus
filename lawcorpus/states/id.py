"""Idaho Statutes from the Legislature's "Download Entire Chapter (PDF)" files, which the title pages link; URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).

Each PDF is turned into text with poppler's pdftotext when it is downloaded, and only the text is kept.
A section starts with "6-321. SECURITY DEPOSITS. (1) …" (a long catchline wraps), ends with its history in brackets, which is left out, and each page after the first starts with its number.
"""
import re
import shutil
import subprocess
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, title_case

SITE = "https://legislature.idaho.gov"
INDEX = SITE + "/statutesrules/idstat/"
SOURCE = "https://legislature.idaho.gov/statutesrules/idstat (Idaho Statutes, Idaho Legislature)"
TITLE_LINK = re.compile(r'href="/statutesrules/idstat/Title(\d+)/?"', re.IGNORECASE)
PDF_LINK = re.compile(r'href="(/wp-content/uploads/statutesrules/idstat/Title(\d+)/(T\d+CH[0-9A-Za-z]+)\.pdf)"', re.IGNORECASE)
SID = r"\d+[A-Z]?-\d+[A-Z]*(?:-\d+[A-Z]*)?"
START = re.compile(r"^(" + SID + r")\.(?:\s+(.*))?$")
GONE_LINE = re.compile(r"^\[?\(?(REPEALED|RESERVED|EXPIRED|TRANSFERRED|REDESIGNATED)", re.IGNORECASE)
PART = re.compile(r"^(SUB)?PART\s+\d+[A-Z]?\.?$")
ITEM_START = re.compile(r"^(\(\d+[a-z]?\)|\([a-z]{1,4}\)|\([A-Z]{1,3}\)|\d+\.|[a-z]\.)\s")
PREV_END = re.compile(r"([.:;]|[;,]\s*(and|or),?)$")
ENUMERATOR = re.compile(r"\(?\d+[A-Za-z]?\)?|\(?[A-Z]\)?")
HISTORY_NOTE = re.compile(r"\b(sec\.|ch\.|added|am\.|I\.C\.)")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def pdftotext():
    found = shutil.which("pdftotext") or ("/opt/homebrew/bin/pdftotext" if Path("/opt/homebrew/bin/pdftotext").exists() else None)
    if not found:
        raise SystemExit("pdftotext (poppler) is needed for Idaho")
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
    index = get(INDEX, delay=1.0).decode("utf-8", errors="replace")
    titles = list(dict.fromkeys(TITLE_LINK.findall(index)))
    print(f"idstat index: {len(titles)} titles, first {titles[:5]}")
    files = []
    for title in titles:
        try:
            page = get(f"{INDEX}Title{title}/", delay=1.0).decode("utf-8", errors="replace")
        except Exception as error:
            print(f"title {title}: {error}")
            continue
        found = [(path, name) for path, _, name in PDF_LINK.findall(page)]
        if not found:
            print(f"title {title}: no chapter PDFs linked")
        files += [f for f in dict.fromkeys(found) if f not in files]
    print(f"{len(files)} chapter PDFs, first {[name for _, name in files[:5]]}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda pair: fetch_one(dest, pair[0], pair[1], tool), files))


def text_lines(raw):
    """Non-empty lines, without the page number that tops every page after the first."""
    lines = []
    for number, page in enumerate(raw.split("\f")):
        rows = [row.strip() for row in page.splitlines() if row.strip()]
        if number and rows and rows[0].isdigit():
            rows = rows[1:]
        lines += rows
    return lines


def split_heading(rest):
    """(catchline, text after it) when rest starts with an upper-case catchline ending in a period, else None."""
    lower = re.search(r"[a-z]", rest)
    cut = rest[:lower.start()] if lower else rest
    # The catchline ends at the last period before the text, but not at a list number such as "1." that starts the text.
    ends = [m.start() for m in re.finditer(r"\.(?=\s|$)", cut) if not ENUMERATOR.fullmatch(cut[:m.start()].split(" ")[-1])]
    if not ends or not re.search(r"[A-Z]", cut[:ends[-1]]):
        return None
    return cut[:ends[-1]].strip(), rest[ends[-1] + 1:].strip()


def drop_history(lines):
    for k in range(len(lines) - 1, -1, -1):
        if lines[k].startswith("["):
            tail = " ".join(lines[k:])
            if tail.endswith("]") and HISTORY_NOTE.search(tail):
                return lines[:k]
            break
    return lines


def paragraphs(lines):
    out = []
    for line in lines:
        # A wrapped line joins the one before; only a list number after the end of a clause starts a new paragraph.
        if out and not (ITEM_START.match(line) and PREV_END.search(out[-1])):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def chapter_items(raw, title):
    lines = text_lines(raw)
    name, items, current, last, i = "", [], None, None, 0
    while i < len(lines):
        line = lines[i]
        if not current and not name and re.match(r"^CHAPTER\s+\S+$", line) and i + 1 < len(lines):
            name = lines[i + 1]
            i += 2
            continue
        if PART.match(line) and i + 1 < len(lines) and not re.search(r"[a-z]", lines[i + 1]):
            items.append(Group(f"{line.rstrip('.').title()}. {title_case(lines[i + 1])}"))
            current = None
            i += 2
            continue
        match = START.match(line)
        if match and match.group(1).split("-")[0] == title:
            ok = last is None or natural(match.group(1)) > natural(last)
            # A wrapped line can begin with a cross-reference ("…section / 6-316. …"); a real start follows the end of a clause.
            if ok and current is not None and current["lines"]:
                ok = re.search(r"[.:;\]]$", current["lines"][-1]) is not None
            rest, j, displaced = match.group(2) or "", i, []
            # pdftotext sometimes puts the number on a line of its own, with a stray last word of the text before the catchline.
            while not rest and j + 1 < len(lines) and j - i < 3:
                j += 1
                if split_heading(lines[j]) or not re.search(r"[a-z]", lines[j]):
                    rest = lines[j]
                else:
                    displaced.append(lines[j])
            while not re.search(r"[a-z]", rest) and not GONE_LINE.match(rest) and j + 1 < len(lines) and j - i < 3 and not START.match(lines[j + 1]):
                j += 1
                rest += " " + lines[j]
            heading = split_heading(rest) if ok else None
            if ok and (heading or GONE_LINE.match(rest)):
                title_text, first = heading if heading else (rest.strip("[]. "), "")
                current = {"sid": match.group(1), "title": title_text, "lines": [first] if first else [], "tail": displaced, "gone": not heading}
                items.append(current)
                last = match.group(1)
                i = j + 1
                continue
        if current is not None:
            current["lines"].append(line)
        i += 1
    return name, items


def to_items(raw, title, chapter):
    out = []
    for item in raw:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = paragraphs(drop_history(item["lines"]) + item["tail"])
        if item["gone"] or not lines:
            continue
        sid = item["sid"]
        url = f"{SITE}/statutesrules/idstat/Title{title}/T{title}CH{chapter}/SECT{sid}/"
        out.append(Section(sid, item["title"], lines, f"Idaho Code § {sid}", url))
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-id", "Idaho law", SOURCE)
    for path in sorted(Path(source).glob("T*CH*.txt"), key=lambda p: natural(p.stem)):
        title, chapter = re.match(r"T(\d+)CH([0-9A-Za-z]+)$", path.stem).groups()
        name, raw = chapter_items(path.read_text(encoding="utf-8", errors="replace"), title)
        items = to_items(raw, title, chapter)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"Idaho Statutes Title {title}, Chapter {chapter}" + (f". {title_case(name)}" if name else "")
        meta = {"title": doc_title, "title_number": title, "chapter": chapter, "source": f"{SITE}/statutesrules/idstat/Title{title}/T{title}CH{chapter}/"}
        corpus.add(f"title{title}/ch-{chapter}", doc_title, meta, items, label=f"Title {title} Chapter {chapter}", extent="Idaho")
    return corpus.finish({"attribution": "Idaho Statutes, from the Idaho Legislature (legislature.idaho.gov)."})


SAMPLES = [
    ("Idaho Code § 6-321", "shall not retain any part of a security deposit to cover normal wear and tear"),
    ("Idaho Code § 6-301", "Every person is guilty of a forcible entry"),
]
# coverage.yml of Vaquill-AI/open-us-law counts 22,754 Idaho statute sections; the floor is about 70% of that.
MIN_SECTIONS = 16000
