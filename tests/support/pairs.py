"""A clone and its bare remote kept side by side, the clone naming the remote by a relative path: the pair is built
once per session, and each case of a test runs on a byte copy of its own, with the remote's refs and the clone's marks."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from support.failingwrites import FailingWrites
from support.world import World, ask_to_stop
from tessr.doors.client import Client


@dataclass(frozen=True)
class Pair:
    """One copy of the pair, and the faults its commands' engine can meet."""

    world: World
    faults: FailingWrites
    root: Path

    @property
    def clone(self) -> Path:
        return self.root / "clone"

    @property
    def remote(self) -> Path:
        return self.root / "remote.git"

    def run(self, *argv: str):
        return self.world.tessr(self.clone, *argv, env=self.faults.env)

    def shared(self) -> dict[str, str]:
        """The remote's refs under `refs/tessera/alloc/`: unmoved, no Ledger commit was made."""
        return self.world.remote_refs(self.remote, "refs/tessera/alloc/")

    def view(self) -> dict[str, str]:
        """The clone's own refs under `refs/tessera/`: its view of the remote's Ledgers."""
        return self.world.remote_refs(self.clone)

    def state(self, name: str) -> bytes | None:
        """The bytes of `name`, a file of the clone's own state; None for no file."""
        path = self.clone / ".git/tessera" / name
        return path.read_bytes() if path.exists() else None

    def end(self) -> None:
        """The fault disarmed and the clone's engine asked to stop, so that no two cases' engines stand together."""
        self.faults.disarm()
        ask_to_stop(Client(self.clone))


def pairs(world: World, name: str, registries: str, files: dict[str, str], prepare: Callable[[World, Path], None],
          remote: str = "origin") -> Callable[[], Pair]:
    """The maker of copies of the pair `name`: a remote seeded with `registries` and `files`, and a clone of it on which
    `prepare(world, clone)` ran; `remote` "" for a configuration in Local mode."""
    faults, made = FailingWrites(world), []

    def build(builder: World, folder: str) -> Path:
        bare = builder.seeded_remote(registries, files, remote)
        root = builder.root / folder
        root.mkdir()
        clone = builder.clone(bare, f"{folder}/clone")
        if not remote:  # its numbers live in the clone, whose owner gives the word that starts them (`World._worded`)
            builder.owned.add(clone)
        prepare(builder, clone)
        assert builder.tessr(clone, "system", "engine", "stop").code == 0
        bare.rename(root / "remote.git")
        builder.git(clone, "remote", "set-url", "origin", "../remote.git")
        return root

    def copy() -> Pair:
        template = world.root / name
        if not template.exists():
            world.from_template(name, f"pair-{name}", build)
        root = world.root / f"{name}-{len(made)}"
        made.append(root)
        shutil.copytree(template, root, symlinks=True)
        world.clones.append(root / "clone")
        return Pair(world, faults, root)
    return copy
