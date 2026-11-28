"""Illinois Compiled Statutes from the General Assembly's file repository (ftp.ilga.gov/ILCS/, one file per section, in the order of aReadMe/Section Sequence.txt) and its full-text act pages.

72,000 files at polite speed outlast a GitHub job, so one thread takes the biggest acts from www.ilga.gov (one page per act, 10 seconds apart as its robots.txt asks) while repository workers take the small ones.
A document starts with "(765 ILCS 710/1)", then "Sec. 1. Statement of damage." and the text; the "(from Ch. …)" and "(Source: P.A. …)" notes are left out. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import html
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import AGENT

FTP = "https://ftp.ilga.gov"
WWW = "https://www.ilga.gov"
MANIFEST = FTP + "/ILCS/aReadMe/Section%20Sequence.txt"
SOURCE = "https://ftp.ilga.gov/ILCS and https://www.ilga.gov/Legislation/ILCS/Chapters (Illinois General Assembly)"
# The whole fetch stops taking new acts after this long, so the GitHub job (350 minutes) still has time to build and publish.
FETCH_HOURS = 5.0
FTP_WORKERS = 3
# www.ilga.gov's robots.txt asks bulk users to prefer the repository; without the website, though, the biggest acts do not fit in the time limit.
USE_WEBSITE = True
CHAPTER_LINK = re.compile(r'href="(/Legislation/ILCS/Acts\?ChapterID=\d+[^"]*)"', re.IGNORECASE)
ACT_LINK = re.compile(r'href="/Legislation/ILCS/Articles\?ActID=\s*(\d+)&(?:amp;)?ChapterID=(\d+)[^"]*"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
ACT_TEXT = re.compile(r"^(\d+) ILCS ([0-9.]+)/\s*(.*)$")
CITE = re.compile(r"^\((\d+) ILCS ([0-9.]+)/([^)]*)\)\s*(.*)$")
SEC = re.compile(r"^Sec\.\s*[0-9A-Za-z][^\s]*?\.?$")
SEC_TEXT = re.compile(r"^Sec\.\s*[0-9A-Za-z][^\s]*?\.\s*(.*)$")
GONE = re.compile(r"^\((Repealed|Blank|Reserved|Expired|Renumbered|Transferred)[^)]*\)\.?$", re.IGNORECASE)
HEADING_PATH = re.compile(r"heading|^(Art|Div|Pt|Tit|Ch|prec)\b", re.IGNORECASE)
TAG = re.compile(r"<[^>]+>")
# A hanging indent continues the line above in a nested table whose first cell is an empty spacer.
HANGING = re.compile(r"<table[^>]*>\s*<tr[^>]*>\s*<td[^>]*width=\"1\"[^>]*>.*?</td>\s*<td[^>]*>", re.DOTALL | re.IGNORECASE)
BREAK = re.compile(r"<br\s*/?>|<p\b[^>]*>|</p>|<tr\b[^>]*>|</?center>", re.IGNORECASE)
# Private-use marks, because Python counts the ASCII separator characters as whitespace.
JOIN, END = "\ue000", "\ue001"

# Python could not find the issuer of the *.ilga.gov certificate, "Sectigo Public Server Authentication CA OV R40", so it is added here; it chains to "Sectigo Public Server Authentication Root R46" in Ubuntu's store.
# Fetched from the certificate's AIA address, http://crt.sectigo.com/SectigoPublicServerAuthenticationCAOVR40.crt; verification and host-name checks stay on.
SECTIGO_OV_R40 = """
-----BEGIN CERTIFICATE-----
MIIGOzCCBCOgAwIBAgIRAJtQo9lL5MczAhJFS8xoc3gwDQYJKoZIhvcNAQEMBQAw
XzELMAkGA1UEBhMCR0IxGDAWBgNVBAoTD1NlY3RpZ28gTGltaXRlZDE2MDQGA1UE
AxMtU2VjdGlnbyBQdWJsaWMgU2VydmVyIEF1dGhlbnRpY2F0aW9uIFJvb3QgUjQ2
MB4XDTI1MDUxNDAwMDAwMFoXDTQwMDUxMzIzNTk1OVowYDELMAkGA1UEBhMCR0Ix
GDAWBgNVBAoTD1NlY3RpZ28gTGltaXRlZDE3MDUGA1UEAxMuU2VjdGlnbyBQdWJs
aWMgU2VydmVyIEF1dGhlbnRpY2F0aW9uIENBIE9WIFI0MDCCAaIwDQYJKoZIhvcN
AQEBBQADggGPADCCAYoCggGBAIlSHqpFAFB5FVW5J1XfsOxTmd5YQvl3LTnrYYVf
eoamvgK7A71WHHX4RXMFelolbXULkHL2NwTGKHIiykTQTqnvSRaU0NAWGw/zTSbw
VK6TN2tw5Lhys2PF+nGJTXkii5fqTchwesB0Il/94vkbbvNIEN3i/4RoRDpIAqRP
SINzKOwhKrZ5yejAVM5gS0bOi8yn5j4c74PPEmr+qJ8rp04d9BEnXKGYQNk069f1
KTwlSgvc0n0ZmloYp6LUomjBYiX53jSYJAsmacshPUw5VZ6ti/tlVmTeq9yi0ICe
XJhStXMmH8zFut4hr3G77JTT1swJF+w0VnwMIhVuQKDmIpVmuJvgBsKB3ffS94C+
SilLXyWFt+zr7KMFKWg3ElsQRpJzqUYfeKZKQ04RIjBNf+eScSUebEpwV6tcf4mw
5tDisbAjgyn1ST5WlascokKYW93RMv6NinELJ5WEsO/J7OC8rw34H4YhyMJfUe68
ZmPaF6Q72NzBaoxpPROtUPn6CQIDAQABo4IBbzCCAWswHwYDVR0jBBgwFoAUVnNY
ZJX5khqwEioEYnmhQBWIIUkwHQYDVR0OBBYEFHviSaFgtLvoQubGp1QRHGFkU1XR
MA4GA1UdDwEB/wQEAwIBhjASBgNVHRMBAf8ECDAGAQH/AgEAMBMGA1UdJQQMMAoG
CCsGAQUFBwMBMBMGA1UdIAQMMAowCAYGZ4EMAQICMFQGA1UdHwRNMEswSaBHoEWG
Q2h0dHA6Ly9jcmwuc2VjdGlnby5jb20vU2VjdGlnb1B1YmxpY1NlcnZlckF1dGhl
bnRpY2F0aW9uUm9vdFI0Ni5jcmwwgYQGCCsGAQUFBwEBBHgwdjBPBggrBgEFBQcw
AoZDaHR0cDovL2NydC5zZWN0aWdvLmNvbS9TZWN0aWdvUHVibGljU2VydmVyQXV0
aGVudGljYXRpb25Sb290UjQ2LnA3YzAjBggrBgEFBQcwAYYXaHR0cDovL29jc3Au
c2VjdGlnby5jb20wDQYJKoZIhvcNAQEMBQADggIBAFAufRwhEW91VWsDvjejAhWg
drPqDVSh7gNeo40fI+V2dT557ABemJ7/NnzylJvjX5bYeToiUGI+MladTJQL4aOB
glG2hfQXOT++PM9eM8+gztEzCoNdqe1phQA64DqulrabuzMUNQfUqTZJlswiGh3L
XZXyrxodS+G2duhPhuWIQTfIZHSSYjiFMsuZHFyjm+plHQDVhK7BI3fSrtFVny0q
gpolbiha1TuaCo6P7/7l5j54HBOLO7byq8uc9D83I9mW+ZLN9ZaC82maxdmvXWln
Ubc8BUClomt9iIxNLmwE3w9bp+0hFVHc+Ud6AI5ZFeTDQ+f6HNpDY26GXFAx48Sg
z+/+jDfGIDLhZ9cI8jGy2m+AR9T+K9JVszzyXrZI6P6VZGgHh8V+tZ5NDWG5yLLW
N+9pKKmkY4tpQ8Gmb26dnbdD+x+I7Y6S4Cc9HcstpM5v+wKt/JJly9eU31GHucfg
cd+G1b2BFuN5p0mLHh6t5R9MZG3xG3GEqNYSM5049FDOl5ZaMGRqk0uN31obMJ8w
mAzRNWgEm28ebPhbVgfCmcCxn06xdoZ8G1AkeSWwVzbH05tEK5ly2pWJ5QSzIW/c
Joxchdy1k8eXj0Eu0yaqlKZDh95Tlhuq37ZbFWwzynqUIvAYKjI8PQwIIR8EoOx8
M2A5O6N9rci7TeBnWdo+
-----END CERTIFICATE-----
"""


def opener():
    context = ssl.create_default_context()
    context.load_verify_locations(cadata=SECTIGO_OV_R40)
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))


def download(open_url, url, delay, tries=3):
    """One page, waiting `delay` seconds after it; network errors are retried, then raised."""
    last = None
    for attempt in range(tries):
        try:
            with open_url.open(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=300) as response:
                data = response.read()
            time.sleep(delay)
            return data
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise
            last = error
        except ssl.SSLCertVerificationError as error:
            raise RuntimeError(f"{error}. The site's certificate chain changed; update SECTIGO_OV_R40 in il.py.")
        except Exception as error:
            last = error
        time.sleep(5 * (attempt + 1))
    raise last


def robots_rules(open_url, site):
    """Crawl-delay and Disallow prefixes that apply to "*"; an unreadable robots.txt means none."""
    try:
        lines = download(open_url, site + "/robots.txt", 1).decode("utf-8", errors="replace").splitlines()
    except Exception as error:
        print(f"{site}/robots.txt: {error}")
        return 0.0, []
    delay, disallow, agents, in_rules, applies = 0.0, [], [], False, False
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if key.lower() == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
            applies = "*" in agents or "law-corpus" in agents
            continue
        in_rules = True
        # ilga.gov has two "User-agent: *" groups, and the Crawl-delay sits in the second one, so every group is read.
        if applies and key.lower() == "crawl-delay":
            try:
                delay = max(delay, float(value))
            except ValueError:
                pass
        elif applies and key.lower() == "disallow" and value:
            disallow.append(value)
    return delay, disallow


def act_number(code5):
    """The act part of a document name: "00710" is Act 710 and "00055" is Act 5.5."""
    return str(int(code5[:4])) + ("" if code5[4] == "0" else "." + code5[4])


def parse_manifest(raw):
    """Document names in ILCS order, grouped by act ("076507100" → ["076507100F", "076507100K1", …])."""
    acts = {}
    for line in raw.splitlines():
        name = line.strip()
        if len(name) >= 10 and name[:9].isdigit() and name[9] in "FHK":
            acts.setdefault(name[:9], []).append(name)
    return acts


def document_url(name):
    return f"{FTP}/ILCS/Ch%20{name[:4]}/Act%20{name[4:8]}/{urllib.parse.quote(name)}.html"


def decode(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def act_ids(open_url, delay):
    """(chapter, act) → (ActID, ChapterID, act name) from the website's chapter pages."""
    found = {}
    index = decode(download(open_url, WWW + "/Legislation/ILCS/Chapters", delay))
    links = list(dict.fromkeys(html.unescape(link) for link in CHAPTER_LINK.findall(index)))
    print(f"www: {len(links)} chapter pages, first {links[:2]}")
    for link in links:
        try:
            page = decode(download(open_url, WWW + urllib.parse.quote(link, safe="/?&=%"), delay))
        except Exception as error:
            print(f"www {link}: {error}")
            continue
        for act_id, chapter_id, label in ACT_LINK.findall(page):
            match = ACT_TEXT.match(plain(label))
            if match:
                found[(match.group(1), match.group(2))] = (act_id, chapter_id, match.group(3).strip())
    print(f"www: {len(found)} acts with page ids")
    return found


def full_text_url(act_id, chapter_id, name):
    query = urllib.parse.urlencode({"MajorTopic": "", "Chapter": "", "ActName": name, "ActID": act_id, "ChapterID": chapter_id, "SeqStart": "", "ChapAct": "FullText"})
    return f"{WWW}/legislation/ILCS/details?{query}"


def cited_sections(page, chapter, act):
    """How many section citations of this act a page holds, to tell a whole act from a cut one."""
    found = re.findall(r"\(" + chapter + r" ILCS " + re.escape(act) + r"/([^)]+)\)", plain(page))
    return len({sid for sid in found if not HEADING_PATH.search(sid)})


class Plan:
    """Acts still to fetch, smallest first; repository workers take from the small end and the website thread from the big end."""

    def __init__(self, acts, codes, deadline):
        self.acts = acts
        self.queue = deque(sorted(codes, key=lambda c: sum(1 for n in acts[c] if n[9] == "K")))
        self.handed_over = deque()
        self.lock = threading.Lock()
        self.deadline = deadline
        self.website_busy = True

    def take(self, big):
        with self.lock:
            if time.time() > self.deadline:
                return None
            if not big and self.handed_over:
                return self.handed_over.popleft()
            if self.queue:
                return self.queue.pop() if big else self.queue.popleft()
            return None


def website_worker(open_url, dest, plan, delay):
    # The repository workers wait while this thread runs, so it must say when it stops, even on an error.
    try:
        website_acts(open_url, dest, plan, delay)
    except Exception as error:
        print(f"www: stopped ({error}); the repository workers fetch the rest")
    finally:
        plan.website_busy = False


def website_acts(open_url, dest, plan, delay):
    ids = act_ids(open_url, delay)
    done = 0
    while True:
        code = plan.take(big=True)
        if code is None:
            break
        chapter, act = str(int(code[:4])), act_number(code[4:9])
        expected = sum(1 for n in plan.acts[code] if n[9] == "K")
        known = ids.get((chapter, act))
        try:
            page = decode(download(open_url, full_text_url(*known), delay)) if known else ""
        except Exception as error:
            print(f"www {chapter} ILCS {act}: {error}")
            page = ""
        # A page that lost sections (cut short or changed) is fetched from the repository instead.
        if page and cited_sections(page, chapter, act) >= 0.95 * expected:
            (dest / f"{code}.html").write_text(page, encoding="utf-8")
            done += 1
            if done % 50 == 0:
                print(f"www: {done} acts saved")
        else:
            with plan.lock:
                plan.handed_over.append(code)
    print(f"www: {done} acts saved in all")


def repository_worker(open_url, dest, plan, delay, disallow):
    done = 0
    while True:
        code = plan.take(big=False)
        if code is None:
            if plan.website_busy and time.time() < plan.deadline:
                time.sleep(5)
                continue
            break
        parts, sections = [f"<!-- ftp.ilga.gov ILCS {code} -->"], 0
        for name in plan.acts[code]:
            if time.time() > plan.deadline:
                # A half-fetched act is not saved; a later run fetches it whole.
                return
            url = document_url(name)
            if any(urllib.parse.urlsplit(url).path.startswith(rule) for rule in disallow):
                continue
            try:
                page = decode(download(open_url, url, delay))
            except Exception as error:
                print(f"{name}: {error}")
                continue
            body = re.search(r"<body[^>]*>(.*)</body>", page, re.DOTALL | re.IGNORECASE)
            parts.append(f"<!--DOC {name}-->\n{body.group(1) if body else page}")
            sections += name[9] == "K"
        if not sections:
            print(f"ftp: no section of {code} could be read")
            continue
        (dest / f"{code}.html").write_text("\n".join(parts) + "\n", encoding="utf-8")
        done += 1
        if done % 200 == 0:
            print(f"ftp: {done} acts saved by one worker")


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    started = time.time()
    open_url = opener()
    ftp_delay, ftp_disallow = robots_rules(open_url, FTP)
    www_delay, www_disallow = robots_rules(open_url, WWW)
    ftp_delay, www_delay = max(1.0, ftp_delay), max(1.0, www_delay)
    print(f"ftp.ilga.gov: {ftp_delay} s per request, disallow {ftp_disallow}; www.ilga.gov: {www_delay} s per request, disallow {www_disallow}")
    manifest = dest / "sequence.txt"
    if not manifest.exists():
        manifest.write_bytes(download(open_url, MANIFEST, ftp_delay))
    acts = parse_manifest(manifest.read_text(encoding="utf-8", errors="replace"))
    todo = [code for code in acts if not (dest / f"{code}.html").exists()]
    print(f"manifest: {len(acts)} acts, {sum(len(v) for v in acts.values())} documents; {len(todo)} acts to fetch, first {todo[:3]}")
    plan = Plan(acts, todo, started + FETCH_HOURS * 3600)
    use_website = USE_WEBSITE and not any("/legislation/ILCS/details".lower().startswith(rule.lower()) for rule in www_disallow)
    # A crawl delay above one second is kept between all requests to that host, so it gets one worker.
    workers = FTP_WORKERS if ftp_delay <= 1.0 else 1
    threads = [threading.Thread(target=repository_worker, args=(open_url, dest, plan, ftp_delay, ftp_disallow)) for _ in range(workers)]
    if use_website:
        threads.append(threading.Thread(target=website_worker, args=(open_url, dest, plan, www_delay)))
    else:
        plan.website_busy = False
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    left = len(plan.queue) + len(plan.handed_over)
    print(f"done in {int(time.time() - started)} s; {left} acts not fetched" + (" (time limit reached)" if left else ""))


def plain(fragment):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", fragment)).replace(END, "").replace(JOIN, "")).strip()


def doc_lines(fragment):
    """Text lines of ILCS HTML; each line keeps END marks where a <code> run ended, which is how a catchline is told from the text after it."""
    # Line ends in the source only wrap the text; lines are made by <br>, <p>, <tr> and <center>.
    work = HANGING.sub(JOIN, re.sub(r"\s+", " ", fragment))
    work = BREAK.sub("\n", work)
    work = re.sub(r"</code>", END, work, flags=re.IGNORECASE)
    work = html.unescape(TAG.sub("", work)).replace("\xa0", " ")
    lines = []
    for raw in work.split("\n"):
        if not raw.replace(END, "").replace(JOIN, "").strip():
            continue
        if raw.lstrip(" \t" + END).startswith(JOIN) and lines:
            lines[-1] += " " + raw.replace(JOIN, "")
        else:
            lines.append(raw.replace(JOIN, ""))
    return lines


def one(line):
    return re.sub(r"\s+", " ", line.replace(END, " ")).strip()


def split_head(line):
    """("catchline", "text after it") from a "Sec. 1. Statement of damage. …" line."""
    runs = line.split(END)
    first = next((i for i, run in enumerate(runs) if run.strip()), None)
    if first is not None and SEC.match(runs[first].strip()):
        after = runs[first + 1:]
        blanks = 0
        while blanks < len(after) and not after[blanks].strip():
            blanks += 1
        candidate, rest = (after[blanks], after[blanks + 1:]) if blanks < len(after) else ("", [])
        last = not any(run.strip() for run in rest)
        # The catchline is its own run: either it ends with ". ", or it ends the line right after "Sec. N." (an old section with no catchline leaves two empty runs before its text).
        if candidate and len(candidate.strip()) <= 250 and (re.search(r"\.\s+$", candidate) or (last and blanks < 2 and candidate.rstrip().endswith("."))):
            return candidate.strip().rstrip("."), one(" ".join(rest))
        return "", one(" ".join(after))
    match = SEC_TEXT.match(one(line))
    return ("", match.group(1)) if match else ("", one(line))


def act_items(lines, chapter, act):
    """(act name, groups and sections) from the text lines of one act."""
    docs, name = [], ""
    for line in lines:
        cite = CITE.match(one(line))
        if cite and cite.group(1) == chapter and cite.group(2) == act:
            docs.append({"path": cite.group(3).strip(), "rest": cite.group(4), "lines": []})
        elif docs:
            docs[-1]["lines"].append(line)
    items = []
    for doc in docs:
        path = doc["path"]
        lines = [line for line in doc["lines"] if not one(line).startswith("(Source:")]
        if not path:
            name = doc["rest"].strip().strip("()").rstrip(".").strip()
            continue
        if HEADING_PATH.search(path):
            words = [one(line) for line in lines if one(line)]
            if words:
                items.append(Group(f"{words[0].rstrip('. ')}. {' '.join(words[1:])}" if len(words) > 1 else words[0]))
            continue
        heading, body = "", []
        for line in lines:
            if one(line).startswith("Sec."):
                catchline, rest = split_head(line)
                heading = heading or catchline
                if rest:
                    body.append(rest)
            elif one(line):
                body.append(one(line))
        if heading and not body:
            # A one-sentence section with no catchline: the sentence is the text.
            heading, body = "", [heading + "."]
        law = [line for line in body if not line.startswith("(Text of Section")]
        # A repealed section keeps only "(Repealed)." and its source note.
        if not law or all(GONE.match(line) for line in law):
            continue
        items.append(Section(path, heading, body, f"{chapter} ILCS {act}/{path}", ""))
    while items and isinstance(items[-1], Group):
        items.pop()
    return name, items


def build(source, out):
    corpus = Corpus(out, "us-il", "Illinois law", SOURCE)
    for path in sorted(Path(source).glob("[0-9]*.html")):
        code = path.stem
        chapter, act = str(int(code[:4])), act_number(code[4:9])
        page = path.read_text(encoding="utf-8", errors="replace")
        name = ""
        start = page.find("billtext-scale")
        if start >= 0:
            # A website page: the act ends where the page footer starts.
            title = re.search(r"<h2[^>]*>\s*FullText\s+(.*?)\s*</h2>", page, re.DOTALL)
            name = plain(title.group(1)).rstrip(".") if title else ""
            end = page.find("<footer", start)
            page = page[start:end if end > 0 else len(page)]
        found, items = act_items(doc_lines(page), chapter, act)
        name = name or found
        sections = [i for i in items if isinstance(i, Section)]
        if not sections:
            continue
        for item in sections:
            item.url = document_url(f"{code}K{item.sid}")
        doc_title = f"{name} ({chapter} ILCS {act}/)" if name else f"{chapter} ILCS {act}/"
        meta = {"title": doc_title, "chapter": chapter, "act": act, "source": document_url(f"{code}F")}
        corpus.add(f"ch-{chapter}/act-{act}", doc_title, meta, items, label=f"{chapter} ILCS {act}", extent="Illinois")
    return corpus.finish({"attribution": "Illinois Compiled Statutes, from the Illinois General Assembly (ilga.gov). The General Assembly notes that this copy is not the official text."})


SAMPLES = [
    ("765 ILCS 710/1", "itemized statement of the damage"),
    ("5 ILCS 312/1-101", "Illinois Notary Public Act"),
]
# About 70% of the 71,562 sections in the April 2025 Section Sequence.txt, less the repealed numbers it still lists.
MIN_SECTIONS = 45000
