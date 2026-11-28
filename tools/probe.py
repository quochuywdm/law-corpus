#!/usr/bin/env python3
"""Fetches each page in probe-urls.txt (and its site's robots.txt) into a folder, with a STATUS.txt of what came back.

  tools/probe.py tools/probe-urls.txt OUT

Run on GitHub Actions to see pages of state sites that refuse connections from outside the US; pages over 3 MB are cut.
"""
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AGENT = "law-corpus/1.0 (+https://github.com/zauberberglab/law-corpus)"
LIMIT = 3 * 1024 * 1024


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read(LIMIT), response.geturl()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type", ""), error.read(LIMIT), url
    except Exception as error:
        return 0, "", repr(error).encode(), url


def main():
    urls, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    status, robots_done, count = [], set(), {}
    for line in urls.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        state, url = line.split(None, 1)
        host = urllib.parse.urlsplit(url)
        targets = []
        if host.netloc not in robots_done:
            robots_done.add(host.netloc)
            targets.append((f"{host.scheme}://{host.netloc}/robots.txt", f"{state}-robots.txt"))
        count[state] = count.get(state, 0) + 1
        targets.append((url, f"{state}-{count[state]}.html"))
        for target, name in targets:
            code, kind, body, final = fetch(target)
            (out / name).write_bytes(body)
            status.append(f"{name}\t{code}\t{len(body)}\t{kind}\t{target}\t{final}")
            time.sleep(1)
    (out / "STATUS.txt").write_text("\n".join(status) + "\n")


if __name__ == "__main__":
    main()
