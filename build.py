#!/usr/bin/env python3
"""Build one jurisdiction from its source checkout into the shared format, then check it.

  build.py us-federal SOURCE OUT      (the US Code)
  build.py uk SOURCE OUT
  build.py ca-federal SOURCE OUT
  build.py de-federal SOURCE OUT
  build.py vn-vbpl SOURCE OUT         (Vietnam's constitution, codes, laws and ordinances from vbpl.vn)
  build.py vn-phapdien SOURCE OUT     (Vietnam's Bộ pháp điển, from the zip in sources/vn-phapdien)
  build.py us-constitution SOURCE OUT
  build.py us-cfr SOURCE OUT
  build.py us-rules SOURCE OUT
  build.py ca-xx SOURCE OUT                (a Canadian province, see lawcorpus/provinces)
  build.py us-xx-constitution SOURCE OUT   (a state's constitution, see lawcorpus/constitutions)
  build.py us-xx SOURCE OUT          (a US state, see lawcorpus/states)

Exits non-zero when the checks fail, so a broken source never replaces a published corpus.
"""
import importlib
import json
import re
import sys

from lawcorpus import ca, cfr, de, fmt, uk, usc, usconst, usrules, vn_phapdien, vn_vbpl
from lawcorpus.states import registry


def module_for(jurisdiction):
    if jurisdiction == "uk":
        return uk
    if jurisdiction == "ca-federal":
        return ca
    if jurisdiction == "us-federal":
        return usc
    if jurisdiction == "de-federal":
        return de
    if jurisdiction == "vn-phapdien":
        return vn_phapdien
    if jurisdiction == "vn-vbpl":
        return vn_vbpl
    if jurisdiction == "us-constitution":
        return usconst
    if jurisdiction == "us-cfr":
        return cfr
    if jurisdiction == "us-rules":
        return usrules
    province = re.fullmatch(r"ca-([a-z]{2})", jurisdiction)
    if province:
        return importlib.import_module(f"lawcorpus.provinces.{province.group(1)}")
    state_constitution = re.fullmatch(r"us-([a-z]{2})-constitution", jurisdiction)
    if state_constitution:
        return importlib.import_module(f"lawcorpus.constitutions.{state_constitution.group(1)}")
    if jurisdiction.startswith("us-"):
        return registry.module(jurisdiction[3:])
    raise SystemExit(f"unknown jurisdiction {jurisdiction}")


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    jurisdiction, source, out = sys.argv[1:]
    module = module_for(jurisdiction)
    manifest = module.build(source, out)
    print(json.dumps(manifest, indent=2))
    # The US Code keeps one file per section, so it brings its own check.
    problems = module.check(out) if hasattr(module, "check") else fmt.check(out, module.SAMPLES, module.MIN_SECTIONS)
    for problem in problems:
        print("CHECK FAILED:", problem, file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
