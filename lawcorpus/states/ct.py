"""Connecticut General Statutes from the General Assembly's chapter pages (www.cga.ct.gov/current/pub/chap_830.htm).

Titles are listed on titles.htm and chapters on each title page. A chapter page opens with a table of contents (p.toc_catchln, never taken for sections), then each section as <span class="catchln" id="sec_47a-1">Sec. 47a-1. Definitions.</span>, its <p> paragraphs and a navigation table that ends it; the source, history and annotation paragraphs are left out.
Python cannot verify the site's new GoDaddy certificate chain on its own, so the chain is added to the trusted certificates below. URL patterns follow Vaquill-AI/open-us-law (Apache-2.0).
"""
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

from ..fmt import Corpus, Group, Section
from .common import AGENT, text, title_case

SITE = "https://www.cga.ct.gov"
PUB = SITE + "/current/pub/"
SOURCE = "https://www.cga.ct.gov/current/pub/titles.htm (Connecticut General Assembly)"
TITLE_LINK = re.compile(r'href="(title_[0-9a-z]+\.htm)"', re.IGNORECASE)
CHAPTER_LINK = re.compile(r'href="(chap_[0-9a-z]+\.htm)"', re.IGNORECASE)
# Only part headings are matched among the h tags, because a few other h tags on these pages are never closed.
TOKEN = re.compile(r'<h[2-6] class="((?:sub)?part-(?:no|name))"[^>]*>(.*?)</h[2-6]>|<table\b([^>]*)>(.*?)</table>|<p\b([^>]*)>(.*?)</p>', re.DOTALL | re.IGNORECASE)
CATCHLINE = re.compile(r'<span class="catchln" id="([^"]+)">(.*?)</span>(.*)$', re.DOTALL | re.IGNORECASE)
HEAD = re.compile(r"^Secs?\.\s*([0-9][0-9A-Za-z.\-]*(?:\s+(?:to|and)\s+[0-9][0-9A-Za-z.\-]*)?)\.\s*(.*)$")
# Editorial paragraphs: the Public Act source, the amendment history, court annotations, cross-references and chapter notes.
NOT_LAW = ("source", "history", "annotation", "cross-ref", "front-note", "toc_")
GONE = re.compile(r"^(Repealed|Reserved|Transferred|Renumbered|Expired|Obsolete|Omitted)\b", re.IGNORECASE)
# A repealed section keeps its old catchline and one line such as "Section 53a-46 is repealed, effective October 1, 2003."
REPEAL_NOTE = re.compile(r"^Sections? .{1,80}? (is|are) repealed\b[^.]*\.?$")
FORMERLY = re.compile(r"^\(Formerly Secs?\.[^)]*\)\.?\s*")

# www.cga.ct.gov sends only its own certificate, issued by "Go Daddy Secure Certificate Authority - G2" (seen from GitHub's machines on 28/11/2026), so that intermediate is trusted here; it chains to "Go Daddy Root Certificate Authority - G2", which is in the system store.
# GoDaddy's newer "TLS Intermediate CA DV - R1v1" and its cross-signed R1 are kept too, for when the site renews with them; all come from https://certs.godaddy.com/repository/ and verification and host-name checks stay on.
GODADDY_CHAIN = """
-----BEGIN CERTIFICATE-----
MIIE0DCCA7igAwIBAgIBBzANBgkqhkiG9w0BAQsFADCBgzELMAkGA1UEBhMCVVMx
EDAOBgNVBAgTB0FyaXpvbmExEzARBgNVBAcTClNjb3R0c2RhbGUxGjAYBgNVBAoT
EUdvRGFkZHkuY29tLCBJbmMuMTEwLwYDVQQDEyhHbyBEYWRkeSBSb290IENlcnRp
ZmljYXRlIEF1dGhvcml0eSAtIEcyMB4XDTExMDUwMzA3MDAwMFoXDTMxMDUwMzA3
MDAwMFowgbQxCzAJBgNVBAYTAlVTMRAwDgYDVQQIEwdBcml6b25hMRMwEQYDVQQH
EwpTY290dHNkYWxlMRowGAYDVQQKExFHb0RhZGR5LmNvbSwgSW5jLjEtMCsGA1UE
CxMkaHR0cDovL2NlcnRzLmdvZGFkZHkuY29tL3JlcG9zaXRvcnkvMTMwMQYDVQQD
EypHbyBEYWRkeSBTZWN1cmUgQ2VydGlmaWNhdGUgQXV0aG9yaXR5IC0gRzIwggEi
MA0GCSqGSIb3DQEBAQUAA4IBDwAwggEKAoIBAQC54MsQ1K92vdSTYuswZLiBCGzD
BNliF44v/z5lz4/OYuY8UhzaFkVLVat4a2ODYpDOD2lsmcgaFItMzEUz6ojcnqOv
K/6AYZ15V8TPLvQ/MDxdR/yaFrzDN5ZBUY4RS1T4KL7QjL7wMDge87Am+GZHY23e
cSZHjzhHU9FGHbTj3ADqRay9vHHZqm8A29vNMDp5T19MR/gd71vCxJ1gO7GyQ5HY
pDNO6rPWJ0+tJYqlxvTV0KaudAVkV4i1RFXULSo6Pvi4vekyCgKUZMQWOlDxSq7n
eTOvDCAHf+jfBDnCaQJsY1L6d8EbyHSHyLmTGFBUNUtpTrw700kuH9zB0lL7AgMB
AAGjggEaMIIBFjAPBgNVHRMBAf8EBTADAQH/MA4GA1UdDwEB/wQEAwIBBjAdBgNV
HQ4EFgQUQMK9J47MNIMwojPX+2yz8LQsgM4wHwYDVR0jBBgwFoAUOpqFBxBnKLbv
9r0FQW4gwZTaD94wNAYIKwYBBQUHAQEEKDAmMCQGCCsGAQUFBzABhhhodHRwOi8v
b2NzcC5nb2RhZGR5LmNvbS8wNQYDVR0fBC4wLDAqoCigJoYkaHR0cDovL2NybC5n
b2RhZGR5LmNvbS9nZHJvb3QtZzIuY3JsMEYGA1UdIAQ/MD0wOwYEVR0gADAzMDEG
CCsGAQUFBwIBFiVodHRwczovL2NlcnRzLmdvZGFkZHkuY29tL3JlcG9zaXRvcnkv
MA0GCSqGSIb3DQEBCwUAA4IBAQAIfmyTEMg4uJapkEv/oV9PBO9sPpyIBslQj6Zz
91cxG7685C/b+LrTW+C05+Z5Yg4MotdqY3MxtfWoSKQ7CC2iXZDXtHwlTxFWMMS2
RJ17LJ3lXubvDGGqv+QqG+6EnriDfcFDzkSnE3ANkR/0yBOtg2DZ2HKocyQetawi
DsoXiWJYRBuriSUBAA/NxBti21G00w9RKpv0vHP8ds42pM3Z2Czqrpv1KrKQ0U11
GIo/ikGQI31bS/6kA1ibRrLDYGCD+H1QQc7CoZDDu+8CL9IVVO5EFdkKrqeKM+2x
LXY2JtwE65/3YR8V3Idv7kaWKK2hJn0KCacuBKONvPi8BDAB
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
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
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
MIIFhjCCBG6gAwIBAgIRAJDebH+ztQs8BhdyT8E0Aq0wDQYJKoZIhvcNAQELBQAw
gYMxCzAJBgNVBAYTAlVTMRAwDgYDVQQIEwdBcml6b25hMRMwEQYDVQQHEwpTY290
dHNkYWxlMRowGAYDVQQKExFHb0RhZGR5LmNvbSwgSW5jLjExMC8GA1UEAxMoR28g
RGFkZHkgUm9vdCBDZXJ0aWZpY2F0ZSBBdXRob3JpdHkgLSBHMjAeFw0yNTA5MjQx
MjAwMDBaFw0zNzEyMzEyMzU5NTlaMEYxCzAJBgNVBAYTAlVTMRQwEgYDVQQKEwtH
b0RhZGR5LmNvbTEhMB8GA1UEAxMYR29EYWRkeSBUTFMgUm9vdCBDQSAtIFIxMIIC
IjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEAwutyndeeSeRO9j0jUjOxADwr
++nlMlGJiwJlYyK1fEYf7IPX50+4LmdXO7oEuVdZnx/sTtyzuUYFR7KB5vYKysRL
HW4W0HxHclHhQ4Aw0T8quVgXAcHJ0XUmFy20wQSSiMGq30h/4qzwajYF7isgCPj3
nIXMCsA9zwDHaTIaCp/1KXRLVJRvGS681Giaxve42D6txJaDjNRWLFCKMhmbYAgH
E1b2DNqCGzp2eiDquCrAFgqTtY2Fk58BOSr8YdT2CWeaKIwx4U8raSqj1g1aTXs3
MRiasGnoQsnAzCG66lcuJ+ag4AvZrG+Q7VyLrpYoHE8Hk4+DLlZ92FinuXYDPx30
wMpYJjA9OlGPB/jUCAYqGvAyMQn4f+0b7C7u9YfQGT4F+XaAG03IaO85sYkcyAm6
w8BINtZOEFrDg+sDqwpM09pAJi1UJiLqH8lcHf0/aKVOLF4L2GIQWY+TCmWCN/+3
/sK8XpegJEgWRTa9Rg3lZD26kthFMxkhWsc7Ec5zF6+9sPaNK4jPZnJ1ZZ3BLOhB
vyDn9uaF+tfAs+UIBmGHH4TmWMz84uWRrJKiLfmYYTgxU5+V33gnubXVR5jvq3jd
EgZbQcXt/CbnnoLe2F3vRFncpbBKI4ElAbMMzONj5HneQmdSWM9KVKoN6ZQTV+wb
t684+CtlJdzys/ZZMDECAwEAAaOCAS8wggErMA4GA1UdDwEB/wQEAwIBhjATBgNV
HSUEDDAKBggrBgEFBQcDATAPBgNVHRMBAf8EBTADAQH/MB0GA1UdDgQWBBTsUhGV
cHMZyN7KSEOXSxw1JCJDUDAfBgNVHSMEGDAWgBQ6moUHEGcotu/2vQVBbiDBlNoP
3jBUBggrBgEFBQcBAQRIMEYwRAYIKwYBBQUHMAKGOGh0dHA6Ly9jZXJ0aWZpY2F0
ZXMuZ29kYWRkeS5jb20vcmVwb3NpdG9yeS9nZHJvb3QtZzIuY3J0MCYGA1UdIAQf
MB0wCAYGZ4EMAQIBMAgGBmeBDAECAjAHBgVngQwBATA1BgNVHR8ELjAsMCqgKKAm
hiRodHRwOi8vY3JsLmdvZGFkZHkuY29tL2dkcm9vdC1nMi5jcmwwDQYJKoZIhvcN
AQELBQADggEBAEhbCwX1uaC5L9mJ+D6X4P/VH6Q2+zfX+dXnEBNNoE/xqboBmdFg
4SPi0+cRl1DBGELmn7L3wXdzuTh+e4bHIgvbzoZL8UJjQbTfE5w/EUU9tn0vsPxh
MgN2uWpme0gEGNTwUoX9D36vh1cDardevHaSbNYXRPR40Hrv5dHgoP0FVeaCZ09u
q2mtRVg6PSIQE5ycT2gPrbFxfo+lF/zxCy6BXkf46toy8AVz30rAYkVBNSqGANO0
rAeYLisohAJC59e+sjjxyFL9i8iYuD1PjUUYTNtQPPeOQKAhAmEphJ0iWPt98lrI
NaewsVVCcxYIgvifrn/Ptta4PPW7Z35c+Yc=
-----END CERTIFICATE-----
"""


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", value)]


def opener():
    context = ssl.create_default_context()
    context.load_verify_locations(cadata=GODADDY_CHAIN)
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))


def download(open_url, url, delay, tries=3):
    """One page, waiting `delay` seconds after it; network errors are retried, then raised."""
    last = None
    for attempt in range(tries):
        try:
            with open_url.open(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=120) as response:
                data = response.read()
            time.sleep(delay)
            return data
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise
            last = error
        except ssl.SSLCertVerificationError as error:
            raise SystemExit(f"{url}: {error}. The site's certificate chain changed; update GODADDY_CHAIN in ct.py.")
        except Exception as error:
            last = error
        time.sleep(5 * (attempt + 1))
    raise last


def robots_rules(open_url):
    """Crawl-delay and Disallow prefixes that apply to "*"; an unreadable robots.txt means none."""
    try:
        lines = download(open_url, SITE + "/robots.txt", 1).decode("utf-8", errors="replace").splitlines()
    except Exception as error:
        print(f"robots.txt: {error}")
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
        if applies and key.lower() == "crawl-delay":
            try:
                delay = max(delay, float(value))
            except ValueError:
                pass
        elif applies and key.lower() == "disallow" and value:
            disallow.append(value)
    return delay, disallow


def fetch_chapter(open_url, dest, name, delay):
    target = dest / name
    if target.exists():
        return
    try:
        page = download(open_url, PUB + name, delay)
    except SystemExit:
        raise
    except Exception as error:
        print(f"{name}: {error}")
        return
    if b'class="catchln"' in page:
        target.write_bytes(page)
    else:
        print(f"{name}: no sections")


def fetch(dest, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    open_url = opener()
    crawl_delay, disallow = robots_rules(open_url)
    if any("/current/pub/".startswith(rule) for rule in disallow):
        raise SystemExit("robots.txt disallows /current/pub/")
    delay = max(1.0, crawl_delay)
    print(f"robots.txt: crawl-delay {crawl_delay or 'none'}, disallow {disallow}; waiting {delay} s per request")
    titles = list(dict.fromkeys(TITLE_LINK.findall(download(open_url, PUB + "titles.htm", delay).decode("utf-8", errors="replace"))))
    print(f"{len(titles)} titles: {titles[:3]}")
    chapters = []
    for title in titles:
        try:
            page = download(open_url, PUB + title, delay).decode("utf-8", errors="replace")
        except Exception as error:
            print(f"{title}: {error}")
            continue
        chapters += [c for c in dict.fromkeys(CHAPTER_LINK.findall(page)) if c not in chapters]
    print(f"{len(chapters)} chapters: {chapters[:3]}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda name: fetch_chapter(open_url, dest, name, delay), chapters))


def table_lines(inner):
    rows = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", inner, re.DOTALL | re.IGNORECASE):
        cells = [text(c) for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.DOTALL | re.IGNORECASE)]
        line = " | ".join(c for c in cells if c)
        if line:
            rows.append(line)
    return rows


def chapter_items(page, name):
    """Groups and sections of a chapter page, in order."""
    # The table of contents ends at its last toc_catchln line; sections come after it.
    toc_end = page.rfind('class="toc_catchln"')
    body = page[page.find("</p>", toc_end) if toc_end >= 0 else 0:]
    items, current, pending = [], None, ""
    for h_kind, h_inner, t_attrs, t_inner, p_attrs, p_inner in TOKEN.findall(body):
        if h_kind:
            # "PART I*" carries a footnote mark that points at an editorial note.
            heading = text(h_inner).replace("*", "").strip()
            if h_kind.lower().endswith("-no"):
                pending = heading
            else:
                items.append(Group(f"{pending.rstrip('.')}. {heading}" if pending else heading))
                pending = ""
            current = None
        elif t_attrs or t_inner:
            if "nav_tbl" in t_attrs:
                current = None
            elif current is not None:
                current["lines"] += table_lines(t_inner)
        else:
            match = CATCHLINE.search(p_inner)
            if match:
                head = HEAD.match(text(match.group(2)))
                if not head:
                    current = None
                    continue
                current = {"anchor": match.group(1), "sid": head.group(1), "heading": FORMERLY.sub("", head.group(2)).rstrip(".").strip(), "lines": []}
                items.append(current)
                first = text(match.group(3))
                if first:
                    current["lines"].append(first)
            elif current is not None and not any(word in p_attrs.lower() for word in NOT_LAW):
                line = text(p_inner)
                if line:
                    current["lines"].append(line)
    out = []
    for item in items:
        if isinstance(item, Group):
            out.append(item)
            continue
        lines = item["lines"]
        if lines and all(REPEAL_NOTE.match(line) for line in lines):
            continue
        # A moved or reserved number keeps only a one-line note, which is not law.
        if all(GONE.match(line) for line in lines) and (not item["heading"] or GONE.match(item["heading"]) or item["anchor"].startswith("secs_")):
            continue
        sid = item["sid"]
        out.append(Section(sid, item["heading"], lines, f"Conn. Gen. Stat. § {sid}", f"{PUB}{name}#{item['anchor']}"))
    while out and isinstance(out[-1], Group):
        out.pop()
    return out


def build(source, out):
    corpus = Corpus(out, "us-ct", "Connecticut law", SOURCE)
    for path in sorted(Path(source).glob("chap_*.htm"), key=lambda p: natural(p.stem)):
        page = path.read_text(encoding="utf-8", errors="replace")
        items = chapter_items(page, path.name)
        sections = [i for i in items if isinstance(i, Section)]
        if not sections:
            continue
        number = path.stem[len("chap_"):].lstrip("0") or "0"
        name = re.search(r'<h2 class="chap-name">(.*?)</h2>', page, re.DOTALL)
        chapter_name = title_case(text(name.group(1)).replace("*", "")) if name else ""
        title = sections[0].sid.split("-", 1)[0]
        doc_title = f"Connecticut General Statutes Title {title}, Chapter {number}" + (f". {chapter_name}" if chapter_name else "")
        meta = {"title": doc_title, "title_number": title, "chapter": number, "source": PUB + path.name}
        corpus.add(f"title-{title}/ch-{number}", doc_title, meta, items, label=f"Chapter {number}", extent="Connecticut")
    return corpus.finish({"attribution": "Connecticut General Statutes, from the Connecticut General Assembly (cga.ct.gov)."})


SAMPLES = [
    ("Conn. Gen. Stat. § 47a-21", "security deposit"),
    ("Conn. Gen. Stat. § 47a-1", "means all agreements, written or oral"),
]
# About 70% of the 16,082 sections Vaquill-AI/open-us-law published for Connecticut in 2026 (its own estimate is 17,000 to 20,000).
MIN_SECTIONS = 11000
