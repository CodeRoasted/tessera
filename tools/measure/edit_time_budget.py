"""AC-77 (UG-7.5): the end-to-end edit-time cost of `tessr check --changed` after a one-file edit.

Run against a clone at a fixed commit, with its ledgers fetched, from any directory:

    python3 tools/measure/edit_time_budget.py <clone> <path-in-clone> <anchor-text> [--runs 20]

Each run edits one file the same way an author does: the line of `<path-in-clone>` holding `<anchor-text>`
gains the sentence ` Measurement edit <k>.`, a text no earlier run wrote, so the edited file is never a
derived-index hit. The file is restored (working tree and index) after every run. The time is the wall
clock of one `python3 -m tessr check ...` process, from spawn to exit: interpreter start, the client,
the HTTP round trip to the clone's engine, the judgement and the printing. Rows:

- W, AC-77's own text: `check --tree staged --changed`, the edit staged, the engine running and the derived
  index warm (one discarded run before the timed runs);
- I: `check --tree worktree --changed`, the edit unstaged, the derived index (`$GIT_DIR/tessera/index/`)
  deleted before every run, the engine running;
- S: as I, and the engine also stopped before every run, so the run includes the engine's start;
- V: as I with the derived index warm (one discarded run first), so V against I is the cost of the deleted index
  alone, the tree held fixed.

Each row prints its 20 timings, median and 95th percentile (nearest rank: the 19th of 20 sorted), and every
run's exit code and error count, as one JSON object."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

EDIT = " Measurement edit {k}."


def tessr(clone: Path, *argv: str) -> subprocess.CompletedProcess:
    env = {"PYTHONPATH": str(clone / "src"), "PATH": "/usr/bin:/bin", "HOME": str(clone.parent),
           "LANG": "C.UTF-8"}
    return subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=clone, env=env, capture_output=True,
                          text=True)


def git(clone: Path, *argv: str) -> None:
    proc = subprocess.run(["git", *argv], cwd=clone, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(f"git {' '.join(argv)}: exit {proc.returncode}: {proc.stderr}")


def edit(target: Path, anchor: str, k: int) -> None:
    lines = target.read_text("utf-8").split("\n")
    hits = [i for i, line in enumerate(lines) if anchor in line]
    if len(hits) != 1:
        sys.exit(f"anchor {anchor!r} is on {len(hits)} lines of {target}, expected 1")
    lines[hits[0]] += EDIT.format(k=k)
    target.write_text("\n".join(lines), "utf-8")


def p95(samples: list[float]) -> float:
    ordered = sorted(samples)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def row(clone: Path, rel: str, anchor: str, runs: int, tree: str, stage: bool, drop_index: bool,
        stop_engine: bool, first_k: int) -> dict:
    target = clone / rel
    index = clone / ".git" / "tessera" / "index"
    timings, outcomes = [], []
    for k in range(first_k, first_k + runs + (0 if drop_index else 1)):
        if stop_engine:
            tessr(clone, "system", "engine", "stop")
        if drop_index:
            shutil.rmtree(index, ignore_errors=True)
        edit(target, anchor, k)
        if stage:
            git(clone, "add", "--", rel)
        start = time.perf_counter()
        result = tessr(clone, "check", "--tree", tree, "--changed", "--json")
        elapsed = (time.perf_counter() - start) * 1000.0
        git(clone, "reset", "-q", "--", rel)
        git(clone, "checkout", "-q", "--", rel)
        try:
            errors = len(json.loads(result.stdout)["errors"])
        except (json.JSONDecodeError, KeyError):
            sys.exit(f"run {k}: exit {result.returncode}, unreadable output:\n{result.stdout}{result.stderr}")
        if not drop_index and k == first_k:
            continue
        timings.append(round(elapsed, 1))
        outcomes.append({"run": k, "exit": result.returncode, "errors": errors})
    return {"tree": tree, "staged": stage, "index_deleted": drop_index, "engine_stopped": stop_engine,
            "ms": timings, "median_ms": round(statistics.median(timings), 1), "p95_ms": p95(timings),
            "runs": outcomes}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("path")
    parser.add_argument("anchor")
    parser.add_argument("--runs", type=int, default=20)
    args = parser.parse_args()
    clone = args.clone.resolve()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True, text=True).stdout.strip()
    rows = {
        "W": row(clone, args.path, args.anchor, args.runs, "staged", True, False, False, 1000),
        "I": row(clone, args.path, args.anchor, args.runs, "worktree", False, True, False, 2000),
        "S": row(clone, args.path, args.anchor, args.runs, "worktree", False, True, True, 3000),
        "V": row(clone, args.path, args.anchor, args.runs, "worktree", False, False, False, 4000),
    }
    tessr(clone, "system", "engine", "stop")
    print(json.dumps({"head": head, "path": args.path, "anchor": args.anchor, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
