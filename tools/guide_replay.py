"""The replay of the User guide's examples, by hand (RUL-176): every chapter of `docs/user-guide/` run as a
person typing it from the top would, its steps and examples in page order on one state, against the build of this
tree. How a chapter marks what the replay needs is tests/support/guide_replay.py's.

    python3 tools/guide_replay.py [--write | --unmarked] [--directory DIR] [--workers N] [FILE...]

Run to check, it prints how each chapter departs from its run, the example and both sides, and exits 1 when any does.
Run with `--write`, it rewrites every example run from its run (each command line's `  # exits <n>` included), so an
expected output is never written by hand: what a command of Tessera's printed, and nothing under any other command,
git or cat, whose output is not Tessera's (tests/support/guide_replay.py's `tessera`). It prints each chapter's count
of blocks it changed and of examples not run; a check run straight after it passes with no file changed.
Run with `--unmarked`, it runs nothing: it lists every block holding no command that neither a `shows` nor a
`not run` marker accounts for, by chapter, file, line and first line, and exits 1 when it lists any, so a block that
shows what Tessera printed or wrote never drifts from it unseen. `--directory` reads the chapters of another folder
(`docs/user-guide` by default), and the `FILE`s, names of chapters in it, keep those alone. Each
chapter runs in a folder of its own, `--workers` at a time.

It is tests/support/guide_replay.py's command line: tests/system/test_guide_replay.py checks every chapter with the
same code. Every chapter runs before any file is written. A step that exits other than 0, a chapter that departs
from its shape, or a command that types a digest no earlier output printed, writes nothing and exits 1."""

from __future__ import annotations

import argparse
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))

from support.guide_replay import GUIDE, Replayed, chapters, differences, replay, written

WORKERS = 4


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tools/guide_replay.py", description=__doc__.split("\n\n")[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="rewrite every example run from its run")
    mode.add_argument("--unmarked", action="store_true",
                      help="list every block holding no command that no marker accounts for, and run nothing")
    parser.add_argument("--directory", type=Path, default=GUIDE, help="the folder of the chapters")
    parser.add_argument("--workers", type=int, default=WORKERS, help="how many chapters run at a time")
    parser.add_argument("files", nargs="*", help="the chapters to run, by file name; every chapter when none")
    args = parser.parse_args(argv)
    chosen = [chapter for chapter in chapters(args.directory) if not args.files or chapter.file in args.files]
    unknown = sorted(set(args.files) - {chapter.file for chapter in chosen})
    if unknown or not chosen:
        print(f"guide_replay: no chapter {', '.join(unknown) or '*.md'} in {args.directory}", file=sys.stderr)
        return 2
    if args.unmarked:
        listed = [f"  {chapter.file}:{quote.start + 1}: {quote.first}" for chapter in chosen
                  for quote in chapter.unmarked]
        counts = [f"  {chapter.file}: {len(chapter.unmarked)}" for chapter in chosen if chapter.unmarked]
        print("\n".join(listed + counts) + ("\n" if listed else "") +
              f"guide_replay: {len(chosen)} chapters read, {len(listed)} block(s) unmarked")
        return 1 if listed else 0
    with tempfile.TemporaryDirectory(prefix="guide-replay-") as scratch:
        def one(at: int) -> Replayed:
            root = Path(scratch) / f"{at:03d}"
            root.mkdir()
            return replay(chosen[at], root)

        with ThreadPoolExecutor(max(1, args.workers)) as pool:
            runs = list(pool.map(one, range(len(chosen))))
    if args.write:
        failed = [defect for replayed in runs for defect in replayed.chapter.defects]
        failed += [replayed.failure for replayed in runs if replayed.failure]
        failed += [defect for replayed in runs for defect in replayed.unbound]
        if failed:
            print("\n".join(failed) + "\nguide_replay: a chapter's shape, a step or a typed digest failed; no file "
                  "written",
                  file=sys.stderr)
            return 1
        counts = []
        for replayed in runs:
            path = args.directory / replayed.chapter.file
            text = path.read_text("utf-8")
            new, changed = written(text, replayed)
            if new != text:
                path.write_bytes(new.encode("utf-8"))
            examples = replayed.chapter.examples
            shown = sum(1 for example in examples if example.marker >= 0)
            counts.append(f"  {replayed.chapter.file}: {len(examples)} examples, {shown} of them shown, "
                          f"{changed} rewritten, {sum(1 for example in examples if example.not_run)} not run")
        print(f"guide_replay: {len(runs)} chapters run\n" + "\n".join(counts))
        return 0
    found = [finding for replayed in runs for finding in differences(replayed)]
    print("\n\n".join(found) + ("\n\n" if found else "") +
          f"guide_replay: {len(runs)} chapters run, {len(found)} difference(s)",
          file=sys.stderr if found else sys.stdout)
    return 1 if found else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # what an entry shows is UTF-8, whatever the console's code page
        stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
