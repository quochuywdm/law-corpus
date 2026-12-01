"""The output every jurisdiction shares: Markdown law files, citations.json, INDEX/ and manifest.json.

A law file has YAML frontmatter, a `# Title` line, group headings as bold lines, and one block per section that starts with `## § <SID>` (optionally ` — <heading>`).
A block runs to the next `## § ` line or the end of the file, so a reader can find a section's exact text from its SID alone.
"""
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

# Long Acts and chapters are split so one Read shows a useful slice and each file stays small.
MAX_LINES = 1500
SECTION_MARK = "## § "
SID_SEPARATOR = " — "
# Claude Code will not Read a path that looks like a Windows short name (PROGRA~1), a stream (a:b), "..." or a name ending in a dot or space, so the runner could never cite such a file.
UNSAFE_NAME = re.compile(r"~\d|:|\.\.\.|[ .]$")
SPACES = re.compile(r"[ \t   ]+")


@dataclass
class Section:
    sid: str
    heading: str
    body: list
    cite: str
    url: str


@dataclass
class Group:
    text: str


@dataclass
class Corpus:
    """One jurisdiction's output folder, filled document by document and closed with finish()."""

    out: Path
    jurisdiction: str
    title: str
    source: str
    citations: dict = field(default_factory=dict)
    documents: list = field(default_factory=list)
    sections: int = 0

    def __post_init__(self):
        self.out = Path(self.out)
        if self.out.exists() and any(self.out.iterdir()):
            raise SystemExit(f"{self.out} is not empty")
        self.out.mkdir(parents=True, exist_ok=True)

    def add(self, stem, title, front, items, label="", extent=""):
        """Writes one Act or chapter, split into parts when long; returns how many sections it holds."""
        if UNSAFE_NAME.search(stem):
            raise ValueError(f"{stem}: Claude Code will not Read a file with this name")
        items = unique_sids(items)
        parts = split(items)
        paths = []
        index_rows = []
        for number, part in enumerate(parts, 1):
            rel = f"{stem}.md" if len(parts) == 1 else f"{stem}-p{number:02d}.md"
            heading = title if len(parts) == 1 else f"{title} (part {number} of {len(parts)})"
            lines = frontmatter({**front, "part": number, "parts": len(parts)}) + [f"# {heading}", ""]
            for item in part:
                if isinstance(item, Group):
                    lines += [f"**{one_line(item.text)}**", ""]
                else:
                    lines += section_lines(item)
                    self.citations[f"{rel}#{item.sid}"] = {"cite": item.cite, "url": item.url}
                    index_rows.append((item.sid, item.heading, rel))
            path = self.out / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
            paths.append(rel)
        count = sum(1 for item in items if isinstance(item, Section))
        self.sections += count
        self.documents.append({"stem": stem, "title": title, "label": label, "extent": extent, "files": paths, "sections": count, "rows": index_rows})
        return count

    def finish(self, extra=None):
        """Writes citations.json, the INDEX and manifest.json; returns the manifest."""
        (self.out / "citations.json").write_text(json.dumps(self.citations, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index = self.out / "INDEX"
        (index / "sections").mkdir(parents=True, exist_ok=True)
        rows = ["# Contents", "", "One line per Act or code: title | label | extent | sections | first file | section list.", ""]
        for doc in sorted(self.documents, key=lambda d: natural(d["title"])):
            listing = f"INDEX/sections/{doc['stem'].replace('/', '-')}.md"
            rows.append(" | ".join([doc["title"], doc["label"], doc["extent"], str(doc["sections"]), doc["files"][0], listing]))
            body = [f"# {doc['title']}", "", "section | heading | file", ""]
            body += [f"{sid} | {one_line(heading)} | {rel}" for sid, heading, rel in doc["rows"]]
            (self.out / listing).write_text("\n".join(body) + "\n", encoding="utf-8")
        (index / "contents.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
        manifest = {
            "jurisdiction": self.jurisdiction,
            "title": self.title,
            "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "source": self.source,
            "documents": len(self.documents),
            "sections": self.sections,
            "files": sum(len(d["files"]) for d in self.documents),
            **(extra or {}),
        }
        (self.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return manifest


def one_line(text):
    return SPACES.sub(" ", (text or "").replace("\n", " ")).strip()


def clean_sid(sid):
    """A SID is one line and never holds the separator the runner splits headings on."""
    return one_line(sid).replace(SID_SEPARATOR, " - ")


def section_lines(section):
    head = SECTION_MARK + section.sid + (SID_SEPARATOR + one_line(section.heading) if section.heading else "")
    body = list(section.body)
    while body and not body[-1].strip():
        body.pop()
    return [head, ""] + body + [""]


def unique_sids(items):
    """Two blocks with one SID would make a citation ambiguous, so later ones get " (2)", " (3)"."""
    seen = {}
    result = []
    for item in items:
        if isinstance(item, Section):
            sid = clean_sid(item.sid)
            seen[sid] = seen.get(sid, 0) + 1
            if seen[sid] > 1:
                sid = f"{sid} ({seen[sid]})"
            item = Section(sid, item.heading, item.body, item.cite, item.url)
        result.append(item)
    return result


def split(items):
    """Parts of at most MAX_LINES lines, cut only before a group or a section; a part never ends on a group heading."""
    parts, current, size = [], [], 0
    for item in items:
        length = 2 if isinstance(item, Group) else len(section_lines(item))
        has_section = any(isinstance(i, Section) for i in current)
        if current and has_section and size + length > MAX_LINES:
            # Move trailing group headings to the new part, where their sections are.
            carry = []
            while current and isinstance(current[-1], Group):
                carry.insert(0, current.pop())
            parts.append(current)
            current, size = carry, 2 * len(carry)
        current.append(item)
        size += length
    if current:
        parts.append(current)
    return parts or [[]]


def frontmatter(values):
    lines = ["---"]
    for key, value in values.items():
        if value is None or value == "":
            continue
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    return lines + ["---", ""]


def natural(text):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", text or "")]


def section_block(text, sid):
    """The lines of one section's block in a law file, or None; the same rule the runner uses."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith(SECTION_MARK):
            this = line[len(SECTION_MARK):].split(SID_SEPARATOR, 1)[0].strip()
            if start is not None:
                return "\n".join(lines[start:i])
            if this == sid:
                start = i
    return "\n".join(lines[start:]) if start is not None else None


def check(out, samples, min_sections):
    """Fails the build when the corpus is too small or a known section is missing or wrong, so a broken source never replaces a good corpus."""
    out = Path(out)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    problems = []
    if manifest["sections"] < min_sections:
        problems.append(f"only {manifest['sections']} sections, expected at least {min_sections}")
    citations = json.loads((out / "citations.json").read_text(encoding="utf-8"))
    for cite, snippet in samples:
        keys = [k for k, v in citations.items() if v["cite"] == cite]
        if not keys:
            problems.append(f"missing {cite}")
            continue
        rel, sid = keys[0].split("#", 1)
        block = section_block((out / rel).read_text(encoding="utf-8"), sid) or ""
        if one_line(snippet).lower() not in one_line(block).lower():
            problems.append(f"{cite}: text does not contain {snippet!r}")
    return problems
