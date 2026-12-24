"""A partial clone, `git clone --filter=blob:none`, whose git brought a Ledger head that the remote's host has thrown away
since: its commit is here, its files are not, and nobody can send them (ADR-2.2, *A Ledger head that git holds is on record
too*). The clone's owner did nothing wrong, and goes on."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.held import Held, four, mint, number, three, withdraw
from support.installed import decision, land, ok
from support.stale import cloned

unread = pytest.mark.xfail(strict=True, raises=AssertionError, reason="a head whose files the remote no longer serves stops "
                           "every grant, E-GIT exit 2")


def partial(held: Held) -> Path:
    """A partial clone of the remote, whose git fetched the ledgers' commits and none of their files."""
    held.world.git(held.remote, "config", "uploadpack.allowFilter", "true")
    repo = cloned(held.world, held.remote, "partial", "--filter=blob:none")
    ok(held.world, repo, "setup", "hooks")
    held.world.git(repo, "fetch", "-q", "origin")
    return repo


def cleaned(held: Held) -> None:
    """The host throws away what no ref of the remote names."""
    held.world.git(held.remote, "gc", "-q", "--prune=now")


@pytest.mark.parametrize("cleans", [False, pytest.param(True, marks=unread)], ids=["still served", "thrown away"])
def test_a_ledger_set_back_stops_no_mint_of_a_partial_clone(world, cleans):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    held.b = partial(held)
    held.brought(four)
    held.set_to(held.base)
    held.fetched()
    if cleans:
        cleaned(held)
    assert number(mint(held)) == ("DEC-4" if cleans else "DEC-5"), "a head that does not read tells no number"


@pytest.mark.parametrize("cleans", [False, pytest.param(True, marks=unread)], ids=["still served", "thrown away"])
def test_a_registry_purged_and_declared_again_stops_no_mint_of_a_partial_clone(world, cleans):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True, notes=True)
    repo = partial(held)
    assert decision(world, held.a, "Four") == "DEC-4"
    held.fetched(repo=repo)
    owner = cloned(world, held.remote, "owner")
    world.git(owner, "rm", "-q", "docs/adr/DEC-*.md")
    withdraw(owner)
    land(world, owner, "adr is withdrawn")
    plan = ok(world, owner, "ledger", "purge", "adr", "--plan", "--json").json()
    ok(world, owner, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"])
    world.git(owner, "revert", "--no-edit", "HEAD")
    world.git(owner, "rm", "-q", "docs/adr/DEC-*.md")
    land(world, owner, "adr is declared again")
    ok(world, owner, "setup", "converge")
    if cleans:
        cleaned(held)
    held.fetched("--prune", repo=repo)
    world.git(repo, "merge", "-q", "--ff-only", "origin/main")
    assert number(mint(held, repo)) == "DEC-5", "the floor of the purge stands at DEC-4"
