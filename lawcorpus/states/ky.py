"""Kentucky Revised Statutes from the Legislative Research Commission (apps.legislature.ky.gov/law/statutes/), one PDF per section.

The index lists chapters (chapter.aspx?id=N, some split into subtitle pages), and a chapter page lists its sections as a.statute links (statute.aspx?id=N) under div.heading_text headings.
Each PDF becomes text with poppler's "pdftotext -layout": "383.580 Security deposits.", the text, then "Effective:", "History:" and notes, which are left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import shutil
import subprocess
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, text, title_case

SITE = "https://apps.legislature.ky.gov/law/statutes/"
SOURCE = "https://apps.legislature.ky.gov/law/statutes/ (Kentucky Legislative Research Commission)"
INDEX_TOKEN = re.compile(r'<span id="title">(.*?)</span>|<a class="(?:chapter|subchapter)"\s*(?:href="chapter\.aspx\?id=(\d+)")?\s*>(.*?)</a>', re.DOTALL)
PAGE_TOKEN = re.compile(r'<div class="heading_text">(.*?)</div>|<a class="statute" href="statute\.aspx\?id=(\d+)">(.*?)</a>', re.DOTALL)
LABEL = re.compile(r"^\.?([0-9A-Za-z][0-9A-Za-z.\-]*)\s+(.*)$")
PDF_SID = re.compile(r"^(\d+[A-Z]?\.[0-9A-Za-z\-]+)\b\s*(.*)$")
GONE = re.compile(r"^(Repealed|Renumbered|Reserved|Not yet utilized|Expired|Superseded|Transferred|Void)\b", re.IGNORECASE)
NOTES = re.compile(r"^(Effective:|History:|Legislative Research Commission Note|Catchline at (repeal|renumbering)|Note:)")
ITEM = re.compile(r"^(\(\d+[a-z]?\)|\([a-z]{1,4}\)|\([A-Z]\)|\d+\.\s)")
ENDS_CLAUSE = re.compile(r"([.:;][\"'”’)]*|[;,]\s+(and|or))$")


def natural(value):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", value)]


def pdftotext():
    found = shutil.which("pdftotext") or ("/opt/homebrew/bin/pdftotext" if Path("/opt/homebrew/bin/pdftotext").exists() else None)
    if not found:
        raise SystemExit("pdftotext (poppler) is needed for Kentucky")
    return found


def chapters(index):
    """The index as [(chapter number, chapter name, [(page id, subchapter name or "")])], in order."""
    result = []
    for _title, page_id, label in INDEX_TOKEN.findall(index):
        if _title:
            continue
        label = text(label)
        match = re.match(r"^CHAPTER\s+([0-9]+[A-Z]?)\s*(.*)$", label)
        if match:
            result.append((match.group(1), match.group(2).strip(), [(page_id, "")] if page_id else []))
        elif result and page_id:
            result[-1][2].append((page_id, label))
    return result


def page_links(page):
    """The statute links of a chapter page as [(statute id, label)], with headings as (None, heading)."""
    body = page.split('id="Panel1"', 1)[-1]
    return [(statute or None, text(label) if statute else text(heading)) for heading, statute, label in PAGE_TOKEN.findall(body)]


def fetch_statute(dest, statute, tool):
    target = dest / "s" / f"{statute}.txt"
    if target.exists():
        return
    pdf = dest / "s" / f"{statute}.pdf"
    try:
        get(f"{SITE}statute.aspx?id={statute}", pdf, delay=1.0)
        subprocess.run([tool, "-layout", "-enc", "UTF-8", str(pdf), str(target)], check=True, capture_output=True)
    except Exception as error:
        print(f"statute {statute}: {error}")
        target.unlink(missing_ok=True)
    finally:
        pdf.unlink(missing_ok=True)


def fetch(dest, workers=3):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    (dest / "s").mkdir(parents=True, exist_ok=True)
    tool = pdftotext()
    index = get(SITE, delay=1.0)
    (dest / "index.html").write_bytes(index)
    found = chapters(index.decode("utf-8", errors="replace"))
    pages = [page_id for _, _, ids in found for page_id, _ in ids]
    print(f"Kentucky: {len(found)} chapters, {len(pages)} chapter pages, first {found[:2]}")

    def chapter_page(page_id):
        target = dest / f"chapter-{page_id}.html"
        if not target.exists():
            try:
                target.write_bytes(get(f"{SITE}chapter.aspx?id={page_id}", delay=1.0))
            except Exception as error:
                print(f"chapter page {page_id}: {error}")
                return []
        links = page_links(target.read_text(encoding="utf-8", errors="replace"))
        # A repealed number's PDF holds only the old catchline and history, so it is not downloaded.
        return [s for s, label in links if s and not GONE.match(LABEL.sub(r"\2", label))]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        statutes = list(dict.fromkeys(s for ids in pool.map(chapter_page, pages) for s in ids))
        print(f"Kentucky: {len(statutes)} section PDFs to get")
        list(pool.map(lambda s: fetch_statute(dest, s, tool), statutes))


def body_lines(raw):
    """The text of a section from its pdftotext -layout output, without the heading and the notes after it."""
    lines = [line.rstrip() for line in raw.replace("\f", "\n").splitlines()]
    lines = [line for line in lines if line.strip()]
    if not lines:
        return "", []
    first = PDF_SID.match(lines[0].strip())
    sid = first.group(1) if first else ""
    heading = first.group(2) if first else lines[0].strip()
    i = 1
    # A long catchline goes on over indented lines until it ends with a period.
    while i < len(lines) and i <= 4 and not heading.rstrip().endswith(".") and lines[i].startswith(" "):
        heading += " " + lines[i].strip()
        i += 1
    body = []
    for line in lines[i:]:
        if NOTES.match(line.strip()):
            break
        body.append(line)
    width = max((len(line) for line in body), default=0)
    paragraphs, previous = [], ""
    for line in body:
        stripped = re.sub(r"\s+", " ", line.strip())
        # Some PDFs draw a bold line twice.
        if paragraphs and stripped == re.sub(r"\s+", " ", previous.strip()) and len(stripped) > 30:
            continue
        # A wrapped line can start with a cross-reference ("(1) of this section"), so a marker opens an item only at the left edge or after a finished clause.
        item = ITEM.match(stripped) and (re.match(r"^\(\w+\)\s{2,}", line) or ENDS_CLAUSE.search(previous.rstrip()))
        # In a section without numbered items, a short line ending a sentence closes a paragraph.
        ends_short = re.search(r"[.:;][\"'”’)]*$", previous.rstrip()) and len(previous.rstrip()) < width * 0.75
        if not paragraphs or item or ends_short:
            paragraphs.append(stripped)
        elif re.search(r"[A-Za-z]-$", paragraphs[-1]) and not paragraphs[-1].endswith("--"):
            paragraphs[-1] += stripped
        else:
            paragraphs[-1] += " " + stripped
        previous = line
    return sid, paragraphs


def build(source, out):
    source = Path(source)
    corpus = Corpus(out, "us-ky", "Kentucky law", SOURCE)
    found = chapters((source / "index.html").read_text(encoding="utf-8", errors="replace"))
    for number, name, page_ids in sorted(found, key=lambda c: natural(c[0])):
        items, seen = [], set()
        for page_id, subchapter in page_ids:
            path = source / f"chapter-{page_id}.html"
            if not path.exists():
                continue
            if subchapter:
                items.append((1, subchapter))
            for statute, label in page_links(path.read_text(encoding="utf-8", errors="replace")):
                if statute is None:
                    items.append((2, label))
                    continue
                txt = source / "s" / f"{statute}.txt"
                if statute in seen or not txt.exists():
                    continue
                seen.add(statute)
                match = LABEL.match(label)
                pdf_sid, lines = body_lines(txt.read_text(encoding="utf-8", errors="replace"))
                heading = (match.group(2) if match else label).strip().rstrip(".")
                if not lines or GONE.match(heading):
                    continue
                if pdf_sid:
                    sid = pdf_sid
                elif match:
                    sid = match.group(1) if "." in match.group(1) else f"{number}.{match.group(1)}"
                else:
                    sid = statute
                items.append(Section(sid, heading, lines, f"Ky. Rev. Stat. § {sid}", f"{SITE}statute.aspx?id={statute}"))
        items = prune(items)
        if not items:
            continue
        doc_title = f"Kentucky Revised Statutes Chapter {number}" + (f". {title_case(name)}" if name else "")
        meta = {"title": doc_title, "chapter": number, "source": f"{SITE}chapter.aspx?id={page_ids[0][0]}"}
        corpus.add(f"ch-{number}", doc_title, meta, items, label=f"Chapter {number}", extent="Kentucky")
    return corpus.finish({"attribution": "Kentucky Revised Statutes, from the Kentucky Legislative Research Commission (apps.legislature.ky.gov)."})


def prune(items):
    """Turns (level, name) headings into groups, dropping a heading with no section before the next heading of its level or above."""
    out = []
    for index, item in enumerate(items):
        if isinstance(item, Section):
            out.append(item)
            continue
        level, name = item
        for later in items[index + 1:]:
            if isinstance(later, Section):
                out.append(Group(name))
                break
            if later[0] <= level:
                break
    return out if any(isinstance(i, Section) for i in out) else []


SAMPLES = [
    ("Ky. Rev. Stat. § 5.100", "thirty-eight (38) senatorial districts"),
    ("Ky. Rev. Stat. § 45A.695", "no one shall begin work on a personal service contract"),
]
# Vaquill counted 20,894 Kentucky sections and estimates 21,000-24,000; 14,500 is about 70% of the lower count.
MIN_SECTIONS = 14500
