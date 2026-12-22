"""AC-287's and AC-288's fixture: a bare remote whose default branch declares one directory registry `dec`, which
counts the fetches it serves (a wrapper of `git upload-pack`) and can hold one until the test lets it go, a minter
`B`, and clones whose ledger view stands behind the remote's."""

from __future__ import annotations

import stat
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from support.view import ok
from support.world import write_lf

REGISTRIES = """\
schema = 15

[project]
name = "lazy"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[mcp]
clients = ["claude-code"]
"""
NOTES = "docs/notes.md"
class Remote:
    """A bare remote whose fetches a clone makes through `serve`: each one appends a line to `counted`, and waits while
    `held` exists (AC-287: the remote counts the fetches it serves, and can hold one until the test releases it)."""

    def __init__(self, world, path: Path):
        self.world, self.path = world, path
        self.counted = world.root / "served"
        self.held = world.root / "held"
        self.serve = world.root / "upload-pack"
        write_lf(self.serve, "#!/bin/sh\n"
                             f'echo served >> "{self.counted.as_posix()}"\n'
                             f'while [ -f "{self.held.as_posix()}" ]; do sleep 0.02; done\n'
                             'exec git upload-pack "$@"\n')
        self.serve.chmod(self.serve.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def counting(self, clone: Path) -> Path:
        """`clone`'s fetches from `origin` made through the counting wrapper."""
        self.world.git(clone, "config", "remote.origin.uploadpack", self.serve.as_posix())
        return clone

    def served(self) -> int:
        return len(self.counted.read_text("utf-8").splitlines()) if self.counted.exists() else 0

    @contextmanager
    def count(self) -> Iterator[list[int]]:
        """The fetches served while the block runs, appended to the yielded list once it ends."""
        before = self.served()
        found: list[int] = []
        yield found
        found.append(self.served() - before)

    def ledger(self) -> str:
        return self.world.git(self.path, "rev-parse", "refs/tessera/alloc/dec")


def landed(world, minter: Path, title: str) -> str:
    """Mint in `minter`, commit and push the entry to `main`; its id."""
    minted = ok(world.tessr(minter, "mint", "dec", title, "--json"), f"mint {title!r}")
    world.commit_all(minter, f"dec: {title}")
    world.git(minter, "push", "-q", "origin", "main")
    return minted.json()["id"]


def stale_pair(world, *names: str, pull: bool = True) -> tuple[Remote, Path, list[Path]]:
    """AC-287's fixture: B (the minter) landed DEC-1 and DEC-2; each clone of `names` converged, its view at counter
    2, its fetches counted; B then minted DEC-3 and landed it, and, with `pull`, each clone pulled `main`, which
    brings the file and leaves the view. Returns the remote, B and the clones."""
    remote = Remote(world, world.seeded_remote(REGISTRIES))
    minter = world.clone(remote.path, "B")
    landed(world, minter, "One")
    landed(world, minter, "Two")
    clones = []
    for name in names:
        clone = remote.counting(world.clone(remote.path, name))
        ok(world.tessr(clone, "setup", "converge"), f"converge in {name}")
        clones.append(clone)
    assert landed(world, minter, "Three") == "DEC-3"
    for clone in clones if pull else ():
        world.git(clone, "pull", "-q", "origin", "main")
        assert view(world, clone) != remote.ledger(), "the premise: git pull leaves the ledger view"
    return remote, minter, clones


def view(world, clone: Path) -> str:
    return world.git(clone, "rev-parse", "refs/tessera/fetched/origin/dec")


def citing(world, clone: Path, text: str) -> None:
    """`clone`'s notes file, committed, citing what `text` says."""
    write_lf(clone / NOTES, f"# Notes\n\n{text}\n")
    world.commit_all(clone, "notes")


def refs(world, clone: Path, prefix: str) -> str:
    """Every ref of `clone` under `prefix`, one `<name> <object>` line each. An empty prefix is refused: git reads an
    empty pattern of `for-each-ref` as matching every ref in one version and none in another (Git for Windows 2.55.0:
    every ref; git 2.56.1 on Linux: none), so a comparison of two such listings could hold with nothing listed."""
    assert prefix, "name the refs to list: refs/ for every ref"
    return world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)", prefix)
