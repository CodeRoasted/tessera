"""The packs that a fetch apart brought, moved into the store (ADR-29.2.5)."""

from __future__ import annotations

import shutil

import pytest

from support.world import write_lf, deletable

from tessr.foundation import objectview


@pytest.mark.parametrize("held", [(".pack",), (".pack", ".rev")], ids=" and ".join)
def test_a_pack_that_a_killed_move_left_without_its_index_is_completed(world, held):
    # refs: AC-draft-5017b5-1
    repo = world.repo("held")
    write_lf(repo / "a", "one\n")
    commit = world.commit_all(repo, "one")
    world.git(repo, "-c", "pack.writeReverseIndex=true", "repack", "-a", "-d", "-q")
    objects, made = repo / ".git/objects", world.root / "made"
    shutil.copytree(objects / "pack", made / "objects/pack")
    brought = {path.name for path in (made / "objects/pack").iterdir()}
    for path in list((objects / "pack").iterdir()):
        if path.suffix not in held:
            deletable(path).unlink()
    assert world.git(repo, "cat-file", "-t", commit, check=False) == ""
    objectview.take(made, objects, "sha1")
    assert {path.name for path in (objects / "pack").iterdir()} == brought
    assert world.git(repo, "cat-file", "-t", commit) == "commit"
