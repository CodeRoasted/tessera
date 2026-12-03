"""Which modules a `tessr` entry's import spends its time in: `python -X importtime`, ranked.

    python3 tools/measure/import_ranking.py <src> <module> [--runs 15] [--top 25]

`<src>` is the directory put on `PYTHONPATH` (a tree's `src/`), `<module>` the entry imported (`tessr.doors.cli`,
`tessr.engine.engine`, `tessr.doors.lsp`, `tessr.doors.mcp`, `tessr.doors.hint`). Each run is a fresh interpreter;
every module's self and cumulative times, in ms, are the medians over the runs that loaded it. Printed: the number of
modules loaded, the entry's cumulative median, then the `--top` modules by self time and by cumulative time."""

from __future__ import annotations

import argparse
import os
import re
import statistics
import subprocess
import sys

LINE = re.compile(r"import time:\s+(\d+) \|\s+(\d+) \|( *)(\S+)")


def one_run(src: str, module: str) -> dict[str, tuple[int, int]]:
    run = subprocess.run([sys.executable, "-X", "importtime", "-c", f"import {module}"],
                         env={**os.environ, "PYTHONPATH": src}, capture_output=True, text=True)
    if run.returncode != 0:
        sys.exit(f"import {module} from {src} failed:\n{run.stderr}")
    return {match[4]: (int(match[1]), int(match[2])) for match in map(LINE.match, run.stderr.splitlines()) if match}


def main() -> int:
    parser = argparse.ArgumentParser(prog="import_ranking.py")
    parser.add_argument("src")
    parser.add_argument("module")
    parser.add_argument("--runs", type=int, default=15)
    parser.add_argument("--top", type=int, default=25)
    args = parser.parse_args()
    runs = [one_run(args.src, args.module) for _ in range(args.runs)]
    names = set().union(*runs)
    median = {name: (statistics.median(run[name][0] for run in runs if name in run) / 1000.0,
                     statistics.median(run[name][1] for run in runs if name in run) / 1000.0) for name in names}
    print(f"{args.module} from {args.src}: {len(names)} modules, cumulative median {median[args.module][1]:.1f} ms "
          f"over {args.runs} runs")
    for title, key in (("by self time", 0), ("by cumulative time", 1)):
        print(f"-- {title}: self ms | cumulative ms | module")
        for name, (own, total) in sorted(median.items(), key=lambda item: -item[1][key])[:args.top]:
            print(f"{own:7.1f} | {total:7.1f} | {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
