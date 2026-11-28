"""Louisiana Revised Statutes and the Civil, Civil Procedure, Criminal Procedure, Evidence and Children's codes from legis.la.gov; URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).

Each title or code lists its sections on one table of contents page (Laws_Toc.aspx?folder=N) and each section has its own Law.aspx?d=<id> page, so the fetch makes one request per section.
A Law page holds the label ("RS 9:3251"), centred headings, the "§3251. Heading" line, the text, then the history ("Acts 1972, No. 696…") and code comments, which are left out.
"""
import re
import time
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text

SITE = "https://legis.la.gov/legis/"
SOURCE = "https://legis.la.gov/legis/LawSearch.aspx (Louisiana Laws, Louisiana State Legislature)"
# Folder name → (table of contents header, file title, citation before the article number, headings that start a new file).
CODES = {
    "cc": ("Civil Code", "Louisiana Civil Code", "La. Civ. Code art.", ("BOOK", "TITLE", "PRELIMINARY TITLE")),
    "ccp": ("Code of Civil Procedure", "Louisiana Code of Civil Procedure", "La. Code Civ. Proc. art.", ("BOOK", "TITLE")),
    "ccrp": ("Code of Criminal Procedure", "Louisiana Code of Criminal Procedure", "La. Code Crim. Proc. art.", ("BOOK", "TITLE")),
    "ce": ("Code of Evidence", "Louisiana Code of Evidence", "La. Code Evid. art.", ("CHAPTER",)),
    "chc": ("Children's Code", "Louisiana Children's Code", "La. Child. Code art.", ("TITLE",)),
}
FOLDERS = range(60, 301)
TOC_HEADER = re.compile(r'id="ctl00_ctl00_PageBody_PageContent_LabelHeader"[^>]*>(.*?)</span>', re.DOTALL)
RS_HEADER = re.compile(r"^Revised Statutes - Title (\S+)$", re.IGNORECASE)
ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL)
DOC_LINK = re.compile(r'<a[^>]*href="Law\.aspx\?d=(\d+)"[^>]*>(.*?)</a>', re.DOTALL)
SKIP = re.compile(r"^(Repealed|Blank|Reserved|Redesignated|Renumbered|Transferred|Expired)\b", re.IGNORECASE)
LABEL = re.compile(r'id="ctl00_PageBody_LabelName"[^>]*>(.*?)</span>', re.DOTALL)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
HEADING = re.compile(r"^(?:§|Art\.)\s*([0-9][0-9A-Za-z.:\-]*)\.\s*(.*)$")
LA_HISTORY = re.compile(r"^(Acts \d{4}|Added by Acts|Amended by Acts|Redesignated|Renumbered|Repealed by|Reenacted by|Source:|History:)", re.IGNORECASE)
NOTE = re.compile(r"^\{*\s*NOTE:", re.IGNORECASE)
COMMENTS = re.compile(r"^(Revision Comments?|Comments?\b|Official Revision Comments?|Editor'?s Note|Reporter'?s Comments?)", re.IGNORECASE)
ROMAN = re.compile(r"^(M{0,3})(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})[.,:;]?$")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def heading_case(words):
    """Title case for an upper-case heading, keeping Roman numerals and numbers ("PART IV" → "Part IV", "3-A" stays)."""
    small = {"and", "or", "of", "the", "for", "to", "in", "on", "by", "a", "an"}
    out = []
    for i, word in enumerate(words.split()):
        if (ROMAN.match(word) and word.strip(".,:;")) or re.search(r"\d", word):
            out.append(word)
        elif i and word.lower() in small and not out[-1].endswith((".", ":")):
            out.append(word.lower())
        else:
            out.append(word[:1].upper() + word[1:].lower())
    return " ".join(out)


def folder_key(header):
    """The folder name for a table of contents header, or None when it is not a statute body."""
    match = RS_HEADER.match(header)
    if match:
        return "rs-" + match.group(1).replace(":", "_")
    plain = header.replace("\u2019", "'").lower()
    return next((key for key, code in CODES.items() if code[0].lower() == plain), None)


def toc_rows(page):
    rows = []
    for row in ROW.findall(page):
        links = DOC_LINK.findall(row)
        if links:
            rows.append((links[0][0], text(links[0][1]), text(links[1][1]) if len(links) > 1 else ""))
    return rows


def wanted(key, label, title):
    """A row worth fetching: a numbered section that the list does not mark as repealed or blank."""
    if SKIP.match(title):
        return False
    number = label.split(" ", 1)[-1]
    return ":" in number if key.startswith("rs-") else bool(re.match(r"^[0-9]", number))


def scan(dest):
    """Finds the table of contents folder of every title and code, saving each list as toc.tsv."""
    listing = dest / "folders.tsv"
    if listing.exists():
        return [line.split("\t")[1] for line in listing.read_text(encoding="utf-8").splitlines() if "\t" in line]
    found = []
    for folder in FOLDERS:
        try:
            page = get(f"{SITE}Laws_Toc.aspx?folder={folder}", delay=1.0, tries=2).decode("utf-8", errors="replace")
        except Exception as error:
            print(f"folder {folder}: {error}")
            continue
        header = TOC_HEADER.search(page)
        key = folder_key(text(header.group(1))) if header else None
        # A title page's header says only "Revised Statutes" (seen from GitHub on 28/11/2026); its first row, "RS 9", names the title.
        if not key and header and text(header.group(1)).lower() == "revised statutes":
            first = toc_rows(page)[:1]
            number = re.match(r"^RS\s+(\S+)$", first[0][1]) if first else None
            key = "rs-" + number.group(1).replace(":", "_") if number else None
        rows = toc_rows(page) if key else []
        if not rows:
            continue
        (dest / key).mkdir(parents=True, exist_ok=True)
        (dest / key / "toc.tsv").write_text("".join(f"{d}\t{label}\t{title}\n" for d, label, title in rows), encoding="utf-8")
        found.append((folder, key))
        print(f"folder {folder}: {key}, {len(rows)} rows")
    listing.write_text("".join(f"{folder}\t{key}\n" for folder, key in found), encoding="utf-8")
    return [key for _, key in found]


def fetch_doc(dest, key, docid, deadline):
    """Saves one Law page; returns False only when the time budget is spent and the page is left for the next run."""
    target = dest / key / f"{docid}.html"
    if target.exists():
        return True
    if time.time() > deadline:
        return False
    try:
        page = get(f"{SITE}Law.aspx?d={docid}", delay=1.0).decode("utf-8", errors="replace")
    except Exception as error:
        print(f"{key} {docid}: {error}")
        return True
    start = page.find('id="ctl00_PageBody_LabelName"')
    if start < 0:
        print(f"{key} {docid}: no LabelName")
        return True
    end = page.find("<footer", start)
    target.write_text("<span " + page[start:end if end > 0 else len(page)], encoding="utf-8")
    return True


def fetch(dest, workers=3, hours=4.5):
    """Three requests at a time, one second apart in each; about 47,000 pages take about five hours, so the fetch stops after `hours` and the next run goes on."""
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + hours * 3600
    keys = scan(dest)
    print(f"{len(keys)} tables of contents: {', '.join(keys[:8])}…")
    jobs = []
    for key in keys:
        for line in (dest / key / "toc.tsv").read_text(encoding="utf-8").splitlines():
            docid, label, title = (line.split("\t") + ["", ""])[:3]
            if wanted(key, label, title):
                jobs.append((key, docid))
    print(f"{len(jobs)} sections to fetch")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        left = list(pool.map(lambda job: fetch_doc(dest, job[0], job[1], deadline), jobs)).count(False)
    # The INCOMPLETE file tells the GitHub workflow to keep what was fetched and run again instead of building.
    if left:
        print(f"Louisiana: time budget reached with {left} sections left; run fetch again to go on")
        (dest / "INCOMPLETE").write_text(f"{left} sections left\n")
    else:
        (dest / "INCOMPLETE").unlink(missing_ok=True)


def parse_doc(page):
    """(label, headings before the section, heading, body lines) of one saved Law page."""
    label = LABEL.search(page)
    label = text(label.group(1)) if label else ""
    start = page.find('id="ctl00_PageBody_LabelDocument"')
    blocks = [text(p).replace("\xad", "") for p in PARAGRAPH.findall(page[start:] if start >= 0 else "")]
    blocks = [b for b in blocks if b]
    for i, block in enumerate(blocks):
        match = HEADING.match(block)
        if match:
            return label, blocks[:i], match.group(2).strip().rstrip("."), body_lines(blocks[i + 1:])
    return label, [], "", body_lines([b for b in blocks if re.search(r"[a-z]", b)])


def body_lines(blocks):
    lines = []
    for block in blocks:
        if COMMENTS.match(block):
            break
        if LA_HISTORY.match(block) or NOTE.match(block):
            continue
        lines.append(block)
    return lines


def documents(folder, key):
    """Yields (first number, file heading, items) for one title or code, starting a new file at each chapter (titles) or book and title (codes)."""
    rows = []
    for line in (folder / "toc.tsv").read_text(encoding="utf-8").splitlines():
        docid, label, title = (line.split("\t") + ["", ""])[:3]
        path = folder / f"{docid}.html"
        if path.exists() and wanted(key, label, title):
            rows.append((docid, title, path))
    statutes = key.startswith("rs-")
    starts = ("CHAPTER",) if statutes else CODES[key][3]
    first, heading, items, carried, book = None, "", [], [], ""
    for docid, toc_title, path in rows:
        label, headers, title, lines = parse_doc(path.read_text(encoding="utf-8", errors="replace"))
        headers = carried + headers
        sid = label.split(" ", 1)[-1].strip()
        if not sid or not lines:
            # A chapter can start on a number with no text left; its headings belong to the next section.
            carried = headers
            continue
        carried = []
        new_file = [h for h in headers if h.upper().startswith(starts)]
        if new_file and any(isinstance(i, Section) for i in items):
            yield first, heading, items
            first, heading, items = None, "", []
        book = next((heading_case(h) for h in headers if not statutes and h.upper().startswith("BOOK")), book)
        if new_file:
            heading = ", ".join(heading_case(h) for h in new_file)
            # A code title page does not repeat its book, so the last book seen names the file too.
            if book and not any(h.upper().startswith("BOOK") for h in new_file):
                heading = f"{book}, {heading}"
        for header in headers:
            if header not in new_file and not (statutes and re.match(r"^TITLE \d", header, re.IGNORECASE)):
                items.append(Group(heading_case(header)))
        if first is None:
            first = sid
        cite = f"La. Rev. Stat. § {sid}" if statutes else f"{CODES[key][2]} {sid}"
        items.append(Section(sid, title or toc_title, lines, cite, f"{SITE}Law.aspx?d={docid}"))
    if any(isinstance(i, Section) for i in items):
        yield first, heading, items


def build(source, out):
    source = Path(source)
    corpus = Corpus(out, "us-la", "Louisiana law", SOURCE)
    folders = [d for d in source.iterdir() if d.is_dir() and (d / "toc.tsv").exists()]
    order = list(CODES)
    folders.sort(key=lambda d: (1, order.index(d.name), []) if d.name in CODES else (0, 0, natural(d.name)))
    for folder in folders:
        key = folder.name
        for first, heading, items in documents(folder, key):
            while items and isinstance(items[-1], Group):
                items.pop()
            if key.startswith("rs-"):
                title = key[3:].replace("_", ":")
                stem = f"{key}/s-{first.split(':', 1)[-1]}"
                doc_title = f"Louisiana Revised Statutes Title {title}" + (f", {heading}" if heading else "")
                meta = {"title": doc_title, "title_number": title, "source": f"{SITE}LawSearch.aspx"}
                label = f"Title {title}"
            else:
                stem = f"{key}/art-{first}"
                doc_title = CODES[key][1] + (f", {heading}" if heading else "")
                meta = {"title": doc_title, "code": key, "source": f"{SITE}LawSearch.aspx"}
                label = CODES[key][1]
            corpus.add(stem, doc_title, meta, items, label=label, extent="Louisiana")
    return corpus.finish({"attribution": "Louisiana Revised Statutes and codes, from the Louisiana State Legislature (legis.la.gov). The site says its text is not official or authoritative."})


SAMPLES = [
    ("La. Rev. Stat. § 9:3251", "within one month after the lease shall terminate"),
    ("La. Civ. Code art. 2668", "Lease is a synallagmatic contract"),
]
# coverage.yml of Vaquill-AI/open-us-law counts 43,474 Louisiana statute sections and articles; the floor is about 70% of that.
MIN_SECTIONS = 30000
