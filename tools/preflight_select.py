"""Writes `tools/preflight.tsv`, the tests of the preflight and their order, from fresh data.

usage: python3 tools/preflight_select.py --run ID [--failed N] [--seconds N] [--data DIR] [--write]

The preflight (`tools/suite.py --preflight`, the job `preflight` of .github/workflows/tests.yml) runs the tests that go
red most, before the rest of the suite. Every test marked `reads_repository` or `runs_scripts` is in it by its
mark. This tool adds others, and orders them all, from three sources:

  * the seconds: what the parts of the whole run ID recorded for each test (its artifacts `ran-part-*`, kept a week, so
    ID is a green run of the last week: the nightly one, or a dispatch);
  * the faults: the campaign that `tools/mutation/` keeps, each planted fault credited to the one test that turned red;
  * the red runs: the tests that failed in the last N failed runs of the workflow `tests`, read from their logs.

The tests it adds, `--seconds` of them, summed over the workers, are those worth most for each second, each function
whole: a fault that a test caught is worth 1, and a red run `RED_RUN`, then half of that for each further test taken
that was red in it, so that the run of a defect with many witnesses does not take them all. The one of `ASKED` is
always in. A test of a file of `support.order.WHOLE_FILES` is charged with the file's costly build. Left out: a test
marked `slow`, one of `support.order.LONGEST`, one that takes over `LONGEST_SECONDS` itself, and one that skipped in the
run ID.

The order is the one the preflight runs them in: the test red in the most runs first, then, among those never red, the
dearest, so that no long test is left for the end. A marked test has a line, which gives its place, only when it went
red or takes `DEAR` seconds. The tool prints what the choice would have caught, and `--write`
writes it. --data keeps what was downloaded, and a second run reads it there."""

from __future__ import annotations

import argparse
import base64
import collections
import csv
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]

from suite import PREFLIGHT, READS_REPOSITORY, RUNS_SCRIPTS, defined, function_of
from support.order import LONGEST, WHOLE_FILES

RED_RUN = 15
"""What the first witness of a red run is worth, in faults."""
LONGEST_SECONDS = 60
DEAR = 10
ASKED = ("tests/doors/test_cli_next_paste.py::"
         "test_every_clause_of_a_next_carries_a_command_or_none_and_its_text_says_which")
"""The grammar of every `next:` line the package prints: a branch breaks it without touching its test, and it reads
`src/` alone, so no mark takes it."""
FAILED = re.compile(r"Z (?:\x1b\[[\d;]*m)*(?:FAILED|ERROR) (?:\x1b\[[\d;]*m)*(tests/\S+?\.py::\w+(?:::\w+)?)")


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], cwd=ROOT, check=True, capture_output=True, encoding="utf-8",
                          errors="replace").stdout


def seconds_of(run: str, data: Path) -> tuple[dict[str, float], set[str], set[str]]:
    """The seconds of each test function in the whole run, its cases together, the functions that had a skip, and those
    of the slow parts."""
    folder = data / f"ran-{run}"
    if not folder.is_dir():
        part = data / f"ran-{run}.part"  # renamed whole, so a download cut short is never read as the run
        shutil.rmtree(part, ignore_errors=True)
        gh("run", "download", run, "--pattern", "ran-part-*", "--dir", str(part))
        part.rename(folder)
    seconds: dict[str, float] = collections.defaultdict(float)
    skipped, slow = set(), set()
    for path in sorted(folder.rglob("part-*.tsv")):
        for line in path.read_text("utf-8").splitlines():
            where, name, outcome, took = line.split("\t")
            parts = where.split(".")
            depth = next(n for n in range(len(parts), 0, -1) if parts[n - 1].startswith("test_"))
            test = function_of("::".join(["/".join(parts[:depth]) + ".py", *parts[depth:], name]))
            seconds[test] += float(took)
            if outcome == "skipped":
                skipped.add(test)
            if path.name.startswith("part-slow"):
                slow.add(test)
    if not seconds:
        raise SystemExit(f"preflight_select.py: run {run} has no artifact ran-part-*: name a whole run of the last week")
    return dict(seconds), skipped, slow


def faults() -> list[set[str]]:
    """For each fault that a test caught, that test."""
    packed = (ROOT / "tools/mutation/whole-results.tsv.gz.b64").read_text("ascii")
    rows = csv.DictReader(gzip.decompress(base64.b64decode(packed)).decode("utf-8").splitlines(), delimiter="\t",
                          quoting=csv.QUOTE_NONE)
    return [{function_of(json.loads(f'"{row["by"]}"'))} for row in rows if row["verdict"] == "killed"]


def red_runs(count: int, data: Path) -> dict[str, set[str]]:
    """For each of the last `count` failed runs in which a test failed, the functions that did."""
    found = {}
    for run in json.loads(gh("run", "list", "--workflow", "tests", "--status", "failure", "--limit", str(count),
                             "--json", "databaseId")):
        name = str(run["databaseId"])
        kept = data / f"red-{name}"
        if not kept.exists():
            kept.write_text("\n".join(sorted(set(FAILED.findall(gh("run", "view", name, "--log-failed"))))), "utf-8")
        if tests := set(kept.read_text("utf-8").split()):
            found[name] = tests
    return found


def marked() -> set[str]:
    """The test functions that carry one of the two marks, as pytest collects them."""
    listed = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q", "-m",
                             f"{READS_REPOSITORY} or {RUNS_SCRIPTS}"], cwd=ROOT, check=True, capture_output=True,
                            encoding="utf-8").stdout
    return {function_of(line) for line in listed.splitlines() if "::" in line}


def chosen(seconds: dict[str, float], caught: list[set[str]], reds: Iterable[set[str]], limit: float,
           held: Iterable[str] = ()) -> list[str]:
    """The tests of `seconds` worth most for each second beside those `held`, `limit` seconds of them at most."""
    reds, held = list(reds), set(held)
    alone = collections.Counter(test for tests in caught for test in tests)
    of = {test: [n for n, tests in enumerate(reds) if test in tests] for test in seconds}
    witnesses = [len(tests & held) for tests in reds]
    taken: list[str] = []
    left, spent = {test for test in seconds if alone[test] or of[test]} - held, 0.0

    def worth(test: str) -> tuple[float, str]:
        gain = alone[test] + sum(RED_RUN / 2 ** witnesses[run] for run in of[test])
        return gain / max(seconds[test], 0.05), test

    while left := {test for test in left if spent + seconds[test] <= limit}:
        best = max(left, key=worth)
        left.remove(best)
        taken.append(best)
        spent += seconds[best]
        for run in of[best]:
            witnesses[run] += 1
    return taken


def ordered(tests: Iterable[str], seconds: dict[str, float], red: Mapping[str, int]) -> list[str]:
    """The test red in the most runs first, then the dearest."""
    return sorted(tests, key=lambda test: (-red[test], -seconds[test], test))


def main() -> int:
    parser = argparse.ArgumentParser(prog="preflight_select.py")
    parser.add_argument("--run", required=True)
    parser.add_argument("--failed", type=int, default=140)
    parser.add_argument("--seconds", type=float, default=450)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = args.data or Path(tempfile.mkdtemp(prefix="tessera-preflight-"))
    data.mkdir(parents=True, exist_ok=True)
    print(f"preflight_select.py: the data is in {data}")
    seconds, skipped, alone = seconds_of(args.run, data)
    held = {ASKED, *marked()} & set(seconds)
    here = {name for path in {test.partition("::")[0] for test in seconds} if (ROOT / path).is_file()
            for name in defined(path, (ROOT / path).read_text("utf-8"))}
    slow = {function_of(test) for test in LONGEST} | skipped | alone
    builds = {path: max(took for test, took in seconds.items() if test.partition("::")[0] == path)
              for path in WHOLE_FILES}
    fit = {test: max(took, builds.get(test.partition("::")[0], 0)) for test, took in seconds.items()
           if test in here - slow and took <= LONGEST_SECONDS}
    caught, reds = faults(), red_runs(args.failed, data)
    red = collections.Counter(test for tests in reds.values() for test in tests)
    added = {ASKED, *chosen(fit, caught, reds.values(), args.seconds, held)}
    held |= added
    print(f"{len(held)} test functions, {len(held - added)} of them by their mark, {sum(map(seconds.get, held)):.0f} "
          f"s of tests; they catch {sum(bool(tests & held) for tests in caught)} of the {len(caught)} faults "
          f"caught, and {sum(bool(tests & held) for tests in reds.values())} of the {len(reds)} red runs "
          "in which a test failed")
    for name, tests in reds.items():
        if not tests & held:
            print(f"red run missed: {name}: {len(tests)} tests, {', '.join(sorted(tests)[:3])}")
    if args.write:
        rows = [f"{red[test]}\t{seconds[test]:.1f}\t{'caught' if test in added else 'marked'}\t{test}\n"
                for test in ordered(held, seconds, red) if test in added or red[test] or seconds[test] >= DEAR]
        PREFLIGHT.write_text("".join(rows), "utf-8", newline="\n")
        print(f"written: {PREFLIGHT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
