"""The engine lock (ADR-3.2; AC-188): one exclusive OS lock per clone, refused to a second open file while held,
and released by the OS when its holder dies, killed without a chance to unlock, on POSIX and on Windows."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from support.world import SRC, WAIT_SECONDS, within
from tessr.foundation.lock import held, open_lock, try_lock, unlock, wait_lock

HOLDER = ("import sys, time\nfrom tessr.foundation.lock import open_lock, try_lock\n"
          "fd = open_lock(sys.argv[1])\nprint(try_lock(fd), flush=True)\ntime.sleep(600)\n")
RELEASE_SECONDS = 5.0


def test_a_held_lock_refuses_a_second_open_file(tmp_path):
    path = tmp_path / "engine.lock"
    first = open_lock(path)
    second = open_lock(path)
    try:
        assert try_lock(first), "an unheld lock was refused"
        assert not try_lock(second), "a second open file took a held lock"
        assert held(path), "held() reads a held lock as free"
        unlock(first)
        assert not held(path), "held() reads a released lock as held"
        assert try_lock(second), "a released lock was refused"
        unlock(second)
    finally:
        os.close(first)
        os.close(second)


def test_the_os_releases_the_lock_of_a_killed_holder(tmp_path):
    path = tmp_path / "engine.lock"
    holder = subprocess.Popen([sys.executable, "-c", HOLDER, str(path)], env={**os.environ, "PYTHONPATH": str(SRC)},
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        taken = within(holder.stdout.readline, "line from the lock's holder").strip()
        held_by_holder = held(path)
    finally:
        holder.kill()
        _, told = holder.communicate(timeout=WAIT_SECONDS)
    assert taken == b"True", f"the holder did not take the lock: {taken!r} {told!r}"
    assert held_by_holder, "a lock held by a live process reads as free"
    deadline = time.monotonic() + RELEASE_SECONDS
    while held(path) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not held(path), f"the lock of a killed holder was still held {RELEASE_SECONDS:g} s after its death"


WAKE_SECONDS = 0.5
"""How long a waiter may take to hold a lock after its holder lets it go: the OS wakes it at once (`LockFileEx`,
`flock`); a wait that tries once a second (`msvcrt.locking`'s `LK_LOCK`) takes about a second."""
TURNS = 5
"""The turns whose least time is read: the machine's load only adds to one, and a wait that polls is late at each."""


def test_a_waiter_holds_the_lock_as_soon_as_its_holder_lets_it_go(tmp_path):
    took = [_woken_in(tmp_path / "door.log.lock") for _ in range(TURNS)]
    assert min(took) < WAKE_SECONDS, (
        f"the waiter held the lock {', '.join(f'{seconds:.3f}' for seconds in took)} s after its holder let it go, "
        f"{WAKE_SECONDS:g} s at most in one turn of {TURNS}")


def _woken_in(path: Path) -> float:
    """The seconds between the holder's letting go of the lock and the waiter's holding it."""
    holder, waiter = open_lock(path), open_lock(path)
    taken: list[float] = []
    try:
        assert try_lock(holder), "an unheld lock was refused"
        waiting = threading.Thread(target=lambda: (wait_lock(waiter), taken.append(time.monotonic())), daemon=True)
        waiting.start()
        time.sleep(0.2)
        assert not taken, "the waiter took a lock its holder held"
        released = time.monotonic()
        unlock(holder)
        waiting.join(WAIT_SECONDS)
        assert taken, f"the waiter did not hold the lock {WAIT_SECONDS:g} s after its holder let it go"
        unlock(waiter)
        return taken[0] - released
    finally:
        os.close(holder)
        os.close(waiter)
