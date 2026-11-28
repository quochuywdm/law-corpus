#!/usr/bin/python3
"""Build the index Claude reads first and the citation table the runner trusts, from the section files build_usc.py wrote.

  build_index.py [CORPUS]      default AIJUDGE_CORPUS or /Users/Shared/aijudge-law

Reads CORPUS/us/usc/title-N/…/section-S.md and writes CORPUS/INDEX/titles.md, CORPUS/INDEX/title-N.md (section | heading | file, in the Code's order, under chapter and subchapter headings), CORPUS/INDEX/build.json and CORPUS/citations.json (file → citation and official link).
The section number comes from each file's frontmatter, which build_usc.py took from the XML; files without it fall back to the "# §" heading line.
Python 3.9 standard library only, like the runner.
"""
import collections
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

USC = "us/usc"
TITLE_NAMES = {
    "1": "General Provisions", "2": "The Congress", "3": "The President", "4": "Flag and Seal, Seat of Government, and the States",
    "5": "Government Organization and Employees", "6": "Domestic Security", "7": "Agriculture", "8": "Aliens and Nationality", "9": "Arbitration",
    "10": "Armed Forces", "11": "Bankruptcy", "12": "Banks and Banking", "13": "Census", "14": "Coast Guard", "15": "Commerce and Trade",
    "16": "Conservation", "17": "Copyrights", "18": "Crimes and Criminal Procedure", "19": "Customs Duties", "20": "Education", "21": "Food and Drugs",
    "22": "Foreign Relations and Intercourse", "23": "Highways", "24": "Hospitals and Asylums", "25": "Indians", "26": "Internal Revenue Code",
    "27": "Intoxicating Liquors", "28": "Judiciary and Judicial Procedure", "29": "Labor", "30": "Mineral Lands and Mining", "31": "Money and Finance",
    "32": "National Guard", "33": "Navigation and Navigable Waters", "34": "Crime Control and Law Enforcement", "35": "Patents",
    "36": "Patriotic and National Observances, Ceremonies, and Organizations", "37": "Pay and Allowances of the Uniformed Services", "38": "Veterans' Benefits",
    "39": "Postal Service", "40": "Public Buildings, Property, and Works", "41": "Public Contracts", "42": "The Public Health and Welfare", "43": "Public Lands",
    "44": "Public Printing and Documents", "45": "Railroads", "46": "Shipping", "47": "Telecommunications", "48": "Territories and Insular Possessions",
    "49": "Transportation", "50": "War and National Defense", "51": "National and Commercial Space Programs", "52": "Voting and Elections",
    "54": "National Park Service and Related Programs",
}
# Where everyday questions usually land, so Claude picks the right title before it greps.
TITLE_HINTS = {
    "5": "federal agencies and employees, FOIA (§ 552), Privacy Act (§ 552a)",
    "8": "immigration, visas, green cards, citizenship",
    "11": "bankruptcy",
    "12": "banks and banking",
    "15": "consumer credit (Truth in Lending), debt collection (FDCPA), credit reports (FCRA), antitrust, trademarks",
    "17": "copyright",
    "18": "federal crimes and criminal procedure",
    "20": "education, student privacy (FERPA), student loans",
    "21": "food, drugs, cosmetics, controlled substances",
    "26": "federal taxes",
    "28": "federal courts and procedure, suing the federal government",
    "29": "wages and overtime (FLSA), family leave (FMLA), pensions (ERISA), unions (NLRA), age discrimination at work (ADEA)",
    "35": "patents",
    "38": "veterans' benefits",
    "42": "civil rights incl. job discrimination (chapter 21), fair housing (chapter 45), disability rights (ADA, chapter 126), Social Security and Medicare (chapter 7)",
    "47": "telecommunications, robocalls and telemarketing (§ 227)",
    "49": "transportation, air travel",
    "52": "voting and elections",
}
HEADING_CUT = 160


def corpus_root():
    return Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("AIJUDGE_CORPUS", "/Users/Shared/aijudge-law"))


def parse_heading(line):
    """`# § 2000h–1. Double jeopardy` → ("§", "2000h–1", "Double jeopardy"); also `# §§ 1 to 5. …` and `# [§ 7. Repealed …]`; None when it is not a section heading."""
    text = line[1:].strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()
    match = re.match(r"(§§?)\s*([0-9][^.]*?)\.(?:\s+|$)(.*)", text)
    if not match:
        return None
    marks, number, heading = match.groups()
    number = re.sub(r"\s+", " ", number.strip())
    return marks_for(number), number, heading.strip()


def marks_for(number):
    # A range or a list is several sections.
    return "§§" if " to " in number or "," in number else "§"


def first_number(number):
    return re.match(r"[0-9][0-9A-Za-z–—-]*", number).group()


def official_url(title, number):
    # uscode.house.gov moved to /us/usc/t<title>/s<section>/ in November 2026; the old view.xhtml?req=granuleid:… links answer 404.
    section = re.sub(r"[–—]", "-", first_number(number))
    return f"https://uscode.house.gov/us/usc/t{title}/s{section}/"


def natural(text):
    return [(int(part), "") if part.isdigit() else (-1, part) for part in re.findall(r"\d+|\D+", text)]


def read_section(path):
    """The frontmatter and the first `# ` line; stops reading there, since the law text is not needed."""
    meta, heading, in_front = {}, None, False
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f):
            line = line.rstrip("\n")
            if n == 0 and line == "---":
                in_front = True
                continue
            if in_front:
                if line == "---":
                    in_front = False
                elif ":" in line:
                    key, value = line.split(":", 1)
                    value = value.strip()
                    try:
                        meta[key.strip()] = json.loads(value) if value[:1] in '"0123456789' else value
                    except ValueError:
                        meta[key.strip()] = value.strip('"')
                continue
            if line.startswith("# "):
                heading = line
                break
    return meta, heading


def build(root):
    usc = root / USC
    if not usc.is_dir():
        raise SystemExit(f"build_index.py: no {usc}; run update.sh first")
    citations, titles, skipped, through, names = {}, collections.defaultdict(list), [], collections.Counter(), {}
    for path in usc.rglob("section-*.md"):
        rel = path.relative_to(root).as_posix()
        found = re.match(r"title-(\w+)/", path.relative_to(usc).as_posix())
        meta, line = read_section(path)
        parsed = parse_heading(line) if line else None
        if not found or not parsed:
            skipped.append(rel)
            continue
        title = found.group(1)
        number = str(meta.get("section") or parsed[1])
        marks, heading = marks_for(number), parsed[2]
        if meta.get("current_through"):
            through[meta["current_through"]] += 1
        if meta.get("title_heading"):
            names[title] = meta["title_heading"]
        citations[rel] = {"cite": f"{title} U.S.C. {marks} {number}", "url": official_url(title, number), "heading": heading}
        order = meta.get("order") if isinstance(meta.get("order"), int) else None
        titles[title].append({"order": order, "number": number, "marks": marks, "heading": heading, "rel": rel,
                              "chapter": meta.get("chapter"), "chapter_heading": meta.get("chapter_heading"),
                              "subchapter": meta.get("subchapter"), "subchapter_heading": meta.get("subchapter_heading")})
    return citations, titles, skipped, through, names


def index_line(entry):
    heading = entry["heading"]
    short = heading if len(heading) <= HEADING_CUT else heading[:HEADING_CUT - 1].rstrip() + "…"
    return f"{entry['marks']} {entry['number']} | {short.replace('|', '/')} | {entry['rel']}"


def title_body(title, name, entries):
    """One title's index in the Code's own order, with a line for each chapter and subchapter, so Grep hits can be read with the heading above them."""
    # The XML order when there is one; files without it sort by number.
    entries = sorted(entries, key=lambda e: (e["order"] is None, e["order"] or 0, natural(first_number(e["number"]))))
    body = [f"# Title {title} — {name}", "", f"Cite as `{title} U.S.C. § <section>`. Each line: section | heading | file.", ""]
    chapter = subchapter = object()
    for entry in entries:
        if entry["chapter"] != chapter:
            chapter, subchapter = entry["chapter"], object()
            label = f"Chapter {chapter}" + (f" — {entry['chapter_heading']}" if entry["chapter_heading"] else "") if chapter else "Not in a chapter"
            body += ["", f"## {label}", ""]
        if entry["subchapter"] != subchapter:
            subchapter = entry["subchapter"]
            if subchapter:
                body += ["", f"### Subchapter {subchapter}" + (f" — {entry['subchapter_heading']}" if entry["subchapter_heading"] else ""), ""]
        body.append(index_line(entry))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(body)) + "\n"


def write_index(root, citations, titles, skipped, through, names):
    current = through.most_common(1)[0][0] if through else "unknown"
    fresh = root / "INDEX.new"
    shutil.rmtree(fresh, ignore_errors=True)
    fresh.mkdir()
    order = sorted(titles, key=natural)
    lines = [
        "# US Code titles in this corpus", "",
        f"Federal statutes only: the United States Code from the official XML of uscode.house.gov, current through {current}. No state law, regulations (CFR), court rules or court decisions.",
        "Each INDEX/title-N.md lists every section of title N in the Code's order, under chapter and subchapter headings, one per line: `section | heading | file`. The files are large: Grep them for words, do not Read them whole.",
        "Cite a section only after you Read its file. Section files hold the law text and its Source Credit, not the editorial notes.", "",
    ]
    for title in order:
        name = TITLE_NAMES.get(title) or names.get(title, "name unknown")
        hint = f" — covers {TITLE_HINTS[title]}" if title in TITLE_HINTS else ""
        lines.append(f"- Title {title}: {name}{hint} — INDEX/title-{title}.md ({len(titles[title])} sections)")
        (fresh / f"title-{title}.md").write_text(title_body(title, name, titles[title]), encoding="utf-8")
    (fresh / "titles.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    build_info = {"built_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": "uscode.house.gov USLM XML", "current_through": current,
                  "sections": len(citations), "titles": len(order), "skipped": sorted(skipped)[:200], "skipped_count": len(skipped)}
    (fresh / "build.json").write_text(json.dumps(build_info, indent=1) + "\n", encoding="utf-8")
    # Swapped in whole, so a run never sees half an index; citations.json last, since the runner reloads it when it changes.
    old = root / "INDEX.old"
    shutil.rmtree(old, ignore_errors=True)
    if (root / "INDEX").exists():
        (root / "INDEX").rename(old)
    fresh.rename(root / "INDEX")
    shutil.rmtree(old, ignore_errors=True)
    tmp = root / ".citations.json.tmp"
    tmp.write_text(json.dumps(citations, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    tmp.replace(root / "citations.json")
    return build_info


def main():
    root = corpus_root()
    citations, titles, skipped, through, names = build(root)
    if not citations:
        raise SystemExit("build_index.py: no section files found; index not changed")
    info = write_index(root, citations, titles, skipped, through, names)
    print(f"{info['sections']} sections in {info['titles']} titles, current through {info['current_through']}, {info['skipped_count']} files without a section heading")


if __name__ == "__main__":
    main()
