"""The upkeep of a Scope's store takes nothing from the clone, whatever store its engine's environment names (ADR-33.2.3:
the clone's own object store is never written)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.scopes import scopes_fixture
from support.view import ok
from support.world import World, write_lf


def held(world: World, repo: Path) -> set[str]:
    return set(world.git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines())


@pytest.mark.parametrize("variable, names", [("GIT_OBJECT_DIRECTORY", ".git/objects"), ("GIT_COMMON_DIR", ".git"),
                                             (None, "")], ids=["the objects", "the common directory", "none"])
def test_the_fetch_of_a_scope_deletes_no_object_of_the_clone(world, variable, names):
    # refs: AC-426
    """The clone holds a commit that was never pushed, and the Scope's own history, by a remote of its own. The Scope's
    Ledger moves, so its store is gathered with `git gc --prune=now`."""
    fixture = scopes_fixture(world)
    repo = world.root / "own"
    world.git(world.root, "clone", "-q", str(fixture.priv_remote), str(repo))
    world.clones.append(repo)
    write_lf(repo / "docs/own.md", "# Never pushed\n")
    world.git(repo, "add", "docs/own.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "never pushed")
    ok(world.tessr(repo, "system", "fetch"), "the first fetch")
    store = repo / ".git/tessera/scopes/pub.git"
    ledgers = world.git(store, "for-each-ref", "refs/tessera/alloc")
    ok(world.tessr(fixture.pub, "mint", "adr", "Another"), "a mint in the Scope")
    world.git(repo, "fetch", "-q", str(fixture.pub_remote), "+refs/*:refs/pub/*")
    ok(world.tessr(repo, "system", "engine", "stop"), "stop")
    before = held(world, repo)
    env = {} if variable is None else {variable: str(repo / names)}
    world.tessr(repo, "system", "fetch", env=env)
    world.tessr(repo, "system", "engine", "stop", env=env)
    lost = before - held(world, repo)
    assert lost == set(), f"{len(lost)} of {len(before)} objects of the clone are gone"
    assert not (repo / ".git/shallow").exists(), "the clone was made shallow"
    if variable is None:
        assert world.git(store, "for-each-ref", "refs/tessera/alloc") != ledgers, "the Scope's Ledger never moved"
