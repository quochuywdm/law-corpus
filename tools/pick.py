#!/usr/bin/env python3
"""Prints the GitHub Actions matrix of law sets to build: codes=["us-tx", …].

  tools/pick.py EVENT BEFORE AFTER [CODES] [SCHEDULE]

A manual run given CODES ("us-tx de-federal") builds those, and without them every set in tools/sets.txt.
The weekly schedule builds the weekly sets and the monthly schedule the monthly ones; "once" sets never change and are built only by a push or by hand.
A push builds only the sets whose own builder file changed, or that were just added to sets.txt; shared files rebuild nothing on a push, so a fix there cannot start a second fetch of sites already being fetched.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from build import module_for  # noqa: E402

LIST = "tools/sets.txt"
WEEKLY_CRON = "0 3 * * 0"
# Files a set depends on besides its own module.
EXTRA = {"us-federal": ["lawcorpus/usc_build.py", "lawcorpus/usc_index.py"]}


def sets_in(text):
    """code → cadence, in file order."""
    found = {}
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            code, cadence = line.split()[:2]
            found[code] = cadence
    return found


def files_of(code):
    module = Path(module_for(code).__file__).resolve().relative_to(ROOT).as_posix()
    files = [module] + EXTRA.get(code, [])
    if code.endswith("-constitution"):
        files.append("lawcorpus/constitutions/common.py")
    return files


def main():
    event, before, after, asked, schedule = (sys.argv[1:] + [""] * 5)[:5]
    sets = sets_in((ROOT / LIST).read_text())
    if asked.strip():
        codes = [code for code in asked.split() if code in sets]
    elif event == "schedule":
        cadence = "weekly" if schedule.strip() == WEEKLY_CRON else "monthly"
        codes = [code for code, how in sets.items() if how == cadence]
    elif event == "push" and before and set(before) != {"0"}:
        changed = set(subprocess.run(["git", "diff", "--name-only", before, after], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split())
        old = sets_in(subprocess.run(["git", "show", f"{before}:{LIST}"], cwd=ROOT, capture_output=True, text=True).stdout) if LIST in changed else sets
        codes = [code for code in sets if code not in old or changed & set(files_of(code))]
    else:
        codes = list(sets)
    # New York's own builder needs an API key; without the secret its build could only fail.
    if not os.environ.get("NY_API_KEY") and getattr(module_for("us-ny"), "__name__", "") == "lawcorpus.states.ny":
        codes = [code for code in codes if code != "us-ny"]
    print("codes=" + json.dumps(codes))


if __name__ == "__main__":
    main()
