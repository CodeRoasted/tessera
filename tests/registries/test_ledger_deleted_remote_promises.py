"""AC-273: a clone that saw a Ledger refuses its side effects once the remote lost it, and creates no other in its
place: a second Ledger would grant its numbers again."""

from __future__ import annotations

import pytest

TASKS = "refs/tessera/alloc/tasks"
REGISTRIES = """\
schema = 15

[project]
name = "lost"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.tasks]
prefix = "TSK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "directory"
path = "docs/tasks"
"""


@pytest.mark.parametrize("act", [("mint", "adr", "Second"), ("setup", "converge")], ids=["mint", "converge"])
def test_a_side_effect_refused_for_a_ledger_the_remote_lost_leaves_every_ref_of_the_remote_as_it_was(world, act):
    # refs: AC-273
    remote = world.seeded_remote(REGISTRIES)
    clone = world.clone(remote, "c")
    for registry in ("adr", "tasks"):
        assert world.tessr(clone, "mint", registry, "First").code == 0
    world.git(remote, "update-ref", "-d", TASKS)
    before = world.remote_refs(remote)
    assert TASKS not in before
    refused = world.tessr(clone, *act, "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (1, "E-ALLOC-REGRESSION", TASKS)
    assert world.remote_refs(remote) == before, "the refused act wrote a Ledger ref on the remote"
