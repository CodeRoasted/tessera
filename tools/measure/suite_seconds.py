"""Where the suite's seconds go, and which tests run no line that a dearer reading of them does not: from a run recorded
per test.

usage: python3 tools/measure/suite_seconds.py HITS [--root TREE] [--top N] [--twins] [--least SECONDS]

HITS is the directory of the record: `times`, one JSON list `[nodeid, seconds]` a line, and one file for each process,
where `T <nodeid>` precedes the `file:line` that this process first ran in that test. It prints the seconds by file and
by criterion, and the N dearest tests with their engine-side cost: how many processes ran product code for each.

With --twins it prints the pairs of tests that cite one criterion, or stand in one file, where every line the first
runs is run by the second too, the first costing SECONDS or more. The same lines are not the same proof: a pair is a
candidate, to be judged by faults (tools/mutation/plant.py) that one of the two lets through.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


def times_of(hits: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in (hits / "times").read_text("utf-8").splitlines():
        if line.endswith("]"):
            nodeid, seconds = json.loads(line)
            out[nodeid] = seconds
    return out


def lines_of(hits: Path, wanted: set[str]) -> tuple[dict[str, int], dict[str, int]]:
    """For each test, the lines it ran as the bits of one number, and how many processes ran some of them."""
    numbers: dict[str, int] = {}
    ran: dict[str, int] = defaultdict(int)
    processes: dict[str, int] = defaultdict(int)
    for path in hits.iterdir():
        if not path.name.isdigit():
            continue
        parts = path.read_text("utf-8", "replace").split("T ")
        for part in parts[1:]:
            nodeid, _, body = part.partition("\n")
            if nodeid in wanted and body:
                bits = 0
                for place in body.split("\n"):
                    if place:
                        bits |= 1 << numbers.setdefault(place, len(numbers))
                ran[nodeid] |= bits
                processes[nodeid] += 1
    return ran, processes


def function_of(nodeid: str) -> str:
    return nodeid.partition("[")[0]


def criteria(root: Path) -> dict[str, set[str]]:
    """The criteria each test function names, in its name or in its refs line."""
    out: dict[str, set[str]] = defaultdict(set)
    for path in (root / "tests").rglob("test_*.py"):
        name, current = path.relative_to(root).as_posix(), ""
        for line in path.read_text("utf-8").splitlines():
            if found := re.match(r"\s*def (test_\w+)", line):
                current = f"{name}::{found[1]}"
                out[current] |= {f"AC-{n}" for n in re.findall(r"(?<![a-z])ac(\d+)", found[1])}
            elif current and line.strip().startswith("# refs:"):
                out[current] |= set(re.findall(r"AC-\d+", line))
    return out


def table(title: str, sums: dict[str, list[float]], top: int) -> None:
    whole = sum(sum(values) for values in sums.values())
    print(f"\n{title}\n{'seconds':>8} {'share':>6} {'tests':>6}")
    for key, values in sorted(sums.items(), key=lambda item: -sum(item[1]))[:top]:
        print(f"{sum(values):8.0f} {100 * sum(values) / whole:5.1f}% {len(values):6} {key}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hits", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--top", type=int, default=50)
    parser.add_argument("--twins", action="store_true")
    parser.add_argument("--least", type=float, default=2.0)
    args = parser.parse_args()
    times = times_of(args.hits)
    named = criteria(args.root)
    print(f"{len(times)} tests, {sum(times.values()):.0f} s of test time")
    by_file: dict[str, list[float]] = defaultdict(list)
    by_criterion: dict[str, list[float]] = defaultdict(list)
    for nodeid, seconds in times.items():
        by_file[nodeid.partition("::")[0]].append(seconds)
        for criterion in named.get(function_of(nodeid)) or {"no criterion"}:
            by_criterion[criterion].append(seconds)
    table("by file", by_file, args.top)
    table("by criterion (a test that names two counts in both)", by_criterion, args.top)
    ran, processes = lines_of(args.hits, set(times))
    print(f"\ndearest tests\n{'seconds':>8} {'processes':>9}")
    for nodeid, seconds in sorted(times.items(), key=lambda item: -item[1])[:args.top]:
        print(f"{seconds:8.1f} {processes.get(nodeid, 0):9} {nodeid}")
    if args.twins:
        print(f"\nevery line of the first is run by the second\n{'seconds':>8} {'of the 2nd':>10} {'lines':>6} {'of':>6}")
        functions: dict[str, int] = defaultdict(int)
        cost: dict[str, float] = defaultdict(float)
        for nodeid, seconds in times.items():
            functions[function_of(nodeid)] |= ran.get(nodeid, 0)
            cost[function_of(nodeid)] += seconds
        found = []
        for one, bits in functions.items():
            if not bits or cost[one] < args.least:
                continue
            near = [other for other in functions if other != one and functions[other] and (
                other.partition("::")[0] == one.partition("::")[0] or named[one] & named[other])]
            within = [other for other in near if bits & ~functions[other] == 0]
            if within:
                closest = min(within, key=lambda other: functions[other].bit_count())
                found.append((bits.bit_count() / functions[closest].bit_count(), one, closest))
        for _, one, other in sorted(found, reverse=True)[:args.top]:
            print(f"{cost[one]:8.1f} {cost[other]:10.1f} {functions[one].bit_count():6} "
                  f"{functions[other].bit_count():6} {one}\n{'':34}{other}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
