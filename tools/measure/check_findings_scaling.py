#!/usr/bin/env python3
"""The check's scaling rows: for each `--lines` n, `findings_fixture.py` appends n lines to the clone (2n findings),
`check_in_process.py` measures `check --tree worktree --changed` with the package at `--src`, and the file is restored,
whatever the measure's outcome. Each row writes `<out>-<n>.json` and `<out>-<n>.txt` and prints its line.

    python3 tools/measure/check_findings_scaling.py <clone> --src <tessr/src> --out <prefix> [--lines 100 1000 3000]

Run it on a clean clone: the fixture is restored from the clone's index after each row."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import findings_fixture


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--lines", type=int, nargs="+", default=[100, 1000, 3000])
    args = parser.parse_args()
    clone = args.clone.resolve()
    failed = 0
    for lines in args.lines:
        findings_fixture.append(clone, lines)
        try:
            run = subprocess.run([sys.executable, str(HERE / "check_in_process.py"), str(clone), "--src",
                                  str(args.src.resolve()), "--tree", "worktree", "--changed",
                                  "--out", f"{args.out}-{lines}"])
            failed = failed or run.returncode
        finally:
            findings_fixture.restore(clone)
    sys.exit(failed)


if __name__ == "__main__":
    main()
