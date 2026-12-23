#!/usr/bin/env python3
"""Whether builds answer byte for byte alike through the command line and the engine on one repository, clean and with
findings: `check` as text and as JSON on the working, staged and default trees, `--changed`, and `status --json`.

    python3 answers_equal.py <repository> --build before=<src> --build <name>=<src>... [--clean-only]

With findings, three edits stand in the working tree and the index, removed at the end: the `Owner` field taken out of
one new entry, two sentences added to one old entry of a registry with a cap, and a citation of an id never granted
(on a repository `generate.py` did not write, only the last, on its first Markdown document). The repository must be
clean. Each build answers from an engine of its own, once at the engine's first run and once warm. The only bytes set
aside are the build's own digest and path. Prints one line per case; exits 1 when one differs."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from measure import HOOKED, Bench

CHECKS = [("check",), ("check", "--json"), ("check", "--tree", "staged", "--json"),
          ("check", "--tree", "default", "--json"), ("check", "--changed", "--json"),
          ("check", "--tree", "staged", "--changed", "--json"), ("status", "--json")]


def spoil(clone: Path) -> None:
    documents = sorted((clone / "docs").rglob("*.md"))
    owned = [path for path in documents if HOOKED in path.read_text("utf-8")]
    if owned:
        owned[-1].write_text(owned[-1].read_text("utf-8").replace(HOOKED + "\n\n", ""), "utf-8")
        capped = sorted((clone / "docs" / "r004").glob("*-1-*.md"))
        for path in capped:
            path.write_text(path.read_text("utf-8") + "\nIt grew by one sentence.\n\nThen by another one.\n", "utf-8")
        prefix = documents[0].name.split("-")[0]
    else:
        prefix = "ADR"
    with documents[0].open("a", encoding="utf-8") as file:
        file.write(f"\nIt follows {prefix}-99999.\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", type=Path)
    parser.add_argument("--build", action="append", required=True)
    parser.add_argument("--clean-only", action="store_true")
    args = parser.parse_args()
    clone = args.repository.resolve()
    if subprocess.run(["git", "-C", str(clone), "status", "--porcelain"], capture_output=True).stdout:
        sys.exit(f"{clone} is not clean")
    answers: dict[str, dict[str, bytes]] = {}
    with tempfile.TemporaryDirectory() as scratch:
        for build in args.build:
            name, src = build.split("=", 1)
            root = Path(src).resolve()
            bench = Bench(clone, root, Path(scratch) / name, edits=False)
            digest = bench.run("tessr", "--version").stdout.strip()
            bench.stop()
            for state in ("clean",) if args.clean_only else ("clean", "findings"):
                if state == "findings":
                    spoil(clone)
                    bench.git("add", "-A")
                for turn in ("first", "warm") if state == "clean" else ("warm",):
                    for argv in CHECKS if turn == "warm" else CHECKS[1:2]:
                        done = bench.run("tessr", *argv)
                        read = f"exit {done.returncode}\n{done.stdout}{done.stderr}".replace(str(root), "<src>")
                        answers.setdefault(f"{state} {turn} {' '.join(argv)}", {})[name] = \
                            read.replace(digest, "<build>").encode()
            bench.git("reset", "-q", "--hard", bench.head)
            bench.stop()
    code = 0
    first = args.build[0].split("=", 1)[0]
    for case, read in answers.items():
        differ = [name for name, data in read.items() if data != read[first]]
        code |= bool(differ)
        data = read[first]
        print(f"{'DIFFER ' + ','.join(differ) if differ else 'IDENTICAL'}  {clone.name}  {case}  {data.split(chr(10).encode())[0].decode()}, "
              f"{len(data)} bytes, {data.count(b'E-SHAPE-')} E-SHAPE, sha256 {hashlib.sha256(data).hexdigest()[:12]}", flush=True)
    sys.exit(code)


if __name__ == "__main__":
    main()
