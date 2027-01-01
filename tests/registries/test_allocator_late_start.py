"""Whether a number that an earlier build's purge or clear recorded is given again by what comes after it: traces that the
model `models/number-endings` finds, run with the real tool."""

from __future__ import annotations

import pytest

from support.endings import (ALLOC, cleared, done, git, granted, held_at_its_first_push, land, minted, pulled, purged, pushes_named,
                             started, unless_refused)


def test_a_ledger_started_late_after_a_purge_repeats_no_number(world):
    """ADR-13.2: a purged Registry's numbers are never given again. An owner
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


def undone(world, a, purge):
    """The purge undone as it said (ADR-34.2.6): the Registry declared again, then the deleted head pushed back."""
    land(world, a)
    git(world, a, "push", "-q", "origin", f"{purge.head}:{ALLOC}")
    return ["PLN-1", "PLN-2"]


def other_prefix(world, a, purge):
    """The Registry declared again under a prefix that no floor holds, and two numbers of it granted."""
    land(world, a, "QRS")
    granted(world, a, "QRS-1", "QRS-2")
    return ["QRS-1", "QRS-2"]


def same_prefix(world, a, purge):
    """The Registry declared again behind a moved Horizon, and two numbers of it granted."""
    land(world, a, "PLN", purge.read)
    granted(world, a, "PLN-3", "PLN-4")
    return ["PLN-3", "PLN-4"]


DROPPED = pytest.mark.xfail(strict=True, raises=AssertionError, reason="a hole of the contract (ADR-13.2): a purge's line covers "
                            "any mark of its key at or below its counter, even one of a later Ledger under another prefix")


@pytest.mark.parametrize("again", [undone, pytest.param(other_prefix, marks=DROPPED), same_prefix])
def test_a_ledger_rewound_after_a_purge_of_an_earlier_one_repeats_no_number_to_a_clone_that_saw_past_it(world, again):
    # refs: AC-130
    """ADR-13.2: a record covers the marks of the Ledger that it ended, never those of a Ledger that began after it. A mint
    refused E-ALLOC-REGRESSION repeats no number."""
    remote, a = started(world)
    granted(world, a, "PLN-1", "PLN-2")
    land(world, a, None)
    seen = again(world, a, purged(world, a))
    world.tessr(a, "system", "fetch")
    git(world, remote, "update-ref", ALLOC, git(world, remote, "rev-parse", f"{ALLOC}^"))
    ids = unless_refused(("E-ALLOC-REGRESSION",), minted, world, a, 1)
    assert ids is None or ids[0] not in seen, f"{ids} granted again"


def test_a_clone_that_is_behind_a_purge_and_a_clear_is_told_no_push_that_repeats_a_number(world):
    # refs: AC-130
    remote, a = started(world)
    granted(world, a, "PLN-1")
    b = world.clone(remote, "b")
    done(world.tessr(b, "system", "fetch"), "fetch")
    granted(world, a, "PLN-2")
    land(world, a, None)
    purged(world, a)
    cleared(world, a)
    land(world, a)
    fetched = world.tessr(pulled(world, b), "system", "fetch")
    for push in pushes_named(fetched.out + fetched.err):
        git(world, b, *push)
    assert unless_refused(("E-ALLOC-REGRESSION",), minted, world, b, 1) in (["PLN-3"], None)


@pytest.mark.parametrize("landed", [True, False], ids=["its-document-on-main", "no-document-on-main"])
def test_a_mint_in_a_clone_that_has_not_fetched_a_purge_starts_no_ledger_again(world, landed):
    # refs: AC-130
    """The clone's view of `main` still declares `plan`: a mint of another Registry passes, or sends its reader to a fetch."""
    remote, ours = started(world)
    theirs = world.clone(remote, "theirs")
    done(world.tessr(ours, "mint", "plan", "Old plan"), "mint")
    if landed:
        git(world, ours, "add", "-A")
        git(world, ours, "commit", "-q", "--no-verify", "-m", "PLN-1")
        git(world, ours, "push", "-q", "origin", "main")
        pulled(world, theirs)
    done(world.tessr(theirs, "status"), "status")
    land(world, ours, None)
    purged(world, ours)
    told = world.tessr(theirs, "mint", "adr", "Something else")
    assert ALLOC not in world.remote_refs(remote), told.out + told.err
    assert told.code == 0 or "tessr system fetch" in told.err, told.out + told.err
