"""Whether the push that starts a Ledger can land after that Ledger was used and purged: a trace that the model
`models/number-endings` finds, run with the real tool."""

from __future__ import annotations

from support.endings import done, held_at_its_first_push, land, minted, pulled, purged, started


def test_a_ledger_started_late_after_a_purge_repeats_no_number(world):
    """ADR-13.4: a purged Registry's numbers are never granted again, unless the horizon moves past the purge. An owner
    starts the Ledger from the clone `b`, which stops between its fetch and its push, as a laptop does when its lid
    closes; the Registry is declared again after that push."""
    remote, a = started(world, None)
    land(world, a)
    b = world.clone(remote, "b")
    with held_at_its_first_push(world, b, "setup", "converge", "--new-ledger", "plan") as go_on:
        done(world.tessr(a, "setup", "converge"), "converge")
        granted = minted(world, a, 1)
        land(world, a, None)
        purged(world, a)
        go_on()
    land(world, a)
    again = minted(world, pulled(world, b), 1)
    assert again[0] not in granted, f"{again} granted again"
