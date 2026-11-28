"""Code of Alabama 1975 from ALISON, the Legislature's site (alison.legislature.state.al.us/code-of-alabama), through the GraphQL API its pages call.

One query (codeOfAlabamaTitles) returns the whole outline as one string: rows split by "∫", fields by "†" (codeId, label, section range); the site's print query (CodeOfAlabamaPrintContent) then returns every section of one chapter, with catchLine, HTML content and a separate history field that is left out.
Most titles split into chapters; Title 7 (Commercial Code) splits into articles, and Titles 11 and 22 have subtitles, labelled "Title 1 …" with a section range. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import AGENT, text

SITE = "https://alison.legislature.state.al.us"
GRAPHQL = SITE + "/graphql"
SOURCE = "https://alison.legislature.state.al.us/code-of-alabama (Alabama Legislature, ALISON)"
OUTLINE_QUERY = "query codeOfAlabamaTitles { titles: codeOfAlabamaTitles }"
PRINT_QUERY = """query CodeOfAlabamaPrintContent($include: [ID!]) {
  sections: codesOfAlabama(where: { type: { eq: Section } }, include: $include, includeAllVersions: true) {
    data { displayId catchLine effectiveDate supersessionDate content }
  }
}"""
ROW, FIELD = "∫", "†"
GONE = re.compile(r"^\(?(Repealed|Reserved|Renumbered|Transferred|Expired|Deleted)\b", re.IGNORECASE)
# How deep each heading kind sits in a chapter; a heading covers what follows it up to the next heading as high or higher.
RANK = {"Article": 1, "Part": 2, "Subpart": 3, "Division": 4}
BLOCK_END = re.compile(r"</p>|</tr>|</li>|</div>|</h\d>|<br\s*/?>", re.IGNORECASE)


def post(query, variables=None, delay=1.0, tries=3):
    """One GraphQL call; network errors and GraphQL errors are retried, then raised."""
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    last = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(GRAPHQL, data=body, headers={"User-Agent": AGENT, "Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=300) as response:
                answer = json.loads(response.read())
            time.sleep(delay)
            if answer.get("errors") or not answer.get("data"):
                raise ValueError(str(answer.get("errors"))[:300])
            return answer
        except Exception as error:
            last = error
            time.sleep(5 * (attempt + 1))
    raise last


def outline_rows(outline):
    """(codeId, label, section range) for each row; the first two rows are an empty row and the field names."""
    rows = []
    for raw in outline.split(ROW):
        fields = raw.split(FIELD) + ["", ""]
        if fields[0].strip().isdigit():
            rows.append((fields[0].strip(), fields[1].strip(), fields[2].strip()))
    return rows


def documents(rows):
    """[{codeId, title, label, rows}] for each chapter, or each article in a title split into articles."""
    docs, title, unit = [], None, None
    for code_id, label, span in rows:
        kind = label.split(" ", 1)[0]
        if kind == "Title":
            # Subtitles are labelled "Title 1 …" too, but only they carry a section range.
            if not span:
                title, unit = label, None
            continue
        if title is None:
            continue
        if unit is None and kind != "Section":
            unit = kind
        if kind == unit:
            docs.append({"codeId": code_id, "title": title, "label": label, "rows": []})
        elif docs:
            docs[-1]["rows"].append((code_id, label))
    return docs


def fetch_one(dest, code_id):
    target = dest / f"chapter-{code_id}.json"
    if target.exists():
        return
    try:
        answer = post(PRINT_QUERY, {"include": [code_id]})
    except Exception as error:
        print(f"chapter {code_id}: {error}")
        return
    target.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")


def fetch(dest, workers=2):
    """About 1,550 requests (the 4.5 MB outline, then one per chapter); 20 to 40 minutes with 2 workers."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    outline = dest / "outline.json"
    if not outline.exists():
        outline.write_text(json.dumps(post(OUTLINE_QUERY), ensure_ascii=False), encoding="utf-8")
    rows = outline_rows(json.loads(outline.read_text(encoding="utf-8"))["data"]["titles"])
    codes = [doc["codeId"] for doc in documents(rows)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda code_id: fetch_one(dest, code_id), codes))


def content_lines(fragment):
    fragment = re.sub(r"<!--.*?-->", "", fragment or "", flags=re.DOTALL)
    fragment = re.sub(r"</t[dh]>", " ", fragment, flags=re.IGNORECASE)
    return [line for line in (text(piece) for piece in BLOCK_END.split(fragment)) if line]


def section_of(entry, today):
    """A Section, or None for a repealed number or a version that is no longer in force."""
    ended = (entry.get("supersessionDate") or "")[:10]
    if ended and ended <= today:
        return None
    lines = content_lines(entry.get("content"))
    if not lines or all(GONE.match(line) for line in lines):
        return None
    sid = entry["displayId"]
    heading = re.sub(r"\.$", "", (entry.get("catchLine") or "").strip())
    start = (entry.get("effectiveDate") or "")[:10]
    url = f"{SITE}/code-of-alabama?section={sid}" + (f"&version={start}" if start else "")
    return Section(sid, heading, lines, f"Ala. Code § {sid}", url)


def tidy(items):
    """Drops headings with no section under them, such as a repealed article, so no heading heads the wrong text."""
    out = []
    for i, item in enumerate(items):
        if isinstance(item, Group):
            rank = RANK.get(item.text.split(" ")[0], 5)
            for following in items[i + 1:]:
                if isinstance(following, Section) or RANK.get(following.text.split(" ")[0], 5) <= rank:
                    break
            else:
                following = None
            if not isinstance(following, Section):
                continue
        out.append(item)
    return out


def number_and_name(label):
    """Splits "Chapter 9A Uniform Residential Landlord and Tenant Act." into ("9A", "Uniform Residential …")."""
    parts = label.rstrip(".").split(" ", 2)
    return (parts[1] if len(parts) > 1 else ""), (parts[2] if len(parts) > 2 else "")


def build(source, out):
    corpus = Corpus(out, "us-al", "Alabama law", SOURCE)
    source = Path(source)
    rows = outline_rows(json.loads((source / "outline.json").read_text(encoding="utf-8"))["data"]["titles"])
    today = time.strftime("%Y-%m-%d", time.gmtime())
    stems = set()
    for doc in documents(rows):
        path = source / f"chapter-{doc['codeId']}.json"
        if not path.exists():
            continue
        entries = json.loads(path.read_text(encoding="utf-8"))["data"]["sections"]["data"]
        by_id = {}
        for entry in entries:
            by_id.setdefault(entry["displayId"], []).append(entry)
        # The outline gives the order and the article, part and division headings; the print answer gives the text.
        raw = []
        for _, label in doc["rows"]:
            if label.startswith("Section "):
                raw += by_id.pop(label.split(" ")[1], [])
            else:
                raw.append(Group(label.rstrip(".")))
        raw += [entry for left in by_id.values() for entry in left]
        items = []
        for item in raw:
            item = item if isinstance(item, Group) else section_of(item, today)
            if item is not None:
                items.append(item)
        items = tidy(items)
        if not any(isinstance(i, Section) for i in items):
            continue
        title, title_name = number_and_name(doc["title"])
        number, name = number_and_name(doc["label"])
        unit = doc["label"].split(" ", 1)[0]
        stem = f"title-{title}/{'art' if unit == 'Article' else 'ch'}-{number}"
        if stem in stems:
            stem += f"-{doc['codeId']}"
        stems.add(stem)
        doc_title = f"Code of Alabama Title {title}" + (f" ({title_name})" if title_name else "") + f", {unit} {number}" + (f". {name}" if name else "")
        meta = {"title": doc_title, "title_number": title, "chapter": number, "source": f"{SITE}/code-of-alabama"}
        corpus.add(stem, doc_title, meta, items, label=f"Title {title} {unit} {number}", extent="Alabama")
    return corpus.finish({"attribution": "Code of Alabama 1975, from the Alabama Legislature's ALISON site (alison.legislature.state.al.us)."})


SAMPLES = [
    ("Ala. Code § 1-1-1", "The following words, whenever they appear in this code"),
    ("Ala. Code § 2-2-2", "The commissioner shall be a person of good moral character"),
]
# The outline lists 49,270 section rows, 1,548 of them labelled repealed; sampled chapters suggest about 45,000 have text (Vaquill-AI/open-us-law counted 45,984), and 70% of that is 31,500.
MIN_SECTIONS = 31500
