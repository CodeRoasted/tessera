"""`tessr retire --by` of a successor whose own retirement landed and no `tessr sync` has recorded yet (ADR-5.2): the
successor must be bound, and a retired Entry never is, so the command refuses as it does once the Ledger records it."""

from __future__ import annotations

import pytest

from support.landed import land, landed_repo, ran

OLD, NEW = "DEC-1", "DEC-2"


@pytest.mark.parametrize("ending", [pytest.param(("--by", NEW), id="superseded"), pytest.param(("--force",), id="plain")])
@pytest.mark.parametrize("plan", [pytest.param((), id="written"), pytest.param(("--plan",), id="planned")])
def test_a_successor_whose_landed_retirement_is_not_recorded_is_refused(world, ending, plan):
    # refs: ADR-5.2
    repo = landed_repo(world)
    ran(world.tessr(repo, "retire", OLD, *ending))
    land(world, repo)
    moves = (repo / ".tessera/moves").read_bytes()
    second = world.tessr(repo, "retire", NEW, "--by", OLD, *plan, "--json")
    assert second.code == 1, f"{OLD}, retired, is accepted as the successor of {NEW}:\n{second.out}"
    assert second.error()["code"] == "E-RETIRE-BY", second.out
    assert (repo / ".tessera/moves").read_bytes() == moves, "a refused retire wrote its line"


def test_two_entries_of_one_tree_never_retire_each_other(world):
    # refs: ADR-5.2
    repo = landed_repo(world)
    ran(world.tessr(repo, "retire", OLD, "--by", NEW))
    moves = (repo / ".tessera/moves").read_bytes()
    second = world.tessr(repo, "retire", NEW, "--by", OLD, "--json")
    assert second.code == 1, f"the chain closes on itself: {OLD} by {NEW}, then {NEW} by {OLD}:\n{second.out}"
    assert second.error()["code"] == "E-RETIRE-BY", second.out
    assert (repo / ".tessera/moves").read_bytes() == moves, "a refused retire wrote its line"
