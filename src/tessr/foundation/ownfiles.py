"""The files that Tessera names itself (ADR-draft-32c1f8-1.2.1): its configuration, its ignore list, its Moves file, the
attributes files, and those that `tessr setup agents` manages. Their names come from this product, neither from git's list
of the tree nor from the person who types the command, so whoever writes a branch can put a link at one, and what the
link's end holds would be shown, or committed, as the clone's own.

Here alone is it decided whether such a file may be read or written: `_end` follows every link of its path, and refuses
(`LeadsOut`) an end outside the working tree or in a git directory, whatever stands there and whether anything does. A
file is then opened at the end so found, never through the link again, and its last name is not followed there. Before a
byte of it is read, the system is asked where the open file stands, or, where it does not say, the path is judged again."""

from __future__ import annotations

import io
import os
import stat
from pathlib import Path

from .errors import Diagnostic, TesseraError, escaped, operand
from .runtime import LINK_MET, UNFOLLOWED, leads_to_file, remove as _removed, write_atomic, write_new

GIT = ".git"
FOLDER = ".tessera/"
"""The folder whose files are Tessera's own, whatever their names."""
MAX_LINKS = 40
"""How many links `through` follows, as Linux does, so that links in a ring end it."""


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


def _git_directory(folder: str) -> bool:
    """Whether `folder` is a git directory, by its name or by what git itself asks of one: its `HEAD`, and its refs or the
    folder that it shares them with. So one of any name is, however git was told of it: `GIT_DIR`, a `.git` file, a bare
    repository."""
    return os.path.basename(folder).casefold() == GIT or os.path.lexists(os.path.join(folder, "HEAD")) and (
        os.path.isdir(os.path.join(folder, "refs")) or os.path.isfile(os.path.join(folder, "commondir")))


def _within(end: str, root: str) -> bool:
    """Whether `end`, a path with no link left in it, lies in the working tree `root` and in no git directory, one of a
    repository inside it included."""
    top = _identity(root)
    while end != root:
        found = _identity(end)
        if found is not None and found == top:
            break
        above = os.path.dirname(end)
        if _git_directory(end) or above == end:
            return False
        end = above
    return True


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


def _name(at: str, root: str) -> str | None:
    """The name in the working tree `root` of `at`, a path with no link left in it: empty for the root itself; None
    outside."""
    top, parts = _identity(root), []
    while at != root:
        found = _identity(at)
        if found is not None and found == top:
            break
        above, part = os.path.split(at)
        if above == at:
            return None
        parts.append(part)
        at = above
    return "/".join(reversed(parts))


def below(worktree: Path, git_dir: Path, path: Path) -> list[str]:
    """The name in the working tree of `path`, an absolute path that the account or its git configuration spells, such as a
    hook's, when a branch can hold what stands there; none in the git directory `git_dir` or elsewhere, which only the
    account names. The path is walked as the system walks it, so `..`, and a link on the way to the clone, count for what
    they name. A link of the tree itself keeps its name, for `_end` to judge; one that leaves the tree before a `..` is the
    name answered."""
    root, store = os.path.realpath(worktree), _identity(str(git_dir))
    at, name, linked, parts = path.anchor, None, False, path.parts[1:]
    if path.is_relative_to(root):
        at, name, parts = root, "", path.relative_to(root).parts
    for part in parts:
        if part == os.pardir:
            end = os.path.realpath(at)
            if name and not _within(end, root):
                return [name]
            at, linked = os.path.dirname(end), False
            name = _name(at, root)
            continue
        at = os.path.join(at, part)
        if name is None:
            at = os.path.realpath(at)
            name = _name(at, root)
            continue
        name = f"{name}/{part}" if name else part
        if name.casefold() == GIT:
            return []
        linked = linked or os.path.islink(at)
        if not linked and store is not None and _identity(at) == store:
            return []
    return [name] if name else []


def is_file(worktree: Path, path: str) -> bool:
    return leads_to_file(_end(worktree, path))


def held(worktree: Path, path: str) -> bytes | None:
    """The bytes of the file `path`; None where no file stands there."""
    end = _end(worktree, path)
    if not leads_to_file(end):
        return None
    try:
        fd = os.open(end, UNFOLLOWED)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as refusal:
        if refusal.errno in LINK_MET:  # a link put there since `_end` looked
            raise _refusal(worktree, path) from None
        raise
    with open(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        opened = _opened(fd)
        if opened is None:
            _end(worktree, path)
        elif opened != str(end) and not _within(opened, os.path.realpath(worktree)):
            raise _refusal(worktree, path)  # a folder on the way that became a link since `_end` looked
        return file.read()


def configured(worktree: Path, git_dir: Path, path: Path) -> bytes | None:
    """The bytes of the file at `path`, as `below` takes it: `held` where a branch can hold it, else as the account's own
    links lead; None where no file stands there."""
    for name in below(worktree, git_dir, path):
        return held(worktree, name)
    return path.read_bytes() if leads_to_file(path) else None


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
