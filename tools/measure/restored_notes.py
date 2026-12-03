#!/usr/bin/env python3
"""How many numbered documents of a folder were deleted, then restored with an edit, on the first-parent history of a
branch: read-only, from git's objects alone, on any repository.

    python3 tools/measure/restored_notes.py <repo> <folder> [--rev main] [--pattern 'DN-0*([1-9][0-9]*)']

A document is keyed by the number `--pattern`'s first group reads in its file name, so a note restored under another
slug is the same note. Walking the first-parent history oldest first, each commit read whole, a number is deleted
by the commit whose tree holds no file stating it while its parent's did, and restored by a later commit whose tree
holds one again: a restore across a gap, at least one first-parent tree holding no file stating it (AC-355). A rename
within one commit, edited or not, is no restore. The restore is with an edit when the blobs the restored files hold
differ from those the number held before its deletion. It prints one line per number restored with an
edit, `<number>\\t<deleting commit sha12>\\t<restoring commit sha12>`, then `restored with an edit: <count>` and
`restored unchanged: <count>`; it counts a number once however many times it was restored. Nothing is written."""

from __future__ import annotations

import argparse
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATTERN = r"DN-0*([1-9][0-9]*)"


@dataclass
class Restores:
    """The numbers restored with an edit, each with the commits that deleted and restored it, and those restored
    unchanged."""

    edited: dict[int, tuple[str, str]] = field(default_factory=dict)
    unchanged: set[int] = field(default_factory=set)


def first_parent_changes(repo: Path, folder: str, rev: str) -> list[tuple[str, list[tuple[str, str, str, str]]]]:
    """Each first-parent commit of `rev` that changes `folder`, oldest first, with its changes there: (status, old
    blob, new blob, path), renames read as a deletion and an addition, a merge read against its first parent."""
    log = subprocess.run(["git", "-C", str(repo), "log", "--first-parent", "--diff-merges=first-parent", "--reverse",
                          "--raw", "--no-renames", "--no-abbrev", "--format=%x00%H", rev, "--", folder],
                         check=True, capture_output=True, encoding="utf-8", errors="surrogateescape").stdout
    out = []
    for chunk in log.split("\0")[1:]:
        lines = chunk.strip("\n").splitlines()
        changes = []
        for line in lines[1:]:
            if not line.startswith(":"):
                continue
            meta, path = line.split("\t", 1)
            _, _, old, new, status = meta.split(" ")
            changes.append((status[0], old, new, path))
        out.append((lines[0], changes))
    return out


def restored(repo: Path, folder: str, rev: str = "HEAD", pattern: str = DEFAULT_PATTERN) -> Restores:
    """The numbers of `folder`'s documents deleted, then restored across a gap, on `rev`'s first-parent history (as
    the module states). A commit is read whole before any number is judged, so a rename within one commit, with an
    edit or without, never empties its number's files and is no restore."""
    numbered = re.compile(pattern)
    held: dict[int, dict[str, str]] = {}
    gone: dict[int, tuple[str, frozenset[str]]] = {}
    found = Restores()
    for commit, changes in first_parent_changes(repo, folder, rev):
        before: dict[int, frozenset[str]] = {}
        for status, old, new, path in changes:
            match = numbered.search(path.rsplit("/", 1)[-1])
            if match is None:
                continue
            number = int(match.group(1))
            files = held.setdefault(number, {})
            before.setdefault(number, frozenset(files.values()))
            if status == "D":
                files.pop(path, None)
            else:
                files[path] = new
        for number, blobs in before.items():
            now = frozenset(held[number].values())
            if not now and blobs:
                gone[number] = (commit, blobs)
            elif now and number in gone:
                deleting, last = gone.pop(number)
                if now != last:
                    found.edited.setdefault(number, (deleting, commit))
                else:
                    found.unchanged.add(number)
    found.unchanged -= set(found.edited)
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", type=Path)
    parser.add_argument("folder")
    parser.add_argument("--rev", default="HEAD")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN)
    args = parser.parse_args()
    found = restored(args.repo, args.folder, args.rev, args.pattern)
    for number, (deleting, restoring) in sorted(found.edited.items()):
        print(f"{number}\t{deleting[:12]}\t{restoring[:12]}")
    print(f"restored with an edit: {len(found.edited)}")
    print(f"restored unchanged: {len(found.unchanged)}")


if __name__ == "__main__":
    main()
