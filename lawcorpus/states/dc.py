"""District of Columbia Code from the DC Council's own XML (github.com/DCCouncil/law-xml-codified), which it publishes as public domain.

Each title's index.xml lists its chapters and includes one XML file per section; annotations (history and notes) are left out.
The newest publication branch is used, since the default branch is an old one.
"""
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from ..fmt import Corpus, Group, Section, one_line

REPO = "https://github.com/DCCouncil/law-xml-codified.git"
CODE = "us/dc/council/code"
NS = "{https://code.dccouncil.us/schemas/dc-library}"
XI = "{http://www.w3.org/2001/XInclude}include"
SOURCE = "https://code.dccouncil.gov (github.com/DCCouncil/law-xml-codified), public domain"


def fetch(dest):
    heads = subprocess.run(["git", "ls-remote", "--heads", REPO, "publication/*"], check=True, capture_output=True, text=True).stdout.split()
    branches = sorted(h.replace("refs/heads/", "") for h in heads if h.startswith("refs/heads/publication/"))
    branch = branches[-1]
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", branch, "--filter=blob:none", "--sparse", REPO, str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "sparse-checkout", "set", CODE], check=True)
    Path(dest, ".branch").write_text(branch + "\n")


def local(tag):
    return tag.replace(NS, "")


def words(elem):
    """Text of an element and its inline children, without nested numbered paragraphs."""
    parts = [elem.text or ""]
    for child in elem:
        if local(child.tag) not in ("para", "num", "heading", "annotations"):
            parts.append(words(child))
        parts.append(child.tail or "")
    return one_line("".join(parts))


def para_lines(elem, depth):
    lines = []
    num = elem.find(NS + "num")
    pieces = [one_line(num.text) if num is not None and num.text else ""]
    for child in elem:
        if local(child.tag) == "text":
            pieces.append(words(child))
    line = " ".join(p for p in pieces if p)
    if line:
        lines.append("  " * depth + "- " + line)
    for child in elem:
        if local(child.tag) == "para":
            lines += para_lines(child, depth + 1)
    return lines


def section(path):
    root = ET.parse(path).getroot()
    num = one_line(root.findtext(NS + "num") or "")
    heading = one_line(root.findtext(NS + "heading") or "").rstrip(".")
    body = []
    for child in root:
        tag = local(child.tag)
        if tag == "text":
            body.append(words(child))
        elif tag == "para":
            body += para_lines(child, 0)
    return Section(num, heading, body, f"D.C. Code § {num}", f"https://code.dccouncil.gov/us/dc/council/code/sections/{num}")


def walk(container, base, title_label, docs, current):
    """Collects (document title, items) per chapter; sections outside a chapter go to the title's own document."""
    for child in container:
        tag = local(child.tag)
        if child.tag == XI:
            target = (base / child.get("href")).resolve()
            if target.name == "index.xml":
                walk(ET.parse(target).getroot(), target.parent, title_label, docs, current)
            else:
                current[1].append(section(target))
        elif tag == "container":
            prefix = one_line(child.findtext(NS + "prefix") or "")
            num = one_line(child.findtext(NS + "num") or "")
            heading = one_line(child.findtext(NS + "heading") or "").rstrip(".")
            label = " ".join(p for p in (prefix, num) if p)
            if prefix.lower() == "chapter":
                doc = [f"D.C. Code {title_label}, {label}. {heading}", [], f"{title_label.split()[-1]}/ch-{num}"]
                docs.append(doc)
                walk(child, base, title_label, docs, doc)
            else:
                current[1].append(Group(f"{label}. {heading}" if label else heading))
                walk(child, base, title_label, docs, current)


def build(source, out):
    corpus = Corpus(out, "us-dc", "District of Columbia law", SOURCE)
    titles = Path(source) / CODE / "titles"
    for title_dir in sorted(titles.iterdir(), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)]):
        index = title_dir / "index.xml"
        if not index.exists():
            continue
        root = ET.parse(index).getroot()
        title_label = f"Title {one_line(root.findtext(NS + 'num') or title_dir.name)}"
        title_heading = one_line(root.findtext(NS + "heading") or "").rstrip(".")
        docs = []
        loose = [f"D.C. Code {title_label}. {title_heading}", [], f"{title_dir.name}/title"]
        walk(root, title_dir, title_label, docs, loose)
        for doc_title, items, stem in ([loose] if loose[1] else []) + docs:
            if not any(isinstance(i, Section) for i in items):
                continue
            meta = {"title": doc_title, "source": "https://code.dccouncil.gov/us/dc/council/code/"}
            corpus.add(stem, doc_title, meta, items, label=stem, extent="District of Columbia")
    branch = (Path(source) / ".branch").read_text().strip() if (Path(source) / ".branch").exists() else ""
    return corpus.finish({"publication": branch, "attribution": "District of Columbia Code, from the DC Council's official XML (public domain)."})


SAMPLES = [
    ("D.C. Code § 16-904", "no longer wish to remain married"),
    ("D.C. Code § 42-3505.01", "evict"),
]
MIN_SECTIONS = 15000
