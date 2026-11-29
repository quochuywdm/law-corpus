"""Vietnamese laws in effect from vbpl.vn, the national legal documents database of the Ministry of Justice (Cơ sở dữ liệu quốc gia về văn bản pháp luật, Bộ Tư pháp).

The central sitemaps list every document page; a page carries its metadata and full text in the Next.js data, so no /api/ path is called.
Only the Constitution, codes, laws, ordinances and normative National Assembly resolutions in effect are kept, from the consolidated text (VBHN) when the page has one.
"""
import gzip
import html
import http.client
import json
import re
import time
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

from .fmt import Corpus, Group, Section, one_line

HOST = "vbpl.vn"
BASE = f"https://{HOST}"
AGENT = "law-text-fetcher/1.0"
# robots.txt sets no delay; one second between requests keeps the load light.
DELAY = 1.0
SOURCE = "https://vbpl.vn (Cơ sở dữ liệu quốc gia về văn bản pháp luật, Bộ Tư pháp)"
# vbpl.vn has no terms page; this names the operator, and normative documents are outside copyright (Luật Sở hữu trí tuệ, Điều 15).
ATTRIBUTION = "Nguồn: Cơ sở dữ liệu quốc gia về văn bản pháp luật (vbpl.vn), Bộ Tư pháp. Văn bản quy phạm pháp luật không thuộc phạm vi bảo hộ quyền tác giả (Điều 15 Luật Sở hữu trí tuệ). Not an official copy: check the text on vbpl.vn before relying on it."

KINDS = ("Hiến pháp", "Bộ luật", "Luật", "Pháp lệnh", "Nghị quyết")
# Còn hiệu lực and Hết hiệu lực một phần; not yet in effect, expired and suspended documents are left out.
IN_EFFECT = {"CHL", "HHL1P"}
# vbpl.vn marks budgets, plans, approvals, programmes and elections of the National Assembly as normative and in effect for years, so their titles leave them out.
NOT_NORMATIVE = re.compile(r"dự toán ngân sách|phân bổ ngân sách|quyết toán ngân sách|kế hoạch (phát triển kinh tế|tài chính|đầu tư công|vay|cơ cấu lại|sử dụng đất)|quy hoạch (sử dụng đất|tổng thể)|chương trình (hoạt động )?giám sát|chương trình xây dựng luật|đoàn giám sát|kết quả giám sát|giám sát (tối cao|chuyên đề)|chủ trương đầu tư|chương trình mục tiêu quốc gia|phê chuẩn|phê duyệt|\bbầu\b|miễn nhiệm|bãi nhiệm|cách chức|bổ nhiệm|tín nhiệm|chất vấn|cơ cấu tổ chức của chính phủ|phó thủ tướng|kỳ họp|nhiệm kỳ|đẩy mạnh|tăng cường|định hướng|tình hình kinh tế|vấn đề kinh tế - xã hội|công trình quan trọng quốc gia|nhà quốc hội|dự án luật|ngày bầu cử|thành lập (hội đồng|ủy ban|uỷ ban|tỉnh|thành phố|thị xã|huyện)|tổng biên chế|trái phiếu|mục tiêu tổng quát|di tích|hiệp định|công ước|điều ước|địa giới hành chính|đơn vị hành chính", re.IGNORECASE)
# The sitemap slug is made from the title, so it is enough to pick the pages worth opening.
CANDIDATE = re.compile(r"^(hien-phap-|bo-luat-|luat-|phap-lenh-|nghi-quyet-(so-)?\d+-\d{4}-qh\d+(-|$)|van-ban-hop-nhat-.*vpqh)")
LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
PUSH = re.compile(r"self\.__next_f\.push\((\[.*?\])\)</script>", re.S)
ROW = re.compile(rb"([0-9a-f]+):")
NUMBER = re.compile(r"\b\d+/\d{4}/[A-ZĐ][A-ZĐ0-9-]*\d\b")

# "Điêu" is a typo seen on the site.
ARTICLE = re.compile(r"^Đi[ềêe]u\s+(\d+[a-zđ]?)\s*(?:([.:]\s*-?|-)\s*(.*))?$", re.IGNORECASE)
# Older laws run the text on after "Điều 3.-" with no title; a long run-on is text too.
LONG_TITLE = 250
GROUP = re.compile(r"^(Phần\s+(?:thứ\s+\S+|[IVXLC]+|\d+)|Chương\s+(?:[IVXLC]+|\d+)[a-z]?|Mục\s+(?:\d+|[IVXLC]+)[a-z]?|Tiểu\s+mục\s+\d+[a-z]?)(?!\w)\s*[.:\-–]?\s*(.*)$", re.IGNORECASE)
PREAMBLE = re.compile(r"^LỜI NÓI ĐẦU$", re.IGNORECASE)
APPENDIX = re.compile(r"^PHỤ LỤC(?:\s+(?:SỐ\s+)?([IVXLC]+|\d+[a-z]?))?\b\s*[.:\-–]?\s*(.*)$", re.IGNORECASE)
# What follows the last article is not law text: the passing sentence, the signature, "Nơi nhận" and the VBHN certification and footnotes.
STOP = re.compile(r"^(?:Nơi nhận\s*:|XÁC THỰC VĂN BẢN HỢP NHẤT|(?:Hiến pháp|Bộ luật|Luật|Pháp lệnh|Nghị quyết) này (?:đã )?được .{0,300}?thông qua|TM\.|T/M\b|KT\.|CHỦ TỊCH QUỐC HỘI|CHỦ TỊCH NƯỚC|(?:PHÓ )?CHỦ TỊCH$|CHỦ NHIỆM$|.{0,80}\(Đã ký\)|Hà Nội, ngày \d|(?:ỦY|UỶ) BAN THƯỜNG VỤ QUỐC HỘI$|VĂN PHÒNG QUỐC HỘI|\[\d+\]\s)")
SEPARATOR = re.compile(r"^[\s\-_—–=*.·…]*$")
TRAILING_RULE = re.compile(r"\s*[—–\-_]{4,}\s*$")
FOOTNOTE_MARK = re.compile(r"^\s*\[\d{1,3}\]\s*$")
FOOTNOTE_IN_TEXT = re.compile(r"\[\d{1,3}\]")
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
GROUP_CLASSES = ("prov-part", "prov-chapter", "prov-section", "prov-subsection")
BODY_CLASSES = ("prov-content", "prov-clause", "prov-item")
SKIP_TAGS = {"script", "style", "head", "title", "noscript"}
VOID_TAGS = {"br", "img", "hr", "meta", "col", "input", "link", "wbr", "area", "base", "source"}
BLOCK_TAGS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "ol", "ul", "section", "article", "main", "body", "blockquote", "center", "dd", "dt", "dl"}


def nfc(text):
    return unicodedata.normalize("NFC", text or "")


class Gone(OSError):
    """A page the site says is not there; asking again will not help."""


class Session:
    """One kept-open HTTPS connection to vbpl.vn, asking for gzip so a large law is a small download."""

    def __init__(self):
        self.conn = None

    def get(self, path):
        for _ in range(3):
            if self.conn is None:
                self.conn = http.client.HTTPSConnection(HOST, timeout=120)
            try:
                self.conn.request("GET", path, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
                response = self.conn.getresponse()
                data = response.read()
            except Exception:
                self.conn.close()
                self.conn = None
                raise
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader("Location") or ""
                if not location.startswith(("/", BASE)):
                    raise OSError(f"redirect away from {HOST}: {location}")
                path = location[len(BASE):] if location.startswith(BASE) else location
                continue
            if response.status in (404, 410):
                raise Gone(f"HTTP {response.status}")
            if response.status != 200:
                raise OSError(f"HTTP {response.status}")
            if (response.getheader("Content-Encoding") or "").lower() == "gzip":
                data = gzip.decompress(data)
            return data
        raise OSError("too many redirects")


def download(session, path, tries=3):
    last = None
    for attempt in range(tries):
        try:
            data = session.get(path)
            time.sleep(DELAY)
            return data
        except Gone:
            time.sleep(DELAY)
            raise
        except Exception as error:
            last = error
            time.sleep(DELAY + 5 * (attempt + 1))
    raise last


def save(target, text):
    """Writes through a temporary name, so a cut-off run never leaves half a file that looks finished."""
    temp = target.with_name(target.name + ".part")
    temp.write_text(text, encoding="utf-8")
    temp.replace(target)


def central_parts(index):
    """The sitemap parts listed under the index's "Trung ương" comment; all parts when the comments are gone."""
    match = re.search(r"Trung ương\s*-->(.*?)(<!--|$)", index, re.S)
    return LOC.findall(match.group(1) if match else index)


def text_chunks(data):
    """The "T" rows of a React payload by id; a T row has no line end, so the rows are read one after another."""
    texts, pos = {}, 0
    while pos < len(data):
        match = ROW.match(data, pos)
        if match and data[match.end():match.end() + 1] == b"T":
            comma = data.find(b",", match.end())
            # The length of a text row counts UTF-8 bytes, not characters.
            size = int(data[match.end() + 1:comma], 16)
            texts[match.group(1).decode()] = data[comma + 1:comma + 1 + size].decode("utf-8", "replace")
            pos = comma + 1 + size
            continue
        end = data.find(b"\n", pos)
        pos = len(data) if end < 0 else end + 1
    return texts


def page_data(raw):
    """initialDoc from a document page, with its full text put back in place of the "$xx" reference to its text row."""
    parts = []
    for match in PUSH.finditer(raw):
        item = json.loads(match.group(1))
        if len(item) > 1 and isinstance(item[1], str):
            parts.append(item[1])
    data = "".join(parts).encode("utf-8")
    texts = text_chunks(data)
    found = re.search(rb'"initialDoc":\s*', data)
    if not found:
        return None
    doc, _ = json.JSONDecoder().raw_decode(data[found.end():].decode("utf-8", "replace"))
    if not isinstance(doc, dict):
        return None
    content = (doc.get("documentContent") or {}).get("content")
    if isinstance(content, str) and re.fullmatch(r"\$[0-9a-f]+", content):
        if content[1:] not in texts:
            raise ValueError(f"text row {content} not in the page")
        doc["documentContent"]["content"] = texts[content[1:]]
    return doc


def kind(doc):
    return ((doc.get("docType") or {}).get("name") or "").strip()


def status(doc):
    return ((doc.get("effStatus") or {}).get("code") or "").strip()


def is_vbhn(doc):
    """A consolidated text; the sitemap filter already keeps only those of the Office of the National Assembly, whose issuer is often given as Quốc hội."""
    return (doc.get("docType") or {}).get("code") == "VBHN" or bool(doc.get("isConsolidatedDocument"))


def in_scope(doc):
    """A Constitution, code, law, ordinance or National Assembly resolution that vbpl.vn marks as in effect."""
    name = kind(doc)
    if name not in KINDS or status(doc) not in IN_EFFECT:
        return False
    if name == "Nghị quyết":
        agencies = {i.get("agencyCode") for i in doc.get("documentIssues") or []}
        return doc.get("docGroup") == "VBQPPL" and ("QH" in agencies or doc.get("agencyName") == "Quốc hội")
    return True


def normative(doc):
    """Laws always are; a resolution is when its title is not one of the plans, budgets or appointments vbpl.vn also files as normative."""
    return kind(doc) != "Nghị quyết" or not NOT_NORMATIVE.search(nfc(doc.get("title") or ""))


def fetch(dest):
    """Downloads the central sitemaps and every candidate document page into dest, skipping what is there; a failed page is printed and skipped."""
    dest = Path(dest)
    (dest / "sitemap").mkdir(parents=True, exist_ok=True)
    (dest / "docs").mkdir(parents=True, exist_ok=True)
    session = Session()
    index_file = dest / "sitemap.xml"
    if not index_file.exists():
        save(index_file, download(session, "/sitemap.xml").decode("utf-8"))
    urls = []
    for part in central_parts(index_file.read_text(encoding="utf-8")):
        target = dest / "sitemap" / part.rsplit("/", 1)[-1]
        if not target.exists():
            save(target, download(session, part[len(BASE):] if part.startswith(BASE) else part).decode("utf-8"))
        urls += LOC.findall(target.read_text(encoding="utf-8"))
    pages = {}
    for url in urls:
        slug = url.rsplit("/", 1)[-1]
        # Ids starting with "vbpqta_" are old English translations, which answer 404.
        if url.startswith(f"{BASE}/van-ban/chi-tiet/") and CANDIDATE.match(slug) and "--" in slug and not slug.rsplit("--", 1)[1].startswith("vbpqta"):
            pages[slug.rsplit("--", 1)[1]] = url
    print(f"{len(urls)} central pages in the sitemaps, {len(pages)} candidates", flush=True)
    started, fetched, failed = time.time(), 0, []
    todo = sorted(pages.items())
    # The site sometimes answers a page with no document for a while, so pages that failed get one more try at the end.
    for attempt in range(2):
        failed = []
        for number, (doc_id, url) in enumerate(todo, 1):
            target = dest / "docs" / f"{re.sub(r'[^A-Za-z0-9_-]', '_', doc_id)}.json"
            if target.exists():
                continue
            try:
                doc = page_data(download(session, url[len(BASE):]).decode("utf-8", "replace"))
                if doc is None:
                    raise OSError("no document data in the page")
                # Only the text of documents that may be built is kept, so the folder stays small.
                if not (in_scope(doc) or is_vbhn(doc)):
                    doc["documentContent"] = None
                save(target, json.dumps({"url": url, "doc": doc}, ensure_ascii=False))
                fetched += 1
            except Gone as error:
                print(f"{url}: {error}", flush=True)
            except Exception as error:
                failed.append((doc_id, url))
                if attempt:
                    print(f"{url}: {error}", flush=True)
            if number % 100 == 0:
                print(f"{number}/{len(todo)} pages, {fetched} fetched, {len(failed)} failed, {time.time() - started:.0f} s", flush=True)
        todo = failed
    print(f"done: {len(pages)} pages, {fetched} fetched, {len(failed)} failed, {time.time() - started:.0f} s", flush=True)


class Blocks(HTMLParser):
    """Turns a document's HTML into (text, class, id) blocks in order: one per paragraph or list item, one per table row with cells joined by " | "."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.stack = []
        self.buffer = []
        self.skip = 0
        self.captures = []
        self.tables = 0
        self.row = None
        self.cell = None

    def owner(self):
        for tag, attrs, _ in reversed(self.stack):
            if tag in BLOCK_TAGS:
                return attrs.get("class") or "", attrs.get("id") or ""
        return "", ""

    def flush(self):
        text = "".join(self.buffer)
        self.buffer = []
        if text.strip():
            cls, pid = self.owner()
            self.blocks.append((text, cls, pid))

    def target(self):
        if self.captures:
            return self.captures[-1]
        if self.cell is not None:
            return self.cell
        return self.buffer

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or "" for k, v in attrs}
        cls = attrs.get("class") or ""
        style = (attrs.get("style") or "").replace(" ", "").lower()
        if tag in VOID_TAGS:
            if tag == "br" and not self.skip:
                self.target().append(" " if (self.cell is not None or self.captures) else "\n")
            return
        # Footnote marks and the footnote list are notes, not law text.
        skipped = tag in SKIP_TAGS or (tag == "section" and "footnotes" in cls) or "footnote-ref" in cls or "footnote-backref" in cls or (tag == "ol" and "footnotes-list" in cls)
        # Superscripts and links are held back until they close: a bare "[2]" in either is a footnote mark.
        capture = "" if skipped else "sup" if (tag == "sup" or "vertical-align:super" in style) else "link" if tag == "a" else ""
        if not self.skip and not skipped and not capture:
            if tag == "table":
                self.flush()
                self.tables += 1
            elif self.tables == 1 and tag == "tr":
                self.row = []
            elif self.tables == 1 and tag in ("td", "th"):
                self.cell = []
            elif tag in BLOCK_TAGS:
                if self.cell is not None:
                    self.cell.append(" ")
                else:
                    self.flush()
        self.stack.append((tag, attrs, (skipped, capture)))
        if skipped:
            self.skip += 1
        elif capture and not self.skip:
            self.captures.append([])

    def handle_endtag(self, tag):
        if tag in VOID_TAGS or not any(t == tag for t, _, _ in self.stack):
            return
        while self.stack:
            open_tag, attrs, (skipped, capture) = self.stack[-1]
            self.end_element(open_tag, skipped, capture)
            self.stack.pop()
            if open_tag == tag:
                break

    def end_element(self, tag, skipped, capture):
        if skipped:
            self.skip -= 1
            return
        if self.skip:
            return
        if capture:
            text = "".join(self.captures.pop())
            if FOOTNOTE_MARK.match(text):
                return
            if capture == "sup" and text.strip().isdigit():
                # A number raised after a unit is an exponent (m², cm³); any other raised number is a footnote mark.
                before = "".join(self.target())[-1:]
                if before == "m":
                    self.target().append(text.strip().translate(SUPERSCRIPT))
                return
            self.target().append(text)
            return
        if tag == "table":
            self.tables -= 1
        elif self.tables == 1 and tag in ("td", "th") and self.cell is not None:
            if self.row is not None:
                self.row.append(one_line("".join(self.cell)))
            self.cell = None
        elif self.tables == 1 and tag == "tr" and self.row is not None:
            cells = [c for c in self.row if c]
            if cells:
                self.blocks.append((" | ".join(cells), "table-row", ""))
            self.row = None
        elif tag in BLOCK_TAGS and self.cell is None:
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.target().append(data)

    def close_all(self):
        self.flush()
        return self.blocks


def blocks(content):
    parser = Blocks()
    parser.feed(nfc(content))
    parser.close()
    return [(nfc(html.unescape(text)), cls, pid) for text, cls, pid in parser.close_all()]


def clean(text):
    """One line of text without rules or footnote marks; consolidated texts also write marks as plain underlined "[2]"."""
    text = TRAILING_RULE.sub("", one_line(FOOTNOTE_IN_TEXT.sub("", text)))
    return "" if SEPARATOR.match(text) else text


def mostly_upper(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) >= 0.7 * len(letters)


def article_id(number):
    return number.lower()


def title_rows(rows, i):
    """The capitalised lines that carry on a heading ("Chương V" / "THỜI HIỆU TRUY CỨU TRÁCH NHIỆM HÌNH SỰ,"), where the text goes on, and the rest of a row only partly taken."""
    more = []
    while i < len(rows) and len(more) < 3 and rows[i][1] != "table-row":
        parts = [p for p in (clean(part) for part in rows[i][0].split("\n")) if p]
        taken = 0
        for part in parts:
            if len(part) > 300 or not mostly_upper(part) or ARTICLE.match(part) or GROUP.match(part) or APPENDIX.match(part):
                break
            taken += 1
        more += parts[:taken]
        if parts and taken == 0:
            break
        i += 1
        if taken < len(parts):
            return more, i, parts[taken:]
    return more, i, []


def follows(sid, last):
    """True when sid is the article after last: 12 after 11, or 11a after 11."""
    this, before = re.match(r"\d+", sid), re.match(r"\d+", last or "0")
    return int(this.group(0)) == int(before.group(0)) + 1 or (int(this.group(0)) == int(before.group(0)) and sid != last and sid[len(this.group(0)):] > last[len(before.group(0)):])


def parse(content, page, cite_name):
    """Groups and Sections of one document: one Section per Điều, group lines for Phần, Chương, Mục and Tiểu mục, and the Constitution's preamble."""
    items = []
    rows = blocks(content)
    section = None
    started = stopped = appendix = straight = False
    depth = 0
    last = ""
    i = 0
    while i < len(rows):
        raw, cls, pid = rows[i]
        i += 1
        lines = [clean(part) for part in raw.split("\n")]
        lines = [line for line in lines if line]
        if not lines:
            continue
        first = lines[0]
        quoted = depth > 0 or straight or first.startswith(("“", '"', "‘"))
        # Quotes open and close quoted provisions in amending laws; a Điều inside them is not an article of this document.
        depth = max(0, depth + raw.count("“") - raw.count("”"))
        straight = straight != (raw.count('"') % 2 == 1)
        # Appendices (Phụ lục) come after the signature, or right after the last article in a consolidated text; each one is a block of its own.
        match = APPENDIX.match(first) if started else None
        # "Phụ lục này được thay thế …" is a sentence, not a heading.
        heading = match and (not match.group(2) or mostly_upper(match.group(2)) or (match.group(1) and match.group(2)[0].isupper()))
        if heading and items and (stopped or appendix or not quoted):
            number = (match.group(1) or "").upper()
            # The title may share the heading's paragraph ("Phụ lục I" / "CÁC CHẤT MA TÚY …" / "(Ban hành kèm theo …)").
            upper = 0
            while upper < len(lines) - 1 and mostly_upper(lines[upper + 1]):
                upper += 1
            more, rest = lines[1:upper + 1], lines[upper + 1:]
            if not rest:
                after, i, rest = title_rows(rows, i)
                more += after
            title = " ".join(p for p in [match.group(2)] + more if p)
            # A bare "PHỤ LỤC" over numbered ones holds only its "(Ban hành kèm theo …)" line.
            if appendix and section is not None and not section.heading and all(line.startswith("(") for line in section.body):
                items.pop()
            section = Section(f"Phụ lục {number}".strip(), title, rest, f"Phụ lục {number} {cite_name}".replace("  ", " "), link(page, pid))
            items.append(section)
            stopped, appendix, depth, straight = False, True, 0, False
            continue
        if stopped:
            continue
        # A footnote line ("[1] Luật …") loses its mark in clean(), so the raw text is checked too.
        if started and not any(c in cls for c in GROUP_CLASSES) and (STOP.match(first) or STOP.match(raw.strip())):
            stopped = True
            continue
        # Headings inside an appendix (Mục 1, a list's own Điều) are part of its text.
        if appendix:
            section.body += lines
            continue
        body_class = any(c in cls for c in BODY_CLASSES)
        match = ARTICLE.match(first)
        # Editors sometimes mark an article heading as text; such a heading counts when it is the next number and not quoted.
        if match and (("prov-article" in cls and not body_class) or (not quoted and (not body_class or follows(match.group(1), last)))):
            depth, straight = 0, False
            sid = article_id(match.group(1))
            title = (match.group(3) or "").strip()
            body = lines[1:]
            if title and ("-" in (match.group(2) or "") or len(title) > LONG_TITLE):
                title, body = "", [title] + body
            section = Section(sid, title, body, f"Điều {sid} {cite_name}", link(page, pid))
            items.append(section)
            last = sid
            started = True
            continue
        match = GROUP.match(first) if len(lines) <= 2 else None
        if match and not body_class and (any(c in cls for c in GROUP_CLASSES) or (not quoted and (not match.group(2) or mostly_upper(match.group(2))))):
            depth, straight = 0, False
            more, i, _ = title_rows(rows, i)
            title = " ".join(p for p in [match.group(2)] + lines[1:] + more if p)
            items.append(Group(f"{one_line(match.group(1))} {title}".strip()))
            section = None
            started = True
            continue
        if not started and PREAMBLE.match(first):
            section = Section("Lời nói đầu", "", [], f"Lời nói đầu {cite_name}", link(page, pid))
            items.append(section)
            started = True
            continue
        if section is not None:
            section.body += lines
    while items and isinstance(items[-1], Group):
        items.pop()
    # An article with nothing under its heading line was written as one sentence ("Điều 2. Luật này có hiệu lực …."), so that sentence is its text.
    for item in items:
        if isinstance(item, Section) and not item.body and re.search(r"[.;:]$", item.heading) and not item.heading.startswith("("):
            item.body, item.heading = [item.heading], ""
    return items


def whole(content, page, cite_name):
    """A resolution written as numbered points with no Điều becomes one block, from "QUYẾT NGHỊ:" to the passing sentence."""
    lines, started = [], False
    for raw, _, _ in blocks(content):
        for line in filter(None, (clean(part) for part in raw.split("\n"))):
            if not started:
                started = bool(re.match(r"(?i)^quyết nghị\s*:?$", line))
            elif STOP.match(line):
                return [Section("Nội dung", "", lines, cite_name, page)] if lines else []
            else:
                lines.append(line)
    return [Section("Nội dung", "", lines, cite_name, page)] if lines else []


def link(page, pid):
    """The page opens scrolled to a paragraph given as ?go=<paragraph id>."""
    return f"{page}?go={pid}" if pid and re.fullmatch(r"[A-Za-z0-9_-]+", pid) else page


def number_of(doc):
    number = re.sub(r"(?i)^số hiệu\s*:\s*", "", one_line(nfc(doc.get("docNum") or ""))).rstrip(" .,;")
    return "" if re.fullmatch(r"(?i)(không số|khong so|ks|)", number) else number


def nice_name(name):
    """An all-capitals name in sentence case, with the laws it names capitalised as they are written (Luật Đất đai)."""
    if any(c.islower() for c in name):
        return name
    name = name.lower()
    name = re.sub(r"\b(bộ luật|luật|pháp lệnh)\s+(?!số\b|về\b|có\b|này\b|và\b|liên\b)(\w)", lambda m: m.group(1)[0].upper() + m.group(1)[1:] + " " + m.group(2).upper(), name)
    return name


def full_title(doc):
    """"Bộ luật Dân sự số 91/2015/QH13", "Hiến pháp năm 2013", "Nghị quyết số 98/2023/QH15 về …", whatever order and capitals vbpl.vn uses."""
    name = one_line(nfc(doc.get("title") or ""))
    what = kind(doc)
    number = number_of(doc)
    if what == "Hiến pháp" or what not in KINDS:
        return name
    name = re.sub(r"(?i)\bsố hiệu\s*:\s*", "", name)
    if number:
        name = re.sub(r"(?i)\s*\bsố\s*:?\s*" + re.escape(number), " ", name).replace(number, " ")
    name = re.sub(r"(?i)\s*\bsố\s*:?\s*không số\b", " ", name)
    name = re.sub(r"(?i)^\s*(bộ luật|luật|pháp lệnh|nghị quyết)\b", "", name)
    name = re.sub(r"(?i)^\s*số\b|\s+số\s*$", "", one_line(name)).strip(" ,.-:")
    name = nice_name(name)
    # "Luật sửa đổi, bổ sung …" and "Nghị quyết … về …" start in lower case, a law's own name in upper case.
    if name:
        name = (name[0].lower() if re.match(r"(?i)(sửa đổi|về)\b", name) else name[0].upper()) + name[1:]
    if what == "Nghị quyết":
        return one_line(f"Nghị quyết số {number} {name}" if number else f"Nghị quyết {name}")
    return one_line(f"{what} {name} số {number}" if number else f"{what} {name}")


def plain(text):
    """Lower case without tone marks, so "Toà án" and "Tòa án" (two ways the site writes it) are one name."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return one_line("".join(c for c in text if unicodedata.category(c) != "Mn"))


def same_law(doc):
    """A key shared by laws of one name ("luat thue thu nhap doanh nghiep"); amending laws and resolutions have none."""
    title = full_title(doc)
    name = plain(re.sub(r"\s+số\s+\S+$", "", title) if number_of(doc) else title)
    if kind(doc) == "Nghị quyết" or re.match(r"^(bo luat|luat|phap lenh) (sua doi|bo sung)", name):
        return None
    return name


def keep_best(records, key):
    """The best record (see rank) of each key, and the others; records without a key are all kept."""
    best = {}
    for record in records:
        k = key(record["doc"])
        if k and (k not in best or rank(record) > rank(best[k])):
            best[k] = record
    kept = [r for r in records if not key(r["doc"]) or best[key(r["doc"])] is r]
    return kept, [r for r in records if key(r["doc"]) and best[key(r["doc"])] is not r]


def rank(record):
    """Higher is better: the newer law, then, between two records of one law, the one with a well-formed number and more text."""
    doc = record["doc"]
    good = bool(re.fullmatch(r"\d+/\d{4}/(?:PL-)?(?:QH|UBTVQH)\d+", number_of(doc)))
    return (doc.get("issueDate") or "", good, len((doc.get("documentContent") or {}).get("content") or ""))


def cite_name(doc, title):
    """Resolutions are cited by number alone, everything else by its full title."""
    number = number_of(doc)
    return f"Nghị quyết số {number}" if kind(doc) == "Nghị quyết" and number else title


def stem_of(doc, title):
    """The file name: the number ("91-2015-qh13"); resolutions get "nq-" because a law and a resolution can share a number."""
    number = number_of(doc)
    if number:
        stem = re.sub(r"[^a-z0-9]+", "-", number.lower().replace("đ", "d")).strip("-")
        return f"nq-{stem}" if kind(doc) == "Nghị quyết" else stem
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"\bnam\b", "", plain(title))).strip("-")


def base_number(doc):
    """The number of the law a VBHN consolidates, from its opening sentence ("Luật Quản lý thuế số 108/2025/QH15 ngày …, được sửa đổi, bổ sung bởi:")."""
    rows = blocks((doc.get("documentContent") or {}).get("content") or "")
    for text, _, _ in rows[:80]:
        line = one_line(text)
        if ARTICLE.match(line) or GROUP.match(line):
            break
        # The opening sentence names the law first; "Quốc hội ban hành Luật sửa đổi … số …" in a wrongly uploaded text does not count.
        if re.match(r"(Hiến pháp|Bộ luật|Luật|Pháp lệnh|Nghị quyết)\b", line) and re.search(r"được sửa đổi|sửa đổi, bổ sung bởi", line):
            found = NUMBER.search(line)
            if found and "VBHN" not in found.group(0):
                return found.group(0).upper()
    found = [n for n in NUMBER.findall(nfc(doc.get("title") or "")) if "VBHN" not in n.upper()]
    return found[0].upper() if found else ""


def sort_date(doc):
    head = re.match(r"\d+", number_of(doc))
    return (doc.get("issueDate") or "", int(head.group(0)) if head else 0)


def load(source):
    records = []
    for path in sorted((Path(source) / "docs").glob("*.json")):
        try:
            records.append(json.loads(path.read_text(encoding="utf-8")))
        except ValueError as error:
            print(f"{path.name}: {error}")
    return records


def build(source, out):
    """Converts a fetch() folder into the shared format in `out`; returns the manifest."""
    corpus = Corpus(out, "vn-vbpl", "Vietnamese laws (vbpl.vn)", SOURCE)
    records = load(source)
    # vbpl.vn marks a law passed but not yet in force as Còn hiệu lực, so its start date decides.
    today = time.strftime("%Y-%m-%d")
    laws, later, plans = [], [], []
    for record in records:
        if not in_scope(record["doc"]):
            continue
        if not normative(record["doc"]):
            plans.append(record)
        elif (record["doc"].get("effFrom") or "")[:10] > today:
            later.append(record)
        else:
            laws.append(record)
    # Some documents are on the site twice under one number.
    laws, twins = keep_best(laws, lambda d: (kind(d), number_of(d).upper()) if number_of(d) else None)
    # vbpl.vn still marks some laws as in effect after a newer law of the same name replaced them, so only the newest of a name is kept.
    laws, replaced = keep_best(laws, same_law)
    by_number = {number_of(r["doc"]).upper(): r for r in laws if number_of(r["doc"])}
    constitution = next((r for r in sorted(laws, key=lambda r: sort_date(r["doc"]), reverse=True) if kind(r["doc"]) == "Hiến pháp"), None)
    newest = {}
    unmatched = []
    for record in records:
        doc = record["doc"]
        if not is_vbhn(doc) or not (doc.get("documentContent") or {}).get("content") or not doc.get("hasContent", True):
            continue
        number = base_number(doc)
        base = by_number.get(number) if number else None
        if base is None and "hiến pháp" in nfc(doc.get("title") or "").lower():
            base = constitution
        if base is None:
            unmatched.append(number_of(doc) or record["url"])
            continue
        key = base["doc"]["id"]
        if key not in newest or sort_date(doc) > sort_date(newest[key]["doc"]):
            newest[key] = record
    stems = set()
    used_vbhn, no_text, weak_vbhn = [], [], []
    for record in sorted(laws, key=lambda r: r["url"]):
        doc = record["doc"]
        title = full_title(doc)
        name = cite_name(doc, title)
        own = (doc.get("documentContent") or {}).get("content") or ""
        items = parse(own, record["url"], name) if own else []
        consolidated = newest.get(doc["id"])
        text_page = record["url"]
        if consolidated:
            merged = parse(consolidated["doc"]["documentContent"]["content"], consolidated["url"], name)
            count = sum(isinstance(i, Section) for i in merged)
            # A consolidated text that lost most articles in parsing is worse than the original, so the original is kept.
            if count and count >= 0.5 * sum(isinstance(i, Section) for i in items):
                items, text_page = merged, consolidated["url"]
                used_vbhn.append(number_of(consolidated["doc"]))
            else:
                weak_vbhn.append(number_of(consolidated["doc"]))
                consolidated = None
        if own and not any(isinstance(i, Section) for i in items):
            items = whole(own, record["url"], name)
        if not any(isinstance(i, Section) for i in items):
            no_text.append(title)
            print(f"{title}: no articles found ({record['url']})")
            continue
        stem = stem_of(doc, title)
        if stem in stems:
            stem = f"{stem}-{doc['id']}"
        stems.add(stem)
        front = {
            "title": title,
            "kind": kind(doc),
            "number": number_of(doc),
            "issued": (doc.get("issueDate") or "")[:10],
            "in_effect_from": (doc.get("effFrom") or "")[:10],
            "status": (doc.get("effStatus") or {}).get("name") or "",
            "agency": doc.get("agencyName") or "",
            "source": text_page,
            "law_page": record["url"] if consolidated else "",
            "consolidated": f"Văn bản hợp nhất số {number_of(consolidated['doc'])} ({(consolidated['doc'].get('issueDate') or '')[:10]})" if consolidated else "",
        }
        corpus.add(stem, title, front, items, label=number_of(doc) or kind(doc), extent="Việt Nam")
    return corpus.finish({
        "attribution": ATTRIBUTION,
        "consolidated_texts_used": len(used_vbhn),
        "consolidated_texts_unmatched": unmatched,
        "consolidated_texts_set_aside": weak_vbhn,
        "documents_without_text": no_text,
        "not_yet_in_effect": [full_title(r["doc"]) for r in later],
        "resolutions_not_normative": len(plans),
        "duplicates_of_one_number": len(twins),
        "older_law_of_same_name": sorted(full_title(r["doc"]) for r in replaced),
    })


# Known articles that must be present and say what they say, checked before a build is published.
SAMPLES = [
    ("Điều 117 Bộ luật Dân sự số 91/2015/QH13", "Chủ thể có năng lực pháp luật dân sự, năng lực hành vi dân sự phù hợp với giao dịch dân sự được xác lập"),
    ("Điều 2 Hiến pháp năm 2013", "Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam là nhà nước pháp quyền xã hội chủ nghĩa của Nhân dân, do Nhân dân, vì Nhân dân."),
    ("Điều 13 Bộ luật Lao động số 45/2019/QH14", "Hợp đồng lao động là sự thỏa thuận giữa người lao động và người sử dụng lao động về việc làm có trả công"),
]
# About 80% of the 20,571 articles a full build held on 29/11/2026.
MIN_SECTIONS = 16000
