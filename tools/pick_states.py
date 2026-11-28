#!/usr/bin/env python3
"""Prints the GitHub Actions matrix of states to build: states=["oh", …].

  tools/pick_states.py EVENT BEFORE AFTER [STATES]

A manual run given STATES ("vt nh") builds those; a schedule or manual run without them builds every listed state that has a builder. A push builds only the states whose builder changed,
plus states newly added to the list, or all of them when a file that changes what a build produces changed (fmt.py, common.py, build.py, fetch.py).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Only files that change what a build produces rebuild every state; editing the workflow or the publish step does not, so a fix there cannot start a second fetch of sites already being fetched.
SHARED = {"lawcorpus/fmt.py", "lawcorpus/states/common.py", "build.py", "fetch.py"}
LIST = "tools/actions-states.txt"


def codes_in(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def listed():
    return [code for code in codes_in((ROOT / LIST).read_text()) if (ROOT / f"lawcorpus/states/{code}.py").exists()]


def main():
    event, before, after, asked = (sys.argv[1:] + ["", "", "", ""])[:4]
    states = listed()
    if asked.strip():
        states = [code for code in asked.split() if code in states]
    elif event == "push" and before and set(before) != {"0"}:
        changed = set(subprocess.run(["git", "diff", "--name-only", before, after], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split())
        if not changed & SHARED:
            old_list = subprocess.run(["git", "show", f"{before}:{LIST}"], cwd=ROOT, capture_output=True, text=True).stdout
            added = set(states) - set(codes_in(old_list)) if LIST in changed else set()
            states = [code for code in states if f"lawcorpus/states/{code}.py" in changed or code in added]
    # New York's API needs a key; without the secret its build could only fail.
    if not os.environ.get("NY_API_KEY"):
        states = [code for code in states if code != "ny"]
    print("states=" + json.dumps(states))


if __name__ == "__main__":
    main()
