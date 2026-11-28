"""German federal law, every current statute and ordinance (Gesetze und Verordnungen), from gesetze-im-internet.de (Federal Ministry of Justice and Federal Office of Justice, data by juris).

gii-toc.xml lists each law with a link to its xml.zip: one XML file in the DTD gii-norm, with one <norm> per §, article, annex or structure heading.
Footnotes, change notes (Stand) and the table of contents are left out so the text is the law itself; German statutes are official works without copyright (§ 5 UrhG).
"""
import http.client
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from .fmt import Corpus, Group, Section, one_line

HOST = "www.gesetze-im-internet.de"
BASE = f"https://{HOST}"
AGENT = "law-text-fetcher/1.0"
# robots.txt asks for no delay; one second between requests keeps the load light.
DELAY = 1.0
SOURCE = "https://www.gesetze-im-internet.de (Gesetze im Internet: Bundesministerium der Justiz und für Verbraucherschutz and Bundesamt für Justiz, data by juris GmbH)"
# The site asks for no attribution; this names the publisher as its Impressum does and repeats its note that the consolidated texts are not the official ones.
ATTRIBUTION = "Source: Gesetze im Internet (www.gesetze-im-internet.de). Herausgeber: Bundesrepublik Deutschland, vertreten durch die Bundesministerin der Justiz und für Verbraucherschutz; Redaktion: Bundesamt für Justiz; technische Bereitstellung: juris GmbH. The consolidated texts are not official (\"nicht amtliche Texte\"); German statutes and ordinances are official works without copyright (§ 5 Abs. 1 UrhG)."
LINK = re.compile(r"^https?://www\.gesetze-im-internet\.de/([a-z0-9_\-]+)/xml\.zip$")
# Footnotes, editorial comments, images and the table of contents carry no law text.
SKIP = {"FnR", "FnArea", "Footnotes", "Footnote", "kommentar", "IMG", "FILE", "Split", "Accolade", "AttArea", "AttR", "ABWFORMAT", "TOC", "colspec", "spanspec"}
BLOCKS = {"P", "LA", "Revision", "Content", "Title", "Subtitle", "Ident"}
SPACED = BLOCKS | {"DL", "DT", "DD", "table", "tgroup", "thead", "tbody", "tfoot", "row", "entry", "pre"}
SUPERSCRIPT = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")
# Marks a norm with no number of its own, as in "(XXXX) §§ 3 bis 6" for repealed ones; the site leaves it out of page names.
PLACEHOLDER = re.compile(r"^\(X+\)\s*")
ARTICLE = re.compile(r"^Art(?:ikel)?\.?\s+(\S+)$")
SOURCE_NOTE = re.compile(r"^\(Fundstelle\b[^()]*\)$")
REPEALED = re.compile(r"^[(\[]?\s*(weggefallen|aufgehoben|-+|–+)\s*[)\]]?\.?$", re.IGNORECASE)


class Session:
    """One kept-open HTTPS connection, so a small zip costs one round trip, not a new TLS handshake."""

    def __init__(self):
        self.conn = None

    def get(self, path):
        if self.conn is None:
            self.conn = http.client.HTTPSConnection(HOST, timeout=120)
        try:
            self.conn.request("GET", path, headers={"User-Agent": AGENT})
            response = self.conn.getresponse()
            data = response.read()
        except Exception:
            self.conn.close()
            self.conn = None
            raise
        if response.status != 200:
            raise OSError(f"HTTP {response.status}")
        return data


def download(session, path, target, check=None, tries=3):
    """Saves one file through a temporary name, so a cut-off download is never taken for a finished one."""
    last = None
    for attempt in range(tries):
        try:
            data = session.get(path)
            if check and not check(data):
                raise OSError("not the expected file type")
            temp = target.with_name(target.name + ".part")
            temp.write_bytes(data)
            temp.replace(target)
            time.sleep(DELAY)
            return
        except Exception as error:
            last = error
            time.sleep(DELAY + 5 * attempt)
    raise last


def toc_entries(path):
    """(folder, title) for each law in gii-toc.xml; the folder is the law's name in every URL."""
    entries = []
    for item in ET.parse(path).getroot().iter("item"):
        match = LINK.match((item.findtext("link") or "").strip())
        if match:
            entries.append((match.group(1), (item.findtext("title") or "").strip()))
    return entries


def fetch(dest):
    """Downloads gii-toc.xml and every law's xml.zip into dest, skipping files already there; a failed law is printed and skipped."""
    dest = Path(dest)
    (dest / "xml").mkdir(parents=True, exist_ok=True)
    session = Session()
    toc = dest / "gii-toc.xml"
    if not toc.exists():
        download(session, "/gii-toc.xml", toc, check=lambda data: b"<items" in data[:2000])
    entries = toc_entries(toc)
    started, fetched, failed = time.time(), 0, 0
    for number, (folder, _) in enumerate(entries, 1):
        target = dest / "xml" / f"{folder}.zip"
        if target.exists():
            continue
        try:
            download(session, f"/{folder}/xml.zip", target, check=lambda data: data[:2] == b"PK")
            fetched += 1
        except Exception as error:
            failed += 1
            print(f"{folder}: {error}", flush=True)
        if number % 250 == 0:
            print(f"{number}/{len(entries)} laws, {fetched} fetched, {failed} failed, {time.time() - started:.0f} s", flush=True)
    print(f"done: {len(entries)} laws, {fetched} fetched, {failed} failed, {time.time() - started:.0f} s", flush=True)


def plain(elem, br=" "):
    """The text of an element on one line, without footnotes or comments; lists and table cells inside it are run together."""
    parts = [elem.text or ""]
    for child in elem:
        tag = child.tag
        if tag == "BR":
            parts.append(br)
        elif tag == "SUP":
            parts.append(superscript(plain(child)))
        elif tag == "QuoteL":
            parts.append("„")
        elif tag == "QuoteR":
            parts.append("“")
        elif tag in SPACED:
            parts.append(" " + plain(child, br) + " ")
        elif tag not in SKIP:
            parts.append(plain(child, br))
        parts.append(child.tail or "")
    return "".join(parts)


def superscript(value):
    """Exponents such as m² are kept readable; anything else stays plain text."""
    value = value.strip()
    return value.translate(SUPERSCRIPT) if re.fullmatch(r"[0-9+\-=()]+", value) else value


class Lines:
    """Turns a norm's text into lines: one per paragraph or line break, one per list item (indented by nesting), one per table row."""

    def __init__(self):
        self.lines = []
        self.buffer = []
        self.depth = 0
        self.lists = 0

    def flush(self):
        line = one_line("".join(self.buffer))
        self.buffer = []
        if line:
            self.lines.append("  " * self.depth + line)

    def walk(self, elem):
        self.buffer.append(elem.text or "")
        for child in elem:
            tag = child.tag
            if tag == "BR":
                self.flush()
            elif tag == "SUP":
                self.buffer.append(superscript(plain(child)))
            elif tag == "QuoteL":
                self.buffer.append("„")
            elif tag == "QuoteR":
                self.buffer.append("“")
            elif tag == "DL":
                self.flush()
                self.items(child)
            elif tag == "table":
                self.flush()
                self.table(child)
            elif tag == "pre":
                self.flush()
                for line in plain(child, "\n").split("\n"):
                    self.buffer.append(line)
                    self.flush()
            elif tag in BLOCKS:
                self.flush()
                self.walk(child)
                self.flush()
            elif tag not in SKIP:
                self.walk(child)
            self.buffer.append(child.tail or "")

    def items(self, dl):
        outer = self.depth
        self.depth = self.lists
        self.lists += 1
        label = ""
        for child in dl:
            if child.tag == "DT":
                label = one_line(plain(child))
            elif child.tag == "DD":
                self.flush()
                self.buffer.append(label + " ")
                for number, part in enumerate(child):
                    # The first part of an item shares the line with its number; later parts get lines of their own.
                    if number:
                        self.flush()
                    self.walk(part)
                    self.buffer.append(part.tail or "")
                self.flush()
                label = ""
        self.lists -= 1
        self.depth = outer

    def table(self, table):
        caption = table.find("Title")
        if caption is not None:
            self.buffer.append(plain(caption))
            self.flush()
        for group in table.findall("tgroup"):
            for part in ("thead", "tbody", "tfoot"):
                for section in group.findall(part):
                    for row in section.findall("row"):
                        cells = [one_line(plain(entry)) for entry in row.findall("entry")]
                        if any(cells):
                            self.lines.append("  " * self.depth + " | ".join(cells).strip())


def norm_lines(text):
    lines = Lines()
    lines.walk(text)
    lines.flush()
    # A line that only says where the original was printed ("(Fundstelle: BGBl. 2024 I Nr. 125)") is an editor's note.
    return [line for line in lines.lines if not SOURCE_NOTE.match(line.strip())]


def page_name(enbez):
    """The norm's own page on the site: lower case, every other character an underscore (§ 573a → __573a.html, Art 3 → art_3.html, Präambel → pr_ambel.html)."""
    return re.sub(r"[^a-z0-9]", "_", PLACEHOLDER.sub("", enbez).strip().lower())


def sid_and_cite(enbez, abbreviation, article=""):
    """'§ 573a' → ('573a', '§ 573a BGB'); 'Art 3' → ('Art 3', 'Art. 3 GG'); '§ 1' in Article IV → ('Art IV § 1', 'Art. IV § 1 1. BesVNG')."""
    label = one_line(PLACEHOLDER.sub("", enbez))
    match = re.match(r"^(§§?)\s*(.+)$", label)
    if match:
        sign, number = match.groups()
        if article:
            return f"Art {article} {sign} {number}", f"Art. {article} {sign} {number} {abbreviation}"
        return number, f"{sign} {number} {abbreviation}"
    match = re.match(r"^Art(?:ikel)?\.?\s+(.+)$", label)
    if match:
        return f"Art {match.group(1)}", f"Art. {match.group(1)} {abbreviation}"
    return label, f"{label} {abbreviation}".strip()


def law_items(norms, folder, abbreviation, full_page):
    """Groups and Sections of one law in order, and how many norms were left out as repealed or empty."""
    items, dropped, pages = [], 0, []
    # Open structure headings as (number, label); the number's digits in threes give the nesting, so 040010 sits inside 040.
    open_units = []
    for norm in norms:
        meta = norm.find("metadaten")
        unit = meta.find("gliederungseinheit")
        enbez = meta.findtext("enbez")
        if enbez is None:
            if unit is not None:
                number = one_line(unit.findtext("gliederungskennzahl") or "")
                label = one_line(unit.findtext("gliederungsbez") or "")
                open_units = [u for u in open_units if number.startswith(u[0]) and number != u[0]] + [(number, label)]
                title = unit.find("gliederungstitel")
                heading = " ".join(p for p in (label, one_line(plain(title)) if title is not None else "") if p)
                if heading:
                    items.append(Group(heading))
            continue
        if re.match(r"^\s*(Inhaltsübersicht|Inhaltsverzeichnis)", enbez):
            continue
        title = meta.find("titel")
        heading = one_line(plain(title)) if title is not None else ""
        text = norm.find("textdaten/text")
        body = norm_lines(text) if text is not None else []
        nearest = open_units[-1][1] if open_units else ""
        # Inside an article of an amending law the site puts the article in front of the page name (art_ii__6.html for § 6 in Art II).
        name = page_name(enbez) and (page_name(nearest) if ARTICLE.match(nearest) else "") + page_name(enbez)
        pages.append(name)
        if not body or all(REPEALED.match(line.strip()) for line in body):
            dropped += 1
            continue
        # A § in an amending law is cited with its article (Art. IV § 1), because each article numbers its §§ again.
        own = one_line(unit.findtext("gliederungsbez") or "") if unit is not None else ""
        article = next((label for label in [own] + [u[1] for u in reversed(open_units)] if ARTICLE.match(label)), "")
        sid, cite = sid_and_cite(enbez, abbreviation, ARTICLE.match(article).group(1) if article else "")
        items.append((Section(sid or heading or "Text", heading, body, cite, ""), name, norm.get("doknr")))
    repeated = {name for name, count in Counter(pages).items() if count > 1}
    result = []
    for item in items:
        if isinstance(item, tuple):
            section, name, doknr = item
            # Repeated or unnumbered norms get page names that cannot be worked out reliably, so they link to their place in the full text.
            section.url = f"{BASE}/{folder}/{name}.html" if name and name not in repeated else f"{full_page}#{doknr}"
            item = section
        result.append(item)
    while result and isinstance(result[-1], Group):
        result.pop()
    return result, dropped


def read_law(path):
    """The <norm> elements of a law's zip, from every XML file in it."""
    norms = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(n for n in archive.namelist() if n.lower().endswith(".xml")):
            norms += list(ET.fromstring(archive.read(name)).iter("norm"))
    return norms


def build(source, out):
    """Converts every law in a fetch() folder into the shared format in `out`; returns the manifest."""
    source = Path(source)
    corpus = Corpus(out, "de-federal", "German federal law", SOURCE)
    titles = dict(toc_entries(source / "gii-toc.xml")) if (source / "gii-toc.xml").exists() else {}
    skipped, unreadable, dropped = [], [], 0
    for path in sorted((source / "xml").glob("*.zip")):
        folder = path.stem
        try:
            norms = read_law(path)
        except (zipfile.BadZipFile, ET.ParseError) as error:
            unreadable.append(folder)
            print(f"{folder}: {error}")
            continue
        head = next((n for n in norms if n.find("metadaten/langue") is not None), norms[0] if norms else None)
        if head is None:
            skipped.append(folder)
            continue
        meta = head.find("metadaten")
        jurabk = one_line(meta.findtext("jurabk") or "")
        amtabk = one_line(meta.findtext("amtabk") or "")
        # The official abbreviation (1. BImSchV) is how laws are cited; juris's own (BImSchV 1 2010) is the fallback.
        abbreviation = amtabk or jurabk
        langue = meta.find("langue")
        title = one_line(plain(langue)) if langue is not None else ""
        title = title or one_line(meta.findtext("kurzue") or "") or titles.get(folder, "") or abbreviation
        law_page = f"{BASE}/{folder}/"
        # The head norm holds only notes on EU directives and change notes, so its text is left out.
        items, gone = law_items([n for n in norms if n is not head], folder, abbreviation, f"{law_page}{head.get('doknr')}.html")
        dropped += gone
        if not any(isinstance(i, Section) for i in items):
            skipped.append(folder)
            continue
        gazette = meta.find("fundstelle")
        front = {
            "title": title,
            "abbreviation": abbreviation,
            "jurabk": jurabk,
            "short_title": one_line(plain(meta.find("kurzue"))) if meta.find("kurzue") is not None else "",
            "enacted": one_line(meta.findtext("ausfertigung-datum") or ""),
            "gazette": " ".join(one_line(gazette.findtext(t) or "") for t in ("periodikum", "zitstelle")).strip() if gazette is not None else "",
            "source": law_page,
            "source_date": re.sub(r"^(\d{4})(\d\d)(\d\d).*$", r"\1-\2-\3", head.get("builddate") or ""),
        }
        corpus.add(folder, title, front, items, label=abbreviation, extent="Germany")
    return corpus.finish({"skipped": len(skipped), "unreadable": unreadable, "repealed_or_empty_norms": dropped, "attribution": ATTRIBUTION})


# Known norms that must be present and say what they say, checked before a build is published.
SAMPLES = [
    ("§ 573 BGB", "Der Vermieter kann nur kündigen, wenn er ein berechtigtes Interesse an der Beendigung des Mietverhältnisses hat."),
    ("Art. 1 GG", "Die Würde des Menschen ist unantastbar."),
    ("§ 242 StGB", "Wer eine fremde bewegliche Sache einem anderen in der Absicht wegnimmt"),
]
# About 80% of the ~105,000 sections a full build should hold, estimated from a shuffled slice of 2,600 laws.
MIN_SECTIONS = 80000
