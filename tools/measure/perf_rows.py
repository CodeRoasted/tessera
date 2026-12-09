#!/usr/bin/env python3
"""The rows W, V, P, I and D of the performance audit of 2026-10-28 (its `measure.py`), ported to the
package's public entry point and without the probe, so a move of the package's modules cannot break it: each run
is one `python3 -m tessr ...` process, timed from spawn to exit, against the clone's own engine.

    python3 tools/measure/perf_rows.py measure <clone> --label <name> --src <tessr/src> --edit <path> \
        --anchor <text> [--rows W,V,P,I,D,C] [--runs 20] [--cold-runs 5] [--run-timeout 1800] --out <json>
    python3 tools/measure/perf_rows.py table <before json> [<after json>]

Rows:
- W: `check --tree staged --changed`, a one-file edit staged, index warm, engine running;
- V: `check --tree worktree --changed`, the edit unstaged, index warm;
- I: as V, the derived index (`$GIT_DIR/tessera/index/`) deleted before every run;
- P: W right after the previous run's edit was committed (HEAD moved by one), index otherwise warm;
- D: `check --tree default`, warm;
- C: D with the derived index deleted before every run, the cold full check (the audit's Dc), which D's discarded
  first run is too but untimed.
A warm row discards its first run, which warms the index. Each edit appends ` Measurement edit <nonce>-<k>.` to the
one line of `--edit` holding `--anchor`: `<nonce>` is drawn once per measurement and `<k>` counts its edits, so no run
checks bytes an earlier run of this or of any earlier measurement wrote, whose records the derived index would hold.
With `<k>` alone, the edits repeat from one measurement to the next, and a warm row read on an index an earlier
measurement filled is served the edited file's records instead of computing them. A run that exceeds `--run-timeout` seconds ends
its row: the row records the timeout and the engine is killed by the pid its `engine.json` names, so the next row
does not share the machine with an abandoned request. The load average is recorded before and after every row, and
after every cold run the number of records the index holds.

`table` prints one line per row: median and nearest-rank 95th percentile in ms, run count, exit codes, the error
count, and for a warm row (W, V, P, D) its verdict against ADR-3.2's 2 s target at the 95th percentile (a cold row,
I or C, is published as measured); given two files, the after file's median and p95 and the ratio after/before of each.

Linux only: it records the load average from /proc/loadavg; on another OS it prints that reason and exits 0 without measuring."""

from __future__ import annotations

import argparse
import json
import math
import os
import secrets
import shutil
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

EDIT = " Measurement edit {nonce}-{k}."
ROWS = ("W", "V", "I", "P", "D", "C")
WARM_ROWS = frozenset({"W", "V", "P", "D"})
BUDGET_P95_MS = 2000.0
KILL_GRACE_SECONDS = 10


def p95(samples: list[float]) -> float:
    """The nearest-rank 95th percentile: the 19th of 20 sorted samples, the 5th of 5."""
    if not samples:
        raise ValueError("no sample")
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def summary(name: str, row: dict) -> dict:
    """A row's figures and, for a warm row, its verdict against the budget: `within`, `over`, or `incomplete` when
    a run timed out or no run was timed; a cold row's verdict is `measured`."""
    timings = row["ms"]
    exits = sorted({outcome["exit"] for outcome in row["runs"]})
    errors = sorted({outcome["errors"] for outcome in row["runs"]}, key=str)
    complete = bool(timings) and not row.get("timed_out")
    out = {"row": name, "runs": len(timings), "exits": exits, "errors": errors,
           "median_ms": round(statistics.median(timings), 1) if timings else None,
           "p95_ms": p95(timings) if timings else None, "timed_out": row.get("timed_out")}
    if name not in WARM_ROWS:
        out["verdict"] = "measured" if complete else "incomplete"
    elif not complete:
        out["verdict"] = "incomplete"
    else:
        out["verdict"] = "within" if out["p95_ms"] <= BUDGET_P95_MS else "over"
    return out


def ratio(after: float | None, before: float | None) -> str:
    if after is None or before is None or before == 0:
        return "-"
    return f"{after / before:.2f}"


def _ms(value: float | None) -> str:
    return "-" if value is None else f"{value:.0f}"


def table(before: dict, after: dict | None = None) -> str:
    """The rows of `before` (and of `after`, matched by row name) as a Markdown table, in ROWS order."""
    head = ["row", "median ms", "p95 ms", "runs", "exits", "errors", "verdict"]
    if after is not None:
        head += ["after median ms", "after p95 ms", "after runs", "after exits", "after errors", "after verdict",
                 "median after/before", "p95 after/before"]
    lines = [f"# {before['label']} at {before['head'][:12]}, load {before['load_before']} -> {before['load_after']}"]
    if after is not None:
        lines.append(f"# {after['label']} at {after['head'][:12]}, load {after['load_before']} -> {after['load_after']}")
    lines += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    names = [name for name in ROWS if name in before["rows"] or (after is not None and name in after["rows"])]
    for name in names:
        cells = [name]
        first = summary(name, before["rows"][name]) if name in before["rows"] else None
        second = summary(name, after["rows"][name]) if after is not None and name in after["rows"] else None
        for side in (first, second) if after is not None else (first,):
            if side is None:
                cells += ["-"] * 6
            else:
                cells += [_ms(side["median_ms"]), _ms(side["p95_ms"]), str(side["runs"]),
                          ",".join(map(str, side["exits"])), ",".join(map(str, side["errors"])), side["verdict"]]
        if after is not None:
            cells += [ratio(second and second["median_ms"], first and first["median_ms"]),
                      ratio(second and second["p95_ms"], first and first["p95_ms"])]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def load_average() -> str:
    return Path("/proc/loadavg").read_text().split()[0]


class Bench:
    def __init__(self, clone: Path, src: Path, run_timeout: float):
        self.clone = clone
        self.run_timeout = run_timeout
        self.nonce = secrets.token_hex(8)
        self.index = clone / ".git" / "tessera" / "index"
        self.env = {"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin", "HOME": str(clone.parent), "LANG": "C.UTF-8",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "Perf Rows",
                    "GIT_AUTHOR_EMAIL": "perf@example.invalid", "GIT_COMMITTER_NAME": "Perf Rows",
                    "GIT_COMMITTER_EMAIL": "perf@example.invalid"}

    def tessr(self, *argv: str, timeout: float | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=self.clone, env=self.env,
                              capture_output=True, text=True, timeout=timeout)

    def git(self, *argv: str) -> str:
        proc = subprocess.run(["git", *argv], cwd=self.clone, capture_output=True, text=True, env=self.env)
        if proc.returncode != 0:
            sys.exit(f"git {' '.join(argv)}: exit {proc.returncode}: {proc.stderr}")
        return proc.stdout

    def stop_engine(self) -> None:
        self.tessr("system", "engine", "stop", timeout=self.run_timeout)

    def kill_engine(self) -> None:
        endpoint = self.clone / ".git" / "tessera" / "engine.json"
        try:
            pid = json.loads(endpoint.read_text("utf-8"))["pid"]
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            return
        try:
            os.kill(pid, signal.SIGTERM)
            deadline = time.monotonic() + KILL_GRACE_SECONDS
            while time.monotonic() < deadline:
                os.kill(pid, 0)
                time.sleep(0.2)
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return

    def drop_index(self) -> None:
        shutil.rmtree(self.index, ignore_errors=True)

    def records(self) -> int:
        return sum(1 for path in self.index.rglob("*") if path.is_file()) if self.index.exists() else 0

    def edit(self, rel: str, anchor: str, k: int) -> None:
        """The edit appended to the anchor's line, every other byte of the file as it was, its line ends included."""
        target = self.clone / rel
        lines = target.read_bytes().decode("utf-8").split("\n")
        hits = [i for i, line in enumerate(lines) if anchor in line]
        if len(hits) != 1:
            sys.exit(f"anchor {anchor!r} is on {len(hits)} lines of {target}, expected 1")
        line = lines[hits[0]]
        end = "\r" if line.endswith("\r") else ""
        lines[hits[0]] = line[:len(line) - len(end)] + EDIT.format(nonce=self.nonce, k=k) + end
        target.write_bytes("\n".join(lines).encode("utf-8"))

    def restore(self, rel: str) -> None:
        self.git("reset", "-q", "--", rel)
        self.git("checkout", "-q", "--", rel)

    def row(self, name: str, argv: list[str], runs: int, discard: bool, before=None, after=None) -> dict:
        timings, outcomes, records = [], [], []
        load = load_average()
        timed_out = None
        for k in range(runs + (1 if discard else 0)):
            if before:
                before(k)
            start = time.perf_counter()
            try:
                result = self.tessr(*argv, timeout=self.run_timeout)
            except subprocess.TimeoutExpired:
                timed_out = {"run": k, "after_s": self.run_timeout}
                self.kill_engine()
                if after:
                    after(k)
                break
            elapsed = (time.perf_counter() - start) * 1000.0
            if after:
                after(k)
            try:
                errors = len(json.loads(result.stdout)["errors"])
            except (json.JSONDecodeError, KeyError, TypeError):
                errors = f"unreadable: {(result.stdout + result.stderr)[:200]}"
            if name not in WARM_ROWS:
                records.append(self.records())
            if discard and k == 0:
                continue
            timings.append(round(elapsed, 1))
            outcomes.append({"run": k, "exit": result.returncode, "errors": errors})
        out = {"argv": argv, "ms": timings, "runs": outcomes, "load_before": load, "load_after": load_average(),
               "timed_out": timed_out}
        if records:
            out["index_records"] = records
        shown = summary(name, out)
        print(f"{name}: median {_ms(shown['median_ms'])} ms, p95 {_ms(shown['p95_ms'])} ms, {shown['runs']} runs, "
              f"exits {shown['exits']}, {shown['verdict']}, load {load} -> {out['load_after']}", file=sys.stderr)
        return out


def measure(args: argparse.Namespace) -> None:
    clone = args.clone.resolve()
    bench = Bench(clone, args.src.resolve(), args.run_timeout)
    bench.stop_engine()
    rows = args.rows.split(",")
    unknown = sorted(set(rows) - set(ROWS))
    if unknown:
        sys.exit(f"unknown rows {unknown}; the rows are {list(ROWS)}")
    results: dict = {"label": args.label, "clone": clone.name, "head": bench.git("rev-parse", "HEAD").strip(),
                     "src": str(args.src.resolve()), "python": sys.version.split()[0],
                     "cpus_usable": len(os.sched_getaffinity(0)), "cpus_logical": os.cpu_count(),
                     "edit": args.edit, "anchor": args.anchor, "edit_nonce": bench.nonce, "load_before": load_average(),
                     "rows": {}}
    counter = [0]

    def edit_before(stage: bool, drop: bool):
        def before(_: int) -> None:
            counter[0] += 1
            if drop:
                bench.drop_index()
            bench.edit(args.edit, args.anchor, counter[0])
            if stage:
                bench.git("add", "--", args.edit)
        return before

    def edit_after(_: int) -> None:
        bench.restore(args.edit)

    check = ["check", "--json"]
    if "W" in rows:
        results["rows"]["W"] = bench.row("W", [*check, "--tree", "staged", "--changed"], args.runs, True,
                                         edit_before(True, False), edit_after)
    if "V" in rows:
        results["rows"]["V"] = bench.row("V", [*check, "--tree", "worktree", "--changed"], args.runs, True,
                                         edit_before(False, False), edit_after)
    if "I" in rows:
        results["rows"]["I"] = bench.row("I", [*check, "--tree", "worktree", "--changed"], args.cold_runs, False,
                                         edit_before(False, True), edit_after)
    if "P" in rows:
        head = bench.git("rev-parse", "HEAD").strip()
        pending = [False]

        def commit_then_edit(_: int) -> None:
            counter[0] += 1
            if pending[0]:
                bench.git("commit", "-q", "-m", f"measurement edit {counter[0] - 1}", "--", args.edit)
            pending[0] = True
            bench.edit(args.edit, args.anchor, counter[0])
            bench.git("add", "--", args.edit)

        try:
            results["rows"]["P"] = bench.row("P", [*check, "--tree", "staged", "--changed"], args.runs, True,
                                             commit_then_edit)
        finally:
            bench.git("reset", "-q", "--hard", head)
    if "D" in rows:
        results["rows"]["D"] = bench.row("D", [*check, "--tree", "default"], args.runs, True)
    if "C" in rows:
        results["rows"]["C"] = bench.row("C", [*check, "--tree", "default"], args.cold_runs, False,
                                         lambda _: bench.drop_index())
    results["load_after"] = load_average()
    bench.stop_engine()
    args.out.write_text(json.dumps(results, indent=1) + "\n")
    print(f"wrote {args.out}", file=sys.stderr)


def main() -> None:
    if sys.platform != "linux":
        print("perf_rows.py: Linux only (it records the load average from /proc/loadavg); skipped", file=sys.stderr)
        sys.exit(0)
    parser = argparse.ArgumentParser()
    verbs = parser.add_subparsers(dest="verb", required=True)
    run = verbs.add_parser("measure")
    run.add_argument("clone", type=Path)
    run.add_argument("--label", required=True)
    run.add_argument("--src", type=Path, default=Path(__file__).resolve().parents[2] / "src")
    run.add_argument("--edit", required=True)
    run.add_argument("--anchor", required=True)
    run.add_argument("--rows", default=",".join(ROWS))
    run.add_argument("--runs", type=int, default=20)
    run.add_argument("--cold-runs", type=int, default=5)
    run.add_argument("--run-timeout", type=float, default=1800.0)
    run.add_argument("--out", type=Path, required=True)
    show = verbs.add_parser("table")
    show.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    if args.verb == "measure":
        measure(args)
        return
    if len(args.files) > 2:
        sys.exit("table takes one file, or a before and an after file")
    loaded = [json.loads(path.read_text("utf-8")) for path in args.files]
    print(table(*loaded))


if __name__ == "__main__":
    main()
