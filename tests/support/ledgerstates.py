"""A remote's Ledger moved by force, as an owner or an accident moves it: a local bare repository's ref, written by git."""

from __future__ import annotations

from pathlib import Path

from support.world import World


def set_ref(world: World, remote: Path, ref: str, commit: str | None) -> None:
    """`ref` of `remote` at `commit`, or gone for None."""
    world.git(remote, "update-ref", *(("-d", ref) if commit is None else (ref, commit)))
