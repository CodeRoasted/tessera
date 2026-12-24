"""AC-11: what a clone judges a rewound Ledger by is the mark its commands moved, never what `git fetch` alone brought."""

from __future__ import annotations

from support.lazy import landed, stale_pair, view
from support.view import ok


def test_a_newer_head_that_only_git_fetched_is_no_mark_so_the_mint_grants_on_the_rewound_ledger(world):
    # refs: AC-11
    """The clone holds the four fetch lines, its mark at DEC-3. `git fetch` brings the head of DEC-4, the remote's
    Ledger is forced back, and `git fetch` brings the older head, with no command of Tessera's between the two: the
    mint grants DEC-4 on the older head. DEC-4 now names two documents: the criterion accepts it, and this holds it."""
    remote, minter, (clone,) = stale_pair(world, "A", pull=False)
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    ok(world.tessr(clone, "setup", "hooks"), "setup hooks")
    older = remote.ledger()
    assert landed(world, minter, "Four") == "DEC-4"
    newer = remote.ledger()
    world.git(clone, "fetch", "-q")
    assert view(world, clone) == newer, "the premise: git fetch brought the newer head"
    world.git(remote.path, "update-ref", "refs/tessera/alloc/dec", older)
    world.git(clone, "fetch", "-q")
    assert view(world, clone) == older, "the premise: git fetch brought the older head back"
    minted = world.tessr(clone, "mint", "dec", "Four again", "--json")
    assert minted.code == 0, minted.out + minted.err
    assert minted.json()["id"] == "DEC-4"
    assert world.git(remote.path, "rev-parse", "refs/tessera/alloc/dec~1") == older, "the grant stands on the older head"
