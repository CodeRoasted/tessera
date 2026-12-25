"""What the tests workflow's parts ran, and its verdict over them (.github/workflows/tests.yml, CONTRIBUTING.md).

    python3 tools/tests_ran.py record JUNIT OUT
    python3 tools/tests_ran.py verify DIR

`record` reduces a part's JUnit report to one line per test, its class name, name, outcome (`passed`, `failure`,
`error` or `skipped`) and seconds (which tools/preflight_select.py reads), tab-separated, and nothing else of the
report, so no failure's text or captured output leaves
the job (the log's secret masking does not reach an artifact). It prints the count of lines written.

`verify` is a leg's one verdict: DIR holds the files `part-<part>.tsv` the leg's parts recorded, and it exits 0 only
when they are the files of the parts the environment's MARKS and SHARDS name (`1` to SHARDS for `not slow`; `slow`
for `slow`, or `slow-1` to `slow-<SLOW_SHARDS>` where the environment sets it; both for `all`) and the tests they ran are, each exactly once, the tests a collection of its own selects
for MARKS. The second producer is pytest's own collection here, against the names the parts' JUnit reports carry,
mapped by the function pytest's JUnit report itself names a test with. So a slice lost, a test run twice, or a test
no slice took fails it."""

from __future__ import annotations

import collections
import os
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ElementTree

OUTCOMES = ("failure", "error", "skipped")


def record(junit: str, out: str) -> int:
    lines = []
    for case in ElementTree.parse(junit).getroot().iter("testcase"):
        outcome = next((child.tag for child in case if child.tag in OUTCOMES), "passed")
        lines.append(f"{case.get('classname')}\t{case.get('name')}\t{outcome}\t{case.get('time')}\n")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out).write_bytes("".join(lines).encode("utf-8"))
    print(len(lines))
    return 0


def collected(mark: str) -> set[tuple[str, str]]:
    from _pytest.junitxml import mangle_test_address

    out = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q", "-m", mark],
                         capture_output=True, text=True, check=True).stdout
    ids = out[:out.index("\n\n")].splitlines()
    assert ids and all("::" in nodeid for nodeid in ids), out[-2000:]
    return {(".".join(names[:-1]), names[-1]) for names in map(mangle_test_address, ids)}


def verify(directory: str) -> int:
    marks, shards, ran = os.environ["MARKS"], int(os.environ["SHARDS"]), pathlib.Path(directory)
    slow = [f"slow-{k}" for k in range(1, int(os.environ.get("SLOW_SHARDS", "0")) + 1)] or ["slow"]
    parts = [str(k) for k in range(1, shards + 1)] * (marks != "slow") + slow * (marks != "not slow")
    found = sorted(path.name for path in ran.iterdir())
    if found != sorted(f"part-{part}.tsv" for part in parts):
        print(f"marks {marks}: the parts reported {found}, not those of {parts}")
        return 1
    expected: set[tuple[str, str]] = set()
    for mark in ["not slow"] * (marks != "slow") + ["slow"] * (marks != "not slow"):
        expected |= collected(mark)
    runs: collections.Counter = collections.Counter()
    outcomes: collections.Counter = collections.Counter()
    for part in parts:
        lines = (ran / f"part-{part}.tsv").read_text("utf-8").splitlines()
        tally = collections.Counter(line.split("\t")[2] for line in lines)
        print(f"part {part}: {len(lines)} tests, {dict(sorted(tally.items()))}")
        outcomes += tally
        runs.update(tuple(line.split("\t")[:2]) for line in lines)
    twice = sorted(test for test, count in runs.items() if count > 1)
    missing, extra = sorted(expected - set(runs)), sorted(set(runs) - expected)
    print(f"collected {len(expected)}, ran {sum(runs.values())}, {dict(sorted(outcomes.items()))}")
    for label, tests in (("ran twice", twice), ("collected, never ran", missing), ("ran, never collected", extra)):
        for test in tests[:50]:
            print(f"{label}: {test[0]}::{test[1]}")
    return 1 if twice or missing or extra else 0


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "record":
        return record(argv[1], argv[2])
    if len(argv) == 2 and argv[0] == "verify":
        return verify(argv[1])
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
