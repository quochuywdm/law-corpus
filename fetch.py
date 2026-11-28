#!/usr/bin/env python3
"""Download a law set's sources into a folder for build.py; any code build.py knows works (us-federal, uk, ca-federal, us-tx, ca-on, de-federal…).

  fetch.py us-xx DEST              (a US state)
  fetch.py us-constitution DEST
  fetch.py us-cfr DEST
  fetch.py us-rules DEST
  fetch.py us-xx-constitution DEST
  fetch.py ca-xx DEST              (a Canadian province)
  fetch.py de-federal DEST

"""
import sys

from build import module_for


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    module_for(sys.argv[1]).fetch(sys.argv[2])


if __name__ == "__main__":
    main()
