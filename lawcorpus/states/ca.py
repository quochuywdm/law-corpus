"""California codes from the Legislature's public database dump (downloads.leginfo.legislature.ca.gov, pubinfo_<year>.zip).

The state "retains no copyright" in it (Gov. Code § 10248.5). Tables are tab-separated with every field in backquotes; each law section's text is a .lob file of XML.
LAW_TOC_TBL names the nodes of each code (divisions, parts, chapters, articles), LAW_TOC_SECTIONS_TBL places sections in those nodes in order, and LAW_SECTION_TBL points at each section's text.
One file is written per node that holds sections, so a chapter's or article's sections stay together.
"""
import re
import zipfile
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text

DOWNLOADS = "https://downloads.leginfo.legislature.ca.gov/"
SOURCE = "https://downloads.leginfo.legislature.ca.gov (California Legislative Information public database)"
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)


def fetch(dest):
    """Downloads the newest yearly dump (it holds every code as of its last weekly rebuild)."""
    listing = get(DOWNLOADS, delay=0).decode("utf-8", errors="replace")
    years = sorted(set(re.findall(r"pubinfo_(\d{4})\.zip", listing)))
    Path(dest).mkdir(parents=True, exist_ok=True)
    get(f"{DOWNLOADS}pubinfo_{years[-1]}.zip", Path(dest) / "pubinfo.zip", delay=0)


def rows(data):
    """Records of a pubinfo .dat file: fields in backquotes, tab between fields, newline between records."""
    record, field, inside = [], [], False
    for char in data:
        if char == "`":
            inside = not inside
        elif inside:
            field.append(char)
        elif char == "\t":
            record.append("".join(field))
            field = []
        elif char == "\n":
            record.append("".join(field))
            field = []
            if any(record):
                yield record
            record = []
        elif char != "\r":
            field.append(char)
    if field or record:
        record.append("".join(field))
        yield record


def member(z, suffix):
    for name in z.namelist():
        if name.upper().endswith(suffix.upper()):
            return name
    raise SystemExit(f"{suffix} not in the dump")


def read_table(z, name):
    return list(rows(z.read(member(z, name)).decode("utf-8", errors="replace")))


def section_lines(xml):
    # An EnSpace span sits between "(a)" and the words; without a space they would run together.
    xml = re.sub(r'<span class="EnSpace"\s*/>', " ", xml)
    lines = [text(p) for p in PARAGRAPH.findall(xml)]
    return [line for line in lines if line] or ([text(xml)] if text(xml) else [])


def build(source, out):
    corpus = Corpus(out, "us-ca", "California law", SOURCE)
    with zipfile.ZipFile(Path(source) / "pubinfo.zip") as z:
        # "Business and Professions Code - BPC" → "Business and Professions Code".
        names = {r[0]: re.sub(r"\s*-\s*[A-Z]+$", "", r[1]).lstrip("* ").strip() for r in read_table(z, "CODES_TBL.dat") if len(r) >= 2}
        headings = {}
        for r in read_table(z, "LAW_TOC_TBL.dat"):
            if len(r) >= 14 and r[7] == "Y":
                # "CHAPTER 4. California Condor [3850. - 3858.]": the section range is dropped.
                headings[(r[0], r[13])] = re.sub(r"\s*\[[^\]]*\]\s*$", "", text(r[6]))
        # section → (node, order); only active sections are listed in the dump's current tables.
        placed = {}
        for r in read_table(z, "LAW_TOC_SECTIONS_TBL.dat"):
            if len(r) >= 5:
                order = int(r[4]) if r[4].isdigit() else 0
                placed[(r[1], r[3])] = (r[2], order)
        sections = {}
        for r in read_table(z, "LAW_SECTION_TBL.dat"):
            if len(r) >= 16 and r[15] == "Y":
                sections[(r[1], r[2])] = r[14]
        nodes = {}
        for (code, number), lob in sections.items():
            node, order = placed.get((code, number), ("", 0))
            nodes.setdefault((code, node), []).append((order, number, lob))
        lob_names = {Path(n).name: n for n in z.namelist() if n.lower().endswith(".lob")}
        for (code, node), members in sorted(nodes.items()):
            name = names.get(code, code)
            items = []
            for _, number, lob in sorted(members, key=lambda m: (m[0], [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", m[1])])):
                path = lob_names.get(Path(lob).name)
                if not path:
                    continue
                body = section_lines(z.read(path).decode("utf-8", errors="replace"))
                sid = number.rstrip(".")
                url = f"https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode={code}&sectionNum={sid}"
                cite = f"{name} § {sid}" if name.startswith("California") else f"Cal. {name} § {sid}"
                items.append(Section(sid, "", body, cite, url))
            if not items:
                continue
            path_heads = [headings.get((code, ".".join(node.split(".")[:i + 1])), "") for i in range(len(node.split("."))) if node]
            trail = " > ".join(h for h in path_heads if h)
            doc_title = (name if name.startswith("California") else f"California {name}") + (f": {trail}" if trail else "")
            stem = f"{code.lower()}/{node.replace('.', '-') or 'other'}"
            meta = {"title": doc_title, "code": code, "node": node, "source": f"https://leginfo.legislature.ca.gov/faces/codes.xhtml"}
            corpus.add(stem, doc_title, meta, items, label=f"{code} {node}", extent="California")
    return corpus.finish({"attribution": "California codes, from California Legislative Information (the state retains no copyright, Gov. Code § 10248.5)."})


SAMPLES = [
    ("Cal. Government Code § 12940", "unlawful employment practice"),
    ("Cal. Civil Code § 1950.5", "security"),
    ("Cal. Family Code § 2310", "irreconcilable differences"),
]
MIN_SECTIONS = 100000
