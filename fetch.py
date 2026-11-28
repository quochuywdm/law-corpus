#!/usr/bin/env python3
"""Download a US state's sources into a folder for build.py.

  fetch.py us-xx DEST

UK and Canada come from git checkouts instead (see the workflow).
"""
import sys

from lawcorpus.states import registry


def main():
    if len(sys.argv) != 3 or not sys.argv[1].startswith("us-"):
        raise SystemExit(__doc__)
    registry.module(sys.argv[1][3:]).fetch(sys.argv[2])


if __name__ == "__main__":
    main()
