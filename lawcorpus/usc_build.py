#!/usr/bin/python3
"""Turn the official US Code XML (USLM, from uscode.house.gov) into one Markdown file per section for Claude to read.

  build_usc.py SOURCE OUT_DIR [--min-sections N]

SOURCE is the release zip (xml_uscAll@119-142.zip) or a folder of uscNN.xml files; OUT_DIR must not exist yet.
Writes OUT_DIR/title-N/chapter-C/section-S.md, named after the real section number (2000e–2 → section-2000e-2.md), so no section can overwrite another.
Only the 53 numbered titles: the appendices (5a, 11a, 18a, 28a, 50a) hold court rules and old acts, which are cited another way.
Editorial notes are left out, so Claude quotes the law itself; the Source Credit stays.
Python 3.9 standard library only, like the runner.
"""
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = "{http://xml.house.gov/schemas/uslm/1.0}"
TITLE_FILE = re.compile(r"(?:.*/)?usc(\d+)\.xml")
# Inside these, a <section> is quoted or explained, not a section of the Code.
NOT_THE_CODE = {"notes", "note", "quotedContent", "toc"}
LEVELS = ("subsection", "paragraph", "subparagraph", "clause", "subclause", "item", "subitem", "subsubitem", "level", "proviso")
TEXT_BLOCKS = ("chapeau", "content", "continuation")
# A <section> inside a section is quoted text, such as a model agreement in 25 U.S.C. § 5329, so it is printed as part of its parent.
LEVELS_AND_QUOTED = LEVELS + ("section",)
SKIP = {"num", "heading", "notes", "note", "toc", "img", "sourceCredit"}
SPACES = re.compile("[\\s\u00a0\u202f\u2009]+")


def local(tag):
    return tag.split("}")[-1]


def clean(text):
    return SPACES.sub(" ", unicodedata.normalize("NFC", text or "")).strip()


def left_out(child):
    """Notes, pictures and footnote marks: a mark is a bare digit ("§ 23.1") that would read as part of the law."""
    tag = local(child.tag)
    return tag in ("note", "notes", "img") or (tag == "ref" and "footnoteRef" in (child.get("class") or ""))


def inline(elem):
    """All the words inside an element, in order, without what left_out drops."""
    parts = [elem.text or ""]
    for child in elem:
        if not left_out(child):
            # Paragraphs inside a table cell or heading are separate words: "EPA" and "No." must not become "EPANo.".
            gap = " " if local(child.tag) in ("p", "br", "td", "th") else ""
            parts.append(gap + inline(child) + gap)
        parts.append(child.tail or "")
    return "".join(parts)


def table_lines(table, indent):
    lines = []
    for row in table.iter():
        if local(row.tag) == "tr":
            cells = [clean(inline(cell)).replace("|", "/") for cell in row if local(cell.tag) in ("td", "th")]
            lines.append(indent + "| " + " | ".join(cells) + " |")
    return lines


def block_lines(elem, indent, first=""):
    """A chapeau, content or continuation as lines: text runs join into one line, each <p> and table gets its own."""
    lines, current = [], [first, elem.text or ""]

    def flush():
        text = clean("".join(current))
        if text:
            lines.append(indent + text)
        current.clear()

    for child in elem:
        tag = local(child.tag)
        if tag == "p":
            flush()
            # A table can sit inside a paragraph (31 U.S.C. § 5355); going down a level keeps its rows apart.
            lines += block_lines(child, indent)
        elif tag == "table":
            flush()
            lines += table_lines(child, indent)
        elif tag in LEVELS_AND_QUOTED:
            flush()
            lines += level_lines(child, indent)
        elif not left_out(child):
            current.append(inline(child))
        current.append(child.tail or "")
    flush()
    return lines


def level_lines(elem, indent):
    """One subsection, paragraph, clause… : its number and heading on the first line, then its text, then the levels under it, two spaces deeper."""
    num = clean(inline(elem.find(NS + "num"))) if elem.find(NS + "num") is not None else ""
    heading = clean(inline(elem.find(NS + "heading"))) if elem.find(NS + "heading") is not None else ""
    lines, label = [], " ".join(x for x in (num, heading) if x)
    # A level with no heading starts its text on the number's line, as the Code prints it: "(1) to fail or refuse…".
    pending = "" if heading else label
    if heading:
        lines.append(indent + label)
    for child in elem:
        tag = local(child.tag)
        if tag in TEXT_BLOCKS:
            lines += block_lines(child, indent, first=(pending + " ") if pending else "")
            pending = ""
        elif tag in LEVELS_AND_QUOTED:
            if pending:
                lines.append(indent + pending)
                pending = ""
            lines += level_lines(child, indent + "  ")
        elif tag == "table":
            lines += table_lines(child, indent)
        elif tag not in SKIP:
            text = clean(inline(child))
            if text:
                lines.append(indent + text)
    if pending:
        lines.append(indent + pending)
    return lines


def section_markdown(section, meta):
    num = clean(inline(section.find(NS + "num")))
    heading = clean(inline(section.find(NS + "heading"))) if section.find(NS + "heading") is not None else ""
    body = []
    for child in section:
        tag = local(child.tag)
        if tag in TEXT_BLOCKS:
            body += block_lines(child, "")
        elif tag in LEVELS_AND_QUOTED:
            body.append("")
            body += level_lines(child, "")
        elif tag == "table":
            body += table_lines(child, "")
        elif tag == "note":
            # Some sections only point elsewhere, in a note right under the heading ("See Federal Rules of Criminal Procedure"); that note is the section's text.
            body += block_lines(child, "")
        elif tag not in SKIP:
            text = clean(inline(child))
            if text:
                body.append(text)
    credit = section.find(NS + "sourceCredit")
    front = ["---"] + [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in meta.items() if value not in (None, "")] + ["---", ""]
    text = "\n".join(front + [f"# {num} {heading}".rstrip(), ""] + body).rstrip() + "\n"
    if credit is not None and clean(inline(credit)):
        text += "\n## Source Credit\n\n" + clean(inline(credit)) + "\n"
    return re.sub(r"\n{3,}", "\n\n", text)


def slug(value):
    """2000e–2 → 2000e-2, "44 to 46" → 44-to-46, "3, 4" → 3-and-4: safe file names that keep the real number."""
    value = re.sub(r"[–—]", "-", value).replace(" to ", "-to-").replace(", ", "-and-")
    return re.sub(r"[^0-9A-Za-z-]+", "-", value).strip("-") or "unnumbered"


def level_info(elem):
    if elem is None:
        return None, None
    num = elem.find(NS + "num")
    heading = elem.find(NS + "heading")
    return (num.get("value") or clean(inline(num))) if num is not None else None, clean(inline(heading)) if heading is not None else None


def convert_title(stream, out, counts):
    """Stream one title's XML and write its sections; memory stays small because each section is cleared once written."""
    stack, inside, meta = [], 0, {"current_through": None}
    title_num = title_heading = None
    order, used = 0, set()
    for event, elem in ET.iterparse(stream, events=("start", "end")):
        tag = local(elem.tag)
        if event == "start":
            stack.append(elem)
            if tag in NOT_THE_CODE:
                inside += 1
            continue
        stack.pop()
        if tag in NOT_THE_CODE:
            inside -= 1
        if tag == "docPublicationName" and elem.text:
            found = re.search(r"@(\S+)", elem.text)
            meta["current_through"] = f"PL {found.group(1)}" if found else elem.text.strip()
        if tag == "heading" and stack and local(stack[-1].tag) == "title" and title_heading is None:
            title_heading = clean(inline(elem))
        if tag == "num" and stack and local(stack[-1].tag) == "title" and title_num is None:
            title_num = elem.get("value")
        if tag == "section" and inside == 0 and (elem.get("identifier") or "").startswith("/us/usc/t") and not any(local(a.tag) == "section" for a in stack):
            ancestors = {local(a.tag): a for a in stack}
            chapter, chapter_heading = level_info(ancestors.get("chapter"))
            subchapter, subchapter_heading = level_info(ancestors.get("subchapter"))
            number = elem.find(NS + "num").get("value") or clean(inline(elem.find(NS + "num"))).strip("§[]. ")
            folder = out / f"title-{title_num}" / (f"chapter-{slug(chapter)}" if chapter else "no-chapter")
            name, n = slug(number), 2
            # The Code has a few numbers used twice (5 U.S.C. § 3598); the second gets its own file instead of overwriting the first.
            while (folder / name).as_posix().lower() in used:
                name, n = f"{slug(number)}-dup{n}", n + 1
            used.add((folder / name).as_posix().lower())
            order += 1
            meta_out = {
                "title": title_num, "title_heading": title_heading, "section": number, "order": order,
                "chapter": chapter, "chapter_heading": chapter_heading, "subchapter": subchapter, "subchapter_heading": subchapter_heading,
                "status": elem.get("status") or "active", "current_through": meta["current_through"], "identifier": elem.get("identifier"),
            }
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"section-{name}.md").write_text(section_markdown(elem, meta_out), encoding="utf-8")
            counts["sections"] += 1
            if n > 2:
                counts["repeated"].append(f"{title_num} U.S.C. § {number}")
            elem.clear()
        elif tag in ("notes", "toc") and inside == 0:
            # Notes and tables of contents of a whole title or chapter are not needed and can be large.
            elem.clear()
    return meta["current_through"]


def sources(source):
    """(title number, opener) for each numbered title in the zip or folder, in title order."""
    if source.is_dir():
        files = [(TITLE_FILE.fullmatch(p.name), p) for p in source.iterdir()]
        return sorted(((int(m.group(1)), (lambda p=p: open(p, "rb"))) for m, p in files if m), key=lambda x: x[0])
    archive = zipfile.ZipFile(source)
    names = [(TITLE_FILE.fullmatch(n), n) for n in archive.namelist()]
    return sorted(((int(m.group(1)), (lambda n=n: archive.open(n))) for m, n in names if m), key=lambda x: x[0])


def main():
    args = sys.argv[1:]
    least = 50000
    if "--min-sections" in args:
        i = args.index("--min-sections")
        least = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 2:
        raise SystemExit(__doc__)
    source, out = Path(args[0]), Path(args[1])
    if out.exists():
        raise SystemExit(f"build_usc.py: {out} already exists")
    out.mkdir(parents=True)
    counts, through = {"sections": 0, "repeated": []}, None
    for number, opener in sources(source):
        with opener() as stream:
            through = convert_title(stream, out, counts) or through
    # A broken download must never replace a good corpus.
    if counts["sections"] < least:
        raise SystemExit(f"build_usc.py: only {counts['sections']} sections, expected at least {least}; {out} left for a look")
    print(f"{counts['sections']} sections, current through {through}, numbers used twice: {', '.join(counts['repeated']) or 'none'}")


if __name__ == "__main__":
    main()
