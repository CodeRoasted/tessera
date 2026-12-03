"""`HeadReaders.wake` after `close` (`tessr.engine.connections`, UG-21.1): a stop that wakes a serving loop which
already returned, its head readers closed, raises nothing."""

from __future__ import annotations

import socket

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
