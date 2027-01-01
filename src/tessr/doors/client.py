"""The thin client: find or start the clone's engine, send one request, return its JSON."""

from __future__ import annotations

import errno
import http.client
import io
import json
import os
import secrets
import selectors
import socket
import stat
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, BinaryIO, Callable

from .. import API_VERSION, product_version, quantity
from ..foundation import environment as environments
from ..foundation.errors import TesseraError, fail, in_next, operand
from ..foundation.gitio import INDEX_FILE_ENV, Git
from ..foundation.lock import held, open_lock, try_lock
from ..foundation.opened import is_root, open_private, read, repair, spot
from ..foundation import clonefiles, cloneowner, denied, runtime
from ..foundation.runtime import (CLONE_ID_FILE, Runtime, Scratch, discard, lock_holder_step, log_holder_step, nameless, no_room,
                                  no_room_refusal, said, unwritten, write_whole)
from ..foundation.settings import RETRY_ENV, answer_seconds, engine_settings, mint_retry_seconds
from ..kb import kbfolder as folders
from ..foundation.wire import (OF_NO_ENVIRONMENT, BUILD_HEADER, CLONE_HEADER, FETCH_NEXT, GIT_DIR_HEADER, KEY_BYTES,
                               LEDGER_WRITES, NAMED_CLONES, NONCE_BYTES, NONCE_HEADER, PACKAGE, PROOF_HEADER, PROOF_SCHEME,
                               REGISTRIES_FILE, SEARCH_ENTRIES, SEARCHED, STOPPING_MESSAGE, build_digest, client_proof,
                               clone_value, disk_build, engine_proof, git_dir_header, is_hex, is_read, own_build, same_proof)

if TYPE_CHECKING:
    from ..foundation.walk import Folder

START_TIMEOUT_SECONDS = 15.0
START_INTERVAL_SECONDS = 2.0
LOCK_WAIT_SECONDS = 15.0
"""How long a stop the client asks for waits for the engine lock after the shutdown's answer, its loss, or the answer
bound."""
POLL_SECONDS = 0.05
"""The longest pause between two looks at the engine lock and `engine.json`; a pause ends sooner once what it waits on
says the look would find a change (`_Waker.pause`)."""
ROOM_BYTES = 64 * 1024
"""What a client writes beside `engine.json`, and deletes, before it starts an engine (ADR-3.2, `_room`)."""
SHUTDOWN_PATH = "/v1/shutdown"
STARTING = "starting"
"""Why `Client.within` got no answer: no engine of this build served before its deadline (ADR-22.2.4)."""
LATE = "late"
"""Why `Client.within` got no answer: the engine it sent the request to did not answer by its deadline (ADR-22.2.4)."""
UNREACHABLE = "unreachable"
"""Why `Client.within` got no answer: no request can reach an engine (ADR-3.2, ADR-22.2.4)."""
MAX_LINE = 65536
"""The longest status or header line the client reads a byte at a time before an answer's headers, as
`http.client` bounds its own."""
MINT_PATH = "/v1/mint"


class Lost(Exception):
    """An answer lost after its request was sent: every failure of the connection's socket once it is open,
    and every answer that ends before the last byte its `Content-Length` names, or that names none; for a side effect,
    once the engine's go-ahead has come. `found` says how far the answer got; `late` that the socket waited out the
    answer bound, after which nothing is sent again; `unsent` that the bound passed before the go-ahead, so the side
    effect's body was not sent."""

    def __init__(self, found: str, late: bool = False, unsent: bool = False):
        super().__init__(found)
        self.found = found
        self.late = late
        self.unsent = unsent


class NotSent(Exception):
    """A request that was not served, whoever ended its connection: the connection could not be opened (a
    refusal included), or a two-step request's connection ended before the engine's go-ahead or a final status line,
    its body never sent. It is sent again within the start deadline, whatever the request."""


class Uncreated(Exception):
    """The OS refused this process the socket it reaches its engine with (ADR-3.2): its own environment, its sandbox or
    its open-file limit, which no engine start, no later attempt and no stop changes. `refusal` is the OS's error."""

    def __init__(self, refusal: OSError):
        super().__init__(str(refusal))
        self.refusal = refusal


ENGINE_HOST = "127.0.0.1"
SOCKET_NEXT = f"let this command create a TCP socket, which is how it reaches its engine at {ENGINE_HOST}, then run it again"
SYSTEMROOT_NEXT = ("set SYSTEMROOT to the Windows directory (C:\\Windows on most machines) in the environment that runs "
                   "this command, then run it again")


def new_socket() -> socket.socket:
    """The TCP socket a client reaches its engine with, created as a step of its own, before any connection and any
    engine start (ADR-3.2): the OS refusing it raises `Uncreated`, which no connection's failure does."""
    try:
        return socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    except OSError as exc:
        raise Uncreated(exc) from exc


def uncreated(endpoint_path: Path, refusal: OSError) -> TesseraError:
    """`E-ENGINE-UNREACHABLE` at `engine.json` for a socket the OS refused (`Uncreated`, ADR-3.2), at once: on Windows
    with no `SYSTEMROOT` in the environment, where the socket provider is not found, `found` and `next` say so, told by
    the environment and never by the error's number."""
    unset = os.name == "nt" and "SYSTEMROOT" not in os.environ
    return fail("E-ENGINE-UNREACHABLE", endpoint_path.as_posix(), "this process cannot create a socket",
                f"a TCP socket to reach the engine at {ENGINE_HOST}",
                f"{type(refusal).__name__}: {refusal}" + (", with no SYSTEMROOT in this command's environment"
                                                          if unset else ""),
                SYSTEMROOT_NEXT if unset else SOCKET_NEXT)


def read_log(runtime: Runtime) -> str:
    """What the `next:` of a failure of the engine reads."""
    return f"read {in_next(runtime.log_path.as_posix(), 'engine.log beside the file named above')}"


def is_directory(path: Path) -> bool:
    """Whether a directory stands at `path`, a symbolic link to one being none (ADR-3.2). The file system is asked, never
    a failed read: on Windows, reading a directory fails as reading a file without the right to does."""
    try:
        with spot(path) as at:
            found = at.stat()
        return found is not None and stat.S_ISDIR(found.st_mode)
    except OSError:
        return False


_SIO_TCP_INITIAL_RTO = 0x98000011
"""Windows' `WSAIoctl` code that sets a socket's initial retransmission timeout and its SYN retransmissions."""
_NO_SYN_RETRANSMISSIONS = bytes((0xFF, 0xFF, 0xFE, 0x00))
"""`TCP_INITIAL_RTO_PARAMETERS` with the system's initial round trip (`TCP_INITIAL_RTO_UNSPECIFIED_RTT`) and no SYN
sent again (`TCP_INITIAL_RTO_NO_SYN_RETRANSMISSIONS`)."""
_WSA_IOCTL: list[Callable[..., int]] = []
"""`ws2_32.WSAIoctl`, loaded at the first connection of a Windows process."""


def refused_at_once(sock: socket.socket) -> None:
    """On Windows, a connection to a port that nothing listens on is refused at once, as on POSIX: Windows otherwise
    sends the SYN twice more after the refusal, and the refusal reaches the client 2 s after its attempt (measured on
    2026-12-05, Windows 11, Python 3.12.10: 2.03 s on each of three attempts at the loopback port of an engine that
    holds its lock and does not listen; 0.2 ms with no SYN sent again). The engine is on the loopback interface, where
    a SYN is never lost, so sending it again only delays the refusal the client polls past (`Client.request`). A
    Windows whose socket refuses the setting connects as it does by default."""
    if os.name != "nt":
        return
    if not _WSA_IOCTL:
        import ctypes  # Windows only, at the first connection: no other process loads it for this
        from ctypes import wintypes

        ioctl = ctypes.WinDLL("ws2_32").WSAIoctl
        ioctl.argtypes = (ctypes.c_size_t, wintypes.DWORD, ctypes.c_char_p, wintypes.DWORD, ctypes.c_void_p,
                          wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p, ctypes.c_void_p)
        ioctl.restype = ctypes.c_int
        _WSA_IOCTL.append(lambda fd: ioctl(fd, _SIO_TCP_INITIAL_RTO, _NO_SYN_RETRANSMISSIONS,
                                           len(_NO_SYN_RETRANSMISSIONS), None, 0, ctypes.byref(wintypes.DWORD()), None,
                                           None))
    _WSA_IOCTL[0](sock.fileno())


class _Connection(http.client.HTTPConnection):
    """A connection to the engine at `port` of `ENGINE_HOST`, the one host it reaches, whose socket is created by
    `new_socket`, so a refusal of its creation is `Uncreated` and a refusal of its connection an `OSError`, told apart
    by the call that failed (ADR-3.2); refused at once on Windows too (`refused_at_once`), which holds on the loopback
    interface alone, so the host is no argument."""

    def __init__(self, port: int, timeout: float):
        super().__init__(ENGINE_HOST, port, timeout=timeout)

    def connect(self) -> None:
        sock = new_socket()
        try:
            refused_at_once(sock)
            sock.settimeout(self.timeout)
            sock.connect((self.host, self.port))
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except BaseException:
            sock.close()
            raise
        self.sock = sock


class Unproven(NotSent):
    """A request answered by a peer that did not prove the key `engine.json` names: its go-ahead or its final
    status line came without the engine's proof, or with another, so it is not that file's engine. No body was sent
    past that answer and nothing is taken from it; the request counts as not sent. `port` is where the peer answered."""

    def __init__(self, found: str, port: int):
        super().__init__(found)
        self.port = port


class Superseded(Exception):
    """A `shutdown` whose wait for the engine lock found `engine.json` naming another engine than the one the stop was
    sent to (a stop the client asks for): the stop reached no engine of the file's, and counts as not sent.
    `waited`: the seconds of that wait, which are the stop's and not counted against the start deadline."""

    def __init__(self, waited: float):
        super().__init__(f"engine.json names another engine {waited:.2f} seconds into the stop's wait")
        self.waited = waited


class _Replayed(io.RawIOBase):
    """A connection's bytes read again from their start: `first`, which the client read itself, then the socket's."""

    def __init__(self, first: bytes, raw: io.RawIOBase):
        super().__init__()
        self._first = first
        self._raw = raw

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        if self._first:
            count = min(len(buffer), len(self._first))
            buffer[:count] = self._first[:count]
            self._first = self._first[count:]
            return count
        return self._raw.readinto(buffer)

    def close(self) -> None:
        self._raw.close()
        super().close()


class _Answered:
    """The connection's socket as `http.client.HTTPResponse` reads it (`makefile`), its status line, which the client
    read itself to tell a final status from the go-ahead, read again first."""

    def __init__(self, sock: Any, status_line: bytes):
        self._sock = sock
        self._status_line = status_line

    def makefile(self, mode: str) -> io.BufferedReader:
        return io.BufferedReader(_Replayed(self._status_line, self._sock.makefile(mode, buffering=0)))


class _Instant(socket.socket):
    """A connection's socket whose every operation waits at most the time left to one instant, `deadline` on the
    monotonic clock (ADR-31.2.7): a go-ahead or a part of an answer received before it does not extend the wait, and an
    operation begun at or past it times out at once. It takes over the connection's descriptor."""

    def __init__(self, family: int = -1, type: int = -1, proto: int = -1, fileno: int | None = None,
                 deadline: float = 0.0):
        super().__init__(family, type, proto, fileno)
        self._deadline = deadline

    @classmethod
    def over(cls, sock: socket.socket, deadline: float) -> "_Instant":
        """`sock`'s connection, bounded by `deadline`; `sock` is detached from it."""
        return cls(sock.family, sock.type, sock.proto, sock.detach(), deadline)

    def _left(self) -> None:
        left = self._deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("timed out: the deadline has passed")
        self.settimeout(left)

    def recv(self, *args: Any) -> bytes:
        self._left()
        return super().recv(*args)

    def recv_into(self, *args: Any) -> int:
        self._left()
        return super().recv_into(*args)

    def send(self, *args: Any) -> int:
        self._left()
        return super().send(*args)

    def sendall(self, *args: Any) -> None:
        self._left()
        super().sendall(*args)


class _Waker:
    """What a wait for the engine waits on between two looks at its lock and `engine.json` (`pause`): the read end of
    the pipe a starting engine writes one byte to once it serves (`Client._start`), and a duplicate of each connection
    a `shutdown` was sent on, which an engine that answered the stop ends once its lock is released (`Client._send`).
    Each is dropped once it has said what it says, the pipe's byte or end, a connection's end; with none left, a pause
    lasts `POLL_SECONDS`. The wait closes what is left (`close`)."""

    def __init__(self) -> None:
        self._watched: list[socket.socket | int] = []

    def watch(self, source: socket.socket | int) -> None:
        self._watched.append(source)

    def pause(self) -> None:
        """`POLL_SECONDS`, or less: until one of the watched has something to say."""
        if not self._watched:
            time.sleep(POLL_SECONDS)
            return
        with selectors.DefaultSelector() as selector:
            for source in self._watched:
                selector.register(source, selectors.EVENT_READ)
            ready = [key.fileobj for key, _ in selector.select(POLL_SECONDS)]
        for source in ready:
            if _said(source):
                self._watched.remove(source)
                _close(source)

    def close(self) -> None:
        while self._watched:
            _close(self._watched.pop())


def _said(source: socket.socket | int) -> bool:
    """Whether a readable source has said all it says: the pipe once read, its byte or its end; a connection at its end,
    or failing, any bytes of an answer left unread on it discarded."""
    try:
        if isinstance(source, int):
            os.read(source, 1)
            return True
        return not source.recv(4096)
    except OSError:
        return True


def _close(source: socket.socket | int) -> None:
    if isinstance(source, int):
        os.close(source)
    else:
        source.close()


class _EngineProcess:
    """The engine process a stop waits for to end once the engine lock is released, on Windows: there a file
    a process holds open cannot be deleted or have its directory moved until the process ends (`PermissionError
    [WinError 32]`), and an engine holds its log, its standard streams, and its working directory, the worktree, after
    it releases its lock, until its process ends. The process is opened from the pid `engine.json` names before the
    stop is sent, while the engine holds its lock, so the handle names the engine whatever pid the OS gives out after
    it. Elsewhere an open file pins no path, and nothing is waited for; so it is when no process of that pid runs."""

    def __init__(self, pid: Any) -> None:
        self._handle: int | None = None
        if os.name != "nt" or not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
            return
        import ctypes
        from ctypes import wintypes

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.OpenProcess.restype = wintypes.HANDLE
        self._kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self._kernel32.WaitForSingleObject.restype = wintypes.DWORD
        self._kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        synchronize = 0x00100000
        self._handle = self._kernel32.OpenProcess(synchronize, False, pid) or None

    def ended(self, seconds: float) -> bool:
        """Whether the process has ended within `seconds`; True when there is none to wait for."""
        if self._handle is None:
            return True
        wait_object_0 = 0
        return self._kernel32.WaitForSingleObject(self._handle, round(max(seconds, 0.0) * 1000)) == wait_object_0

    def close(self) -> None:
        if self._handle is not None:
            self._kernel32.CloseHandle(self._handle)
            self._handle = None


def find_worktree(cwd: Path) -> Path:
    """The git working tree `cwd` lies in, the one `tessr init`, `tessr setup` and the language server act on; refused
    `E-GIT` outside any."""
    found = _toplevel(cwd)
    if found is None:
        raise _no_repository(cwd)
    return found[0]


@dataclass(frozen=True)
class Located:
    """The Tessera clone a door reads: its working tree, and `clone`, its path from the door's folder with `/` between
    its parts when the folder is no Tessera clone and the clone lies below it, None when the folder lies in it."""

    worktree: Path
    clone: str | None = None
    kb: Path | None = None
    """The knowledge folder the door reads in place of a clone (ADR-30.2.7), `worktree` then naming it too."""
    git_dir: Path | None = None
    """The clone's git directory, when the `git rev-parse` that found the working tree answered it too (`_toplevel`):
    the door's client reads it there and starts no second process for it (ADR-22.2). None for a clone found below
    the folder, whose client asks git."""


@dataclass(frozen=True)
class Below:
    """A folder no one Tessera clone is read from: `clones`, the clones found below it, several or none, or None when
    the search passed its bound; `top`, the git working tree the folder lies in, None outside any."""

    clones: list[str] | None
    top: Path | None
    git_dir: Path | None = None
    """`top`'s git directory, which the `git rev-parse` that found it answered."""


def survey(cwd: Path, kb: str | None = None) -> Located | Below:
    """What a door started in `cwd` finds (ADR-37.2.1): the git working tree `cwd` lies in when its root holds the
    configuration file, or its `HEAD` commit does, so that a deleted file is refused `E-CONFIG-SOURCE` and never
    looked past; otherwise the one Tessera clone below `cwd` (`clones_below`), or, when there is not one, `Below`.

    The folder `kb`, the command's `--kb`, names is read first, wherever `cwd` lies, inside a clone too, whose engine
    is then neither started nor read (ADR-30.2.7). Outside a clone a knowledge folder is read in the clone's place,
    in this order: the one `TESSR_KB_DIR` names, else the clone found below `cwd`, else `.tessera/kb/` in `cwd` or its
    nearest ancestor that holds one. Inside a clone `TESSR_KB_DIR` is not read. Whose a folder so found is, and the links
    on the way to either, are judged at each call (ADR-40.2.9): an engine can serve the folder already."""
    if kb:
        from ..foundation import walk

        walk.git_tree()  # for the engine, which is told it: a `.git` above does not say which tree git gives
        return _knowledge(cwd / kb)
    found = _toplevel(cwd)
    top, git_dir = found if found is not None else (None, None)
    if top is not None and (declares(top) or _committed(cwd)):
        return Located(top, git_dir=git_dir)
    named = folders.named(dict(os.environ))
    if named is not None:
        return _knowledge(cwd / named)
    below = clones_below(cwd)
    if below is not None and len(below) == 1:
        return Located(Path(os.path.realpath(cwd / below[0])), below[0])
    holder = None if below else folders.holder(cwd)
    return Below(below, top, git_dir) if holder is None else _knowledge(holder / folders.DEFAULT, holder)


def _knowledge(folder: Path, holder: Path | None = None) -> Located:
    """The knowledge folder `folder` as what a door reads, judged, refused when it names no directory (`kbfolder.entered`)."""
    resolved = Path(folders.resolved(_judged(folder, holder)))
    return Located(resolved, None, resolved)


def _judged(folder: Path, holder: Path | None) -> Folder:
    """`folder`, open and judged, and how it was asked for kept (`kbfolder.ASKED`)."""
    held = folders.entered(folder, holder)
    folders.ASKED[Path(folders.resolved(held))] = (folder, holder)
    return held


def locate(cwd: Path, kb: str | None = None) -> Located:
    """The Tessera clone a door started in `cwd` reads (`survey`): refused `E-ROOT-WIDE` past the search's bound and
    `E-ROOT-CLONES` when it finds several; with none, the working tree `cwd` lies in, refused `E-CONFIG-SOURCE` by its
    engine, or `E-GIT` outside any."""
    return chosen(survey(cwd, kb), cwd)


def chosen(found: Located | Below, cwd: Path) -> Located:
    """The clone `found`, what a door started in `cwd` finds (`survey`), reads; refused as `locate` says."""
    if isinstance(found, Located):
        return found
    if found.clones is None:
        raise fail("E-ROOT-WIDE", str(cwd), "this folder is no Tessera clone, and the search for one below it stopped "
                   f"at {SEARCHED} entries", f"at most {SEARCHED} directory entries within 2 levels", "more",
                   "run the command inside the project's clone")
    if found.clones:
        names = named_clones(found.clones)
        raise fail("E-ROOT-CLONES", str(cwd), f"this folder is no Tessera clone, and {len(found.clones)} lie below it: "
                   "none is chosen", "one Tessera clone below this folder", names,
                   "run the command inside the clone it is about, one of: "
                   + named_clones([in_next(clone, "<its folder>") for clone in found.clones]))
    if found.top is None:
        raise _no_repository(cwd)
    return Located(found.top, git_dir=found.git_dir)


def clone_header(clone: str | None) -> dict[str, str]:
    """The header naming `clone`, the clone's path from the door's folder, to the engine; none when the folder lies in
    the clone."""
    return {} if clone is None else {CLONE_HEADER: clone_value(clone)}


def _toplevel(cwd: Path) -> tuple[Path, Path] | None:
    """The git working tree `cwd` lies in and its git directory, both from one `git rev-parse` (ADR-22.2); None
    outside any working tree."""
    if is_root():
        found = cloneowner.found(cwd)
        runtime.TREE[:] = [None if found is None else str(found[0])]
        return found
    result = Git(cwd).run("rev-parse", "--show-toplevel", "--absolute-git-dir")
    lines = result.lines if result.returncode == 0 else []
    runtime.TREE[:] = [lines[0] if len(lines) == 2 else None]
    return (Path(lines[0]), Path(lines[1])) if len(lines) == 2 else None


def _no_repository(cwd: Path) -> TesseraError:
    refused = cloneowner.unfound(cwd)
    if refused is None and denied.looks():
        near = cloneowner.nearest(cloneowner.asked_from(cwd, os.environ))
        refused = denied.nowhere(near.git_dir) if near is not None else None
    if refused is not None:
        return refused
    return fail("E-GIT", str(cwd), "not inside a git working tree", "a git repository", "no repository",
                "if the project has a clone elsewhere: run the command inside it; if this directory is the project: "
                "git init")


def declares(worktree: Path) -> bool:
    """Whether `worktree`'s root holds the configuration file, or a link in its place, which the engine refuses where it leads
    out of the clone. It opens nothing; a clone whose file stands, as almost every one does, loads no more code for it."""
    path = worktree / REGISTRIES_FILE
    if clonefiles.is_file(path):
        return True
    from ..foundation import ownfiles

    return ownfiles.leads_out(worktree, REGISTRIES_FILE)


def _committed(cwd: Path) -> bool:
    """Whether the `HEAD` commit of the clone that git gives in `cwd` holds the configuration file. It is asked there: with
    `core.worktree`, git can give a working tree in which it opens no repository."""
    return Git(cwd).head_holds(REGISTRIES_FILE)


def clones_below(folder: Path) -> list[str] | None:
    """The Tessera clones 1 or 2 levels below `folder` (ADR-37.2.2), each its path from `folder` with `/` between its
    parts, in byte order; None when the search would read more than `SEARCH_ENTRIES` entries.

    A clone is a directory holding the configuration file as a regular file and `.git` as a directory or a file (a
    linked worktree, a submodule). The folder's entries are read, then those of each directory at level 1 that is no
    clone, each directory whole; a name that begins with `.` and a symbolic link are never entered,
    and no ignore file is read."""
    level_one = _listed(folder)
    if level_one is None:
        return []
    read = len(level_one)
    if read > SEARCH_ENTRIES:
        return None
    found: list[str] = []
    for first in _directories(level_one):
        if _is_clone(Path(first.path)):
            found.append(first.name)
            continue
        level_two = _listed(Path(first.path))
        if level_two is None:
            continue
        read += len(level_two)
        if read > SEARCH_ENTRIES:
            return None
        found.extend(f"{first.name}/{second.name}" for second in _directories(level_two)
                     if _is_clone(Path(second.path)))
    return sorted(found, key=os.fsencode)


def named_clones(clones: list[str]) -> str:
    """`clones`, in their order, at most `NAMED_CLONES` of them, then `(+<k> more)`."""
    shown = ", ".join(clones[:NAMED_CLONES])
    left = len(clones) - NAMED_CLONES
    return shown if left <= 0 else f"{shown} (+{left} more)"


def _listed(directory: Path) -> list[os.DirEntry] | None:
    """`directory`'s entries, read whole, None when it cannot be read. Their order is never seen: what the search
    finds is sorted, and whether it passes its bound is a sum."""
    try:
        with os.scandir(directory) as entries:
            return list(entries)
    except OSError:
        return None


def _directories(entries: list[os.DirEntry]) -> list[os.DirEntry]:
    """The entries the search may enter: a directory, never through a symbolic link, whose name does not begin with
    `.`."""
    return [entry for entry in entries
            if not entry.name.startswith(".") and not entry.is_symlink() and entry.is_dir(follow_symlinks=False)]


def _is_clone(directory: Path) -> bool:
    """Whether `directory` is a Tessera clone: its configuration file a regular file, its `.git` a directory or a
    file."""
    try:
        config = os.lstat(directory / REGISTRIES_FILE).st_mode
        git = os.lstat(directory / ".git").st_mode
    except OSError:
        return False
    return stat.S_ISREG(config) and (stat.S_ISDIR(git) or stat.S_ISREG(git))


def _entered(worktree: Path, checked: bool) -> Path:
    """The git directory of `worktree`, for root, both open (`cloneowner.found`)."""
    found = cloneowner.found(worktree, checked)
    if found is None:
        raise _no_repository(worktree)
    return found[1]


class Client:
    """`headers` are sent on every request: a door's name and its client's, none for the CLI."""

    def __init__(self, worktree: Path, headers: dict[str, str] | None = None, kb: Path | None = None,
                 git_dir: Path | None = None):
        """`kb`: the knowledge folder whose engine this client reaches in place of a clone's (ADR-30.2.7), its
        `engine.json` under the user's cache directory (`kbfolder.cache_dir`); `worktree` then names it too.
        It is judged here, by the way it was asked for, and what is then reached is the folder that this judged: a door that
        lives long makes a client for each call. `git_dir`: the clone's git directory when the door has already read it
        (`Located.git_dir`), else asked of git."""
        cloneowner.refuse_sudo(os.environ)
        if kb is not None:
            opened = _judged(*folders.ASKED.get(kb, (kb, None)))
            worktree = kb = Path(folders.resolved(opened))
            self._tree = folders.told_tree()
        self.worktree = worktree
        self.kb = kb
        self.headers = dict(headers or {})
        if kb is not None:
            directory = folders.cache_dir(opened, dict(os.environ))
        elif is_root():
            directory = _entered(worktree, git_dir is not None)
        else:
            directory = git_dir if git_dir is not None else Git(worktree).git_dir()
        with self._written(directory, directory / "tessera"):
            self.runtime = Runtime(directory) if kb is None else Runtime.at(
                directory, folders.resolved(opened), folders.opened_cache(opened, dict(os.environ)))
        self.acts: list[dict[str, Any]] = []
        """What an engine answered here to each act: neither a read, nor a plan, nor an answer that only asks (`ask`), before
        which nothing is written."""
        # The engines this client started (`_start`), and the pid of the engine whose answer it last returned
        # (`request`): what a door's log reads to say which engine serves it (UGD-5, the log's `engine` line).
        self.engines_started = 0
        self.answered_by: int | None = None
        # The last overlay encoded (`_encoded`): its items, and their JSON as UTF-8 bytes.
        self._overlay: tuple[tuple[tuple[str, str], ...], bytes] | None = None
        # The account whose file `engine.json` was when it was last read, or refused (`_own`).
        self._whose: int | None = None
        # This clone's id and its `$GIT_DIR` as `X-Tessera-Git-Dir` names it, which every proof carries (`_identity`,
        # ADR-3.2): read at the first request or engine start, which draws a copied clone's id.
        self._clone: tuple[str, str] | None = None

    @contextmanager
    def _told(self, runtime: Path | None = None) -> Iterator[None]:
        """What another account left in the `tessera/` of the clone refused with its way out (ADR-3.2.2), before the folder is
        made where a killed line has left its copy."""
        folder = self.runtime.dir if runtime is None else runtime
        if self.kb is None and denied.looks() and not folder.is_dir():
            stopped = denied.killed(folder.parent, [folder.name])
            if stopped is not None:
                raise stopped
        try:
            yield
        except PermissionError as refused:
            another = denied.under(folder, refused) if self.kb is None else None
            if another is None:
                raise
            raise another from None

    @contextmanager
    def _written(self, path: Path, runtime: Path | None = None) -> Iterator[None]:
        """What this client cannot write or open at `path`, a file of the clone's `.git/tessera/`: another account's refused as
        `_told` says, any other as `_unwritable` says."""
        try:
            with self._told(runtime):
                yield
        except OSError as refused:
            raise self._unwritable(path, refused) from refused

    def _own(self, found: tuple[dict[str, Any] | None, bytes | None], running: bool) -> tuple[dict[str, Any] | None, bytes | None]:
        """`found`, what `_endpoint_read` has just read, `running` telling whether the lock is held. An engine of another account's is sent nothing, and
        never stopped: refused at once. The file of such an engine, ended, is deleted by who takes the lock after it
        (`_forget_ended`, `denied.forget_engine`): so the file is looked at again for `TAKING_SECONDS`."""
        until = time.monotonic() + TAKING_SECONDS
        while running and self._whose is not None and hasattr(os, "geteuid") and self._whose != os.geteuid():
            if time.monotonic() > until:
                raise denied.engine(self.runtime.dir, self._whose)
            time.sleep(POLL_SECONDS)
            running, found = self.engine_running(), self._endpoint_read()
        return found

    def _forget_ended(self) -> None:
        """The `engine.json` that another account's ended engine left is deleted before an engine is started in its place, with
        the lock held, so that no command takes it for the file of the new one, however late that one starts."""
        if not hasattr(os, "geteuid"):
            return
        try:
            if os.lstat(self.runtime.endpoint_path).st_uid == os.geteuid():
                return
        except OSError:
            return
        with self._written(self.runtime.lock_path):
            lock = open_lock(self.runtime.lock_path)
            try:
                if try_lock(lock):
                    denied.forget_engine(self.runtime.endpoint_path)
            finally:
                os.close(lock)

    def _encoded(self, body: dict[str, Any]) -> bytes:
        """A request body's JSON, the bytes `json.dumps` writes. Its `overlay`, the open buffers a door resends with
        every request while they do not change, is encoded once per content: the items are compared with the last
        encoded ones, identity first, so an unchanged buffer is never encoded again."""
        overlay = body.get("overlay")
        if not isinstance(overlay, dict) or not overlay:
            return json.dumps(body).encode("utf-8")
        items = tuple(sorted(overlay.items()))
        kept = self._overlay
        if kept is None or kept[0] != items:
            kept = (items, json.dumps(overlay).encode("utf-8"))
            self._overlay = kept
        return b"{" + b", ".join(json.dumps(name).encode("utf-8") + b": "
                                 + (kept[1] if name == "overlay" else json.dumps(value).encode("utf-8"))
                                 for name, value in body.items()) + b"}"

    def endpoint(self) -> dict[str, Any] | None:
        """`engine.json` as its engine wrote it (`_endpoint_read`)."""
        return self._endpoint_read()[0]

    def _endpoint_read(self) -> tuple[dict[str, Any] | None, bytes | None]:
        """`engine.json` as its engine wrote it, and the bytes it was read from (None when there is no file). The
        endpoint is None when the file cannot be read or holds no JSON object; one that does not name a key, an answer
        bound and a build (`keyed`) is no engine of this clone's (ADR-3.2)."""
        data = self._endpoint_bytes()
        try:
            endpoint = json.loads(data.decode("utf-8")) if data is not None else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, data
        return (endpoint if isinstance(endpoint, dict) else None), data

    def _endpoint_bytes(self) -> bytes | None:
        """The bytes of `engine.json` now; None when there is none, or it cannot be read, a directory or a link to one
        included."""
        try:
            data, found = read(self.runtime.endpoint_path, anew=True)
            self._whose = found.st_uid
            return data
        except PermissionError:
            try:
                self._whose = os.lstat(self.runtime.endpoint_path).st_uid
            except OSError:
                self._whose = None
            return None
        except (FileNotFoundError, IsADirectoryError):
            self._whose = None
            return None

    def _unwritable(self, path: Path, refusal: OSError) -> TesseraError:
        """The refusal of a file of the clone's `.git/tessera/` this client cannot write, met before any request
        (ADR-3.2): `E-ENGINE-EXHAUSTED` when the disk has no room for it, else `E-ENGINE-UNREACHABLE` at that file. It is
        the file `refusal` names, `path` when it names none, written from the working tree's root, or whole outside."""
        refusal = unwritten(Path(refusal.filename or path), refusal)
        path = Path(refusal.filename)
        shown = next((path.relative_to(root) for root in (self.worktree, self.worktree.resolve())
                      if path.is_relative_to(root)), path).as_posix()
        if no_room(refusal):
            return no_room_refusal(shown, refusal, "before the request was sent, which changed nothing", resend=True)
        step = ("repair the disk that holds " if refusal.errno == errno.EIO else "let this command write ") + operand(shown)
        return fail("E-ENGINE-UNREACHABLE", shown, "a file tessr needs to reach its engine cannot be written",
                    "the file written whole", said(refusal), f"{step}, then run the command again")

    def _identity(self) -> tuple[str, str]:
        """This clone's id and its `X-Tessera-Git-Dir` value (`_clone`); a `clone-id` that cannot be read or drawn is
        refused as `_unwritable` says."""
        if self._clone is None:
            with self._written(self.runtime.dir / CLONE_ID_FILE):
                clone_id = self.runtime.clone_id()
            self._clone = (clone_id, git_dir_header(self.runtime.git_dir))
        return self._clone

    def _room(self) -> None:
        """The clone's folder of the engine's files takes `ROOM_BYTES`, or the start is refused at once (`_unwritable`):
        an engine a full disk stops cannot say so in its log. The bytes are written beside `engine.json`, to a file that
        has lost its name before it holds any (`nameless`), so a process killed here leaves none of them. A limit on one
        file's size (`EFBIG`) says nothing of the disk's room, and an engine's `engine.json` is far shorter: it refuses
        no start."""
        path = self.runtime.endpoint_path
        try:
            write_whole(path, bytes(ROOM_BYTES), nameless, sync=False, place=lambda written, _: discard(Scratch(written)))
        except OSError as refused:
            if refused.errno == errno.EFBIG:
                return
            raise self._unwritable(path, refused) from refused

    def _send(self, endpoint: dict[str, Any], method: str, path: str, body: dict[str, Any] | None,
              door: bool = True, timeout: float | None = None,
              ending: _Waker | None = None, deadline: float | None = None) -> tuple[int, dict[str, Any]]:
        """`endpoint`: a `keyed` `engine.json`. `ending`, when given, watches a duplicate of the connection once it is
        open: an engine that answered a stop ends the connection once its lock is released (`_released`). `door`: send
        the door's headers;
        the build handshake's `shutdown` is the client's engine lifecycle and goes without them (UGD-6, item 8). Each
        socket operation waits at most `timeout` seconds when given, else the answer bound `engine.json` names
        (`answer_seconds`), or that of a larger mint retry budget that this client's own environment names (ADR-3.3.4), and
        with `deadline`, a `time.monotonic()` instant, no longer than the time left to it when the operation begins
        (`_Instant`, ADR-31.2.7).

        The request names this clone's `$GIT_DIR` in `X-Tessera-Git-Dir`, which the engine judges by device and inode,
        and carries the client's proof of the key for a nonce drawn for its connection, this clone's id and that
        header's value, and no answer is taken that does not carry the engine's proof for
        that nonce and that clone (the client authenticates its engine; ADR-3.2, an engine serves one clone):
        the engine of another clone, a copy's original, whose `engine.json` a copy carries, proves another. Every
        request with a body but `shutdown`, whose body is `{}`, is sent in two steps (a side
        effect's body waits for the engine's go-ahead): its request line and headers with `Expect: 100-continue`, then
        its body once the engine answers `100 Continue` with its proof; a final status instead is the answer, and no
        body is sent. A request without a body and a `shutdown` are sent in one step. An interim answer (`1xx`) other
        than the go-ahead, the engine's `102 Processing` while a fetch receives bytes (ADR-3.3.4, ADR-33.2.3), is read,
        its proof checked as a final status's, and skipped, whatever the request: each is a socket operation, so the
        wait at the bound starts again after it. A request whose body was not sent
        was not served: a connection that cannot be opened, and a two-step request's that fails before the go-ahead,
        raise `NotSent`; a go-ahead or a first final status without the engine's proof raises `Unproven`. Every other
        failure of an open connection raises `Lost`, `unsent` when it is the bound's before the body was sent, and so
        does a final status without the proof after a go-ahead that proved the key."""
        bound = float(endpoint["answer_seconds"])
        if self.kb is None and (method, path) not in OF_NO_ENVIRONMENT:
            body = {**(body or {}), **environments.sent(os.environ, os.path.abspath(self.worktree), self.runtime.git_dir)}
            if RETRY_ENV in os.environ:
                bound = max(bound, answer_seconds(mint_retry_seconds(os.environ)))
        wait = bound if timeout is None else min(timeout, bound)
        data = self._encoded(body or {}) if method == "POST" or body is not None else None
        two_steps = data is not None and path != SHUTDOWN_PATH
        key, port = endpoint["key"], endpoint["port"]
        clone_id, git_dir = self._identity()
        nonce = secrets.token_hex(NONCE_BYTES)
        proof = engine_proof(key, nonce, clone_id, git_dir)
        headers = {
            "Authorization": f"{PROOF_SCHEME} {client_proof(key, nonce, clone_id, git_dir, method, path)}",
            NONCE_HEADER: nonce,
            GIT_DIR_HEADER: git_dir,
            "X-Tessera-API": str(API_VERSION),
            "X-Tessera-Engine": product_version(),
            BUILD_HEADER: build_digest(),
            "Content-Type": "application/json",
            **(self.headers if door else {}),
        }
        conn = _Connection(port, timeout=wait)
        response: http.client.HTTPResponse | None = None
        interims = [0]
        sent = not two_steps
        status: int | None = None
        try:
            try:
                conn.connect()
            except OSError as exc:
                raise NotSent(_failed("the connection", "to open", exc)) from exc
            if ending is not None:
                ending.watch(conn.sock.dup())
            if deadline is not None:
                conn.sock = _Instant.over(conn.sock, deadline)
            try:
                if not two_steps:
                    conn.request(method, path, body=data, headers=headers)
                    response = _final(conn, method, proof, port, False, interims)
                else:
                    response = _go_ahead(conn, method, path, headers, len(data), proof, port, interims)
                    if response is None:
                        sent = True
                        conn.send(data)
                        response = _final(conn, method, proof, port, True, interims)
                _proven(response, proof, port, after_go_ahead=two_steps and sent)
                status = response.status
                if response.getheader("Content-Length") is None:
                    raise http.client.HTTPException("an answer that names no Content-Length")
                answer = response.read()
            except TimeoutError as exc:
                last = (f" of the last interim answer, {quantity(interims[0], 'interim answer', 'interim answers')} in all"
                        if interims[0] else "")
                if status is not None:
                    found = f"status {status}, then no next byte within {wait:g} seconds"
                elif sent:
                    found = f"no answer within {wait:g} seconds{last}"
                else:
                    found = f"no go-ahead within {wait:g} seconds{last}"
                raise Lost(found if sent else f"{found}; the body was not sent", late=True, unsent=not sent) from exc
            except (OSError, http.client.HTTPException) as exc:
                if status is None:
                    how = _failed("the connection", "before any answer", exc)
                elif response is not None and response.getheader("Content-Length") is None:
                    how = f"status {status}, then an answer that names no Content-Length"
                else:
                    how = _failed(f"status {status}, then the connection", "before the answer's last byte", exc)
                raise (Lost(how) if sent else NotSent(f"{how}; the body was not sent")) from exc
            return status, json.loads(answer.decode("utf-8"))
        finally:
            if response is not None:
                response.close()
            conn.close()

    def _shutdown(self, endpoint: dict[str, Any], timeout: float | None = None,
                  ending: _Waker | None = None, deadline: float | None = None) -> tuple[int, dict[str, Any]]:
        """`shutdown` sent to the engine `endpoint` names, in one step, without the door's headers, its answer taken
        only with the engine's proof (`_send`)."""
        return self._send(endpoint, "POST", SHUTDOWN_PATH, None, door=False, timeout=timeout, ending=ending,
                          deadline=deadline)

    def _start(self, waker: _Waker | None = None, session: bool = False) -> None:
        """Start the clone's engine, without the `GIT_INDEX_FILE` a pre-commit hook may have set: the engine
        outlives the hook, and a request names the index it judges (`index_file`). Detached from the client: in a
        session of its own on POSIX; on Windows, where a new session does not exist (`start_new_session` is ignored
        there, read in CPython 3.12's `subprocess`), in a process
        group of its own, so the client's Ctrl+C never reaches it, with no console window, and out of the client's job
        object, so a host that closes the job keeps the engine; a job that forbids breaking away keeps it inside. A stale client starts none (`_current`).
        The OS refusing the process fails `E-ENGINE-UNREACHABLE` at once, `found` naming the refusal, for every caller:
        no later start could succeed where this one could not even begin, and the refusal reaches each door in the one
        message shape. So does a file the engine needs that cannot be written, looked at first: the room beside
        `engine.json` (`_room`), `clone-id`, drawn here when there is none, and the log (`_unwritable`). A setting the
        engine would read that is not of its kind is refused `E-CONFIG-ENV` first, and no engine is started (ADR-3.2):
        it inherits the client's environment.

        `waker`, when given, on POSIX: the engine is given the write end of a pipe (`--ready`), which it writes one byte
        to and closes once it serves, and which closes with its process; `waker` watches the read end. On Windows, where
        a pipe cannot be waited on beside a socket, the wait looks every `POLL_SECONDS`.

        `session`: the engine is started with `--session`, the session start's request, and queues the session's fetch
        of a clone that lacks a Ledger a fetch could bring once it serves, by the rule the session's request follows (ADR-22.2.5)."""
        self._current()
        if self.kb is None:
            denied.before_start(self.runtime.dir)
        else:  # the folder can have changed since this door judged it, and an engine that refuses it only ends
            _judged(*folders.ASKED[self.kb])
        engine_settings(os.environ)
        self._forget_ended()
        self._room()
        self._identity()
        with self._written(self.runtime.log_path):
            log = _appending(self.runtime.log_path)
        env = {key: value for key, value in os.environ.items() if key not in (INDEX_FILE_ENV, environments.AUTHOR_DATE)}
        if self.kb is None:
            env = environments.tied(env, os.path.abspath(self.worktree), self.runtime.git_dir)
        holder = folders.ASKED[self.kb][1] if self.kb is not None else None
        tree = self._tree if self.kb is not None else None
        argv = [_engine_interpreter(env), *ENGINE_FLAGS, "-m", "tessr.engine.engine",
                "--repo" if self.kb is None else "--kb", str(self.worktree), *(["--session"] if session else []),
                *(["--holder", str(holder)] if holder is not None else []), *(["--tree", tree] if tree is not None else [])]
        # note: Windows removes no folder that a process runs in, and git could then not check out a branch without this one.
        runs_in = self.worktree if self.kb is None or os.name != "nt" else self.runtime.dir
        ready: tuple[int, int] | None = None
        try:
            with log:
                options = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "close_fds": True,
                           "cwd": str(runs_in), "env": env}
                if os.name != "nt":
                    if waker is not None:
                        ready = os.pipe()
                        argv += ["--ready", str(ready[1])]
                        options["pass_fds"] = (ready[1],)
                    try:
                        subprocess.Popen(argv, start_new_session=True, **options)
                    finally:
                        if ready is not None:
                            os.close(ready[1])
                else:
                    detached = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
                    try:
                        subprocess.Popen(argv, creationflags=detached | subprocess.CREATE_BREAKAWAY_FROM_JOB,
                                         **options)
                    except PermissionError:
                        subprocess.Popen(argv, creationflags=detached, **options)
        except OSError as exc:
            if ready is not None:
                os.close(ready[0])
            raise fail("E-ENGINE-UNREACHABLE", self.runtime.endpoint_path.as_posix(), "the engine cannot be started",
                       "an engine serving this clone", f"{type(exc).__name__}: {exc}",
                       f"{read_log(self.runtime)} for each start's report") from None
        self.engines_started += 1
        if ready is not None:
            waker.watch(ready[0])

    def _current(self) -> None:
        """Before the client stops an engine of another build or starts one (a stale client): its package's
        build read afresh from disk (`disk_build`), which every engine it can start reads too. When it differs from the
        client's build, the package gone midway through a reinstall included, the client is stale: it stops and starts
        no engine, and fails, naming the version and build it runs and those on disk. A read that proves nothing lets it
        go on, as the engine goes on serving."""
        found = disk_build()
        if found is not None and found.digest != build_digest():
            raise fail("E-CLIENT-STALE", PACKAGE.as_posix(),
                       "the client's package changed on disk after the client started, so no engine it can start "
                       "is of its build; it stopped and started none", own_build().named(), found.named(),
                       "start the command again")

    def engine_running(self) -> bool:
        """The engine lock is the liveness truth: held means an engine serves this clone. A lock file that cannot be
        opened, or created where there is none, is refused as `_unwritable` says."""
        with self._written(self.runtime.lock_path):
            return held(self.runtime.lock_path)

    def refuse_directory(self, running: bool | None = None) -> None:
        """`E-ENGINE-UNREACHABLE` at `engine.json` when a directory stands there, which no engine start and no later look
        changes (ADR-3.2). `next` names its removal and, with the engine lock held, the step that finds the lock's
        holder: the directory replaced the port and the key that engine is reached and stopped with. `running`: the
        engine lock as the caller has read it, else it is read here."""
        path = self.runtime.endpoint_path
        if not is_directory(path):
            return
        if running is None:
            running = self.engine_running()
        remove = f"remove the directory {in_next(path.as_posix(), 'named above')}, then "
        raise fail("E-ENGINE-UNREACHABLE", path.as_posix(),
                   "a directory stands where tessr's engine, its background process, writes its state file",
                   "the file tessr's engine writes, or nothing at this path", "a directory",
                   repair(remove + (f"end this clone's engine, which is still running: {lock_holder_step(self.runtime.lock_path)}"
                                    if running else "run this command again")))

    def _replace(self, endpoint: dict[str, Any], before: bytes | None) -> None:
        """Stop an engine of another build (amended): send it `shutdown` once, which every build accepts,
        whatever its answer, and wait for its lock; an engine that does not stop is the one refusal left. A stale client
        stops none. A `shutdown` not sent, its connection not opened or answered by a peer that did not prove the key
        (`NotSent`, `Unproven`), waits for no lock, that peer's or none's: it propagates, and the request reads
        `engine.json` and the lock again (the client authenticates its engine). `before`: the bytes `endpoint`
        was read from, whose replacement ends the lock wait (`_released`)."""
        self._current()
        began = time.monotonic()
        waker = _Waker()
        try:
            try:
                self._shutdown(endpoint, ending=waker)
            except Lost:
                pass
            released = self._released(before, began, waker)
        finally:
            waker.close()
        if not released:
            raise fail("E-ENGINE-VERSION", self.runtime.endpoint_path.as_posix(),
                       "the engine is of another build and did not stop when asked",
                       f"an engine of build {build_digest()}", f"build {endpoint.get('build')}",
                       lock_holder_step(self.runtime.lock_path))

    def _released(self, before: bytes | None, since: float, waker: _Waker) -> bool:
        """Whether the engine lock is released within `LOCK_WAIT_SECONDS`, waited for once a `shutdown` was sent and its
        answer came, was lost, or waited out the answer bound. The wait also ends, at the first poll that
        finds it, once `engine.json` is there and its bytes are not `before`, those read before the stop was sent: an
        engine writes its file only once it holds the lock, so that file names the engine holding it now, which the
        stop did not reach; `Superseded` is raised, the stop counting as not sent and its time, from `since`, not
        counted against the start deadline (a stop the client asks for). A file removed is not another engine:
        an engine removes its own at its exit, then releases the lock. Between two looks it waits on `waker`, which the
        stop's connection ending wakes."""
        began = time.monotonic()
        while self.engine_running():
            now = self._endpoint_bytes()
            if now is not None and now != before:
                raise Superseded(time.monotonic() - since)
            if time.monotonic() > began + LOCK_WAIT_SECONDS:
                return False
            waker.pause()
        return True

    def _stopped(self, before: bytes | None, since: float, how: str, answer: tuple[int, dict[str, Any]] | None,
                 waker: _Waker, process: _EngineProcess) -> tuple[int, dict[str, Any]]:
        """A `shutdown` sent, `how` its answer went: the client waits for the engine lock, then for `process`,
        the engine's process on Windows, and answers once the lock is released and the process ended, with the
        engine's answer when one came whole and `{"engine": "stopped"}` otherwise; with the lock still held, or the
        process still running, `LOCK_WAIT_SECONDS` after the wait began, it fails `E-ENGINE-STOP`, `next` the step that
        finds the lock's holder, or the log's once the lock is released, naming no pid (AC-242);
        `engine.json` replaced meanwhile, the stop was not sent (`_released`, `Superseded`): `since` is when the time
        not yet counted against the start deadline began."""
        began = time.monotonic()
        if not self._released(before, since, waker):
            raise fail("E-ENGINE-STOP", self.runtime.lock_path.as_posix(), "the engine did not stop when asked",
                       "the engine's lock released",
                       f"{how}, then the engine still holds its lock {LOCK_WAIT_SECONDS:g} seconds later",
                       lock_holder_step(self.runtime.lock_path))
        if not process.ended(began + LOCK_WAIT_SECONDS - time.monotonic()):
            raise fail("E-ENGINE-STOP", self.runtime.log_path.as_posix(), "the engine did not stop when asked",
                       "the engine's process ended",
                       f"{how}, then the engine released its lock and its process still runs {LOCK_WAIT_SECONDS:g} "
                       "seconds later", log_holder_step(self.runtime.log_path))
        return answer if answer is not None else (200, {"engine": "stopped"})

    def request_start(self, session: bool = False) -> None:
        """Start an engine when none serves this clone, without waiting for it to answer (ADR-22); none where no
        request could reach it (`_can_reach`, ADR-3.2). `session`: the start carries the
        session start's request, so the engine queues the session's fetch once it serves (`_start`, ADR-22.2.5)."""
        if self._can_reach() and not self.engine_running():
            self._start(session=session)

    def _can_reach(self) -> bool:
        """Whether a request can reach an engine (ADR-3.2): no directory stands in place of `engine.json`, and this
        process can create the socket it reaches its engine with (`new_socket`)."""
        if is_directory(self.runtime.endpoint_path):
            return False
        try:
            new_socket().close()
        except Uncreated:
            return False
        return True

    def glance(self, method: str, path: str, body: dict[str, Any] | None, deadline: float) -> tuple[int, dict[str, Any]] | None:
        """One request that never waits for an engine (ADR-22): the engine's answer, or None when no engine of this
        build answers before `deadline` (a `time.monotonic()` instant), nor within its answer bound: no socket operation
        of the request waits past that instant (ADR-31.2.7). When no engine
        runs, one is started and not waited for; an engine of another build is sent `shutdown` and not waited for, so a
        later request starts one of this build. An answer read after the deadline, or saying the engine is stopping or
        of another build, is None too, and so is an answer that does not prove the key."""
        if not self._can_reach():
            return None
        if not self.engine_running():
            self._start()
            return None
        endpoint, _ = self._own((self.endpoint(), None), True)
        remaining = deadline - time.monotonic()
        if endpoint is None or not keyed(endpoint) or remaining <= 0:
            return None
        try:
            if other_build(endpoint):
                self._current()
                self._shutdown(endpoint, timeout=remaining, deadline=deadline)
                return None
            status, payload = self._send(endpoint, method, path, body, timeout=remaining, deadline=deadline)
        except (NotSent, Lost, Uncreated, ValueError):
            return None
        if time.monotonic() > deadline:
            return None
        error = payload.get("error")
        if isinstance(error, dict) and (error.get("code") == "E-ENGINE-VERSION" or error.get("message") == STOPPING_MESSAGE):
            return None
        return status, payload

    def within(self, method: str, path: str, body: dict[str, Any] | None, deadline: float, session: bool = False
               ) -> tuple[int, dict[str, Any]] | str:
        """One request answered by `deadline`, a `time.monotonic()` instant, or not at all (ADR-22.2.4): the engine's
        answer, or why none came, `STARTING`, `LATE` or `UNREACHABLE`. Unlike `glance`, it waits for an engine within
        the deadline: with none running it requests one start, the engine given the pipe it writes once it serves
        (`_start`), and waits for it; an engine of another build is sent `shutdown` once and the start requested once
        its lock is released; an engine that answers that it is stopping, or a request it was not sent, is looked at
        again. Between two looks it waits on what the start and the stop give it (`_Waker`), `POLL_SECONDS` at most.
        No socket operation waits past the deadline (ADR-31.2.7); an answer the engine served read after it, or one
        lost, is `LATE`; no engine of this build served by it, `STARTING`, an answer `E-ENGINE-VERSION` or `the engine is
        stopping` read after it included, since neither was served by an engine of this build. `UNREACHABLE` when no
        request can reach an engine: no socket can be created, a directory stands in place of
        `engine.json`, the OS refuses the start or a file it needs (`E-ENGINE-UNREACHABLE`, `E-ENGINE-EXHAUSTED`), or,
        at the deadline, the engine `engine.json` names did not prove its key at the last look, by its answer
        (`Unproven`) or by a record that names no key (`keyed`). `session`: the start it requests carries the session
        start's request (`_start`)."""
        if not self._can_reach():
            return UNREACHABLE
        waker = _Waker()
        started = stopped = False
        absent = STARTING
        try:
            while time.monotonic() < deadline:
                if is_directory(self.runtime.endpoint_path):
                    return UNREACHABLE
                absent = STARTING
                if not self.engine_running():
                    if not started:
                        started = True
                        self._start(waker, session)
                    waker.pause()
                    continue
                endpoint, _ = self._own((self.endpoint(), None), True)
                if endpoint is None:
                    waker.pause()
                    continue
                if not keyed(endpoint):
                    absent = UNREACHABLE
                    waker.pause()
                    continue
                if other_build(endpoint):
                    stopped = stopped or self._stop_once(endpoint, waker, deadline)
                    waker.pause()
                    continue
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return absent  # the deadline passed before the request was sent: no answer is late
                try:
                    status, payload = self._send(endpoint, method, path, body, timeout=remaining, deadline=deadline)
                except Unproven:
                    absent = UNREACHABLE
                    waker.pause()
                    continue
                except NotSent:
                    waker.pause()
                    continue
                except (Lost, ValueError):
                    return LATE
                error = payload.get("error")
                if isinstance(error, dict) and error.get("code") == "E-ENGINE-VERSION":
                    stopped = stopped or self._stop_once(endpoint, waker, deadline)
                    waker.pause()
                    continue
                if isinstance(error, dict) and error.get("message") == STOPPING_MESSAGE:
                    waker.pause()
                    continue
                if time.monotonic() > deadline:
                    return LATE
                return status, payload
            return absent
        except Uncreated:
            return UNREACHABLE
        except TesseraError as error:
            if error.diagnostics[0].code in ("E-ENGINE-UNREACHABLE", "E-ENGINE-EXHAUSTED"):
                return UNREACHABLE
            raise
        finally:
            waker.close()

    def _stop_once(self, endpoint: dict[str, Any], waker: _Waker, deadline: float) -> bool:
        """`shutdown` sent to an engine of another build, not waited for past `deadline`, its connection's end watched
        by `waker` (`within`); a stale client fails first and sends none (`_current`). Always True: the stop is asked
        once, whatever its answer."""
        self._current()
        remaining = deadline - time.monotonic()
        if remaining > 0:
            try:
                self._shutdown(endpoint, timeout=remaining, ending=waker, deadline=deadline)
            except (NotSent, Lost):
                pass
        return True

    def request(self, method: str, path: str, body: dict[str, Any] | None = None, start: bool = True) -> tuple[int, dict[str, Any]] | None:
        """Send one request. An engine of another build is stopped and replaced by one of this build first, except for
        `shutdown`, which any build serves. With `start` False, the client starts no engine and replaces none: it
        answers None once no engine holds the engine lock, and when the engine is of another build, by `engine.json` or
        by its answer; while the lock is held, by an engine starting that has not written its `engine.json` yet or by
        one that answers that it is stopping, it waits within the start deadline as for any request.

        Once connected, the client waits for each byte of the answer at most the answer bound the engine names
        (`_send`); at the bound it sends nothing again, whatever the request, and fails `E-ENGINE-LOST`, `next`
        naming `tessr system engine stop` first. An answer lost before the bound is sent again only when the request is a read
        (`is_read`); a side effect whose answer is lost after the engine's go-ahead fails `E-ENGINE-LOST`. A request not
        sent (`NotSent`: its connection not opened, or a two-step request's ended before the go-ahead or a final status
        line) and the refusal `the engine is stopping` are sent again whatever the request. So is a request a peer
        answered without proving the key `engine.json` names (`Unproven`): it is not that file's engine, and no
        engine is started while the lock is held; past the deadline, `found` names how many such answers came from
        which port. A `shutdown` sent and answered by the engine, or whose answer is lost, is not sent again, and the
        engine lock is then waited for (`_stopped`). An `engine.json` that is not `keyed` is treated as such a peer, sent
        nothing (ADR-3.2). A directory in place of `engine.json` is refused at once (`refuse_directory`), before the
        lock is read; a `shutdown` reads the lock first, since with it free no engine runs.

        The start deadline is the request's beginning, then its first engine start, plus
        `START_TIMEOUT_SECONDS`; within it at most one engine starts every `START_INTERVAL_SECONDS`, and a later start
        only while that whole interval fits before the deadline, so no start is cut short by it. It counts only the
        client's own waiting: the time spent waiting for an answer, or for an engine it stops to release its lock, each
        bounded on its own, moves the deadline later by as much; a request not sent was answered nothing, so the time
        it took is counted.

        Between two looks at the lock and `engine.json` the client waits `POLL_SECONDS` at most, less once the engine it
        started serves or the engine it stopped has released its lock (`_Waker`)."""
        waker = _Waker()
        try:
            answered = self._request(method, path, body, start, waker)
            if (answered is not None and not is_read(method, path, body) and not (body or {}).get("plan")
                    and "ask" not in answered[1]):
                self.acts.append(answered[1])
            return answered
        except Uncreated as refused:
            raise uncreated(self.runtime.endpoint_path, refused.refusal) from None
        finally:
            waker.close()

    def _request(self, method: str, path: str, body: dict[str, Any] | None, start: bool,
                 waker: _Waker) -> tuple[int, dict[str, Any]] | None:
        if self.kb is None and (method, path) not in OF_NO_ENVIRONMENT and (
                not is_read(method, path, body) or path == "/v1/check" and (body or {}).get("hook") is True):
            denied.halfway(Path(self.runtime.git_dir))
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        first_start: float | None = None
        last_start: float | None = None
        starts = 0
        unproven: dict[int, int] = {}
        while True:
            if path != SHUTDOWN_PATH:
                self.refuse_directory()
            running = self.engine_running()
            if running:
                self.refuse_directory(running)
            endpoint, before = self._own(self._endpoint_read(), running)
            live = endpoint is not None and running
            proven = live and keyed(endpoint)
            stopping = False
            process = _EngineProcess(endpoint.get("pid") if proven and path == SHUTDOWN_PATH else None)
            try:
                if proven and path != SHUTDOWN_PATH and other_build(endpoint):
                    if not start:
                        return None
                    try:
                        deadline += _waited(lambda: self._replace(endpoint, before))
                        continue
                    except Unproven as peer:
                        unproven[peer.port] = unproven.get(peer.port, 0) + 1
                    except NotSent:
                        pass
                elif proven:
                    sent = time.monotonic()
                    try:
                        status, payload = self._send(endpoint, method, path, body,
                                                     ending=waker if path == SHUTDOWN_PATH else None)
                        deadline += time.monotonic() - sent
                    except Unproven as peer:
                        unproven[peer.port] = unproven.get(peer.port, 0) + 1
                        status, payload = 0, {}
                    except NotSent:
                        status, payload = 0, {}
                    except Lost as lost:
                        if path == SHUTDOWN_PATH:
                            return self._stopped(before, sent, lost.found, None, waker, process)
                        if lost.late or not is_read(method, path, body):
                            raise _lost(method, path, body, lost) from lost
                        status, payload = 0, {}
                        deadline += time.monotonic() - sent
                    error = payload.get("error")
                    stopping = isinstance(error, dict) and error.get("message") == STOPPING_MESSAGE
                    if path == SHUTDOWN_PATH and status != 0:
                        if stopping:
                            return self._stopped(before, time.monotonic(), "the engine answered that it is stopping",
                                                 None, waker, process)
                        if isinstance(error, dict):
                            return status, payload
                        return self._stopped(before, time.monotonic(), "the stop was answered",
                                             (status, payload), waker, process)
                    if path != SHUTDOWN_PATH and isinstance(error, dict) and error.get("code") == "E-ENGINE-VERSION":
                        if not start:
                            return None
                        try:
                            deadline += _waited(lambda: self._replace(endpoint, before))
                            continue
                        except Unproven as peer:
                            unproven[peer.port] = unproven.get(peer.port, 0) + 1
                        except NotSent:
                            pass
                    elif status != 0 and not stopping:
                        self.answered_by = endpoint.get("pid")
                        return status, payload
            except Superseded as superseded:
                deadline += superseded.waited
                continue
            finally:
                process.close()
            if not start and not (live or self.engine_running()):
                return None
            now = time.monotonic()
            due = last_start is None or now - last_start >= START_INTERVAL_SECONDS
            fits = first_start is None or now + START_INTERVAL_SECONDS <= deadline
            if start and not live and now < deadline and due and fits:
                new_socket().close()
                self._start(waker)
                starts += 1
                last_start = now
                if first_start is None:
                    first_start = now
                    deadline = first_start + START_TIMEOUT_SECONDS
            if time.monotonic() > deadline:
                raise fail("E-ENGINE-UNREACHABLE", self.runtime.endpoint_path.as_posix(), "no engine answers",
                           "an engine serving this clone",
                           f"no answer within {START_TIMEOUT_SECONDS:.0f} seconds after "
                           f"{quantity(starts, 'engine start', 'engine starts')}"
                           + "".join(f"; {quantity(count, 'answer', 'answers')} from port {port} did not prove the "
                                     "engine's key" for port, count in unproven.items()),
                           f"{read_log(self.runtime)} for each start's report")
            waker.pause()


ENGINE_FLAGS = ("-P", "-X", "utf8")
"""The interpreter's options of every engine start: `-P` leaves the current directory, the clone's root, off
`sys.path`, where `-m` would put it first, so a `tessr` package a clone holds is never imported in the installed
one's place. `-I` would also drop the user's site directory, where `pip install --user` puts Tessera."""


TAKING_SECONDS = 0.25
"""How long the `engine.json` of another account is looked at again before its engine is refused."""


def _appending(path: Path) -> BinaryIO:
    """`path` opened, created if absent, for every process that writes through it to land each write at the file's
    end: the engine log, the standard streams of every engine its clients start (`Client._start`). On POSIX the append
    (`O_APPEND`) belongs to the open file, which each engine inherits. On Windows the C runtime's append belongs to the
    process that opened the file, and the handle an engine inherits writes where the file ended at the open, so two
    starts that overlap write their reports at one offset and one is lost: the handle is opened for appending alone
    (`FILE_APPEND_DATA`, with `FILE_READ_ATTRIBUTES` and `SYNCHRONIZE` for the stream's own reads of it), and the OS
    lands every write at the end. Shared for reading, writing and deletion, as the C runtime shares a file; `Popen`
    duplicates the handle, its access unchanged, into the inheritable one an engine is given. A refusal is the OS's
    `OSError`."""
    if os.name != "nt":
        return open(open_private(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_CLOEXEC", 0), 0o666), "ab")
    import ctypes  # Windows only, at an engine start: no other process loads it for this
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    append_data, read_attributes, synchronize = 0x0004, 0x0080, 0x00100000
    share_all, open_always, normal = 0x7, 4, 0x80
    handle = kernel32.CreateFileW(os.fspath(path), append_data | read_attributes | synchronize, share_all, None,
                                  open_always, normal, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_WRONLY | os.O_BINARY)
    except OSError:
        kernel32.CloseHandle(handle)
        raise
    return open(fd, "wb")


def _engine_interpreter(env: dict[str, str]) -> str:
    """The interpreter an engine is started with: this client's. In a virtual environment on Windows, the
    environment's `python.exe` is a launcher that runs the base interpreter as its child and lives as long as it,
    holding the engine log as its standard streams and the worktree as its working directory: the engine is started as
    that child directly, the base interpreter told the environment's by `__PYVENV_LAUNCHER__`, as the launcher tells it
    and as `multiprocessing` does, so the process `engine.json` names is the only one a stop waits for
    (`_EngineProcess`)."""
    base = getattr(sys, "_base_executable", sys.executable)
    if os.name != "nt" or os.path.normcase(base) == os.path.normcase(sys.executable):
        return sys.executable
    env["__PYVENV_LAUNCHER__"] = sys.executable
    return base


def keyed(endpoint: dict[str, Any]) -> bool:
    """Whether `engine.json` names a key, 64 lowercase hexadecimal characters, an answer bound, a positive number, and
    a build, as every engine of this build writes them. One that names any of them not is an earlier build's,
    which the client treats as a peer that does not prove the key (ADR-3.2, ADR-1.2: nothing is kept for
    compatibility with what no release has carried)."""
    bound = endpoint.get("answer_seconds")
    return (is_hex(endpoint.get("key"), 2 * KEY_BYTES) and isinstance(bound, (int, float))
            and not isinstance(bound, bool) and bound > 0 and isinstance(endpoint.get("build"), str))


def other_build(endpoint: dict[str, Any]) -> bool:
    return endpoint.get("build") != build_digest()


def _waited(wait: Callable[[], None]) -> float:
    """The seconds `wait()` took: a wait the start deadline does not count."""
    began = time.monotonic()
    wait()
    return time.monotonic() - began


def _go_ahead(conn: http.client.HTTPConnection, method: str, path: str, headers: dict[str, str], length: int,
              proof: str, port: int, interims: list[int]) -> http.client.HTTPResponse | None:
    """A two-step request's first step: its request line and headers with `Expect: 100-continue`, then the
    engine's answers up to the go-ahead: None once it is the go-ahead (`100 Continue`), read whole and carrying
    `proof`, the engine's proof of the key, the body then the client's to send; else the final status the engine
    answered instead, its headers read, its body still to read and no body of the request to send. An interim answer before either is read and
    skipped. A go-ahead without that proof raises `Unproven`, no body sent."""
    conn.putrequest(method, path)
    for name, value in headers.items():
        conn.putheader(name, value)
    conn.putheader("Content-Length", str(length))
    conn.putheader("Expect", "100-continue")
    conn.endheaders()
    with conn.sock.makefile("rb", buffering=0) as raw:
        while _interim(status_line := _line(raw)):
            if not same_proof(_proof_of(raw), proof):
                raise Unproven(f"{_named(status_line)} from port {port} without the engine's proof; the body was not "
                               "sent", port)
            if _code(status_line) == b"100":
                return None
            interims[0] += 1
    return _begun(conn, method, status_line)


def _final(conn: http.client.HTTPConnection, method: str, proof: str, port: int, after_go_ahead: bool,
           interims: list[int]) -> http.client.HTTPResponse:
    """The final answer to a request whose body is sent, its status line and headers read, its body still to
    read: every interim answer before it read and skipped, each counted in `interims` and each carrying `proof`, the
    engine's proof of the key, the request's wait at the answer bound starting again with each (ADR-3.3.4, ADR-33.2.3).
    An interim answer without the proof is a peer that is not that file's engine (`Unproven`), or, after a go-ahead
    that proved the key, a lost answer (`Lost`)."""
    with conn.sock.makefile("rb", buffering=0) as raw:
        while _interim(status_line := _line(raw)):
            if not same_proof(_proof_of(raw), proof):
                if after_go_ahead:
                    raise Lost(f"{_named(status_line)} without the engine's proof, after a go-ahead that carried it")
                raise Unproven(f"{_named(status_line)} from port {port} without the engine's proof", port)
            interims[0] += 1
    return _begun(conn, method, status_line)


def _begun(conn: http.client.HTTPConnection, method: str, status_line: bytes) -> http.client.HTTPResponse:
    """The final answer whose status line the client read itself, its status line read again, then its headers."""
    response = http.client.HTTPResponse(_Answered(conn.sock, status_line), method=method)
    response.begin()
    return response


def _code(status_line: bytes) -> bytes:
    """The status code a status line names, b"" for a line that names none."""
    parts = status_line.split(b" ", 2)
    return parts[1] if len(parts) > 1 else b""


def _interim(status_line: bytes) -> bool:
    """Whether a status line opens an interim answer (`1xx`), which a client reads whole and skips whether it asked
    for it or not, the go-ahead aside (RFC 9110, section 15.2): the engine's `102 Processing` (ADR-3.3.4)."""
    code = _code(status_line.rstrip(b"\r\n"))
    return len(code) == 3 and code.isdigit() and code[:1] == b"1"


def _named(status_line: bytes) -> str:
    """An interim answer as a failure names it: `status 102`, `a go-ahead` for `100`."""
    code = _code(status_line).decode("latin-1")
    return "a go-ahead" if code == "100" else f"an interim answer (status {code})"


def _proof_of(raw: io.RawIOBase) -> str | None:
    """The `X-Tessera-Proof` an interim answer carries, its header lines read to the blank line that ends them, a byte at
    a time, so no byte that follows is taken from the connection; None when it carries none. The file it is read
    through is the caller's to close, so the connection's socket ends with the connection."""
    proved = None
    while (line := _line(raw)) not in (b"\r\n", b"\n"):
        name, _, value = line.decode("latin-1").partition(":")
        if name.strip().lower() == PROOF_HEADER.lower():
            proved = value.strip()
    return proved


def _proven(response: http.client.HTTPResponse, proof: str, port: int, after_go_ahead: bool) -> None:
    """A final answer's status line and headers checked for `proof`, the engine's proof of the key, before any of it
    is taken: without it, the peer is not that file's engine and the request was not sent (`Unproven`); after
    a go-ahead that proved the key, the answer is lost (`Lost`), the peer being the engine."""
    if same_proof(response.getheader(PROOF_HEADER), proof):
        return
    if after_go_ahead:
        raise Lost(f"status {response.status} without the engine's proof, after a go-ahead that carried it")
    raise Unproven(f"status {response.status} from port {port} without the engine's proof", port)


def _line(raw: io.RawIOBase) -> bytes:
    """One line of a status line or of an interim answer's headers, read a byte at a time; a connection closed within
    it raises `RemoteDisconnected`."""
    line = b""
    while not line.endswith(b"\n"):
        if len(line) > MAX_LINE:
            raise http.client.LineTooLong("a status or header line")
        byte = raw.read(1)
        if not byte:
            raise http.client.RemoteDisconnected("the connection closed before a status line ended")
        line += byte
    return line


def _failed(what: str, when: str, exc: BaseException) -> str:
    """How an open connection failed: closed by the engine (an HTTP-level end), or the failure its socket raised."""
    if isinstance(exc, http.client.HTTPException):
        return f"{what} closed {when}"
    return f"{what} failed {when} ({type(exc).__name__}: {exc})"


def _lost(method: str, path: str, body: dict[str, Any] | None, lost: Lost) -> TesseraError:
    """`E-ENGINE-LOST`: a request whose answer was lost after it was sent, not sent again. Lost before the
    bound, it is a side effect, and `next` names the state to read before sending it again, after a fetch when it may
    have written a Ledger (`LEDGER_WRITES`), which `tessr status` reads as last fetched; at the bound, it may be any
    request, still served, and `next` names `tessr system engine stop` first, which ends it, then that state, or for a
    read the command again; at the bound before a side effect's go-ahead, its body was not sent, and `next` names
    `tessr system engine stop`, then the command again."""
    if lost.unsent:
        return fail("E-ENGINE-LOST", path, "no go-ahead within the answer bound the engine names, so the request's "
                    "body was not sent and the request was not served; it was not sent again",
                    "the engine's go-ahead within its answer bound", lost.found,
                    "stop the engine, whose answer waits for every request it accepted to end, then run the command again: "
                    "tessr system engine stop")
    if path == MINT_PATH:
        registry = (body or {}).get("registry", "")
        state = ("before minting again, read every number granted and the entry the mint wrote: "
                 f"{FETCH_NEXT} && tessr status {operand(registry)} && git status")
    elif is_read(method, path, body):
        state = "run the command again"
    else:
        fetched = f"{FETCH_NEXT} && " if path in LEDGER_WRITES else ""
        state = f"read the state before sending it again: {fetched}tessr status && git status"
    if lost.late:
        return fail("E-ENGINE-LOST", path, "no answer within the answer bound the engine names, so the request may "
                    "still be served; it was not sent again", "the engine's whole answer within its answer bound",
                    lost.found, f"stop the engine, whose answer waits for the request to end: tessr system engine stop; then {state}")
    return fail("E-ENGINE-LOST", path, "the answer was lost after the request was sent, so it may have been served; "
                "it was not sent again", "the engine's whole answer", lost.found, state)
