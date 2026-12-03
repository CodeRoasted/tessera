#!/usr/bin/env python3
"""One `check` judged in process, warm: the `Service` of the package at `--src`, on `<clone>`, no engine and no door,
the check served as the engine serves a read, inside the package's request scope when it has one (ADR-29,
`gitio.serve`), so its object reads share one reader per view as the engine's do.
Two discarded runs warm the Derived index and the process; then `--runs` timed runs. It prints, and writes to
`<out>.txt`, one line: the median (min, max) in ms, the findings, the git processes of the last run by subcommand
(every `subprocess.Popen` of `git` counted), the `git merge-base` calls and their distinct argument lists, and the
one-minute load average; and it writes the answer's canonical JSON (`json.dumps(sort_keys=True)`) to `<out>.json`,
for a byte comparison of two builds' answers.

    python3 tools/measure/check_in_process.py <clone> --src <tessr/src> --tree worktree|staged [--changed] \
        --out <prefix> [--runs 7]

The answer depends on the clone's state only: run it on a clean clone, or with the edit a row names applied first
(`findings_fixture.py`, `edit_time_budget.py`'s row W edit staged).

Linux only: it records the load average with `os.getloadavg`, which Windows lacks."""

from __future__ import annotations

import argparse
import collections
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

GIT_OPTIONS = ("-C", "-c")
"""git's global options that take a value, skipped before the subcommand."""


def subcommand(argv: list[str]) -> tuple[str, ...]:
    """A git command line without the program, its valued global options and `--no-replace-objects`."""
    rest = [word for word in argv[1:] if word != "--no-replace-objects"]
    while rest and rest[0] in GIT_OPTIONS:
        rest = rest[2:]
    return tuple(rest)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("--src", type=Path, required=True, help="the src directory of the tessr build to measure")
    parser.add_argument("--tree", choices=("worktree", "staged"), required=True)
    parser.add_argument("--changed", action="store_true")
    parser.add_argument("--out", required=True, help="the output prefix: <out>.json and <out>.txt are written")
    parser.add_argument("--runs", type=int, default=7)
    args = parser.parse_args()
    clone = args.clone.resolve()
    sys.path.insert(0, str(args.src.resolve()))
    from tessr.engine.service import Service
    from tessr.foundation import gitio

    calls: list[tuple[str, ...]] = []
    popen = subprocess.Popen

    class Counted(popen):
        def __init__(self, argv, *rest, **options):
            words = [str(word) for word in argv]
            if words and words[0] == "git":
                calls.append(subcommand(words))
            super().__init__(argv, *rest, **options)

    subprocess.Popen = Counted
    os.chdir(clone)
    service = Service(clone)

    serve = getattr(gitio, "serve", None)

    def judged() -> dict:
        service.begin_operation()
        return service.check(args.tree, args.changed, None)

    def check() -> dict:
        return serve(judged) if serve is not None else judged()

    check()
    check()
    timings = []
    for _ in range(args.runs):
        calls.clear()
        start = time.perf_counter()
        answer = check()
        timings.append((time.perf_counter() - start) * 1000.0)
    by_subcommand = collections.Counter(call[0] for call in calls if call)
    ancestry = [call for call in calls if call and call[0] == "merge-base"]
    Path(f"{args.out}.json").write_text(json.dumps(answer, sort_keys=True, default=str), encoding="utf-8")
    line = (f"check --tree {args.tree}{' --changed' if args.changed else ''}: median {statistics.median(timings):.0f} ms "
            f"(min {min(timings):.0f}, max {max(timings):.0f}) of {args.runs} warm in-process runs; "
            f"{len(answer['errors'])} findings; {len(calls)} git processes in the last run "
            f"({dict(by_subcommand.most_common())}); merge-base {len(ancestry)} calls, {len(set(ancestry))} distinct; "
            f"load {os.getloadavg()[0]:.2f}")
    Path(f"{args.out}.txt").write_text(line + "\n", encoding="utf-8")
    print(line, flush=True)


if __name__ == "__main__":
    main()
