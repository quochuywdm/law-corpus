"""Which module builds which US state, and the states left out on purpose."""
import importlib

# No source today, not even RegLab's 2023 copy.
UNAVAILABLE = {}

# Built from RegLab's copy of Justia's 2023 codes (reglab.py) because no official source answers: Georgia, Tennessee and Arkansas publish only on LexisNexis sites, Mississippi says its laws are copyrighted (Miss. Code § 1-1-9), New Mexico sits behind DataDome, New York's API needs NY_API_KEY, and Indiana and West Virginia do not answer GitHub (checked 29/11/2026).
# Take a state out of this set to go back to its own builder (ny.py, in.py, wv.py) once its source answers.
FROM_REGLAB = {"ga", "tn", "ar", "ms", "nm", "ny", "in", "wv"}

# Colorado (co.py) is built by hand on the AI Judge Mac mini and kept out of tools/sets.txt, so it is not published here until the statement C.R.S. 2-5-118 asks of republishers is sent.


def module(state):
    if state in FROM_REGLAB:
        from .reglab import State
        return State(state)
    if state in UNAVAILABLE:
        raise SystemExit(f"us-{state} is left out: {UNAVAILABLE[state]}")
    try:
        return importlib.import_module(f"lawcorpus.states.{state}")
    except ModuleNotFoundError:
        raise SystemExit(f"no builder for us-{state} yet")
