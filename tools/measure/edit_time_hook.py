"""AC-77 after ADR-26 slice 2: row W of tools/measure/edit_time_budget.py, plus the hook path.

    python3 tools/measure/edit_time_hook.py <clone> <path-in-clone> <anchor-text> [--runs 20] [--stale <registry>] \
        [--src <tessr/src>]

Rows, each with the edit staged, the engine running, the Derived index warm (one discarded run first):

- W: `tessr check --tree staged --changed --json`, the instrument's own row W (same edit, same restore);
- H: `tessr system pre-commit` with `GIT_INDEX_FILE` set to the clone's index by absolute path, as git runs the hook.

With `--stale <registry>`, the clone's fetched ledger of that registry is moved one commit back before the rows and
restored after them, so the default branch states a number above the view and the staged answer carries `sync`
(`notice[sync]`, ADR-26.2.7); every run's `sync` count and the hook's printed notice are recorded.

With `--src`, the package measured is that `src` rather than the clone's own, so two builds are measured on one clone at
one commit (ADR-29's process counts are a property of the clone's commit).

Uses edit(), git() and p95() of tools/measure/edit_time_budget.py, imported from the clone's own tools/measure."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path


def env_for(clone: Path, index_file: str | None, src: Path) -> dict[str, str]:
    env = {"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin", "HOME": str(clone.parent), "LANG": "C.UTF-8"}
    if index_file:
        env["GIT_INDEX_FILE"] = index_file
    return env


def run_row(clone: Path, rel: str, anchor: str, runs: int, hook: bool, first_k: int, budget, src: Path) -> dict:
    target = clone / rel
    timings, outcomes = [], []
    index_file = str(clone / ".git" / "index") if hook else None
    argv = ["system", "pre-commit"] if hook else ["check", "--tree", "staged", "--changed", "--json"]
    for k in range(first_k, first_k + runs + 1):
        budget.edit(target, anchor, k)
        budget.git(clone, "add", "--", rel)
        start = time.perf_counter()
        result = subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=clone, env=env_for(clone, index_file, src),
                                capture_output=True, text=True)
        elapsed = (time.perf_counter() - start) * 1000.0
        budget.git(clone, "reset", "-q", "--", rel)
        budget.git(clone, "checkout", "-q", "--", rel)
        if hook:
            outcome = {"run": k, "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
        else:
            try:
                payload = json.loads(result.stdout)
            except json.JSONDecodeError:
                sys.exit(f"run {k}: exit {result.returncode}, unreadable output:\n{result.stdout}{result.stderr}")
            outcome = {"run": k, "exit": result.returncode, "errors": len(payload["errors"]),
                       "sync": payload.get("sync")}
        if result.returncode != 0:
            sys.exit(f"run {k} ({' '.join(argv)}): exit {result.returncode}\n{result.stdout}{result.stderr}")
        if k == first_k:
            continue
        timings.append(round(elapsed, 1))
        outcomes.append(outcome)
    return {"argv": argv, "index_file": index_file, "ms": timings, "median_ms": round(statistics.median(timings), 1),
            "p95_ms": budget.p95(timings), "fastest_ms": min(timings), "slowest_ms": max(timings), "runs": outcomes}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("path")
    parser.add_argument("anchor")
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--stale")
    parser.add_argument("--src", type=Path, help="the src directory of the tessr build to measure (the clone's own)")
    args = parser.parse_args()
    clone = args.clone.resolve()
    src = args.src.resolve() if args.src else clone / "src"
    sys.path.insert(0, str(clone / "tools" / "measure"))
    import edit_time_budget as budget
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True, text=True).stdout.strip()
    ref = f"refs/tessera/fetched/origin/{args.stale}" if args.stale else None
    saved = None
    if ref:
        saved = subprocess.run(["git", "rev-parse", ref], cwd=clone, capture_output=True, text=True,
                               check=True).stdout.strip()
        budget.git(clone, "update-ref", ref, f"{saved}~1")
    try:
        load_before = os.getloadavg()
        rows = {"W": run_row(clone, args.path, args.anchor, args.runs, False, 5000, budget, src),
                "H": run_row(clone, args.path, args.anchor, args.runs, True, 6000, budget, src)}
        load_after = os.getloadavg()
    finally:
        if ref:
            budget.git(clone, "update-ref", ref, saved)
        subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone,
                       env=env_for(clone, None, src), capture_output=True)
    print(json.dumps({"head": head, "src": str(src), "path": args.path, "anchor": args.anchor, "stale_ledger": ref,
                      "stale_from": saved, "load_before": load_before, "load_after": load_after, "rows": rows},
                     indent=1))


if __name__ == "__main__":
    main()
