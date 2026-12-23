"""A clone of a bare remote whose work lands as a team's does: `landed_repo` builds it, `land` commits the clone's
work, past the hook, and pushes it to the Default branch."""

from __future__ import annotations

import json
import os
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from support.world import World, write_lf

HEAD = """\
schema = 15

[project]
name = "landed"
"""
DEC = """
[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
"""A directory Registry whose level-2 headings are numbered sections."""
ONE = "docs/dec/DEC-1.md"
TWO = "docs/dec/DEC-2.md"
FILES = {ONE: "# One\n\n## 1. First\n\nText one.\n\n## 2. Second\n\nText two.\n", TWO: "# Two\n\nNo section.\n"}


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def land(world: World, repo: Path, files: dict[str, str] | None = None, message: str = "land") -> str:
    """`files` written and everything the clone holds committed and pushed to the remote's `main`; the commit."""
    write(repo, files or {})
    commit = world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    return commit


def landed_repo(world: World, registries: str = HEAD + DEC, files: dict[str, str] | None = None, *,
                converged: bool = True) -> Path:
    """A clone, `clone`, of a remote whose `main` holds `registries` and `files` (`FILES` when none are given), its
    ledgers created by a convergence, whose writes have landed too, unless `converged` is false."""
    remote = world.seeded_remote(registries, FILES if files is None else files)
    repo = world.clone(remote, "clone")
    if converged:
        ran(world.tessr(repo, "setup", "converge"))
        if world.git(repo, "status", "--porcelain"):
            land(world, repo, message="what the convergence wrote")
    return repo


def ran(result):
    """`result`, which exited 0."""
    assert result.code == 0, f"exit {result.code}\n{result.out}{result.err}"
    return result


def config(repo: Path) -> Path:
    return repo / ".tessera/registries.toml"


def ledger(world: World, repo: Path, key: str) -> str | None:
    """The remote's head of `key`'s Ledger, None when it holds none."""
    out = world.git(repo, "ls-remote", "origin", f"refs/tessera/alloc/{key}")
    return out.split()[0] if out else None


def findings(result) -> list[tuple[str, str]]:
    """The code and the location of each error a `--json` check answered, in order; a check refused before it judged,
    whose answer holds no finding, fails here with that answer."""
    answer = result.json()
    assert "errors" in answer, f"check judged nothing, exit {result.code}:\n{result.out}{result.err}"
    return [(error["code"], error["location"]) for error in answer["errors"]]


@contextmanager
def engine_ended_by_its_pid(clone: Path) -> Iterator[None]:
    """After the block, the engine of `clone` is ended by its pid: for a defect under which no stop request reaches the
    engine, so that the test that proves it leaves none behind."""
    try:
        yield
    finally:
        endpoint = clone / ".git/tessera/engine.json"
        if endpoint.is_file():
            os.kill(json.loads(endpoint.read_bytes())["pid"], signal.SIGTERM)
            endpoint.unlink()
