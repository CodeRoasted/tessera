"""The stand-in of GitHub the validator's tests run on (`support.hosted`), held to the facts read from GitHub that those
tests rest on: when it writes an event, signs a commit, moves a branch, and that it lets nothing unknown or forbidden
pass."""

from __future__ import annotations

import sys
import threading

import pytest

from support.approvals import PLAIN, Stage
from support.hosted import APP, APP_ID, DEFAULT, Token
from support.world import write_lf

pytestmark = [pytest.mark.reads_repository,
              pytest.mark.skipif(sys.platform != "linux", reason="the workflows it serves run on ubuntu alone")]


@pytest.fixture
def stage(world):
    made = Stage(world)
    made.hosted.tokens["app"] = Token(APP, APP_ID, {"contents": "write"}, 1)
    with made.hosted:
        yield made


def asked(stage: Stage, method: str, path: str, body: dict | None = None):
    return stage.hosted.answer(method, f"/repos/o/r/{path}", body or {}, "app")


@pytest.mark.parametrize("rewrite, written", [("push", False), ("drops-what-it-never-held", False),
                                              ("drops-what-it-holds", True), ("replaces", True)])
def test_a_force_push_is_an_event_of_the_layer_directly_above_unless_it_only_drops_what_that_layer_never_held(
        stage, rewrite, written):
    shown = stage.hosted.head("plain-one")
    if rewrite == "drops-what-it-holds":
        stage.edit("plain-one", 30, "held above")
        stage.merge("plain-two", "plain-one")
        stage.merge("plain-three", "plain-two")
    pulls = stage.stack(*PLAIN)
    if rewrite == "drops-what-it-never-held":
        stage.edit("plain-one", 30, "held by no layer above")
    if rewrite == "push":
        stage.edit("plain-one", 30, "a push")
    else:
        stage.on(DEFAULT if rewrite == "replaces" else "plain-one")
        if rewrite == "replaces":
            write_lf(stage.lane / "another.txt", "another history\n")
        stage.push("plain-one", stage.commit("Another history") if rewrite == "replaces" else shown, force=True)
    found = [[event["event"] for event in pull.events].count("base_ref_force_pushed") for pull in pulls]
    assert found == [0, int(written), 0]


def test_a_branch_is_moved_to_a_commit_that_follows_its_head_and_to_no_other_without_force(stage):
    head = stage.hosted.head("plain-one")
    status, made = asked(stage, "POST", "git/commits",
                         {"message": "m", "tree": stage.hosted.tree(head), "parents": [head]})
    assert status == 201 and made["verification"]["verified"], made
    elsewhere = stage.edit("plain-one", 30, "pushed since")
    status, answer = asked(stage, "PATCH", "git/refs/heads/plain-one", {"sha": made["sha"], "force": False})
    assert (status, answer["message"]) == (422, "Update is not a fast forward")
    assert stage.hosted.head("plain-one") == elsewhere and not stage.hosted.forbidden
    asked(stage, "PATCH", "git/refs/heads/plain-one", {"sha": made["sha"], "force": True})
    assert stage.hosted.forbidden, "a forced move fails the test that asks for it"


def test_a_commit_whose_request_names_an_author_is_unsigned(stage):
    head = stage.hosted.head("plain-one")
    status, made = asked(stage, "POST", "git/commits", {"message": "m", "tree": stage.hosted.tree(head),
                                                        "parents": [head], "author": {"name": "a", "email": "a@b.c"}})
    assert status == 201 and made["verification"] == {**made["verification"], "verified": False, "reason": "unsigned"}


def test_a_token_writes_only_what_its_job_asked_for(stage):
    status, _ = asked(stage, "POST", "check-runs", {"name": "verdict", "head_sha": stage.hosted.head("plain-one"),
                                                    "status": "in_progress"})
    assert status == 403 and not stage.hosted.checks


@pytest.mark.parametrize("method, path", [("PUT", "pulls/1/merge"), ("PATCH", "pulls/1"), ("GET", "nothing/known")])
def test_a_merge_a_close_and_a_request_nobody_read_an_answer_for_fail_the_test(stage, method, path):
    stage.stack("plain-one")
    asked(stage, method, path, {"state": "closed"} if method == "PATCH" else {})
    with pytest.raises(AssertionError):
        stage.end()


def test_a_run_stopped_in_the_middle_of_a_write_ends_once_that_write_landed(stage):
    """The write is held until the runner, its process dead, asks whether GitHub is idle: a runner that never asked would
    return with the write still to come, and a test would read the refs of before it."""
    [one] = stage.stack("one")
    stage.review(one)
    stage.actions.queue.clear()
    asked, held, idle = threading.Event(), [], stage.hosted.idle

    def asking():
        asked.set()
        idle()

    def stopping(method, path, body):
        stage.actions.stop()
        held.append(asked.wait(20))

    stage.hosted.idle, stage.hosted.before_write = asking, stopping
    assert not stage.hosted.writes
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    assert held == [True] and len(stage.hosted.writes) == 1, (held, stage.hosted.writes)
