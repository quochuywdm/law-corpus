"""British Columbia's current consolidated statutes from the King's Printer's CiviX API, the XML behind www.bclaws.gov.bc.ca.

The statreg index lists every Act, current or not, one folder per Act; each Act's whole text is one XML file, or one "_multi" file for Acts split into parts.
www.bclaws.gov.bc.ca's robots.txt admits only Googlebot and Bingbot, so the same API is read from free.bcpublications.ca, a Province of B.C. host of the same library that has no robots.txt.

Not used: on 29/11/2026 Quoc Huy chose to leave British Columbia out, because www.bclaws.gov.bc.ca's robots.txt admits only Googlebot and Bingbot; keep this for the day BC Laws allows a download from its main site.
"""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ..constitutions.common import fetch as polite_get
from ..fmt import Corpus, Group, Section, one_line

HOST = "https://free.bcpublications.ca"
CONTENT = HOST + "/civix/content/complete/statreg/"
DOCUMENT = HOST + "/civix/document/id/complete/statreg/{}/xml"
# Citations point at the public BC Laws pages, which have an anchor per section.
PAGE = "https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/"
SOURCE = "https://www.bclaws.gov.bc.ca (BC Laws, King's Printer for British Columbia), read through the CiviX API at free.bcpublications.ca"
# The statement section 3.3 of the King's Printer Licence – British Columbia asks for, word for word.
ATTRIBUTION = ("These materials contain information that has been derived from information originally made available by the Province of British Columbia at: "
               "http://www.bclaws.gov.bc.ca and this information is being used in accordance with the King's Printer Licence – British Columbia available at: "
               "https://www.bclaws.gov.bc.ca/standards/Licence.html. They have not, however, been produced in affiliation with, or with the endorsement of, "
               "the Province of British Columbia and THESE MATERIALS ARE NOT AN OFFICIAL VERSION.")
ENTRY = re.compile(r"<(dir|document)>(.*?)</\1>", re.DOTALL)
FIELD = re.compile(r"<(CIVIX_\w+)>(.*?)</\1>", re.DOTALL)
# Folder ids ending in "rep" or "exp" hold repealed or expired Acts, so they are not downloaded.
GONE_FOLDER = re.compile(r"(rep|exp)$")
CHAPTER = re.compile(r"\[(R?SBC)?\s*(\d{4})\]\s*c\.\s*([0-9A-Za-z.]+)")
LEVELS = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "definition"}
# Editorial notes are left out so only the law is quoted.
SKIP = {"editorialnote", "conseqnote", "hnote"}
# "[Repealed 2023-47-66.]", "and (f) [Not in force.]", "[Renumbered as 9.1 by …]", "[Consequential amendments. Spent. …]" stand in for text that is not law today.
GONE = re.compile(r"^(?:(?:and|to)\s+\([^)]*\)\s*)?\[(?:Repealed|Repeal|Not in force|Not yet in force|Not enacted|Spent|Consequential|Renumbered|Expired|Amendments? not in force)\b"
                  r"|^(?:Not in force|Repealed|Spent)\.?(?:\s+Repealed\s+[0-9-]+\.)?$", re.IGNORECASE)


def entries(xml):
    """The folders and documents of one CiviX content listing, as dicts of their CIVIX_ fields plus "kind"."""
    out = []
    for kind, body in ENTRY.findall(xml):
        fields = {}
        for name, value in FIELD.findall(body):
            fields.setdefault(name, value.strip())
        fields["kind"] = kind
        out.append(fields)
    return out


def listing(dest, path):
    """One content listing, kept in dest/listings so a rerun does not ask again."""
    cache = dest / "listings" / (path.strip("/").replace("/", "_") + ".xml")
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(polite_get(CONTENT + path))
    return entries(cache.read_text(encoding="utf-8", errors="replace"))


def whole_act(items):
    """The "00_….xml" document of a listing, which holds an Act's whole text, or None."""
    for item in items:
        loc = item.get("CIVIX_DOCUMENT_LOC", "")
        if item["kind"] == "document" and loc.rsplit("/", 1)[-1].lower().startswith("00_") and loc.lower().endswith(".xml"):
            return item["CIVIX_DOCUMENT_ID"]
    return None


def act_document(dest, path, items):
    """The id of the document holding the whole Act in one act folder, or None; some Acts sit one level down in an "Act" folder."""
    found = whole_act(items)
    if found:
        return found
    for item in items:
        if item["kind"] == "dir" and item.get("CIVIX_DOCUMENT_TITLE") == "Act":
            parts = listing(dest, f"{path}{item['CIVIX_DOCUMENT_ID']}/")
            multi = next((p["CIVIX_DOCUMENT_ID"] for p in parts if p["kind"] == "document" and p["CIVIX_DOCUMENT_ID"].endswith("_multi")), None)
            return multi or whole_act(parts)
    return None


def fetch(dest):
    """Downloads the statreg listings and each Act's XML into dest, writing index.json; files already there are kept, so a rerun resumes."""
    dest = Path(dest)
    (dest / "acts").mkdir(parents=True, exist_ok=True)
    index = []
    for letter in listing(dest, ""):
        if letter["kind"] != "dir" or not letter["CIVIX_DOCUMENT_TITLE"].startswith("--"):
            continue
        try:
            folders = listing(dest, letter["CIVIX_DOCUMENT_ID"] + "/")
        except Exception as error:
            print(f"{letter['CIVIX_DOCUMENT_TITLE']}: {error}")
            continue
        for folder in folders:
            ident = folder["CIVIX_DOCUMENT_ID"]
            if folder["kind"] != "dir" or GONE_FOLDER.search(ident):
                continue
            path = f"{letter['CIVIX_DOCUMENT_ID']}/{ident}/"
            try:
                doc = act_document(dest, path, listing(dest, path))
                if doc is None:
                    raise ValueError("no Act document in the folder")
                target = dest / "acts" / f"{doc}.xml"
                if not target.exists():
                    body = polite_get(DOCUMENT.format(doc))
                    if b"<act:act" not in body[:3000]:
                        raise ValueError("answer is not an Act")
                    target.write_bytes(body)
            except Exception as error:
                print(f"{folder.get('CIVIX_DOCUMENT_TITLE', ident)}: {error}")
                continue
            index.append({"folder": ident, "title": folder["CIVIX_DOCUMENT_TITLE"], "doc": doc})
    (dest / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def child(elem, name):
    return next((c for c in elem if local(c.tag) == name), None)


def words(elem):
    """The text of an inline element and its inline children; a defined term gets the quotes BC Laws shows."""
    if elem is None:
        return ""
    parts = [elem.text or ""]
    for item in elem:
        tag = local(item.tag)
        if tag == "term":
            parts.append(f'"{words(item)}"')
        elif tag == "br":
            parts.append(" ")
        elif tag not in SKIP:
            parts.append(words(item))
        parts.append(item.tail or "")
    return one_line("".join(parts))


def table_lines(table, indent):
    lines = []
    for row in table.iter():
        if local(row.tag) == "trow":
            cells = [one_line(" ".join(words(line) for line in entry if local(line.tag) == "line")) for entry in row if local(entry.tag) == "entry"]
            if any(cells):
                lines.append(indent + "| " + " | ".join(cells) + " |")
    return lines


def body_lines(elem, depth):
    """Lines for a section (depth -1) or a subsection, paragraph or definition and everything under it, in document order."""
    lines, lead = [], True
    mark = words(child(elem, "num"))
    for item in elem:
        tag = local(item.tag)
        if tag == "text":
            line = words(item)
            if line and not GONE.match(line):
                if depth < 0:
                    lines.append(line)
                elif lead:
                    lines.append("  " * depth + "- " + (f"({mark}) " if mark else "") + line)
                else:
                    # Text after a list, such as "the landlord must do one of the following:", stays under its own item.
                    lines.append("  " * (depth + 1) + line)
            lead = False
        elif tag in LEVELS:
            lines += body_lines(item, depth + 1)
        elif tag == "table":
            lines += table_lines(item, "  " * (depth + 1))
    return lines


def act_items(contents, cite_prefix, page_of):
    """Groups and Sections of an Act; each content element of a split Act is its own page on BC Laws."""
    items = []

    def walk(elem, url, level):
        for item in elem:
            tag = local(item.tag)
            # Schedules are left out, and so is anything after one, such as the schedule's own commencement section.
            if tag == "schedule":
                break
            if tag in ("part", "division"):
                num, title = words(child(item, "num")), words(child(item, "text"))
                name = " — ".join(p for p in (f"{tag.title()} {num}" if num else "", title) if p)
                if name:
                    items.append((level, Group(name)))
                walk(item, url, level + 1)
            elif tag == "section":
                sid = words(child(item, "num"))
                body = body_lines(item, -1)
                if body and re.fullmatch(r"\d[0-9A-Za-z.]*", sid):
                    note = words(child(item, "marginalnote"))
                    items.append((level, Section(sid, note, body, f"{cite_prefix}, s. {sid}", f"{url}#section{sid}")))

    for content in contents:
        walk(content, page_of(content), 0)
    out = []
    for i, (level, item) in enumerate(items):
        if isinstance(item, Group):
            # A heading stays only when a section comes before the next heading at its level or above.
            following = next((x for lv, x in items[i + 1:] if isinstance(x, Section) or lv <= level), None)
            if not isinstance(following, Section):
                continue
        out.append(item)
    return out


def citation(folder_title, root):
    """"S.B.C. 2002, c. 78" from the folder title "Residential Tenancy Act [SBC 2002] c. 78", or from the XML when the title has no brackets."""
    found = CHAPTER.search(folder_title or "")
    if found:
        kind, year, chapter = found.group(1) or "SBC", found.group(2), found.group(3)
    else:
        year_elem = child(root, "yearenacted")
        kind = (year_elem.get("revised") if year_elem is not None else None) or "SBC"
        year, chapter = words(year_elem), words(child(root, "chapter"))
    style = {"SBC": "S.B.C.", "RSBC": "R.S.B.C."}.get(kind.upper(), kind)
    return f"{style} {year}, c. {chapter.rstrip('.')}"


def build(source, out):
    """Converts every current Act fetched into source into the shared format in out; returns the manifest."""
    source = Path(source)
    corpus = Corpus(out, "ca-bc", "British Columbia law", SOURCE)
    index = json.loads((source / "index.json").read_text(encoding="utf-8"))
    skipped, stems = [], set()
    for row in sorted(index, key=lambda r: r["title"].lower()):
        try:
            root = ET.parse(source / "acts" / f"{row['doc']}.xml").getroot()
        except (ET.ParseError, OSError):
            skipped.append(row["doc"])
            continue
        contents = [c for c in root if local(c.tag) == "content"]
        # Repealed, expired and renamed Acts carry a status and keep only a note, so they are left out.
        if root.get("status") or not contents:
            continue
        title = words(child(root, "title")) or row["title"]
        label = citation(row["title"], root)
        doc = row["doc"]
        whole = doc[: -len("_multi")] if doc.endswith("_multi") else doc
        items = act_items(contents, f"{title}, {label}", lambda c: PAGE + (c.get("id") if doc.endswith("_multi") and c.get("id") else doc))
        if not any(isinstance(i, Section) for i in items):
            skipped.append(doc)
            continue
        stem = "acts/" + re.sub(r"[^a-z0-9]+", "-", label.lower().replace(".", "")).strip("-")
        if stem in stems:
            stem += "-" + row["folder"].lower()
        stems.add(stem)
        meta = {"title": title, "citation": label, "document": doc, "source": PAGE + whole}
        corpus.add(stem, f"{title}, {label}", meta, items, label=label, extent="British Columbia")
    return corpus.finish({"skipped": skipped, "attribution": ATTRIBUTION})


SAMPLES = [
    ("Residential Tenancy Act, S.B.C. 2002, c. 78, s. 38", "the landlord must do one of the following"),
    ("Business Corporations Act, S.B.C. 2002, c. 57, s. 142", "act honestly and in good faith with a view to the best interests of the company"),
]
MIN_SECTIONS = 22700
