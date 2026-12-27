"""A folder that a command writes in, turned into a link, and what stood before and after: the folder that the link
leads to, `git status` and every Ledger. An exit code proves nothing of what was written, so no comparison here reads one.

`landing_place` is a landed repository that holds what every command that writes a file of the working tree needs: a
directory Registry of labelled documents, a File registry of heading rows, the Global registry, and prose that cites a
document from a folder of its own."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from support.landedrepo import FIRST, REGISTRIES, SECOND, landed
from support.linked import Clone
from support.world import World, write_lf

DEC, TASKS, NAMES, PROSE = "docs/dec", "docs/tasks", "docs/names", "docs/prose"
TASKS_FILE, NAMES_FILE, CITES = f"{TASKS}/tasks.md", f"{NAMES}/names.md", f"{PROSE}/cites.md"
ROWS_AND_NAMES = f"""
[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "{TASKS_FILE}"

[registries.tasks.rows]
on = "heading"
level = 2

[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["{NAMES_FILE}"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
FILES = {TASKS_FILE: "# Tasks\n\nKept.\n", NAMES_FILE: "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n",
         CITES: "# Prose\n\nSee DEC-1.1 and [the first](../dec/DEC-001-first.md).\n"}


def landing_place(world: World, files: dict[str, str] | None = None, registries: str = REGISTRIES + ROWS_AND_NAMES,
                  branch: str | None = "work", documents: tuple[str, str] = (FIRST, SECOND)) -> Clone:
    """The clone, on the branch `branch`, or on `main`, the documents of `dec` at the paths `documents`; its `secret` is the one file of a folder outside it."""
    outside = world.root / "outside"
    outside.mkdir()
    write_lf(outside / "kept.md", "Kept.\n")
    path = landed(world, {**FILES, **(files or {})}, registries, documents)
    if branch is not None:
        world.git(path, "switch", "-q", "-c", branch)
    return Clone(world, path, outside / "kept.md")


def held(folder: Path) -> dict[str, object]:
    """Every name below `folder`, none of it read through a link: a link's text, a file's bytes, mode and inode, which a
    file written again with the same bytes changes, and True for a folder."""
    found: dict[str, object] = {}
    for at, folders, files in os.walk(folder):
        for name in (*folders, *files):
            full = Path(at) / name
            stands = full.lstat()
            found[full.relative_to(folder).as_posix()] = os.readlink(full) if full.is_symlink() else \
                True if full.is_dir() else (full.read_bytes(), stands.st_mode, stands.st_ino)
    return found


def changed(before: dict[str, object], after: dict[str, object]) -> list[str]:
    return sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))


def ledgers(clone: Clone) -> str:
    """Every Ledger, floor and record of a clear: those of the remote, and those that the clone holds as its own."""
    return "\n".join(clone.world.git(place, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/alloc",
                                     "refs/tessera/floor", "refs/tessera/cleared")
                     for place in (clone.path, clone.world.root / "remote.git"))


def standing(clone: Clone) -> dict[str, dict[str, object]]:
    """What a refused command leaves as it was: the folder outside, every file of the working tree, what git says of it,
    and every Ledger. Of the git directory, where git and the engine write, only what no command may put there: a
    markdown file, or a name in `info`."""
    git = clone.path / ".git"
    return {"outside": held(clone.secret.parent),
            "the working tree": {name: what for name, what in held(clone.path).items()
                                 if name.split("/")[0] != ".git"},
            "git status": dict.fromkeys(clone.world.git(clone.path, "status", "--porcelain", "-uall").splitlines(), True),
            "the ledgers": dict.fromkeys(ledgers(clone).splitlines(), True),
            "the git directory": {str(path): True for path in (*git.rglob("*.md"), *(git / "info").iterdir())}}


def moved(before: dict[str, dict[str, object]], after: dict[str, dict[str, object]]) -> list[str]:
    """Each thing of `standing` that changed, with the names that did."""
    return [f"{what}: {names}" for what in before if (names := changed(before[what], after[what]))]


def led_out(clone: Clone, folder: str) -> Path:
    """`folder` moved out of the clone as it stands, a link in its place; the folder where it is now, one of a single file
    where nothing stood."""
    away = clone.secret.parent / folder.replace("/", "-")
    place = clone.path / folder
    if place.exists():
        shutil.move(place, away)
    else:
        away.mkdir()
        write_lf(away / "kept.md", "Kept.\n")
    clone.link(folder, away)
    return away


def led_back(clone: Clone, base: str, folder: str, away: Path) -> None:
    """The tree of the commit `base` again, the link gone first, so that git follows it nowhere, and the folder outside."""
    (clone.path / folder).unlink()
    shutil.rmtree(away)
    clone.world.git(clone.path, "reset", "-q", "--hard", base)
    clone.world.git(clone.path, "clean", "-fdq")
