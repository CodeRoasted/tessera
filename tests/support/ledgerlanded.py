"""The remote the tests of a Ledger and its landed numbers share (ADR-2.2): `intact`, DOC-1 to DOC-4 minted and landed by
clone `a`, and what lands more there. Every remote is a local bare repository."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import write_lf as _write_lf

ALLOC = "refs/tessera/alloc/"
ADR, NOTES, TASKS = f"{ALLOC}adr", f"{ALLOC}notes", f"{ALLOC}tasks"
CONFIG = ".tessera/registries.toml"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:03}-{title}.md"

[registries.notes]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def land(world, repo: Path, message: str, files: dict[str, str] | None = None) -> str:
    for name, text in (files or {}).items():
        write_lf(repo / name, text)
    commit = world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    world.git(repo, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
    return commit


def configured(repo: Path, old: str, new: str) -> dict[str, str]:
    """The configuration of `repo` with `new` for `old`, or at its end when `old` is empty."""
    text = (repo / CONFIG).read_text("utf-8")
    assert not old or text.count(old) == 1, (old, text)
    return {CONFIG: text.replace(old, new) if old else text + new}


def mint(world, repo: Path, *titles: str, registry: str = "adr") -> list[str]:
    return [ok(world.tessr(repo, "mint", registry, title, "--json"), title).json()["id"] for title in titles]


def intact(world, registries: str = REGISTRIES, files: dict[str, str] | None = None) -> tuple[Path, Path]:
    """The remote and clone `a`, DOC-1 to DOC-4 minted and landed there, and the ledgers of every Registry."""
    remote = world.seeded_remote(registries, files)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    assert mint(world, a, "One", "Two", "Three", "Four") == ["DOC-1", "DOC-2", "DOC-3", "DOC-4"]
    land(world, a, "four documents")
    return remote, a
