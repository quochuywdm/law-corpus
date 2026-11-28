"""Vietnam's Bộ pháp điển (the official codification of current legal norms, Bộ Tư pháp), as vn-phapdien.

phapdien.moj.gov.vn's robots.txt shuts out every crawler, so the code is not fetched by a program: a person downloads it with the site's "Tải Bộ pháp điển" button and the zip is committed under sources/vn-phapdien/.
The zip holds jsonData.js (43 topics, about 210 headings) and one HTML page per heading (demuc/<id>.html), where each article has its pháp điển number, a note naming the law article it comes from, and its text.
"""
import json
import re
import shutil
import time
import zipfile
from pathlib import Path

from .fmt import Corpus, Group, Section
from .states.common import text

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources/vn-phapdien"
SOURCE = "https://phapdien.moj.gov.vn (Bộ pháp điển, Bộ Tư pháp)"
TOKEN = re.compile(r'<h2 class="(division|article)-title">(.*?)</h2>', re.DOTALL)
NOTE = re.compile(r'<p class="structure-note">(.*?)</p>', re.DOTALL)
LINK = re.compile(r'href="([^"]+)"')
CONTENT = re.compile(r'<div class="structure-content">(.*?)</div>\s*(?=<p class="structure-instruction"|</section>|<section)', re.DOTALL)
PIECE = re.compile(r"<tr\b.*?</tr>|<p\b[^>]*>.*?</p>|<li\b[^>]*>.*?</li>", re.DOTALL | re.IGNORECASE)
CELL = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
# Some articles have no name in the code itself ("Điều 1.4.LQ.1.").
ARTICLE = re.compile(r"^Điều\s+(\S+?)\.(?:\s+(.*))?$")
# "Điều 1 Luật số 32/2004/QH11 An ninh Quốc gia ngày …" → "Điều 1 Luật số 32/2004/QH11".
SHORT_SOURCE = re.compile(r"^(.*?\bsố\s+[0-9A-Za-zĐđ/.\-]+)")
# The first note of each law spells its name: "… Bộ luật số 91/2015/QH13 Dân sự ngày 24/11/2015 …".
NAMED = re.compile(r"\b(Hiến pháp|Bộ luật|Luật|Pháp lệnh)\s+số\s+([0-9A-Za-zĐđ/.\-]+)\s+(.+?)\s+ngày\s")


def fetch(dest):
    """Copies the newest committed zip; there is nothing to download."""
    zips = sorted(SOURCES.glob("BoPhapDien_*.zip"), key=lambda p: (p.stem[-4:], p.stem[-6:-4], p.stem[-8:-6]))
    if not zips:
        raise SystemExit(f"no BoPhapDien_*.zip in {SOURCES}: download it with the \"Tải Bộ pháp điển\" button on phapdien.moj.gov.vn and commit it there")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(zips[-1], dest / "BoPhapDien.zip")
    (dest / "version").write_text(zips[-1].stem.split("_")[-1])


def headings(tree):
    """id → (code such as "9.3", heading name, topic name) for every heading (đề mục) in jsonData.js."""
    found = {}
    for topic in tree:
        for heading in topic.get("children", []):
            found[heading["id"]] = (heading.get("codePd", ""), heading.get("label", ""), topic.get("label", ""))
    return found


def content_lines(fragment):
    lines = []
    for piece in PIECE.findall(fragment):
        if piece[:3].lower() == "<tr":
            cells = [text(cell) for cell in CELL.findall(piece)]
            if any(cells):
                lines.append(" | ".join(cells))
        else:
            line = text(piece)
            if line:
                lines.append(line)
    return lines or ([text(fragment)] if text(fragment) else [])


def law_names(pages):
    """Law number → name ("91/2015/QH13" → "Dân sự"), from the notes that spell it; only codes, laws and ordinances, whose names are short."""
    names = {}
    for page in pages:
        for note in NOTE.findall(page):
            match = NAMED.search(text(note))
            if match and len(match.group(3)) <= 80:
                # Some notes repeat the kind in the name ("Bộ luật số 45/2019/QH14 Bộ Luật lao động"), so it is taken off and the rest starts with a capital.
                name = re.sub(r"^(Hiến pháp|Bộ luật|Luật|Pháp lệnh)\s+", "", match.group(3), flags=re.IGNORECASE)
                names.setdefault(match.group(2), name[:1].upper() + name[1:])
    return names


def cite_for(short, names):
    """"Điều 117 Bộ luật số 91/2015/QH13" → "Điều 117 Bộ luật Dân sự số 91/2015/QH13" when the name is known."""
    match = re.match(r"^(.*\b(?:Hiến pháp|Bộ luật|Luật|Pháp lệnh))\s+số\s+(\S+)$", short)
    if match and match.group(2) in names:
        return f"{match.group(1)} {names[match.group(2)]} số {match.group(2)}"
    return short


def heading_items(page, names=None):
    items = []
    tokens = list(TOKEN.finditer(page))
    for index, token in enumerate(tokens):
        kind, title = token.group(1), text(token.group(2).replace("<br>", " "))
        if kind == "division":
            items.append(Group(title))
            continue
        match = ARTICLE.match(title)
        if not match:
            continue
        sid, name = match.group(1), (match.group(2) or "").rstrip(".")
        end = tokens[index + 1].start() if index + 1 < len(tokens) else len(page)
        chunk = page[token.end():end]
        note = NOTE.search(chunk)
        note_text = text(note.group(1)).strip("() ") if note else ""
        link = LINK.search(note.group(1)) if note else None
        body = CONTENT.search(chunk)
        lines = content_lines(body.group(1)) if body else []
        if not lines:
            continue
        short = SHORT_SOURCE.match(note_text)
        cite = cite_for(short.group(1), names or {}) if short else f"Bộ pháp điển, Điều {sid}"
        url = link.group(1) if link else "https://phapdien.moj.gov.vn/"
        # The source note says which law article the norm comes from and when it took effect, which matters for the answer.
        body_lines = ([f"Nguồn: {note_text}"] if note_text else []) + lines
        items.append(Section(sid, name, body_lines, cite, url))
    while items and isinstance(items[-1], Group):
        items.pop()
    return items


def build(source, out):
    corpus = Corpus(out, "vn-phapdien", "Bộ pháp điển (Việt Nam)", SOURCE)
    version = (Path(source) / "version").read_text().strip() if (Path(source) / "version").exists() else ""
    with zipfile.ZipFile(Path(source) / "BoPhapDien.zip") as z:
        data = z.read("jsonData.js").decode("utf-8")
        tree = json.loads(data[data.index("=") + 1:].strip().rstrip(";"))
        names = headings(tree)
        pages = {n: z.read(n).decode("utf-8", errors="replace") for n in z.namelist() if n.startswith("demuc/")}
        laws = law_names(pages.values())
        for heading_id, (code, name, topic) in sorted(names.items(), key=lambda item: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", item[1][0])]):
            path = f"demuc/{heading_id}.html"
            if path not in pages:
                print(f"{code} {name}: no page in the zip")
                continue
            items = heading_items(pages[path], laws)
            if not any(isinstance(item, Section) for item in items):
                continue
            doc_title = f"Bộ pháp điển, đề mục {code}: {name} ({topic})"
            meta = {"title": doc_title, "code": code, "topic": topic, "source": "https://phapdien.moj.gov.vn/", "version": version}
            corpus.add(f"de-muc-{code}", doc_title, meta, items, label=f"Đề mục {code}", extent="Việt Nam")
    return corpus.finish({"attribution": f"Bộ pháp điển, Bộ Tư pháp (phapdien.moj.gov.vn), bản tải ngày {version[:2]}/{version[2:4]}/{version[4:]}. Văn bản quy phạm pháp luật không thuộc đối tượng bảo hộ quyền tác giả (Luật Sở hữu trí tuệ, Điều 15)." if len(version) == 8 else "Bộ pháp điển, Bộ Tư pháp (phapdien.moj.gov.vn)."})


SAMPLES = [
    ("Điều 117 Bộ luật Dân sự số 91/2015/QH13", "Chủ thể tham gia giao dịch dân sự hoàn toàn tự nguyện"),
    ("Điều 13 Bộ luật Lao động số 45/2019/QH14", "Hợp đồng lao động là sự thỏa thuận giữa người lao động và người sử dụng lao động"),
]
MIN_SECTIONS = 54000
