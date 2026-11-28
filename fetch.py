#!/usr/bin/env python3
"""Download a US state's sources into a folder for build.py.

  fetch.py us-xx DEST              (a US state)
  fetch.py us-constitution DEST
  fetch.py us-cfr DEST

UK and Canada come from git checkouts instead (see the workflow).
"""
import sys

from lawcorpus import cfr, usconst
from lawcorpus.states import registry


def main():
    if len(sys.argv) != 3 or not sys.argv[1].startswith("us-"):
        raise SystemExit(__doc__)
    federal = {"us-constitution": usconst, "us-cfr": cfr}
    module = federal.get(sys.argv[1]) or registry.module(sys.argv[1][3:])
    module.fetch(sys.argv[2])


if __name__ == "__main__":
    main()
