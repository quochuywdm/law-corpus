"""States with no official source that answers, read from RegLab's copy of Justia's 2023 codes (huggingface.co/datasets/reglab/statecodes, MIT licence, Stanford RegLab).

Each row is one section: url (its law.justia.com page), state, path ("Justia›…›2023 CODE OF GEORGIA›Title 16 - CRIMES AND OFFENSES (§§ …)›Chapter 5 - …›Section 16-5-1 - Murder") and content.
In content Justia's links and subsection letters sit on lines of their own, so they are joined back into their sentences; history notes at the end and New Mexico's annotations are left out.
The copy is the 2023 edition and never changes, so these sets are built once; a state goes back to its own builder when an official source answers (New York with NY_API_KEY, Indiana and West Virginia when their sites answer GitHub).
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from ..fmt import Corpus, Group, Section, natural, one_line
from . import ny
from .common import get, title_case

REVISION = "b4e329346a7ea53347324b2b85cdeaaa64922fe6"
SHARD = "https://huggingface.co/datasets/reglab/statecodes/resolve/" + REVISION + "/all_codes/train-{n:05d}-of-00009.parquet"
SOURCE = "https://huggingface.co/datasets/reglab/statecodes (RegLab's copy of the 2023 state codes on law.justia.com)"

# code: (dataset state, state, name of the code, citation, files holding the state's rows at REVISION, minimum sections, known sections).
# The minimums are about 85% of what the 2023 copy gave on 30/11/2026.
STATES = {
    "ga": ("GA", "Georgia", "Official Code of Georgia", "O.C.G.A. § {sid}", [1, 8], 24000, [
        ("O.C.G.A. § 16-5-1", "commits the offense of murder when he unlawfully and with malice aforethought"),
        ("O.C.G.A. § 44-7-34", "security deposit"),
    ]),
    "tn": ("TN", "Tennessee", "Tennessee Code", "Tenn. Code Ann. § {sid}", [7, 8], 28000, [
        ("Tenn. Code Ann. § 39-13-202", "premeditated and intentional killing of another"),
        ("Tenn. Code Ann. § 66-28-301", "security deposit"),
    ]),
    "ar": ("AR", "Arkansas", "Arkansas Code", "Ark. Code Ann. § {sid}", [0, 8], 30000, [
        ("Ark. Code Ann. § 5-10-102", "With a purpose of causing the death of another person"),
        ("Ark. Code Ann. § 18-16-305", "held by the landlord as security shall be returned to the tenant"),
    ]),
    "ms": ("MS", "Mississippi", "Mississippi Code", "Miss. Code Ann. § {sid}", [4, 8], 23000, [
        ("Miss. Code Ann. § 97-3-19", "The killing of a human being without the authority of law"),
        ("Miss. Code Ann. § 89-8-21", "security deposit"),
    ]),
    "nm": ("NM", "New Mexico", "New Mexico Statutes", "N.M. Stat. Ann. § {sid}", [4, 5, 8], 23000, [
        ("N.M. Stat. Ann. § 30-2-1", "killing of one human being by another without lawful justification or excuse"),
        ("N.M. Stat. Ann. § 47-8-18", "deposit"),
    ]),
    "wv": ("WV", "West Virginia", "West Virginia Code", "W. Va. Code § {sid}", [8], 21000, [
        ("W. Va. Code § 61-2-1", "Murder by poison, lying in wait"),
        ("W. Va. Code § 37-6A-2", "security deposit"),
    ]),
    "in": ("IN", "Indiana", "Indiana Code", "Ind. Code § {sid}", [2, 8], 62000, [
        ("Ind. Code § 35-42-1-1", "knowingly or intentionally kills another human being"),
        ("Ind. Code § 32-31-3-12", "security deposit"),
    ]),
    "ny": ("NY", "New York", "New York", "", [5, 8], 31000, [
        ("N.Y. Penal Law § 125.25", "intent to cause the death of another person"),
        ("N.Y. Gen. Oblig. Law § 7-108", "security"),
    ]),
}

RANGE = re.compile(r"\s*\(§§?[^)]*\)\s*$")
LEAF = [
    re.compile(r"^Section\s+(\S+?)\s+-\s+(.*)$"),
    re.compile(r"^§\s*(\S+?)\.\s+(.*)$"),
    re.compile(r"^(\S+?)\s+-\s+(.*)$"),
    re.compile(r"^(\S+?)\.\s+(.*)$"),
]
KIND = re.compile(r"^((?:Title|Subtitle|Chapter|Subchapter|Article|Subarticle|Part|Subpart|Division|Subdivision)\s+[0-9A-Za-z.\-]+?)\.?(?:\s+-\s+|\.\s+|\s+)(.+)$")
MARKERS = re.compile(r"(?:(?:\([A-Za-z0-9]{1,5}\)|[A-Za-z0-9]{1,4}\.)\s*)+")
MARKER_START = re.compile(r"^(?:\([A-Za-z0-9]{1,5}\)|[A-Za-z0-9]{1,4}\.)\s")
PUNCT_START = re.compile(r"^[,.;:)\]]")
SUBSECTION = re.compile(r"(?:\([A-Za-z0-9]{1,5}\))+")
CITE_START = re.compile(r"^\d+[A-Za-z]?[\-.:]\d")
JOINER = re.compile(r"^(?:[-–—]|(?:And )?[Pp]rovided(?:,? (?:further|however|also))?,?|And,)$")
OPENING = re.compile(r"^\*?\s*(?:§+|Sec\.|Section|Rule)\s*([0-9][0-9A-Za-z.\-]*?)\.(?:\s+|$)(.*)$")
NOTES_START = re.compile(r"^(History:|ANNOTATIONS$)")
HISTORY = re.compile(r"^(Init\. Meas\.|Rev\. Stat\.|Pope's Dig|A\.S\.A\.|C\. & M\. Dig|Amended by|Added by|Repealed by|Repealed and|Redesignated|Renumbered by|Transferred by|Acts,? \d|Acts of \d|Code \d{4}|Codes,|Laws,|Laws \d{4}|T\.C\.A\.|Shannon's|As added|As amended|Formerly[: ]|\[Pre-|Ga\. L\.|Sources?:)")
# "Emergency Tenant Protection Act 576/74" ends in its chapter and year of enactment.
UNCONSOLIDATED_CHAPTER = re.compile(r"\s*(?:Ch\.\s*)?\d+/\d+(?:\s+\d+/\d+)*\s*$|(?<=Act)\d+/\d+$")
GONE = re.compile(r"\[?\b(Repealed|Reserved|Expired|Transferred|Renumbered|Superseded|Omitted)\b", re.IGNORECASE)


def arrow():
    """pyarrow for reading the parquet files; the Actions Python has only the standard library, so it is installed on first use."""
    try:
        import pyarrow.parquet as parquet
    except ImportError:
        target = Path(tempfile.gettempdir()) / "lawcorpus-pyarrow"
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target), "pyarrow"], check=True)
        sys.path.insert(0, str(target))
        import pyarrow.parquet as parquet
    return parquet


def leaf(label, url):
    """(SID, heading) from the last part of a row's path; the URL's last part when no pattern fits."""
    label = one_line(label)
    for pattern in LEAF:
        match = pattern.match(label)
        if match:
            return match.group(1).rstrip("."), match.group(2).strip().rstrip(".")
    return url.rstrip("/").rsplit("/", 1)[-1].replace("section-", ""), label


def group_name(label):
    """"Chapter 5 - CRIMES AGAINST THE PERSON (§§ 16-5-1 — 16-5-110)" → "Chapter 5. Crimes Against the Person"."""
    label = RANGE.sub("", one_line(label))
    match = KIND.match(label)
    if not match:
        return title_case(label) if label.isupper() else label
    name = match.group(2).strip()
    return f"{match.group(1)}. {title_case(name) if name.isupper() else name}"


def in_brackets(label):
    """"Chapter 5 - CRIMES AGAINST THE PERSON" → "Chapter 5 (Crimes Against the Person)", for document titles."""
    name = group_name(label)
    head, _, rest = name.partition(". ")
    return f"{head} ({rest})" if rest and KIND.match(RANGE.sub("", one_line(label))) else name


def doc_depth(containers):
    """How many containers make one file: down to the first chapter below the top, else the first article, else two levels."""
    for kind in ("Chapter", "Article"):
        for i, label in enumerate(containers[1:], 1):
            if label.startswith(kind):
                return i + 1
    return min(2, len(containers))


def lines_of(content, soft_wraps):
    """The section's paragraphs, with links, subsection letters and stray punctuation joined back into their sentences."""
    if soft_wraps:
        # New York's text keeps the printed line breaks as "\r\n"; a bare "\n" starts a paragraph.
        content = re.sub(r"\r\n[ \t]*", " ", content)
    out = []
    glue = False
    for line in content.replace("\r", "").split("\n"):
        line = one_line(line)
        if not line:
            continue
        open_end = out and not out[-1].endswith((".", ":", ";"))
        follows = open_end and not MARKER_START.match(line) and (line[:1].islower() or CITE_START.match(line))
        if out and (PUNCT_START.match(line) or (open_end and SUBSECTION.fullmatch(line) and out[-1][-1:].isdigit())):
            out[-1] += line
        elif out and (glue or follows or JOINER.match(line)):
            out[-1] += " " + line
        else:
            out.append(line)
        # A link like "18-16-305" can lose its "(b)" to the next line, and "(a)", "§", a dash or West Virginia's "Provided" stand alone where a link or italics began.
        glue = bool(MARKERS.fullmatch(out[-1]) or JOINER.match(line)) or out[-1].endswith("§")
    return out


def body_of(content, sid, heading, soft_wraps):
    lines = lines_of(content, soft_wraps)
    for i, line in enumerate(lines):
        if NOTES_START.match(line):
            lines = lines[:i]
            break
    while lines and HISTORY.match(lines[-1]):
        lines.pop()
    if lines:
        opening = OPENING.match(lines[0])
        # "§ 101. Short title. This chapter…" and "Sec. 1. Citation. The Indiana Code…" repeat the number and heading.
        if opening and sid.endswith(opening.group(1)):
            rest = opening.group(2).strip()
            # The path's heading may be cut short, so the repeat runs to the next full stop; in Indiana's '"Fund", for purposes of…' the heading is part of the sentence and stays.
            repeat = re.match(r"[^.]{0,40}\.(?:\s|$)", rest[len(heading):]) if heading and rest.lower().startswith(heading.lower()) else None
            if repeat:
                rest = rest[len(heading) + repeat.end():].strip()
            lines = ([rest] if rest else []) + lines[1:]
    return lines


def gone(heading, lines):
    if re.search(r"\[(Repealed|Reserved|Expired|Transferred|Renumbered|Superseded|Omitted)", heading, re.IGNORECASE):
        return True
    return not lines or (len(lines) <= 2 and bool(GONE.match(lines[0])))


def whole_law_sections(content, law_id):
    """New York's unconsolidated laws that Justia shows as one page, cut at each "§ 4." paragraph; a law with no such paragraph stays one block."""
    sections = []
    for line in lines_of(content, True):
        opening = OPENING.match(line)
        if opening:
            rest = opening.group(2).strip()
            heading = re.match(r"([^.]{1,100})\.(?:\s|$)", rest)
            sections.append([opening.group(1), heading.group(1) if heading else "", [rest[heading.end():].strip()] if heading and rest[heading.end():].strip() else ([] if heading else [rest])])
        elif sections:
            sections[-1][2].append(line)
    if not sections:
        return [(law_id, "", lines_of(content, True))]
    # "§ 4. The emergency tenant protection act … is hereby enacted to read as follows" wraps the act's own § 1, § 2…; the wrapper is dropped so § 4 means the act's § 4.
    first = next((i for i, section in enumerate(sections) if section[0] == "1"), 0)
    if first <= 2:
        sections = sections[first:]
    return [(sid, heading, lines) for sid, heading, lines in sections if lines and not gone(heading, lines)]


def url_parts(url):
    """"https://law.justia.com/codes/georgia/title-16/chapter-5/section-16-5-1/" → ["title-16", "chapter-5", "section-16-5-1"]."""
    return [p for p in url.split("/codes/", 1)[-1].split("/") if p][1:]


class State:
    """One state's builder, used by build.py and fetch.py like a module."""

    __file__ = __file__

    def __init__(self, code):
        self.code = code
        self.abbr, self.state, self.name, self.cite, self.shards, self.MIN_SECTIONS, self.SAMPLES = STATES[code]

    def fetch(self, dest):
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        rows_file = dest / "rows.jsonl"
        if rows_file.exists():
            return
        parquet = arrow()
        seen = set()
        part = dest / "rows.part"
        with part.open("w", encoding="utf-8") as out:
            for n in self.shards:
                shard = dest / f"shard-{n}.parquet"
                get(SHARD.format(n=n), shard, delay=1)
                table = parquet.read_table(shard, columns=["url", "state", "path", "content"], filters=[("state", "=", self.abbr)])
                for row in table.to_pylist():
                    if row["url"] not in seen:
                        seen.add(row["url"])
                        out.write(json.dumps(row, ensure_ascii=False) + "\n")
                shard.unlink()
        print(f"{self.abbr}: {len(seen)} rows from reglab/statecodes at {REVISION[:8]}")
        if len(seen) < self.MIN_SECTIONS:
            raise SystemExit(f"only {len(seen)} rows for {self.abbr}")
        part.rename(rows_file)

    def citation(self, containers, sid):
        if self.code != "ny":
            return self.cite.format(sid=sid)
        law_id, _, name = one_line(containers[0]).partition(" - ")
        return ny.cite(law_id.strip(), name.strip(), sid)

    def labels(self, containers, form):
        labels = [form(label) for label in containers]
        if self.code == "ny":
            labels[0] = ny.law_name(one_line(containers[0]).partition(" - ")[2])
        return labels

    def doc_title(self, containers):
        labels = self.labels(containers, in_brackets)
        return f"New York {', '.join(labels)}" if self.code == "ny" else f"{self.name} " + ", ".join(labels)

    def build(self, source, out):
        corpus = Corpus(out, f"us-{self.code}", f"{self.state} law", SOURCE)
        docs, whole = {}, []
        with (Path(source) / "rows.jsonl").open(encoding="utf-8") as rows:
            for line in rows:
                row = json.loads(line)
                parts = row["path"].split("›")[5:]
                if len(parts) == 1 and self.code == "ny":
                    whole.append((parts[0], row))
                if len(parts) < 2:
                    continue
                containers = parts[:-1]
                depth = doc_depth(containers)
                pieces = url_parts(row["url"])
                stem = "/".join(pieces[:depth]) if len(pieces) == len(parts) else "/".join(re.sub(r"[^a-z0-9]+", "-", RANGE.sub("", c).lower()).strip("-") for c in containers[:depth])
                state_page = row["url"].split("/codes/", 1)[0] + "/codes/" + row["url"].split("/codes/", 1)[-1].split("/")[0] + "/"
                doc = docs.setdefault(stem, {"containers": containers[:depth], "url": state_page + stem + "/", "rows": []})
                doc["rows"].append((containers[depth:], parts[-1], row))
        for stem in sorted(docs, key=natural):
            doc = docs[stem]
            items, last = [], []
            for below, label, row in doc["rows"]:
                sid, heading = leaf(label, row["url"])
                lines = body_of(row["content"], sid, heading, self.code == "ny")
                if gone(label, lines):
                    continue
                below = [RANGE.sub("", one_line(c)) for c in below]
                first_change = next((k for k in range(len(below)) if k >= len(last) or last[k] != below[k]), len(below))
                items += [Group(group_name(c)) for c in below[first_change:]]
                last = below
                items.append(Section(sid, heading, lines, self.citation(doc["containers"], sid), row["url"]))
            if not any(isinstance(i, Section) for i in items):
                continue
            title = self.doc_title(doc["containers"])
            meta = {"title": title, "edition": "2023", "source": doc["url"]}
            corpus.add(stem, title, meta, items, label=", ".join(self.labels(doc["containers"], group_name)), extent=self.state)
        for label, row in whole:
            law_id, _, name = one_line(label).partition(" - ")
            name = ny.law_name(UNCONSOLIDATED_CHAPTER.sub("", name))
            items = [Section(sid, heading, lines, ny.cite(law_id, name, sid), row["url"]) for sid, heading, lines in whole_law_sections(row["content"], law_id)]
            title = f"New York {name}"
            corpus.add(law_id.lower(), title, {"title": title, "edition": "2023", "source": row["url"]}, items, label=name, extent=self.state)
        note = f"{self.name}, 2023 edition as shown on law.justia.com, from RegLab's reglab/statecodes dataset (MIT); not the official code, and laws passed since 2023 are missing."
        return corpus.finish({"attribution": note, "edition": "2023"})
