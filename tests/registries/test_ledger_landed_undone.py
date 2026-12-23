"""A mint that pushes first counts from the greatest counter on record, as every other grant does (ADR-2.2, *A grant counts
from the greatest counter on record*): the clone never fetched the floor of a purge, nor the witness of a clear, that a
person has undone since by the lines `tessr` printed, and the remote's Ledger is again the head this clone wrote."""
from __future__ import annotations

import re
import shlex

import pytest

from registries.test_ledger_landed import ADR, CONFIG, REGISTRIES, configured, land, mint, write_lf
from support.racing import raced
from support.view import ok


RECORD = {"a purge": "refs/tessera/floor/DOC", "a clear": "refs/tessera/cleared"}


def undone(world, end: str):
    """The remote and clone `idle`, which was given DOC-1 and DOC-2 and has run nothing since. `other` was given DOC-3, which
    never landed; the remote's Ledger went back to counter 2; `other` ended it by `end`, whose record holds 3, and undid
    that by the lines printed."""
    remote = world.seeded_remote(REGISTRIES)
    idle = world.clone(remote, "idle")
    ok(world.tessr(idle, "setup", "converge"), "converge")
    assert mint(world, idle, "One", "Two") == ["DOC-1", "DOC-2"]
    kept = world.git(remote, "rev-parse", ADR)
    other = world.clone(remote, "other")
    assert mint(world, other, "Three") == ["DOC-3"]
    (other / "docs/adr/003-three.md").unlink()
    world.git(remote, "update-ref", ADR, kept)
    declared = (other / CONFIG).read_text("utf-8")
    if end == "a clear":
        for _ in range(2):
            plan = ok(world.tessr(other, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ran = ok(world.tessr(other, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(other, "status", "--porcelain"):
                land(world, other, "Clear Tessera")
        assert world.git(remote, "cat-file", "-p", "refs/tessera/cleared:counters").startswith("DOC\t3\t"), "the premise"
        push = re.findall(r"^if this clear was a mistake: (git push origin .*?) && ", ran.out, re.M)
    else:
        table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
        land(world, other, "adr is removed", configured(other, table, ""))
        plan = ok(world.tessr(other, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ran = ok(world.tessr(other, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
        assert world.git(remote, "cat-file", "-p", "refs/tessera/floor/DOC:counter") == "3", "the premise"
        land(world, other, "adr again", {CONFIG: declared})
        undo = re.findall(r"^if this purge was a mistake: .*then tessr (ledger reset .*)$", ran.out, re.M)
        planned = ok(world.tessr(other, *shlex.split(undo[0])), "the reset's plan")
        push = re.findall(r"^next: restore it with: (git push origin .*)$", planned.out, re.M)
    assert len(push) == 1, ran.out
    world.git(other, *shlex.split(push[0])[1:])
    if end == "a clear":
        land(world, other, "Tessera again", {CONFIG: declared})
    assert world.git(remote, "rev-parse", ADR) == kept, "the premise: the Ledger is back at the head `idle` wrote"
    return remote, idle


@pytest.mark.parametrize("end", ["a purge", "a clear"])
def test_a_mint_that_pushes_first_counts_from_what_a_purge_or_a_clear_recorded(world, end):
    # refs: AC-draft-32b49e-1
    remote, idle = undone(world, end)
    ran = raced(world, idle, remote, "mint", "adr", "Four", "--json")
    assert ran.count("push") and "push" in str(ran.network[0]), f"the premise: this mint pushes first: {ran.network}"
    given = ok(ran.result, "the mint").json()["id"]
    held = sorted(path.name for path in (idle / "docs/adr").glob("*.md"))
    assert (given, held) == ("DOC-4", ["001-one.md", "002-two.md", "004-four.md"]), "DOC-3 was given to another document"
    released = world.tessr(idle, "resolve", "DOC-3")
    assert released.code == 1 and "E-RESOLVE-RELEASED" in released.err, released.out + released.err
    assert mint(world, idle, "Five") == ["DOC-5"]


@pytest.mark.parametrize("act", ["mint", "adoption", "validation"])
@pytest.mark.parametrize("end", ["a purge", "a clear"])
def test_an_act_that_fetched_before_what_a_purge_or_a_clear_recorded_counts_from_it(world, end, act):
    # refs: AC-draft-32b49e-1
    """The record reaches the remote between the fetch and the push, the Ledger being at the same head then and before:
    what a purge or a clear, made and undone in that window, leaves."""
    remote, _ = undone(world, end)
    record = world.git(remote, "rev-parse", RECORD[end])
    world.git(remote, "update-ref", "-d", RECORD[end])
    fresh, other = world.clone(remote, "fresh"), world.clone(remote, "last")
    argv = ("mint", "adr", "Four")
    if act == "adoption":
        write_lf(fresh / "docs/adr/loose.md", "# Loose\n")
        argv = ("adopt", "docs/adr/loose.md")
    elif act == "validation":
        world.git(fresh, "switch", "-qc", "work")
        ok(world.tessr(fresh, "draft", "start"), "draft start")
        ok(world.tessr(fresh, "mint", "adr", "Drafted"), "a draft")
        world.commit_all(fresh, "a draft")
        planned = ok(world.tessr(fresh, "draft", "stop", "--plan"), "the plan")
        argv = ("draft", "stop", "--digest", re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1])
    ran = raced(world, fresh, remote, *argv, at="push", steps=[["update-ref", RECORD[end], record]])
    commands = [one[0] for one in ran.network]
    assert ran.acted and "fetch" in commands[:commands.index("push")], f"the premise: it fetched, then pushed: {commands}"
    said = ok(ran.result, act).out
    assert "DOC-4" in said and "DOC-3" not in said, said
    assert not list((fresh / "docs/adr").glob("003-*")), "DOC-3 was given to another document"
    for clone in (fresh, other):
        ok(world.tessr(clone, "system", "fetch"), "fetch")
        third = world.tessr(clone, "resolve", "DOC-3")
        assert third.code == 1 and "E-RESOLVE-RELEASED" in third.err, third.out + third.err
