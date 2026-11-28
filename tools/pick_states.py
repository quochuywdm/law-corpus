#!/usr/bin/env python3
"""Prints the GitHub Actions matrix of states to build: states=["oh", …].

  tools/pick_states.py EVENT BEFORE AFTER [STATES]

A manual run given STATES ("vt nh") builds those; a schedule or manual run without them builds every listed state that has a builder. A push builds only the states whose builder changed,
or all of them when a shared file changed (fmt.py, common.py, build.py, fetch.py, publish.sh, the list or the workflow).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = {"lawcorpus/fmt.py", "lawcorpus/states/common.py", "build.py", "fetch.py", "publish.sh", "tools/actions-states.txt", ".github/workflows/build-states.yml"}


def listed():
    codes = [line.strip() for line in (ROOT / "tools/actions-states.txt").read_text().splitlines() if line.strip() and not line.startswith("#")]
    return [code for code in codes if (ROOT / f"lawcorpus/states/{code}.py").exists()]


def main():
    event, before, after, asked = (sys.argv[1:] + ["", "", "", ""])[:4]
    states = listed()
    if asked.strip():
        states = [code for code in asked.split() if code in states]
    elif event == "push" and before and set(before) != {"0"}:
        changed = set(subprocess.run(["git", "diff", "--name-only", before, after], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split())
        if not changed & SHARED:
            states = [code for code in states if f"lawcorpus/states/{code}.py" in changed]
    # New York's API needs a key; without the secret its build could only fail.
    if not os.environ.get("NY_API_KEY"):
        states = [code for code in states if code != "ny"]
    print("states=" + json.dumps(states))


if __name__ == "__main__":
    main()
