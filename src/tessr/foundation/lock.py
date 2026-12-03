"""The engine lock, the liveness truth of a clone's engine (ADR-3.2): an exclusive, non-blocking OS lock on one open
file, released by the OS when its process dies. `fcntl.flock` on POSIX; on Windows `msvcrt.locking` of the file's
byte at offset 2**30, which the OS releases with the process's handles."""

from __future__ import annotations

import errno
import os
from collections.abc import Iterator
from contextlib import contextmanager

from .runtime import BINARY

if os.name == "nt":
    import msvcrt

    _HELD = frozenset({errno.EACCES, errno.EDEADLK})
    _REGION = 1 << 30
    """The byte `msvcrt.locking` locks: far past the end of any lock or log file, so the lock never refuses a reader
    of the file's own bytes (a lock on byte 0 makes every read of the file fail with EACCES while it is held)."""

    def try_lock(fd: int) -> bool:
        """Lock `fd` exclusively without waiting; False when another open file holds the lock."""
        os.lseek(fd, _REGION, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            if exc.errno in _HELD:
                return False
            raise
        return True

    def unlock(fd: int) -> None:
        os.lseek(fd, _REGION, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

    def wait_lock(fd: int) -> None:
        """Lock `fd` exclusively, waiting while another open file holds it (`LK_LOCK` tries for about 10 s, then
        again)."""
        while True:
            os.lseek(fd, _REGION, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                return
            except OSError as exc:
                if exc.errno not in _HELD:
                    raise
else:
    import fcntl

    def try_lock(fd: int) -> bool:
        """Lock `fd` exclusively without waiting; False when another open file holds the lock."""
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True

    def unlock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)

    def wait_lock(fd: int) -> None:
        """Lock `fd` exclusively, waiting while another open file holds it."""
        fcntl.flock(fd, fcntl.LOCK_EX)


@contextmanager
def exclusive(fd: int) -> Iterator[None]:
    """`fd` locked exclusively for the block, waiting for it: what makes one append to a file shared by processes whole
    where the OS does not (the MCP call log on Windows, whose O_APPEND is the C runtime seeking before each write)."""
    wait_lock(fd)
    try:
        yield
    finally:
        unlock(fd)


def open_lock(path) -> int:
    """The lock file's descriptor, the file created owner-readable when absent."""
    return os.open(path, os.O_RDWR | os.O_CREAT | BINARY, 0o600)


def held(path) -> bool:
    """Whether a live process holds the lock at `path`: taking it and letting it go at once tells."""
    fd = open_lock(path)
    try:
        if not try_lock(fd):
            return True
        unlock(fd)
        return False
    finally:
        os.close(fd)
