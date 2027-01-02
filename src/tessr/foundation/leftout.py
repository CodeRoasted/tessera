"""A file that a reader fails on (ADR-40.2.5): the failure is that file's, never the request's.

What reads a file wraps itself, so that no caller has to know: `reading` says the failure where it happens, for the
request (`Left`), and then gives nothing of the file, or refuses the request (`Unread`). Whose file it is decides:

- **a file of the judged tree** is left out by a read, and refuses any other request: a command that rewrites files or
  grants a number would leave a dead id in it;
- **an older version**, one of a commit that the judged tree is only compared with (`of`, `older`), refuses nothing,
  since nobody can edit history, except where numbers are given by what history states (`needed`).

What is a file's failure (`failure_of`): any `Exception` a reader raises of the text it was given, a defect nobody has
met. Never a refusal (`TesseraError`, a git object that cannot be read among them), a lack of memory, an error of the
system, a refused process or a refused thread, which say nothing of the file, nor what one of them caused inside the
reader; nor an interrupt, which is no `Exception`. Each is the request's own."""

from __future__ import annotations

import contextlib
import functools
import hashlib
import sys
import traceback
from collections.abc import Callable, Iterable, Iterator
from contextvars import ContextVar
from typing import Any, NamedTuple

from .errors import Diagnostic, TesseraError, branch_in_next, file_in_next, unrepeated

REASON_CHARACTERS = 200
"""The most of a failure's own words a finding quotes: they can hold a text of any length, the file's among them."""
NO_THREAD = "can't start new thread"
"""What Python says, in a `RuntimeError`, where the system gives it no thread."""
IN_NAME = "/"
"""The commit of a read of many older versions as one tree, each file named `<commit>/<path>`."""
SHORT = 12
"""How many characters of a commit's id a message shows."""


class Place(NamedTuple):
    """A file: its path, that of a Scope's file led by the Scope, and the commit of an older version, else None."""

    path: str
    commit: str | None = None

    def __str__(self) -> str:
        return self.path if self.commit is None else f"{self.path} at {self.commit[:SHORT]}"


class Failure(NamedTuple):
    """Why a file was not read, as a worker of the scan pool sends it: the exception in one line, and its trace; and the
    digest of the bytes, by which an older version that the judged tree still holds is known."""

    reason: str
    trace: str
    digest: str | None = None


class Unread(TesseraError):
    """The refusal of a request that needs files Tessera failed to read, one finding a file, in path order."""

    def __init__(self, files: dict[Place, Failure], found: Diagnostic | None = None):
        self.files = files
        every = [found] if found is not None else findings({str(place): failure for place, failure in files.items()})
        super().__init__(every[0] if len(every) == 1 else every)


class Left:
    """Every file a reader failed on in one request; `leaves`, whether the request leaves out one of the judged tree.
    `count` grows at each failure, so that a store sees one met again (`whole`). `shared`, the same of each graph the
    request reads that outlives it: what a graph holds was computed in one request, and is read in others."""

    def __init__(self, leaves: bool = False):
        self.leaves = leaves
        self.count = 0
        self.shared: list[Left] = []
        self._untitled: dict[str, str] = {}
        self._files: dict[Place, Failure] = {}

    def note(self, place: Place, failure: Failure) -> None:
        """Says `failure`; in what outlives the request, only while its object reader has not failed (ADR-29.2.2)."""
        from .gitio import failed

        for left in (self, *(() if failed() else self.shared)):
            left._files.setdefault(place, failure)
            left.count += 1

    def untold(self, entry_id: str, path: str) -> None:
        """Says that a title recorded for `entry_id`, whose file is at `path`, was not compared, its text being in no store of
        this clone (ADR-29.2.5)."""
        for left in (self, *self.shared):
            left._untitled[entry_id] = path
            left.count += 1

    @property
    def untitled(self) -> dict[str, str]:
        """The path of each entry of `untold`, by its id."""
        return {entry_id: path for left in (*self.shared, self) for entry_id, path in left._untitled.copy().items()}

    def every(self) -> dict[Place, Failure]:
        return {place: failure for left in (*self.shared, self) for place, failure in left._files.copy().items()}

    @property
    def files(self) -> dict[Place, Failure]:
        """Each file with why, less an older version whose bytes a file of the judged tree holds: that file is said."""
        every = self.every()
        judged = {failure.digest for place, failure in every.items() if place.commit is None} - {None}
        return {place: failure for place, failure in every.items()
                if place.commit is None or failure.digest not in judged}


class _Reading(NamedTuple):
    """What a read is of: the Scope whose repository it is, `<scope>::`, empty for this one; the commit of the older
    tree it reads, None for the judged one; and whether it gives numbers (`giving`)."""

    scope: str = ""
    commit: str | None = None
    gives: bool = False


_LEFT: ContextVar[Left | None] = ContextVar("tessr-left", default=None)
_READING: ContextVar[_Reading] = ContextVar("tessr-reading", default=_Reading())


def failure_of(exc: Exception, handled: BaseException | None = None) -> Failure | None:
    """`exc` as the failure of the file being read, None when it is the request's. `handled`, what an outer frame was
    handling when the read began: Python gives it as the context of whatever is raised meanwhile, and it caused none."""
    from .gitio import SpawnRefused

    cause: BaseException | None = exc
    seen = {id(handled)}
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


def digest(data: bytes | None) -> str | None:
    return None if data is None else hashlib.sha256(data).hexdigest()


Found = Callable[[], "tuple[str, str] | None"]
"""What finds the path and the commit of an older version, asked only where a reader failed on it; None where no commit
holds it."""


def _said(path: str, commit: str | None, failure: Failure) -> Unread:
    """The failure to read `path` said for the request, and its refusal."""
    now = _READING.get()
    commit = commit or now.commit
    if commit == IN_NAME:
        commit, _, path = path.partition("/")
    place = Place(now.scope + path, commit)
    left = _LEFT.get()
    if left is not None:
        left.note(place, failure)
    return Unread({place: failure})


def _leaves(place: Place) -> bool:
    """Whether the request goes on without the file at `place`, once the failure is said."""
    left = _LEFT.get()
    return left is not None and (left.leaves or place.commit is not None)


@contextlib.contextmanager
def refusing(path: str, data: bytes | None = None, found: Found | None = None) -> Iterator[None]:
    """A reader of `data`, the file at `path`, or the older version that `found` finds: its failure is said, then raised
    (`Unread`), for the `passing` of what cannot be answered without the file."""
    handled = sys.exc_info()[1]
    try:
        yield
    except Exception as exc:
        failure = failure_of(exc, handled)
        if failure is None:
            raise
        held = found() if found is not None else None
        raise _said(*(held or (path, None)), failure._replace(digest=digest(data))) from exc


@contextlib.contextmanager
def passing() -> Iterator[None]:
    """What is not answered where a file in it was not read, unless that refuses the request."""
    try:
        yield
    except Unread as exc:
        if not all(map(_leaves, exc.files)):
            raise


@contextlib.contextmanager
def reading(path: str, data: bytes | None = None, found: Found | None = None) -> Iterator[None]:
    """`refusing`, left where the reader fails and the request goes on without the file."""
    with passing(), refusing(path, data, found):
        yield


def met(files: dict[str, tuple[Failure, bytes]]) -> None:
    """`files`, each a worker's failure and the bytes it read, as `reading` leaves them or refuses the request."""
    refused = {place: failure for path, (failure, data) in files.items()
               for place in _said(path, None, failure._replace(digest=digest(data))).files if not _leaves(place)}
    if refused:
        raise Unread(refused)


@contextlib.contextmanager
def _as(**changed: Any) -> Iterator[None]:
    token = _READING.set(_READING.get()._replace(**changed))
    try:
        yield
    finally:
        _READING.reset(token)


def older(commit: str) -> contextlib.AbstractContextManager[None]:
    """The read of an older version, that of `commit`."""
    return _as(commit=commit)


def of(tree: Any) -> contextlib.AbstractContextManager[None]:
    """The read of `tree`: an older one where it says so (`Tree.older`), else what is being read already."""
    return contextlib.nullcontext() if tree.older is None else _as(commit=tree.older, scope=tree.scope)


def of_tree(at: int) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """A function whose argument `at` is the tree it reads (`of`)."""
    def wrapped(read: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(read)
        def of_its_tree(*args: Any, **kwargs: Any) -> Any:
            with of(args[at]):
                return read(*args, **kwargs)
        return of_its_tree
    return wrapped


def giving() -> contextlib.AbstractContextManager[None]:
    """The reads that say which numbers a command may give: starting a Ledger, resetting one, giving a number."""
    return _as(gives=True)


def needed(versions: list[Place], following: Callable[[Place], tuple[str, str]]) -> None:
    """Refuses what gives numbers (`giving`) by what `versions` state, older versions in the order of their commits, at the
    newest that a reader failed on: a number that it alone states could be given again. `following` gives what its
    `found` adds and its `next`. Any other read goes on."""
    left = _LEFT.get()
    if left is None or not _READING.get().gives:
        return
    unread = left.every()
    for place in reversed(versions):
        if place in unread:
            added, after = following(place)
            raise Unread({place: unread[place]}, Diagnostic(
                "E-ENGINE-INTERNAL", str(place), "the engine failed unexpectedly while it read this version",
                "the version read", f"a failure in a read, which changed nothing: {unread[place].reason}{added}", after))


def reads_on(place: Place, branch: str) -> tuple[str, str]:
    """What follows a version at the tip of `branch`, which a later commit can replace (`needed`)."""
    return (unrepeated(branch, "; the branch is"), f"commit a version of {file_in_next(place.path)} that reads on "
            f"{branch_in_next(branch)}, then run the command again")


@contextlib.contextmanager
def request(leaves: bool = False) -> Iterator[Left]:
    """One request, whose every failure to read a file is in what this gives (`Left`)."""
    left = Left(leaves)
    token = _LEFT.set(left)
    try:
        yield left
    finally:
        _LEFT.reset(token)


def untold(entries: Iterable[tuple[str, str]]) -> None:
    """`Left.untold`, of each of `entries`, for the request."""
    left = _LEFT.get()
    for entry_id, path in entries if left is not None else ():
        left.untold(entry_id, path)


def share(left: Left) -> None:
    """The request reads a graph that outlives it, `left` what was not read for it."""
    now = _LEFT.get()
    if now is not None and left not in now.shared:
        now.shared.append(left)


def files() -> dict[str, Failure]:
    """The files of the tree being read that the request has left out so far, by path."""
    left, now = _LEFT.get(), _READING.get()
    every = left.every() if left is not None else {}
    if now.commit == IN_NAME:
        return {f"{place.commit}/{place.path}": failure for place, failure in every.items() if place.commit is not None}
    return {place.path.removeprefix(now.scope): failure for place, failure in every.items()
            if place.commit == now.commit and place.path.startswith(now.scope)}


def again(exc: Unread) -> Unread:
    """`exc`, the failure of a version that is asked for again and not read twice, said for what asks now (`whole`)."""
    left = _LEFT.get()
    for place, failure in exc.files.items() if left is not None else ():
        left.note(place, failure)
    return exc


def older_paths() -> set[str]:
    """The path of each older version that the request has not read so far."""
    left = _LEFT.get()
    return {place.path for place in left.every() if place.commit is not None} if left is not None else set()


def complete() -> bool:
    """Whether the request has read every file so far: what a store that outlives it asks, beside `gitio.failed`."""
    left = _LEFT.get()
    return left is None or not (left.every() or left.untitled)


def whole() -> Callable[[], bool]:
    """Whether every file was read since this call: what a store asks of a value drawn from many."""
    left = _LEFT.get()
    start = left.count if left is not None else 0
    return lambda: left is None or left.count == start


def answering(path: str | None) -> None:
    """A read whose answer is the file at `path`, refused when a reader failed on it."""
    failure = files().get(path) if path is not None else None
    if failure is not None:
        raise Unread({Place(path): failure})
