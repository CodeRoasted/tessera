"""Compile the test modules once, in parallel, before a pytest-xdist run in a fresh checkout.

    python3 tools/warm_tests.py

pytest rewrites the assertions of every test module it collects and keeps the result in `__pycache__`. In a fresh
checkout every worker of `-n auto` collects every file at the same moment, finds nothing kept, and compiles all of them:
the same work once per worker. This collects the test files once, one share of them per CPU, each share in a pytest of
its own, so every worker then reads what is kept. It runs no test and decides nothing: a file that does not collect is
named here and fails the run that follows, so this exits 0 whatever it met."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def shares(files: list[Path], count: int) -> list[list[Path]]:
    """`files` in `count` shares of about the same bytes: the largest first, each to the smallest share so far."""
    held: list[list[Path]] = [[] for _ in range(count)]
    sizes = [0] * count
    for path in sorted(files, key=lambda path: (-path.stat().st_size, path)):
        least = sizes.index(min(sizes))
        held[least].append(path)
        sizes[least] += path.stat().st_size
    return [share for share in held if share]


def main() -> int:
    files = list((ROOT / "tests").rglob("test_*.py"))
    running = [subprocess.Popen([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-qq",
                                 *(str(path.relative_to(ROOT)) for path in share)], cwd=ROOT,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
               for share in shares(files, os.cpu_count() or 1)]
    for process in running:
        said = process.communicate()[0]
        if process.returncode:
            print(f"a share did not collect (exit {process.returncode}); the run that follows says why:\n"
                  + said.decode("utf-8", "replace")[-2000:])
    print(f"collected {len(files)} test files in {len(running)} shares")
    return 0


if __name__ == "__main__":
    sys.exit(main())
