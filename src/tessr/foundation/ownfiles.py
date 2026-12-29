"""The files that Tessera names itself (ADR-39.2.1): its configuration, its ignore list, its Moves file, the
attributes files, and those that `tessr setup agents` manages. Their names come from this product, neither from git's list
of the tree nor from the person who types the command, so whoever writes a branch can put a link at one, and what the
link's end holds would be shown, or committed, as the clone's own.

Here alone is it decided whether such a file may be read or written: `_end` follows the links of the folders on its path
(`_walk`), and refuses (`LeadsOut`) an end outside the working tree or in a git directory,
whatever stands there and whether anything does; and a link in the place of the file itself, wherever that leads
(`_follows`). A file is then opened at the end so found, never through a link of its folders again, and its last name is
not followed there. Before a byte of it is read, the system is asked where the open file stands, or, where it does not
say, the path is judged again.

Every other file of the working tree that a command creates, replaces or deletes goes through here too, whoever named it
(ADR-40.2.6): `entered` opens the folder it is in, refuses one that leads out, and the file is named from
there.

For root a link in the place of a folder leads out too, wherever it leads (ADR-3.2.2): `_link` finds the first link on
a path and looks at nothing that it names. The file is then read and written from the folders that root opened
(`opened.spot`), which refuse a link put there since."""

from __future__ import annotations

import errno
import io
import os
import stat
import threading
from collections.abc import Container, Iterable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import NamedTuple

from . import clonefiles, opened, walk
from .clonefiles import UNFOLLOWED, leads_to_file
from .errors import Diagnostic, file_in_next, visible
from .opened import LINK_MET, OPEN, Misplaced, is_root, opened_regular, repair
from .runtime import remove as _removed
from .runtime import rename, write_atomic, write_new

GIT = ".git"
FOLDER = ".tessera/"
"""The folder whose files are Tessera's own, whatever their names."""
NAMED = (f"{FOLDER}registries.toml", f"{FOLDER}ignore.toml", f"{FOLDER}moves", f"{FOLDER}.gitattributes", f"{FOLDER}kb/trust.toml")
"""The files of that folder that Tessera reads by name."""


class LeadsOut(Misplaced):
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
    return os.path.basename(folder).casefold() == GIT or clonefiles.stands(os.path.join(folder, "HEAD")) and (
        clonefiles.is_folder(os.path.join(folder, "refs")) or clonefiles.is_file(os.path.join(folder, "commondir")))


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


def _walk(path: str | Path, root: str) -> walk.Way:
    """The way `path`, a whole one, leads, its links followed. One that the system stops outside the working tree `root`, at a
    closed folder or a name too long, ends there: where it led was out already."""
    try:
        return walk.walk(path)
    except OSError as refusal:
        way = getattr(refusal, "way", None)
        if way is not None and not _within(way.path, root):
            return way
        if way is not None:
            _close(way)
        raise


def _walked(path: str, root: str) -> walk.Way:
    return _walk(path if walk.DESCRIPTORS else os.path.realpath(path), root)


def _inside(way: walk.Way, root: str) -> bool:
    """Whether `way` ends in the working tree `root` and in no git directory. One that no file can have ends nowhere: a
    ring of links, and a `..` past a name that nothing stands at, which would be another place once that name is made."""
    return len(way.links) <= walk.LINKS and os.pardir not in way.left and _within(way.path, root)


def _close(way: walk.Way, kept: walk.Folder | None = None) -> None:
    """Close the folders that `way` holds open, `kept` aside: a refusal keeps the frames it passed, and what they hold."""
    for folder in (way.at, *(link.folder for link in way.links)):
        if folder is not kept:
            folder.close()


def _folder(root: str, folder: str, opened: bool = False) -> tuple[walk.Way, bool]:
    """The way to the folder `folder` of the working tree `root`, its links followed, and whether it ends in the clone. With
    `opened`, its folders are open, for the caller to close."""
    plain = _plain(root, folder)
    way = _walked(plain, root)
    if not opened:
        _close(way)
    return way, not way.links and way.path == plain or _inside(way, root)


def _link(worktree: Path, path: str) -> str | None:
    """Root's: the first link on `path`, a folder on the way or its own name; None where it has none."""
    return next(_links(str(worktree), path), None)


def _place(worktree: Path, path: str) -> tuple[str, str, bool]:
    """The working tree with no link in its path, where `path`, relative to it with `/`, stands, the links of its folders
    followed, and its own where `_follows` says so, and whether it may be read and written there. For root, `path` as it is,
    and whether no link is on it."""
    if is_root():
        return str(worktree), os.path.join(worktree, path), _link(worktree, path) is None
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
        if clonefiles.is_link(os.path.join(root, at)):
            yield at


def _refusal(worktree: Path, path: str, kind: str = "file") -> LeadsOut:
    """Names `path`, a file or a folder as `kind` says, the first link on it that leads out, or else its own, and the text of
    that link, which the tree itself holds. The end of a chain of links is not shown: a link outside the clone is the
    machine's own. Root is told whole paths."""
    if is_root():
        link = _link(worktree, path) or path
    else:
        root = os.path.realpath(worktree)
        link = next((at for at in _links(root, path) if (at != path or kind == "folder") and not _folder(root, at)[1]), path)
    try:
        leads = f"a link to {visible(clonefiles.target(os.path.join(worktree, link)))}"
    except (OSError, Misplaced):
        leads = "a link"
    own = link == path and f"{path}/" != FOLDER and kind == "file"
    if is_root():
        path, link = os.path.join(worktree, path), os.path.join(worktree, link)
    shown, by = visible(path), visible(link)
    if own:
        return LeadsOut(Diagnostic(
            "E-ENGINE-UNREACHABLE", shown, "this file is a link, and tessr reads and writes no file of its own through one",
            "a file, not a link", f"{shown} is {leads}", repair(walk.unlink_file(file_in_next(path)))))
    return LeadsOut(Diagnostic(
        "E-ENGINE-UNREACHABLE", shown, f"a link leads this {kind} out of the clone or into its git directory, so tessr neither reads nor writes it"
        if not is_root() else f"a link stands on the way to this {kind}, and root's tessr follows none",
        f"a {kind} inside the working tree and outside its git directory",
        f"{shown} is {leads}" if link == path else f"{shown} is reached through {by}, {leads}",
        repair(walk.unlink_folder(link))))


def _end(worktree: Path, path: str) -> Path:
    """Where the file `path` stands, inside the clone; else `LeadsOut`."""
    _, end, inside = _place(worktree, path)
    if not inside:
        raise clonefiles.refused(_refusal(worktree, path)) if is_root() else _refusal(worktree, path)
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
        if folder not in judged and is_root():
            _refuse_link(worktree, folder, path)
        elif folder not in judged and not _folder(root, folder)[1]:
            raise _refusal(worktree, path)
        judged.add(folder)


def _refuse_link(worktree: Path, folder: str, path: str, kind: str = "file") -> None:
    """Root's: `path`, a `kind`, refused where a link is on the path of `folder`."""
    if folder and _link(worktree, folder) is not None:
        raise clonefiles.refused(_refusal(worktree, path, kind))


def _true(root: str, folder: str, way: walk.Way) -> str:
    """The name in the working tree `root` of where `way`, that of `folder`, ends, empty for the root; `folder` itself where
    no link is on it, or where it ends outside."""
    end = way.path
    name = None if os.path.normcase(end) == os.path.normcase(_plain(root, folder)) else _name(end, root)
    return folder if name is None else name


def place(worktree: Path, path: str) -> str:
    """The true name of the file `path`, which a command writes and prints: that of its folder, the links on it followed
    inside the clone, and its own. Root's is `path`: its command writes through no link."""
    if is_root():
        return path
    folder, _, name = path.rpartition("/")
    root = os.path.realpath(worktree)
    return "/".join(part for part in (_true(root, folder, _folder(root, folder)[0]), name) if part)


def shown(worktree: Path, path: Path) -> str:
    """How a command prints `path`, as `below` takes it: its true name where a branch can hold it, else as it is spelled,
    from the working tree where it lies in it."""
    for name in below(worktree, path):
        return place(worktree, name)
    return path.relative_to(worktree).as_posix() if path.is_relative_to(worktree) else path.as_posix()


def given(worktree: Path, path: Path) -> str | None:
    """The true name in the working tree of the file to write at `path`, which a person types; None where it is not in the
    tree, or in a git directory, as the person asked. Refused where a link of the tree leads it there, and for root where one
    is on the way."""
    if is_root():
        name = _spelled(worktree, path)
        if name is not None:
            _refuse_link(worktree, name.rpartition("/")[0], name)
        return name
    root = os.path.realpath(worktree)
    way = _walk(path.parent, root)
    _close(way)
    if _inside(way, root):
        return "/".join(part for part in (_name(way.path, root), path.name) if part)
    out = _leading(way, root)
    if out is not None:
        raise _refusal(worktree, f"{out}/{path.name}")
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
    if is_root():
        return _refuse_link(worktree, path, path, kind)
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


def _leading(way: walk.Way, root: str) -> str | None:
    """The first link of the working tree `root` on `way` that leads out, by its name there; None where none does: a link
    outside it, or in its git directory, is the account's own."""
    names = (_name(link.path, root) for link in way.links if _within(link.folder.path, root))
    return next((name for name in names if not _folder(root, name)[1]), None)


def below(worktree: Path, path: Path) -> list[str]:
    """The name in the working tree of `path`, an absolute path that the account or its git configuration spells, such as a
    hook's, when a branch can hold what stands there; none in a git directory or elsewhere, which only the account names.
    For `_end` to judge, a link of the tree at the file's own name keeps that name, and a file that a link of the tree leads
    out is named below that link. Root's follows no link, so it takes the path as it is spelled."""
    if is_root():
        name = _spelled(worktree, path)
        return [] if name is None else [name]
    root = os.path.realpath(worktree)
    way = _walk(path, root)
    itself = next((link for link in way.links if link.last and _within(link.folder.path, root)), None)
    name = _name(way.path if itself is None else itself.path, root)
    if itself is not None or name and _inside(way, root):
        return [name]
    out = _leading(way, root)
    if out is None and os.pardir in way.left:  # the account's own `..` past a folder that the write would make
        return below(worktree, Path(os.path.normpath(way.path)))
    return [] if out is None else [f"{out}/{path.name}"]


def _spelled(worktree: Path, path: Path) -> str | None:
    """Root's: the name of `path` in the working tree, as it is spelled; None where it is not in the tree, or in a git
    directory."""
    whole = os.path.normpath(path)
    name = os.path.relpath(whole, worktree)
    if name == os.curdir or name.split(os.sep, 1)[0] == os.pardir or _in_git(worktree, name):
        return None
    return name


def _in_git(worktree: Path, name: str) -> bool:
    """Root's: whether a folder on the path `name` of the working tree, or what it names, is a git directory."""
    parts = name.split("/")
    return any(_git_directory(os.path.join(worktree, *parts[:count])) for count in range(1, len(parts) + 1))


def is_file(worktree: Path, path: str) -> bool:
    return leads_to_file(_end(worktree, path))


def held(worktree: Path, path: str) -> bytes | None:
    """The bytes of the file `path`; None where no file stands there."""
    end = _end(worktree, path)
    if is_root():
        return clonefiles.held(end, lambda: _refusal(worktree, path))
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
    if not opened_regular(fd):
        return None
    with open(fd, "rb") as file:
        opened = _opened(fd)
        if opened is None:
            _end(worktree, path)
        elif opened != str(end) and not _within(opened, os.path.realpath(worktree)):
            raise _refusal(worktree, path)  # a folder on the way that became a link since `_end` looked
        return file.read()


def configured(worktree: Path, path: Path) -> bytes | None:
    """The bytes of the file at `path`, as `below` takes it: `held` where a branch can hold it, else as the account's own
    links lead; None where no file stands there."""
    for name in below(worktree, path):
        return held(worktree, name)
    return clonefiles.content(path) if leads_to_file(path) else None


def text(worktree: Path, path: str) -> str | None:
    """`held`, as Python reads a text: UTF-8, each line ending as LF."""
    data = held(worktree, path)
    return None if data is None else io.TextIOWrapper(io.BytesIO(data), "utf-8").read()


def entered(worktree: Path, folder: str, make: bool) -> walk.Folder:
    """The folder `folder`, open, its links followed, made first with `make`; refused where it leads out. It is opened once,
    and judged by where it was opened. The caller closes it; every other folder on the way is closed here. Root's is opened
    from the folders that it holds, with no link on the way."""
    if is_root():
        return _held_open(worktree, folder, make)
    way = at = None
    try:
        way, inside = _folder(os.path.realpath(worktree), folder, opened=True)
        if not inside:
            raise _refusal(worktree, folder, "folder")
        at = walk.made(way) if make else way.folder
    except OSError as refusal:
        refusal.__traceback__ = refusal.__context__ = None  # the frames of the walk hold the folder it had reached
        if refusal.filename is not None and os.path.islink(refusal.filename):  # put there since the walk
            raise _refusal(worktree, folder, "folder") from None
        raise
    finally:
        if way is not None:
            _close(way, at)
    if at is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), way.path)
    return at


def _held_open(worktree: Path, folder: str, make: bool) -> walk.Folder:
    """`entered`, for root."""
    whole = os.path.join(worktree, folder) if folder else str(worktree)
    if opened.beyond(whole):  # a tree that this command writes in and no clone of it is served, such as that of an export's file
        opened.hold([opened.open_folder(str(worktree), gives=True)], opened.CLONE.owner)
    _refuse_link(worktree, folder, folder, "folder")
    if make:
        opened.make_folder(whole)
    with opened.spot(os.path.join(whole, "any")) as at:
        assert at.folder is not None
        return walk.Folder(whole, os.dup(at.folder), "", ())


@contextmanager
def _spot(worktree: Path, path: str, make: bool = False) -> Iterator[tuple[Path, walk.Folder]]:
    """Where `path` is created, replaced or deleted: its own name, in the folder it is in (`entered`). For as long as the
    block lasts, the file is named from that open folder (`opened.spot`), so that a link put in the folder's place since
    leads nothing out. A link at the file's own name is replaced, never followed (ADR-3)."""
    folder, _, name = path.rpartition("/")
    at = entered(worktree, folder, make)
    spot = Path(worktree, path) if is_root() or at.path == _plain(os.path.realpath(worktree), folder) else Path(at.path, name)
    key = (threading.get_ident(), os.path.dirname(spot))
    OPEN[key] = at
    try:
        yield spot, at
    finally:
        OPEN.pop(key, None)
        at.close()  # now, not when the refusal that left the block is forgotten


def write(worktree: Path, path: str, data: bytes, before: bytes | None, mode: int | None = 0o644) -> None:
    """`put` for a file that Tessera names itself, which is no link."""
    _end(worktree, path)
    try:
        put(worktree, path, data, before, mode)
    except opened.Linked:  # put there since `_end` looked
        raise _refusal(worktree, path) from None


def revise(worktree: Path, path: str, before: str | None, after: str) -> None:
    """`write` for a file whose text, `before`, was read as `text` reads it."""
    raw = None if before is None else held(worktree, path)
    same = raw is not None and raw.decode("utf-8", "surrogateescape").replace("\r\n", "\n").replace("\r", "\n") == before
    write(worktree, path, after.encode("utf-8"), raw if same or before is None else before.encode("utf-8"))


def put(worktree: Path, path: str, data: bytes, before: bytes | None, mode: int | None = None, make: bool = True) -> None:
    """The file `path` holding `data`, its folders made where they are not there, with `make`; `mode` None keeps the mode of
    the file that it replaces. `before`: what this command read there, None where it found no file, which must still stand
    there for root (`runtime.write_atomic`)."""
    with _spot(worktree, path, make) as (spot, folder):
        if mode is None:
            found = folder.stat(spot.name)
            mode = stat.S_IMODE(found.st_mode) if found is not None and stat.S_ISREG(found.st_mode) else 0o644
        write_atomic(spot, data, mode=mode, before=before)


def create(worktree: Path, path: str, data: bytes) -> bool:
    """`write_new` at `path`, its folders made: False, and nothing written, where something stands there."""
    with _spot(worktree, path, make=True) as (spot, _):
        return write_new(spot, data)


def move(worktree: Path, source: str, target: str, over: bool = False) -> None:
    """The file `source` renamed to `target`, whose folders are made; `FileExistsError`, and nothing moved, where something
    stands at `target`, which `over` replaces."""
    with _spot(worktree, source) as (old, _), _spot(worktree, target, make=True) as (new, folder):
        if not over and folder.stat(new.name) is not None:
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(new))
        rename(old, new)


def remove(worktree: Path, path: str) -> None:
    """The file `path` deleted; none there is no failure."""
    with suppress(FileNotFoundError, NotADirectoryError), _spot(worktree, path) as (spot, _):
        _removed(spot)


def prune(worktree: Path, path: str, among: Container[str] | None = None) -> None:
    """The folder `path` removed, then those above it, each that is there and empty, up to the working tree's root, or to one
    that is not `among` those given."""
    while path and (among is None or path in among):
        try:
            with _spot(worktree, path) as (spot, folder):
                if clonefiles.names(spot):
                    return
                os.rmdir(folder.at(spot.name), dir_fd=folder.fd)
        except OSError as refusal:
            if refusal.errno in (errno.ENOTEMPTY, errno.EEXIST, errno.ENOTDIR):
                return
            if refusal.errno != errno.ENOENT:
                raise
        path = path.rpartition("/")[0]


def through(worktree: Path, path: str) -> list[str]:
    """`path` and the one path of the working tree that its own link names, by that link's text; none where no link stands
    there, or where the text goes through another link. For root, `path` and what its own link names, by that link's text alone."""
    if is_root():
        return _named(worktree, path)
    root = os.path.realpath(worktree)
    at = os.path.join(root, *path.split("/"))
    try:
        named = os.path.join(os.path.dirname(at), os.readlink(at))
    except OSError:  # no link
        return []
    end = os.path.normpath(named)
    if not end.startswith(root + os.sep) or _walked(os.path.dirname(named), root).path != os.path.dirname(end):
        return []
    return [path, Path(end).relative_to(root).as_posix()]


def _named(worktree: Path, path: str) -> list[str]:
    if _link(worktree, path) != path:
        return []
    try:
        text = clonefiles.target(os.path.join(worktree, path))
    except (OSError, Misplaced):  # no link any more
        return []
    named = os.path.relpath(os.path.normpath(os.path.join(worktree, os.path.dirname(path), text)), worktree)
    return [path] if named.startswith(os.pardir) else [path, named]
