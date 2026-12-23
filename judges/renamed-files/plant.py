#!/usr/bin/env python3
"""One fault planted in a copy of a build, then the tests named for it and the generator run on the copy.

usage: plant.py <commit> <fault> [--tests <commit>] [--seeds 0:400] [--seconds 50] [--parts 2] [--only kinds] [--patch file]
       plant.py --list
The patch is faults/<fault>.patch, or faults/<fault>@<12 of the commit>.patch when that build needs its own: a `git diff`
of src/ that breaks the clause and nothing else. Exit 0: the fault was seen (KILLED). 1: it SURVIVED. 2: no patch, or it
does not apply."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

from faults import FAULTS
from parts import HERE, SLOT, build, overlaid


def main() -> int:
    if "--list" in sys.argv:
        for name, (clause, tests, kinds) in FAULTS.items():
            ready = sorted(p.name for p in (HERE / "faults").glob(f"{name}*.patch"))
            print(f"{name}: {clause}\n    tests: {', '.join(t.split('/')[-1] for t in tests)}; generator: {kinds or 'does not reach it'}"
                  f"; patch: {', '.join(ready) or 'to write'}")
        return 0
    ask = argparse.ArgumentParser()
    ask.add_argument("commit"), ask.add_argument("fault"), ask.add_argument("--tests"), ask.add_argument("--patch")
    ask.add_argument("--seeds", default="0:400"), ask.add_argument("--seconds", default="50")
    ask.add_argument("--parts", type=int, default=2), ask.add_argument("--only")
    ask.add_argument("--no-tests", action="store_true"), ask.add_argument("--no-generator", action="store_true")
    a = ask.parse_args()
    clause, tests, kinds = FAULTS.get(a.fault, ("(not in faults.py)", [], ""))
    source = overlaid(a.commit, a.tests) if a.tests else build(a.commit)
    patch = next((p for p in (Path(a.patch or "/nowhere"), HERE / f"faults/{a.fault}@{build(a.commit).name[:12]}.patch",
                              HERE / f"faults/{a.fault}.patch") if p.is_file()), None)
    if patch is None:
        print(f"no patch: write faults/{a.fault}.patch, which breaks this clause: {clause}")
        return 2
    copy = HERE / "builds" / f"{source.name}+{a.fault}"
    subprocess.run(["rm", "-rf", copy], check=True)
    subprocess.run(["cp", "-r", source, copy], check=True)
    if subprocess.run(["git", "apply", "--whitespace=nowarn", patch.resolve()], cwd=copy).returncode:
        print(f"{patch.name} does not apply to {source.name}")
        return 2
    print(f"{a.fault}: {clause}")
    only = a.only if a.only is not None else kinds
    runs = []
    there = [t for t in tests if (copy / t).exists()]
    if there and not a.no_tests:
        runs.append(("tests", subprocess.Popen([SLOT, "part", "python3", "-m", "pytest", "-q", "-x", "--tb=line", "-p", "no:cacheprovider",
                                                *there], cwd=copy, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    for part in range(0 if a.no_generator or not (only or a.only is not None) else a.parts):
        runs.append((f"generator {part}", subprocess.Popen(
            [SLOT, "part", "python3", HERE / "gen.py", "--build", copy, "--part", f"{part}/{a.parts}", "--seeds", a.seeds,
             "--seconds", a.seconds, "--stop", "1", "--only", only], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    seen = False
    for name, p in runs:
        out = p.communicate()[0]
        seen |= p.returncode == 1
        lines = [x for x in out.splitlines() if re.match(r"FAILED|part |\d+ (passed|failed)|.* (passed|failed) in ", x)]
        print(f"  {name}: exit {p.returncode}: " + " | ".join(x[:420] for x in lines[-3:]))
    print("KILLED" if seen else "SURVIVED")
    subprocess.run(["rm", "-rf", copy], check=True)
    return 0 if seen else 1


if __name__ == "__main__":
    sys.exit(main())
