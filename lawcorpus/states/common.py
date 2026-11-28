"""Helpers the US state builders share: downloading politely and turning simple HTML into text."""
import html
import re
import time
import urllib.request
from pathlib import Path

# A plain name with no link, so the sites we read do not learn where this code lives.
AGENT = "law-text-fetcher/1.0"
TAG = re.compile(r"<[^>]+>")
SPACES = re.compile(r"\s+")
# Amendment history after each section is editorial, so it is left out and Claude quotes only the law.
HISTORY = re.compile(r"^(Acts \d{4}|Added by|Amended by|Renumbered|Redesignated|Transferred|Reenacted|Repealed by|Derived from|Source:|History:|Effective)", re.IGNORECASE)


def get(url, dest=None, delay=1.0, tries=3):
    """Downloads a URL (to a file when dest is given), waiting between requests as state sites ask."""
    last = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
            time.sleep(delay)
            if dest is None:
                return data
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            Path(dest).write_bytes(data)
            return dest
        except Exception as error:  # network errors are retried, then raised
            last = error
            time.sleep(5 * (attempt + 1))
    raise last


def text(fragment):
    """Plain text of an HTML fragment, one line, with entities decoded."""
    return SPACES.sub(" ", html.unescape(TAG.sub("", fragment or ""))).strip()


def title_case(words):
    small = {"and", "or", "of", "the", "for", "to", "in", "on", "by", "a", "an"}
    parts = words.lower().split()
    return " ".join(p if i and p in small else p[:1].upper() + p[1:] for i, p in enumerate(parts))
