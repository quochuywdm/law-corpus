"""Helpers the state constitution builders share: polite downloads that honour robots.txt, HTML and PDF to lines, and writing articles.

A constitution goes into one file when it is short and into one file per article when it is long, so one Read shows a useful slice.
"""
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

from ..fmt import MAX_LINES, Group, Section, section_lines
from ..states.common import AGENT, get, text, title_case

BLOCK = re.compile(r"<(?:/?(?:p|div|br|li|tr|h\d|table|blockquote)\b)[^>]*>", re.IGNORECASE)
ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
ROMAN_WORD = re.compile(r"^(?=[MDCLXVI]{2,}$)M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_robots = {}


def heading_case(words):
    """Title case for an all-caps heading that keeps Roman numerals such as "FUND II" upright."""
    out = title_case(words).split()
    for i, word in enumerate(words.split()):
        bare = word.strip(".,;:()")
        if i < len(out) and ROMAN_WORD.match(bare):
            out[i] = word
    return " ".join(out)


def roman(number):
    out = ""
    for value, letters in ROMAN:
        while number >= value:
            out += letters
            number -= value
    return out


def arabic(numeral):
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    for i, ch in enumerate(numeral):
        v = values[ch]
        total += -v if i + 1 < len(numeral) and values[numeral[i + 1]] > v else v
    return total


def robots(url):
    """The site's robots.txt rules; a missing file, or an HTML error page in its place, allows everything."""
    parts = urllib.parse.urlsplit(url)
    host = f"{parts.scheme}://{parts.netloc}"
    if host not in _robots:
        body = ""
        try:
            request = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
        if body.lstrip().startswith("<"):
            body = ""
        parser = urllib.robotparser.RobotFileParser()
        parser.parse(body.splitlines())
        _robots[host] = parser
    return _robots[host]


def fetch(url, dest=None, delay=1.0):
    """Downloads a URL when robots.txt allows it, waiting at least as long as its Crawl-delay asks."""
    rules = robots(url)
    if not rules.can_fetch(AGENT, url):
        raise RuntimeError(f"robots.txt does not allow {url}")
    wait = max(delay, float(rules.crawl_delay(AGENT) or 0))
    return get(url, dest, delay=wait)


def pdftotext():
    found = shutil.which("pdftotext") or ("/opt/homebrew/bin/pdftotext" if Path("/opt/homebrew/bin/pdftotext").exists() else None)
    if not found:
        raise SystemExit("pdftotext (poppler) is needed for this state")
    return found


def pdf_to_text(pdf, target, *options):
    """Turns a downloaded PDF into text next to it and removes the PDF, so only the text is kept."""
    try:
        subprocess.run([pdftotext(), *options, "-enc", "UTF-8", str(pdf), str(target)], check=True, capture_output=True)
    finally:
        Path(pdf).unlink(missing_ok=True)


def div_end(fragment, start):
    """Where the <div> that opens at start closes, counting the divs nested inside it."""
    depth, pos = 0, start
    for tag in re.finditer(r"<(/?)div\b[^>]*>", fragment[start:], re.IGNORECASE):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return start + tag.end()
    return len(fragment)


def drop_divs(fragment, names):
    """Removes every <div class="…"> whose class is in names, with everything nested inside it."""
    pattern = re.compile(r'<div\b[^>]*class="(?:%s)"[^>]*>' % "|".join(map(re.escape, names)), re.IGNORECASE)
    while True:
        match = pattern.search(fragment)
        if not match:
            return fragment
        fragment = fragment[:match.start()] + fragment[div_end(fragment, match.start()):]


def html_lines(fragment):
    """One line per paragraph or block of an HTML fragment, without tags, comments, styles or empty lines."""
    fragment = re.sub(r"<!--.*?-->|<style\b.*?</style>|<script\b.*?</script>|<head\b.*?</head>", "", fragment, flags=re.DOTALL | re.IGNORECASE)
    lines = []
    for piece in BLOCK.split(fragment):
        line = text(piece).replace("\u00a0", " ").strip()
        line = re.sub(r"\s+", " ", line)
        if line:
            lines.append(line)
    return lines


def section(sid, heading, lines, cite, url):
    return Section(sid, (heading or "").strip().rstrip(".").strip(), list(lines), cite, url)


def add_articles(corpus, slug, name, articles, extent, source):
    """Writes the articles: one file when the whole text is short, otherwise one file per article.

    Each article is (key, heading, items, url): key is a short file name part like "01", heading is "Article I. Bill of Rights".
    """
    articles = [a for a in articles if any(isinstance(i, Section) for i in a[2])]
    size = sum(2 + sum(2 if isinstance(i, Group) else len(section_lines(i)) for i in items) for _, _, items, _ in articles)
    if size <= MAX_LINES:
        items = []
        for _, heading, part, _ in articles:
            items += [Group(heading)] + list(part)
        corpus.add(slug, name, {"title": name, "source": source}, items, label=name, extent=extent)
        return
    for key, heading, items, url in articles:
        title = f"{name}, {heading}"
        corpus.add(f"{slug}-{key}", title, {"title": title, "source": url}, list(items), label=heading, extent=extent)
