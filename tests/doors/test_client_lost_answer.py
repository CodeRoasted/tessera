"""A lost answer is sent again only for a read (AC-237, AC-240): an engine that sends an answer's headers and
closes its connection before the body's last byte (`IncompleteRead`, the signature of the 2026-11-04 failures) is sent a
read again within the start deadline, and a side effect once, the client failing `E-ENGINE-LOST`; a refused connection
and the refusal `the engine is stopping` are sent again whatever the request, since neither was served. The `shutdown`
that replaces an engine of another build, and the one `tessr system engine stop` sends, is sent once whatever its answer, the
client then waiting for the engine lock.

Which requests are reads is read from the engine's dispatch (`Engine.dispatch`), not from the declaration the client
consults, so the declaration is checked against the engine that serves it: what the dispatch runs on its serial queue,
and the door switch, which it runs on the request's thread, are side effects. The engine is a scripted fake that holds
the clone's engine lock and answers each connection with the bytes its script names, then closes; no clock decides. The
mint whose number the ledger counts is served by the real engine on a thread of the test (`support.serving`).

The lost class is every failure of the connection's socket once it is open, and every answer that ends before its
`Content-Length` (the client's waits; AC-238). The bytes an answer ends at are scripted; the failures an OS
raises (a broken pipe, Windows's abort, macOS's `EPROTOTYPE`) are injected where the OS would raise them, in the
client's socket write or read, since one OS cannot make another's codes, and which code a closing connection raises
depends on the instant."""
from __future__ import annotations

import errno
import json
import socket
from typing import Any

import pytest

from support.scripted import CUT, GO_AHEAD_LINE, STOPPING, WHOLE, Scripted
from support.serving import STUB_CLONE, local_clone, serve_in_thread
from support.world import refusing_port
from tessr.doors.client import SHUTDOWN_PATH, Client
from tessr.engine.engine import Engine, Progress
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import ENDPOINTS, build_digest, canonical_json


def test_a_shutdown_whose_answer_is_cut_waits_for_the_engine_to_stop(world):
    repo = world.repo("repo")
    engine = Scripted(repo, "0" * 64, [CUT], release_after=1)
    client = Client(repo)
    before = engine.endpoint.read_bytes()
    try:
        client._replace(json.loads(before), before)
    finally:
        engine.stop()
    assert engine.paths == [SHUTDOWN_PATH], f"one shutdown sent, its cut answer no failure: {engine.paths}"
    assert not client.engine_running(), "the replace returned before the engine lock was released"


def test_ac238_engine_stop_whose_shutdown_answer_is_cut_waits_for_the_engine_to_stop(world):
    """`tessr system engine stop` sends `shutdown` without starting an engine; its answer cut, the shutdown was sent, so the
    client waits for the engine lock and reports the engine stopped, not that none runs."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT], release_after=1)
    try:
        stopped = world.tessr(repo, "system", "engine", "stop")
        locked = engine.locked
    finally:
        engine.stop()
    assert engine.paths == [SHUTDOWN_PATH], f"one shutdown sent: {engine.paths}"
    assert (stopped.code, stopped.out) == (0, "engine stopped\n"), (stopped.code, stopped.out, stopped.err)
    assert not locked, "tessr system engine stop returned before the engine lock was released"


# -- which requests are reads, read from the engine's dispatch (AC-237) ---------------------------------------

DOOR_SWITCH = ("POST", "/v1/door")
"""The kill switch of the MCP door: a side effect, run on the request's thread under the door lock rather than on the
serial queue (UGD-6)."""
UNDECLARED = ("POST", "/v1/undeclared")
"""An endpoint neither the engine nor the declaration names, as one added later would be until it is declared."""
BODIES = ({"plan": True}, {"plan": False}, {"plan": True, "staged_if_policy": True})
"""The bodies each endpoint is dispatched with: a plan, an act, and a plan that asks for the staged adoption."""


class _AnyService:
    """Every member the dispatch table names, none of them run: the probe records how a request is dispatched."""

    def __getattr__(self, name: str):
        return lambda *args, **kwargs: {}


class _Probe(Engine):
    """The engine's own dispatch, its ways of running a request replaced by a record of which it took: a read on the
    request's thread, the engine's state among them, answered from its memory; the serial queue; and the door switch
    on the request's thread."""

    def read(self, job, progress):
        return {"ran": "read"}

    def recalled(self, job, progress):
        return {"ran": "read"}

    def submit(self, job, progress):
        return {"ran": "queue"}

    def switch(self, job, progress):
        return {"ran": "switch"}


def _dispatched() -> dict[tuple[str, str, str], str]:
    """`(method, path, body as JSON)` to `read`, `queue` or `switch`, for every endpoint path the engine binds a handler
    the endpoint table declares (`wire.ENDPOINTS`), each method and each of `BODIES`; a request the dispatch refuses as an
    unknown endpoint is left out. An endpoint dispatched one way whatever its body keeps one case, its first body's."""
    paths = {row.path for row in ENDPOINTS}
    probe = _Probe(_AnyService(), "t" * 64, "6b" * 32, STUB_CLONE, 600.0)
    ran: dict[tuple[str, str, str], str] = {}
    for path in sorted(paths):
        for method in ("GET", "POST"):
            for body in BODIES:
                try:
                    outcome = probe.dispatch(method, path, dict(body), Progress("probe"), None, None)
                except TesseraError as exc:
                    assert exc.diagnostics[0].code == "E-CLI-USAGE", (method, path, body, exc.to_json())
                    continue
                ran[(method, path, json.dumps(body))] = outcome["ran"]
    kept: dict[tuple[str, str, str], str] = {}
    for method, path in sorted({key[:2] for key in ran}):
        ways = {key: way for key, way in ran.items() if key[:2] == (method, path)}
        if len(ways) == len(BODIES) and len(set(ways.values())) == 1:
            ways = dict(list(ways.items())[:1])
        kept.update(ways)
    return kept


DISPATCHED = _dispatched()
READS = sorted(key for key, way in DISPATCHED.items() if way == "read" and key[:2] != DOOR_SWITCH)
SIDE_EFFECTS = sorted([key for key, way in DISPATCHED.items() if way == "queue" and key[1] != SHUTDOWN_PATH]
                      + [key for key in DISPATCHED if key[:2] == DOOR_SWITCH]
                      + [(*UNDECLARED, json.dumps(BODIES[0]))])
"""Every request the dispatch runs on its serial queue, the door switch, and an undeclared endpoint. `shutdown`, on the
queue too, is left to the bullet that says a lost `shutdown` answer was sent and the client waits for the engine lock
(`test_a_shutdown_whose_answer_is_cut_waits_for_the_engine_to_stop`)."""


def _case(key: tuple[str, str, str]) -> str:
    """A case's name: a GET sends no body, so it names none."""
    return f"{key[0]} {key[1]}" if key[0] == "GET" else f"{key[0]} {key[1]} {key[2]}"


def _body(method: str, body: str) -> dict[str, Any] | None:
    return None if method == "GET" else json.loads(body)


def test_the_dispatch_names_the_requests_the_lost_answer_tests_send():
    """The derivation finds the reads and side effects on each side, so an empty or misread dispatch fails here rather
    than
    leaving the cases below with nothing to send."""
    plan, apply = json.dumps({"plan": True}), json.dumps({"plan": False})
    for key in (("GET", "/v1/status", plan), ("GET", "/v1/kinds", plan), ("POST", "/v1/list", plan),
                ("POST", "/v1/check", plan), ("GET", "/v1/door", plan), ("POST", "/v1/door/admit", plan),
                ("POST", "/v1/adopt", plan), ("POST", "/v1/reset", plan), ("POST", "/v1/mint", plan),
                ("POST", "/v1/detect", plan)):
        assert key in READS, f"{_case(key)} is not among the reads the dispatch runs: {READS}"
    for key in (("POST", "/v1/mint", apply), ("POST", "/v1/sync", plan), ("POST", "/v1/init", plan),
                ("POST", "/v1/converge", plan), ("POST", "/v1/detect", apply), ("POST", "/v1/adopt", apply),
                ("POST", "/v1/index", plan), ("POST", "/v1/door", plan), (*UNDECLARED, plan)):
        assert key in SIDE_EFFECTS, f"{_case(key)} is not among the side effects: {SIDE_EFFECTS}"
    assert UNDECLARED[1] not in {path for _, path, _ in DISPATCHED}, f"{UNDECLARED[1]} is an endpoint of the engine"


def _lost(engine: Scripted, client: Client, method: str, path: str, body: dict[str, Any] | None) -> TesseraError:
    """The failure the client raised for a request whose answer was lost; an answer instead fails the test."""
    try:
        answer = client.request(method, path, body)
    except TesseraError as exc:
        return exc
    raise AssertionError(f"{method} {path} {body} was answered {answer} after it was sent {len(engine.paths)} times "
                         f"({engine.paths}); a side effect whose answer is lost is sent once and fails E-ENGINE-LOST")


def test_a_mint_whose_answer_is_cut_after_its_status_is_sent_once_and_fails_lost(world):
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT, WHOLE])
    try:
        error = _lost(engine, Client(repo), "POST", "/v1/mint", {"registry": "dec", "title": "Once"})
    finally:
        engine.stop()
    assert engine.paths == ["/v1/mint"], f"the mint was sent {len(engine.paths)} times: {engine.paths}"
    diagnostic = error.diagnostics[0]
    assert diagnostic.code == "E-ENGINE-LOST", error.to_json()
    assert error.exit_code == 2, f"E-ENGINE-LOST exits {error.exit_code}, expected 2"
    assert diagnostic.location == "/v1/mint", error.to_json()
    assert "status 200" in diagnostic.found, f"found does not name the status the cut answer carried: {diagnostic.found!r}"
    assert "tessr status dec" in diagnostic.next and "git status" in diagnostic.next, (
        f"next does not name the state to read before minting again: {diagnostic.next!r}")


def test_a_mint_whose_connection_closes_before_any_answer_is_sent_once(world):
    """After the go-ahead, which the fake gives the mint before the script's close: the body was sent."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [b"", WHOLE])
    try:
        error = _lost(engine, Client(repo), "POST", "/v1/mint", {"registry": "dec", "title": "Once"})
    finally:
        engine.stop()
    assert engine.paths == ["/v1/mint"], f"the mint was sent {len(engine.paths)} times: {engine.paths}"
    assert error.diagnostics[0].code == "E-ENGINE-LOST", error.to_json()
    assert "status 200" not in error.diagnostics[0].found, f"no status was answered: {error.diagnostics[0].found!r}"


@pytest.mark.parametrize("key", SIDE_EFFECTS, ids=_case)
def test_a_side_effect_whose_answer_is_cut_is_not_sent_again(world, key):
    method, path, body = key
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT, WHOLE])
    try:
        error = _lost(engine, Client(repo), method, path, _body(method, body))
    finally:
        engine.stop()
    assert engine.paths == [path], f"{_case(key)} was sent {len(engine.paths)} times: {engine.paths}"
    assert error.diagnostics[0].code == "E-ENGINE-LOST", error.to_json()
    assert error.diagnostics[0].location == path, error.to_json()


LEDGER_WRITERS = frozenset({
    "/v1/mint", "/v1/adopt", "/v1/retire", "/v1/relink", "/v1/restore", "/v1/sync", "/v1/draft/stop", "/v1/init",
    "/v1/converge", "/v1/reset", "/v1/purge"})
"""The side effects that may write a Ledger on the remote while the repository keeps its configuration: those that grant,
end, bind or return a number, those that record what a branch drafted, those that start a Ledger, and the two red buttons
that rewrite one or delete it. `setup clear` is none of them: it deletes the Ledgers of a repository whose
configuration is gone, where `tessr system fetch` refuses `E-CONFIG-SOURCE`."""


@pytest.mark.parametrize("key", [key for key in SIDE_EFFECTS if json.loads(key[2]) != BODIES[2]], ids=_case)
def test_a_lost_side_effect_names_the_fetch_before_the_status_only_where_it_may_have_written_a_ledger(world, key):
    """`tessr status` reads each Ledger as last fetched, so what a lost request wrote there shows after a fetch alone; a
    request that writes none sends nobody to the network."""
    method, path, body = key
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT, WHOLE])
    try:
        said = _lost(engine, Client(repo), method, path, _body(method, body)).diagnostics[0].next
    finally:
        engine.stop()
    commands = [command.strip() for command in said.rpartition(": ")[2].split(" && ")]
    status = 'tessr status ""' if path == "/v1/mint" else "tessr status"
    fetch = ["tessr system fetch"] if path in LEDGER_WRITERS else []
    assert commands == [*fetch, status, "git status"], said


@pytest.mark.parametrize("key", READS, ids=_case)
def test_a_read_whose_answer_is_cut_is_sent_again_and_answered(world, key):
    method, path, body = key
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT, WHOLE])
    try:
        answer = Client(repo).request(method, path, _body(method, body))
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}), f"{_case(key)}: {answer}, requests seen: {engine.paths}"
    assert engine.paths == [path, path], f"{_case(key)} sent again once after its cut answer: {engine.paths}"


def test_a_read_whose_answer_is_cut_is_sent_again_by_a_client_that_starts_no_engine(world):
    """A client that never starts an engine (`start=False`, as `tessr system engine stop`'s) sends a read again after its cut
    answer like any client, rather than answering as if no engine ran."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [CUT, WHOLE])
    try:
        answer = Client(repo).request("GET", "/v1/status", start=False)
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}), f"status, start=False: {answer}, requests seen: {engine.paths}"
    assert engine.paths == ["/v1/status", "/v1/status"], f"sent again once after the cut answer: {engine.paths}"


WHATEVER = (("POST", "/v1/mint", {"registry": "dec", "title": "Once"}), ("GET", "/v1/status", None))
"""A side effect and a read: what a refused connection and the stopping refusal are sent again for."""


@pytest.mark.parametrize("method, path, body", WHATEVER, ids=("mint", "status"))
def test_a_request_answered_the_engine_is_stopping_is_sent_again_whatever_it_is(world, method, path, body):
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [STOPPING, WHOLE])
    try:
        answer = Client(repo).request(method, path, body)
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}), f"{method} {path}: {answer}, requests seen: {engine.paths}"
    assert engine.paths == [path, path], f"{method} {path} sent again once after the stopping refusal: {engine.paths}"


@pytest.mark.parametrize("method, path, body", WHATEVER, ids=("mint", "status"))
def test_a_request_whose_connection_is_refused_is_sent_again_whatever_it_is(world, method, path, body):
    """The first endpoint read names a port bound and not listening, which refuses the connection; every later one names
    the engine's."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE])
    client = Client(repo)
    read_endpoint = client._endpoint_read
    reads: list[int] = []
    with refusing_port() as refused:
        def endpoint():
            found, data = read_endpoint()
            reads.append(found["port"])
            return ({**found, "port": refused} if len(reads) == 1 else found), data

        client._endpoint_read = endpoint
        try:
            answer = client.request(method, path, body)
        finally:
            engine.stop()
    assert answer == (200, {"answered": True}), f"{method} {path}: {answer}, requests seen: {engine.paths}"
    assert len(reads) >= 2 and engine.paths == [path], (
        f"{method} {path}: endpoint read {len(reads)} times, requests the engine saw: {engine.paths}")


# -- the lost class: every failure of the open connection's socket, every answer short of its length -----------

ENDED = {
    "within-the-status-line": b"HTTP/1.1 20",
    "within-the-headers": b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Le",
    "before-the-blank-line": b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 254\r\n",
    "within-the-body": CUT + b'{"ans',
}
"""Answers that end before the last byte their `Content-Length` names, every answer of the engine carrying one: within
the status line, within the headers before the length, after it before the blank line, and within the body. The one
before the status line is `test_a_mint_whose_connection_closes_before_any_answer_is_sent_once`."""

FAILURES = {
    "write-broken-pipe": ("sendall", BrokenPipeError(errno.EPIPE, "Broken pipe")),
    "write-reset": ("sendall", ConnectionResetError(errno.ECONNRESET, "Connection reset by peer")),
    "write-aborted-windows": ("sendall", ConnectionAbortedError(10053, "WSAECONNABORTED")),
    "write-reset-windows": ("sendall", ConnectionResetError(10054, "WSAECONNRESET")),
    "write-eprototype-macos": ("sendall", OSError(errno.EPROTOTYPE, "Protocol wrong type for socket")),
    "read-reset": ("recv_into", ConnectionResetError(errno.ECONNRESET, "Connection reset by peer")),
    "read-aborted-windows": ("recv_into", ConnectionAbortedError(10053, "WSAECONNABORTED")),
    "read-other": ("recv_into", OSError(errno.EIO, "Input/output error")),
}
"""The socket failures, each where the OS raises it: a request's write (`sendall`, which `http.client`
writes a request with) or an answer's read (`recv_into`, which its response's reader fills from). `read-other` stands
for any code the contract does not name: the class is every failure, not a list."""

MINT = ("POST", "/v1/mint", {"registry": "dec", "title": "Once"})
STATUS = ("GET", "/v1/status", None)


class Injected:
    """`error` raised by the first `operation` of a client socket connected to `port`, as the OS would raise it there;
    with `after_go_ahead`, by the first `operation` once the client has read the engine's go-ahead on that socket (a side
    effect's), so the failure falls where an answer is lost and not before the body was sent. Every other call,
    and every socket of another peer, runs as it does. `raised` holds the failure once raised, and `sendings` counts the
    connections to `port` the client began to write a request on (a request may take several writes), the failed write
    included: the client's own count, so it does not depend on whether the engine read a request before the client's
    read failed."""

    def __init__(self, monkeypatch, port: int, operation: str, error: OSError, after_go_ahead: bool = False):
        self.raised: list[OSError] = []
        self.written: list[socket.socket] = []
        self.read: list[tuple[socket.socket, bytearray]] = []
        originals = {name: getattr(socket.socket, name) for name in {"sendall", "recv_into", operation}}

        def go_ahead_read(sock) -> bool:
            return any(seen is sock and got.startswith(GO_AHEAD_LINE) and b"\r\n\r\n" in got for seen, got in self.read)

        def wrapped(name: str):
            def call(sock, *args, **kwargs):
                try:
                    peer = sock.getpeername()[1]
                except OSError:
                    peer = None
                if peer != port:
                    return originals[name](sock, *args, **kwargs)
                if name == "sendall" and not any(sock is seen for seen in self.written):
                    self.written.append(sock)
                if name == operation and not self.raised and (not after_go_ahead or go_ahead_read(sock)):
                    self.raised.append(error)
                    raise error
                outcome = originals[name](sock, *args, **kwargs)
                if name == "recv_into":
                    got = next((got for seen, got in self.read if seen is sock), None)
                    if got is None:
                        got = bytearray()
                        self.read.append((sock, got))
                    got += bytes(memoryview(args[0])[:outcome])
                return outcome

            return call

        for name in originals:
            monkeypatch.setattr(socket.socket, name, wrapped(name))

    @property
    def sendings(self) -> int:
        return len(self.written)


def _outcome(client: Client, method: str, path: str, body: dict[str, Any] | None) -> Any:
    """The client's answer, or the `TesseraError` it raised; any other exception fails the test, named."""
    try:
        return client.request(method, path, body)
    except TesseraError as exc:
        return exc
    except Exception as exc:
        raise AssertionError(f"{method} {path}: the lost answer escaped the client as {type(exc).__name__}: {exc!r}; "
                             "every failure of an open connection is a lost answer (UG-21.1)") from exc


def _sent_once_and_lost(outcome: Any, engine: Scripted, sent: int) -> None:
    assert isinstance(outcome, TesseraError), (
        f"the mint was answered {outcome} after it was sent {sent} times (the engine saw {engine.paths}); its answer "
        "lost, a side effect is sent once and fails E-ENGINE-LOST")
    diagnostic = outcome.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-ENGINE-LOST", "/v1/mint"), outcome.to_json()
    assert outcome.exit_code == 2, f"E-ENGINE-LOST exits {outcome.exit_code}, expected 2"
    assert "tessr status dec" in diagnostic.next and "git status" in diagnostic.next, diagnostic.next
    assert sent == 1, f"the mint was sent {sent} times; a side effect whose answer is lost is sent once"


@pytest.mark.parametrize("ended", sorted(ENDED))
def test_ac238_a_mint_whose_answer_ends_before_its_length_is_sent_once_and_fails_lost(world, ended):
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [ENDED[ended], WHOLE])
    try:
        outcome = _outcome(Client(repo), *MINT)
    finally:
        engine.stop()
    _sent_once_and_lost(outcome, engine, len(engine.paths))


@pytest.mark.parametrize("ended", sorted(ENDED))
def test_ac238_a_read_whose_answer_ends_before_its_length_is_sent_again(world, ended):
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [ENDED[ended], WHOLE])
    try:
        outcome = _outcome(Client(repo), *STATUS)
    finally:
        engine.stop()
    assert outcome == (200, {"answered": True}), f"status: {outcome}, requests seen: {engine.paths}"
    assert engine.paths == ["/v1/status", "/v1/status"], f"sent again once after the short answer: {engine.paths}"


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_ac238_ac240_a_mint_whose_socket_fails_after_the_go_ahead_is_sent_once_and_fails_lost(world, monkeypatch, failure):
    """(Amended for a side effect's body waiting for the engine's go-ahead.) The failure falls once the go-ahead
    is read: on the body's write, or on the answer's read."""
    operation, error = FAILURES[failure]
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE, WHOLE])
    injected = Injected(monkeypatch, engine.port, operation, error, after_go_ahead=True)
    try:
        outcome = _outcome(Client(repo), *MINT)
    finally:
        engine.stop()
    assert injected.raised == [error], (
        f"the injected {failure} was not raised: the client's socket did not {operation} once it read the go-ahead "
        f"(go-aheads given on connections {engine.go_aheads}; Expect: 100-continue on each sending: {engine.expects})")
    _sent_once_and_lost(outcome, engine, injected.sendings)


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_ac240_a_mint_whose_socket_fails_before_the_go_ahead_is_sent_again(world, monkeypatch, failure):
    """The failure falls on the headers' write or on the read that awaits the go-ahead: no body was sent, so the mint was
    not served, and it is sent again."""
    operation, error = FAILURES[failure]
    repo = world.repo("repo")
    # A failed read of the go-ahead closes the client's socket with the go-ahead unread, which resets the connection:
    # the fake meets the reset reading the first request's body or writing its answer, a hang-up provoked here.
    engine = Scripted(repo, build_digest(), [WHOLE, WHOLE], hang_ups=[0] if operation == "recv_into" else [])
    injected = Injected(monkeypatch, engine.port, operation, error)
    try:
        outcome = _outcome(Client(repo), *MINT)
    finally:
        engine.stop()
    assert injected.raised == [error], f"the injected {failure} was not raised: the client's socket did not {operation}"
    assert outcome == (200, {"answered": True}), (
        f"the mint, its socket failing ({failure}) before the go-ahead: {outcome}; requests seen {engine.paths}; no body "
        "was sent, so it is sent again (UG-21.1)")
    assert injected.sendings == 2, f"the mint was sent {injected.sendings} times; sent again once after the {failure}"
    assert not any(engine.early), f"a body was sent before the go-ahead: {engine.early}"


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_ac238_a_read_whose_socket_fails_is_sent_again(world, monkeypatch, failure):
    operation, error = FAILURES[failure]
    repo = world.repo("repo")
    # Its body waits for the go-ahead too, whose failed read is a hang-up, as above.
    engine = Scripted(repo, build_digest(), [WHOLE, WHOLE], hang_ups=[0] if operation == "recv_into" else [])
    injected = Injected(monkeypatch, engine.port, operation, error)
    try:
        outcome = _outcome(Client(repo), *STATUS)
    finally:
        engine.stop()
    assert injected.raised == [error], f"the injected {failure} was not raised: the client's socket did not {operation}"
    assert outcome == (200, {"answered": True}), f"status: {outcome}, requests seen: {engine.paths}"
    assert injected.sendings == 2, f"status was sent {injected.sendings} times; sent again once after the {failure}"


# -- the real engine: the ledger grants one number to a mint whose answer is cut (AC-237) ---------------------


def _cut_mint(base: type, engine: Any) -> type:
    """The engine's handler, except that the first mint's answer is cut after its headers: its status and a
    `Content-Length`, then the connection closed before the body's first byte."""
    cut: list[int] = []

    class Cut(base):
        def _reply(self, status, payload):
            if self.path != "/v1/mint" or cut:
                super()._reply(status, payload)
                return
            cut.append(status)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(canonical_json(payload))))
            self.end_headers()
            self.close_connection = True

    return Cut


def test_a_mint_the_engine_answers_cut_after_its_status_grants_one_number(world, monkeypatch):
    repo = local_clone(world)
    serve_in_thread(world, monkeypatch, repo, handler=_cut_mint)
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.err
    minted = world.tessr(repo, "mint", "dec", "Once", "--json")
    entries = [line for line in (world.ledger_file(repo, "refs/tessera/alloc/dec", "entries") or "").splitlines()
               if line]
    assert minted.code == 2, (f"tessr mint exited {minted.code} with {minted.out.strip()}; the ledger grants "
                              f"{len(entries)} numbers: {entries}")
    error = minted.error()
    assert error["code"] == "E-ENGINE-LOST" and error["location"] == "/v1/mint", error
    assert "status 200" in error["found"], error
    assert "tessr status dec" in error["next"] and "git status" in error["next"], error
    assert len(entries) == 1, f"the ledger grants {len(entries)} numbers to one mint: {entries}"
