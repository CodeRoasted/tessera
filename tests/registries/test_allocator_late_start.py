"""Whether the push that starts a Ledger can land after that Ledger was used and purged: a trace that the model
`models/number-endings` finds, run with the real tool. The test is red on a defect."""

from __future__ import annotations

import pytest

from support.endings import held_at_its_first_push, land, minted, purged, started


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the push that starts a Ledger names no floor, and the "
                   "mint after it reads none")
def test_a_ledger_started_late_after_a_purge_repeats_no_number(world):
    """ADR-13.4: a purged Registry's numbers are never granted again, unless the horizon moves past the purge. The
    clone `b` stops between its fetch and its push, as a laptop does when its lid closes."""
    remote, a = started(world, None)
    land(world, a)
    with held_at_its_first_push(world, world.clone(remote, "b"), "mint", "plan", "From b", "--json") as go_on:
        granted = minted(world, a, 1)
        land(world, a, None)
        purged(world, a)
        late = go_on()
    assert late.code != 0 or late.json()["id"] not in granted, late.out
