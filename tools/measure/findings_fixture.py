#!/usr/bin/env python3
"""The many-findings fixture of the check's scaling rows: `n` lines appended to one Markdown file of a clone, line `i`
reading `Scaling line i cites ADR-<9000+i> and UG-8.4.<100+i>.`, each an unknown entry and an unknown section of an
entry that exists, so `check` reports `2n` findings, `n` of them `E-CITE-UNKNOWN` and `n` `E-CITE-SECTION`. The
file is the one `edit_time_budget.py`'s row W edits in this repository, whose entry `UG-8.4` exists in every clone of
it.

    python3 tools/measure/findings_fixture.py append <clone> <n>
    python3 tools/measure/findings_fixture.py restore <clone>

`restore` checks the file out of the clone's index, undoing `append`."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

FILE = "docs/user-guide/008-citing.md"


def append(clone: Path, lines: int) -> None:
    """`lines` scaling lines appended to `FILE`, each its own paragraph."""
    text = "".join(f"Scaling line {i} cites ADR-{9000 + i} and UG-8.4.{100 + i}.\n\n" for i in range(lines))
    with open(clone / FILE, "a", encoding="utf-8", newline="\n") as handle:
        handle.write("\n" + text)


def restore(clone: Path) -> None:
    subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--", FILE], check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("append", "restore"))
    parser.add_argument("clone", type=Path)
    parser.add_argument("lines", type=int, nargs="?")
    args = parser.parse_args()
    if args.action == "append":
        if args.lines is None:
            parser.error("append needs the number of lines")
        append(args.clone.resolve(), args.lines)
    else:
        restore(args.clone.resolve())


if __name__ == "__main__":
    main()
