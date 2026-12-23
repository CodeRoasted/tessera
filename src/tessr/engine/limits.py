"""An engine out of descriptors, threads, processes or disk space (AC-244): which OS refusal is a limit, how the
engine names it in its log and in `E-ENGINE-EXHAUSTED`, and the next step on each OS. A limit is never a defect: it is
answered as the resource it lacks, never `E-ENGINE-INTERNAL`."""

from __future__ import annotations

import errno
import os
import sys
import threading
import time
from dataclasses import dataclass, field

from .. import quantity
from ..foundation.gitio import SpawnRefused

if os.name != "nt":
    import resource

DESCRIPTORS = "descriptors"
THREADS = "threads"
PROCESSES = "processes"
DISK = "disk space"
RESOURCES = (DESCRIPTORS, THREADS, PROCESSES, DISK)
LINE_SECONDS = 60.0
"""Two lines about a shortage are never less than this apart, but an accepting-again line after its own out-of line
(one line about a shortage a minute)."""

_DESCRIPTOR_ERRNOS = {errno.EMFILE, errno.ENFILE}
_PROCESS_ERRNOS = {errno.EAGAIN, errno.ENOMEM}
_DISK_ERRNOS = {errno.ENOSPC, errno.EDQUOT}
_WINDOWS_DISK = {112: "ERROR_DISK_FULL", 39: "ERROR_HANDLE_DISK_FULL"}
_WINDOWS_DESCRIPTORS = {4: "ERROR_TOO_MANY_OPEN_FILES", 10024: "WSAEMFILE"}
_WINDOWS_PROCESSES = {1450: "ERROR_NO_SYSTEM_RESOURCES", 8: "ERROR_NOT_ENOUGH_MEMORY"}
_NO_THREAD = "can't start new thread"


@dataclass(frozen=True)
class Refusal:
    """The OS refused the engine a resource: which (`DESCRIPTORS`, `THREADS`, `PROCESSES`, `DISK`), the error as the OS
    reported it, its name (`EMFILE`, `WSAEMFILE`, `can't start new thread`), and for `DISK` the file with no room, None
    where the error names none."""

    resource: str
    error: str
    name: str
    file: str | None = None


def _of_os_error(exc: OSError, spawning: bool) -> Refusal | None:
    winerror = getattr(exc, "winerror", None)
    if winerror in _WINDOWS_DESCRIPTORS:
        return Refusal(DESCRIPTORS, str(exc), _WINDOWS_DESCRIPTORS[winerror])
    if spawning and winerror in _WINDOWS_PROCESSES:
        return Refusal(PROCESSES, str(exc), _WINDOWS_PROCESSES[winerror])
    if winerror in _WINDOWS_DISK or exc.errno in _DISK_ERRNOS:
        return Refusal(DISK, exc.strerror, _WINDOWS_DISK.get(winerror) or errno.errorcode[exc.errno], exc.filename)
    if exc.errno in _DESCRIPTOR_ERRNOS:
        return Refusal(DESCRIPTORS, str(exc), errno.errorcode[exc.errno])
    if spawning and exc.errno in _PROCESS_ERRNOS:
        return Refusal(PROCESSES, str(exc), errno.errorcode[exc.errno])
    return None


def refusal(exc: BaseException | None) -> Refusal | None:
    """The limit `exc` is, or one it was raised from (its cause or context, followed to the first), else None: a
    descriptor refused anywhere (`EMFILE`, `ENFILE`; on Windows `WSAEMFILE` or `ERROR_TOO_MANY_OPEN_FILES`), a git
    process refused at its start (`SpawnRefused`: `EAGAIN`, `ENOMEM`; on Windows `ERROR_NO_SYSTEM_RESOURCES`,
    `ERROR_NOT_ENOUGH_MEMORY`), a thread that could not start, or a disk with no room for a file (`ENOSPC`, `EDQUOT`; on
    Windows `ERROR_DISK_FULL` or `ERROR_HANDLE_DISK_FULL`)."""
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, SpawnRefused):
            found = _of_os_error(exc.error, spawning=True)
            if found is not None:
                return found
        elif isinstance(exc, OSError):
            found = _of_os_error(exc, spawning=False)
            if found is not None:
                return found
        elif isinstance(exc, RuntimeError) and str(exc) == _NO_THREAD:
            return Refusal(THREADS, str(exc), _NO_THREAD)
        exc = exc.__cause__ or exc.__context__
    return None


def limits() -> str:
    """The engine's limits as its log and `E-ENGINE-EXHAUSTED` name them: the open-file limit, soft and hard, and the
    threads it runs; on Windows, where no open-file limit is read, the threads alone."""
    threads = quantity(threading.active_count(), "thread", "threads")
    if os.name == "nt":
        return threads
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    return f"open-file limit {_limit(soft)}, hard {_limit(hard)}; {threads}"


def _limit(value: int) -> str:
    return "unlimited" if value == resource.RLIM_INFINITY else str(value)


def disk_step(resend: bool, path: str) -> str:
    """`E-ENGINE-EXHAUSTED`'s `next` for the file `path` the disk had no room for (`next_step`'s `resend`), one text on
    every OS."""
    then = "send the request again" if resend else "read the state before sending it again: tessr status && git status"
    return f"free space on the disk that holds {path}, then {then}"


def next_step(resend: bool) -> str:
    """`E-ENGINE-EXHAUSTED`'s `next` on this OS (ADR-26.2.24.7, rows 22 and 23, `E-ENGINE-EXHAUSTED` in full):
    free or raise the limits, each route naming the request sent again last in its words, before its command, when it
    was a read or refused before its operation began (`resend`); else, for a side effect whose operation had begun,
    the routes, then the reading of the state before it is sent again."""
    if os.name == "nt":
        if resend:
            return ("if a process you started holds the engine's connections: end it, then send the request again; "
                    "if none does: stop the engine, then send the request again: tessr system engine stop")
        return ("if a process you started holds the engine's connections: end it; if none does: tessr system engine "
                "stop; then read the state before sending it again: tessr status && git status")
    if resend:
        return ("if a process you started holds the engine's connections: end it, then send the request again; if "
                "none does: raise the shell's limits with ulimit -n and ulimit -u, stop the engine so its next start "
                "inherits them, then send the request again: tessr system engine stop")
    return ("if a process you started holds the engine's connections: end it; if none does: raise the shell's limits "
            "with ulimit -n and ulimit -u, then stop the engine so its next start inherits them: tessr system engine "
            "stop; then read the state before sending it again: tessr status && git status")


@dataclass
class _Shortage:
    """One shortage at one point (an `accept`, a connection's thread): when it began, its refusals, and whether its
    out-of line was written."""

    began: float
    written: bool
    refused: int = 0


@dataclass
class _Tally:
    """The shortages begun since the last line about a shortage that wrote no line of their own, their refusals, and
    the resources they were short of."""

    shortages: int = 0
    refused: int = 0
    resources: set[str] = field(default_factory=set)


class Shortages:
    """The engine's shortages and their lines (one line about a shortage a minute). A shortage at a point runs
    from a refusal there to the next success there (`refused`, `succeeded`). One that begins at least `LINE_SECONDS`
    after the last line about a shortage writes the out-of line at its first refusal and the accepting-again line at its
    end; any other is counted, it and its refusals, and the count is written by `watch` at its first call at least
    `LINE_SECONDS` after the last line about a shortage, while it is not zero. Called from the serving thread, a
    connection's head reader and the watch thread, under one lock."""

    def __init__(self, retry_seconds: float):
        self._retry = retry_seconds
        self._lock = threading.Lock()
        self._current: dict[str, _Shortage] = {}
        self._tally = _Tally()
        self._written: float | None = None

    def refused(self, refused: Refusal, at: str) -> None:
        """A connection refused for a limit at `at`."""
        with self._lock:
            now = time.monotonic()
            shortage = self._current.get(at)
            if shortage is None:
                written = self._written is None or now - self._written >= LINE_SECONDS
                shortage = self._current[at] = _Shortage(now, written)
                if written:
                    self._written = now
                    _write(f"out of {refused.resource} ({refused.name}; {limits()}); accepting again every "
                           f"{self._retry * 1000:.0f} ms")
                else:
                    self._tally.shortages += 1
            shortage.refused += 1
            if not shortage.written:
                self._tally.refused += 1
                self._tally.resources.add(refused.resource)

    def succeeded(self, at: str) -> None:
        """What `at` needs was granted: the shortage there, if any, ends."""
        with self._lock:
            shortage = self._current.pop(at, None)
            if shortage is None or not shortage.written:
                return
            now = time.monotonic()
            self._written = now
            _write(f"accepting again after {now - shortage.began:.1f} s, "
                   f"{quantity(shortage.refused, 'connection', 'connections')} refused meanwhile")

    def watch(self) -> None:
        """The count of the shortages that wrote no line, when one is due."""
        with self._lock:
            now = time.monotonic()
            tally = self._tally
            if self._written is None or not (tally.shortages or tally.refused) or now - self._written < LINE_SECONDS:
                return
            since, self._written, self._tally = now - self._written, now, _Tally()
        short = ", ".join(name for name in RESOURCES if name in tally.resources)
        _write(f"{quantity(tally.shortages, 'more shortage', 'more shortages')} in the last {since:.0f} s, "
               f"{quantity(tally.refused, 'connection', 'connections')} refused in them (out of {short})")


def _write(line: str) -> None:
    print(f"tessr engine {os.getpid()}: {line}", file=sys.stderr, flush=True)
