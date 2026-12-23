"""AC-draft-41622a-1 (ADR-22.2.5.1): through the MCP door, a question in a clone that cannot read its ledgers is
answered within 20 s of waiting, or says what happened to the fetch and what to do from there.

Every wait is one of the engine's steered clock, and every slow remote one the test holds (`support.steered`): `at(t)` is
the engine at `t` seconds. A question the contract refuses after 20 s is absent at 19.8 s and there at 20.2 s."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys

import pytest

from support.firstquestion import (ADMITTED, BESIDE, CHECK_NETWORK, DOC, FORKED, GOING_ON, LOG, LOGS, NOTES, READS,
                                   RUNNING, VIEW, Door, as_found, cloned, failed, fetched, first_asked, git_that_fails, in_shell,
                                   ledger_refs, mirrored, moved_away, other_history, refusal, seeded, stopped,
                                   told_by_fetch, unseen)
from support.mcp import Mcp
from support.steered import FETCH, release, until
from support.world import finished

READ_ONLY = ("The door is read-only: it never writes; in a clone that cannot read its ledgers, a question waits, 20 s at "
             "most, while the engine fetches them from the clone's own remote. ")


@pytest.fixture(autouse=True)
def released(world):
    """Whatever a test held is let go before its world stops its engines, a red's as a green's."""
    yield
    release(world)


@pytest.fixture
def fresh(world):
    """A fresh clone of the fixture's remote, what it reaches it through, and its engine's clock."""
    return cloned(world, seeded(world))


def marks(clone) -> dict:
    return json.loads((clone / ".git/tessera/high-water.json").read_text("utf-8"))


def test_a_question_waits_for_a_first_byte_that_comes_after_12_seconds(world, fresh):
    """And the door's instructions say how long a question waits (ADR-12.2)."""
    clone, remote, steered = fresh
    remote.hold()
    door, first = first_asked(world, clone, remote, steered)
    steered.at(12)
    door.waits(first)
    remote.serve()
    door.served(first)
    assert remote.asked() == 1
    assert READ_ONLY in door.mcp.initialized["result"]["instructions"]


def test_a_slow_remote_is_refused_at_20_seconds_then_answered_by_the_same_fetch(world, fresh):
    """Some bytes every 5 s, the last ones after 50 s: each question waits 20 s for the one fetch, which goes on."""
    clone, remote, steered = fresh
    remote.hold()
    door, asked = first_asked(world, clone, remote, steered)
    for lines, second in enumerate((5, 10, 15), start=1):
        steered.at(second)
        remote.allow(lines)
    steered.at(19.8)
    door.waits(asked)
    steered.at(20.2)
    assert door.refused(asked) == refusal("a fetch running for 20 s, still receiving", GOING_ON)
    asked = door.ask()
    for lines, second in enumerate((25, 30, 35, 40), start=4):
        steered.at(second)
        remote.allow(lines)
    door.waits(asked)
    steered.at(40.4)
    assert door.refused(asked) == refusal("a fetch running for 40 s, still receiving", GOING_ON)
    asked = door.ask()
    steered.at(45)
    remote.allow(8)
    steered.at(50)
    door.waits(asked)
    remote.serve(1)
    remote.serve()
    door.served(asked)
    assert remote.asked() == 1


def test_a_first_byte_after_30_seconds_is_fetched_at_the_second_attempt(world, fresh):
    """The first fetch ends in silence at 20.5 s, and the second may stay silent 40 s. Until its first byte a question is
    refused at once; from then on a question waits for it."""
    clone, remote, steered = fresh
    remote.hold()
    door, first = first_asked(world, clone, remote, steered)
    steered.at(20.2)
    assert door.refused(first) == refusal("a fetch running for 20 s, with no answer from origin yet", "ask again")
    steered.at(20.8)
    steered.ended(1)
    door.refused()
    remote.reached(2)
    steered.at(45)
    silent = refusal(f"a fetch that failed: origin sent nothing for 20 s{RUNNING}", CHECK_NETWORK)
    assert door.refused() == silent
    steered.at(50.8)
    remote.allow(1, connection=2)
    steered.settle()
    asked = door.ask()
    door.waits(asked)
    remote.serve(2)
    door.served(asked)
    assert steered.now < 60 and remote.asked() == 2


def test_a_machine_where_each_git_takes_half_a_second_to_start_answers_the_first_question(world, fresh):
    clone, _, steered = fresh
    steered.slow(0.5)
    door = Door(world, clone, steered)
    door.served()


def test_a_git_that_has_not_started_is_said_so_and_its_fetch_goes_on(world, fresh):
    clone, remote, steered = fresh
    steered.shut(FETCH)
    door = Door(world, clone, steered)
    steered.held(FETCH)
    asked = door.ask()
    steered.at(19.8)
    door.waits(asked)
    steered.at(20.2)
    assert door.refused(asked) == refusal("a fetch asked for 20 s ago that git has not started", GOING_ON)
    asked = door.ask()
    steered.at(30)
    door.waits(asked)
    steered.open(FETCH)
    door.served(asked)
    assert remote.asked() == 1


def test_a_remote_that_fails_at_once_makes_no_question_wait_and_is_asked_again_by_each(world, fresh):
    """The engine's clock never moves: no question waits. The remote restored, the question after the one that started
    the fetch is answered, by the same door and the same engine."""
    clone, remote, steered = fresh
    url = world.git(clone, "remote", "get-url", "origin")
    line = moved_away(world, clone)
    steered.shut(FETCH)
    door = Door(world, clone, steered)
    pid = steered.pid()
    steered.held(FETCH)
    first = door.ask()
    door.waits(first)
    steered.open(FETCH)
    assert door.refused(first) == failed(line)
    steered.ended(1)
    assert remote.asked() == 1, "the first question asked the remote again"
    assert door.refused_at_once() == failed(line, more=RUNNING)
    assert remote.asked() == 2
    world.git(clone, "remote", "set-url", "origin", url)
    assert door.refused_at_once() == failed(line, more=RUNNING)
    door.served()
    assert steered.now == 0 and door.mcp.proc.poll() is None and steered.pid() == pid


def test_an_offline_user_waits_20_seconds_in_all_however_many_questions_are_asked(world, fresh):
    """31 questions, one every 4 s, to a remote that takes the connection and sends nothing: the first waits its 20 s, and
    the second what is left of the same fetch."""
    clone, remote, steered = fresh
    remote.hold()
    door, first = first_asked(world, clone, remote, steered)
    steered.at(19.8)
    door.waits(first)
    steered.at(20.2)
    assert door.refused(first) == refusal("a fetch running for 20 s, with no answer from origin yet", "ask again")
    second = door.ask()
    steered.at(20.8)
    said = []
    for number in range(2, 32):
        began = steered.now
        text = door.refused(second if number == 2 else None)  # the clock stands still until it is answered
        told = [seconds for seconds in (20, 40) if text.replace(RUNNING, "") == refusal(
            f"a fetch that failed: origin sent nothing for {seconds} s", CHECK_NETWORK)]
        assert told, text
        said += told
        steered.moved(began + 4)
    assert said == sorted(said) and set(said) == {20, 40}, said


def test_an_offline_user_who_asks_later_waits_for_the_end_of_that_fetch_alone(world, fresh):
    """The first question is sent 5 s after git started: the fetch's silence ends first, and gives the words."""
    clone, remote, steered = fresh
    remote.hold()
    steered.shut(FETCH)
    door = Door(world, clone, steered)
    steered.held(FETCH)
    steered.at(0.5)
    steered.open(FETCH)
    remote.reached(1)
    steered.settle()
    steered.at(5.5)
    asked = door.ask()
    steered.at(20.3)
    door.waits(asked)
    steered.at(21.5)
    assert door.refused(asked) == refusal("a fetch that failed: origin sent nothing for 20 s", CHECK_NETWORK)
    steered.settle()
    assert remote.asked() == 1, "the question whose fetch ended under it started another"


def test_a_remote_back_after_a_long_outage_is_read_by_the_fetch_that_follows_the_held_one(world, fresh):
    """The remote sends nothing until questions have started a fourth fetch, then serves each new connection and never
    that one, which keeps its 80 s: ended by a question, it would never let a slow remote answer."""
    clone, remote, steered = fresh
    remote.hold()
    door, first = first_asked(world, clone, remote, steered)
    steered.at(20.2)
    door.refused(first)
    for connection, limit in enumerate((20, 40, 80), start=1):
        steered.at(steered.now + limit + 1)
        assert steered.ended(connection)[-1] == f"origin sent nothing for {limit} s"
        door.refused()
        remote.reached(connection + 1)
        steered.settle()
    began = steered.now
    remote.hold(4)
    remote.serve()
    steered.at(began + 79.8)
    assert len(steered.outcomes()) == 3 and not remote.gone(4), "the fourth fetch was ended before its 80 s"
    steered.at(began + 81)
    assert steered.ended(4)[-1] == "origin sent nothing for 80 s"
    door.refused_at_once()
    assert remote.asked() == 5
    door.served()


def test_a_remote_with_no_ledger_names_both_cases_and_its_command_works(world, fresh):
    clone, remote, steered = fresh
    url = world.git(clone, "remote", "get-url", "origin")
    mirror = mirrored(world, world.root / "remote.git")
    world.git(clone, "remote", "set-url", "origin", str(mirror))
    door, first = first_asked(world, clone, remote, steered)
    said = [door.refused(first)]
    assert said[0] == refusal("a fetch that found no ledger on origin", FORKED)
    steered.ended(1)
    command = FORKED.split("another remote: ")[1].split("; then ask again")[0]
    ran = in_shell(world, clone, command.replace("<the URL of the repository you forked>", shlex.quote(url)))
    assert ran.returncode == 0, ran.stderr
    said.append(door.refused_at_once())
    assert said[1].replace(RUNNING, "") == said[0]
    door.served()
    assert world.git(clone, "remote", "get-url", "fork") == str(mirror)
    assert not [text for text in said if "converge" in text or "--new-ledger" in text]


def test_a_remote_the_clone_does_not_have_is_refused_at_the_doors_start(world):
    clone, remote, steered = cloned(world, seeded(world, remote="upstream"))
    told = json.dumps(Mcp(world, clone).initialized["error"])
    assert "E-CONFIG-SOURCE" in told and "git remote rename origin upstream" in told, told
    assert in_shell(world, clone, "git remote rename origin upstream").returncode == 0
    stopped(world, clone)
    Door(world, clone, steered).served()


def replaced(world, bare):
    world.git(bare, "update-ref", DOC, other_history(world, bare))


def deleted(world, bare):
    world.git(bare, "update-ref", "-d", DOC)


def saw(world, bare, clone, steered, change) -> tuple[str, dict]:
    """The clone that fetched its ledgers, once `change` was made on the remote and its view deleted: what `tessr system
    fetch` says of it, and its marks."""
    fetched(world, clone, steered)
    change(world, bare)
    unseen(world, clone)
    return told_by_fetch(world, clone), marks(clone)


def test_a_replaced_ledger_is_refused_as_the_command_refuses_it_and_read_again_once_repaired(world, fresh):
    clone, remote, steered = fresh
    bare = world.root / "remote.git"
    first = world.git(bare, "rev-parse", DOC)
    told, seen = saw(world, bare, clone, steered, replaced)
    assert "error[E-ALLOC-REGRESSION]" in told, told
    door = Door(world, clone, steered)
    assert door.refused() == told
    steered.ended(1)
    assert door.refused_at_once() == told, "the next question, refused at once, says something else"
    assert ledger_refs(world, clone)[VIEW + "doc"] == world.git(bare, "rev-parse", DOC) != first
    assert marks(clone) == seen
    assert door.mcp.close() == 0
    stopped(world, clone)

    url = world.git(clone, "remote", "get-url", "origin")
    line = moved_away(world, clone)
    door, asked = first_asked(world, clone, remote, steered)
    assert door.refused(asked) == (
        f"tessr: error[E-ALLOC-REGRESSION]: {DOC}: this clone's view of the ledger lost grants this clone saw; expected "
        f"{first[:12]} or a descendant, found a fetch that failed: {line}.\n"
        "  next: to see what fails: git ls-remote origin; once it answers, ask again")
    world.git(bare, "update-ref", DOC, first)
    world.git(clone, "remote", "set-url", "origin", url)
    door.refused_at_once()
    door.served()


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside-another"])
def test_a_ledger_this_clone_saw_and_the_remote_deleted_is_never_called_a_copy(world, beside):
    bare = seeded(world, BESIDE, {**NOTES, **LOGS}) if beside else seeded(world)
    clone, remote, steered = cloned(world, bare)
    told, _ = saw(world, bare, clone, steered, deleted)
    assert "error[E-ALLOC-REGRESSION]" in told and "git push" in told, told
    door = Door(world, clone, steered)
    text = door.refused()
    assert text == told
    assert "found no ledger" not in text and "git remote rename" not in text
    steered.ended(1)
    if beside:
        wrong, other = door.answer(door.ask("brief", {"address": "LOG-1"}))
        assert not wrong and json.loads(other)["node"]["address"] == "LOG-1", other
        until(lambda: world.remote_refs(bare).get(LOG), "the other Ledger")
    push = told[told.index("git push"):].splitlines()[0]
    ran = in_shell(world, clone, push)
    assert ran.returncode == 0, f"{push}: {ran.stderr}"
    door.refused_at_once()
    door.served()


def test_a_ledger_set_back_to_its_parent_is_read_as_before(world, fresh):
    clone, _, steered = fresh
    bare = world.root / "remote.git"
    minted = world.tessr(clone, "mint", "doc", "A second note")
    assert minted.code == 0, minted.err
    fetched(world, clone, steered)
    before = Door(world, clone, steered)
    known = before.served()
    assert before.mcp.close() == 0
    stopped(world, clone)
    world.git(bare, "update-ref", DOC, world.git(bare, "rev-parse", f"{DOC}^"))
    unseen(world, clone)
    assert Door(world, clone, steered).served() == known


def test_no_refusal_and_no_log_shows_a_credential(world, fresh):
    clone, _, steered = fresh
    git_that_fails(world, "fatal: unable to access 'https://ada:s3cret@example.invalid/r': Could not resolve host")
    door = Door(world, clone, steered)
    line = "fatal: unable to access 'https://example.invalid/r': Could not resolve host"
    assert door.refused().replace(RUNNING, "") == failed(line)
    hinted = door.answer(door.ask("hint", {"text": "see DOC-1"}))[1]
    assert line in json.loads(hinted)["found"]
    steered.ended(2)
    assert "s3cret" not in hinted + steered.log() and "ada:" not in hinted + steered.log()


def test_without_the_ledgers_no_tool_answers_but_kinds(world, fresh):
    """Every tool is refused in the question's words while a second fetch is held; `kinds` answers while the first is,
    its counts unknown rather than nought."""
    clone, remote, steered = fresh
    line = moved_away(world, clone)
    steered.shut(FETCH)
    door = Door(world, clone, steered)
    steered.held(FETCH)
    wrong, text = door.answer(door.ask("kinds", {}))
    assert not wrong and [(kind["registry"], kind["counts"]) for kind in json.loads(text)["registries"]] == [
        ("doc", None)], text
    steered.open(FETCH)
    steered.ended(1)
    steered.shut(FETCH)
    question = door.refused()
    assert question == failed(line, more=RUNNING)
    steered.held(FETCH)
    said = {tool: door.answer(door.ask(tool, arguments)) for tool, arguments in READS}
    assert {tool: (wrong, text.rstrip("\n")) for tool, (wrong, text) in said.items()} == {
        tool: (True, question) for tool, _ in READS}


def hint(door, ident=None) -> dict:
    wrong, text = door.answer(door.ask("hint", {"text": "see DOC-1"}) if ident is None else ident)
    assert not wrong, text
    return json.loads(text)


def test_a_hint_waits_as_a_question_does_and_says_what_a_refusal_says(world, fresh):
    clone, remote, steered = fresh
    remote.hold()
    steered.shut(FETCH)
    door = Door(world, clone, steered)
    steered.held(FETCH)
    waiting = door.ask("hint", {"text": "see DOC-1"})
    steered.at(0.5)
    steered.open(FETCH)
    remote.reached(1)
    steered.at(19.8)
    door.waits(waiting)
    steered.at(20.2)
    found = hint(door, waiting)
    assert (found["partial_reason"], found["items"]) == ("unfetched", []), found
    assert refusal(found["found"], found["next"]) == refusal(
        "a fetch running for 20 s, with no answer from origin yet", "ask again")
    waiting = door.ask("hint", {"text": "see DOC-1"})
    remote.serve()
    found = hint(door, waiting)
    assert [item["address"] for item in found["items"]] == ["DOC-1"], found
    assert "found" not in found and "next" not in found, found


def test_a_hint_over_a_replaced_ledger_gives_its_code(world, fresh):
    clone, _, steered = fresh
    told, _ = saw(world, world.root / "remote.git", clone, steered, replaced)
    found = hint(Door(world, clone, steered))
    assert found["partial_reason"] == "unfetched" and found["items"] == [], found
    assert found["found"] == as_found(told), found
    assert found["next"] == told.split("\n  next: ")[1], found


def test_five_questions_from_two_doors_are_answered_by_one_fetch(world, fresh):
    """Two at one door and three at another, whose engine is the same: a door sends its questions one after another, so
    the engine holds one of each while the others wait behind them."""
    clone, remote, steered = fresh
    remote.hold()
    door, first = first_asked(world, clone, remote, steered)
    other = Door(world, clone, steered)
    asked = [(door, first), (other, other.ask()), (door, door.post()), *((other, other.post()) for _ in range(2))]
    steered.at(12)
    for at, ident in asked:
        at.waits(ident)
    remote.serve()
    for at, ident in asked:
        at.served(ident)
    assert remote.asked() == 1


def test_a_command_that_fetched_answers_the_question_that_waits(world, fresh):
    """The remote holds the door's fetch alone: the shell's ends without it, and the waiting question is answered with
    the engine's clock standing still."""
    clone, remote, steered = fresh
    remote.hold(1)
    door, asked = first_asked(world, clone, remote, steered)
    command = subprocess.Popen([sys.executable, "-m", "tessr", "system", "fetch"], cwd=clone, env=world.env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        until(lambda: command.poll() is not None, "the end of tessr system fetch beside the door's", 30)
        door.served(asked)
        assert not remote.gone(1), "the remote no longer held the door's fetch"
    finally:
        remote.end()
        code, _, err = finished(command, "tessr system fetch")
    assert code == 0, err


def test_the_command_a_refusal_names_runs_from_the_folder_above(world):
    """The clone's name needs quotes in a shell, and the remote's 40 letters are never cut."""
    long = "r" * 40
    clone, remote, steered = cloned(world, seeded(world, ADMITTED, remote=long), "ws/my widget", origin=long)
    line = moved_away(world, clone, long)
    door, first = first_asked(world, clone, remote, steered, folder=clone.parent)
    command = f"git -C 'my widget' ls-remote {long}"
    assert door.refused(first) == refusal(f"a fetch that failed: {line}",
                                          f"to see what fails: {command}; once it answers, ask again", long)
    ran = in_shell(world, clone.parent, command)
    assert ran.returncode != 0 and "missing.git" in ran.stderr, ran
