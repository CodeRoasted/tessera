"""The files that Tessera names itself (ADR-draft-32c1f8-1.2.1): its configuration, its ignore list, its Moves file, the
attributes files, and those that `tessr setup agents` manages. Their names come from this product, neither from git's list
of the tree nor from the person who types the command, so whoever writes a branch can put a link at one, and what the
link's end holds would be shown, or committed, as the clone's own.

Here alone is it decided whether such a file may be read or written: `_end` follows every link of its path, and refuses
(`LeadsOut`) an end outside the working tree or in a git directory, whatever stands there and whether anything does. A
file is then opened at the end so found, never through the link again, and its last name is not followed there; on Linux,
what was opened is asked again before a byte of it is read."""

from __future__ import annotations

import errno
import io
import os
import stat
from pathlib import Path

from .errors import Diagnostic, TesseraError, escaped, operand
from .runtime import BINARY, leads_to_file, remove as _removed, write_atomic, write_new

GIT = ".git"
FOLDER = ".tessera/"
"""The folder whose files are Tessera's own, whatever their names."""
MAX_LINKS = 40
"""How many links `through` follows, as Linux does, so that links in a ring end it."""
_READ = os.O_RDONLY | BINARY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)


class LeadsOut(TesseraError):
    """The refusal of a file whose path ends outside the clone, or in its git directory: `E-ENGINE-UNREACHABLE`."""


def _identity(path: str) -> tuple[int, int] | None:
    """What tells the file or folder at `path` from every other, None where the system gives none: two spellings of one
    folder, on a disk that ignores case, are one folder."""
    try:
        found = os.stat(path)
    except (OSError, ValueError):
        return None
    return (found.st_dev, found.st_ino) if found.st_ino else None


def _line(path: str) -> str | None:
    """The one line of the file `path` of a git directory; None where no file is."""
    try:
        with open(path, "rb") as file:
            return os.fsdecode(file.read()).strip()
    except OSError:
        return None


def _git_folders(root: str) -> list[str]:
    """What holds the git directory of the working tree `root`: its `.git`, and, where that is a file, the folder it names
    and the one that folder shares with the main working tree."""
    pointer = os.path.join(root, GIT)
    found, line = [pointer], _line(pointer)
    if line is not None and line.startswith("gitdir:"):
        folder = os.path.join(root, line.removeprefix("gitdir:").strip())
        shared = _line(os.path.join(folder, "commondir"))
        found += [folder, *([] if shared is None else [os.path.join(folder, shared)])]
    return found


def _within(end: str, root: str) -> bool:
    """Whether `end`, a path with no link left in it, lies in the working tree `root` and in no git directory, one of a
    repository inside it included."""
    top, held = _identity(root), {_identity(folder) for folder in _git_folders(root)} - {None}
    while True:
        found = _identity(end)
        if end == root or found is not None and found == top:
            return True
        above = os.path.dirname(end)
        if os.path.basename(end).casefold() == GIT or found in held or above == end:
            return False
        end = above


def _place(worktree: Path, path: str) -> tuple[str, str, bool]:
    """The working tree with no link in its path, where `path`, relative to it with `/`, ends, and whether it ends there."""
    root = os.path.realpath(worktree)
    plain = os.path.join(root, *path.split("/"))
    end = os.path.realpath(plain)
    return root, end, end == plain or _within(end, root)


def _opened(fd: int) -> str | None:
    """Where the open file `fd` stands, as the system says it; None where it does not say (any but Linux)."""
    try:
        return os.readlink(f"/proc/self/fd/{fd}").removesuffix(" (deleted)")
    except OSError:
        return None


def _refusal(worktree: Path, path: str) -> LeadsOut:
    """Names `path`, the first link on it, and the text of that link, which the tree itself holds. The end of a chain of
    links is not shown: a link outside the clone is the machine's own."""
    parts = path.split("/")
    link = next((at for at in ("/".join(parts[:count]) for count in range(1, len(parts) + 1))
                 if os.path.islink(os.path.join(worktree, at))), path)
    try:
        leads = f"a link to {escaped(os.readlink(os.path.join(worktree, link)))}"
    except OSError:
        leads = "a link"
    kind = "file" if link == path else "folder"
    found = f"{path} is {leads}" if link == path else f"{path} is reached through {link}, {leads}"
    return LeadsOut(Diagnostic(
        "E-ENGINE-UNREACHABLE", path, "a link leads this file out of the clone or into its git directory, so tessr neither reads nor writes it",
        "a file inside the working tree and outside its git directory", found,
        f"make {operand(link)} a {kind} of the clone, not a link, then run the command again"))


def _end(worktree: Path, path: str) -> Path:
    """Where `path` ends, inside the clone; else `LeadsOut`."""
    _, end, inside = _place(worktree, path)
    if not inside:
        raise _refusal(worktree, path)
    return Path(end)


def leads_out(worktree: Path, path: str) -> bool:
    """Whether `path` would be refused, for a caller that says so itself or goes on without the file."""
    return not _place(worktree, path)[2]


def allow(worktree: Path, *paths: str) -> None:
    """Refuse a command before it changes anything, where one of `paths`, which it will read or write, leads out."""
    for path in paths:
        _end(worktree, path)


def below(worktree: Path, git_dir: Path, path: Path) -> list[str]:
    """The name in the working tree of `path`, a hook where git's configuration says that hooks are, when that is a folder
    whose files a branch can hold; none in the git directory or elsewhere, which only the account's own configuration names."""
    if not path.is_relative_to(worktree) or path.is_relative_to(git_dir):
        return []
    return [path.relative_to(worktree).as_posix()]


def is_file(worktree: Path, path: str) -> bool:
    return leads_to_file(_end(worktree, path))


def stands(worktree: Path, path: str) -> bool:
    """Whether a file stands at `path`, or a link that leads out: a door that looks for a clone by its configuration finds it
    either way, and the engine gives the refusal."""
    return leads_out(worktree, path) or is_file(worktree, path)


def held(worktree: Path, path: str) -> bytes | None:
    """The bytes of the file `path`; None where no file stands there."""
    end = _end(worktree, path)
    if not leads_to_file(end):
        return None
    try:
        fd = os.open(end, _READ)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as refusal:
        if refusal.errno in (errno.ELOOP, errno.EMLINK):  # a link put there since `_end` looked
            raise _refusal(worktree, path) from None
        raise
    with open(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        opened = _opened(fd)
        if opened is not None and opened != str(end) and not _within(opened, os.path.realpath(worktree)):
            raise _refusal(worktree, path)  # a folder on the way that became a link since `_end` looked
        return file.read()


def text(worktree: Path, path: str) -> str | None:
    """`held`, as Python reads a text: UTF-8, each line ending as LF."""
    data = held(worktree, path)
    return None if data is None else io.TextIOWrapper(io.BytesIO(data), "utf-8").read()


def _spot(worktree: Path, path: str) -> Path:
    """Where `path` is written, replaced or deleted: its own name, in the folder it is in, that folder's links followed. A link
    at that name is replaced, never followed (ADR-3)."""
    _end(worktree, path)
    folder, _, name = path.rpartition("/")
    return (_end(worktree, folder) if folder else Path(os.path.realpath(worktree))) / name


def write(worktree: Path, path: str, data: bytes, mode: int | None = 0o644) -> None:
    """The file `path` holding `data`, its folders made where they are not there; `mode` None keeps the mode of the file that
    it replaces."""
    spot = _spot(worktree, path)
    if mode is None:
        mode = stat.S_IMODE(spot.stat().st_mode) if spot.exists() else 0o644
    spot.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(spot, data, mode=mode)


def create(worktree: Path, path: str, data: bytes) -> bool:
    """`write_new` at `path`: False, and nothing written, where something stands there."""
    return write_new(_spot(worktree, path), data)


def remove(worktree: Path, path: str) -> None:
    _removed(_spot(worktree, path))


def through(worktree: Path, path: str) -> list[str]:
    """The paths of the working tree that `path` goes through, link after link, down to where it ends; none where no link is on
    it."""
    root, end, _ = _place(worktree, path)
    at = os.path.join(root, *path.split("/"))
    passed: list[str] = []
    if end == at and not os.path.islink(at):
        return passed
    for _ in range(MAX_LINKS):
        at = os.path.join(os.path.realpath(os.path.dirname(at)), os.path.basename(at))
        if at.startswith(root + os.sep):
            passed.append(Path(at).relative_to(root).as_posix())
        if not os.path.islink(at):
            break
        at = os.path.join(os.path.dirname(at), os.readlink(at))
    return passed
