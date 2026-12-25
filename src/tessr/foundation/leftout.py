"""A file of the Citation scope that a reader fails on (ADR-draft-32c1f8-13.2.5): the failure is that file's, never the
request's. A reader met with one leaves by `reading`, which notes the file for the request that gathers what it leaves
out (`gathering`, a read), and refuses any other request `E-ENGINE-INTERNAL` at the file (`Unread`): a command that
rewrites files or grants a number would leave a dead id in it. So a reader written tomorrow refuses until its caller
says otherwise.

What is a file's failure (`failure_of`): any `Exception` a reader raises of the text it was given, a defect nobody has
met. Never a refusal (`TesseraError`, a git object that cannot be read among them), a lack of memory, an error of the
system, a refused process or a refused thread, which say nothing of the file, nor what any of them caused; nor an
interrupt, which is no `Exception`. Each is the request's own."""

from __future__ import annotations

import contextlib
import os
import sys
import threading
import traceback
from collections.abc import Iterator
from contextvars import ContextVar
from typing import NamedTuple

from .errors import Diagnostic, TesseraError

REASON_CHARACTERS = 200
"""The most of a failure's own words a finding quotes: they can hold a text of any length, the file's among them."""
NO_THREAD = "can't start new thread"
"""What Python says, in a `RuntimeError`, where the system gives it no thread."""


class Failure(NamedTuple):
    """Why a file was not read, as a worker of the scan pool sends it: the exception in one line, and its trace."""

    reason: str
    trace: str


class Unread(TesseraError):
    """The refusal of a request that needs files Tessera failed to read, one finding a file, in path order."""

    def __init__(self, files: dict[str, Failure]):
        self.files = files
        found = findings(files)
        super().__init__(found[0] if len(found) == 1 else found)


class Gathered:
    """What one read leaves out, `files`, each with why; and `met`, every file a reader failed on, those of a tree the
    read only compares with too (`gathering`)."""

    def __init__(self) -> None:
        self.files: dict[str, Failure] = {}
        self.met: dict[str, Failure] = {}


_GATHERED: ContextVar[tuple[Gathered, ...]] = ContextVar("tessr-unread", default=())
_LOGGED: set[tuple[str, str]] = set()
_LOG_LOCK = threading.Lock()


def failure_of(exc: Exception) -> Failure | None:
    """`exc` as the failure of the file being read, None when it is the request's."""
    from .gitio import SpawnRefused

    cause: BaseException | None = exc
    seen: set[int] = set()
    while cause is not None and id(cause) not in seen:
        if isinstance(cause, (TesseraError, MemoryError, OSError, SpawnRefused)) or str(cause) == NO_THREAD:
            return None
        seen.add(id(cause))
        cause = cause.__cause__ or cause.__context__
    said = " ".join(str(exc).split())
    said = f"{type(exc).__name__}: {said}" if said else type(exc).__name__
    if len(said) > REASON_CHARACTERS:
        said = said[:REASON_CHARACTERS] + "…"
    trace = "".join(traceback.format_exception(exc, limit=-8)).strip().replace("\n", " | ")
    return Failure(said.encode("utf-8", "replace").decode("utf-8"), trace.encode("utf-8", "replace").decode("utf-8"))


def findings(files: dict[str, Failure]) -> list[Diagnostic]:
    """`E-ENGINE-INTERNAL` at each of `files`, in path order."""
    return [Diagnostic("E-ENGINE-INTERNAL", f"{path}:1:1", "the engine failed unexpectedly while it read this file",
                       "the file read", f"a failure in a read, which changed nothing: {files[path].reason}",
                       "report this defect with the engine log", path=path)
            for path in sorted(files, key=lambda path: path.encode("utf-8", "surrogateescape"))]


def met(files: dict[str, Failure]) -> None:
    """`files`, which a reader failed on, noted for the read that gathers them, else refused (`Unread`); each trace is in
    the engine's log once."""
    if not files:
        return
    for path, failure in files.items():
        with _LOG_LOCK:
            told = (path, failure.reason) in _LOGGED
            _LOGGED.add((path, failure.reason))
        if not told:
            print(f"tessr engine {os.getpid()}: failed to read {ascii(path)}: {failure.trace}", file=sys.stderr,
                  flush=True)
    gathered = _GATHERED.get()
    if not gathered:
        raise Unread(files)
    gathered[-1].files.update(files)
    for outer in gathered:
        outer.met.update(files)


@contextlib.contextmanager
def refusing(path: str) -> Iterator[None]:
    """A reader of the file at `path` whose failure its caller answers: raised as `Unread`, for `reading` to note."""
    try:
        yield
    except Exception as exc:
        failure = failure_of(exc)
        if failure is None:
            raise
        raise Unread({path: failure}) from exc


@contextlib.contextmanager
def reading(path: str) -> Iterator[None]:
    """What a read does with the file at `path`: left where a reader fails on it, the file noted (`met`)."""
    try:
        with refusing(path):
            yield
    except Unread as exc:
        met(exc.files)


@contextlib.contextmanager
def gathering() -> Iterator[Gathered]:
    """A read that goes on without the files that fail, and gathers them. Inside another, or in a request that refuses
    them, it is the read of a tree that the judged one is only compared with: its files are its own, and an outer read
    learns only that a reader failed."""
    found = Gathered()
    token = _GATHERED.set((*_GATHERED.get(), found))
    try:
        yield found
    finally:
        _GATHERED.reset(token)


@contextlib.contextmanager
def within(scope: str) -> Iterator[None]:
    """A read of the repository of `scope`: each file of it that a reader fails on is named `<scope>::<path>`."""
    def named(files: dict[str, Failure]) -> dict[str, Failure]:
        return {f"{scope}::{path}": failure for path, failure in files.items()}

    try:
        with gathering() as found:
            yield
    except Unread as exc:
        raise Unread(named(exc.files)) from exc
    met(named(found.files))


def files() -> dict[str, Failure]:
    """The files the current read has left out so far; none in a request that refuses."""
    gathered = _GATHERED.get()
    return gathered[-1].files if gathered else {}


def answering(path: str | None) -> None:
    """A read whose answer is the file at `path`, refused when a reader failed on it."""
    failure = files().get(path) if path is not None else None
    if failure is not None:
        raise Unread({path: failure})
