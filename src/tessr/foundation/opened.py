"""The folders that root's `tessr` opened, and every name below them (ADR-3.2.2, "Another account"): another account can
put a clone of its own, or a link, at a path that root is about to read or write. So root's process opens the folders of a
clone once, reads their owner from what it opened, and names each file from there, following no link. Any other account's
process names files by their path, as before: `spot` answers it the path alone."""
from __future__ import annotations

import errno
import os
import stat
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import BinaryIO
from types import TracebackType

from . import environment as environments
from .errors import TesseraError, fail, operand

ROOT = 0
UNREACHABLE = "E-ENGINE-UNREACHABLE"
LINK_MET = frozenset({errno.ELOOP, errno.EMLINK})
"""What the system answers where a link stands and none is followed. Where a folder is asked for, it can say `ENOTDIR`, as
it does of a file."""
_FOLDER = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
_ABOVE = getattr(os, "O_PATH", 0) | _FOLDER
"""A folder on the way to one that is opened: on Linux, only the right to pass through it is asked."""
_FILE = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
_KINDS = {stat.S_IFLNK: "a symbolic link", stat.S_IFDIR: "a folder", stat.S_IFIFO: "a named pipe",
          stat.S_IFSOCK: "a socket", stat.S_IFCHR: "a device", stat.S_IFBLK: "a device"}


def is_root() -> bool:
    """Whether this process acts as root: its effective account, as git reads it."""
    return os.name != "nt" and os.geteuid() == ROOT


def account(uid: int) -> str:
    """The name of the account `uid`, its number where it has none."""
    import pwd  # a refusal's alone, and Windows has none

    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


class Folder:
    """An open folder: its path, its descriptor, closed with it, and its owner, read once it was open. `gives`: what is made below it
    belongs to the owner of the folder it is made in, as in a working tree. `own`: each folder below it must be root's."""

    def __init__(self, path: str, fd: int, gives: bool = False, own: bool = False):
        self.path, self.fd, self.gives, self.own = path, fd, gives, own
        found = os.fstat(fd)
        self.owner, self.group = found.st_uid, found.st_gid

    def __del__(self, close: Callable[[int], None] = os.close) -> None:
        """`close` is bound here: the interpreter ends a module's names before the last folders."""
        close(self.fd)


class Clone:
    """The folders of this process, by path: the git directory, the one that a linked worktree shares, the working tree
    of a client, or the cache folder of a knowledge folder; and `owner`, the account of the git directory."""

    def __init__(self) -> None:
        self.folders: dict[str, Folder] = {}
        self.owner = ROOT
        self.umask: int | None = None
        self.lent: str | None = None
        """The knowledge folder of another account that this process found and that root's configuration trusts: its files are
        read from the open folder, as those of a clone."""
        self.unsealed: dict[str, int] = {}
        """When the packs of each open git directory last changed, as `runtime.unseal` read it."""


CLONE = Clone()


def hold(folders: list[Folder], owner: int) -> None:
    """From here on, this process names what lies below `folders` from them, `owner` being the git directory's."""
    CLONE.folders = {**CLONE.folders, **{folder.path: folder for folder in folders}}
    CLONE.owner = owner
    _readable(owner)


def of_another() -> bool:
    """Whether this process is root's in the clone of another account."""
    return is_root() and CLONE.owner != ROOT


def lent(path: str | os.PathLike[str]) -> bool:
    """Whether `path` is, or lies in, the knowledge folder of another account that this process opened."""
    return CLONE.lent is not None and (os.path.abspath(path) + "/").startswith(CLONE.lent + "/")


def beyond(path: str | os.PathLike[str]) -> bool:
    """Whether `path`, which git's configuration names, such as that of the hooks, lies below no folder that root's process
    opened, so that root's command leaves it alone."""
    return is_root() and _held(os.path.abspath(path)) is None


def _readable(owner: int) -> None:
    """In another account's clone, root's umask without the bits that take reading away; in its own, root's umask."""
    if CLONE.umask is None:
        CLONE.umask = os.umask(0o077)
    os.umask(CLONE.umask if owner == ROOT else CLONE.umask & 0o222)


def repair(line: str) -> str:
    """The `next:` that repairs a file of the clone: its owner's to run, where that is not root."""
    return line if not is_root() or CLONE.owner == ROOT else f"have {account(CLONE.owner)} run this: {line}"


class Misplaced(TesseraError):
    """The refusal of what a command does not use in the place of a file or a folder of the clone: a link, what is no file, a
    file that the clone's account may not read, or, where it writes, a file that changed since it was read."""


class Foldered(Misplaced):
    """A folder in the place of a file, which a reader that asks whether a file stands there reads as none."""


class Linked(Misplaced):
    """A link in the place of a file."""


def linked(path: str, kind: str) -> Misplaced:
    refused = fail(UNREACHABLE, path, f"a link stands in the place of a {kind} that root's command reads or writes",
                   f"a {kind} of the clone", f"{path} is a symbolic link",
                   repair(f"make {operand(path)} a {kind} of the clone, not a link, then run the command again"))
    return (Linked if kind == "file" else Misplaced)(refused.diagnostics[0])


def _kept_from(path: str, owner: int, reader: int) -> Misplaced:
    who = account(reader)
    refused = fail(UNREACHABLE, path, f"root's command reads no file that {who}, whose clone it is, may not read",
                   f"a file that {who} can read", f"{path}, which belongs to {account(owner)}", f"run it as {who}")
    return Misplaced(refused.diagnostics[0])


def _readable_by_owner(root: Folder, found: os.stat_result) -> bool:
    """Whether the account of the clone `root` can read the open file `found`: it can give a second name in its clone to a
    file that root alone may read. How many names a file has says nothing, since the account can take its own away."""
    return _open_to_owner(root, found, stat.S_IROTH, stat.S_IRGRP)


def _open_to_owner(root: Folder, found: os.stat_result, everyone: int, group: int) -> bool:
    return (root.owner == ROOT or found.st_uid == root.owner or bool(found.st_mode & everyone)
            or found.st_gid == root.group and bool(found.st_mode & group))


def _no_file(path: str, mode: int) -> Misplaced:
    kind = _KINDS.get(stat.S_IFMT(mode), "no file")
    refused = fail(UNREACHABLE, path, "root's command reads only a regular file", "a file of the clone", f"{path} is {kind}",
                   repair(f"move {operand(path)} out of the way, then run the command again"))
    return (Foldered if stat.S_ISDIR(mode) else Misplaced)(refused.diagnostics[0])


def moved(path: str, left: str = "holds other text") -> Misplaced:
    refused = fail(UNREACHABLE, path, "the file changed after this command read it", "the text that the command read",
                   f"{path}, which {left}", "run the command again")
    return Misplaced(refused.diagnostics[0])


def is_link(name: str, folder: int | None) -> bool:
    try:
        return stat.S_ISLNK(os.stat(name, dir_fd=folder, follow_symlinks=False).st_mode)
    except OSError:
        return False


def _met_link(refusal: OSError, name: str, folder: int | None) -> bool:
    return refusal.errno in LINK_MET or refusal.errno == errno.ENOTDIR and is_link(name, folder)


def _entered(name: str, folder: int, path: str) -> int:
    """The folder `name` of `folder`, which stands at `path`, open; a link there refused."""
    try:
        return os.open(name, _FOLDER, dir_fd=folder)
    except OSError as refusal:
        if _met_link(refusal, name, folder):
            raise linked(path, "folder") from None
        raise type(refusal)(refusal.errno, refusal.strerror, path) from None


def open_folder(path: str, gives: bool = False, own: bool = False) -> Folder:
    """The folder at `path`, absolute and with no link in it as git gives it, open: a link on the way was put there since."""
    fd = os.open("/", _ABOVE)
    parts = [part for part in path.split("/") if part]
    try:
        for at, part in enumerate(parts, start=1):
            below = "/" + "/".join(parts[:at])
            try:
                entered = os.open(part, _FOLDER if at == len(parts) else _ABOVE, dir_fd=fd)
            except OSError as refusal:
                if _met_link(refusal, part, fd):
                    raise linked(below, "folder") from None
                raise
            os.close(fd)
            fd = entered
        folder, fd = Folder(path, fd, gives, own), -1
        return folder
    finally:
        if fd >= 0:
            os.close(fd)


class Spot:
    """Where a file is named: `folder`, an open folder, and its `name` there; or no folder, and its whole path. `root`,
    the open folder of the clone that it lies below. `closed`, the owner of the first folder on the way that the clone's account
    may not enter, None where it may enter each. A block that ends closes `folder`."""

    __slots__ = ("closed", "folder", "name", "path", "root")

    def __init__(self, path: str, name: str, folder: int | None = None, root: Folder | None = None, closed: int | None = None):
        self.path, self.name, self.folder, self.root, self.closed = path, name, folder, root, closed

    def __enter__(self) -> "Spot":
        return self

    def __exit__(self, kind: type[BaseException] | None, value: BaseException | None, trace: TracebackType | None) -> None:
        if self.folder is not None:
            os.close(self.folder)

    @property
    def gives(self) -> bool:
        return self.root is not None and self.root.gives

    def stat(self) -> os.stat_result | None:
        """What stands there, a link not followed; None where nothing does."""
        try:
            return os.stat(self.name, dir_fd=self.folder, follow_symlinks=False)
        except (FileNotFoundError, NotADirectoryError):
            return None


def _held(path: str) -> Folder | None:
    """The open folder that `path` lies in or is, the deepest; the working tree as this command opened it before any other."""
    asking = environments.caller()
    tree = None if asking is None else asking.tree
    held = [*([] if tree is None else [tree]), *CLONE.folders.values()]
    return max((folder for folder in held if path == folder.path or path.startswith(folder.path.rstrip("/") + "/")),
               key=lambda folder: len(folder.path), default=None)


def _outside(path: str) -> None:
    """A path that no open folder holds is one that root itself names, or a scratch file. An engine uses no other."""
    if environments.serving() and CLONE.folders and not path.startswith(_scratch()):
        raise fail("E-ENGINE-INTERNAL", path, "root's engine was about to read or write outside the clone that it opened",
                   "a path below an open folder", path, "report this defect with the engine log")


def from_folder(path: str, folder: str) -> str:
    """`path`, a store that git is told of, named from `folder`, where git starts, when it lies in an open folder. So git
    reads the store beside the folder whose owner it checked, whatever stands at the path by then."""
    held = _held(os.path.abspath(path)) if os.path.isabs(path) else None
    return path if held is None else os.path.relpath(path, folder)


def _scratch() -> str:
    return os.path.realpath(environments.temporary_folder() if environments.caller() else environments.system_temporary_folder()) + "/"


def spot(path: str | os.PathLike[str], make: Callable[[str, int, str, Folder], None] | None = None) -> Spot:
    """Where `path` is named. For root, below a folder that it opened, each folder on the way opened in turn with no link
    followed; `make`, given, makes one that is not there."""
    given = os.fsdecode(path)
    if not is_root():
        return Spot(given, given)
    whole = os.path.abspath(given)
    root = _held(whole)
    if root is None:
        _outside(whole)
        return Spot(given, given)
    return spot_below(root, whole, make)


def spot_in(folder: str | os.PathLike[str], path: str) -> Spot:
    """Where `path` is named in `folder`, another clone that root's configuration names: for root, no link is followed
    below it."""
    whole = os.path.join(folder, path)
    if not is_root():
        return Spot(whole, whole)
    root = open_folder(os.path.realpath(folder))
    return spot_below(root, os.path.normpath(os.path.join(root.path, path)))


def spot_below(root: Folder, whole: str, make: Callable[[str, int, str, Folder], None] | None = None) -> Spot:
    """Where `whole` is named from the open folder `root`, which it lies in or is."""
    parts = [part for part in whole[len(root.path):].split("/") if part]
    if not parts:
        return Spot(whole, ".", os.dup(root.fd), root)
    fd, at, closed = os.dup(root.fd), root.path.rstrip("/"), None
    try:
        for part in parts[:-1]:
            at = f"{at}/{part}"
            fd = _down(part, fd, at, root, make)
            if closed is None and root.owner != ROOT and not _open_to_owner(root, found := os.fstat(fd), stat.S_IXOTH, stat.S_IXGRP):
                closed = found.st_uid
    except BaseException:
        os.close(fd)
        raise
    return Spot(whole, parts[-1], fd, root, closed)


def refuse_misplaced(paths: Iterable[Path]) -> None:
    """Root's command is refused where one of `paths`, files that it will write, is no file that it may read (`stream_at`), or
    where a link stands at a folder on the way: called before a number is granted for it. Any other account's opens none."""
    if not is_root():
        return
    for path in paths:
        try:
            with spot(path) as at:
                if at.folder is not None:
                    stream_at(at).close()
        except (FileNotFoundError, NotADirectoryError, Foldered):
            continue


def _down(name: str, folder: int, path: str, root: Folder, make: Callable[[str, int, str, Folder], None] | None) -> int:
    """The folder `name` of `folder` open in its place, which is closed."""
    try:
        below = _entered(name, folder, path)
    except FileNotFoundError:
        if make is None:
            raise
        make(name, folder, path, root)
        below = _entered(name, folder, path)
    if root.own and (owner := os.fstat(below).st_uid) != ROOT:
        os.close(below)
        raise foreign_cache(path, owner)
    os.close(folder)
    return below


def foreign_cache(path: str, owner: int) -> TesseraError:
    return fail(UNREACHABLE, path, "the cache folder of root's command belongs to another account", "a folder of root's",
                f"{path}, which belongs to {account(owner)}",
                "set XDG_CACHE_HOME to a folder of root's, then run the command again")


def gift(fd: int, owner: int, group: int) -> None:
    """The open file or folder given to the account of the working tree it is in. Where the system refuses, it stays
    root's and the command goes on."""
    now = os.fstat(fd)
    if (now.st_uid, now.st_gid) != (owner, group):
        try:
            os.fchown(fd, owner, group)
        except OSError:
            pass


def _made(name: str, folder: int, path: str, root: Folder) -> None:
    """The folder `name` made in `folder`. In a working tree it is then its parent's owner's: only one that is root's
    and empty is given, so one that was put in its place is not."""
    try:
        os.mkdir(name, dir_fd=folder)
    except FileExistsError:
        return
    if not root.gives:
        return
    fd = _entered(name, folder, path)
    try:
        if os.fstat(fd).st_uid == ROOT and not os.listdir(fd):
            above = os.fstat(folder)
            gift(fd, above.st_uid, above.st_gid)
    finally:
        os.close(fd)


def make_folder(path: str | os.PathLike[str], parents: bool = True) -> None:
    """The folder `path`, made where it is not there, with those above it where `parents`."""
    if not is_root() or _held(os.path.abspath(path)) is None:
        Path(path).mkdir(parents=parents, exist_ok=True)
        return
    with spot(path, _made if parents else None) as at:
        if at.name != ".":
            _made(at.name, at.folder, at.path, at.root)
            os.close(_entered(at.name, at.folder, at.path))


def read(path: str | os.PathLike[str], anew: bool = False) -> tuple[bytes, os.stat_result]:
    """The bytes of the file `path`, and its owner and mode, both from the descriptor that read them (`stream_at`)."""
    with stream(path, anew) as file:
        return file.read(), os.fstat(file.fileno())


def stream(path: str | os.PathLike[str], anew: bool = False) -> BinaryIO:
    """The file `path` open to be read, as `read` finds it."""
    with spot(path) as at:
        return stream_at(at, anew)


def stream_at(at: Spot, anew: bool = False) -> BinaryIO:
    """The file at `at` open to be read. What is opened is what is judged: for root, a link is not followed, a named pipe is
    not waited on, and nothing is read but a regular file that the clone's account may read too. `anew`: a file that `tessr`
    makes again whatever stands there, and whose text it never shows, so whatever else stands there is no file."""
    if at.folder is None:
        return open(at.path, "rb")
    try:
        fd = os.open(at.name, os.O_RDONLY | _FILE, dir_fd=at.folder)
    except OSError as refusal:
        found = at.stat()
        mode = stat.S_IFLNK if refusal.errno in LINK_MET else 0 if found is None else found.st_mode
        if mode == 0 or stat.S_ISREG(mode):
            raise type(refusal)(refusal.errno, refusal.strerror, at.path) from None
        raise _unread(at.path, mode, anew) from None
    found = os.fstat(fd)
    readable = _readable_by_owner(at.root, found)
    if stat.S_ISREG(found.st_mode) and (anew or readable and at.closed is None):
        return open(fd, "rb")
    os.close(fd)
    if stat.S_ISREG(found.st_mode):
        raise _kept_from(at.path, at.closed if readable else found.st_uid, at.root.owner)
    raise _unread(at.path, found.st_mode, anew)


def _unread(path: str, mode: int, anew: bool) -> Exception:
    """Why root's command does not read what stands at `path`, which is no regular file."""
    if anew:
        return FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
    return linked(path, "file") if stat.S_ISLNK(mode) else _no_file(path, mode)


def replaced(at: Spot, before: bytes | None) -> os.stat_result | None:
    """The file that root's command is about to replace at `at`, whose owner and mode the new one takes; None where none
    is. It holds `before`, what the command read there: so no text of a file that another account may not read, met at
    that path for a moment, goes into a file of that account's."""
    if before is None:
        found = at.stat() if at.gives else None
        if found is not None and stat.S_ISLNK(found.st_mode):
            raise linked(at.path, "file")
        if found is not None:
            raise moved(at.path)
        return None
    try:
        held, found = read(at.path)
    except FileNotFoundError:
        raise moved(at.path, "is gone") from None
    if held != before:
        raise moved(at.path)
    return found


def flush(folder: str | os.PathLike[str]) -> None:
    """The names in `folder` on the disk when this returns."""
    with spot(os.path.join(folder, "any")) as at:
        fd = os.open(folder, os.O_RDONLY) if at.folder is None else os.dup(at.folder)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def open_private(path: str | os.PathLike[str], flags: int) -> int:
    """The log or the lock at `path` open, made of mode 0600 where it is not there. For root, only a regular file with one
    name: another name can lie outside the clone. Anything else there is refused, and not waited on."""
    with spot(path) as at:
        if at.folder is None:
            return os.open(path, flags, 0o600)
        try:
            fd = os.open(at.name, flags | _FILE, 0o600, dir_fd=at.folder)
        except OSError as refusal:
            found = at.stat()
            if found is None or stat.S_ISREG(found.st_mode):
                raise type(refusal)(refusal.errno, refusal.strerror, at.path) from None
            raise _no_log(at.path, _KINDS.get(stat.S_IFMT(found.st_mode), "no regular file")) from None
        found = os.fstat(fd)
        if stat.S_ISREG(found.st_mode) and found.st_nlink <= 1:
            os.set_blocking(fd, True)
            return fd
        os.close(fd)
        raise _no_log(at.path, "a file with a second name" if stat.S_ISREG(found.st_mode)
                      else _KINDS.get(stat.S_IFMT(found.st_mode), "no regular file"))


def _no_log(path: str, kind: str) -> TesseraError:
    return fail(UNREACHABLE, path, "root's command writes a log or a lock only in a regular file with one name",
                "a regular file with one name, or nothing", f"{path} is {kind}",
                repair("once no tessr engine runs in this clone, by default 10 minutes after its last request: move "
                       f"{operand(path)} out of the way, then run the command again"))
