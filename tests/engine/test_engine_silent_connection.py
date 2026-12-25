"""An unadmitted connection holds neither the stop nor the idle exit (the engine defends its availability
against unproven connections; AC-237 as amended by AC-245): a connection to the engine that sends no byte is closed
unanswered 5 s after its acceptance; a `shutdown` sent while it is open is answered, and the engine releases its lock
without waiting for it, closing it unanswered; and an engine whose idle period passes while it is open exits.

The engine is the real one, `serve` on a thread of the test (`support.serving`), so its lock is the clone's engine lock
a client reads. The test learns that the silent connection was accepted from the engine recording it among its
connections (`Connections.accept`), not from a pause: a connection that sends nothing never reaches a handler. What
the clock decides is bounded both ways: the close by the head deadline cannot come before 5 s after the connection was
made, since it was accepted after that instant, and it must come within 5 s plus a margin; a stop or an idle exit must
come before that deadline, so it cannot have waited for it.

A peer that sends a whole request and reads none of its answer holds the stop no longer than the engine's 5 s bound on
writing the answer (the client's waits; AC-238): the answer is larger than the connection's buffers hold, so
the write blocks, and the engine releases its lock no sooner than 5 s after it began to answer that request and no
later than 5 s plus a stated margin after that instant. The instant is taken at the entry of the engine's `_reply`, the
request then received whole and before the write's bound starts, so the lower bound refuses a write bound shorter than
5 s, and the margin holds no time spent reading the request, which grows with its body and the machine. Were the answer
absorbed by the buffers, the lock would be released at once and the lower bound would fail: the case cannot pass
vacuously. The release instant is the engine's own call that releases the lock, recorded on both sides."""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time

from support.serving import Served, asked_of, credential, local_clone, serve_in_thread
from support.world import WAIT_SECONDS
from tessr import API_VERSION, product_version
from tessr.engine import connections as connections_module
from tessr.engine import engine as engine_module
from tessr.engine.engine import SHUTDOWN_PATH, Engine
from tessr.foundation.lock import held
from tessr.foundation.wire import build_digest

BOUND_SECONDS = 5.0
"""How long the engine waits for the next byte of a request."""
WRITE_BOUND_SECONDS = 5.0
"""How long the engine waits to write its answer."""
MARGIN_SECONDS = 3.0
"""How far past the write bound the lock may be released: the engine's own work after it, the connection closed, the
stop's drain, its server's poll of 0.1 s and its endpoint file removed."""
LOCK_WAIT_SECONDS = 15.0
"""How long a client replacing the engine waits for its lock: the stop must end within it."""


def _accepting(monkeypatch, accepted: threading.Event) -> None:
    """The engine's record of its connections, telling `accepted` when it records one accepted."""
    accept = connections_module.Connections.accept

    def recording(self, sock):
        found = accept(self, sock)
        if found is not None:
            accepted.set()
        return found

    monkeypatch.setattr(connections_module.Connections, "accept", recording)


def _idle_once_accepted(accepted: threading.Event) -> type:
    """The engine, its idle watch started once a connection is accepted, so the idle period cannot pass before the
    silent connection is open; or once `LOCK_WAIT_SECONDS` have passed with none accepted, when the test's own wait for
    the acceptance, as long and begun later, fails it, and the engine still idles out, its `serve` returning."""

    class Armed(Engine):
        def idle_watch(self) -> None:
            accepted.wait(timeout=LOCK_WAIT_SECONDS)
            super().idle_watch()

    return Armed


def _closed_unanswered(silent: socket.socket, connected: float) -> float:
    """The instant the engine closed `silent`, which it must do within `LOCK_WAIT_SECONDS` of `connected` and without
    a byte of answer."""
    silent.settimeout(max(connected + LOCK_WAIT_SECONDS - time.monotonic(), 0.01))
    try:
        data = silent.recv(65536)
    except socket.timeout:
        raise AssertionError(f"the engine still holds a connection that sent no byte {LOCK_WAIT_SECONDS:.0f} s after "
                             f"it was made; it closes it {BOUND_SECONDS:.0f} s after its acceptance") from None
    closed = time.monotonic()
    assert data == b"", f"the engine answered a connection that sent no byte: {data!r}"
    return closed


def _stopped(served: Served, lock, connected: float) -> float:
    served.thread.join(timeout=max(connected + LOCK_WAIT_SECONDS - time.monotonic(), 0.01))
    stopped = time.monotonic()
    assert not served.thread.is_alive(), f"the engine still serves {LOCK_WAIT_SECONDS:.0f} s after the silent connection"
    assert served.returned == [0], f"serve returned {served.returned}"
    assert not held(lock), "the engine's serve returned with its lock still held"
    return stopped


def test_a_silent_connection_is_closed_unanswered_5_s_after_its_acceptance(world, monkeypatch):
    repo = local_clone(world)
    accepted = threading.Event()
    _accepting(monkeypatch, accepted)
    served = serve_in_thread(world, monkeypatch, repo)
    silent = socket.create_connection(("127.0.0.1", served.engine.port))
    connected = time.monotonic()
    try:
        assert accepted.wait(timeout=LOCK_WAIT_SECONDS), "the engine never began on the silent connection"
        closed = _closed_unanswered(silent, connected)
    finally:
        silent.close()
    assert BOUND_SECONDS <= closed - connected <= BOUND_SECONDS + MARGIN_SECONDS, (
        f"the silent connection was closed {closed - connected:.3f} s after it was made; its head deadline is "
        f"{BOUND_SECONDS:.0f} s after its acceptance")


def test_a_shutdown_sent_while_a_silent_connection_is_open_releases_the_lock_without_waiting_for_it(world, monkeypatch):
    repo = local_clone(world)
    accepted = threading.Event()
    _accepting(monkeypatch, accepted)
    served = serve_in_thread(world, monkeypatch, repo)
    engine = served.engine
    lock = repo / ".git/tessera/engine.lock"
    silent = socket.create_connection(("127.0.0.1", engine.port))
    connected = time.monotonic()
    try:
        assert accepted.wait(timeout=LOCK_WAIT_SECONDS), "the engine never began on the silent connection"
        stop = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=LOCK_WAIT_SECONDS)
        stop.request("POST", SHUTDOWN_PATH, body=b"{}", headers={
            **credential(engine.key, engine.clone, "POST", SHUTDOWN_PATH), "X-Tessera-API": str(API_VERSION),
            "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(),
            "Content-Type": "application/json"})
        answer = stop.getresponse()
        payload = json.loads(answer.read())
        stop.close()
        assert answer.status == 200, (answer.status, payload)
        stopped = _stopped(served, lock, connected)
        closed = _closed_unanswered(silent, connected)
    finally:
        silent.close()
    assert stopped - connected < BOUND_SECONDS, (
        f"the engine released its lock {stopped - connected:.3f} s after the silent connection was made: it waited "
        f"for that connection's {BOUND_SECONDS:.0f} s head deadline")
    assert closed - connected < BOUND_SECONDS + MARGIN_SECONDS, closed - connected


def test_an_idle_period_that_passes_while_a_silent_connection_is_open_ends_the_engine(world, monkeypatch):
    repo = local_clone(world)
    accepted = threading.Event()
    _accepting(monkeypatch, accepted)
    served = serve_in_thread(world, monkeypatch, repo, _idle_once_accepted(accepted), idle_seconds=0.5)
    lock = repo / ".git/tessera/engine.lock"
    silent = socket.create_connection(("127.0.0.1", served.engine.port))
    connected = time.monotonic()
    try:
        assert accepted.wait(timeout=LOCK_WAIT_SECONDS), "the engine never began on the silent connection"
        stopped = _stopped(served, lock, connected)
        _closed_unanswered(silent, connected)
    finally:
        silent.close()
    assert stopped - connected < BOUND_SECONDS, (
        f"the idle engine exited {stopped - connected:.3f} s after the silent connection was made: it waited for that "
        f"connection's {BOUND_SECONDS:.0f} s head deadline")


ANSWER_FIELD_BYTES = 16 * 1024 * 1024
"""The size of the field the non-reading peer sends, which the engine's refusal echoes (`E-CLI-USAGE`, `found` the
value's `repr`): a 16 MiB answer, far above what a loopback connection buffers (4 MiB of send buffer at most on Linux,
the peer's receive buffer set to 4 KiB)."""


def _replying(replying: threading.Event, began: list[float], path: str):
    """The engine's handler, telling `replying` when it begins to answer a request for `path`, the instant appended to
    `began`."""

    def handler(base: type, engine: Engine) -> type:
        class Replying(base):
            def _reply(self, status, payload):
                if self.path == path:
                    began.append(time.monotonic())
                    replying.set()
                super()._reply(status, payload)

        return Replying

    return handler


def _read_all(peer: socket.socket) -> bytes:
    """What the engine wrote to `peer` before it closed the connection, each read bounded by the peer's timeout."""
    data = b""
    while True:
        try:
            chunk = peer.recv(1 << 20)
        except ConnectionResetError:
            return data
        if not chunk:
            return data
        data += chunk


def test_ac238_a_peer_that_reads_no_answer_holds_the_stop_no_longer_than_the_5_s_write_bound(world, monkeypatch):
    """Both bounds count from the instant the engine begins to answer, the request then received whole: the engine
    reads and parses the request's 16 MiB body first, outside the write bound (measured on 2026-12-05 on a Windows 11
    desk, 16 CPUs, 8 runs: 1.39 to 1.69 s from the peer's send to the answer's start, then the lock released 5.06 to
    5.09 s later), and on a busy runner that read alone took the margin."""
    repo = local_clone(world)
    released: list[tuple[float, float]] = []
    unlock = engine_module.unlock

    def recorded(fd: int) -> None:
        before = time.monotonic()
        unlock(fd)
        released.append((before, time.monotonic()))

    monkeypatch.setattr(engine_module, "unlock", recorded)
    replying, began = threading.Event(), []
    served = serve_in_thread(world, monkeypatch, repo, handler=_replying(replying, began, "/v1/door/admit"))
    engine = served.engine
    body = json.dumps(asked_of(engine, "POST", "/v1/door/admit", {"door": "x" * ANSWER_FIELD_BYTES})).encode("utf-8")
    proof = "".join(f"{name}: {value}\r\n" for name, value in credential(engine.key, engine.clone, "POST", "/v1/door/admit").items())
    request = (f"POST /v1/door/admit HTTP/1.1\r\nHost: 127.0.0.1:{engine.port}\r\n{proof}X-Tessera-API: {API_VERSION}\r\n"
               f"X-Tessera-Engine: {product_version()}\r\nX-Tessera-Build: {build_digest()}\r\n"
               f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n").encode("ascii") + body
    peer = socket.socket()
    peer.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    peer.settimeout(LOCK_WAIT_SECONDS)
    try:
        peer.connect(("127.0.0.1", engine.port))
        peer.sendall(request)
        assert replying.wait(timeout=WAIT_SECONDS), "the engine never began to answer the peer's request"
        stop = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=LOCK_WAIT_SECONDS)
        stop.request("POST", SHUTDOWN_PATH, body=b"{}", headers={
            **credential(engine.key, engine.clone, "POST", SHUTDOWN_PATH), "X-Tessera-API": str(API_VERSION),
            "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(),
            "Content-Type": "application/json"})
        answer = stop.getresponse()
        payload = json.loads(answer.read())
        stop.close()
        assert answer.status == 200, (answer.status, payload)
        answering = began[0]
        served.thread.join(timeout=max(answering + WRITE_BOUND_SECONDS + MARGIN_SECONDS - time.monotonic(), 0.01))
        assert released, (f"the engine still holds its lock {time.monotonic() - answering:.1f} s after it began to "
                          f"answer a peer that reads nothing; it writes an answer for {WRITE_BOUND_SECONDS:.0f} s at "
                          "most")
        received = _read_all(peer)
    finally:
        peer.close()
    before, after = released[0]
    assert before - answering >= WRITE_BOUND_SECONDS, (
        f"the engine released its lock {before - answering:.3f} s after it began to answer, before its "
        f"{WRITE_BOUND_SECONDS:.0f} s write bound: the engine's bound is shorter, or the write did not block, the answer "
        "fitting the buffers, and the case proves nothing")
    assert after - answering <= WRITE_BOUND_SECONDS + MARGIN_SECONDS, (
        f"the engine released its lock {after - answering:.3f} s after it began to answer")
    assert served.returned == [0], f"serve returned {served.returned}"
    head, _, written = received.partition(b"\r\n\r\n")
    length = next(int(line.split(b":")[1]) for line in head.split(b"\r\n") if line.lower().startswith(b"content-length:"))
    assert len(written) < length, f"the peer read the whole answer, {len(written)} of {length} bytes"
