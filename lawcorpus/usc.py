"""The United States Code from the official USLM XML of uscode.house.gov (public domain), as us-federal.

usc_build.py writes one Markdown file per section under us/usc/ and usc_index.py writes INDEX/ and citations.json next to it (both moved here from AI-Judge's corpus folder).
Unlike the other law sets, this one sits at the corpus root: us/usc, INDEX and citations.json.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from .states.common import get

SITE = "https://uscode.house.gov/"
HERE = Path(__file__).resolve().parent
# A real release has about 60,000 sections; fewer means the download or the conversion went wrong.
MIN_SECTIONS = 50000
SAMPLES = [("us/usc/title-42", "section-2000e-2.md"), ("us/usc/title-26", "section-1.md")]


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    page = get(SITE + "download.html", delay=1).decode("utf-8", errors="replace")
    link = re.search(r'download/releasepoints/[^"]*/xml_uscAll@([0-9-]+)\.zip', page)
    if not link:
        raise SystemExit(f"no xml_uscAll link on {SITE}download.html")
    if (dest / "release").exists() and (dest / "release").read_text().strip() == link.group(1) and (dest / "usc.zip").exists():
        return
    get(SITE + link.group(0), dest / "usc.zip", delay=1)
    (dest / "release").write_text(link.group(1))


def build(source, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(HERE / "usc_build.py"), str(Path(source) / "usc.zip"), str(out / "us/usc"), "--min-sections", str(MIN_SECTIONS)], check=True)
    subprocess.run([sys.executable, str(HERE / "usc_index.py"), str(out)], check=True)
    release = (Path(source) / "release").read_text().strip() if (Path(source) / "release").exists() else ""
    sections = len(json.loads((out / "citations.json").read_text(encoding="utf-8")))
    manifest = {"jurisdiction": "us-federal", "title": "United States Code", "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "source": f"{SITE} (Office of the Law Revision Counsel, release {release})", "release": release, "sections": sections,
                "attribution": "United States Code, from the Office of the Law Revision Counsel (uscode.house.gov); public domain."}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def check(out):
    """Problems with a built US Code folder; empty when it is fine."""
    out = Path(out)
    problems = []
    try:
        sections = len(json.loads((out / "citations.json").read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        return [f"no readable citations.json: {error}"]
    if sections < MIN_SECTIONS:
        problems.append(f"only {sections} sections, expected at least {MIN_SECTIONS}")
    for title, name in SAMPLES:
        if not list((out / title).rglob(name)):
            problems.append(f"missing {title}/…/{name}")
    for needed in ("INDEX/titles.md", "INDEX/build.json"):
        if not (out / needed).is_file():
            problems.append(f"missing {needed}")
    return problems
