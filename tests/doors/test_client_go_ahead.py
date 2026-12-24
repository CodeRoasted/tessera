"""A side effect's body waits for the engine's go-ahead (AC-240): a client
sends a side effect's request line and headers with `Expect: 100-continue`, and its body, `{}` at least, only once the
engine answers `100 Continue`. An engine that answers the headers with a final status instead receives no body. A
connection that fails before the go-ahead or a final status sent no body, so its side effect was not served, and it is
sent again within the start deadline; once the go-ahead has come, a lost answer fails `E-ENGINE-LOST` and is not sent
again; at the answer bound before the go-ahead, `found` says the body was not sent. A request without a body and a
`shutdown` are sent in one step; a read that carries a body waits for the go-ahead too (amended 2026-11-05, the
client authenticates its engine).

The engine is the scripted fake (`support.scripted`), which gives the go-ahead to every request that asks for it and
answers what its script names after it, or, for a `Before` entry, does that to the request's headers instead; no clock
decides what it answers. Whether a body was sent is read to the client's close, so a client that sends its body with its
headers, as `http.client` does by default, is caught whatever the instant. A failure of the connection's opening is
injected where the OS raises it (`socket.create_connection`, which `http.client` opens its connection with)."""

from __future__ import annotations

import errno
import json
import socket
from typing import Any

import pytest

from support.scripted import CLOSE_BEFORE, CUT, RESET_BEFORE, SILENT_BEFORE, STOPPING, WHOLE, Before, Scripted
from support.unprinted import own_fields
from tessr.doors import client as client_module
from tessr.doors.client import SHUTDOWN_PATH, Client
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import build_digest, is_read

MINT = ("POST", "/v1/mint", {"registry": "dec", "title": "Once"})
STATUS = ("GET", "/v1/status", None)
SIDE_EFFECTS = {
    "mint": MINT,
    "sync-no-body": ("POST", "/v1/sync", None),
    "adopt-staged": ("POST", "/v1/adopt", {"staged_if_policy": True, "plan": False, "index_file": None}),
    "door-switch": ("POST", "/v1/door", {"door": "mcp", "state": "closed"}),
    "undeclared": ("POST", "/v1/undeclared", {"plan": True}),
}
"""Side effects of each shape: the mint; a `sync`, which the CLI sends with no body, so every side effect carrying a
body is proven on one that has none of its own; the hook's adoption; the door switch, run on the request's thread; and
an endpoint no declaration names."""


def _outcome(client: Client, method: str, path: str, body: dict[str, Any] | None) -> Any:
    """The client's answer, or the `TesseraError` it raised; any other exception fails the test, named."""
    try:
        return client.request(method, path, body)
    except TesseraError as exc:
        return exc
    except Exception as exc:
        raise AssertionError(f"{method} {path}: the client raised {type(exc).__name__}: {exc!r}, no answer and no "
                             "Tessera failure (UG-21.1)") from exc


def _answered(outcome: Any, what: str, engine: Scripted) -> None:
    if isinstance(outcome, TesseraError):
        raise AssertionError(f"{what} failed {outcome.to_json()} after {len(engine.paths)} sendings ({engine.paths}); "
                             "a side effect lost before the go-ahead sent no body, so it is sent again (UG-21.1)")
    assert outcome == (200, {"answered": True}), f"{what}: {outcome}, requests seen: {engine.paths}"


def test_ac240_the_side_effects_under_test_are_side_effects():
    """The cases below send what `wire.is_read` declares a side effect, so a declaration that moved fails here rather
    than leaving a case that proves nothing."""
    for name, (method, path, body) in SIDE_EFFECTS.items():
        assert not is_read(method, path, body), f"{name}: {method} {path} {body} is declared a read"
    assert is_read(*STATUS), "status is declared a side effect"


# -- the body waits for the go-ahead ------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(SIDE_EFFECTS))
def test_ac240_an_engine_that_answers_a_side_effects_headers_with_a_final_status_receives_no_body(world, name):
    """The engine answers the headers `the engine is stopping`, the go-ahead never given: that is the answer, and no
    body follows. The side effect, not served, is sent again; the next engine gives the go-ahead and receives the body,
    `{}` at least, whole."""
    method, path, body = SIDE_EFFECTS[name]
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [Before("final", STOPPING), WHOLE])
    try:
        outcome = _outcome(Client(repo), method, path, body)
    finally:
        engine.stop()
    assert engine.bodies[:1] == [b""], (
        f"{name}: the engine answered the headers with a final status and received {engine.bodies[0]!r}; a side "
        "effect's body is sent only after the engine's 100 Continue (UG-21.1)")
    assert engine.expects[:2] == [True, True], (
        f"{name}: Expect: 100-continue on each sending: {engine.expects}; a side effect asks for the go-ahead")
    _answered(outcome, name, engine)
    assert engine.paths == [path, path], f"{name}: sent again once after the final status: {engine.paths}"
    assert engine.go_aheads == [1], f"{name}: the go-ahead was given on connections {engine.go_aheads}"
    sent = json.loads(engine.bodies[1]) if name == "door-switch" else own_fields(engine.bodies[1])
    assert engine.lengths[1] == len(engine.bodies[1]) >= 2, (
        f"{name}: the body after the go-ahead {engine.bodies[1]!r}, Content-Length {engine.lengths[1]}; every side "
        "effect carries a body, {} at least")
    assert sent == (body or {}), f"{name}: the body sent {sent}, the request's {body or {}}"


OF_NO_GIT = ("GET", "/v1/engine", None)
"""A read that runs no git, and so brings no environment (UGD-21.4.3): the one read without a body."""
LIST = ("POST", "/v1/list", {"registry": "dec", "tree": "worktree"})


@pytest.mark.parametrize("method, path, body, two_steps", [(*OF_NO_GIT, False), ("POST", SHUTDOWN_PATH, None, False),
                                                          (*STATUS, True), (*LIST, True)],
                         ids=("engine", "shutdown", "status", "list"))
def test_ac240_a_request_without_a_body_and_a_shutdown_are_sent_in_one_step_and_a_read_with_a_body_in_two(
        world, method, path, body, two_steps):
    """No go-ahead is asked for a request without a body, which only one that brings no environment is, nor for a `shutdown`, whose body is `{}` and whose lost answer
    is waited for as an answered one; a read that carries a body asks for it, so that no peer reads the body before it
    proves the key."""
    assert is_read(method, path, body) or path == SHUTDOWN_PATH, f"{method} {path} is not a read"
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE], release_after=1)
    try:
        Client(repo).request(method, path, body)
    finally:
        engine.stop()
    assert engine.expects == [two_steps], f"{method} {path}: Expect: 100-continue on its sending: {engine.expects}"
    assert two_steps or engine.bodies[0] in (b"", b"{}"), f"{method} {path}: sent {engine.bodies[0]!r} in one step"
    if two_steps:
        assert engine.early == [b""] and own_fields(engine.bodies[0]) == (body or {}), (
            f"{method} {path}: sent {engine.early[0]!r} before the go-ahead and {engine.bodies[0]!r} in all")


# -- lost before the go-ahead: not served, sent again -------------------------------------------------------

ENDED_BEFORE = {"closed": CLOSE_BEFORE, "reset": RESET_BEFORE}


@pytest.mark.parametrize("ended", sorted(ENDED_BEFORE))
@pytest.mark.parametrize("name", ["mint", "adopt-staged"])
def test_ac240_a_side_effect_whose_connection_ends_before_the_go_ahead_is_sent_again(world, name, ended):
    """An engine in its last instant closes or resets a connection it gave no go-ahead, as one accepted after its stop
    drained or left in its listening socket's queue: the body was never sent, so the side effect is sent again, and the
    next engine answers it."""
    method, path, body = SIDE_EFFECTS[name]
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [ENDED_BEFORE[ended], WHOLE])
    try:
        outcome = _outcome(Client(repo), method, path, body)
    finally:
        engine.stop()
    _answered(outcome, f"{name}, its connection {ended} before the go-ahead", engine)
    assert engine.paths == [path, path], f"{name}: sent again once: {engine.paths}"
    assert engine.early[0] == b"" and engine.go_aheads == [1], (
        f"{name}: {engine.early[0]!r} sent past the headers before any go-ahead; go-aheads {engine.go_aheads}")


CONNECT_FAILURES = {
    "reset": ConnectionResetError(errno.ECONNRESET, "Connection reset by peer"),
    "aborted-windows": ConnectionAbortedError(10053, "WSAECONNABORTED"),
    "other": OSError(errno.EIO, "Input/output error"),
}
"""Failures of the connection's opening other than a refusal: nothing was sent, so nothing was served."""


@pytest.mark.parametrize("failure", sorted(CONNECT_FAILURES))
@pytest.mark.parametrize("method, path, body", [MINT, STATUS], ids=("mint", "status"))
def test_ac240_a_request_whose_connection_fails_to_open_is_sent_again(world, monkeypatch, method, path, body, failure):
    """The first opening of a connection to the engine fails as the OS would raise it there, in the call that connects
    the socket the client created (`client.new_socket`), before any byte is sent; the request is sent again like a
    refused one, rather than escaping the client as a raw `OSError`."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE])
    error = CONNECT_FAILURES[failure]
    raised: list[OSError] = []

    class Failing(socket.socket):
        def connect(self, address):
            if address[1] == engine.port and not raised:
                raised.append(error)
                raise error
            super().connect(address)

    monkeypatch.setattr(client_module, "new_socket", lambda: Failing(socket.AF_INET, socket.SOCK_STREAM))
    try:
        outcome = _outcome(Client(repo), method, path, body)
    finally:
        engine.stop()
    assert raised == [error], f"the injected {failure} was not raised: the client opened no connection to the engine"
    assert outcome == (200, {"answered": True}), f"{method} {path}: {outcome}, requests seen: {engine.paths}"
    assert engine.paths == [path], f"{method} {path}: the engine saw {engine.paths}"


START_SECONDS = 2
"""The start deadline for the case below, made short so the case is: what it proves is the failure's code, not the 15 s."""


def test_ac240_a_mint_whose_every_connection_ends_before_the_go_ahead_fails_unreachable_and_sent_no_body(world, monkeypatch):
    """Engines that end under every sending until the start deadline, as while clients of another build stop each one
    as it comes: the mint fails `E-ENGINE-UNREACHABLE`, never `E-ENGINE-LOST`, and no body was ever sent, so no number
    can have been granted."""
    monkeypatch.setattr(client_module, "START_TIMEOUT_SECONDS", START_SECONDS)
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CLOSE_BEFORE] * 10_000)
    try:
        outcome = _outcome(Client(repo), *MINT)
    finally:
        engine.stop()
    assert isinstance(outcome, TesseraError), f"the mint was answered {outcome} by an engine that answers nothing"
    assert outcome.diagnostics[0].code == "E-ENGINE-UNREACHABLE", (
        f"after {len(engine.paths)} sendings: {outcome.to_json()}; a side effect lost before the go-ahead is sent again "
        "until the start deadline, then fails E-ENGINE-UNREACHABLE")
    assert len(engine.paths) >= 2 and not any(engine.bodies), (
        f"{len(engine.paths)} sendings, bodies sent {[body for body in engine.bodies if body][:3]}")


# -- after the go-ahead: lost, not sent again; at the bound before it --------------------------------

def test_ac240_a_mint_whose_answer_is_lost_after_the_go_ahead_fails_lost_and_is_not_sent_again(world):
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT, WHOLE])
    try:
        outcome = _outcome(Client(repo), *MINT)
    finally:
        engine.stop()
    assert engine.go_aheads == [0], (
        f"the go-ahead was given on connections {engine.go_aheads}: the mint asked for none (Expect: 100-continue "
        f"on each sending: {engine.expects})")
    assert engine.bodies[0] and own_fields(engine.bodies[0]) == MINT[2], f"the body after the go-ahead: {engine.bodies}"
    assert isinstance(outcome, TesseraError), f"the mint was answered {outcome}; requests seen {engine.paths}"
    diagnostic = outcome.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-ENGINE-LOST", "/v1/mint"), outcome.to_json()
    assert "status 200" in diagnostic.found, diagnostic.found
    assert engine.paths == ["/v1/mint"], f"the mint was sent {len(engine.paths)} times: {engine.paths}"


SMALL_BOUND = 2
"""The `answer_seconds` the fake names, so the wait for a go-ahead that never comes lasts 2 s."""


@pytest.mark.parametrize("name", ["mint", "adopt-staged"])
def test_ac240_a_side_effect_given_no_go_ahead_within_the_bound_fails_lost_saying_its_body_was_not_sent(world, name):
    """The engine holds the connection and gives no go-ahead: at the bound nothing is sent again, and the failure says
    the body was not sent; `next` says to stop the engine, then run the command again, and names
    `tessr system engine stop`, as for a read."""
    method, path, body = SIDE_EFFECTS[name]
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [SILENT_BEFORE, WHOLE], answer_seconds=SMALL_BOUND)
    try:
        outcome = _outcome(Client(repo), method, path, body)
    finally:
        engine.stop()
    assert isinstance(outcome, TesseraError), f"{name} was answered {outcome}; requests seen {engine.paths}"
    diagnostic = outcome.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-ENGINE-LOST", path), outcome.to_json()
    assert f"no go-ahead within {SMALL_BOUND} seconds; the body was not sent" in diagnostic.found, diagnostic.found
    assert engine.paths == [path], f"{name} was sent {len(engine.paths)} times: {engine.paths}"
    assert engine.bodies == [b""], f"{name}: the engine that gave no go-ahead received {engine.bodies}"
    assert diagnostic.next == ("stop the engine, whose answer waits for every request it accepted to end, then run the "
                               "command again: tessr system engine stop"), diagnostic.next
