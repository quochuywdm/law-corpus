"""Ontario's current consolidated public statutes from e-Laws (www.ontario.ca/laws), read through the JSON API its own pages use.

One browse request lists every current statute, then one request per statute returns its whole consolidated text as Word-made HTML.
Headnotes other than the section's own, history citations, amendment tables, preambles, schedules and not-yet-in-force text are left out, so the text is the law in force today.
"""
import json
import re
from pathlib import Path

from ..constitutions.common import fetch as polite_get
from ..fmt import Corpus, Group, Section
from ..states.common import text, title_case

SITE = "https://www.ontario.ca"
API = SITE + "/laws/api/v2/legislation/en"
# The browse page's own query; its "act" aggregation holds every current statute in one answer, whatever the page size.
INDEX = API + "/browse-search?text=&selection=current&result=statute&page=1&pageSize=50&sort=AZ"
SOURCE = "https://www.ontario.ca/laws (e-Laws, King's Printer for Ontario)"
ATTRIBUTION = ("© King's Printer for Ontario (each file names the year of its statute). "
               "Reproduced from e-Laws under the King's Printer's policy on copyright in legal materials, which lets anyone reproduce Ontario statutes without permission. "
               "This is not an official version; the official copies are those named in the Legislation Act, 2006.")

BLOCK = re.compile(r'<table\b.*?</table>|<p class="([^"]*)"[^>]*>(.*?)</p>', re.DOTALL)
ROW = re.compile(r"<tr\b.*?</tr>", re.DOTALL)
CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
CITATION = '<span class="citation">'
# A history note: one or more "2006, c. 17, s. 106 (3)" citations, joined by semicolons; inside citation spans the wording can vary more.
SPAN_HISTORY = re.compile(r"(?:(?:R\.\s?S\.\s?O\.\s?|S\.\s?O\.\s?)?\d{4}[,.]\s*c\.[^;]*?)(?:;\s*(?:(?:R\.\s?S\.\s?O\.\s?|S\.\s?O\.\s?)?\d{4}[,.]\s*c\.[^;]*?))*\.?")
CITE = r"(?:R\.\s?S\.\s?O\.\s?|S\.\s?O\.\s?)?\d{4}[,.]\s*c\.\s*[0-9A-Z.]+(?:,\s*(?:Sched\.|Sch\.|Table|Part|ss?\.)\s*[0-9A-Za-z.\-–]+(?:\s*\([^)]*\))*)*"
# Some older statutes print the history note as plain text after the last sentence.
TEXT_HISTORY = re.compile(r"(?<=[.;:])\s+" + CITE + r"(?:;\s*" + CITE + r")*\.?$")
# "Repealed: …", "Omitted (enacts short title of this Act)." and the like, with whatever citation or "See: Table of …" note follows.
GONE = re.compile(r"^(?:\(?[0-9a-zA-Z.]{1,8}\)?(?:\s*(?:,|-|–|to|and)\s*\(?[0-9a-zA-Z.]{1,8}\)?)*\s+)?(?:Repealed|Spent|Omitted|Revoked|Expired)\b\s*(?:\([^)]*\))?\s*(?:[.:;].*)?$", re.IGNORECASE)
# A section number, or a range or list such as "72 to 75", "45.3-47" or "7.3, 7.4" that only ever heads an empty or "Repealed" section.
NUMBER = re.compile(r"^(\d+(?:\.\d+)*)((?:\s*(?:-|–|to|,|and)\s*\d+(?:\.\d+)*)*)\.?(?:\s+|$)(.*)$", re.DOTALL)
LABEL = re.compile(r"^\(\s*[0-9a-zA-Z.]+\s*\)")
# Depth of each kind of paragraph below a section that has subsections; a section without them sits one level higher.
DEPTH = {"subsection": 0, "definition": 1, "firstdef": 1, "paragraph": 1, "clause": 1, "procclause": 1, "subpara": 2, "subclause": 2, "subsubpara": 3,
         "subsubclause": 3, "subsubsubpara": 4, "defclause": 2, "defparagraph": 2, "defsubclause": 3, "defsubsubclause": 4}
# Clauses of a definition already sit below it, so they get no extra step.
DEFINITION_PARTS = {"defclause", "defparagraph", "defsubclause", "defsubsubclause"}
# Text that goes on after a list ("whichever is the lesser, …") belongs to the item at this depth.
CONTINUED = {"Ssection": 0, "Ssubsection": 0, "Sdefinition": 1, "Sparagraph": 1, "Spa": 1, "Ssubclause": 2, "Ssubsubpara": 3}
PLAIN = {"paranoindt", "parawindt", "parawindt2", "parawindt3", "parawtab", "equation"}
# Heading styles and their level: a part holds headings, and a heading1 holds heading2s.
HEADINGS = {"partnum": 0, "partnumRepeal": 0, "partnumRevoked": 0, "tableheading": 1, "tableheadingRepeal": 1, "heading1": 1, "headingx": 1, "heading1x": 1, "heading2": 2, "heading2x": 2, "heading3": 3, "heading3x": 3}
HEADNOTES = {"headnote", "headnoteitalic", "headnoteind"}
# Style prefixes that are not law in force: not-yet-in-force text (Y…), contents, amendment lists, forms, images, notes and preambles.
SKIPPED = ("Y", "TOC", "toc", "footno", "form", "insert", "scanned", "ellipsis", "Consolidation", "Pnote", "preamble", "comment", "line", "table", "MsoNormal", "Normal")


def statute_list(answer):
    rows = []
    for bucket in answer["aggregations"]["act"]["buckets"]:
        for hit in bucket["statute"]["statute_hits"]["hits"]["hits"]:
            source = hit["_source"]
            if source.get("state", {}).get("en") == "current" and source.get("alias", {}).get("en", "").startswith("statute/"):
                rows.append({"alias": source["alias"]["en"], "title": source["title"]["en"].strip(), "act": source.get("act", {}).get("en", "").strip()})
    return rows


def fetch(dest):
    """Downloads the list of current statutes and each statute's JSON into dest; files already there are kept, so a rerun resumes."""
    dest = Path(dest)
    (dest / "statute").mkdir(parents=True, exist_ok=True)
    index = dest / "index.json"
    if not index.exists():
        rows = statute_list(json.loads(polite_get(INDEX)))
        index.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    for row in json.loads(index.read_text(encoding="utf-8")):
        code = row["alias"].split("/", 1)[1]
        target = dest / "statute" / f"{code}.json"
        if target.exists():
            continue
        try:
            body = polite_get(f"{API}/doc-search/statute/{code}")
            if not json.loads(body).get("content"):
                raise ValueError("answer has no content")
        except Exception as error:
            print(f"{code}: {error}")
            continue
        target.write_bytes(body)


def kind(css):
    """The paragraph style with Word's "-e" or "-f" ending and the "P" (repeal pending) mark taken off; "Y" (not yet in force) is kept."""
    css = css.strip()
    if css.endswith(("-e", "-f")):
        css = css[:-2]
    if css.startswith("P") and css[1:2].islower() and css != "Pnote":
        css = css[1:]
    return css


def drop_history(fragment):
    """The paragraph without its closing history citations; a citation span followed by real words is kept."""
    start = fragment.find(CITATION)
    while start != -1:
        if SPAN_HISTORY.fullmatch(text(fragment[start:])):
            return fragment[:start]
        start = fragment.find(CITATION, start + 1)
    return fragment


def clean(fragment):
    """One paragraph as plain text without its history note; an editor's "See:" before a history citation goes too."""
    line = TEXT_HISTORY.sub("", text(drop_history(fragment).replace("<br>", " ")))
    return re.sub(r"\s*\bSee:?$", "", line)


def group_text(css, fragment):
    pieces = [text(p) for p in re.split(r"<br\s*/?>", drop_history(fragment)) if text(p)]
    if css == "partnum" and pieces:
        # Part headings are stored in lower case and shown in capitals, so they are set right here.
        first = pieces[0].split()
        pieces[0] = " ".join([first[0].title()] + [w.upper() for w in first[1:]])
        pieces[1:] = [title_case(p) for p in pieces[1:]]
    return " — ".join(pieces)


def table_lines(block):
    lines = []
    for row in ROW.findall(block):
        cells = [clean(cell) for cell in CELL.findall(row)]
        if any(cells):
            lines.append("| " + " | ".join(cells) + " |")
    return lines


def statute_items(content, cite_prefix, url):
    """Groups and Sections of one statute's HTML, in order."""
    content = COMMENT.sub("", content)
    items, pending, headnote, current = [], [], "", None
    in_definition = False

    def add(line, depth):
        current["lines"].append(line if depth < 0 else "  " * depth + "- " + line)

    for match in BLOCK.finditer(content):
        css, fragment = match.group(1), match.group(2)
        if css is None:
            block = match.group(0)
            # A table after an empty (omitted) last section belongs to the Act, not to that section, and is left out like a schedule.
            if current is not None and current["lines"] and "TOC" not in block:
                for _, words in pending:
                    add(f"**{words}**", -1)
                pending = []
                current["lines"] += table_lines(block)
            continue
        css = kind(css)
        if css == "schedule":
            break
        if css.startswith(SKIPPED) and css not in HEADINGS:
            continue
        if css in HEADNOTES:
            headnote = clean(fragment)
            continue
        if css in HEADINGS:
            words = group_text(css, fragment)
            if words:
                pending.append((HEADINGS[css], words))
            continue
        line = clean(fragment)
        if line.startswith("Section Amendments with date in force"):
            continue
        # A few sections are marked up as subsections; their bold number gives them away.
        if css == "section" or (css == "subsection" and re.match(r"(?:\s|<a [^>]*></a>)*<b>\s*\d", fragment)):
            number = NUMBER.match(line)
            if number:
                items += pending
                pending = []
                anchor = re.search(r'name="(BK\d+)"', fragment)
                sid, line = number.group(1), number.group(3)
                if number.group(2) and GONE.match(line):
                    line = ""
                current = {"sid": sid, "heading": headnote, "lines": [], "subsections": bool(LABEL.match(line)),
                           "url": url + (f"#{anchor.group(1)}" if anchor else "")}
                items.append(current)
                headnote, in_definition = "", False
                if line and not GONE.match(line):
                    add(line, 0 if current["subsections"] else -1)
                continue
        headnote = ""
        if current is None or not line or GONE.match(line):
            continue
        # A heading inside a section (a form's title, say) stays with the section's text.
        for _, words in pending:
            add(f"**{words}**", -1)
        pending = []
        if css == "subsection":
            in_definition = False
        offset = 0 if current["subsections"] else 1
        if css in DEPTH:
            depth = DEPTH[css] - offset
            if css in ("definition", "firstdef"):
                in_definition = True
            elif in_definition and DEPTH[css] >= 1 and css not in DEFINITION_PARTS:
                depth += 1
            add(line, max(depth, 0))
        elif css in CONTINUED:
            depth = CONTINUED[css] - offset
            current["lines"].append(line if depth < 0 else "  " * (depth + 1) + line)
        elif css in PLAIN or css == "section":
            add(line, -1)
    kept = [(item[0], Group(item[1])) if isinstance(item, tuple) else (None, Section(item["sid"], item["heading"], item["lines"], f"{cite_prefix}, s. {item['sid']}", item["url"]))
            for item in items if isinstance(item, tuple) or item["lines"]]
    out = []
    for i, (level, item) in enumerate(kept):
        if isinstance(item, Group):
            # A heading stays only when a section comes before the next heading at its level or above.
            following = next((x for lv, x in kept[i + 1:] if isinstance(x, Section) or lv <= level), None)
            if not isinstance(following, Section):
                continue
        out.append(item)
    return out


def build(source, out):
    """Converts every statute JSON in source/statute into the shared format in out; returns the manifest."""
    source = Path(source)
    corpus = Corpus(out, "ca-on", "Ontario law", SOURCE)
    rows = json.loads((source / "index.json").read_text(encoding="utf-8"))
    skipped = []
    for row in sorted(rows, key=lambda r: r["title"].lower()):
        code = row["alias"].split("/", 1)[1]
        path = source / "statute" / f"{code}.json"
        if not path.exists():
            skipped.append(code)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        title = text(data.get("title") or row["title"]).strip(" ,")
        url = f"{SITE}/laws/statute/{code}"
        items = statute_items(data.get("content", ""), title, url)
        if not any(isinstance(i, Section) for i in items):
            skipped.append(code)
            continue
        act = text((data.get("actName") or {}).get("en", "")) or row["act"]
        label = title[len(act):].strip(" ,") if act and title.startswith(act) else title
        year = re.search(r"\b(1[89]\d\d|20\d\d)\b", label)
        meta = {"title": title, "code": code, "citation": label, "source": url,
                "consolidated": text((data.get("comments") or {}).get("consolidationPeriod", "")),
                "copyright": f"© King's Printer for Ontario, {year.group(1)}" if year else "© King's Printer for Ontario"}
        corpus.add(f"statutes/{code}", title, meta, items, label=label, extent="Ontario")
    return corpus.finish({"skipped": skipped, "attribution": ATTRIBUTION})


SAMPLES = [
    ("Residential Tenancies Act, 2006, S.O. 2006, c. 17, s. 106", "the lesser of the amount of rent for one rent period and the amount of rent for one month"),
    ("Employment Standards Act, 2000, S.O. 2000, c. 41, s. 5", "shall contract out of or waive an employment standard"),
]
MIN_SECTIONS = 22800
