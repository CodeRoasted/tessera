"""The start cost of a `tessr` process, measured on two or more trees interleaved.

    python3 tools/measure/import_time.py --arm before=<clone>[,<venv>] --arm after=<clone>[,<venv>] [--runs 21]
        [--rows status,...] [--json <file>]

Each `<clone>` is a clone of this repository at the commit to measure. With no `<venv>`, its `src/` is the package
every row imports (`PYTHONPATH`), so an arm is one source tree; with a `<venv>`, a virtual environment holding tessr
installed from a wheel of that clone, every row runs that environment's `python` with no `PYTHONPATH`, so an arm is
one installed copy, and its rows run in the clone all the same. `--rows` keeps the named rows only. Rows, each the
wall clock of one process from spawn to exit, in ms:

- `bare`: `python -c pass`, the interpreter alone, the floor every other row stands on;
- `import cli`: `python -c "import tessr.doors.cli"`, what every CLI command pays before it reads its command line;
- `import engine`: `python -c "import tessr.engine.engine"`, what every engine start pays before it serves;
- `--version`: `python -m tessr --version`, a command that reaches no repository and no engine;
- `status`: `python -m tessr status` in the clone, its engine running (started by one discarded run first).

Every round runs every row once in every arm, the arms' order reversed every other round, so a load that drifts
during the run falls on all arms alike. Each row reports its median and its nearest-rank 95th percentile, and the
one-minute load average is read before the first round and after the last. Every engine the rows start is stopped
at the end (`tessr system engine stop`). A run that exits other than 0 stops the measurement, naming it."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROWS = {
    "bare": ["-c", "pass"],
    "import cli": ["-c", "import tessr.doors.cli"],
    "import engine": ["-c", "import tessr.engine.engine"],
    "--version": ["-m", "tessr", "--version"],
    "status": ["-m", "tessr", "status"],
}


class Arm:
    """One tree to measure: `clone`, its package run from `clone/src`, or, given `venv`, from that environment."""

    def __init__(self, label: str, spec: str):
        clone, _, venv = spec.partition(",")
        self.label = label
        self.clone = Path(clone).resolve()
        self.venv = Path(venv).resolve() if venv else None
        self.python = str(self.venv / "bin/python") if self.venv else sys.executable
        self.env = {"PATH": "/usr/bin:/bin", "HOME": str(self.clone.parent), "LANG": "C.UTF-8"}
        if self.venv is None:
            self.env["PYTHONPATH"] = str(self.clone / "src")

    def timed(self, argv: list[str]) -> float:
        start = time.perf_counter()
        run = subprocess.run([self.python, *argv], cwd=self.clone, env=self.env, capture_output=True, text=True)
        elapsed = (time.perf_counter() - start) * 1000.0
        if run.returncode != 0:
            sys.exit(f"{self.label}: {self.python} {' '.join(argv)} in {self.clone} exited {run.returncode}\n"
                     f"{run.stdout}{run.stderr}")
        return elapsed


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def load() -> float:
    return float(Path("/proc/loadavg").read_text().split()[0])


def main() -> int:
    parser = argparse.ArgumentParser(prog="import_time.py")
    parser.add_argument("--arm", action="append", required=True, help="label=<clone>[,<venv>]")
    parser.add_argument("--runs", type=int, default=21)
    parser.add_argument("--rows", help="comma-separated rows to keep, of: " + ", ".join(ROWS))
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows = {row: ROWS[row] for row in args.rows.split(",")} if args.rows else ROWS
    arms = [Arm(label, spec) for label, spec in (arm.split("=", 1) for arm in args.arm)]
    times: dict[str, dict[str, list[float]]] = {arm.label: {row: [] for row in rows} for arm in arms}
    loads = [load()]
    try:
        for arm in arms:
            arm.timed(ROWS["status"])
        for k in range(args.runs):
            for arm in arms if k % 2 == 0 else arms[::-1]:
                for row, argv in rows.items():
                    times[arm.label][row].append(arm.timed(argv))
    finally:
        loads.append(load())
        for arm in arms:
            subprocess.run([arm.python, "-m", "tessr", "system", "engine", "stop"], cwd=arm.clone, env=arm.env,
                           capture_output=True)
    result = {"python": sys.version.split()[0], "runs": args.runs, "load_start": loads[0], "load_end": loads[1],
              "arms": {arm.label: {"clone": str(arm.clone), "venv": str(arm.venv) if arm.venv else None,
                                   **{row: {"median": statistics.median(values), "p95": p95(values), "times": values}
                                      for row, values in times[arm.label].items()}}
                       for arm in arms}}
    print(f"runs {args.runs} per row and arm, load {loads[0]:.2f} at the start and {loads[1]:.2f} at the end")
    for row in rows:
        print(f"{row:<14}" + "".join(f"  {arm.label}: {result['arms'][arm.label][row]['median']:7.1f} "
                                     f"(p95 {result['arms'][arm.label][row]['p95']:7.1f})" for arm in arms))
    if args.json is not None:
        args.json.write_text(json.dumps(result, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
