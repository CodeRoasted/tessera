"""The replay of the command manual's examples, by hand (ADR-32.2.4, AC-400): every entry of the examples Registry run
as a person typing its page from the top would, its examples in order on one state, against the build of this tree.

    python3 tools/manual_replay.py [--write] [--directory DIR] [--workers N] [FILE...]

Run to check, it prints how each page departs from its run, the example and both sides, and exits 1 when any does. Run
with `--write`, it rewrites each example's `console` block (its command line's `  # exits <n>` included) and its
`stderr` block from the run, so an expected output is never written by hand; a check run straight after it passes with
no file changed. A value each run draws afresh, a Ledger digest or head, a plan's digest, a Provisional id's clone
segment, a running engine's uptime, is held to its shape alone, and a line the page holds is kept where it
matches the run's but for such a value (tests/support/replay.py's `slots`); a page shows one value for one such value
of its run, the first place deciding (`Shown`), and an engine's pid and start time as `<pid>` and `<started>`. A
digest a command types is the one an
earlier example's output on the page printed, and the run types its own run's value there; one no earlier output
printed is a defect, and a write run writes nothing. `--directory` reads the entries of another
folder (`src/tessr/manual/examples` by default), and the `FILE`s, names of entries in it, keep those alone. Each entry
runs in a folder of its own, `--workers` at a time.

It is tests/support/replay.py's command line: tests/doors/test_manual_replay.py checks every entry with the same
code on every change to `src/`. Every entry runs before any file is written, since the build digest the run reads,
`<build>` in a page, covers the manual's own files. A step that exits other than 0 writes nothing and exits 1."""

from __future__ import annotations

import argparse
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))

from support.replay import Replayed, differences, replay, written
from tessr.doors.manual import EXAMPLES_DIRECTORY, entries

DIRECTORY = REPO / "src/tessr/manual" / EXAMPLES_DIRECTORY
WORKERS = 4


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tools/manual_replay.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--write", action="store_true", help="rewrite every output block from the run")
    parser.add_argument("--directory", type=Path, default=DIRECTORY, help="the folder of the entries")
    parser.add_argument("--workers", type=int, default=WORKERS, help="how many entries run at a time")
    parser.add_argument("files", nargs="*", help="the entries to run, by file name; every entry when none")
    args = parser.parse_args(argv)
    chosen = [entry for entry in entries(args.directory) if not args.files or entry.file in args.files]
    unknown = sorted(set(args.files) - {entry.file for entry in chosen})
    if unknown or not chosen:
        print(f"manual_replay: no entry {', '.join(unknown) or '*.md'} in {args.directory}", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="manual-replay-") as scratch:
        def one(at: int) -> Replayed:
            root = Path(scratch) / f"{at:03d}"
            root.mkdir()
            return replay(chosen[at], root)

        with ThreadPoolExecutor(max(1, args.workers)) as pool:
            runs = list(pool.map(one, range(len(chosen))))
    defects = [f"{replayed.entry.file}: {defect}" for replayed in runs for defect in replayed.entry.defects]
    if args.write:
        failed = defects + [replayed.failure for replayed in runs if replayed.failure] + [
            defect for replayed in runs for defect in replayed.unbound]
        if failed:
            print("\n".join(failed) + "\nmanual_replay: an entry's shape, a step or a typed digest failed; no file "
                  "written",
                  file=sys.stderr)
            return 1
        changed = []
        for replayed in runs:
            path = args.directory / replayed.entry.file
            text = path.read_text("utf-8")
            new = written(text, replayed)
            if new != text:
                path.write_bytes(new.encode("utf-8"))
                changed.append(replayed.entry.file)
        print(f"manual_replay: {len(runs)} entries run, {len(changed)} rewritten" +
              "".join(f"\n  {file}" for file in changed))
        return 0
    found = defects + [finding for replayed in runs for finding in differences(replayed)]
    print("\n\n".join(found) + ("\n\n" if found else "") +
          f"manual_replay: {len(runs)} entries run, {len(found)} difference(s)", file=sys.stderr if found else sys.stdout)
    return 1 if found else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # what an entry shows is UTF-8, whatever the console's code page
        stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
