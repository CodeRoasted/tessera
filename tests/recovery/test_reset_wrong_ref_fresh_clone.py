"""The reset that a refusal names, run in a clone that never saw the Ledger (ADR-34.2.5): it may refuse, and it never
starts the numbers over, since the clone that granted them still holds them."""

from __future__ import annotations

import pytest

from support.installed import ok
from support.world import World
from test_reset_wrong_ref import mint, mistaken


@pytest.mark.parametrize("key, taken", [("lexicon", 2), ("notes", 2)], ids=["names that landed", "a note not landed"])
def test_a_fresh_clones_reset_never_grants_a_number_twice(world: World, key, taken):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    if key == "notes":
        author, remote, head = mistaken(world, key, pushed="nothing")
        assert mint(world, author, key, "Not landed").json()["number"] == taken
        world.git(remote, "update-ref", "refs/tessera/alloc/notes", head)
    else:
        _, remote, _ = mistaken(world, key)
    fresh = world.clone(remote, "fresh")
    planned = world.tessr(fresh, "ledger", "reset", key, "--plan", "--json")
    if planned.code != 0:
        return
    ok(world, fresh, "ledger", "reset", key, "--confirm", key, "--digest", planned.json()["digest"])
    minted = mint(world, fresh, key, "Later")
    assert minted.code != 0 or minted.json()["number"] > taken, f"a number granted before is granted again: {minted.out}"
