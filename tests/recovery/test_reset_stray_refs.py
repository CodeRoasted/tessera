"""What a reset reads of refs that Tessera did not write whole: a head without a counter, and a ref beside the resets."""

from __future__ import annotations

from support.restore import hand_commit
from support.world import FORMS_REGISTRIES, local_repo_with

ALLOC = "refs/tessera/alloc/dec"


def test_ac449_a_head_that_states_no_counter_is_reset_from_the_ledger_beneath_it(world):
    # refs: AC-449
    repo = local_repo_with(world, {}, FORMS_REGISTRIES)
    assert world.tessr(repo, "mint", "dec", "One").code == 0
    good = world.git(repo, "rev-parse", ALLOC)
    bad = hand_commit(world, repo, good, {"counter": None}, "by hand")
    world.git(repo, "update-ref", ALLOC, bad)
    planned = world.tessr(repo, "ledger", "reset", "dec", "--plan", "--json")
    assert planned.code == 0, planned.out
    [parent] = planned.json()["parents"]
    assert (parent["commit"], parent["counter"], parent["rows_from"]) == (bad, None, [good]), planned.out
    assert (planned.json()["kept"], planned.json()["floor"]) == (["DEC-1"], 1), planned.out


def test_a_ref_beside_the_resets_that_names_no_epoch_raises_no_counter(world):
    repo = local_repo_with(world, {}, FORMS_REGISTRIES)
    assert world.tessr(repo, "mint", "dec", "One").code == 0
    good = world.git(repo, "rev-parse", ALLOC)
    stray = hand_commit(world, repo, good, {"counter": "50\n"}, "by hand")
    world.git(repo, "update-ref", "refs/tessera/reset/dec/backup", stray)
    planned = world.tessr(repo, "ledger", "reset", "dec", "--plan", "--json").json()
    assert (planned["epoch"], planned["floor"]) == (1, 1), planned
