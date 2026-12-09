"""Proof of `support.remotes.Throttle`'s pace: a transfer of n chunks takes n times `every`, however long each of the
proxy's waits overshoots what it asked. A wait of 0.195 s overshoots by about 46 ms on a hosted macOS 26 runner, which
made AC-426's 50 s transfer pass the lazy fetch's 60 s bound at 247 of its 256 chunks; a pace that adds each overshoot
to the transfer fails here.

Determinism: the throttle reads a clock this test owns, and its stop event is one whose every wait returns at once
after moving that clock by what was asked and `OVERSHOOT` more; no assertion reads the wall clock. The upstream is a
listener on 127.0.0.1 that sends `CHUNKS` chunks and closes, and the test counts the waits the transfer made."""

from __future__ import annotations

import socket
import threading
from types import SimpleNamespace

from support import remotes
from support.world import WAIT_SECONDS

CHUNK = 1024
CHUNKS = 40
EVERY = 0.05
OVERSHOOT = 0.03
"""What each wait of the throttle oversleeps, in seconds of this test's clock: under `EVERY`, as on macOS."""


class Clock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now


class Overshooting(threading.Event):
    """A stop event whose wait, unless set, returns at once, the clock moved by the time asked and `OVERSHOOT`."""

    def __init__(self, clock: Clock):
        super().__init__()
        self.clock = clock
        self.waits = 0

    def wait(self, timeout: float | None = None) -> bool:
        if self.is_set() or timeout is None:
            return super().wait(timeout)
        self.waits += 1
        self.clock.now += timeout + OVERSHOOT
        return self.is_set()


def test_a_throttled_transfer_takes_its_chunks_times_every_whatever_each_wait_overshoots(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(remotes, "time", SimpleNamespace(monotonic=clock.monotonic))
    upstream = socket.socket()
    upstream.bind(("127.0.0.1", 0))
    upstream.listen(1)
    upstream.settimeout(WAIT_SECONDS)
    throttle = remotes.Throttle(upstream.getsockname()[1], CHUNK, EVERY)
    stop = Overshooting(clock)
    throttle.stopped = stop
    received = bytearray()
    try:
        with socket.create_connection(("127.0.0.1", throttle.port), timeout=WAIT_SECONDS) as client:
            served, _ = upstream.accept()
            with served:
                served.sendall(bytes(CHUNK * CHUNKS))
            while data := client.recv(65536):
                received += data
    finally:
        upstream.close()
        throttle.close()
    assert len(received) == CHUNK * CHUNKS, f"{len(received)} bytes came through of {CHUNK * CHUNKS}"
    paced = stop.waits * EVERY
    assert clock.now <= paced + OVERSHOOT + 1e-9, (
        f"{stop.waits} chunks at one per {EVERY:g} s, each wait overshooting by {OVERSHOOT:g} s, took {clock.now:.3f} s"
        f" of the clock: the pace is {paced:.3f} s, so the overshoots were added to the transfer")
