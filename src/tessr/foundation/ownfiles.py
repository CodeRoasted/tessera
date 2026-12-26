"""The files that Tessera names itself (ADR-39.2.1): its configuration, its ignore list, its Moves file, the
attributes files, and those that `tessr setup agents` manages. Their names come from this product, neither from git's list
of the tree nor from the person who types the command, so whoever writes a branch can put a link at one, and what the
link's end holds would be shown, or committed, as the clone's own.

Here alone is it decided whether such a file may be read or written: `_end` follows the links of the folders on its path
(`_walked`, which alone follows one), and refuses (`LeadsOut`) an end outside the working tree or in a git directory,
whatever stands there and whether anything does; and a link in the place of the file itself, wherever that leads
(`_follows`). A file is then opened at the end so found, never through a link of its folders again, and its last name is
not followed there. Before a byte of it is read, the system is asked where the open file stands, or, where it does not
say, the path is judged again.

Every other file of the working tree that a command creates, replaces or deletes goes through here too, whoever named it
(ADR-draft-32c1f8-13.2.6): `_entered` opens the folder it is in, refuses one that leads out, and the file is named from
there."""

from __future__ import annotations

import errno
import io
import os
import stat
from collections.abc import Iterable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import NamedTuple

from . import walk
from .errors import Diagnostic, TesseraError, escaped, operand
from .runtime import LINK_MET, OPEN, UNFOLLOWED, leads_to_file, remove as _removed, rename, write_atomic, write_new

GIT = ".git"
FOLDER = ".tessera/"
"""The folder whose files are Tessera's own, whatever their names."""
NAMED = (f"{FOLDER}registries.toml", f"{FOLDER}ignore.toml", f"{FOLDER}moves", f"{FOLDER}.gitattributes", f"{FOLDER}kb/trust.toml")
"""The files of that folder that Tessera reads by name."""


class LeadsOut(TesseraError):
    """The refusal of a file whose path ends outside the clone, or in its git directory, and of a link in the place of the
    file: `E-ENGINE-UNREACHABLE`."""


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


def _follows(path: str) -> bool:
    """Whether a link in the place of the file `path` is followed inside the clone: never for a file that Tessera names
    itself, since the link of a branch can name an ignored secret there (ADR-39.2.2); only for its folder,
    where git lists that as one link, and for the others that it holds."""
    return f"{path}/".startswith(FOLDER) and path not in NAMED


def _plain(root: str, folder: str) -> str:
    return os.path.join(root, *folder.split("/")) if folder else root


def _walked(path: str) -> walk.Way:
    """The way `path`, a whole one, leads, its links followed."""
    return walk.walk(path if walk.DESCRIPTORS else os.path.realpath(path))


def _inside(way: walk.Way, root: str) -> bool:
    """Whether `way` ends in the working tree `root` and in no git directory. One that no file can have ends nowhere: a
    ring of links, and a `..` past a name that nothing stands at, which would be another place once that name is made."""
    return len(way.links) <= walk.LINKS and os.pardir not in way.left and _within(way.path, root)


def _folder(root: str, folder: str) -> tuple[walk.Way, bool]:
    """The way to the folder `folder` of the working tree `root`, its links followed, and whether it ends in the clone."""
    plain = _plain(root, folder)
    way = _walked(plain)
    return way, not way.links and way.path == plain or _inside(way, root)


def _place(worktree: Path, path: str) -> tuple[str, str, bool]:
    """The working tree with no link in its path, where `path`, relative to it with `/`, stands, the links of its folders
    followed, and its own where `_follows` says so, and whether it may be read and written there."""
    root = os.path.realpath(worktree)
    if _follows(path):
        way, inside = _folder(root, path)
        return root, way.path, inside
    folder, _, name = path.rpartition("/")
    way, inside = _folder(root, folder)
    end = os.path.join(way.path, name)
    return root, end, inside and not _git_directory(end) and not os.path.islink(end)


def _opened(fd: int) -> str | None:
    """Where the open file `fd` stands, as the system says it; None where it does not say (any but Linux)."""
    try:
        return os.readlink(f"/proc/self/fd/{fd}").removesuffix(" (deleted)")
    except OSError:
        return None


def _links(root: str, path: str) -> Iterator[str]:
    """Each name on the path `path` of the working tree `root`, its own last, that a link stands at."""
    parts = path.split("/")
    for at in ("/".join(parts[:count]) for count in range(1, len(parts) + 1)):
        if os.path.islink(os.path.join(root, at)):
            yield at


def _refusal(worktree: Path, path: str, kind: str = "file") -> LeadsOut:
    """Names `path`, a file or a folder as `kind` says, the first link on it that leads out, or else its own, and the text of
    that link, which the tree itself holds. The end of a chain of links is not shown: a link outside the clone is the
    machine's own."""
    root = os.path.realpath(worktree)
    link = next((at for at in _links(root, path) if (at != path or kind == "folder") and not _folder(root, at)[1]), path)
    try:
        leads = f"a link to {escaped(os.readlink(os.path.join(worktree, link)))}"
    except OSError:
        leads = "a link"
    path, link = escaped(path), escaped(link)
    if link == path and f"{path}/" != FOLDER and kind == "file":
        name = operand(path)
        return LeadsOut(Diagnostic(
            "E-ENGINE-UNREACHABLE", path, "this file is a link, and tessr reads and writes no file of its own through one",
            "a file, not a link", f"{path} is {leads}",
            f"if you made this link, put the text in {name} itself, then run the command again (another name may be a link to "
            f"{name}); if someone else's change brought the link, remove it, and copy nothing from where it leads"))
    return LeadsOut(Diagnostic(
        "E-ENGINE-UNREACHABLE", path, f"a link leads this {kind} out of the clone or into its git directory, so tessr neither reads nor writes it",
        f"a {kind} inside the working tree and outside its git directory",
        f"{path} is {leads}" if link == path else f"{path} is reached through {link}, {leads}",
        f"make {operand(link)} a folder of the clone, not a link, then run the command again"))


def _end(worktree: Path, path: str) -> Path:
    """Where the file `path` stands, inside the clone; else `LeadsOut`."""
    _, end, inside = _place(worktree, path)
    if not inside:
        raise _refusal(worktree, path)
    return Path(end)


def leads_out(worktree: Path, path: str) -> bool:
    """Whether `path` would be refused, for a caller that says so itself or goes on without the file."""
    return not _place(worktree, path)[2]


def allow(worktree: Path, *paths: str) -> None:
    """Refuse a command before it changes anything, where one of the files `paths`, which it will read or write, leads out
    or is a link."""
    for path in paths:
        _end(worktree, path)


def allow_folders(worktree: Path, paths: Iterable[str]) -> None:
    """`allow` for files of any name, each judged by the folder it is in: a link in the place of the file itself is
    replaced, and its target kept."""
    root, judged = os.path.realpath(worktree), set()
    for path in paths:
        folder = path.rpartition("/")[0]
        if folder not in judged and not _folder(root, folder)[1]:
            raise _refusal(worktree, path)
        judged.add(folder)


def _true(root: str, folder: str, way: walk.Way) -> str:
    """The name in the working tree `root` of where `way`, that of `folder`, ends, empty for the root; `folder` itself where
    no link is on it, or where it ends outside."""
    end = way.path
    name = None if os.path.normcase(end) == os.path.normcase(_plain(root, folder)) else _name(end, root)
    return folder if name is None else name


def place(worktree: Path, path: str) -> str:
    """The true name of the file `path`, which a command writes and prints: that of its folder, the links on it followed
    inside the clone, and its own."""
    folder, _, name = path.rpartition("/")
    root = os.path.realpath(worktree)
    return "/".join(part for part in (_true(root, folder, _folder(root, folder)[0]), name) if part)


def shown(worktree: Path, git_dir: Path, path: Path) -> str:
    """How a command prints `path`, as `below` takes it: its true name where a branch can hold it, else as it is spelled,
    from the working tree where it lies in it."""
    for name in below(worktree, git_dir, path):
        return place(worktree, name)
    return path.relative_to(worktree).as_posix() if path.is_relative_to(worktree) else path.as_posix()


def given(worktree: Path, path: Path) -> str | None:
    """The true name in the working tree of the file to write at `path`, which a person types; None where it is not in the
    tree, or in a git directory, as the person asked. Refused where a link of the tree leads it there."""
    root = os.path.realpath(worktree)
    way = walk.walk(path.parent)
    if _inside(way, root):
        return "/".join(part for part in (_name(way.path, root), path.name) if part)
    link = next((link for link in way.links if _within(link.folder.path, root)), None)
    if link is not None:
        raise _refusal(worktree, f"{_name(link.path, root)}/{path.name}")
    return None


class Linked(NamedTuple):
    """A link met on the way to a folder or a file of the working tree: `link`, the first; `true`, the name of where the way
    ends, empty for the root; and whether that is in a repository of its own, inside this one."""

    link: str
    true: str
    nested: bool


def linked(worktree: Path, path: str, kind: str) -> Linked | None:
    """What leads `path`, the `kind` where a Registry keeps documents, `folder` or `file`, to another place of the clone;
    None where no link does. Refused where one leads out of it."""
    root = os.path.realpath(worktree)
    if path == ".":
        return None
    way, inside = _folder(root, path)
    if not inside:
        raise _refusal(worktree, path, kind)
    true = _true(root, path, way)
    return None if true == path else Linked(next(_links(root, path), path), true,
                                            any(_name(tree, root) for tree in way.at.trees))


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


def _stored(root: str, name: str, store: tuple[int, int] | None) -> bool:
    """Whether `name`, a path of the working tree `root` with no link in it, is the git directory `store` or lies in it."""
    parts = name.split("/")
    return parts[0].casefold() == GIT or store is not None and any(
        _identity(os.path.join(root, *parts[:count])) == store for count in range(1, len(parts) + 1))


def below(worktree: Path, git_dir: Path, path: Path) -> list[str]:
    """The name in the working tree of `path`, an absolute path that the account or its git configuration spells, such as a
    hook's, when a branch can hold what stands there; none in the git directory `git_dir` or elsewhere, which only the
    account names. The path is walked as the system walks it, so `..`, and a link on the way to the clone, count for what
    they name. A link of the tree itself keeps its name, for `_end` to judge; one that leaves the tree before a `..` is the
    name answered. The account's own link, outside the tree or in the git directory, is followed one step at a time, so that a
    link of the tree that it leads to is met."""
    root, store = os.path.realpath(worktree), _identity(str(git_dir))
    at, name, linked, stored, parts = path.anchor, None, False, False, list(path.parts[1:])
    if path.is_relative_to(root):
        at, name, parts = root, "", list(path.relative_to(root).parts)
    followed = 0
    while parts:
        part = parts.pop(0)
        if part == os.pardir:
            way = _walked(at)
            if name and not stored and not _inside(way, root):
                return [name]
            at, linked = os.path.dirname(way.path), False
            name = _name(at, root)
            stored = bool(name) and _stored(root, name, store)
            continue
        above, at = at, os.path.join(at, part)
        if (name is None or stored) and os.path.islink(at):
            followed += 1
            if followed > walk.LINKS:
                return []
            to = Path(os.readlink(at))
            at, parts = above, [*to.parts, *parts]
            if to.anchor:
                at, name, linked, stored, parts = to.anchor, None, False, False, parts[1:]
            continue
        if name is None:
            at = _walked(at).path
            name = _name(at, root)
            continue
        name = f"{name}/{part}" if name else part
        linked = linked or os.path.islink(at)
        stored = stored or name.casefold() == GIT or not linked and store is not None and _identity(at) == store
    return [name] if name and not stored else []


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


def _entered(worktree: Path, folder: str, make: bool) -> walk.Folder:
    """The folder `folder`, open, its links followed, made first with `make`; refused where it leads out. It is opened once,
    and judged by where it was opened."""
    try:
        way, inside = _folder(os.path.realpath(worktree), folder)
        if not inside:
            raise _refusal(worktree, folder, "folder")
        at = walk.made(way) if make else way.folder
    except OSError as refusal:
        if refusal.filename is not None and os.path.islink(refusal.filename):  # put there since the walk
            raise _refusal(worktree, folder, "folder") from None
        raise
    if at is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), way.path)
    return at


@contextmanager
def _spot(worktree: Path, path: str, make: bool = False) -> Iterator[tuple[Path, walk.Folder]]:
    """Where `path` is created, replaced or deleted: its own name, in the folder it is in (`_entered`). For as long as the
    block lasts, the file is named from that open folder (`runtime.spot`), so that a link put in the folder's place since
    leads nothing out. A link at the file's own name is replaced, never followed (ADR-3)."""
    folder, _, name = path.rpartition("/")
    at = _entered(worktree, folder, make)
    spot = Path(worktree, path) if at.path == _plain(os.path.realpath(worktree), folder) else Path(at.path, name)
    OPEN[os.path.dirname(spot)] = at
    try:
        yield spot, at
    finally:
        OPEN.pop(os.path.dirname(spot), None)


def write(worktree: Path, path: str, data: bytes, mode: int | None = 0o644) -> None:
    """`put` for a file that Tessera names itself, which is no link."""
    _end(worktree, path)
    put(worktree, path, data, mode)


def put(worktree: Path, path: str, data: bytes, mode: int | None = None, make: bool = True) -> None:
    """The file `path` holding `data`, its folders made where they are not there, with `make`; `mode` None keeps the mode of
    the file that it replaces."""
    with _spot(worktree, path, make) as (spot, folder):
        if mode is None:
            found = folder.stat(spot.name)
            mode = stat.S_IMODE(found.st_mode) if found is not None and stat.S_ISREG(found.st_mode) else 0o644
        write_atomic(spot, data, mode=mode)


def create(worktree: Path, path: str, data: bytes) -> bool:
    """`write_new` at `path`, its folders made: False, and nothing written, where something stands there."""
    with _spot(worktree, path, make=True) as (spot, _):
        return write_new(spot, data)


def make_folder(worktree: Path, path: str) -> None:
    """The folder `path`, made where it is not there, with those above it."""
    _entered(worktree, path, make=True)


def move(worktree: Path, source: str, target: str) -> None:
    """The file `source` renamed to `target`, whose folders are made, and the folders that this leaves empty removed;
    `FileExistsError`, and nothing moved, where something stands at `target`."""
    with _spot(worktree, source) as (old, _), _spot(worktree, target, make=True) as (new, folder):
        if folder.stat(new.name) is not None:
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(new))
        rename(old, new)
    prune(worktree, source.rpartition("/")[0])


def remove(worktree: Path, path: str) -> None:
    """The file `path` deleted; none there is no failure."""
    with suppress(FileNotFoundError, NotADirectoryError), _spot(worktree, path) as (spot, _):
        _removed(spot)


def prune(worktree: Path, path: str) -> None:
    """The folder `path` removed, then those above it, each that is left empty, up to the working tree's root."""
    while path:
        try:
            with _spot(worktree, path) as (spot, folder):
                if os.listdir(spot):
                    return
                os.rmdir(folder.at(spot.name), dir_fd=folder.fd)
        except OSError as refusal:
            if refusal.errno in (errno.ENOTEMPTY, errno.EEXIST, errno.ENOTDIR, errno.ENOENT):
                return
            raise
        path = path.rpartition("/")[0]


def through(worktree: Path, path: str) -> list[str]:
    """`path` and the one path of the working tree that its own link names, by that link's text; none where no link stands
    there, or where the text goes through another link."""
    root = os.path.realpath(worktree)
    at = os.path.join(root, *path.split("/"))
    try:
        named = os.path.join(os.path.dirname(at), os.readlink(at))
    except OSError:  # no link
        return []
    end = os.path.normpath(named)
    if not end.startswith(root + os.sep) or _walked(os.path.dirname(named)).path != os.path.dirname(end):
        return []
    return [path, Path(end).relative_to(root).as_posix()]
