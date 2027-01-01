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
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

from ..foundation import environment as environments
from ..foundation.gitio import SpawnRefused
from ..foundation.leftout import Failure, failure_of
from ..foundation.runtime import Scratch, discard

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


def attempted(task: Callable[..., Any], *args: Any) -> Any:
    """What `task` derives of one file, or its `Failure`: the other files of its chunk are read all the same
    (ADR-40.2.5)."""
    try:
        return task(*args)
    except Exception as exc:
        failure = failure_of(exc)
        if failure is None:
            raise
        return failure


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
    base = environments.system_temporary_folder()
    if len(os.fsencode(base)) + SOCKET_BELOW_BYTES > SOCKET_PATH_BYTES:
        base = SHORT_BASE
    directory = tempfile.mkdtemp(prefix=f"tessr-scan-{os.getpid()}-", dir=base)
    os.chmod(directory, 0o700)
    multiprocessing.util.Finalize(None, discard, args=(Scratch(Path(directory)),), exitpriority=-100)
    config["tempdir"] = directory


def _context() -> multiprocessing.context.BaseContext:
    if sys.platform == "linux":
        _forkserver_directory()
        context = multiprocessing.get_context("forkserver")
        context.set_forkserver_preload([__name__, "tessr.citations.citations"])
        return context
    return multiprocessing.get_context("spawn")


def _watching() -> None:
    """In a worker, at its start: a thread that ends the worker once the engine that started it has ended. A worker
    waits for its next task on a queue whose pipe it holds both ends of, so it never reads that the engine is gone;
    an engine that ended without ending its pool (killed, or `os._exit`) would leave its workers, and under forkserver
    the forkserver, whose `alive` pipe each worker holds open, running for good. The engine's own end of the worker's
    parent sentinel (`multiprocessing.parent_process`) closes when the engine ends, however it ends."""
    parent = multiprocessing.parent_process()
    if parent is not None:
        threading.Thread(target=_ended_with, args=(parent,), name="scan-pool-parent", daemon=True).start()


def _ended_with(parent: multiprocessing.process.BaseProcess) -> None:
    parent.join()
    os._exit(1)


def _scan_chunk(inputs: Inputs, chunk: list[Job]) -> list[Result | Failure]:
    """In a worker: each file's scan, in the order of `chunk`."""
    from .citations import _scan_record

    source, flags, padded_source, padded_flags, slugs = inputs
    pattern, padded = re.compile(source, flags), re.compile(padded_source, padded_flags)
    return [attempted(_scan_record, path, data, pattern, padded, slugs) for path, data in chunk]


def _keys_chunk(inputs: tuple[Any, str, list[str], str, Any], chunk: list[tuple[str, bytes]]
                ) -> list[tuple[tuple[str, int | None], ...] | Failure]:
    """In a worker: each version's row keys and numbers, in the order of `chunk` (`rows.row_keys`), never its table."""
    from ..documents.rows import row_keys

    rows, prefix, peers, slugs, former = inputs
    return [attempted(row_keys, data, rows, prefix, peers, slugs, former) for _, data in chunk]


def _nodes_chunk(inputs: None, chunk: list[tuple[str, tuple[bytes, str, Any, str, bool]]]
                 ) -> list[dict[str, Any] | Failure]:
    """In a worker: each document's or row's `nodes` record, its address table, in the order of `chunk`
    (`index.address_value`)."""
    from ..registries.index import address_value

    return [attempted(address_value, *job) for _, job in chunk]


class ScanPool:
    """The pool of one process: its size, and its executor once a derivation has needed one."""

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
                self._executor = ProcessPoolExecutor(self._workers, mp_context=_context(), initializer=_watching)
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

    def scan(self, inputs: Inputs, jobs: list[Job]) -> Iterator[tuple[str, Result | Failure]]:
        """Each file's path and scan (`derive` of `_scan_chunk`)."""
        return self.derive(_scan_chunk, inputs, jobs)

    def derive(self, task: Callable[[Any, list[tuple[str, Any]]], list[Any]], inputs: Any, jobs: list[tuple[str, Any]]
               ) -> Iterator[tuple[str, Any]]:
        """Each job's name and what `task` derived of it in a worker, chunk by chunk in the order the chunks finish,
        `inputs` shared by every job. Raises `Lost`, naming the jobs already yielded, when a worker dies."""
        if not jobs:
            return
        executor = self._running()
        size = -(-len(jobs) // (self._workers * CHUNKS_PER_WORKER))
        chunks = [jobs[start:start + size] for start in range(0, len(jobs), size)]
        derived: list[str] = []
        pending: dict[Future[Any], list[tuple[str, Any]]] = {}
        try:
            for chunk in chunks:
                pending[self._submit(executor, task, inputs, chunk)] = chunk
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    chunk = pending.pop(future)
                    for (name, _), result in zip(chunk, future.result()):
                        derived.append(name)
                        yield name, result
        except BrokenProcessPool:
            self._broken(executor)
            raise Lost(derived) from None
        finally:
            for future in pending:
                future.cancel()


POOL = ScanPool()
"""The scan pool of this process: the engine's service sizes it at its start, as it sizes the attribution pool."""
