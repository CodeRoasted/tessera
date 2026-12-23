#!/usr/bin/env python3
"""Where one in-process `check --tree worktree` spends its time, first (empty process memos, kept Derived index) or
warm: cProfile's cumulative time of the functions that matter here, and git processes counted.

    python3 profile_check.py <repository> --src <src> [--warm] [--changed] [--top 25]

cProfile slows Python code more than it slows git, so read the shares, not the seconds."""

from __future__ import annotations

import argparse
import cProfile
import os
import pstats
import subprocess
import sys
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", type=Path)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--warm", action="store_true")
    parser.add_argument("--changed", action="store_true")
    parser.add_argument("--top", type=int, default=25)
    args = parser.parse_args()
    clone = args.repository.resolve()
    sys.path.insert(0, str(args.src.resolve()))
    from tessr.engine.service import Service
    from tessr.foundation import gitio
    processes = [0]
    popen = subprocess.Popen

    class Counted(popen):
        def __init__(self, *rest, **options):
            processes[0] += 1
            super().__init__(*rest, **options)

    subprocess.Popen = Counted
    os.chdir(clone)
    service = Service(clone)

    def check() -> None:
        def judged():
            service.begin_operation()
            return service.check("worktree", args.changed, None)
        gitio.serve(judged)

    if args.warm:
        check()
    processes[0] = 0
    profile = cProfile.Profile()
    start = time.perf_counter()
    profile.runcall(check)
    print(f"{clone.name} {'warm' if args.warm else 'first'}{' --changed' if args.changed else ''}: "
          f"{time.perf_counter() - start:.2f} s under cProfile, {processes[0]} git processes, "
          f"load {os.getloadavg()[0]:.1f}")
    rows = pstats.Stats(profile).stats
    shown = sorted(((cum, own, calls, name) for name, (_, calls, own, cum, _) in rows.items()
                    if "tessr" in name[0] or name[2] in ("loads", "is_ancestor")), reverse=True)
    for cum, own, calls, (path, at, function) in shown[:args.top]:
        print(f"{cum:8.2f} s cum {own:7.2f} s own {calls:8d} calls  {path.split('/src/')[-1].split('/lib/')[-1]}:{at} {function}")


if __name__ == "__main__":
    main()
