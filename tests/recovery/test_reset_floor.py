"""Whether a reset's plan can put back a Ledger below the floor of its prefix: a trace that the model
`models/number-endings` finds, run with the real tool. Every test here is red on a defect."""

from __future__ import annotations

import pytest

from support.endings import done, git, granted, land, minted, pulled, purged, pushes_named, started


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a reset's plan reads no floor, and names the push of a "
                   "head below it")
def test_a_reset_planned_in_a_clone_that_is_behind_a_purge_repeats_no_number(world):
    """ADR-13.2: a floor binds every later declaration of its prefix, so the next mint is above it."""
    remote, a = started(world)
    granted(world, a, "PLN-1")
    b = world.clone(remote, "b")
    done(world.tessr(b, "system", "fetch"), "fetch")
    granted(world, a, "PLN-2")
    land(world, a, None)
    purged(world, a)
    land(world, a)
    plan = done(world.tessr(pulled(world, b), "ledger", "reset", "plan", "--plan"), "reset --plan")
    for push in pushes_named(plan.out):
        git(world, b, *push)
    assert minted(world, b, 1) == ["PLN-3"]
