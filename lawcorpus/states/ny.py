"""New York consolidated laws, court acts and unconsolidated laws from the NY Senate Open Legislation API (legislation.nysenate.gov/api/3/laws), which needs a free key in NY_API_KEY.

One request per law returns its whole tree with text; a section's text is "  § 7-108. Security deposits; ..." hard-wrapped near 80 characters, each paragraph starting with an indent.
Sections and rules become blocks; repealed documents and the tables of contents kept on article nodes are left out. Use of the API follows Vaquill-AI/open-us-law (Apache-2.0).
"""
import json
import os
import re
import urllib.parse
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import get, title_case

API = "https://legislation.nysenate.gov/api/3/laws"
SITE = "https://www.nysenate.gov/legislation/laws/"
SOURCE = "https://legislation.nysenate.gov (New York State Senate Open Legislation API)"
# The constitution (MISC) and the legislative rules (RULES) are not statutes.
LAW_TYPES = {"CONSOLIDATED", "COURT_ACTS", "UNCONSOLIDATED"}
LEAVES = {"SECTION", "RULE"}
NUMBER = re.compile(r"^\*?\s*(?:§+|Rule|Section)\s*([0-9][0-9A-Za-z.\-]*?)\.(?:\s+|$)(.*)$")
GONE = re.compile(r"^\(?(Repealed|Expired|Reserved|Renumbered|Transferred)\b", re.IGNORECASE)
# Bluebook names for the laws cited most; other laws are cited by their full name.
ABBREVIATIONS = {
    "ABC": "Alco. Bev. Cont. Law", "AGM": "Agric. & Mkts. Law", "BNK": "Banking Law", "BSC": "Bus. Corp. Law",
    "CPL": "Crim. Proc. Law", "CVR": "Civ. Rights Law", "CVS": "Civ. Serv. Law", "DOM": "Dom. Rel. Law",
    "EDN": "Educ. Law", "ELN": "Elec. Law", "ENV": "Envtl. Conserv. Law", "EPT": "Est. Powers & Trusts Law",
    "EXC": "Exec. Law", "FCT": "Fam. Ct. Act", "GBS": "Gen. Bus. Law", "GMU": "Gen. Mun. Law",
    "GOB": "Gen. Oblig. Law", "ISC": "Ins. Law", "JUD": "Jud. Law", "LAB": "Lab. Law", "MDW": "Mult. Dwell. Law",
    "MHY": "Mental Hyg. Law", "PBH": "Pub. Health Law", "PEN": "Penal Law", "POF": "Pub. Off. Law",
    "RPA": "Real Prop. Acts. Law", "RPP": "Real Prop. Law", "RPT": "Real Prop. Tax Law", "SCP": "Surr. Ct. Proc. Act",
    "SOS": "Soc. Serv. Law", "TAX": "Tax Law", "VAT": "Veh. & Traf. Law", "WKC": "Workers' Comp. Law",
}


def hide(error, key):
    """An error's text with the key taken out, in case a library ever puts the URL in it."""
    message = str(error)
    for form in {key, urllib.parse.quote(key)}:
        message = message.replace(form, "***")
    return message


def fetch(dest):
    key = os.environ.get("NY_API_KEY", "").strip()
    if not key:
        raise SystemExit("NY_API_KEY is not set: get a free key at https://legislation.nysenate.gov and add it to the workflow as the NY_API_KEY secret")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    listing = dest / "laws.json"
    if not listing.exists():
        # Errors are printed without the URL, which holds the key.
        try:
            data = json.loads(get(f"{API}?limit=1000&key={urllib.parse.quote(key)}", delay=1.0))
        except Exception as error:
            raise SystemExit(f"Open Legislation law list failed: {hide(error, key)}")
        if not data.get("success"):
            raise SystemExit(f"Open Legislation refused the law list: {data.get('message')}")
        listing.write_text(json.dumps(data["result"]), encoding="utf-8")
    laws = json.loads(listing.read_text(encoding="utf-8"))["items"]
    wanted = [law["lawId"] for law in laws if law.get("lawType") in LAW_TYPES]
    print(f"{len(laws)} laws listed, {len(wanted)} to fetch, first: {wanted[:8]}")
    for law_id in wanted:
        target = dest / f"{law_id}.json"
        if target.exists():
            continue
        try:
            data = json.loads(get(f"{API}/{urllib.parse.quote(law_id)}?full=true&key={urllib.parse.quote(key)}", delay=1.0))
        except Exception as error:
            print(f"{law_id}: {hide(error, key)}")
            continue
        if not data.get("success"):
            print(f"{law_id}: {data.get('message')}")
            continue
        target.write_text(json.dumps(data["result"]), encoding="utf-8")


def paragraphs(raw):
    """Joins the hard-wrapped lines: an indented or first line starts a paragraph, a blank line ends one."""
    out = []
    for line in (raw or "").replace("\\n", "\n").replace("\r", "").split("\n"):
        words = " ".join(line.split())
        if not words:
            if out and out[-1]:
                out.append("")
        elif line[:1] in " \t" or not out or not out[-1]:
            out.append(words)
        elif re.search(r"[0-9A-Za-z]-$", out[-1]):
            out[-1] += words
        else:
            out[-1] += " " + words
    return [p for p in out if p]


def law_name(name):
    name = " ".join((name or "").split())
    if name.isupper():
        name = title_case(name)
    return name if re.search(r"\b(Law|Laws|Act|Rules|Code)\b", name) else f"{name} Law"


def cite(law_id, name, sid):
    if law_id == "CVP":
        return f"N.Y. C.P.L.R. {sid}"
    return f"N.Y. {ABBREVIATIONS.get(law_id) or law_name(name)} § {sid}"


def make_section(node, law_id, name):
    level = (node.get("docLevelId") or node.get("locationId") or "").strip()
    title = " ".join((node.get("title") or "").split())
    lines = paragraphs(node.get("text"))
    if not level or not lines:
        return None
    sid = level
    number = NUMBER.match(lines[0])
    if number:
        # The text gives the number as written ("235-b"); the tree may give it in capitals.
        if number.group(1).lower() == level.lower():
            sid = number.group(1)
        rest = number.group(2)
        if title and rest.lower().startswith(title.lower()):
            rest = rest[len(title):].lstrip(". ")
        lines = ([rest] if rest else []) + lines[1:]
    if not lines or (GONE.match(title) and all(GONE.match(line) for line in lines)):
        return None
    url = SITE + f"{law_id}/{node.get('locationId') or level}"
    return Section(sid, title.rstrip("."), lines, cite(law_id, name, sid), url)


def walk(node, law_id, name, level, pairs):
    for child in (node.get("documents") or {}).get("items") or []:
        kind = child.get("docType") or ""
        if child.get("repealed") or child.get("repealedDate") or kind == "INDEX":
            continue
        if kind in LEAVES:
            section = make_section(child, law_id, name)
            if section:
                pairs.append((level, section))
            continue
        title = " ".join((child.get("title") or "").split())
        if title.isupper():
            title = title_case(title)
        number = child.get("docLevelId") or ""
        pairs.append((level, Group(f"{kind.title()} {number}: {title}".strip(": "))))
        walk(child, law_id, name, level + 1, pairs)


def used_items(pairs):
    """Drops headings with no section under them, such as an article whose sections are all repealed."""
    items = []
    for i, (level, item) in enumerate(pairs):
        if isinstance(item, Group):
            used = False
            for later_level, later in pairs[i + 1:]:
                if isinstance(later, Section):
                    used = True
                    break
                if later_level <= level:
                    break
            if not used:
                continue
        items.append(item)
    return items


def build(source, out):
    corpus = Corpus(out, "us-ny", "New York law", SOURCE)
    for path in sorted(Path(source).glob("*.json")):
        if path.name == "laws.json":
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        info = result.get("info") or {}
        root = result.get("documents") or {}
        law_id = info.get("lawId") or path.stem
        if info.get("lawType") not in LAW_TYPES:
            continue
        name = info.get("name") or law_id
        if not (root.get("documents") or {}).get("items") and root.get("text"):
            # A few acts come as one text with no section documents; splitting it would mean guessing, so they are listed instead.
            print(f"{law_id}: one text block with no sections, left out")
            continue
        pairs = []
        walk(root, law_id, name, 0, pairs)
        items = used_items(pairs)
        if not any(isinstance(i, Section) for i in items):
            continue
        doc_title = f"New York {law_name(name)}"
        chapter = info.get("chapter") or ""
        meta = {"title": doc_title, "law_id": law_id, "law_type": info.get("lawType"), "chapter": chapter, "source": SITE + law_id}
        corpus.add(law_id, doc_title, meta, items, label=law_id + (f", chapter {chapter}" if chapter else ""), extent="New York")
    return corpus.finish({"attribution": "New York laws, from the New York State Senate Open Legislation API (legislation.nysenate.gov)."})


SAMPLES = [
    ("N.Y. Gen. Oblig. Law § 7-108", "one month's rent"),
    ("N.Y. Penal Law § 125.25", "intent to cause the death of another person"),
]
# Vaquill-AI/open-us-law built 40,102 sections from this API in 2026 (these law types plus the legislative rules); this floor is about 70% of that.
MIN_SECTIONS = 28000
