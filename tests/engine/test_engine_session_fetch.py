"""AC-draft-41622a-2 (ADR-22.2.5.1): the session's fetch lives until it has the ledgers, git fails, or the remote is
silent for too long, and no command waits for it.

The engine's clock is the test's, and so is the remote (`support.steered`): a fetch the contract gives up 20 to 21 s
after a byte is there at 19.8 s and gone at 21 s. An engine is killed, and a fetch's refs are moved, where a gate holds
them."""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

from support.firstquestion import (REPLY_SECONDS, VIEW, Door, as_found, cloned, fetched, ledger_refs,
                                   other_history, seeded, session_start, stopped, told_by_fetch, unseen)
from support.firstquestion import DOC as LEDGER
from support.steered import ENDED, FETCH, MOVE, STARTED, Steered, release, until
from support.world import alive, finished
from tessr.foundation import notes

FETCHED, BY_ANOTHER = "the ledgers are fetched", "already fetched by another command"
DRAFT = ("mint", "doc", "A second note", "--json")


@pytest.fixture(autouse=True)
def released(world):
    """Whatever a test held is let go before its world stops its engines, a red's as a green's."""
    yield
    release(world)


@pytest.fixture
def fresh(world):
    """A fresh clone of the fixture's remote, what it reaches it through, and its engine's clock."""
    return cloned(world, seeded(world))


def begun(world, clone, remote, steered, connection: int = 1) -> None:
    """The session's fetch started by the session's hook, and the remote asked."""
    assert session_start(world, clone) == notes.fetching_output("origin")
    remote.reached(connection)
    steered.settle()


def going(steered, ended: int = 0) -> None:
    assert len(steered.outcomes()) == ended, f"ended at {steered.now:g} s: {steered.outcomes()}"


def fetching_refs(world, clone) -> str:
    return world.git(clone, "for-each-ref", "--format=%(refname)", "refs/worktree/")


def whole(world, remote_path) -> dict[str, str]:
    """What one uninterrupted fetch leaves under `refs/tessera/`."""
    clone = world.clone(remote_path, "uninterrupted")
    done = world.tessr(clone, "system", "fetch")
    assert done.code == 0, done.err
    return ledger_refs(world, clone)


def command(world, clone, *argv) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=clone, env=world.env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)


def test_a_remote_that_still_sends_is_never_cut(world, fresh):
    """Some bytes every 15 s for 90 s, longer than any silence allowed, are one fetch."""
    clone, remote, steered = fresh
    remote.hold()
    begun(world, clone, remote, steered)
    for lines in range(1, 6):
        steered.at(15 * lines)
        remote.allow(lines)
    steered.at(90)
    going(steered)
    remote.serve(1)
    remote.serve()
    assert steered.ended(1) == [FETCHED]
    assert VIEW + "doc" in ledger_refs(world, clone) and remote.asked() == 1


def test_a_silent_remote_is_given_up_after_20_then_40_then_80_seconds(world, fresh):
    clone, remote, steered = fresh
    remote.hold()
    for connection, limit in enumerate((20, 40, 80, 80), start=1):
        began = steered.now
        begun(world, clone, remote, steered, connection)
        steered.at(began + limit - 0.2)
        going(steered, connection - 1)
        assert not remote.gone(connection), f"the fetch was cut before {limit} s of silence"
        steered.at(began + limit + 1)
        assert steered.ended(connection)[-1] == f"origin sent nothing for {limit} s"
        until(lambda: remote.gone(connection), "the end of every process of the silent fetch")
    assert remote.asked() == 4


def test_a_remote_that_stops_in_the_middle_is_given_up_20_seconds_after_its_last_byte(world, fresh):
    clone, remote, steered = fresh
    remote.hold()
    begun(world, clone, remote, steered)
    steered.at(15)
    remote.allow(3)
    steered.settle()
    steered.at(34.8)
    going(steered)
    steered.at(36)
    assert steered.ended(1) == ["origin sent nothing for 20 s"]
    until(lambda: remote.gone(1), "the end of every process of the silent fetch")


def test_a_busy_queue_ends_no_fetch(world, fresh):
    """Another command holds the serial queue 30 s, its own fetch held by the remote, which then fails it."""
    clone, remote, steered = fresh
    remote.hold(1)
    other = command(world, clone, "system", "fetch")
    try:
        remote.reached(1)
        begun(world, clone, remote, steered, connection=2)
        steered.at(30)
        going(steered)
        remote.fail(1)
        assert steered.ended(1) == [FETCHED]
    finally:
        remote.end()
        code, _, _ = finished(other, "tessr system fetch")
    assert code != 0, "the command that held the queue fetched the ledgers itself: the case proves nothing"
    assert VIEW + "doc" in ledger_refs(world, clone)


def test_no_command_waits_for_the_sessions_fetch(world, fresh):
    """While the remote holds it, a draft mint and `tessr system fetch` both end; it then finds the ledgers there."""
    clone, remote, steered = fresh
    world.git(clone, "switch", "-q", "-c", "notes")
    started = world.tessr(clone, "draft", "start")
    assert started.code == 0, started.out + started.err
    stopped(world, clone)
    unseen(world, clone)
    before = remote.asked()
    remote.hold(before + 1)
    begun(world, clone, remote, steered, before + 1)
    for argv in (DRAFT, ("system", "fetch")):
        run = command(world, clone, *argv)
        try:
            until(lambda: run.poll() is not None, f"the end of tessr {' '.join(argv)} beside the fetch", REPLY_SECONDS)
        except AssertionError:
            remote.end()
            finished(run, "a command that waited for the session's fetch")
            raise
        code, out, err = finished(run, f"tessr {' '.join(argv)}")
        assert code == 0, (out, err)
    going(steered)
    held = ledger_refs(world, clone)
    remote.serve(before + 1)
    assert steered.ended(1) == [BY_ANOTHER]
    assert ledger_refs(world, clone) == held


def test_an_engine_killed_during_the_transfer_or_before_the_move_leaves_nothing(world, fresh):
    clone, remote, steered = fresh
    bare = world.root / "remote.git"
    expected = whole(world, bare)
    second, other, clock = cloned(world, bare, "second")
    remote.hold(1)
    begun(world, clone, remote, steered)
    remote.allow(2)
    steered.kill()
    remote.fail(1)
    until(lambda: remote.gone(1), "the end of the killed engine's git")
    other.hold()
    begun(world, second, other, clock)
    clock.shut(MOVE)
    other.serve()
    clock.held(MOVE)
    clock.kill()
    clock.open(MOVE)
    for at in (clone, second):
        assert ledger_refs(world, at) == {}, at
    for at, reached, engine in ((clone, remote, steered), (second, other, clock)):
        begun(world, at, reached, engine, 2)
        assert engine.ended(1)[-1] == FETCHED
        assert ledger_refs(world, at) == expected
        assert fetching_refs(world, at) == ""


@pytest.mark.skipif(os.name == "nt", reason="on Windows the engine's Job object ends its git with it")
def test_a_git_that_outlives_its_engine_changes_nothing_of_the_next_fetch(world, fresh):
    """The remote's Ledger grants a number between the two fetches: what the first git brings is older."""
    clone, remote, steered = fresh
    bare = world.root / "remote.git"
    remote.hold(1)
    begun(world, clone, remote, steered)
    remote.listed(1)
    steered.kill()
    assert not remote.gone(1), "the git ended with its engine: the case proves nothing"
    minted = world.tessr(world.clone(bare, "minter"), "mint", "doc", "A second note")
    assert minted.code == 0, minted.err
    expected = whole(world, bare)
    remote.hold(2)
    begun(world, clone, remote, steered, 2)
    steered.shut(MOVE)
    remote.serve(2)
    steered.held(MOVE)
    remote.serve(1)
    until(lambda: remote.gone(1), "the end of the first engine's git")
    steered.open(MOVE)
    assert steered.ended(1) == [FETCHED]
    assert ledger_refs(world, clone) == expected


@pytest.mark.parametrize("together", [True, False], ids=["together", "one-after-the-other"])
def test_two_worktrees_of_one_clone_fetch_at_once(world, fresh, together):
    """Both transfers held until both have begun, then both moves of the view. One after the other, the second finds the
    refs its transaction expected absent already there: the view decides, never git's answer."""
    clone, remote, steered = fresh
    linked = world.root / "linked"
    world.git(clone, "worktree", "add", "-q", "--detach", str(linked))
    world.clones.append(linked)
    other = Steered(world, linked)
    remote.hold()
    begun(world, clone, remote, steered, 1)
    begun(world, linked, remote, other, 2)
    for engine in (steered, other):
        engine.shut(MOVE)
    remote.serve()
    for engine in (steered, other):
        engine.held(MOVE)
    steered.open(MOVE)
    if not together:
        assert steered.ended(1) == [FETCHED]
    other.open(MOVE)
    outcomes = sorted([*steered.ended(1), *other.ended(1)], reverse=True)
    assert outcomes[0] == FETCHED and outcomes[1] in (FETCHED, BY_ANOTHER), outcomes
    ledger = world.remote_refs(world.root / "remote.git")[LEDGER]
    for worktree in (clone, linked):
        assert ledger_refs(world, worktree)[VIEW + "doc"] == ledger


def test_an_engine_is_not_idle_while_it_fetches(world):
    clone, remote, steered = cloned(world, seeded(world), idle=5)
    remote.hold()
    begun(world, clone, remote, steered)
    pid = steered.pid()
    for lines in range(1, 8):
        steered.at(2 * lines)
        remote.allow(lines)
    steered.at(15)
    time.sleep(1.5)  # past the idle watch's own second, on the machine's clock
    assert alive(pid), "the engine stopped as idle during its fetch"
    remote.serve()
    assert steered.ended(1) == [FETCHED]
    assert VIEW + "doc" in ledger_refs(world, clone)
    steered.at(22)
    until(lambda: not alive(pid), "the idle engine's stop")


def test_a_replaced_ledger_is_the_logs_outcome_and_moves_no_mark(world, fresh):
    clone, _, steered = fresh
    bare = world.root / "remote.git"
    fetched(world, clone, steered)
    marks = (steered.runtime / "high-water.json").read_bytes()
    world.git(bare, "update-ref", LEDGER, other_history(world, bare))
    unseen(world, clone)
    told = told_by_fetch(world, clone)
    assert "error[E-ALLOC-REGRESSION]" in told, told
    assert session_start(world, clone) == notes.fetching_output("origin")
    assert steered.ended(1) == [as_found(told)]
    assert ledger_refs(world, clone)[VIEW + "doc"] == world.remote_refs(bare)[LEDGER]
    assert (steered.runtime / "high-water.json").read_bytes() == marks


def test_a_remote_with_no_ledger_is_asked_again_by_the_next_session(world, fresh):
    """On the same engine; a Ledger pushed in between is then in the clone."""
    clone, remote, steered = fresh
    bare = world.root / "remote.git"
    refs = world.remote_refs(bare)
    for ref in refs:
        world.git(bare, "update-ref", "-d", ref)
    begun(world, clone, remote, steered)
    assert steered.ended(1) == ["no ledger there"]
    pid = steered.pid()
    for ref, oid in refs.items():
        world.git(bare, "update-ref", ref, oid)
    begun(world, clone, remote, steered, 2)
    assert steered.ended(2)[-1] == FETCHED
    assert ledger_refs(world, clone)[VIEW + "doc"] == refs[LEDGER] and steered.pid() == pid


def test_a_failed_fetch_pauses_the_command_line_and_never_the_next_session(world, fresh):
    clone, remote, steered = fresh
    remote.fail()
    begun(world, clone, remote, steered)
    steered.ended(1)
    steered.at(30)
    world.tessr(clone, "check")
    assert remote.asked() == 1, "tessr check fetched within the pause"
    begun(world, clone, remote, steered, 2)
    steered.ended(2)
    assert remote.asked() == 2


def test_the_log_says_when_git_started_when_the_fetch_ended_and_how(world, fresh):
    clone, remote, steered = fresh
    bare = world.root / "remote.git"
    remote.hold(1)
    steered.shut(FETCH)
    assert session_start(world, clone) == notes.fetching_output("origin")
    steered.held(FETCH)
    steered.at(0.5)
    steered.open(FETCH)
    remote.reached(1)
    steered.settle()
    steered.at(2.5)
    remote.fail(1)
    assert steered.ended(1) == ["fatal: the remote refused"]
    refs = world.remote_refs(bare)
    for ref in refs:
        world.git(bare, "update-ref", "-d", ref)
    begun(world, clone, remote, steered, 2)
    assert steered.ended(2)[-1] == "no ledger there"
    for ref, oid in refs.items():
        world.git(bare, "update-ref", ref, oid)
    remote.hold(3)
    begun(world, clone, remote, steered, 3)
    began = steered.now
    steered.at(began + 7)
    remote.serve(3)
    assert steered.ended(3)[-1] == FETCHED
    text = steered.log()
    assert [found["seconds"] for found in STARTED.finditer(text)] == ["0.5", "0.0", "0.0"], text
    assert [found["seconds"] for found in ENDED.finditer(text)] == ["2.5", "0.0", "7.0"], text


def test_a_fetch_git_never_started_has_one_line_in_the_log(world, fresh):
    clone, _, steered = fresh
    steered.refuse()
    assert session_start(world, clone) == notes.fetching_output("origin")
    assert steered.ended(1)[0].startswith("E-GIT: "), steered.log()
    assert STARTED.findall(steered.log()) == []


def test_a_stop_ends_the_fetch_with_the_engine(world, fresh):
    clone, remote, steered = fresh
    remote.hold()
    begun(world, clone, remote, steered)
    remote.allow(2)
    pid = steered.pid()
    run = command(world, clone, "system", "engine", "stop")
    until(lambda: run.poll() is not None, "the stop of an engine that fetches", 14)
    code, _, err = finished(run, "tessr system engine stop")
    assert code == 0, err
    until(lambda: not alive(pid), "the stopped engine's end", 5)
    until(lambda: remote.gone(1), "the end of every process of the fetch", 5)


def test_the_admission_of_a_door_never_waits_for_its_fetch(world, fresh):
    """The door's first answer comes with the engine's clock at 0 s and the remote silent; its question is what waits."""
    clone, remote, steered = fresh
    remote.hold()
    door = Door(world, clone, steered)
    assert "result" in door.mcp.initialized
    remote.reached(1)
    door.waits(door.ask())
    assert remote.asked() == 1
