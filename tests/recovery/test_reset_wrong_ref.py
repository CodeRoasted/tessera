"""A Ledger ref that holds another Registry's Ledger, as one push that names the wrong ref leaves it (ADR-34.2.5): the
Registry whose ref it is stops alone in a clone that never saw its Ledger, its reset keeps its own numbers and names,
and takes nothing of the other's. The remote refuses a push that is no fast-forward, as a hosting service can."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.installed import configured, decision, installed, land, ok, with_names
from support.world import World

ALLOC = "refs/tessera/alloc/"
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
OWN = {"notes": ("NOTE-1",), "lexicon": ("WORD-1", "WORD-2")}
"""What each Registry granted before the wrong push, by its key."""
FOREIGN = re.compile(r"\bDEC-\d+")
both = pytest.mark.parametrize("key", list(OWN), ids=["a numbered registry", "the global registry"])


def mistaken(world: World, key: str, *, retired: bool = False, pushed: str = "adr") -> tuple[Path, Path, str]:
    """The clone that minted DEC-1 to DEC-5, NOTE-1 and two names, all landed, its remote, and the head
    that the remote's ref of `key` then holds: `adr`'s, or with `pushed` "main" a commit that is no Ledger commit, or
    with "nothing" its own. With `retired`, DEC-1 was retired before with the reason `obsolete`."""
    author, remote = installed(world)
    configured(author, NOTES)
    with_names(world, author, "Gate", "Lamp")
    for title in ("One", "Two", "Three", "Four", "Five"):
        decision(world, author, title)
    ok(world, author, "mint", "notes", "First")
    land(world, author, "Five decisions and a note")
    if retired:
        ok(world, author, "retire", "DEC-1", "--now", "--force", "--reason", "obsolete")
        assert ok(world, author, "resolve", "DEC-1", "--json").json()["reason"] == "obsolete", "the control"
    head = world.git(author, "rev-parse", "HEAD") if pushed == "main" else world.remote_refs(remote)[f"{ALLOC}adr"]
    world.git(author, "fetch", "-q", "origin", head)
    if pushed != "nothing":
        wrongly_pushed(world, author, key, head)
    world.git(remote, "config", "receive.denyNonFastForwards", "true")
    return author, remote, head


def wrongly_pushed(world: World, author: Path, key: str, head: str) -> None:
    """The remote's ref of `key` deleted, then `head` pushed to it, from the clone `author`, whose own view of that ref
    these pushes move too."""
    world.git(author, "push", "-q", "origin", f":{ALLOC}{key}")
    world.git(author, "push", "-q", "origin", f"{head}:{ALLOC}{key}")


def mint(world: World, repo: Path, key: str, title: str):
    return world.tessr(repo, "mint", key, title, "--json")


def stopped(result, key: str) -> None:
    """The refusal at `key`'s ref, its `next:` the reset's plan alone."""
    assert result.code == 1, result.out + result.err
    error = result.error()
    assert (error["code"], error["location"], error["next"]) == (
        "E-ALLOC-REGRESSION", f"{ALLOC}{key}", f"tessr ledger reset {key} --plan"), error


def reset(world: World, repo: Path, key: str) -> None:
    plan = ok(world, repo, "ledger", "reset", key, "--plan", "--json").json()
    ok(world, repo, "ledger", "reset", key, "--confirm", key, "--digest", plan["digest"])


@both
def test_the_clone_that_minted_is_refused_and_the_plan_named_keeps_what_the_registry_granted(world, key):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    author, remote, head = mistaken(world, key, pushed="nothing")
    own = world.remote_refs(remote)[f"{ALLOC}{key}"]
    wrongly_pushed(world, author, key, head)
    stopped(mint(world, author, key, "Later"), key)
    stopped(mint(world, author, "adr", "Later"), key)
    text = ok(world, author, "ledger", "reset", key, "--plan").out
    assert [line for line in text.splitlines() if line.startswith("parent ")] == [
        f"parent {head} not a ledger commit (remote head): no row: no ledger commit among its ancestors",
        f"parent {own} counter {len(OWN[key])} (last seen)"], text
    plan = ok(world, author, "ledger", "reset", key, "--plan", "--json").json()
    assert plan["kept"] == list(OWN[key]), text
    assert not FOREIGN.search(text), f"the plan lists a number of adr:\n{text}"
    assert plan["floor"] == len(OWN[key]), text


@pytest.mark.parametrize("pushed", ["adr", "main"], ids=["the Ledger of adr", "no Ledger, the control"])
@both
def test_the_reset_lands_without_force_and_every_registry_goes_on(world, key, pushed):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    author, remote, head = mistaken(world, key, pushed=pushed)
    reset(world, author, key)
    world.git(remote, "merge-base", "--is-ancestor", head, f"{ALLOC}{key}")
    if key == "lexicon":
        refused = mint(world, author, key, "Gate")
        assert refused.code == 1, f"Gate is bound to WORD-1 and is granted again: {refused.out}"
        assert mint(world, author, key, "Lantern").json()["number"] == 3
    else:
        assert mint(world, author, key, "Second").json()["id"] == "NOTE-2"
    assert mint(world, author, "adr", "Six").json()["id"] == "DEC-6"
    land(world, author, "What was minted after the reset")
    fresh = world.clone(remote, "fresh")
    for clone in (author, fresh):
        ok(world, clone, "check")
        plan = ok(world, clone, "ledger", "reset", key, "--plan", "--json").json()
        assert plan["empty"] is True, plan


def test_a_note_retired_after_the_reset_shows_no_reason_of_a_decision(world):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    author, remote, _ = mistaken(world, "notes", retired=True)
    reset(world, author, "notes")
    ok(world, author, "retire", "NOTE-1", "--now", "--force")
    fresh = world.clone(remote, "fresh")
    ok(world, fresh, "system", "fetch")
    for clone in (author, fresh):
        for command in (("brief", "NOTE-1"), ("resolve", "NOTE-1"), ("status",), ("check",)):
            for form in ((), ("--json",)):
                ran = world.tessr(clone, *command, *form)
                assert "obsolete" not in ran.out + ran.err, f"{command}: NOTE-1 shows the reason of DEC-1: {ran.out}"


@both
def test_a_fresh_clone_mints_in_every_other_registry_before_the_reset(world, key):
    # refs: AC-draft-63bdd2-2, AC-449, ADR-34.2.5
    _, remote, _ = mistaken(world, key)
    fresh = world.clone(remote, "fresh")
    minted = mint(world, fresh, "adr", "Six")
    assert minted.code == 0, minted.out + minted.err
    assert minted.json()["id"] == "DEC-6", minted.out
    stopped(mint(world, fresh, key, "Later"), key)
    for command in (("check",), ("status",), ("sync", "--plan")):
        ran = world.tessr(fresh, *command)
        assert "E-CONVERGE-PREFIX" not in ran.out + ran.err, f"{command} names the sound registry adr: {ran.err}"


@pytest.mark.parametrize("pushed", ["nothing", "adr"], ids=["a sound ref", "the wrong push"])
def test_an_include_that_names_a_ledger_commit_of_another_registry_is_refused(world, pushed):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    author, _, head = mistaken(world, "notes", pushed=pushed)
    refused = world.tessr(author, "ledger", "reset", "notes", "--plan", "--include", f"{head}~1", "--json")
    error = refused.error()
    error = error[0] if isinstance(error, list) else error
    assert (refused.code, error["code"]) == (1, "E-RESET-INCLUDE"), refused.out
    assert "--include" in error["message"], f"refused for the remote's head, not for the --include: {error}"
