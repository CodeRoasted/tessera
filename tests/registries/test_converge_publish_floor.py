"""Whether a floor that a purge wrote in Local mode still holds once the ledgers are published: a trace that the model
`models/number-endings` finds, run with the real tool."""

from __future__ import annotations

from support.endings import done, land, minted, purged


def test_a_number_purged_in_local_mode_is_not_granted_again_once_a_remote_is_declared(world):
    """ADR-13.4: a purged Registry's numbers are never granted again, unless the horizon moves past the purge."""
    a = world.repo("a")
    land(world, a, remote="")
    done(world.tessr(a, "setup", "converge"), "converge")
    granted = minted(world, a, 1)
    land(world, a, None, remote="")
    purged(world, a)
    world.git(a, "remote", "add", "origin", str(world.bare()))
    land(world, a)
    world.git(a, "remote", "set-head", "origin", "main")
    done(world.tessr(a, "setup", "converge"), "publish")
    assert minted(world, a, 1) != granted
