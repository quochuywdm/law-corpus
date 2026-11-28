"""Texas statutes from the Texas Legislature's statute downloads (one zip of HTML chapters per code).

Vernon's Civil Statutes (CV) are a West compilation and the Constitution (CN) is cited another way, so both are left out.
Each section starts with a paragraph like "Sec. 22.01.  ASSAULT.  (a) ..."; the amendment history after it is left out.
"""
import re
import zipfile
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import HISTORY, get, text, title_case

ZIPS = "https://tcss.legis.texas.gov/resources/Zips/{code}.htm.zip"
CODES = ["AG", "AL", "BC", "BO", "CP", "CR", "ED", "EL", "ES", "FA", "FI", "GV", "HS", "HR", "IN", "LA", "LG", "NR", "OC", "PW", "PE", "PR", "SD", "TX", "TN", "UT", "WA"]
SOURCE = "https://statutes.capitol.texas.gov (Texas Legislative Council statute downloads)"
PARAGRAPH = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.DOTALL | re.IGNORECASE)
# The section number and heading are a bold link, "Sec. 22.01.  ASSAULT."; the paragraph goes on with the first words of the law.
SECTION_LINK = re.compile(r"<a\b[^>]*>\s*Sec\.\s+([0-9A-Z][0-9A-Za-z.\-]*?)\.\s+(.*?)</a>(.*)$", re.DOTALL | re.IGNORECASE)
CHAPTER_FILE = re.compile(r"^[a-z]+\.([0-9a-z]+)\.htm$")


def fetch(dest):
    dest = Path(dest)
    for code in CODES:
        archive = dest / f"{code}.htm.zip"
        get(ZIPS.format(code=code), archive, delay=2)
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest / code)
        archive.unlink()


def chapter_items(page, code, code_name, chapter):
    items = []
    section = None
    for attrs, inner in PARAGRAPH.findall(page):
        line = text(inner)
        if not line:
            continue
        if "center" in attrs:
            if section is not None:
                items.append(section)
                section = None
            if line.upper() != code_name.upper():
                items.append(Group(title_case(line)))
            continue
        link = SECTION_LINK.search(inner)
        if link and line.startswith("Sec."):
            if section is not None:
                items.append(section)
            sid = link.group(1)
            heading = title_case(text(link.group(2)).rstrip(". "))
            first = text(link.group(3))
            url = f"https://statutes.capitol.texas.gov/Docs/{code}/htm/{code}.{chapter.upper()}.htm#{sid}"
            section = Section(sid, heading, [first] if first else [], f"Tex. {code_name} § {sid}", url)
            continue
        if section is None or HISTORY.match(line):
            continue
        section.body.append(line)
    if section is not None:
        items.append(section)
    return items


def build(source, out):
    corpus = Corpus(out, "us-tx", "Texas law", SOURCE)
    for code in CODES:
        folder = Path(source) / code
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.htm"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)]):
            match = CHAPTER_FILE.match(path.name.lower())
            if not match:
                continue
            page = path.read_text(encoding="utf-8", errors="replace")
            title_match = re.search(r"<title>(.*?)</title>", page, re.DOTALL | re.IGNORECASE)
            page_title = text(title_match.group(1)) if title_match else ""
            code_name = title_case(page_title.split("CHAPTER")[0].strip()) if "CHAPTER" in page_title else code
            chapter = match.group(1)
            items = chapter_items(page, code, code_name, chapter)
            if not any(isinstance(i, Section) for i in items):
                continue
            chapter_title = title_case(page_title.split("CHAPTER", 1)[1].strip()) if "CHAPTER" in page_title else chapter
            doc_title = f"{code_name}, Chapter {chapter_title}"
            meta = {"title": doc_title, "code": code_name, "chapter": chapter.upper(), "source": f"https://statutes.capitol.texas.gov/Docs/{code}/htm/{code}.{chapter.upper()}.htm"}
            corpus.add(f"{code.lower()}/{chapter}", doc_title, meta, items, label=f"{code}.{chapter.upper()}", extent="Texas")
    return corpus.finish({"attribution": "Texas statutes, from the Texas Legislature Online statute downloads."})


SAMPLES = [
    ("Tex. Penal Code § 22.01", "bodily injury"),
    ("Tex. Family Code § 6.001", "insupportable"),
    ("Tex. Property Code § 92.103", "security deposit"),
]
MIN_SECTIONS = 30000
