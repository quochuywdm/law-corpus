"""Maryland Code from the General Assembly's statute files (mgaleg.maryland.gov).

The site serves each of the 36 subject Articles as one HTML file, /<session>/Statute_Web/<code>/<code>.html, next to the PDF that /mgawebsite/api/Laws/GetArticleLink names; sections are "§8–203." lines followed by <br><br> paragraphs, with no catchlines and no history notes.
A section in two versions repeats its number with a note such as "IN EFFECT" or "// EFFECTIVE JUNE 30, 2027 … //"; both are kept, the note as the heading. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import json
import re
from pathlib import Path

from ..fmt import Corpus, Section
from .common import get, text, title_case

SITE = "https://mgaleg.maryland.gov"
API = SITE + "/mgawebsite/api/Laws"
SOURCE = "https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes (Maryland General Assembly)"
# Statute Articles have codes like "grp"; the Constitution's rows ("c0", "c11a") share the list and are left out.
ARTICLE_CODE = re.compile(r"^g[a-z]{2,3}$")
# Maryland's own citation form names the Article by its short name: "Md. Code, Real Prop. § 8-203".
ABBREVIATIONS = {
    "gag": "Agric.", "gab": "Alc. Bev. & Cannabis", "gbo": "Bus. Occ. & Prof.", "gbr": "Bus. Reg.",
    "gcl": "Com. Law", "gca": "Corps. & Ass'ns", "gcs": "Corr. Servs.", "gcj": "Cts. & Jud. Proc.",
    "gcr": "Crim. Law", "gcp": "Crim. Proc.", "gec": "Econ. Dev.", "ged": "Educ.", "gel": "Elec. Law",
    "gen": "Env't", "get": "Est. & Trusts", "gfl": "Fam. Law", "gfi": "Fin. Inst.", "ggp": "Gen. Provis.",
    "ghg": "Health-Gen.", "gho": "Health Occ.", "ghs": "Hous. & Cmty. Dev.", "ghu": "Hum. Servs.",
    "gin": "Ins.", "gle": "Lab. & Empl.", "glu": "Land Use", "glg": "Local Gov't", "gnr": "Nat. Res.",
    "gps": "Pub. Safety", "gpu": "Pub. Util.", "grp": "Real Prop.", "gsf": "State Fin. & Proc.",
    "gsg": "State Gov't", "gsp": "State Pers. & Pens.", "gtg": "Tax-Gen.", "gtp": "Tax-Prop.", "gtr": "Transp.",
}
# "§8–203." or "§11–114.3.    NOT IN EFFECT"; titles may be "7.5" or "11B", and some numbers have two dashes ("3–2A–01").
HEAD = re.compile(r"^§\s*(\d+(?:\.\d+)?[A-Z]*(?:[–-][0-9A-Z.]+)+?)\.(?:\s+(.*))?$")
GONE = re.compile(r"^\(?(Repealed|Reserved|Expired|Transferred|Renumbered)\b", re.IGNORECASE)


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def articles():
    """[(code, name)] for the statute Articles, from the list the Statutes page loads."""
    rows = json.loads(get(API + "/GetArticles?enactments=false", delay=1.0))
    found = []
    for row in rows:
        code = (row.get("Value") or "").strip()
        if ARTICLE_CODE.match(code):
            found.append((code, (row.get("DisplayText") or code).split(" - (")[0].strip()))
    return found


def fetch(dest):
    """73 requests (the list, then a link and one HTML file per Article, about 80 MB in all); a few minutes."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    found = articles()
    (dest / "articles.json").write_text(json.dumps(dict(found), indent=1) + "\n", encoding="utf-8")
    for code, name in found:
        target = dest / f"{code}.html"
        if target.exists():
            continue
        try:
            # The link points at the Article's PDF in the current session folder; the HTML copy sits beside it.
            pdf = json.loads(get(f"{API}/GetArticleLink?articleCode={code}&enactments=false", delay=1.0))
            page = get(re.sub(r"\.pdf$", ".html", pdf, flags=re.IGNORECASE), delay=1.0)
        except Exception as error:
            print(f"{code} ({name}): {error}")
            continue
        if b"&sect;" in page:
            target.write_bytes(page)
        else:
            print(f"{code} ({name}): no sections in the HTML file")


def paragraph_text(fragment):
    # A single <br> inside a paragraph is a line break in a form or signature block, so it becomes a space.
    fragment = re.sub(r"<br\s*/?>|</t[dh]>", " ", fragment, flags=re.IGNORECASE)
    return text(fragment)


def article_sections(page, code, abbreviation):
    """Yields the Article's sections in page order."""
    page = re.sub(r"</tr>", "<br><br>", page, flags=re.IGNORECASE)
    current = None
    for raw in re.split(r"<br\s*/?>\s*<br\s*/?>", page):
        line = paragraph_text(raw)
        # Section heads start at the left margin; body paragraphs are indented with &nbsp;.
        match = HEAD.match(line) if raw.lstrip().startswith("&sect;") else None
        note = (match.group(2) or "").strip() if match else ""
        if match and note == note.upper():
            if current:
                yield current
            sid = match.group(1).replace("–", "-")
            heading = title_case(note.strip("/* ")) if note else ""
            url = f"{SITE}/mgawebsite/Laws/StatuteText?article={code}&section={sid}&enactments=false"
            current = Section(sid, heading, [], f"Md. Code, {abbreviation} § {sid}", url)
            continue
        if current and line:
            current.body.append(line)
    if current:
        yield current


def build(source, out):
    corpus = Corpus(out, "us-md", "Maryland law", SOURCE)
    source = Path(source)
    names = json.loads((source / "articles.json").read_text(encoding="utf-8"))
    for path in sorted(source.glob("g*.html")):
        code = path.stem
        name = names.get(code, code)
        abbreviation = ABBREVIATIONS.get(code, name)
        page = path.read_text(encoding="utf-8", errors="replace")
        titles = {}
        for section in article_sections(page, code, abbreviation):
            # Numbers left in the file only to say they were repealed carry no law.
            if not section.body or all(GONE.match(line) for line in section.body):
                continue
            titles.setdefault(section.sid.split("-")[0], []).append(section)
        for title in sorted(titles, key=natural):
            doc_title = f"Maryland Code, {name}, Title {title}"
            meta = {"title": doc_title, "article": name, "article_code": code, "title_number": title, "source": f"{SITE}/mgawebsite/Laws/Statutes"}
            corpus.add(f"{code}/title-{title}", doc_title, meta, titles[title], label=f"{name} Title {title}", extent="Maryland")
    return corpus.finish({"attribution": "Maryland Code, from the Maryland General Assembly (mgaleg.maryland.gov)."})


SAMPLES = [
    ("Md. Code, Real Prop. § 8-203", "may not impose a security deposit in excess of the equivalent of 1 month"),
    ("Md. Code, Real Prop. § 1-101", "includes conveyance, assignment, and transfer"),
]
# The Articles' section lists (GetSections) held 40,053 current sections on 28 November 2026; about 70% of that.
MIN_SECTIONS = 28000
