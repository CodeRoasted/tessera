"""What a clear prints to undo itself, when it deleted no ref."""

from __future__ import annotations

from support.world import local_repo_with

CONFIG = """\
schema = 15

[project]
name = "undone"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""


def test_a_clear_that_deletes_no_ref_and_stages_nothing_prints_no_way_back(world):
    # refs: AC-354
    repo = local_repo_with(world, {}, CONFIG)
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "rm", "-q", "-r", ".tessera")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "Remove Tessera")
    world.git(repo, "update-ref", "-d", "refs/tessera/alloc/dec")
    planned = world.tessr(repo, "setup", "clear", "--plan", "--json").json()
    cleared = world.tessr(repo, "setup", "clear", "--confirm", planned["project"], "--digest", planned["digest"], "--json")
    assert cleared.code == 0, cleared.out + cleared.err
    assert (cleared.json()["deleted"], cleared.json()["undo"]) == ([], None), cleared.out
