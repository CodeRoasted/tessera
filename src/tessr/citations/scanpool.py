"""The engine's scan pool (ADR-3.2): the Citation scan of the files no record holds, divided among worker processes,
as many as the attribution pool has workers, w, never 0. A file's scan record is a pure function of its bytes and of
the scan inputs its key names, so a worker returns the record and the engine alone writes it: no byte of a record or
of a table depends on which worker scanned a file or in what order the workers finished.

The workers are started by forkserver on Linux and by spawn elsewhere, never by fork of the threaded engine. A worker
the OS refuses to start is `SpawnRefused`, as a refused git is (AC-244); a worker that dies breaks the pool, and the
scan it was part of fails (`Lost`). Either way the next scan starts a pool again."""

from __future__ import annotations

import multiprocessing
import multiprocessing.util
import os
import re
import shutil
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from typing import Any

from ..foundation.gitio import SpawnRefused

CHUNKS_PER_WORKER = 4
"""Each scan is cut into this many chunks per worker, so a worker that draws large files does not keep the others
waiting at the end, and each chunk's records reach the engine while the others are scanned."""

Job = tuple[str, bytes]
"""One file to scan: its path and its bytes."""

Inputs = tuple[str, int, str, int, str]
"""The scan inputs every file of one table shares: the token pattern's source and flags, the zero-padded pattern's
source and flags, and the slug policy."""

Result = tuple[dict[str, list[list]], dict[str, Any] | None]
"""One file's scan: its `citations` record and its scope record, None for a file that has none."""


class Lost(Exception):
    """A worker of the pool died during a scan: `scanned` names the paths whose records arrived before it did."""

    def __init__(self, scanned: list[str]):
        super().__init__(f"a scan worker exited after {len(scanned)} files were scanned")
        self.scanned = scanned


SOCKET_PATH_BYTES = 107
"""The longest path an AF_UNIX socket binds to on Linux: `sun_path`'s 108 bytes less its terminating NUL."""

SOCKET_BELOW_BYTES = len("/tessr-scan-4194304-12345678/listener-12345678")
"""What the forkserver's socket path adds below the directory its runtime directory is made in: that directory, named
by the engine's process id, and the listener in it."""

SHORT_BASE = "/tmp"
"""Where the forkserver's runtime directory is made when the temporary directory is too long for its socket."""


def _forkserver_directory() -> None:
    """Before Python 3.14, the forkserver binds its AF_UNIX socket under the temporary directory whatever its length, and
    fails `AF_UNIX path too long` under a long `TMPDIR`: CPython issue gh-132124, fixed by its PR 134085 in 3.14 (and
    backported to 3.13), which falls back to a short directory. This is that fallback, for the Pythons before 3.14 alone:
    this process's multiprocessing runtime directory, where the forkserver's socket is made, is made once, mode 0700,
    under the temporary directory when the socket's path fits `SOCKET_PATH_BYTES`, else under `SHORT_BASE`, named by the
    process id (`tessr-scan-<pid>-`), and removed at the process's exit. Python 3.12 and 3.13 read it from the
    process's configuration, where their own `get_temp_dir` would put it."""
    if sys.version_info >= (3, 14):
        return
    config = multiprocessing.process.current_process()._config
    if config.get("tempdir") is not None:
        return
    base = tempfile.gettempdir()
    if len(os.fsencode(base)) + SOCKET_BELOW_BYTES > SOCKET_PATH_BYTES:
        base = SHORT_BASE
    directory = tempfile.mkdtemp(prefix=f"tessr-scan-{os.getpid()}-", dir=base)
    os.chmod(directory, 0o700)
    multiprocessing.util.Finalize(None, shutil.rmtree, args=(directory, True), exitpriority=-100)
    config["tempdir"] = directory


def _context() -> multiprocessing.context.BaseContext:
    if sys.platform == "linux":
        _forkserver_directory()
        context = multiprocessing.get_context("forkserver")
        context.set_forkserver_preload([__name__, "tessr.citations.citations"])
        return context
    return multiprocessing.get_context("spawn")


def _scan_chunk(inputs: Inputs, chunk: list[Job]) -> list[Result]:
    """In a worker: each file's scan, in the order of `chunk`."""
    from .citations import _scan_record

    source, flags, padded_source, padded_flags, slugs = inputs
    pattern, padded = re.compile(source, flags), re.compile(padded_source, padded_flags)
    return [_scan_record(path, data, pattern, padded, slugs) for path, data in chunk]


def _ready() -> None:
    """In a worker: nothing, once the scan's module is imported; what `ScanPool.start` sends each worker."""
    from . import citations  # noqa: F401


class ScanPool:
    """The pool of one process: its size, and its executor once a scan or `start` has needed one."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._workers = 0
        self._executor: ProcessPoolExecutor | None = None

    @property
    def workers(self) -> int:
        return self._workers

    def size(self, workers: int) -> None:
        """At most `workers` processes scan from the next scan on; a pool started at another size is ended first."""
        if workers < 1:
            raise ValueError(f"the scan pool needs at least one worker, not {workers}")
        with self._lock:
            if workers == self._workers:
                return
            self._workers = workers
            executor, self._executor = self._executor, None
        if executor is not None:
            executor.shutdown(wait=True, cancel_futures=True)

    def start(self) -> None:
        """Every worker started and its scan module imported, so that the first scan pays neither: what the engine
        does at its start."""
        executor = self._running()
        try:
            futures = [self._submit(executor, _ready) for _ in range(self._workers)]
            for future in futures:
                future.result()
        except BrokenProcessPool:
            self._broken(executor)
            raise

    def end(self) -> None:
        """Every worker ended and joined; the size is kept, and a later scan starts the pool again."""
        with self._lock:
            executor, self._executor = self._executor, None
        if executor is not None:
            executor.shutdown(wait=True, cancel_futures=True)

    def _running(self) -> ProcessPoolExecutor:
        with self._lock:
            if self._workers < 1:
                raise RuntimeError("the scan pool was never sized: the engine sizes it at start")
            if self._executor is None:
                self._executor = ProcessPoolExecutor(self._workers, mp_context=_context())
            return self._executor

    def _submit(self, executor: ProcessPoolExecutor, task: Callable[..., Any], *args: Any) -> Future[Any]:
        """`task` submitted; a worker it starts that the OS refuses (`OSError`) ends the pool and is `SpawnRefused`."""
        try:
            return executor.submit(task, *args)
        except OSError as exc:
            self._broken(executor)
            raise SpawnRefused(exc) from exc

    def _broken(self, executor: ProcessPoolExecutor) -> None:
        with self._lock:
            if self._executor is executor:
                self._executor = None
        executor.shutdown(wait=False, cancel_futures=True)

    def scan(self, inputs: Inputs, jobs: list[Job], between: Callable[[], None] | None = None
             ) -> Iterator[tuple[str, Result]]:
        """Each job's path and scan, chunk by chunk in the order the chunks finish. `between`, when given, runs
        before each one is yielded. Raises `Lost`, naming the paths already yielded, when a worker dies."""
        if not jobs:
            return
        executor = self._running()
        size = -(-len(jobs) // (self._workers * CHUNKS_PER_WORKER))
        chunks = [jobs[start:start + size] for start in range(0, len(jobs), size)]
        scanned: list[str] = []
        pending: dict[Future[Any], list[Job]] = {}
        try:
            for chunk in chunks:
                pending[self._submit(executor, _scan_chunk, inputs, chunk)] = chunk
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    chunk = pending.pop(future)
                    for (path, _), result in zip(chunk, future.result()):
                        if between is not None:
                            between()
                        scanned.append(path)
                        yield path, result
        except BrokenProcessPool:
            self._broken(executor)
            raise Lost(scanned) from None
        finally:
            for future in pending:
                future.cancel()


class InFlight:
    """The scans running in this process, by their record's key: a read that needs a record another read is deriving
    waits for that one (`claim`) and never scans the file a second time (ADR-3.2)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running: dict[str, threading.Event] = {}

    def claim(self, keys: list[str]) -> tuple[list[str], list[threading.Event]]:
        """Of `keys`, those now this caller's to derive, and the ends of those another caller derives."""
        own: list[str] = []
        others: list[threading.Event] = []
        with self._lock:
            for key in keys:
                running = self._running.get(key)
                if running is None:
                    self._running[key] = threading.Event()
                    own.append(key)
                else:
                    others.append(running)
        return own, others

    def release(self, keys: list[str]) -> None:
        """`keys`, claimed by this caller, derived or given up: whoever waits on them reads the index again."""
        with self._lock:
            ended = [self._running.pop(key) for key in keys]
        for event in ended:
            event.set()


POOL = ScanPool()
"""The scan pool of this process: the engine's service sizes it at its start, as it sizes the attribution pool."""

IN_FLIGHT = InFlight()
"""The scans running in this process, every table's."""
