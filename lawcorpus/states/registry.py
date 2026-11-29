"""Which module builds which US state, and the states left out on purpose."""
import importlib

# No usable source today: the official code is only on a LexisNexis site that forbids building a database, or the state claims copyright.
UNAVAILABLE = {
    "ga": "official code only on a LexisNexis site whose terms forbid building a database",
    "tn": "official code only on LexisNexis; a public records suit for an electronic copy failed in 2024",
    "ar": "LexisNexis is the official publisher; the free code is for non-commercial use",
    "ms": "the state says its laws are copyrighted (Miss. Code § 1-1-9)",
    "nm": "the only official copy is NMOneSource, which sits behind DataDome bot protection (checked from GitHub 29/11/2026)",
}

# Colorado (co.py) is built by hand on the AI Judge Mac mini and kept out of tools/sets.txt, so it is not published here until the statement C.R.S. 2-5-118 asks of republishers is sent.


def module(state):
    if state in UNAVAILABLE:
        raise SystemExit(f"us-{state} is left out: {UNAVAILABLE[state]}")
    try:
        return importlib.import_module(f"lawcorpus.states.{state}")
    except ModuleNotFoundError:
        raise SystemExit(f"no builder for us-{state} yet")
