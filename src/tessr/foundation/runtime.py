"""Per-clone runtime state under `$GIT_DIR/tessera/`: never in a branch, never shared."""

from __future__ import annotations

import errno
import json
import os
import stat
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path, PurePath
from typing import Any, Callable
from weakref import WeakValueDictionary

from .errors import Diagnostic, TesseraError, fail, file_in_next, in_next, operand, visible
from .wire import is_hex


BINARY = getattr(os, "O_BINARY", 0)
"""The flag every `os.open` that writes carries: on Windows, without it the C runtime opens a text-mode descriptor
whose writes turn each LF into CR LF, and an existing CR LF into CR CR LF (on Windows 11, CPython 3.12.10, surveyed
2026-10-28); elsewhere it is 0."""
UNFOLLOWED = os.O_RDONLY | BINARY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
"""Opens a file to read it, never through a link in its place, nor waiting for a pipe's writer."""
LINK_MET = frozenset({errno.ELOOP, errno.EMLINK})
"""What the system answers `UNFOLLOWED` where a link stands."""


RETRY_SECONDS = 2.0
RETRY_INTERVAL_SECONDS = 0.01
PROVISIONAL_FILE = "provisional.json"


OPEN: WeakValueDictionary[str | tuple[int, str], Any] = WeakValueDictionary()
"""The folders whose files are named from the open folder, by path: the cache folder of each knowledge folder that this
process reaches, judged (`walk.enter_cache`), for as long as the `Runtime` that keeps its files there; and a folder of the
working tree while a file is written in it (`ownfiles`), by the thread that writes too: it closes the folder after, and no
other thread may hold it then."""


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


@contextmanager
def spot(path: str | os.PathLike[str]) -> Iterator[tuple[str | os.PathLike[str], int | None]]:
    """How `path` is named: from its open folder, the name there and the folder's descriptor, or as it is, and None. A
    refusal of the system names `path` whole."""
    above = os.path.dirname(path)
    folder = (OPEN.get((threading.get_ident(), above)) or OPEN.get(above)) if OPEN else None
    if folder is None:
        yield path, None
        return
    try:
        yield folder.at(os.path.basename(path)), folder.fd
    except OSError as refusal:
        refusal.filename = str(path)
        raise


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
    """`os.replace(source, target)`, retried as `_retried` says; when it still fails, both keep their bytes."""
    def replace() -> None:
        with spot(source) as (old, above), spot(target) as (new, folder):
            if folder is None:
                os.replace(old, new)
            else:
                os.replace(old, new, src_dir_fd=above, dst_dir_fd=folder)

    _retried(replace)


def link_text(path: str | os.PathLike[str], folder: int | None = None) -> str:
    """The text of the link at `path`, a name in the open `folder` where one is given. Windows gives an absolute one with the
    prefix of a path that it takes as it is, `\\\\?\\C:\\…` or `\\\\?\\UNC\\…`: left there, the same folder would have two names."""
    text = os.readlink(path, dir_fd=folder)
    if os.name != "nt" or not text.startswith("\\\\?\\"):
        return text
    bare = text[4:]
    return f"\\\\{bare[4:]}" if bare[:4].upper() == "UNC\\" else bare if bare[1:3] == ":\\" else text


def read_bytes(path: Path) -> bytes:
    """`path`'s bytes, the read retried as `_retried` says: on Windows a file another thread or process is renaming a
    file onto refuses its readers for that moment (`PermissionError [Errno 13]`, a derived-index record read while it
    was written again, hosted windows-2025, CPython 3.12.10, 2026-12-04)."""
    read: list[bytes] = []
    _retried(lambda: read.append(content(path)))
    return read[0]


def content(path: Path) -> bytes:
    """`path`'s bytes, read from its open folder where it has one (`spot`)."""
    with spot(path) as (name, folder):
        if folder is None:
            return path.read_bytes()
        with open(name, "rb", opener=lambda name, flags: os.open(name, flags, dir_fd=folder)) as file:
            return file.read()


def read_message_file(path: Path) -> bytes | None:
    """`read_regular`, retried as `read_bytes` is: git may write the file while it is read."""
    read: list[bytes | None] = []
    _retried(lambda: read.append(read_regular(path)))
    return read[0]


def leads_to_file(path: str | os.PathLike[str]) -> bool:
    """Whether opening `path`, symbolic links followed, reaches a regular file: `Path.is_file()`, less two refusals. A name
    too long for the system is no file's. On Windows a symbolic link made for a file whose target is a directory is
    refused its stat (`PermissionError [WinError 5]`) instead of answered with the directory's; it leads to a directory,
    so to no file. Every other refusal is raised, as `Path.is_file()` raises it."""
    try:
        return Path(path).is_file()
    except PermissionError:
        if os.name == "nt" and os.path.islink(path) and os.path.isdir(os.path.realpath(path)):
            return False
        raise
    except OSError as refusal:
        if refusal.errno == errno.ENAMETOOLONG:
            return False
        raise


def regular(path: str | os.PathLike[str]) -> bool:
    """Whether a regular file stands at `path`, a path of a working tree, and no link to one. Where its own link leads is
    never looked at, and nothing stands below a link into a folder that the account may not enter: git says so too."""
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError as refusal:
        if refusal.errno in (errno.ELOOP, errno.ENAMETOOLONG) or any(folder.is_symlink() for folder in Path(path).parents):
            return False
        raise


def read_regular(path: str | os.PathLike[str]) -> bytes | None:
    """The bytes of the regular file at `path`, asked of what was opened; None where a link or anything else stands, one put
    there since the caller looked included. An absent file is `FileNotFoundError` on every system."""
    if not hasattr(os, "O_NOFOLLOW") and not stat.S_ISREG(os.lstat(path).st_mode):
        return None
    try:
        fd = os.open(path, UNFOLLOWED)
    except OSError as refusal:
        if refusal.errno in LINK_MET:
            return None
        raise
    if not opened_regular(fd):
        return None
    with open(fd, "rb") as file:
        return file.read()


def opened_regular(fd: int) -> bool:
    """Whether a regular file is open at `fd`, closed where it is not: `open` refuses the descriptor of a folder and leaves
    it open."""
    if stat.S_ISREG(os.fstat(fd).st_mode):
        return True
    os.close(fd)
    return False


def remove(path: Path) -> None:
    """`path` deleted, retried as `_retried` says; an absent file is no failure."""
    def unlink() -> None:
        with spot(path) as (name, folder):
            with suppress(FileNotFoundError):
                os.unlink(name, dir_fd=folder)

    _retried(unlink)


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


def remove_tree(path: Path | str) -> None:
    """The directory `path` deleted with everything under it, retried as `_retried` says. On Windows a read-only file
    cannot be deleted (`PermissionError [WinError 5]`), and git writes its pack files and loose objects read-only, so
    each file is made writable first; and a file a process that has just ended still held is refused for a moment
    (`PermissionError [WinError 32]`, a scratch object directory right after its `git cat-file` ended, hosted
    windows-2025, CPython 3.12.10, 2026-12-04). Elsewhere a file's mode does not decide its deletion."""
    import shutil  # here: only the deletion of a directory needs it, and every command line pays for an import at the top

    def remove() -> None:
        if os.name == "nt":
            for directory, _, files in os.walk(path):
                for name in files:
                    os.chmod(os.path.join(directory, name), stat.S_IWRITE)
        shutil.rmtree(path)

    _retried(remove)


TEMPORARY_NAME_BYTES = 180
"""What a temporary file's name keeps of its file's: with a pid, a thread and the points between, under 255 bytes."""


def temporary_name(path: Path) -> Path:
    """The temporary file a write of `path` fills before its rename: in the same directory, named after the process
    and the thread, so two threads of one engine writing one file never share it: on Windows the second rename of a
    shared one is refused, on POSIX one writer finds it gone. A file name may be 255 bytes long, so the temporary one
    holds at most the first `TEMPORARY_NAME_BYTES` of it."""
    name = path.name.encode("utf-8", "surrogateescape")
    kept = path.name if len(name) <= TEMPORARY_NAME_BYTES else name[:TEMPORARY_NAME_BYTES].decode("utf-8", "ignore")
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


def _fill(path: Path, fd: int, data: bytes, sync: bool) -> None:
    """`data` whole in `path`, the new file `fd` is open on, synced with `sync` and closed; on any failure, the file
    deleted: a file system may refuse its room at the write, at the sync or at the close."""
    try:
        try:
            write_all(fd, data)
            if sync:
                os.fsync(fd)
        finally:
            os.close(fd)
    except BaseException:
        _discard(path)
        raise


def _discard(path: Path) -> None:
    """`path`, a file this process made and could not finish, deleted; the failure that ended it is the one to tell."""
    with suppress(OSError):
        remove(path)


def _created(path: Path, mode: int) -> int:
    with spot(path) as (name, folder):
        return os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | BINARY, mode, dir_fd=folder)


def extended(path: Path) -> Path:
    """`path` as Windows takes one of 260 characters or more whatever the machine's settings, in full and after a mark of
    its own; `path` itself on every other system."""
    full = str(path)
    if os.name != "nt" or full.startswith("\\\\?\\"):
        return path
    full = os.path.abspath(path)
    return Path(f"\\\\?\\UNC\\{full[2:]}" if full.startswith("\\\\") else f"\\\\?\\{full}")


def write_whole(path: Path, data: bytes, create: Callable[[Path], int], sync: bool = True,
                place: Callable[[Path, Path], None] = rename) -> None:
    """`data` at `path`, whole or not at all: every byte in a temporary file beside it, which `create` opens, synced and
    closed, then moved over `path` by `place`. Post: `path` holds `data`; or `Unwritten`, `path` as it was, and no
    temporary file."""
    tmp = temporary_name(path)
    try:
        _fill(tmp, create(tmp), data, sync)
        try:
            place(tmp, path)
        except BaseException:
            _discard(tmp)
            raise
    except OSError as refusal:
        raise unwritten(path, refusal) from refusal


def write_atomic(path: Path, data: bytes, mode: int = 0o644, sync: bool = True,
                 place: Callable[[Path, Path], None] = rename) -> None:
    """`write_whole` with a temporary file of `mode`; the rename is retried for at most 2 s while another handle holds
    `path` open (`rename`)."""
    write_whole(path, data, lambda tmp: _created(tmp, mode), sync, place)


def move(source: Path, target: Path, prefix: str) -> None:
    """The file `source` renamed to `target`; from another disk, copied first beside `target`, under a name that starts with
    `prefix`. Post: `target` is whole; or `Unwritten`, no file at `target` and none beside it."""
    import shutil  # as in `remove_tree`

    try:
        try:
            rename(source, target)
        except OSError as refusal:
            if refusal.errno != errno.EXDEV:
                raise
            beside = target.with_name(f"{prefix}{target.name}.{os.getpid()}.{threading.get_ident()}")
            try:
                shutil.copy(source, beside)
                rename(beside, target)
            except BaseException:
                _discard(beside)
                raise
    except OSError as refusal:
        raise unwritten(target, refusal) from refusal


def write_new(path: Path, data: bytes) -> bool:
    """A file created at `path` with `data`, its missing parent directories too; False, and nothing written, when `path`
    exists or lies under a file. `path` is taken by an empty file, which the whole one then replaces, so a process killed
    here leaves no part of a document. Post: `path` holds `data`, synced; or `Unwritten`, and no file at `path`."""
    try:
        try:
            with spot(path) as (name, folder):
                if folder is None:
                    path.parent.mkdir(parents=True, exist_ok=True)
                os.close(os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | BINARY, 0o644, dir_fd=folder))
        except (FileExistsError, NotADirectoryError):
            return False
    except OSError as refusal:
        raise unwritten(path, refusal) from refusal
    try:
        write_atomic(path, data)
    except BaseException:
        _discard(path)
        raise
    return True


def nameless(path: Path) -> int:
    """A new file at `path` opened for writing, which the OS frees once this process ends, however it ends: its name is
    deleted at once on POSIX, and by Windows with its last handle (`O_TEMPORARY`). A name that cannot be deleted while
    the file is open is left to the caller."""
    with spot(path) as (name, folder):
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | BINARY | getattr(os, "O_TEMPORARY", 0), 0o600, dir_fd=folder)
        if os.name != "nt":
            with suppress(OSError):
                os.unlink(name, dir_fd=folder)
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
        return content(path)
    except FileNotFoundError:
        return None


HIGH_WATER_FILE = "high-water.json"
HELD_FILE = "held.json"
"""This clone's High-water mark of each Ledger (ADR-2.2), under `$GIT_DIR/tessera/`."""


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


_JSON_KINDS = {list: "array", str: "string", int: "number", float: "number", bool: "boolean", type(None): "null"}


def held_clone_id(git_dir: Path) -> str | None:
    """The clone id the clone at `git_dir` holds (`Runtime.clone_id`), None when it holds none of its own yet: read, never
    drawn."""
    recorded = _recorded_clone_id(_read_or_none(git_dir / "tessera" / CLONE_ID_FILE))
    stat = os.stat(git_dir)
    return recorded[0] if recorded is not None and recorded[1] == f"{stat.st_dev} {stat.st_ino}" else None


class Runtime:
    answered: tuple[str, str, str | None] | None = None
    """In memory alone (ADR-22.2.5): the remote of the last fetch of the ledgers that succeeded, and the commit of the
    default branch it was read with, None where the clone locates none."""

    def __init__(self, git_dir: Path):
        self.dir = git_dir / "tessera"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.git_dir = git_dir.resolve().as_posix()
        """The path of `$GIT_DIR`, every link resolved: the directory a client names in `X-Tessera-Git-Dir`, and the one
        whose device and inode its engine records at start and judges every request by (ADR-3.2)."""

    @classmethod
    def at(cls, directory: Path, served: str, opened: Any = None) -> "Runtime":
        """The runtime of an engine that serves no clone (a knowledge folder's, ADR-30.2.7): its files in `directory`,
        created when missing, or that of the open folder `opened`, and `served`, the resolved path of what it serves, where a clone's runtime names its
        `$GIT_DIR`."""
        runtime = cls.__new__(cls)
        runtime.dir = directory
        runtime.opened = opened
        if opened is None:
            runtime.dir.mkdir(parents=True, exist_ok=True)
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

        stat = os.stat(self.dir.parent)
        place = f"{stat.st_dev} {stat.st_ino}"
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

    def _read_json(self, name: str, default: Any) -> Any:
        found = _read_or_none(self.dir / name)
        return default if found is None else json.loads(found.decode("utf-8"))

    def _write_json(self, name: str, value: Any) -> None:
        text = json.dumps(value, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
        write_atomic(self.dir / name, text.encode("utf-8", "backslashreplace"))

    def _write_marks(self, marks: dict[str, dict[str, Any]]) -> None:
        """Write the High-water file, on the disk when this returns: its rename too, which `write_atomic` leaves to the
        system (ADR-2.2). Windows opens no directory to flush one."""
        self._write_json(HIGH_WATER_FILE, marks)
        if os.name != "nt":
            try:
                fd = os.open(self.dir, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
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
        found = self.high_water_found()
        if found is not None:
            raise fail("E-ALLOC-MARK", self.high_water_location(), "this clone's record of the ledger heads it saw does "
                       "not read", "one mark per registry", found,
                       "rebuild it from this clone's ledger view: tessr system fetch --rebuild-marks")
        return self._read_json(HIGH_WATER_FILE, {})

    def high_water_read(self) -> dict[str, dict[str, Any]] | None:
        """This clone's marks as a judgement reads them (ADR-2.2): None when the High-water file does not read, never a
        refusal: a judgement then reads the view as it stands (ADR-34.2.7), and no mark moves by what it read."""
        if self.high_water_found() is not None:
            return None
        return self._read_json(HIGH_WATER_FILE, {})

    def held_read(self) -> dict[str, dict[str, Any]]:
        """What this clone's runs found of the Ledger heads git holds, by the ref of the view (ADR-2.2): `log`, the text of
        the entry written in git's log of that view before the last search, `at`, the date of that search in seconds,
        `heads`, each `{"head", "counter", "numbers"}`, and `unread`, the heads whose files a partial clone lacks and the remote
        no longer gives. An entry in any other form is left out, and a file that does not read holds none: the next run that
        gives a number searches again."""
        try:
            read = self._read_json(HELD_FILE, {})
        except (OSError, ValueError):
            return {}
        return {ref: one for ref, one in read.items() if _is_held(one)} if isinstance(read, dict) else {}

    def held_write(self, ref: str, found: dict[str, Any]) -> None:
        """Record `found` (`held_read`) for `ref`. A file that cannot be written refuses nothing: the next run searches."""
        with suppress(OSError):
            self._write_json(HELD_FILE, {**self.held_read(), ref: found})

    def high_water_found(self) -> str | None:
        """What the High-water file holds that is no mark (ADR-34.2.7), as a refusal's `found` says it; None when the
        file is absent or reads."""
        path = self.high_water_path
        if not path.exists():
            return None
        try:
            marks = json.loads(path.read_bytes().decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return "a file that is no JSON"
        if not isinstance(marks, dict):
            return f"a JSON {_JSON_KINDS.get(type(marks), 'value')}, no object"
        for registry, mark in marks.items():
            if not isinstance(mark, dict) or not (is_hex(mark.get("ledger"), 40) or is_hex(mark.get("ledger"), 64)) \
                    or type(mark.get("counter")) is not int or mark["counter"] < 0:
                return f"the mark of {registry}, which holds no ledger commit and counter"
        return None

    def rebuild_high_water(self, marks: dict[str, dict[str, Any]]) -> None:
        """Write `marks` in place of a High-water file that does not read (ADR-34.2.7), never one that reads."""
        self._write_marks(marks)

    def set_high_water(self, registry: str, ledger: str, counter: int) -> None:
        marks = self.high_water()
        if marks.get(registry) == {"ledger": ledger, "counter": counter}:
            return
        marks[registry] = {"ledger": ledger, "counter": counter}
        self._write_marks(marks)

    def record_fetch(self) -> None:
        """Leave the High-water file after a fetch of the ledgers, holding no mark where the remote holds no Ledger: that
        it is there shows that the remote was read (`has_fetched`, ADR-8.2)."""
        if not self.high_water_path.exists():
            self._write_marks({})

    def fetch_answered(self, remote: str, address: str | None, commit: str | None) -> None:
        """A fetch of the ledgers of `remote` succeeded, read with the default branch at `commit`; `address`, the one the
        remote had before that fetch began (`Git.fetch_address`), so that one moved meanwhile is asked again. Not kept
        without an address, nor once the request's reader has failed (ADR-29.2.2): one more fetch then answers."""
        from .gitio import failed  # gitio.py imports this module, so it is imported here

        if address is not None and not failed():
            self.answered = remote, address, commit

    def answers(self, remote: str, address: str | None, commit: str | None) -> bool:
        """Whether that fetch still answers for `remote` at `address`, and a default branch at `commit`: a Ledger it did not
        bring does not exist yet (ADR-22.2.5). The remote's name counts too, since the clone holds one view per name."""
        return self.answered == (remote, address, commit)

    def has_fetched(self) -> bool:
        """Whether a fetch of the ledgers ever succeeded in this clone (ADR-8.2)."""
        return self.high_water_path.exists()

    def drop_high_water(self, registry: str) -> None:
        marks = self.high_water()
        if marks.pop(registry, None) is not None:
            self._write_marks(marks)

    # The provisional sequence (UGD-15): {"next": k}, the `k` of this clone's next Provisional id, counting its
    # provisional mints across all its registries. It records no draft: the tree and the ledgers' maps are a draft's
    # whole state (ADR-2.2).
    def next_provisional(self) -> int:
        """The `k` of this clone's next Provisional id, the sequence advanced past it."""
        k = self._read_json(PROVISIONAL_FILE, {"next": 1})["next"]
        self._write_json(PROVISIONAL_FILE, {"next": k + 1})
        return k

    # Door states: door -> "open" | "closed"; an absent file or door is open.
    def doors(self) -> dict[str, str]:
        return self._read_json("doors.json", {})

    def set_door(self, door: str, state: str) -> None:
        self._write_json("doors.json", {**self.doors(), door: state})
