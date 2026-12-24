"""What a command reads of a clone's files, and of the folders beside them (ADR-3.2.2, "Another account"): the one way to
look at a path or to read it, as `runtime` holds the one way to write.

An account that is not root reads by path, links followed, as `pathlib` does. Only a link that leads the configuration,
or another file that a command looks for by its name, out of the clone is refused (`held`, `leads_to_file`). Root names each file from the folders that it
opened (`opened.spot`), since another account can put a link there between a look and a read:

- a look (`is_file`, `is_folder`, `exists`, `is_link`, `stands`, `seen`) never leaves the clone. A link is a link, neither a
  file nor a folder, and nothing stands below one, as git says of a working tree;
- a read (`content`, `text`, `held`, `names`, `walk`) judges what it has opened, and refuses a link, and a file that the
  clone's account may not read (`opened.Misplaced`). So do `regular`, for a folder on the way, and `leads_to_file`, whose
  answer says that a project has no document or no configuration. A refused read ends its request, whatever the code that
  asked makes of the refusal (`gitio.refused_read`).

So a look decides what a command does, and never what it may read."""
from __future__ import annotations

import contextvars
import io
import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar

from .environment import may
from .errors import TesseraError
from .opened import Foldered, Misplaced, is_root, leads_out, linked, read, spot, spot_in, stream_at

Name = str | bytes | os.PathLike[str]
T = TypeVar("T")


_TOLD: contextvars.ContextVar[Callable[[Misplaced], TesseraError] | None] = contextvars.ContextVar("told", default=None)


@contextmanager
def told_as(told: Callable[[Misplaced], TesseraError]) -> Iterator[None]:
    """Within it, a file that the command may not read or write is refused as `told` says: once a number is granted, a refusal
    that says to run the command again would take a second one."""
    held = _TOLD.set(told)
    try:
        yield
    except Misplaced as refusal:
        raise told(refusal) from None
    finally:
        _TOLD.reset(held)


def _read(read: Callable[[], T]) -> T:
    """What `read` answers, a read of root's, whose refusal ends the request."""
    try:
        return read()
    except Misplaced as refusal:
        told = _TOLD.get()
        raise (_ended(refusal) if told is None else told(refusal)) from None


def _ended(refusal: TesseraError) -> TesseraError:
    from .gitio import refused_read  # a refusal's alone

    return refused_read(refusal)


def _within(path: Name) -> None:
    """For an account that is not root, `path` refused where a link leads it out of the clone that it lies in: a commit can
    hold such a link, and what the file that it names holds would be shown as the clone's own. A link below `.git`, which
    no commit holds, is the account's own, and so is a path in no clone."""
    whole = os.path.abspath(os.fsdecode(path))
    real = os.path.realpath(whole)
    if real == whole:
        return
    top = next((folder for folder in Path(whole).parents if os.path.lexists(folder / ".git")), None)
    if top is None or ".git" in Path(whole).relative_to(top).parts:
        return
    if not Path(real).is_relative_to(os.path.realpath(top)):
        raise _ended(leads_out(whole))


def seen(path: Name) -> os.stat_result | None:
    """What stands at `path`; None where nothing does."""
    try:
        if not is_root():
            return os.stat(path)
        with spot(path) as at:
            return at.stat()
    except (FileNotFoundError, NotADirectoryError, Misplaced):
        return None


def standing(path: Name) -> int:
    """For root, the mode of what stands at `path`, a link itself; 0 where nothing does."""
    found = seen(path)
    return 0 if found is None else found.st_mode


def is_file(path: Name) -> bool:
    return stat.S_ISREG(standing(path)) if is_root() else Path(path).is_file()


def is_folder(path: Name) -> bool:
    return stat.S_ISDIR(standing(path)) if is_root() else Path(path).is_dir()


def exists(path: Name) -> bool:
    return standing(path) != 0 if is_root() else Path(path).exists()


def is_link(path: Name) -> bool:
    return stat.S_ISLNK(standing(path)) if is_root() else Path(path).is_symlink()


def refuse_link(path: Name, kind: str) -> None:
    """Root's command refused where a link stands at `path`, the place of a `kind`."""
    if is_root() and is_link(path):
        raise _ended(linked(os.fsdecode(path), kind))


def stands(path: Name) -> bool:
    """Whether anything stands at `path`, a link that leads nowhere included."""
    return standing(path) != 0 if is_root() else os.path.lexists(path)


def regular(path: Name) -> bool:
    """Whether a regular file stands at `path`, and no link to one: a document of the working tree. For root, a link in the
    place of a folder on the way is refused, since the documents below it would else be judged as deleted."""
    if not is_root():
        return Path(path).is_file() and not Path(path).is_symlink()

    def found() -> os.stat_result | None:
        with spot(path) as at:
            return at.stat()

    try:
        there = _read(found)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return there is not None and stat.S_ISREG(there.st_mode)


def leads_to_file(path: Name) -> bool:
    """Whether opening `path`, symbolic links followed, reaches a regular file: `Path.is_file()`, less one refusal. On
    Windows a symbolic link made for a file whose target is a directory is refused its stat (`PermissionError
    [WinError 5]`) instead of answered with the directory's; it leads to a directory, so to no file. Every other
    refusal is raised, as `Path.is_file()` raises it. Root follows none: a link is refused, never read as no file."""
    if is_root():
        return held(path) is not None
    _within(path)
    try:
        return Path(path).is_file()
    except PermissionError:
        if os.name == "nt" and os.path.islink(path) and os.path.isdir(os.path.realpath(path)):
            return False
        raise


def runs(path: Name) -> bool:
    """Whether the file `path` may be executed: for root, by its mode, as the system lets root."""
    return standing(path) & 0o111 != 0 if is_root() else may(path, os.X_OK)


def content(path: Name) -> bytes:
    """The bytes of the file `path`."""
    if not is_root():
        with open(path, "rb") as file:
            return file.read()
    return _read(lambda: read(path)[0])


def text(path: Name, errors: str = "strict") -> str:
    """The file `path` as Python reads a text: each line ending as LF."""
    return io.TextIOWrapper(io.BytesIO(content(path)), "utf-8", errors).read()


def held(path: Name) -> bytes | None:
    """The bytes of the file `path`, None where no file stands there: an answer, such as that no Move is recorded. So for root
    a link is refused, and no file is looked for before it is read."""
    if not is_root():
        _within(path)
        return Path(path).read_bytes() if Path(path).is_file() else None

    def file() -> bytes | None:
        try:
            return read(path)[0]
        except (FileNotFoundError, NotADirectoryError, Foldered):
            return None

    return _read(file)


def content_in(folder: Path, path: str) -> bytes:
    """The bytes of the file `path` of `folder`, another clone that the configuration names."""
    with spot_in(folder, path) as at, stream_at(at) as file:
        return file.read()


def target(path: Name) -> str:
    """What the link `path` names."""
    with spot(path) as at:
        return os.readlink(path if at.folder is None else at.name, dir_fd=at.folder)


def names(folder: Name) -> list[str]:
    """The names in `folder`; none where no folder stands."""
    def listed() -> list[str]:
        with spot(os.path.join(folder, "any")) as at:
            return os.listdir(folder if at.folder is None else at.folder)

    try:
        return _read(listed) if is_root() else os.listdir(folder)
    except (FileNotFoundError, NotADirectoryError):
        return []


def walk(folder: Name) -> Iterator[tuple[Path, list[str], list[str]]]:
    """`folder` and each folder below it, no link followed, with the names of its folders and of what else it holds."""
    if not is_root():
        yield from ((Path(below), folders, files) for below, folders, files in os.walk(folder))
        return
    if not is_folder(folder):
        return
    with spot(os.path.join(folder, "any")) as at:
        if at.folder is None:
            yield from ((Path(below), folders, files) for below, folders, files in os.walk(folder))
            return
        for below, folders, files, _ in os.fwalk(".", dir_fd=at.folder):
            yield Path(folder, below), folders, files
