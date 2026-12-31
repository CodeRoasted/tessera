"""A read that needs a name's number, in a clone whose `git pull` left the Ledger of the Global registry behind: it fetches,
then answers from the Ledger. A clone that holds the Ledger pays nothing."""

from __future__ import annotations

import pytest

from support import countednames as names
from support.mcp import Mcp
from support.unfetched import Traced, cut_off, ok
from support.world import one_start
from tessr.doors.client import Client
from tessr.foundation.wire import DOOR_HEADER, HINT_DOOR

READS = {**{read: argv for read, (argv, _) in names.SHELL.items()}, "status": names.STATUS}
FORMS = [(*argv, *form) for argv in READS.values() for form in ((), ("--json",))] + [("brief", "REC-1", "--json")]


@pytest.mark.parametrize("argv", FORMS, ids=" ".join)
def test_a_read_in_a_shell_fetches_once_and_answers_from_the_ledger(world, argv):
    # refs: AC-660, ADR-22.2.5, ADR-23.2.6
    me = names.clone_of(world, "pulled")
    traced = Traced(world)
    with traced.count() as fetched:
        answer = ok(world.tessr(me, *argv))
    assert fetched == [1] and names.holds_the_ledger(world, me), answer
    listed = {"WORD-1"} if argv[0] == "status" else set()
    printed = argv[-1] == "--json" or argv != ("brief", "Keel")
    assert names.numbers(answer.out) == listed | ({"WORD-2"} if printed else set()), answer.out
    assert names.notices(answer) == [], answer
    if argv[-1] == "--json":
        assert "missing" not in answer.json(), answer.out


@pytest.mark.parametrize("read", names.DOOR)
def test_a_read_through_the_door_fetches_once_and_answers_as_with_the_ledger(world, read):
    # refs: AC-660, ADR-22.2.5
    """The second answer, given once the clone holds the Ledger, is the control."""
    me = names.clone_of(world, "pulled")
    traced = Traced(world)
    tool, arguments, _ = names.DOOR[read]
    with traced.count() as fetched:
        door = Mcp(world, me)
        first, second = (door.tool(tool, arguments)["content"][0]["text"] for _ in range(2))
        assert door.close() == 0
    assert fetched == [1] and names.holds_the_ledger(world, me), first
    assert first == second and "E-CHECK-LEDGER" not in first and '"missing"' not in first, first
    assert "WORD-2" in first, first


def test_the_door_s_kinds_fetches_once_and_gives_the_ledger_s_counter(world):
    # refs: AC-660, ADR-22.2.5
    me = names.clone_of(world, "pulled")
    traced = Traced(world)
    with traced.count() as fetched:
        door = Mcp(world, me)
        kinds = door.data("kinds", {})
        assert door.close() == 0
    rows = {row["registry"]: (row["counter"], row["highest"]) for row in kinds["registries"]}
    assert (fetched, rows) == ([1], {"adr": (1, "REC-1"), "words": (2, "WORD-2")}) and "missing" not in kinds, kinds


def test_a_clone_with_no_ref_of_the_default_branch_fetches_too(world):
    # refs: AC-660, ADR-23.2.6
    me = names.clone_of(world, "pulled")
    world.git(me, "symbolic-ref", "-d", "refs/remotes/origin/HEAD")
    world.git(me, "update-ref", "-d", "refs/remotes/origin/main")
    assert world.git(me, "for-each-ref", "refs/remotes/") == "", "the premise"
    answer = ok(world.tessr(me, "brief", "Keel", "--json"))
    assert answer.json()["node"]["address"] == "WORD-2" and "missing" not in answer.json(), answer.out
    assert names.holds_the_ledger(world, me)


def test_the_session_s_start_queues_the_fetch_of_the_names_ledger_alone_missing(world, monkeypatch):
    # refs: ADR-22.2.5, UGD-6.8
    world.sandbox_this_process(monkeypatch)
    me = names.clone_of(world, "pulled")
    ok(world.tessr(me, "resolve", "REC-1"))
    _, session = Client(me, {DOOR_HEADER: HINT_DOOR}).request("POST", "/v1/session", {})
    assert (session["fetch"], session.get("remote")) == ("queued", "origin"), session


# -- the cost ------------------------------------------------------------------------------------------------------------

COST = {**READS, "whole-status": ("status",), "check": ("check",), "hint": ("system", "hint", names.TEXT)}


def started_by(world, traced: Traced, me, argv: tuple[str, ...]) -> list[str]:
    before = len(traced.starts())
    ok(world.tessr(me, *argv))
    ok(world.tessr(me, "system", "engine", "stop"))
    return [" ".join(start[1:]) for start in traced.starts()[before:]]


@pytest.mark.parametrize("argv", COST.values(), ids=COST)
def test_with_the_ledger_a_name_that_moved_costs_no_git_process(world, argv, monkeypatch):
    # refs: AC-660, ADR-23.2.6
    """Counted at a new engine, over the records that a first run left. Each command starts one engine (`one_start`): a
    second one, started where the first is slow, takes the lock once that one is stopped, runs its first git in the
    count of the other clone, and serves the next command of its own with one git fewer. Each clone's index holds the times
    of its own files: a copy has others than its template, so git takes each file for one that may differ and the engine
    hashes it, one git more, but on Windows those copied within the second that wrote them."""
    world.env.update(one_start(world.root / "one-start"))
    clones = {}
    for state in ("reordered", "never-moved"):
        with monkeypatch.context() as patch:
            patch.setattr(world, "root", world.root / state)
            world.root.mkdir()
            clones[state] = me = names.clone_of(world, state)
        ok(world.tessr(me, "system", "fetch"))
        cut_off(world, me)
        world.git(me, "update-index", "-q", "--refresh")
        assert world.git(me, "diff-files", "--name-only") == "", "the premise: git finds each file as its index has it"
        ok(world.tessr(me, *argv))
        ok(world.tessr(me, "system", "engine", "stop"))
    traced = Traced(world)
    started = {state: started_by(world, traced, me, argv) for state, me in clones.items()}
    assert len(started["reordered"]) == len(started["never-moved"]) > 0, started
