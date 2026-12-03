#!/usr/bin/env python3
"""Every git process the read requests start, counted in process: the `Service` of the package at `--src`, on
`<clone>`, no engine and no door, each request served as the engine serves a read (`Engine.read`): the operation
begun, the request run, its answer stamped, inside the package's request scope when it has one (ADR-29,
`gitio.serve`).

Requests, in this order: `check --tree worktree`, `check --tree worktree --changed`, `check --tree staged`,
`check --tree staged --changed`, `brief <address>`, `resolve <address>` and `status`. The seven are served three
times on one `Service`: `cold` (the first, the Derived index as the clone holds it), `warm1`, then `warm`, the one
the census reports. For each it writes `<out>.json`: per request and pass, the number of git processes, their count
by subcommand, by subcommand and call site (the innermost frame of the package outside `gitio.py`), and by replace
view; and `<out>.answers.json`, every answer's canonical JSON (`json.dumps(sort_keys=True)`), for a byte comparison
of two builds. It prints one line per request and pass.

    python3 tools/measure/request_census.py <clone> --src <tessr/src> --out <prefix> [--address ADR-24.2]

The counts are a property of the clone's state: run it on a clean clone at a fixed commit, or with the edit a row
names staged (`edit_time_budget.py`'s row W). A full `check` asks ancestry questions for the commits after the
identity baseline (ADR-6.2, ADR-29.1), so its count grows with the commits after that baseline: compare two builds on
one clone, never two clones."""

from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path

GIT_OPTIONS = ("-C", "-c")
"""git's global options that take a value, skipped before the subcommand."""
NO_REPLACE = "--no-replace-objects"
PASSES = ("cold", "warm1", "warm")


def subcommand(argv: list[str]) -> list[str]:
    """A git command line without the program, its valued global options and `--no-replace-objects`."""
    rest = [word for word in argv[1:] if word != NO_REPLACE]
    while rest and rest[0] in GIT_OPTIONS:
        rest = rest[2:]
    return rest


def call_site() -> str:
    """The innermost frame of the package outside `gitio.py` that started the process, as `<module path>:<function>`."""
    for frame in reversed(traceback.extract_stack()[:-2]):
        normalized = frame.filename.replace(os.sep, "/")
        if "/tessr/" in normalized and not normalized.endswith("/gitio.py"):
            return f"{normalized.rsplit('/tessr/', 1)[1]}:{frame.name}"
    return "outside the package"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("--src", type=Path, required=True, help="the src directory of the tessr build to measure")
    parser.add_argument("--out", required=True, help="the output prefix: <out>.json and <out>.answers.json")
    parser.add_argument("--address", default="ADR-24.2", help="the address brief and resolve ask")
    args = parser.parse_args()
    clone = args.clone.resolve()
    sys.path.insert(0, str(args.src.resolve()))
    from tessr.engine.service import Service
    from tessr.foundation import gitio

    serve = getattr(gitio, "serve", None)
    calls: list[dict] = []
    popen = subprocess.Popen

    class Counted(popen):
        def __init__(self, argv, *rest, **options):
            words = [str(word) for word in argv]
            if words and os.path.basename(words[0]) in ("git", "git.exe"):
                rest_words = subcommand(words)
                calls.append({"sub": rest_words[0] if rest_words else "", "argv": rest_words,
                              "view": "no-replace" if NO_REPLACE in words else "replace", "site": call_site()})
            super().__init__(argv, *rest, **options)

    subprocess.Popen = Counted
    os.chdir(clone)
    service = Service(clone)

    def as_read(job):
        """`job` served as `Engine.read` serves a read."""
        def run():
            service.begin_operation()
            result = job()
            if isinstance(result, dict) and "coordinate" not in result:
                result = {**result, "coordinate": service.coordinate_read()}
            return result
        return serve(run) if serve is not None else run()

    requests = (
        ("check-worktree", lambda: service.check("worktree", False, None)),
        ("check-worktree-changed", lambda: service.check("worktree", True, None)),
        ("check-staged", lambda: service.check("staged", False, None)),
        ("check-staged-changed", lambda: service.check("staged", True, None)),
        ("brief", lambda: service.brief(args.address, "worktree")),
        ("resolve", lambda: service.resolve(args.address, "worktree")),
        ("status", lambda: service.status()),
    )
    census: dict[str, dict] = {}
    answers: dict[str, object] = {}
    for served in PASSES:
        for label, job in requests:
            calls.clear()
            answer = as_read(job)
            key = f"{label}-{served}"
            census[key] = {
                "n": len(calls),
                "by_subcommand": dict(collections.Counter(call["sub"] for call in calls).most_common()),
                "by_site": dict(collections.Counter(f"{call['sub']} @ {call['site']}" for call in calls).most_common()),
                "by_view": dict(collections.Counter(call["view"] for call in calls).most_common()),
                "argv": [call["argv"] for call in calls],
            }
            answers[key] = answer
            print(f"{key:30} {len(calls):5} {census[key]['by_subcommand']}", flush=True)
    Path(f"{args.out}.json").write_text(json.dumps(census, indent=1, sort_keys=True), encoding="utf-8")
    Path(f"{args.out}.answers.json").write_text(json.dumps(answers, sort_keys=True, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
