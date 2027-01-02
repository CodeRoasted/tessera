"""Per-clone runtime state under `$GIT_DIR/tessera/`: never in a branch, never shared."""

from __future__ import annotations

import errno
import json
import os
import re
import stat
import sys
import threading
import time
from collections.abc import Iterable
from contextlib import nullcontext, suppress
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any, Callable, NamedTuple

from . import clonefiles, deal, opened
from .clonefiles import read_regular as read_regular
from .errors import Diagnostic, TesseraError, fail, file_in_next, in_next, operand, visible
from .opened import OPEN as OPEN, link_text as link_text
from .wire import is_hex


BINARY = getattr(os, "O_BINARY", 0)
"""The flag every `os.open` that writes carries: on Windows, without it the C runtime opens a text-mode descriptor
whose writes turn each LF into CR LF, and an existing CR LF into CR CR LF (on Windows 11, CPython 3.12.10, surveyed
2026-10-28); elsewhere it is 0."""


RETRY_SECONDS = 2.0
RETRY_INTERVAL_SECONDS = 0.01
PROVISIONAL_FILE = "provisional.json"
DOORS_FILE = "doors.json"


TREE: list[str | None] = []
"""The git working tree that git gives where this command runs, None for none; empty until it was asked (`walk.git_tree`)."""


def current_folder() -> Path:
    """The folder that this process runs in, whole; refused (`untold`) where the system does not tell it."""
    try:
        return Path(os.getcwd())
    except OSError as refusal:
        raise untold(refusal) from None


def untold(refusal: OSError) -> TesseraError:
    """What a door answers where the system refused `os.getcwd` with `refusal`: `walk.Misplaced` below a folder closed to the
    account, which macOS tells the path of no folder of, else the same words of a folder that is gone."""
    from .walk import Misplaced  # here: only this refusal needs it

    closed = isinstance(refusal, PermissionError)
    path = _path_of_current() if closed else None
    place = "the current folder" if path is None else visible(path)
    away = f"run it outside {'this folder' if path is None else in_next(path, 'the folder named above')}"
    return (Misplaced if closed else TesseraError)(Diagnostic(
        "E-ENGINE-UNREACHABLE", place, "the system does not tell the path of the current folder",
        "a path that this account may look at" if closed else "a folder that is still there", f"{place}: {refusal.strerror}",
        f"{away}, or have a person open it to this account" if closed else away))


def _path_of_current() -> str | None:
    """The path of the current folder as macOS gives it for an open folder, which it does below a closed one too; None where
    the system has no such answer."""
    try:
        import fcntl

        fd = os.open(os.curdir, os.O_RDONLY)
    except (ImportError, OSError):
        return None
    try:
        return os.fsdecode(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).split(b"\0", 1)[0]) or None
    except (AttributeError, OSError):  # Linux names no such request
        return None
    finally:
        os.close(fd)


def _retried(action: Callable[[], None]) -> None:
    """`action`, retried on `PermissionError` every 10 ms for at most 2 s from the first refusal, then the refusal
    raised. On Windows a rename onto a file, or its deletion, is refused while another handle holds the file open
    without `FILE_SHARE_DELETE`, which Python's `open()` never grants: a reader of the same file, an antivirus scanner,
    an indexer (`PermissionError [WinError 5]` on Windows 11, CPython 3.12.10, surveyed 2026-10-28).
    Elsewhere the refusal is a lasting one, raised after the same 2 s."""
    deadline = None
    while True:
        try:
            action()
            return
        except PermissionError:
            now = time.monotonic()
            deadline = now + RETRY_SECONDS if deadline is None else deadline
            if now >= deadline:
                raise
            time.sleep(RETRY_INTERVAL_SECONDS)


def rename(source: Path, target: Path) -> None:
    """`os.replace(source, target)`, retried as `_retried` says; when it still fails, both keep their bytes. Each is named
    as `opened.spot` names it, as every file this module makes, reads or deletes."""
    def replace() -> None:
        with opened.spot(source) as made, opened.spot(target) as at:
            if made.folder is None and at.folder is None:
                os.replace(source, target)
            else:
                os.replace(made.name, at.name, src_dir_fd=made.folder, dst_dir_fd=at.folder)

    _retried(replace)


def read_bytes(path: Path, anew: bool = False) -> bytes:
    """`path`'s bytes, the read retried as `_retried` says: on Windows a file another thread or process is renaming a
    file onto refuses its readers for that moment (`PermissionError [Errno 13]`, a derived-index record read while it
    was written again, hosted windows-2025, CPython 3.12.10, 2026-12-04). `anew`: a file that `tessr` makes again
    whatever stands there, so for root a link is no file (`opened.read`)."""
    if anew and opened.is_root():
        return opened.read(path, anew)[0]
    read: list[bytes] = []
    _retried(lambda: read.append(clonefiles.content(path)))
    return read[0]


def read_message_file(path: Path) -> bytes | None:
    """`clonefiles.read_regular`, retried as `read_bytes` is: git may write the file while it is read."""
    read: list[bytes | None] = []
    _retried(lambda: read.append(clonefiles.read_regular(path)))
    return read[0]




def _unlinked(path: Path) -> None:
    with suppress(FileNotFoundError), opened.spot(path) as at:
        os.unlink(at.name, dir_fd=at.folder)


def remove(path: Path) -> None:
    """`path` deleted, retried as `_retried` says; an absent file is no failure."""
    _retried(lambda: _unlinked(path))


def freshen(path: Path) -> None:
    """`path`'s modification time set to now; one that is gone is no failure."""
    with suppress(FileNotFoundError), opened.spot(path) as at:
        if at.folder is None:
            os.utime(path)
        else:
            os.utime(at.name, dir_fd=at.folder, follow_symlinks=False)


def is_terminal(stream: Any) -> bool:
    """Whether `stream` is a terminal: `isatty()` on POSIX. On Windows `isatty()` is true of every character device,
    the null device `NUL` included (a door started with `< NUL`), so a stream is a terminal there when it is also a
    console, whose mode `GetConsoleMode` reads."""
    if not stream.isatty():
        return False
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    mode = wintypes.DWORD()
    return bool(kernel32.GetConsoleMode(msvcrt.get_osfhandle(stream.fileno()), ctypes.byref(mode)))


@deal.ensure(lambda folder, result: folder / HIGH_WATER_FILE not in result, message="the High-water marks survive a clear")
def forgotten(folder: Path) -> list[Path]:
    """What a clear deletes of `folder`, a clone's runtime state: all but its High-water marks, which the Ledgers outlive."""
    return [path for path in folder.iterdir() if path.name != HIGH_WATER_FILE]


def forget_all_but_marks(folder: Path) -> None:
    """Delete what a clear deletes of `folder` (`forgotten`)."""
    for path in forgotten(folder):
        if path.is_dir() and not path.is_symlink():
            remove_tree(path)
        else:
            remove(path)


def remove_tree(path: Path | str, quiet: bool = False) -> None:
    """The directory `path` deleted with everything under it, retried as `_retried` says. On Windows a read-only file
    cannot be deleted (`PermissionError [WinError 5]`), and git writes its pack files and loose objects read-only, so
    each file is made writable first, save with `quiet`, which tries once and leaves what it cannot delete; and a file a process that has just ended still held is refused for a moment
    (`PermissionError [WinError 32]`, a scratch object directory right after its `git cat-file` ended, hosted
    windows-2025, CPython 3.12.10, 2026-12-04). Elsewhere a file's mode does not decide its deletion."""
    import shutil  # here: only the deletion of a directory needs it, and every command line pays for an import at the top

    def remove() -> None:
        if os.name == "nt":
            for directory, _, files in os.walk(path):
                for name in files:
                    os.chmod(os.path.join(directory, name), stat.S_IWRITE)
        shutil.rmtree(at.name if at.folder is not None else path, dir_fd=at.folder)

    with suppress(FileNotFoundError) if quiet else nullcontext(), opened.spot(path) as at:
        if quiet:
            shutil.rmtree(at.name if at.folder is not None else path, ignore_errors=True, dir_fd=at.folder)
        else:
            _retried(remove)


_SCRATCH_NAME = re.compile(
    r"\.(?:.*\.)?tmp"  # a file written whole (`temporary_name`)
    r"|(?:\.|tmp_).+\.[0-9]+\.[0-9]+"  # what one thread makes beside its place (`move`, `objectview`)
    r"|tessr-(?:objects|scan)-.+"  # under the temporary folder
    r"|\.prune-.*|\.view\.[0-9]+"  # put aside to be deleted
    r"|.*\.git\.failed",  # a record of an earlier build, which none reads
    re.DOTALL)


@dataclass(frozen=True)
class Scratch:
    """A file or a folder that Tessera made for itself and that nobody reads any more: no Ledger, no lock, no mark and no
    file of the user."""

    path: Path

    @deal.ensure(lambda self, result: _SCRATCH_NAME.fullmatch(self.path.name) is not None,
                 message="a scratch path has a name that Tessera gives to its scratch alone")
    def __post_init__(self) -> None:
        pass


LEFT_TOLD: list[Callable[[str], None]] = []
"""The engine's log, which each scratch path left in place is told to; none in a process that has no log."""


def discard(scratch: Scratch, wait: bool = True) -> None:
    """`scratch` deleted, with everything under it, or left and told to the engine's log: no answer depends on it, so
    no refusal is raised. `wait` while what has just used it may hold it (`_retried`); one that an ended process
    left is tried once, since the next start tries it again."""
    path, why = scratch.path, ""
    try:
        if not clonefiles.is_folder(path) or clonefiles.is_link(path):
            (remove if wait else _unlinked)(path)
            return
        if wait:
            with suppress(FileNotFoundError):
                remove_tree(path)
            return
    except NotADirectoryError:
        return
    except (OSError, TesseraError) as refusal:
        why = f": {said(refusal) if isinstance(refusal, OSError) else refusal.diagnostics[0].found}"
    with suppress(OSError, TesseraError):
        if clonefiles.is_folder(path) and not clonefiles.is_link(path):
            remove_tree(path, quiet=True)
    with suppress(OSError, TesseraError, ValueError):  # a log that cannot be written is no answer either
        if LEFT_TOLD and clonefiles.stands(path):
            LEFT_TOLD[0](f"left {path}, which the system did not let it delete{why}")


TEMPORARY_NAME_BYTES = 180
"""What a temporary file's name keeps of its file's: with a pid, a thread and the points between, under 255 bytes."""


def temporary_name(path: Path) -> Path:
    """The temporary file a write of `path` fills before its rename: in the same directory, named after the process
    and the thread, so two threads of one engine writing one file never share it: on Windows the second rename of a
    shared one is refused, on POSIX one writer finds it gone. A file name may be 255 bytes long, so the temporary one
    holds at most the first `TEMPORARY_NAME_BYTES` of it. Root's is one that nobody can foretell, so that another account
    cannot take it first."""
    name = path.name.encode("utf-8", "surrogateescape")
    kept = path.name if len(name) <= TEMPORARY_NAME_BYTES else name[:TEMPORARY_NAME_BYTES].decode("utf-8", "ignore")
    if opened.is_root():
        import secrets  # root's alone: no other command pays for it

        return path.with_name(f".{kept}.{os.getpid()}.{threading.get_ident()}.{secrets.token_hex(8)}.tmp")
    return path.with_name(f".{kept}.{os.getpid()}.{threading.get_ident()}.tmp")


class Unwritten(OSError):
    """The OS refused a file's bytes, their sync, their close or their rename into place: `filename` is the file asked
    for, which holds what it held before, or is not there when it was not. The kind of the OS's error is kept: a
    `PermissionError` is caught as one still (`unwritten`)."""


class _UnwrittenHeld(Unwritten, PermissionError):
    pass


class _UnwrittenNowhere(Unwritten, FileNotFoundError):
    pass


def unwritten(path: Path, refusal: OSError) -> Unwritten:
    """`refusal`, met while writing the file `path`, as the refusal of that file."""
    kind = next((kind for kind in (_UnwrittenHeld, _UnwrittenNowhere) if isinstance(refusal, kind.__bases__[1])), Unwritten)
    return kind(refusal.errno, refusal.strerror or str(refusal), str(path), getattr(refusal, "winerror", None))


def write_all(fd: int, data: bytes) -> None:
    """Every byte of `data` to `fd`: `os.write` stores what fits and answers how many bytes that was, so on a disk
    almost full a short count is all it says, and only the next write is refused."""
    left = memoryview(data)
    while len(left):
        count = os.write(fd, left)
        if count == 0:
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        left = left[count:]


def _fill(scratch: Scratch, fd: int, data: bytes, sync: bool, given: Callable[[int], None] = lambda fd: None) -> None:
    """`data` whole in `scratch`, the new file `fd` is open on, `given` to its owner, synced with `sync` and closed; on any
    failure, the file deleted: a file system may refuse its room at the write, at the sync or at the close."""
    try:
        try:
            write_all(fd, data)
            given(fd)
            if sync:
                os.fsync(fd)
        finally:
            os.close(fd)
    except BaseException:
        discard(scratch)
        raise


def _created(path: Path, mode: int) -> int:
    with opened.spot(path) as at:
        return os.open(at.name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | BINARY, mode, dir_fd=at.folder)


def extended(path: Path) -> Path:
    """`path` as Windows takes one of 260 characters or more whatever the machine's settings, in full and after a mark of
    its own; `path` itself on every other system."""
    full = str(path)
    if os.name != "nt" or full.startswith("\\\\?\\"):
        return path
    full = os.path.abspath(path)
    return Path(f"\\\\?\\UNC\\{full[2:]}" if full.startswith("\\\\") else f"\\\\?\\{full}")


def write_whole(path: Path, data: bytes, create: Callable[[Path], int], sync: bool = True,
                place: Callable[[Path, Path], None] = rename, given: Callable[[int], None] = lambda fd: None) -> None:
    """`data` at `path`, whole or not at all: every byte in a temporary file beside it, which `create` opens, synced and
    closed, then moved over `path` by `place`. Post: `path` holds `data`; or `Unwritten`, `path` as it was, and no
    temporary file."""
    tmp = temporary_name(path)
    try:
        _fill(Scratch(tmp), create(tmp), data, sync, given)
        try:
            place(tmp, path)
        except BaseException:
            discard(Scratch(tmp))
            raise
    except OSError as refusal:
        raise unwritten(path, refusal) from refusal


ON_WRITE: ContextVar[Callable[[Path], None] | None] = ContextVar("tessr_on_write", default=None)
"""Given the path of each whole file that this thread puts in its place, while a side effect runs (`acted.acting`)."""


def _wrote(path: Path) -> None:
    told = ON_WRITE.get()
    if told is not None:
        told(path)


def write_atomic(path: Path, data: bytes, mode: int = 0o644, sync: bool = True,
                 place: Callable[[Path, Path], None] = rename, before: bytes | None = None) -> None:
    """`write_whole` with a temporary file of `mode`; the rename is retried for at most 2 s while another handle holds
    `path` open (`rename`). In root's own cache, which holds whole documents, each file is root's alone. `before`: the bytes that this write's caller read at `path`, which `data` rewrites. For root
    the file must still hold them, and the new one takes its owner and its mode (`opened.replaced`); in a working tree,
    a new file is given to the owner of its folder."""
    with opened.spot(path) as at:
        if at.root is None:
            write_whole(path, data, lambda tmp: _created(tmp, mode), sync, place)
            _wrote(path)
            return
        old = opened.replaced(at, before)

        def given(fd: int) -> None:
            if old is not None:
                opened.gift(fd, old.st_uid, old.st_gid)
                os.fchmod(fd, old.st_mode & 0o777)
            elif at.gives:
                above = os.fstat(at.folder)
                opened.gift(fd, above.st_uid, above.st_gid)

        alone = old is not None or at.root.own
        write_whole(path, data, lambda tmp: _created_new(tmp, 0o600 if alone else mode), sync, place, given)
    _wrote(path)


_PROMISED = re.compile(rb"(?:[0-9a-f]{40,64} [^\n]+\n)*")
"""What git writes in the mark of a pack that it fetched from a promisor remote: the ids and the refs it asked for."""


def unseal() -> None:
    """In another account's clone, each mark of a pack that root's git fetched from a promisor remote (`.promisor`) made
    readable: git gives it the mode 0600 whatever the umask, and a copy of the clone that lacks it is read as damaged.

    A new file takes its place, and only where it holds what git writes there: the account can give this name to a
    secret of root's, such as `engine.json`, whose mode must then not change, nor its text be copied."""
    clone = opened.CLONE
    if clone.owner == opened.ROOT:
        return
    for folder in clone.folders.values():
        if folder.gives:
            continue
        packs = f"{folder.path}/objects/pack"
        try:
            with opened.spot(f"{packs}/any") as at:
                assert at.folder is not None
                changed = os.fstat(at.folder).st_mtime_ns
                if clone.unsealed.get(packs) == changed:
                    continue
                for name in os.listdir(at.folder):
                    if name.endswith(".promisor"):
                        unseal_mark(Path(packs, name))
                clone.unsealed[packs] = os.fstat(at.folder).st_mtime_ns
        except (OSError, TesseraError):
            continue


def unseal_mark(mark: Path) -> None:
    """The mark `mark` of a pack that root's git fetched made readable, where it holds what git writes there."""
    data, found = opened.read(mark, anew=True)
    if found.st_uid == opened.ROOT and not found.st_mode & 0o044 and _PROMISED.fullmatch(data):
        write_atomic(mark, data, mode=0o444, sync=False)


def _created_new(path: Path, mode: int) -> int:
    with opened.spot(path) as at:
        return os.open(at.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=at.folder)


def move(source: Path, target: Path, prefix: str) -> None:
    """The file `source` renamed to `target`; from another disk, copied first beside `target`, under a name that starts with
    `prefix`. Post: `target` is whole; or `Unwritten`, no file at `target` and none beside it."""
    try:
        try:
            rename(source, target)
        except OSError as refusal:
            if refusal.errno != errno.EXDEV:
                raise
            beside = target.with_name(f"{prefix}{target.name}.{os.getpid()}.{threading.get_ident()}")
            try:
                _copied(source, beside)
                rename(beside, target)
            except BaseException:
                discard(Scratch(beside))
                raise
    except OSError as refusal:
        raise unwritten(target, refusal) from refusal


def _copied(source: Path, target: Path) -> None:
    """The file `source`, its bytes and its mode, at `target`; for root, each named from the folder that it opened."""
    import shutil  # as in `remove_tree`

    if not opened.is_root():
        shutil.copy(source, target)
        return
    with opened.stream(source) as held, open(_created_new(target, 0o600), "wb") as made:
        shutil.copyfileobj(held, made)
        os.fchmod(made.fileno(), os.fstat(held.fileno()).st_mode & 0o777)


def write_new(path: Path, data: bytes) -> bool:
    """A file created at `path` with `data`, its missing parent directories too; False, and nothing written, when `path`
    exists or lies under a file. `path` is taken by an empty file, which the whole one then replaces, so a process killed
    here leaves no part of a document. Post: `path` holds `data`, synced; or `Unwritten`, and no file at `path`."""
    try:
        try:
            with opened.spot(path) as at:
                if at.kept is None:
                    opened.make_folder(path.parent)
            _taken(path)
        except (FileExistsError, NotADirectoryError):
            return False
    except OSError as refusal:
        raise unwritten(path, refusal) from refusal
    try:
        write_atomic(path, data, before=b"")
    except BaseException:
        with suppress(OSError):  # the failure that ended the write is the one to tell
            remove(path)
        raise
    return True


def _taken(path: Path) -> None:
    """The empty file `path`, made where nothing stands."""
    with opened.spot(path) as at:
        fd = os.open(at.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | BINARY, 0o644, dir_fd=at.folder)
        try:
            if at.gives:
                above = os.fstat(at.folder)
                opened.gift(fd, above.st_uid, above.st_gid)
        finally:
            os.close(fd)


def nameless(path: Path) -> int:
    """A new file at `path` opened for writing, which the OS frees once this process ends, however it ends: its name is
    deleted at once on POSIX, and by Windows with its last handle (`O_TEMPORARY`). A name that cannot be deleted while
    the file is open is left to the caller."""
    if opened.is_root():
        fd = _created_new(path, 0o600)
    else:
        with opened.spot(path) as at:
            fd = os.open(at.name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | BINARY | getattr(os, "O_TEMPORARY", 0), 0o600, dir_fd=at.folder)
    if os.name != "nt":
        with suppress(OSError), opened.spot(path) as at:
            os.unlink(at.name, dir_fd=at.folder)
    return fd


_NO_ROOM = {errno.ENOSPC, errno.EDQUOT}
_WINDOWS_NO_ROOM = {39: "ERROR_HANDLE_DISK_FULL", 112: "ERROR_DISK_FULL"}


def said(refusal: OSError) -> str:
    """What the OS says of `refusal`, then its name: `No space left on device (ENOSPC)`."""
    name = _WINDOWS_NO_ROOM.get(getattr(refusal, "winerror", None)) or errno.errorcode.get(refusal.errno or 0,
                                                                                         type(refusal).__name__)
    return f"{refusal.strerror or refusal} ({name})"


def no_room(refusal: BaseException) -> bool:
    """Whether `refusal` is a named file the disk, or its user's quota on it, has no room for."""
    return (isinstance(refusal, OSError) and refusal.filename is not None
            and (refusal.errno in _NO_ROOM or getattr(refusal, "winerror", None) in _WINDOWS_NO_ROOM))


def no_room_refusal(path: str, refusal: OSError, phase: str, resend: bool) -> TesseraError:
    """`E-ENGINE-EXHAUSTED` for the file `path`, which `no_room` says the disk cannot take; `resend`, whether the request
    changed nothing and is sent again as it is."""
    then = "send the request again" if resend else \
        "read the state before sending it again: tessr status && git status"
    return fail("E-ENGINE-EXHAUSTED", "engine", "the disk has no room for a file the request writes",
                "room for the whole file", f"{path}: {said(refusal)}, {phase}",
                f"free space on the disk that holds {file_in_next(path)}, then {then}")


PRIVATE_SDDL = "D:P(A;;FA;;;{sid})"
"""The DACL `engine.json` carries on Windows (ADR-3.2): protected from inheritance, one ACE granting full control to
the engine process's user SID."""


def lock_holder_step(lock: PurePath) -> str:
    """The step that finds the process holding the engine lock at `lock` on this OS, and ends it: the `next` of a
    refusal whose engine keeps its lock after a stop (the step that finds the lock's holder; AC-242). It names no pid:
    the one
    `engine.json` names may since belong to another program. It names `lock`, written with `/`, so a person with several
    clones ends the holder of this one's; on Windows the search term stays the file name, since Resource Monitor
    matches handle names, which it writes with `\\`."""
    if os.name == "nt":
        return ("Resource Monitor (resmon), CPU, Associated Handles, searching engine.lock, lists the processes that "
                f"hold an engine lock; end the one whose handle name is {operand(lock.as_posix())}")
    return f"end the process that holds this clone's engine lock, which this command names: lsof {operand(lock.as_posix())}"


def log_holder_step(log: PurePath) -> str:
    """The step that finds an engine process that released its lock and still runs, and ends it: the `next` of a stop
    that waited for that process, which only a stop on Windows does (the step that finds the lock's holder).
    The process holds the engine log at `log` as its standard streams until it ends; it names no pid, and `log` written
    with `/`, as `lock_holder_step` does."""
    return ("Resource Monitor (resmon), CPU, Associated Handles, searching engine.log, lists the processes that hold an "
            f"engine log; end the one whose handle name is {operand(log.as_posix())}")


def write_private(path: Path, data: bytes) -> None:
    """`data` at `path` readable by this process's account only, from the file's creation (ADR-3.2, AC-193): on
    Linux and macOS mode 0600; on Windows, where the mode is not enforced, the temporary file is created by
    `CreateFileW` (`CREATE_NEW`) with the protected one-ACE DACL `PRIVATE_SDDL` before any byte is written, then
    moved by the same `rename` as every other write, which keeps its DACL."""
    if os.name != "nt":
        write_atomic(path, data, mode=0o600)
        return
    write_whole(path, data, _create_private)


def _create_private(path: Path) -> int:
    """A new file at `path` holding `PRIVATE_SDDL`'s DACL for the process token's user, opened for writing in binary
    mode; `FileExistsError` when `path` exists."""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("descriptor", ctypes.c_void_p), ("inherit", wintypes.BOOL)]

    def checked(result, call: str):
        if not result:
            raise ctypes.WinError(ctypes.get_last_error(), f"{call} for {path}")
        return result

    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                             ctypes.POINTER(wintypes.DWORD)]
    advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
    token_query, token_user, sddl_revision = 0x0008, 1, 1
    generic_write, create_new, file_attribute_normal = 0x40000000, 1, 0x80
    invalid_handle = wintypes.HANDLE(-1).value
    token = wintypes.HANDLE()
    checked(advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), token_query, ctypes.byref(token)),
            "OpenProcessToken")
    try:
        needed = wintypes.DWORD()
        advapi32.GetTokenInformation(token, token_user, None, 0, ctypes.byref(needed))
        buffer = ctypes.create_string_buffer(needed.value)
        checked(advapi32.GetTokenInformation(token, token_user, buffer, needed, ctypes.byref(needed)),
                "GetTokenInformation")
    finally:
        kernel32.CloseHandle(token)
    sid_text = wintypes.LPWSTR()
    checked(advapi32.ConvertSidToStringSidW(ctypes.c_void_p.from_buffer(buffer).value, ctypes.byref(sid_text)),
            "ConvertSidToStringSidW")
    try:
        sddl = PRIVATE_SDDL.format(sid=sid_text.value)
    finally:
        kernel32.LocalFree(sid_text)
    descriptor = ctypes.c_void_p()
    checked(advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, sddl_revision, ctypes.byref(descriptor),
                                                                         None),
            "ConvertStringSecurityDescriptorToSecurityDescriptorW")
    try:
        attributes = SecurityAttributes(ctypes.sizeof(SecurityAttributes), descriptor, False)
        handle = kernel32.CreateFileW(str(path), generic_write, 0, ctypes.byref(attributes), create_new,
                                      file_attribute_normal, None)
        if handle == invalid_handle:
            error = ctypes.get_last_error()
            if error == 80:
                raise FileExistsError(17, "the file exists", str(path))
            raise ctypes.WinError(error, f"CreateFileW for {path}")
    finally:
        kernel32.LocalFree(descriptor)
    return msvcrt.open_osfhandle(handle, os.O_WRONLY | BINARY)


def pid_space() -> str | None:
    """The pid space this process's pid is a number in (its pid line): on Linux the target of
    `/proc/self/ns/pid`, the pid namespace; None elsewhere, and when that link cannot be read."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        return os.readlink("/proc/self/ns/pid")
    except OSError:
        return None


CLONE_ID_FILE = "clone-id"
CLONE_ID_LOCK = "clone-id.lock"
_CLONE_ID_HEX = 32


def _recorded_clone_id(data: bytes | None) -> tuple[str, str] | None:
    """`clone-id`'s bytes as the clone id and the `<device> <inode>` of the `$GIT_DIR` it was drawn for, its one format,
    two lines; None for no file, and for bytes in no other form."""
    if data is None:
        return None
    try:
        lines = data.decode("ascii").split("\n")
    except UnicodeDecodeError:
        return None
    if len(lines) != 3 or lines[2] != "" or not is_hex(lines[0], _CLONE_ID_HEX):
        return None
    fields = lines[1].split(" ")
    if len(fields) != 2 or not all(field.isdigit() for field in fields):
        return None
    return lines[0], lines[1]


def _read_or_none(path: Path) -> bytes | None:
    try:
        return read_bytes(path, anew=True)
    except FileNotFoundError:
        return None


_MARKS = threading.Lock()
_ANSWERS = threading.Lock()
"""Held from the read of the High-water file to the write that follows from it, and never while a git runs (ADR-2.2): one
engine serves a clone, and each of its environments has a `Runtime` of its own."""
HIGH_WATER_FILE = "high-water.json"
"""This clone's High-water mark of each Ledger (ADR-2.2), under `$GIT_DIR/tessera/`."""
HELD_FILE = "held.json"
"""What its runs found of the Ledger heads that git still holds (`Runtime.held_read`), beside it."""


def _is_commit(found: Any) -> bool:
    return is_hex(found, 40) or is_hex(found, 64)


def _is_held(found: Any) -> bool:
    if not (isinstance(found, dict) and isinstance(found.get("log"), str | None) and type(found.get("at", 0)) in (int, float)
            and isinstance(found.get("heads"), list) and isinstance(found.get("unread", []), list)):
        return False
    return all(map(_is_commit, found.get("unread", []))) and all(
        isinstance(head, dict) and _is_commit(head.get("head"))
        and type(head.get("counter")) is int and isinstance(head.get("numbers"), list)
        and all(type(number) is int for number in head["numbers"]) for head in found["heads"])


def _held_in(data: bytes | None) -> dict[str, dict[str, Any]]:
    try:
        read = json.loads(data.decode("utf-8")) if data is not None else {}
    except ValueError:
        return {}
    return {ref: one for ref, one in read.items() if _is_held(one)} if isinstance(read, dict) else {}


_JSON_KINDS = {list: "array", str: "string", int: "number", float: "number", bool: "boolean", type(None): "null"}


def held_clone_id(git_dir: Path) -> str | None:
    """The clone id the clone at `git_dir` holds (`Runtime.clone_id`), None when it holds none of its own yet: read, never
    drawn."""
    recorded = _recorded_clone_id(_read_or_none(git_dir / "tessera" / CLONE_ID_FILE))
    at = clonefiles.seen(git_dir)
    return recorded[0] if None not in (recorded, at) and recorded[1] == f"{at.st_dev} {at.st_ino}" else None


class Answer(NamedTuple):
    """What a fetch of the ledgers that succeeded was read with (ADR-22.2.5): the remote's name, its address as a digest,
    and the commit of the default branch, None where the clone locates none. No remote where no fetch answers."""

    turn: int = 0
    """How many answers ended before this one: two of one fetch's source with another's between them are not equal."""
    remote: str | None = None
    address: str | None = None
    commit: str | None = None
    ledgers: tuple[str, ...] = ()
    """The Ledgers, in order, that the view held once that fetch had ended, or that a read met there since: it says of none
    of them that it does not exist, whatever a plain `git fetch --prune` took from the view."""

    def holds(self, remote: str, address: str | None, commit: str | None) -> bool:
        """Whether it answers for `remote` at `address` and a default branch at `commit`: a Ledger it does not name does
        not exist yet. The remote's name counts too, since the clone holds one view per name."""
        return address is not None and (self.remote, self.address, self.commit) == (remote, address, commit)

    def stands(self, now: Answer) -> bool:
        """Whether `now`, the clone's answer at present, is still this one, whatever Ledger a read named since."""
        return self._replace(ledgers=()) == now._replace(ledgers=())


class Runtime:
    _answered = Answer()

    def __init__(self, git_dir: Path):
        self.dir = git_dir / "tessera"
        opened.make_folder(self.dir)
        self.git_dir = git_dir.resolve().as_posix()
        """The path of `$GIT_DIR`, every link resolved: the directory a client names in `X-Tessera-Git-Dir`, and the one
        whose device and inode its engine records at start and judges every request by (ADR-3.2)."""

    @classmethod
    def at(cls, directory: Path, served: str, opened_folder: Any = None) -> "Runtime":
        """The runtime of an engine that serves no clone (a knowledge folder's, ADR-30.2.7): its files in `directory`,
        created when missing, or that of the open folder `opened_folder`, and `served`, the resolved path of what it serves,
        where a clone's runtime names its `$GIT_DIR`."""
        runtime = cls.__new__(cls)
        runtime.dir = directory
        runtime.opened = opened_folder
        if opened_folder is None:
            opened.make_folder(runtime.dir)
        runtime.git_dir = served
        return runtime

    @property
    def lock_path(self) -> Path:
        return self.dir / "engine.lock"

    @property
    def endpoint_path(self) -> Path:
        return self.dir / "engine.json"

    @property
    def log_path(self) -> Path:
        return self.dir / "engine.log"

    def clone_id(self) -> str:
        """The clone id (ADR-3.2, UGD-15): `clone-id` holds it on its first line, and on its second the device and the
        inode of the `$GIT_DIR` it was drawn for, `<device> <inode>`. A file recording another device or inode is a
        copied clone's: a new id is drawn; a clone moved within one file system keeps its inode, so its id. A file that
        does not hold both lines, missing or in any other form, draws one too. The file is read as it stands, then, when
        it must be drawn, read again and written under the OS lock on `clone-id.lock`, to a temporary file of the same
        directory moved over it (`write_atomic`): a reader never sees it torn, and two processes of one clone that find
        it to draw, a client and the engine it starts, draw one id between them."""
        from .lock import exclusive, open_lock  # lock.py imports this module's BINARY, so it is imported here

        with opened.spot(self.dir.parent) as at:
            found = os.stat(self.dir.parent if at.folder is None else at.name, dir_fd=at.folder)
        place = f"{found.st_dev} {found.st_ino}"
        path = self.dir / CLONE_ID_FILE
        recorded = _recorded_clone_id(_read_or_none(path))
        if recorded is not None and recorded[1] == place:
            return recorded[0]
        fd = open_lock(self.dir / CLONE_ID_LOCK)
        try:
            with exclusive(fd):
                recorded = _recorded_clone_id(_read_or_none(path))
                if recorded is not None and recorded[1] == place:
                    return recorded[0]
                import secrets  # here: only a clone with no id yet draws one, and `tessr --version` imports this module

                drawn = secrets.token_hex(_CLONE_ID_HEX // 2)
                write_atomic(path, f"{drawn}\n{place}\n".encode("ascii"))
                return drawn
        finally:
            os.close(fd)

    def _held(self, name: str) -> tuple[Any, bytes | None]:
        """The value of the file `name` and the bytes that gave it, None and None where there is no such file."""
        try:
            data = read_bytes(self.dir / name)
        except FileNotFoundError:
            return None, None
        return json.loads(data.decode("utf-8")), data

    def _write_json(self, name: str, value: Any, before: bytes | None) -> None:
        """`value` in the file `name`, which held `before`, None where it was not there."""
        text = json.dumps(value, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
        write_atomic(self.dir / name, text.encode("utf-8", "backslashreplace"), before=before)

    def _write_marks(self, marks: dict[str, dict[str, Any]], before: bytes | None) -> None:
        """Write the High-water file, which held `before`, on the disk when this returns: its rename too, which `write_atomic` leaves to the
        system (ADR-2.2). Windows opens no directory to flush one."""
        self._write_json(HIGH_WATER_FILE, marks, before)
        if os.name != "nt":
            try:
                opened.flush(self.dir)
            except OSError as refusal:
                raise unwritten(self.high_water_path, refusal) from refusal

    # High-water marks: registry -> {"ledger": sha, "counter": n}.
    @property
    def high_water_path(self) -> Path:
        return self.dir / HIGH_WATER_FILE

    def high_water_location(self) -> str:
        """The High-water file as a refusal locates it (ADR-34.2.7): `.git/tessera/high-water.json` in a plain clone,
        whose git directory is the worktree's `.git`; its whole path otherwise."""
        path = PurePath(self.git_dir)
        return f".git/tessera/{HIGH_WATER_FILE}" if path.name == ".git" else (path / "tessera" / HIGH_WATER_FILE).as_posix()

    def high_water(self) -> dict[str, dict[str, Any]]:
        """This clone's marks, read whole (ADR-2.2): none when the file is absent. A file that is no JSON object of
        marks, each `{"ledger": <commit>, "counter": <n>}`, is refused `E-ALLOC-MARK` at the file (ADR-34.2.7): it is the
        clone's protection against a rewound Ledger, so it is never read as empty, and only `tessr system fetch
        --rebuild-marks` writes it again."""
        return self._marks()[0]

    def _marks(self) -> tuple[dict[str, dict[str, Any]], bytes | None]:
        """`high_water`, and the bytes it was read from."""
        marks, data, found = self._high_water_read()
        if found is not None:
            raise fail("E-ALLOC-MARK", self.high_water_location(), "this clone's record of the ledger heads it saw does "
                       "not read", "one mark per registry", found,
                       "rebuild it from this clone's ledger view: tessr system fetch --rebuild-marks")
        return marks, data

    def high_water_read(self) -> dict[str, dict[str, Any]] | None:
        """This clone's marks as a judgement reads them (ADR-2.2): None when the High-water file does not read, never a
        refusal: a judgement then reads the view as it stands (ADR-34.2.7), and no mark moves by what it read."""
        marks, _, found = self._high_water_read()
        return marks if found is None else None

    def held_read(self) -> dict[str, dict[str, Any]]:
        """What this clone's runs found of the Ledger heads git holds, by the ref of the view (ADR-2.2): `log`, the text of
        the entry written in git's log of that view before the last search, `at`, the date of that search in seconds,
        `heads`, each `{"head", "counter", "numbers"}`, and `unread`, the heads whose files a partial clone lacks and the remote
        no longer gives. An entry in any other form is left out, and a file that does not read holds none: the next run that
        gives a number searches again."""
        try:
            return _held_in(_read_or_none(self.dir / HELD_FILE))
        except OSError:
            return {}

    def held_write(self, ref: str, found: dict[str, Any]) -> None:
        """Record `found` (`held_read`) for `ref`. A file that cannot be written refuses nothing: the next run searches."""
        with suppress(OSError):
            before = _read_or_none(self.dir / HELD_FILE)
            self._write_json(HELD_FILE, {**_held_in(before), ref: found}, before)

    def high_water_found(self) -> str | None:
        """What the High-water file holds that is no mark (ADR-34.2.7), as a refusal's `found` says it; None when the
        file is absent or reads."""
        return self._high_water_read()[2]

    def _high_water_read(self) -> tuple[dict[str, dict[str, Any]], bytes | None, str | None]:
        """The marks, the bytes they were read from, and what those hold that is no mark."""
        try:
            data = read_bytes(self.high_water_path)
        except FileNotFoundError:
            return {}, None, None
        try:
            marks = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return {}, data, "a file that is no JSON"
        if not isinstance(marks, dict):
            return {}, data, f"a JSON {_JSON_KINDS.get(type(marks), 'value')}, no object"
        for registry, mark in marks.items():
            if not isinstance(mark, dict) or not (is_hex(mark.get("ledger"), 40) or is_hex(mark.get("ledger"), 64)) \
                    or type(mark.get("counter")) is not int or mark["counter"] < 0:
                return {}, data, f"the mark of {registry}, which holds no ledger commit and counter"
        return marks, data, None

    def rebuild_high_water(self, marks: dict[str, dict[str, Any]]) -> None:
        """Write `marks` in place of a High-water file that does not read (ADR-34.2.7), never one that reads."""
        with _MARKS:
            _, before, found = self._high_water_read()
            if found is not None:
                self._write_marks(marks, before)

    def move_high_water(self, registry: str, judged: str | None, ledger: str, counter: int) -> bool:
        """The mark of `registry` moved to `ledger`, only while it is still at `judged`, None for none; whether it was."""
        with _MARKS:
            marks, before = self._marks()
            if marks.get(registry, {}).get("ledger") != judged:
                return False
            mark = {"ledger": ledger, "counter": counter}
            if marks.get(registry) != mark:
                self._write_marks({**marks, registry: mark}, before)
            return True

    def record_fetch(self) -> None:
        """Leave the High-water file after a fetch of the ledgers, holding no mark where the remote holds no Ledger: that
        it is there shows that the remote was read (`has_fetched`, ADR-8.2)."""
        with _MARKS:
            if not clonefiles.exists(self.high_water_path):
                self._write_marks({}, None)

    @property
    def answered(self) -> Answer:
        """What the clone's last fetch of the ledgers answered, in memory alone (ADR-22.2.5): one for the clone, whichever
        environment fetched, since it belongs to the view that the same fetch wrote."""
        return self._answered

    def fetch_begins(self, remote: str, address: str | None) -> None:
        """A fetch of the ledgers of `remote`, at `address` (`Git.fetch_address`), None where that is not known, is about to
        begin: an answer it is not known to read again ends, since the view it stands for may change."""
        with _ANSWERS:
            if address is None or (remote, address) != (self._answered.remote, self._answered.address):
                self._answered = Answer(self._answered.turn + 1)

    def fetch_answered(self, remote: str, address: str | None, commit: str | None, ledgers: Iterable[str]) -> None:
        """The fetch that `fetch_begins` told of succeeded, read with the default branch at `commit`, and left `ledgers` in
        the view. Not kept without an address, nor once the request's reader has failed (ADR-29.2.2): one more fetch then answers."""
        from .gitio import failed  # gitio.py imports this module, so it is imported here

        if address is not None and not failed():
            with _ANSWERS:
                self._answered = Answer(self._answered.turn, remote, address, commit, tuple(sorted(ledgers)))

    def ledgers_met(self, answer: Answer, ledgers: Iterable[str]) -> None:
        """A read that took `answer` met `ledgers` in the view: the answer names them from here on, unless
        the request's reader has failed."""
        from .gitio import failed  # gitio.py imports this module, so it is imported here

        met = set() if failed() else set(ledgers)
        with _ANSWERS:
            if self._answered.remote is not None and answer.stands(self._answered) and not met <= set(self._answered.ledgers):
                self._answered = self._answered._replace(ledgers=tuple(sorted(met | set(self._answered.ledgers))))

    def has_fetched(self) -> bool:
        """Whether a fetch of the ledgers ever succeeded in this clone (ADR-8.2)."""
        return clonefiles.exists(self.high_water_path)

    def end_high_water(self, registry: str, judged: str) -> bool:
        """The mark of `registry` ended, only while it is still at `judged`; whether it was."""
        with _MARKS:
            marks, before = self._marks()
            if marks.get(registry, {}).get("ledger") != judged:
                return False
            marks.pop(registry)
            self._write_marks(marks, before)
            return True

    # The provisional sequence (UGD-15): {"next": k}, the `k` of this clone's next Provisional id, counting its
    # provisional mints across all its registries. It records no draft: the tree and the ledgers' maps are a draft's
    # whole state (ADR-2.2).
    def next_provisional(self) -> int:
        """The `k` of this clone's next Provisional id, the sequence advanced past it."""
        held, before = self._held(PROVISIONAL_FILE)
        k = 1 if before is None else held["next"]
        self._write_json(PROVISIONAL_FILE, {"next": k + 1}, before)
        return k

    # Door states: door -> "open" | "closed"; an absent file or door is open.
    def doors(self) -> dict[str, str]:
        return self._held(DOORS_FILE)[0] or {}

    def set_door(self, door: str, state: str) -> None:
        held, before = self._held(DOORS_FILE)
        self._write_json(DOORS_FILE, {**(held or {}), door: state}, before)
