"""Whether a number is granted again after a clear and a reinstall: traces that the model `models/number-endings` finds,
run with the real tool. Every test here is red on a defect."""

from __future__ import annotations

import pytest

from support.endings import ALLOC, clear_run, cleared, done, git, granted, land, minted, pulled, purged, pushes_named, started


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a clear deletes the floors with their purged lines, and "
                   "a clone that is behind is then told to push the purged Ledger back")
def test_a_clone_that_is_behind_a_purge_and_a_clear_is_told_no_push_that_repeats_a_number(world):
    """ADR-13.2: no `next:` of E-ALLOC-REGRESSION offers a push of a purged Ledger, and a reinstall grants above every
    counter that the witness records."""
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
    assert minted(world, b, 1) == ["PLN-3"]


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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the clone's part of a clear drops a High-water mark that "
                   "no floor and no witness covers")
def test_a_clear_keeps_a_mark_that_its_witness_does_not_cover(world):
    """ADR-13.2: a mark above every record of the Ledger's end is kept, since nothing else holds its numbers. The remote
    was rewound before the clear, and `a` alone saw the numbers that were lost."""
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
    assert minted(world, a, 1) != ["PLN-2"], "PLN-2 was granted to this very clone"
