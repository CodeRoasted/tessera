"""`Client.within`, the hook door's one request (ADR-22.2.4, AC-203 as amended, AC-559): it waits for an engine within
its deadline, and says why no answer came, `STARTING`, `LATE` or `UNREACHABLE`. Against a scripted fake of the
engine, so what the fake answers decides the outcome and the deadline only bounds the wait."""

from __future__ import annotations

import json
import os
import threading
import time

import pytest

from support.scripted import CUT, KEY, STOPPING, WHOLE, Before, Scripted
from tessr.doors import client as client_module
from tessr.doors.client import LATE, STARTING, UNREACHABLE, Client, Uncreated
from support.world import WAIT_SECONDS, write_endpoint
from tessr.foundation.errors import TesseraError, fail
from tessr.foundation.lock import open_lock, try_lock, unlock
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


def read_past_the_deadline(monkeypatch) -> None:
    """`Client._send` made to return its answer, read whole within the deadline as every socket operation is, only
    once real time has passed the deadline: the instant a busy machine can put between reading an answer and
    classifying it. No clock is faked."""
    real = Client._send

    def late(self, *args, deadline=None, **kwargs):
        answer = real(self, *args, deadline=deadline, **kwargs)
        if deadline is not None:
            while time.monotonic() <= deadline:
                time.sleep(deadline - time.monotonic() + 0.01)
        return answer

    monkeypatch.setattr(Client, "_send", late)


@pytest.mark.parametrize(("answer", "expected"), [(VERSION, STARTING), (STOPPING, STARTING), (WHOLE, LATE)],
                         ids=["another-build", "stopping", "served"])
def test_an_answer_read_past_the_deadline_is_classified_before_it_is_late(world, monkeypatch, answer, expected):
    """An answer read once the deadline has passed (`read_past_the_deadline`): `E-ENGINE-VERSION` and the refusal
    `the engine is stopping` say no engine of this build served the prompt, so the outcome is `STARTING` (ADR-22.2.4);
    an answer the engine served is `LATE`. The prompt is sent once, and no stop is sent past the deadline."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [answer] * LOOKS)
    read_past_the_deadline(monkeypatch)
    try:
        outcome, took = within(repo)
    finally:
        engine.stop()
    assert outcome == expected, f"an answer read past the deadline gave {outcome!r}, expected {expected!r}"
    assert engine.paths == ["/v1/hint"], f"asked {engine.paths}: one prompt, and no stop past the deadline"
    assert took >= DEADLINE_SECONDS, f"returned {took:.3f} s in, before its deadline"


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


def held_lock(repo):
    """The clone's engine lock taken by the test, as an engine running holds it: its fd, to release."""
    lock = repo / ".git/tessera/engine.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    fd = open_lock(lock)
    assert try_lock(fd)
    return fd


def test_a_start_the_os_refuses_is_unreachable_at_once(world):
    """With no engine running, a start the OS refuses (`E-ENGINE-UNREACHABLE` from `Client._start`), here an engine log
    that cannot be opened for appending, is `UNREACHABLE` at once: no later look could find an engine that never began
    (ADR-22.2.4)."""
    repo = world.repo("repo")
    (repo / ".git/tessera/engine.log").mkdir(parents=True)
    outcome, took = within(repo)
    assert outcome == UNREACHABLE, outcome
    assert took < DEADLINE_SECONDS, f"took {took:.3f} s after the OS refused the start"


def test_another_refusal_of_the_start_propagates(world, monkeypatch):
    """A refusal of the start that is not the OS's, such as a setting the engine would read that is not of its kind
    (`E-CONFIG-ENV`), is no unreachable engine: it propagates, as `_start` raised it."""
    repo = world.repo("repo")

    def refused(environ):
        raise fail("E-CONFIG-ENV", "TESSR_X", "a setting is not of its kind", "a number", "x", "set it right")

    monkeypatch.setattr(client_module, "engine_settings", refused)
    with pytest.raises(TesseraError) as raised:
        within(repo)
    assert [diagnostic.code for diagnostic in raised.value.diagnostics] == ["E-CONFIG-ENV"], raised.value


def test_an_engine_that_does_not_prove_its_key_is_unreachable_at_the_deadline(world):
    """An engine record whose engine answers without proving the key it names (`Unproven`, UG-21.1) is looked at
    again until the deadline, never answered, and is then `UNREACHABLE`: it is not this clone's engine."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE] * LOOKS)
    record = json.loads(engine.endpoint.read_text("utf-8"))
    write_endpoint(engine.endpoint, json.dumps({**record, "key": "7c" * 32}))
    assert KEY != "7c" * 32
    try:
        outcome, took = within(repo)
    finally:
        engine.stop()
    assert outcome == UNREACHABLE, outcome
    assert took >= DEADLINE_SECONDS, f"gave up {took:.3f} s in, before its deadline"
    assert len(engine.paths) >= 2 and set(engine.paths) == {"/v1/hint"}, engine.paths


def test_an_engine_record_that_names_no_key_is_unreachable_at_the_deadline(world):
    """An engine record that names no key, an earlier build's, is a peer that does not prove the key (`keyed`): with its
    lock held to the deadline, the outcome is `UNREACHABLE`, and no engine is started."""
    repo = world.repo("repo")
    fd = held_lock(repo)
    write_endpoint(repo / ".git/tessera/engine.json", json.dumps({"pid": 0, "port": 1, "api": 1}))
    try:
        outcome, took = within(repo)
    finally:
        unlock(fd)
        os.close(fd)
    assert outcome == UNREACHABLE, outcome
    assert took >= DEADLINE_SECONDS, f"gave up {took:.3f} s in, before its deadline"
    assert world.engine_starts() == [], "an engine was started while the lock was held"


def test_only_the_last_look_says_unreachable(world):
    """A record that names no key, then none while the lock stays held, an engine starting: the last look decides, and
    at the deadline the outcome is `STARTING`."""
    repo = world.repo("repo")
    fd = held_lock(repo)
    endpoint = repo / ".git/tessera/engine.json"
    write_endpoint(endpoint, json.dumps({"pid": 0, "port": 1, "api": 1}))
    removal = threading.Timer(DEADLINE_SECONDS / 3, endpoint.unlink)
    removal.start()
    try:
        outcome, _ = within(repo)
    finally:
        removal.join(WAIT_SECONDS)
        unlock(fd)
        os.close(fd)
    assert outcome == STARTING, outcome
    assert not removal.is_alive(), f"the record's removal had not run {WAIT_SECONDS} s after the deadline"
