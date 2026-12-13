"""`Client.within`, the hook door's one request (ADR-22.2.4, AC-203 as amended, AC-draft-a8473e-1): it waits for an engine within
its deadline, and says why no answer came, `STARTING`, `LATE` or `UNREACHABLE`. Against a scripted fake of the
engine, so what the fake answers decides the outcome and the deadline only bounds the wait."""

from __future__ import annotations

import os
import time

from support.scripted import CUT, STOPPING, WHOLE, Before, Scripted
from tessr.doors import client as client_module
from tessr.doors.client import UNREACHABLE, Client, Uncreated
from tessr.foundation.lock import open_lock, try_lock, unlock
from tessr.foundation.notes import LATE, STARTING
from tessr.foundation.wire import build_digest, canonical_json

HINT = ("POST", "/v1/hint", {"text": "what does DEC-2 say?", "tree": "worktree"})
DEADLINE_SECONDS = 0.6
"""The deadline each case gives: long enough for several looks at `POLL_SECONDS`, short enough for a fast test."""
OTHER_BUILD = "0" * 64
VERSION_BODY = canonical_json({"error": {"code": "E-ENGINE-VERSION", "location": "engine",
                                         "message": "the engine is of another build", "expected": "e", "found": "f",
                                         "next": "n"}, "exit": 2})
VERSION = (b"HTTP/1.1 409 Conflict\r\nContent-Type: application/json\r\nContent-Length: "
           + str(len(VERSION_BODY)).encode("ascii") + b"\r\nConnection: close\r\n\r\n" + VERSION_BODY)
"""An answer saying the engine is of another build than the client's, though its `engine.json` names the client's."""
LOOKS = 40
"""Script entries enough for every look a case makes within its deadline, one each `POLL_SECONDS` at most."""


def within(repo, seconds: float = DEADLINE_SECONDS) -> tuple[object, float]:
    """`Client.within` of `HINT` with a deadline `seconds` from now: its outcome and how long it took."""
    started = time.monotonic()
    outcome = Client(repo).within(*HINT, started + seconds)
    return outcome, time.monotonic() - started


def test_an_engine_of_another_build_is_asked_to_stop_once(world):
    """An engine whose `engine.json` names another build is sent `shutdown` once, never the prompt; while it keeps
    its lock no engine is started, and at the deadline the outcome is `STARTING`."""
    repo = world.repo("repo")
    engine = Scripted(repo, OTHER_BUILD, [WHOLE] * LOOKS)
    try:
        outcome, took = within(repo)
    finally:
        engine.stop()
    assert outcome == STARTING, outcome
    assert engine.paths == ["/v1/shutdown"], f"asked {engine.paths}: the stop is sent once and the prompt never"
    assert took >= DEADLINE_SECONDS, f"gave up {took:.3f} s in, before its deadline"


def test_an_answer_saying_another_build_asks_the_engine_to_stop_once(world):
    """An engine that answers the prompt `E-ENGINE-VERSION` is sent `shutdown` once; the prompt is sent again at each
    look, the stop never again, and at the deadline the outcome is `STARTING`."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [VERSION, WHOLE] + [VERSION] * LOOKS)
    try:
        outcome, _ = within(repo)
    finally:
        engine.stop()
    assert outcome == STARTING, outcome
    assert engine.paths[:3] == ["/v1/hint", "/v1/shutdown", "/v1/hint"], engine.paths
    assert engine.paths.count("/v1/shutdown") == 1, f"the stop was sent more than once: {engine.paths}"


def test_an_engine_that_is_stopping_is_looked_at_again(world):
    """An engine that answers that it is stopping is asked again at the next look, never answered; at the deadline the
    outcome is `STARTING`."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [STOPPING] * LOOKS)
    try:
        outcome, took = within(repo)
    finally:
        engine.stop()
    assert outcome == STARTING, outcome
    assert len(engine.paths) >= 2 and set(engine.paths) == {"/v1/hint"}, engine.paths
    assert took >= DEADLINE_SECONDS, f"gave up {took:.3f} s in, before its deadline"


def test_a_request_not_sent_is_sent_again(world):
    """A connection the engine closes before its go-ahead is a request not sent: it is sent again at the next look,
    and at the deadline the outcome is `STARTING`."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [Before("close")] * LOOKS)
    try:
        outcome, _ = within(repo)
    finally:
        engine.stop()
    assert outcome == STARTING, outcome
    assert len(engine.paths) >= 2, f"the request not sent was not sent again: {engine.paths}"


def test_an_answer_lost_is_late_at_once(world):
    """An answer whose connection ends before its last byte is `LATE`, at once: the engine took the prompt and did not
    answer it, and the request is not sent again."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT] * LOOKS)
    try:
        outcome, took = within(repo)
    finally:
        engine.stop()
    assert outcome == LATE, outcome
    assert engine.paths == ["/v1/hint"], engine.paths
    assert took < DEADLINE_SECONDS, f"took {took:.3f} s: it waited for the deadline after the answer was lost"


def test_an_answer_within_the_deadline_is_returned(world):
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE])
    try:
        outcome, _ = within(repo)
    finally:
        engine.stop()
    assert outcome == (200, {"answered": True}), outcome


def test_an_engine_starting_that_names_no_endpoint_yet_is_waited_for(world):
    """The engine lock held with no `engine.json`, an engine starting: no other engine is started, and at the deadline
    the outcome is `STARTING`."""
    repo = world.repo("repo")
    lock = repo / ".git/tessera/engine.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    fd = open_lock(lock)
    assert try_lock(fd)
    try:
        outcome, took = within(repo)
    finally:
        unlock(fd)
        os.close(fd)
    assert outcome == STARTING, outcome
    assert took >= DEADLINE_SECONDS, f"gave up {took:.3f} s in, before its deadline"
    assert world.engine_starts() == [], "an engine was started while the lock was held"


def test_no_socket_is_unreachable_and_starts_nothing(world, monkeypatch):
    """A process the OS refuses the socket it would reach its engine with gets `UNREACHABLE` at once, and starts no
    engine (ADR-3.2)."""
    repo = world.repo("repo")

    def refused():
        raise Uncreated(OSError(24, "Too many open files"))

    monkeypatch.setattr(client_module, "new_socket", refused)
    outcome, took = within(repo)
    assert outcome == UNREACHABLE, outcome
    assert took < DEADLINE_SECONDS, f"took {took:.3f} s to find no socket"
    assert world.engine_starts() == [], "an engine was started by a process that cannot reach one"


def test_the_start_it_requests_is_watched_through_its_ready_pipe(world, monkeypatch):
    """With no engine running, the one start is requested with the waker, which watches the pipe the engine writes once
    it serves (`Client._start`), so the wait ends as the engine serves rather than at the next poll."""
    repo = world.repo("repo")
    given = []
    monkeypatch.setattr(Client, "_start", lambda self, waker=None: given.append(waker))
    outcome, _ = within(repo, 0.2)
    assert outcome == STARTING, outcome
    assert len(given) == 1 and isinstance(given[0], client_module._Waker), (
        f"the start was requested {len(given)} times, with {given}: once, with the waker, is expected")
