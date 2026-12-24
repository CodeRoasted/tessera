"""A mint that pushes first counts from the greatest counter on record, as every other grant does (ADR-2.2, *A grant counts
from the greatest counter on record*): the clone never fetched the floor of a purge, nor the witness of a clear, that a
person has undone since by a push of the head this clone wrote: by hand, or by the line an older `tessr` printed."""
from __future__ import annotations

import re

import pytest

from support.failingwrites import WRITE, FailingWrites
from support.ledgerlanded import ADR, CONFIG, REGISTRIES, configured, land, mint, write_lf
from support.racing import raced
from support.view import ok


RECORD = {"a purge": "refs/tessera/floor/DOC", "a clear": "refs/tessera/cleared"}


def undone(world, end: str, first: tuple[str, ...] = ("One", "Two"), lost: tuple[str, ...] = ("Three",)):
    """The remote and clone `idle`, which was given `first`, DOC-1 and DOC-2, and has run nothing since. `other` was given
    `lost`, DOC-3, which never landed; the remote's Ledger went back to counter 2; `other` ended it by `end`, whose record
    holds 3, and pushed the head at counter 2 back."""
    counter = len(first) + len(lost)
    remote = world.seeded_remote(REGISTRIES)
    idle = world.clone(remote, "idle")
    ok(world.tessr(idle, "setup", "converge"), "converge")
    assert mint(world, idle, *first) == [f"DOC-{n + 1}" for n in range(len(first))]
    kept = world.git(remote, "rev-parse", ADR)
    other = world.clone(remote, "other")
    assert mint(world, other, *lost) == [f"DOC-{n + 1}" for n in range(len(first), counter)]
    for path in (other / "docs/adr").glob("*.md"):
        path.unlink()
    world.git(remote, "update-ref", ADR, kept)
    declared = (other / CONFIG).read_text("utf-8")
    if end == "a clear":
        for _ in range(2):
            plan = ok(world.tessr(other, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ok(world.tessr(other, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(other, "status", "--porcelain"):
                land(world, other, "Clear Tessera")
        assert world.git(remote, "cat-file", "-p", "refs/tessera/cleared:counters").startswith(f"DOC\t{counter}\t"), "the premise"
    else:
        table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
        land(world, other, "adr is removed", configured(other, table, ""))
        plan = ok(world.tessr(other, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ok(world.tessr(other, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
        assert world.git(remote, "cat-file", "-p", "refs/tessera/floor/DOC:counter") == str(counter), "the premise"
        land(world, other, "adr again", {CONFIG: declared})
    world.git(other, "push", "-q", "origin", f"{kept}:{ADR}")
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


def test_a_batch_keeps_each_number_above_the_record_and_gives_the_others_new_ones(world):
    # refs: AC-draft-32b49e-1
    """`idle` pushes first on the Ledger at counter 4, beside a floor at 6 that it never fetched: the batch is given 5, 6 and
    7, of which 7 alone stands."""
    remote, idle = undone(world, "a purge", ("One", "Two", "Three", "Four"), ("Five", "Six"))
    ran = raced(world, idle, remote, "mint", "adr", "A", "--also", "B", "--also", "C")
    assert ran.count("push") and "push" in str(ran.network[0]), f"the premise: this mint pushes first: {ran.network}"
    assert ok(ran.result, "the batch").out.splitlines() == [
        "DOC-8\tdocs/adr/008-a.md", "DOC-9\tdocs/adr/009-b.md", "DOC-7\tdocs/adr/007-c.md"], ran.result.out
    held = {path.name: path.read_text("utf-8").splitlines()[0] for path in (idle / "docs/adr").glob("*.md")
            if int(path.name[:3]) > 4}
    assert held == {"007-c.md": "# DOC-7 \u2014 C", "008-a.md": "# DOC-8 \u2014 A", "009-b.md": "# DOC-9 \u2014 B"}, held
    for number in (5, 6):
        released = world.tessr(idle, "resolve", f"DOC-{number}")
        assert released.code == 1 and "E-RESOLVE-RELEASED" in released.err, released.out + released.err
    assert mint(world, idle, "Next") == ["DOC-10"]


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


@pytest.mark.parametrize("act", ["mint", "validation"])
def test_no_number_is_released_while_the_mark_cannot_be_written(world, act):
    # refs: AC-draft-32b49e-1, AC-draft-fd2ea1-5
    """The read-back brings a floor that holds DOC-3, just given, and the mark cannot be written: no push follows that one,
    the release of DOC-3 included. Once there is room, a validation run again releases DOC-3 and gives DOC-4."""
    remote, _ = undone(world, "a purge")
    floor = world.git(remote, "rev-parse", RECORD["a purge"])
    world.git(remote, "update-ref", "-d", RECORD["a purge"])
    fresh = world.clone(remote, "fresh")
    argv = ("mint", "adr", "Four")
    if act == "validation":
        world.git(fresh, "switch", "-qc", "work")
        ok(world.tessr(fresh, "draft", "start"), "draft start")
        ok(world.tessr(fresh, "mint", "adr", "Drafted"), "a draft")
        world.commit_all(fresh, "a draft")
        argv = ("draft", "stop")
    ok(world.tessr(fresh, "system", "fetch"), "fetch")
    ok(world.tessr(fresh, "system", "engine", "stop"), "an engine that meets no fault")
    held, faults = world.git(remote, "rev-parse", ADR), FailingWrites(world)
    faults.arm(fresh, "ENOSPC", WRITE, name="high-water.json", after_push=True, race=(remote, RECORD["a purge"], floor))
    stopped = world.tessr(fresh, *argv, env=faults.env)
    assert faults.fired() and world.git(remote, "rev-parse", RECORD["a purge"]) == floor, "the premise: both met"
    faults.disarm()
    said = stopped.out + stopped.err
    assert stopped.code == 1 and "error[E-ALLOC-MARK]" in stopped.err and "DOC-3 landed, not yours: " in said, said
    commits = world.git(remote, "log", "--format=%s", f"{held}..{ADR}").splitlines()
    assert commits == ["Mint DOC-3"], f"pushed while the mark could not be written: {commits}"
    again = ok(world.tessr(fresh, *argv, env=faults.env), "once there is room").out
    assert "DOC-4" in again and "DOC-3" not in again, again
    assert not list((fresh / "docs/adr").glob("003-*")), "DOC-3 was given to another document"
    if act == "validation":
        assert "\n3\treleased\t" in world.ledger_file(remote, ADR, "entries")
