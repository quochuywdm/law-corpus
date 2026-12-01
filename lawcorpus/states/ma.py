"""Massachusetts General Laws from the General Court's official REST API (malegislature.gov/api), which answers only US machines.

/api/Chapters lists the 701 chapters; /api/Chapters/151B gives the name, IsRepealed and the section list; /api/Chapters/151B/Sections/4/ gives the text, paragraphs split by blank lines.
The API does not say which Title holds a chapter, so the page links (/Laws/GeneralLaws/PartI/TitleXXI/Chapter151B/Section4) come from each Part page and its GetChaptersForTitle lists, as Vaquill-AI/open-us-law (Apache-2.0) describes.
"""
import json
import re
import urllib.parse
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, title_case

SITE = "https://malegislature.gov"
API = SITE + "/api"
SOURCE = "https://malegislature.gov/Laws/GeneralLaws (Massachusetts General Laws, the General Court)"
PARTS = ["I", "II", "III", "IV", "V"]
ACCORDION = re.compile(r"accordionAjaxLoad\(\s*'?(\d+)'?\s*,\s*'?(\d+)'?\s*,\s*'([^']+)'\s*\)")
CHAPTER_LINK = re.compile(r'href="/Laws/GeneralLaws/(Part[IVX]+)/(Title[0-9A-Za-z]+)/Chapter([0-9A-Za-z~]+)"')
# Renamed from titles.json when half chapters (Chapter159A1~2) joined the list, so a list cached before that is read again.
TITLES = "titles2.json"
LEAD = re.compile(r"^Section\s+[0-9A-Za-z.\-]+(?:\s?\d/\d|[½¼¾])?\.\s*")


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def get_json(url):
    return json.loads(get(url, delay=1).decode("utf-8"))


def url_code(code):
    """The site writes the slash of a half section as "~" (13B1/2 → Section13B1~2); a quoted slash gets a 404."""
    return urllib.parse.quote(code.replace("/", "~"), safe="~")


def file_name(code):
    return code.replace("/", "~") + ".json"


def folder_name(code):
    return code.replace("/", "~")


def doc_name(code):
    """The law file uses "_" (ch-159A1_2.md): Claude Code will not Read ch-159A1~2.md, which looks like a Windows short name."""
    return code.replace("/", "_")


def title_map(dest):
    """Chapter → "PartI/TitleXXI", for the links to the official pages; a chapter missing here links to its Part."""
    target = dest / TITLES
    if target.exists():
        return json.loads(target.read_text())
    found = {}
    for part in PARTS:
        try:
            page = get(f"{SITE}/Laws/GeneralLaws/Part{part}", delay=1).decode("utf-8", errors="replace")
        except Exception as error:
            print(f"Part {part}: {error}")
            continue
        for part_id, title_id, code in dict.fromkeys(ACCORDION.findall(page)):
            try:
                listing = get(f"{SITE}/Laws/GeneralLaws/GetChaptersForTitle?partId={part_id}&titleId={title_id}&code={code}", delay=1).decode("utf-8", errors="replace")
            except Exception as error:
                print(f"Part {part} title {code}: {error}")
                continue
            for part_name, title_name, chapter in CHAPTER_LINK.findall(listing):
                found[chapter.replace("~", "/")] = f"{part_name}/{title_name}"
    print(f"Massachusetts: {len(found)} chapters placed in a Title")
    target.write_text(json.dumps(found))
    return found


def fetch(dest, workers=3):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    (dest / "chapters").mkdir(parents=True, exist_ok=True)
    chapters = [c["Code"] for c in get_json(f"{API}/Chapters")]
    print(f"Massachusetts: {len(chapters)} chapters, first {chapters[:5]}")
    if len(chapters) < 600:
        raise SystemExit(f"only {len(chapters)} chapters from {API}/Chapters")
    title_map(dest)

    def one_chapter(code):
        folder = dest / "chapters" / folder_name(code)
        info_file = folder / "chapter.json"
        try:
            if not info_file.exists():
                info = get_json(f"{API}/Chapters/{url_code(code)}")
                folder.mkdir(parents=True, exist_ok=True)
                info_file.write_text(json.dumps(info))
            info = json.loads(info_file.read_text())
            if info.get("IsRepealed"):
                return
        except Exception as error:
            print(f"chapter {code}: {error}")
            return
        # Some codes are groups like "6, 6A" or "35A to 35C"; they are quoted in the URL, and one failing section never stops the rest of the chapter.
        for section in info.get("Sections") or []:
            target = folder / file_name(section["Code"])
            if target.exists():
                continue
            try:
                target.write_text(json.dumps(get_json(f"{API}/Chapters/{url_code(code)}/Sections/{url_code(section['Code'])}/")))
            except Exception as error:
                print(f"chapter {code} section {section['Code']}: {error}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one_chapter, chapters))


def paragraphs(raw):
    lines = [" ".join(part.split()) for part in re.split(r"\r?\n\s*\r?\n", raw or "")]
    lines = [line for line in lines if line]
    if lines:
        lines[0] = LEAD.sub("", lines[0])
    return [line for line in lines if line]


def build(source, out):
    corpus = Corpus(out, "us-ma", "Massachusetts law", SOURCE)
    source = Path(source)
    places = json.loads((source / TITLES).read_text()) if (source / TITLES).exists() else {}
    for folder in sorted((source / "chapters").iterdir(), key=lambda p: natural(p.name)):
        info_file = folder / "chapter.json"
        if not info_file.exists():
            continue
        info = json.loads(info_file.read_text())
        if info.get("IsRepealed"):
            continue
        code = info["Code"]
        part = (info.get("Part") or {}).get("Code", "")
        base = f"{SITE}/Laws/GeneralLaws/{places[code]}/Chapter{url_code(code)}" if code in places else f"{SITE}/Laws/GeneralLaws/Part{part}"
        items = []
        for entry in info.get("Sections") or []:
            file = folder / file_name(entry["Code"])
            if not file.exists():
                continue
            section = json.loads(file.read_text())
            if section.get("IsRepealed"):
                continue
            lines = paragraphs(section.get("Text"))
            if not lines:
                continue
            sid = section["Code"]
            url = f"{base}/Section{url_code(sid)}" if code in places else base
            items.append(Section(sid, (section.get("Name") or "").strip().rstrip("."), lines, f"Mass. Gen. Laws ch. {code}, § {sid}", url))
        if not items:
            continue
        name = (info.get("Name") or "").strip()
        doc_title = f"Massachusetts General Laws Chapter {code}" + (f" ({title_case(name)})" if name else "")
        meta = {"title": doc_title, "chapter": code, "general_laws_part": part, "source": base}
        corpus.add(f"ch-{doc_name(code)}", doc_title, meta, items, label=f"Chapter {code}", extent="Massachusetts")
    return corpus.finish({"attribution": "Massachusetts General Laws, from the General Court of the Commonwealth of Massachusetts (malegislature.gov)."})


SAMPLES = [
    ("Mass. Gen. Laws ch. 151B, § 4", "It shall be an unlawful practice"),
    ("Mass. Gen. Laws ch. 186, § 15B", "security deposit"),
]
MIN_SECTIONS = 16000
