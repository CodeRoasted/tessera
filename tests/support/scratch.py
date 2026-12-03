"""Ledgers written alone and brought together (ADR-1.2): each Ledger written by this build in a repository of its own,
where no other Ledger records its prefix, then pushed into one fixture's remote, the state two clones' Ledgers left
before the guard. The prefix-ownership and drafts tests share it."""

from __future__ import annotations

from pathlib import Path

from support.world import FETCH_LEDGERS, write_lf

VIEW = (*FETCH_LEDGERS, "+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*")
"""The clone's whole view of `origin`'s ledgers, floors and reset refs, filled by git alone."""


def scratch_ledgers(world, name: str, registries_text: str, steps: tuple[tuple[str, ...], ...] = ()) -> Path:
    """A repository of its own: a bare remote `<name>.git` whose `main` holds `registries_text`, cloned as `name`,
    converged, then each tessr command of `steps` run; its ledgers fetched into the clone's view."""
    bare = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    world.write_config(seed, registries_text)
    write_lf(seed / "README.md", f"{name}\n")
    world.commit_all(seed, "configuration")
    world.git(seed, "push", "-q", str(bare), "main")
    clone = world.clone(bare, name)
    for argv in (("setup", "converge",), *steps):
        ran = world.tessr(clone, *argv)
        assert ran.code == 0, f"{name}: tessr {' '.join(argv)}: {ran.out}{ran.err}"
    world.git(clone, "fetch", "-q", "origin", *VIEW)
    return clone


def transplanted(world, files: dict[str, str], registries_text: str, ledgers: dict[str, Path]) -> tuple[Path, Path]:
    """The fixture's remote, its `main` holding `registries_text` and `files`, each Ledger of `ledgers` (key -> the
    scratch clone that wrote it) pushed into it, and a clone `acme` whose view holds them."""
    remote = world.seeded_remote(registries_text, files)
    for key, source in ledgers.items():
        world.git(source, "push", "-q", str(remote), f"refs/tessera/fetched/origin/{key}:refs/tessera/alloc/{key}")
    clone = world.clone(remote, "acme")
    world.git(clone, "fetch", "-q", "origin", *VIEW)
    return remote, clone
