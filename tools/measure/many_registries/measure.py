#!/usr/bin/env python3
"""Times `check`, `check --changed` and a commit through the hook on one repository of `generate.py`, for one or more
builds, each at an engine's first run and warm.

    python3 measure.py <repository> --build <name>=<src> [--build ...] --out <json> [--runs 10] [--rows <row,...>]

Rows:
- `check-cold`: `check --json`, the engine stopped and the Derived index deleted before each run;
- `check-first`, `changed-first`, `commit-first`: the engine stopped before each run, the Derived index kept;
- `check-warm`, `changed-warm`, `commit-warm`: the same engine, two untimed runs first.
A `changed` row has one edited document in the working tree. A `commit` row times `git commit`, which runs the hook
`tessr system pre-commit`, on one edited document; the commit is undone after each run. No edit repeats bytes.
The engine is stopped between builds. `/proc/loadavg` is read before each run, and the engine's memory (`VmRSS`,
`VmHWM`) after each row. Prints one Markdown line per row: median, worst, exit codes, load. Linux only."""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from generate import ENV

ROWS = ("check-cold", "check-first", "check-warm", "changed-first", "changed-warm", "commit-first", "commit-warm")
HOOKED = "**Owner:** someone"


class Bench:
    def __init__(self, clone: Path, src: Path, shims: Path, edits: bool = True):
        self.clone = clone
        shims.mkdir(parents=True)
        shim = shims / "tessr"
        shim.write_text(f'#!/bin/sh\nPYTHONPATH="{src}" exec "{sys.executable}" -m tessr "$@"\n')
        shim.chmod(0o755)
        self.env = {**ENV, "PATH": f"{shims}:{ENV['PATH']}", "HOME": str(clone.parent)}
        self.head = self.git("rev-parse", "HEAD").strip()
        self.edited = next(path for path in sorted((clone / "docs").rglob("*.md")) if HOOKED in path.read_text("utf-8")) \
            if edits else None

    def run(self, *argv: str) -> subprocess.CompletedProcess:
        return subprocess.run(argv, cwd=self.clone, env=self.env, capture_output=True, text=True, timeout=900)

    def git(self, *argv: str) -> str:
        done = self.run("git", *argv)
        if done.returncode != 0:
            sys.exit(f"git {argv}: {done.stderr}")
        return done.stdout

    def stop(self) -> None:
        self.run("tessr", "system", "engine", "stop")

    def memory(self) -> dict[str, int]:
        pid = json.loads((self.clone / ".git/tessera/engine.json").read_text())["pid"]
        lines = Path(f"/proc/{pid}/status").read_text().splitlines()
        return {name: int(line.split()[1]) for line in lines for name in ("VmRSS", "VmHWM") if line.startswith(name)}

    def edit(self) -> None:
        with self.edited.open("a", encoding="utf-8") as file:
            file.write(f"\nMeasured {secrets.token_hex(8)}.\n")

    def once(self, row: str) -> dict:
        kind, state = row.split("-")
        if kind != "check":
            self.edit()
        argv = {"check": ("tessr", "check", "--json"), "changed": ("tessr", "check", "--changed", "--json"),
                "commit": ("git", "commit", "-q", "-m", "measured")}[kind]
        if kind == "commit":
            self.git("add", "-A")
        if state != "warm":
            self.stop()
        if state == "cold":
            shutil.rmtree(self.clone / ".git/tessera/index", ignore_errors=True)
        load = float(Path("/proc/loadavg").read_text().split()[0])
        start = time.perf_counter()
        done = self.run(*argv)
        spent = time.perf_counter() - start
        self.git("reset", "-q", "--hard", self.head)
        if done.returncode not in (0, 1) or kind == "commit" and done.returncode:
            sys.exit(f"{row}: exit {done.returncode}\n{done.stdout[-2000:]}{done.stderr[-2000:]}")
        return {"s": round(spent, 4), "exit": done.returncode, "load": load}

    def row(self, row: str, runs: int) -> dict:
        if row.endswith("warm"):
            for _ in range(2):
                self.once(row)
        out = [self.once(row) for _ in range(runs)]
        return {"runs": out, "memory_kib": self.memory()}


def line(repository: str, build: str, row: str, result: dict) -> str:
    spent = [run["s"] for run in result["runs"]]
    loads = [run["load"] for run in result["runs"]]
    return (f"| {repository} | {build} | {row} | {statistics.median(spent):.2f} | {max(spent):.2f} | {len(spent)} | "
            f"{sorted({run['exit'] for run in result['runs']})} | {min(loads):.1f}-{max(loads):.1f} | "
            f"{result['memory_kib']['VmRSS'] // 1024} |")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", type=Path)
    parser.add_argument("--build", action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--rows", default=",".join(ROWS))
    args = parser.parse_args()
    clone = args.repository.resolve()
    results: dict[str, dict[str, dict]] = {}
    with tempfile.TemporaryDirectory() as scratch:
        for build in args.build:
            name, src = build.split("=", 1)
            bench = Bench(clone, Path(src).resolve(), Path(scratch) / name)
            bench.stop()
            for row in args.rows.split(","):
                results.setdefault(name, {})[row] = result = bench.row(row, args.runs)
                print(line(clone.name, name, row, result), flush=True)
                args.out.write_text(json.dumps({"repository": clone.name, "results": results}, indent=1))
            bench.stop()


if __name__ == "__main__":
    main()
