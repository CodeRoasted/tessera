"""Whether a number that a purged Ledger granted is granted again: traces that the model `models/number-endings` finds,
run with the real tool. Every test here is red on a defect."""

from __future__ import annotations

import json

import pytest

from support.endings import (ALLOC, done, git, granted, held_at_its_first_push, land, minted, pulled, purged,
                             started, unless_refused)


def undone(world, a, plan):
    """The purge undone as it says (ADR-34.2.6): the Registry declared again, then the deleted head pushed back."""
    land(world, a)
    git(world, a, "push", "-q", "origin", f"{plan['ledger']['head']}:{ALLOC}")
    return ["PLN-1", "PLN-2"]


def other_prefix(world, a, plan):
    """The Registry declared again under a prefix that no floor holds, and two numbers of it granted."""
    land(world, a, "QRS")
    granted(world, a, "QRS-1", "QRS-2")
    return ["QRS-1", "QRS-2"]


def restarted(world, a, plan):
    """The numbers restarted by the horizon (ADR-6.2), and two of the new ones granted."""
    land(world, a, None, plan["read"])
    land(world, a, "PLN", plan["read"])
    granted(world, a, "PLN-1", "PLN-2")
    return ["PLN-1", "PLN-2"]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a purge's line drops a later mark of the same Registry, "
                   "so the clone that saw past a rewound Ledger mints on it")
@pytest.mark.parametrize("again", [undone, other_prefix, restarted])
def test_a_ledger_rewound_after_a_purge_of_an_earlier_one_repeats_no_number_to_a_clone_that_saw_past_it(world, again):
    """Two records disagree here. ADR-2.4: a clone that saw a lost commit refuses E-ALLOC-REGRESSION. ADR-13.2, rule 1
    of a stale mark: the line of a purge drops any mark of its Registry with a counter as low, whatever head the mark
    names. A Ledger that began after that purge has such marks. The test asks for what both protect: no number twice.
    A mint refused E-ALLOC-REGRESSION keeps it."""
    remote, a = started(world)
    granted(world, a, "PLN-1", "PLN-2")
    land(world, a, None)
    seen = again(world, a, purged(world, a))
    world.tessr(a, "system", "fetch")
    behind = git(world, remote, "rev-parse", f"{ALLOC}^")
    git(world, remote, "update-ref", ALLOC, behind)
    ids = unless_refused(("E-ALLOC-REGRESSION",), minted, world, a, 1)
    assert ids is None or ids[0] not in seen, f"{ids} granted again"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a purge reads the clone's old view of the Default "
                   "branch, so its floor's line is born behind the horizon and holds nothing")
def test_a_purge_from_a_clone_that_is_behind_leaves_no_number_to_grant_again(world):
    """ADR-13.4: a purged Registry's numbers are never granted again, unless the horizon moves past the purge. Here
    the horizon moved before it, and `plan` was declared again."""
    remote, a = started(world)
    granted(world, a, "PLN-1")
    land(world, a, None)
    first = purged(world, a)
    b = world.clone(remote, "b")
    restarted(world, a, first)
    refused = world.tessr(b, "ledger", "purge", "plan", "--plan")
    if refused.code == 0:
        purged(world, b)
    assert minted(world, a, 1) == ["PLN-3"]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a move of the horizon that lands while a purge's push is "
                   "on its way frees the numbers of the floor that the push then writes")
def test_a_purge_that_a_move_of_the_horizon_overtakes_leaves_no_number_to_grant_again(world):
    """ADR-6.2 and ADR-13.4: only a move of the horizon past a purge frees its numbers, and it names each. This move
    landed before the purge, while the Ledger still stood. A purge refused then, by its
    own code for refs that moved or by the one of a push that a remote refuses, keeps the promise: the Ledger stands."""
    remote, a = started(world)
    granted(world, a, "PLN-1")
    b = world.clone(remote, "b")
    read = land(world, a, None)
    pulled(world, b)
    plan = json.loads(done(world.tessr(b, "ledger", "purge", "plan", "--plan", "--json"), "purge --plan").out)
    with held_at_its_first_push(world, b, "ledger", "purge", "plan", "--confirm", "plan", "--digest",
                                plan["digest"]) as go_on:
        land(world, a, None, read)
        ended = go_on()
    unless_refused(("E-PURGE-MOVED", "E-ALLOC-REMOTE"), done, ended, "purge")
    land(world, a, "PLN", read)
    assert minted(world, a, 1) == ["PLN-2"]
