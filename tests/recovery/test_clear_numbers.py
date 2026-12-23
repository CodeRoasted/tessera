"""Whether a number is granted again after a clear and a reinstall: traces that the model `models/number-endings` finds,
run with the real tool. Every test here is red on a defect."""

from __future__ import annotations

import pytest

from support.endings import (ALLOC, clear_run, cleared, done, git, granted, land, minted, pulled, purged, pushes_named,
                             started, unless_refused)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a clear deletes the floors with their purged lines, and "
                   "a clone that is behind is then told to push the purged Ledger back")
def test_a_clone_that_is_behind_a_purge_and_a_clear_is_told_no_push_that_repeats_a_number(world):
    """ADR-13.2: no `next:` of E-ALLOC-REGRESSION offers a push of a purged Ledger, and a reinstall grants above every
    counter that the witness records. A mint refused E-ALLOC-REGRESSION repeats no number either."""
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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a clear reads the clone's old view of the Default "
                   "branch, though its plan is to fetch it, and deletes the ledgers of a declared Registry")
def test_a_clear_from_a_clone_that_is_behind_deletes_no_declared_ledger(world):
    """ADR-13.2: the clear deletes the ledgers only once the Default branch, as the plan's fetch reads it, declares no
    Registry. Here Tessera was installed again, its horizon at the first clear."""
    remote, a = started(world)
    granted(world, a, "PLN-1")
    cleared(world, a)
    b = world.clone(remote, "b")
    land(world, a, "PLN", git(world, a, "rev-parse", "HEAD"))
    granted(world, a, "PLN-1")
    clear_run(world, b)
    assert ALLOC in world.remote_refs(remote)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the plan of a clear prints that a number stays "
                   "taken, and the clear drops the one mark that holds it, so the next mint grants it")
def test_a_number_that_a_clear_says_stays_taken_is_not_granted_again(world):
    """ADR-13.2: a clear deletes the clone's marks, and it frees no number. Here its plan prints `PLN-2 pending` and "the
    number stays taken", and the next mint gives PLN-2 to another document. The remote was rewound before the clear, and
    `a` alone saw the numbers that were lost. A mint refused E-ALLOC-REGRESSION keeps what the plan prints."""
    remote, a = started(world)
    granted(world, a, "PLN-1")
    behind = git(world, remote, "rev-parse", ALLOC)
    granted(world, a, "PLN-2")
    git(world, remote, "update-ref", ALLOC, behind)
    cleared(world, world.clone(remote, "b"))
    done(world.tessr(a, "system", "engine", "stop"), "engine stop")
    pulled(world, a)
    clear_run(world, a)
    land(world, a)
    again = unless_refused(("E-ALLOC-REGRESSION",), minted, world, a, 1)
    assert again in (None, ["PLN-3"]), "a number was granted again to this very clone"
