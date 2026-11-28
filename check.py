#!/usr/bin/env python3
"""Checks a built folder (for example one downloaded from a data branch) before it replaces a published one.

  check.py us-xx DIR

Exits non-zero when the manifest names another jurisdiction, or when build.py's checks fail (too few sections, a known section missing or wrong).
"""
import json
import sys
from pathlib import Path

from build import module_for
from lawcorpus import fmt


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    code, folder = sys.argv[1], Path(sys.argv[2])
    try:
        named = json.loads((folder / "manifest.json").read_text(encoding="utf-8")).get("jurisdiction")
    except (OSError, ValueError) as error:
        raise SystemExit(f"CHECK FAILED: no readable manifest.json: {error}")
    if named != code:
        raise SystemExit(f"CHECK FAILED: manifest names {named!r}, not {code!r}")
    module = module_for(code)
    problems = module.check(folder) if hasattr(module, "check") else fmt.check(folder, module.SAMPLES, module.MIN_SECTIONS)
    for problem in problems:
        print("CHECK FAILED:", problem, file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
