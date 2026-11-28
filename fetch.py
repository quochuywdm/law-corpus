#!/usr/bin/env python3
"""Download a US state's sources into a folder for build.py.

  fetch.py us-xx DEST              (a US state)
  fetch.py us-constitution DEST
  fetch.py us-cfr DEST
  fetch.py us-rules DEST
  fetch.py us-xx-constitution DEST
  fetch.py ca-xx DEST              (a Canadian province)
  fetch.py de-federal DEST

UK and Canada come from git checkouts instead (see the workflow).
"""
import sys

from build import module_for


def main():
    if len(sys.argv) != 3 or not sys.argv[1].startswith(("us-", "ca-", "de-")):
        raise SystemExit(__doc__)
    module_for(sys.argv[1]).fetch(sys.argv[2])


if __name__ == "__main__":
    main()
