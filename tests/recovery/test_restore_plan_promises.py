"""AC-445's plan while another clone has written: it reads the remote, and moves no ref of the clone."""

from __future__ import annotations

from support.restore import decisions_fixture, plan_entry, untouched_clone
from support.view import ok


def test_a_restores_plan_reads_another_clones_mint_and_moves_no_ref_of_the_clone(world):
    # refs: AC-445
    remote, clone = decisions_fixture(world)
    other = world.clone(remote, "other")
    minted = ok(world.tessr(other, "mint", "decisions", "Elsewhere", "--json"), "mint in the other clone").json()
    before = untouched_clone(world, remote, clone)
    plan = plan_entry(world, clone, "DEC-3")
    assert plan["head"] == world.git(remote, "rev-parse", "refs/tessera/alloc/decisions"), (minted, plan)
    assert untouched_clone(world, remote, clone) == before
