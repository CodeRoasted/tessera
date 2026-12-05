"""How the engine's head readers are woken (`tessr.engine.connections`, UG-21.1): a stop that wakes a serving loop
which already returned, its head readers closed, raises nothing; and a connection the engine closes unanswered is
ended by the selector watching its head, its place among the N freed, on the serving thread and on a head reader, with
a selector that, as Windows' `select`, never reports a socket the engine shut down (`SelfShutdownUnreported`). Each
wait on a head reader's thread is bounded by `WAIT_SECONDS`, a bound on a defect."""

from __future__ import annotations

import socket
import threading
import time

import pytest

from support.serving import SelfShutdownUnreported
from support.world import WAIT_SECONDS, within
from tessr.engine import connections


def test_a_wake_after_the_head_readers_closed_writes_nothing_and_raises_nothing():
    """`_Server.shutdown` sets the stop then wakes the loop; a loop woken by a connection in between sees the stop,
    returns, and `server_close` closes the head readers before the wake. The wake then found its socket closed and
    raised `OSError` EBADF on the stopping thread; it now does nothing, and writes into no socket opened since."""
    listening = socket.create_server(("127.0.0.1", 0))
    readers = connections.HeadReaders(connections.Connections(connections.Capacity(16, 1024, 1, 1)),
                                      lambda connection: None, listening)
    readers.close()
    reused = [socket.socketpair() for _ in range(4)]
    try:
        readers.wake()
        for left, right in reused:
            for end in (left, right):
                end.setblocking(False)
                try:
                    got = end.recv(16)
                except BlockingIOError:
                    got = b""
                assert got == b"", f"a wake after close wrote {got!r} into a socket that reused its descriptor"
    finally:
        for pair in reused:
            for end in pair:
                end.close()
        listening.close()


class Pair:
    """A head readers' world of N connections: the serving thread's selector watching one (`WATCHED` made 1), one head
    reader watching the rest, and each connection a peer of this test's."""

    def __init__(self, monkeypatch, selector: type = SelfShutdownUnreported):
        monkeypatch.setattr(connections, "WATCHED", 1)
        monkeypatch.setattr(connections, "WATCHING", selector)
        self.listening = socket.create_server(("127.0.0.1", 0))
        self.connections = connections.Connections(connections.Capacity(2, 1024, 1, 1))
        self.served: list[connections.Connection] = []
        self.readers = connections.HeadReaders(self.connections, self.served.append, self.listening)
        self.peers: list[socket.socket] = []
        assert len(self.readers) == 1, len(self.readers)

    def accepted(self) -> connections.Connection:
        peer = socket.create_connection(self.listening.getsockname())
        self.peers.append(peer)
        sock, _ = self.listening.accept()
        record = self.connections.accept(sock)
        assert record is not None
        return record

    def until(self, condition, what: str) -> None:
        deadline = time.monotonic() + WAIT_SECONDS
        while not condition():
            assert time.monotonic() < deadline, f"{what} not within {WAIT_SECONDS:g} s"
            time.sleep(0.005)

    def close(self) -> None:
        self.readers.close()
        for peer in self.peers:
            peer.close()
        self.listening.close()


@pytest.fixture
def pair(monkeypatch):
    made = Pair(monkeypatch)
    yield made
    made.close()


def test_a_connection_the_serving_thread_watches_closed_by_the_engine_is_ended_at_its_next_wake(pair):
    watched = pair.accepted()
    pair.readers.read(watched)
    assert watched.watcher is pair.readers
    with pair.connections._lock:
        pair.connections._close(watched, connections.DEADLINE)
    within(pair.readers.wait, "the serving thread's wake")
    assert len(pair.connections) == 0 and watched.watcher is None, "its place among the N is still held"
    assert watched.sock.fileno() == -1, "the connection is still open"


def test_a_connection_a_head_reader_watches_closed_by_the_engine_is_ended_and_its_place_freed(pair):
    pair.readers.read(pair.accepted())
    behind = pair.accepted()
    pair.readers.read(behind)
    pair.until(lambda: behind.watcher is not None, "the head reader's watch of the connection")
    with pair.connections._lock:
        pair.connections._close(behind, connections.DEADLINE)
    pair.until(lambda: len(pair.connections) == 1, "the place of the connection the head reader watched freed")
    assert behind.sock.fileno() == -1


@pytest.mark.parametrize("on_reader", [False, True], ids=["serving-thread", "head-reader"])
def test_a_connection_closed_before_its_watcher_marked_it_is_ended_at_once(pair, on_reader):
    """The engine closed the connection after it was accepted and before a selector marked it as its own, so no
    selector was told: the one that marks it ends it at once. A head reader ends it on its own thread, closing the socket
    before it frees the place (`Readers.end`), so the test waits for the later of the two and then reads the earlier:
    read the other way round, a place not yet freed a moment after the close is no defect."""
    if on_reader:
        pair.readers.read(pair.accepted())
    early = pair.accepted()
    early.closed = connections.GIVEN_WAY
    pair.readers.read(early)
    pair.until(lambda: len(pair.connections) == (1 if on_reader else 0),
               "the place of the connection closed before its mark freed")
    assert early.sock.fileno() == -1, "its place was freed and the connection is still open"


def wake_gated(armed: threading.Event) -> type:
    """A selector that, once `armed` is set, returns only when its wake socket is ready, with every other socket ready
    then: a wake and a readable connection come back in one wait, as they can when the engine shuts a connection down
    and then wakes its watcher, and the wake, registered first, is handled first."""

    class WakeGated(connections.WATCHING):
        def select(self, timeout=None):
            while True:
                ready = super().select(timeout)
                if not armed.is_set() or any(key.data is None or key.data is connections.WAKE for key, _ in ready):
                    return ready

    return WakeGated


@pytest.mark.parametrize("gated", [False, True], ids=["native", "wake-gated"])
def test_a_head_reader_told_of_a_close_it_has_handled_already_reads_on(monkeypatch, gated):
    """A head reader told of the engine's close for a connection it no longer watches, the connection's whole head
    handed to its thread first, or the connection ended at the same wake, goes on reading the heads of the others:
    the next one's whole head reaches its thread."""
    armed = threading.Event()
    made = Pair(monkeypatch, wake_gated(armed) if gated else connections.WATCHING)
    try:
        made.readers.read(made.accepted())
        served = made.accepted()
        made.readers.read(served)
        made.until(lambda: served.watcher is not None, "the head reader's watch of the connection")
        made.peers[-1].sendall(b"GET / HTTP/1.1\r\n\r\n")
        made.until(lambda: served in made.served, "the whole head handed to its thread")
        with made.connections._lock:
            made.connections._close(served, connections.DEADLINE)
        made.connections.release(served)
        ended = made.accepted()
        made.readers.read(ended)
        made.until(lambda: ended.watcher is not None, "the head reader's watch of the second connection")
        armed.set()
        with made.connections._lock:
            made.connections._close(ended, connections.DEADLINE)
        made.until(lambda: ended.sock.fileno() == -1, "the end of the second connection")
        armed.clear()
        last = made.accepted()
        made.readers.read(last)
        made.peers[-1].sendall(b"GET / HTTP/1.1\r\n\r\n")
        made.until(lambda: last in made.served, "the next whole head handed to its thread: the head reader still reads")
    finally:
        made.close()
