"""Which module builds which US state, and the states left out on purpose."""
import importlib

# No usable source today: the official code is only on a LexisNexis site that forbids building a database, or the state claims copyright.
UNAVAILABLE = {
    "ga": "official code only on a LexisNexis site whose terms forbid building a database",
    "tn": "official code only on LexisNexis; a public records suit for an electronic copy failed in 2024",
    "ar": "LexisNexis is the official publisher; the free code is for non-commercial use",
    "ms": "the state says its laws are copyrighted (Miss. Code § 1-1-9)",
    "wa": "the Statute Law Committee claims copyright and asks commercial users to contact it",
    "ma": "terms allow only fair use of material the General Court owns",
    "az": "all rights reserved, and robots.txt asks for 120 seconds between requests",
    "co": "Colo. Rev. Stat. § 2-5-115 reserves copyright to the state",
    "nm": "NMOneSource belongs to the Compilation Commission, terms not checked",
    # oh.py is kept for the day this changes.
    "oh": "codes.ohio.gov's robots.txt is Disallow: / for every crawler",
    "ok": "oscn.net's and oklegislature.gov's robots.txt are Disallow: / for every crawler",
    "ks": "kslegislature.gov prints a Revisor of Statutes copyright notice under each statute, and ksrevisor.gov answers with a bot check",
}


def module(state):
    if state in UNAVAILABLE:
        raise SystemExit(f"us-{state} is left out: {UNAVAILABLE[state]}")
    try:
        return importlib.import_module(f"lawcorpus.states.{state}")
    except ModuleNotFoundError:
        raise SystemExit(f"no builder for us-{state} yet")
