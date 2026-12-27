"""A step of a file's write made to fail, to stop short or to end the process, inside the engine a test's `tessr` starts
and inside that `tessr` itself, never with a full disk.

A `sitecustomize` replaces the functions of `os` a write is made of. Each call of one on a watched path is a step, one
of `STEPS`, numbered from 0 and logged. A control file names the paths watched and the one fault (`FailingWrites.arm`).
It is read again at each step, so a fault is armed and disarmed while an engine runs. On Windows the writes and the sync of
a file that `CreateFileW` opened (`engine.json`) are steps too, not its creation. A file named from an open folder
(`dir_fd`) is told by its whole path (`WHOLE`). A write made by no function of `os`, as `Path.write_bytes` makes one, is
no step: a test asserts `fired`, so it never passes on a fault that did not happen."""

from __future__ import annotations

import errno
import json
import os
from pathlib import Path

from support.appending import APPEND
from support.world import SRC, World, path_first, write_lf, write_sitecustomize

CONTROL_ENV = "TESSR_TEST_FAILING_WRITES"
WAITS_ENV = "TESSR_TEST_START_SECONDS"
CREATE, WRITE, SYNC, PUBLISH, DELETE, FOLDER = "create", "write", "sync", "publish", "delete", "folder"
STEPS = (CREATE, WRITE, SYNC, PUBLISH, DELETE, FOLDER)
"""A file opened to be created or emptied; bytes written; a file or a folder synced; a file given its path, by a rename or a link;
a file deleted; a folder made where none stands."""
SHORT, HALF, TORN, EXIT, APPEAR = "short", "half", "torn", "exit", "appear"
"""The faults beside an errno's name: half of the bytes taken once and nothing raised; half taken, then `ENOSPC` at each
later write; half taken, then the process ended; the process ended just before the step; another program's file put at
the path just before the step where no file stands."""
WINDOWS = {"ERROR_DISK_FULL": 112, "ERROR_HANDLE_DISK_FULL": 39}
"""Windows' two errors of a full disk, each a fault there too: an `OSError` whose `winerror` is
the number, which Python keeps on Windows alone."""
FOREIGN = "Another program's text.\n"

WHOLE = """
import os as _os
def _whole(path, folder=None):
    # os.path.join drops the folder before an absolute path, as the system does
    if folder is None:
        return path
    try:
        at = _os.readlink(f"/proc/self/fd/{folder}")
    except FileNotFoundError:  # macOS
        import fcntl
        at = _os.fsdecode(fcntl.fcntl(folder, fcntl.F_GETPATH, bytes(1024)).split(bytes(1))[0])
    return _os.path.join(at, _os.fsdecode(path))
"""
"""`_whole(path, folder)`: the path of the file that a call of `os` names, from the open folder `folder` where `dir_fd` gives
one. A shim that took the name alone would look for the file in the process's own folder, and see no write of it."""

SHIM = APPEND + WHOLE + f'''
import os as _os, sys as _sys
if _os.environ.get("{CONTROL_ENV}"):
    import builtins as _builtins, errno as _errno, functools as _functools, json as _json, stat as _stat, threading as _threading

    class _Writes:
        def __init__(self):
            self.control, self.lock = _os.environ["{CONTROL_ENV}"], _threading.RLock()
            self.raw, self.plan, self.count, self.pushed = None, None, 0, False
            self.open_files, self.half = {{}}, set()

        def read(self):
            try:
                with open(self.control, "rb") as file:
                    raw = file.read()
            except FileNotFoundError:
                raw = None
            if raw != self.raw:
                self.raw, self.plan = raw, _json.loads(raw) if raw else None
                self.count, self.pushed, self.half = 0, False, set()
            return self.plan

        def fired(self):
            try:
                with open(self.plan["log"], encoding="utf-8") as file:
                    return any(_json.loads(line).get("fired") for line in file)
            except FileNotFoundError:
                return False

        def log(self, **line):
            _append(self.plan["log"], _json.dumps(line) + "\\n")

        def watched(self, path):
            path = _os.fspath(path)
            if isinstance(path, bytes):
                path = _os.fsdecode(path)
            if path.startswith("\\\\\\\\?\\\\"):  # Windows' long form of a path, as an object view is written
                path = path[4:]
            folder, name = _os.path.split(_os.path.abspath(path))
            tree = _os.path.realpath(self.plan["tree"])
            relative = _os.path.relpath(_os.path.join(_os.path.realpath(folder), name), tree).replace(_os.sep, "/")
            if relative.startswith("../"):
                return None
            if not self.plan["names"]:
                return None if relative.startswith(".git/") else relative
            return relative if any(each in name and name != each + ".lock" for each in self.plan["names"]) else None

        def fault(self, step, path):
            """The fault to make at this step of `path`, None for none; the step is numbered and logged."""
            plan = self.read()
            if plan is None or plan["after_push"] and not self.pushed:
                return None
            relative = self.watched(path)
            if relative is None:
                return None
            at, self.count = self.count, self.count + 1
            due = plan["fault"] is not None and (at == plan["at"] if plan["at"] is not None else step in plan["steps"])
            due = due and (plan["lasting"] or not self.fired())
            self.log(at=at, step=step, path=relative, fired=due)
            if not due:
                return None
            fault = plan["fault"]
            if fault == "{EXIT}":
                _os._exit(9)
            if fault == "{APPEAR}":
                target = _os.path.join(plan["tree"], *plan["appears"].split("/"))
                if not _os.path.lexists(target):
                    with open(target, "wb") as file:
                        file.write({FOREIGN.encode()!r})
                return None
            return fault

        def error(self, fault, *paths):
            if fault in {WINDOWS!r}:
                named = _os.fspath(paths[0]) if paths else None
                return OSError(0, "There is not enough space on the disk", named, {WINDOWS!r}[fault])
            number = getattr(_errno, fault)
            return OSError(number, _os.strerror(number), *(_os.fspath(path) for path in paths[:1]))

    _writes = _Writes()
    _file = open

    @_functools.wraps(_file)
    def _filed(path, mode="r", *rest, **options):
        if set(mode) & set("wax") and not isinstance(path, int) and options.get("opener") is None \\
                and not _os.path.lexists(path):  # an opener's own `os.open` is the step
            with _writes.lock:
                fault = _writes.fault("{CREATE}", path)
            if fault is not None:
                raise _writes.error(fault, path)
        return _file(path, mode, *rest, **options)

    _builtins.open = _filed
    _open, _close, _write, _fsync = _os.open, _os.close, _os.write, _os.fsync

    @_functools.wraps(_open)
    def _opened(name, flags, *rest, **options):
        path = _whole(name, options.get("dir_fd"))
        made = flags & _os.O_CREAT and not _os.path.lexists(path) or flags & _os.O_TRUNC
        if made:
            with _writes.lock:
                fault = _writes.fault("{CREATE}", path)
            if fault is not None:
                raise _writes.error(fault, path)
        fd = _open(name, flags, *rest, **options)
        found = _os.fstat(fd)
        if flags & (_os.O_WRONLY | _os.O_RDWR) or _stat.S_ISDIR(found.st_mode):
            _writes.open_files[fd] = (path, found.st_dev, found.st_ino)
        return fd

    def _path(fd):
        """The path `fd` was opened at by `os.open`, None once it is another file's or a socket's."""
        held = _writes.open_files.get(fd)
        if held is None:
            return None
        found = _os.fstat(fd)
        return held[0] if held[1:] == (found.st_dev, found.st_ino) else None

    @_functools.wraps(_close)
    def _closed(fd):
        _writes.open_files.pop(fd, None)
        _writes.half.discard(fd)
        return _close(fd)

    @_functools.wraps(_write)
    def _written(fd, data):
        path = _path(fd)
        if path is None:
            return _write(fd, data)
        with _writes.lock:
            if fd in _writes.half:
                raise _writes.error("ENOSPC")
            fault = _writes.fault("{WRITE}", path)
            if fault in ("{SHORT}", "{HALF}", "{TORN}"):
                taken = _write(fd, bytes(data)[:len(data) // 2])
                if fault == "{TORN}":
                    _os._exit(9)
                if fault == "{HALF}":
                    _writes.half.add(fd)
                return taken
            if fault is not None:
                raise _writes.error(fault)
        return _write(fd, data)

    def _synced(real):
        @_functools.wraps(real)
        def sync(fd):
            path = _path(fd) if isinstance(fd, int) else None
            if path is not None:
                with _writes.lock:
                    fault = _writes.fault("{SYNC}", path)
                if fault is not None:
                    raise _writes.error(fault)
            return real(fd)
        return sync

    def _published(real):
        @_functools.wraps(real)
        def publish(source, target, **options):
            with _writes.lock:
                fault = _writes.fault("{PUBLISH}", _whole(target, options.get("dst_dir_fd")))
            if fault is not None:
                raise _writes.error(fault, _whole(source, options.get("src_dir_fd")))
            return real(source, target, **options)
        return publish

    def _deleted(real):
        @_functools.wraps(real)
        def delete(name, **options):
            path = _whole(name, options.get("dir_fd"))
            with _writes.lock:
                fault = _writes.fault("{DELETE}", path) if _os.path.lexists(path) else None
            if fault is not None:
                raise _writes.error(fault, path)
            return real(name, **options)
        return delete

    if _os.name == "nt":
        import ctypes as _ctypes, msvcrt as _msvcrt
        from ctypes import wintypes as _wintypes
        _osfhandle = _msvcrt.open_osfhandle
        _final = _ctypes.WinDLL("kernel32").GetFinalPathNameByHandleW
        _final.argtypes = [_wintypes.HANDLE, _wintypes.LPWSTR, _wintypes.DWORD, _wintypes.DWORD]

        @_functools.wraps(_osfhandle)
        def _handled(handle, flags):
            """A file `CreateFileW` opened to be written: its writes and its sync are steps as any other's."""
            fd = _osfhandle(handle, flags)
            named = _ctypes.create_unicode_buffer(32768)
            if flags & (_os.O_WRONLY | _os.O_RDWR) and _final(handle, named, 32768, 0):
                found = _os.fstat(fd)
                _writes.open_files[fd] = (named.value.removeprefix("\\\\\\\\?\\\\"), found.st_dev, found.st_ino)
            return fd

        _msvcrt.open_osfhandle = _handled

    _os.open, _os.close, _os.write = _opened, _closed, _written
    _os.fsync = _synced(_fsync)
    if hasattr(_os, "fdatasync"):
        _os.fdatasync = _synced(_os.fdatasync)
    _os.replace, _os.rename, _os.link = _published(_os.replace), _published(_os.rename), _published(_os.link)
    _os.unlink, _os.remove = _deleted(_os.unlink), _deleted(_os.remove)

    _mkdir = _os.mkdir

    @_functools.wraps(_mkdir)
    def _made(name, *rest, **options):
        path = _whole(name, options.get("dir_fd"))
        with _writes.lock:
            fault = None if _os.path.lexists(path) else _writes.fault("{FOLDER}", path)
        if fault is not None:
            raise _writes.error(fault, path)
        return _mkdir(name, *rest, **options)

    _os.mkdir = _made

    def _spawned(event, args):
        """A Ledger's push started, or in Local mode its `git update-ref`: the steps after it are numbered from 0."""
        if event == "subprocess.Popen":
            argv = args[1] if isinstance(args[1], (list, tuple)) else _os.fsdecode(args[1]).split()  # Windows: one line
            words = [_os.fsdecode(word) for word in argv]
            if ("push" in words or "update-ref" in words) and any("refs/tessera/alloc/" in word for word in words):
                with _writes.lock:
                    plan = _writes.read()
                    if plan is not None and not _writes.pushed:
                        _writes.pushed = True
                        if plan["race"]:
                            import subprocess
                            repo, ref, head = plan["race"]
                            subprocess.run(["git", "-C", repo, "update-ref", ref, head], check=True)

    _sys.addaudithook(_spawned)
    if _os.environ.get("{WAITS_ENV}"):
        import tessr.doors.client as _client
        _client.START_TIMEOUT_SECONDS = _client.LOCK_WAIT_SECONDS = float(_os.environ["{WAITS_ENV}"])
'''


class FailingWrites:
    """The faults of one world. `env` goes with every command of a clone whose engine is to meet one, from the first."""

    def __init__(self, world: World):
        shim = world.root / "failing-writes"
        write_sitecustomize(shim, SHIM)
        self.control = shim / "control.json"
        self.log = shim / "steps.jsonl"
        self.env = {"PYTHONPATH": path_first(shim, str(SRC)), CONTROL_ENV: str(self.control)}
        self._armed = 0

    def arm(self, tree: Path, fault: str | None = None, *steps: str, name: str | tuple[str, ...] = (),
            at: int | None = None, after_push: bool = False, lasting: bool = True, appears: str | None = None,
            race: tuple[Path, str, str] | None = None) -> None:
        """Watch the files of `tree`: those whose name holds `name`, or one of its names, a temporary file's included;
        with no `name`, every file outside `.git`. `fault` is made at the watched step numbered `at`, or else at each
        step that is one of `steps`: once where `lasting` is false, or at each until `disarm`. No `fault` logs the steps
        alone. `after_push` numbers the steps that follow the start of the first push of a Ledger, which
        `race`, `(remote, ref, commit)`, makes late: another clone's write moves that ref there just before it."""
        self.log.unlink(missing_ok=True)
        self._armed += 1
        plan = {"armed": self._armed, "log": str(self.log), "tree": str(tree), "fault": fault, "steps": steps,
                "names": [name] if isinstance(name, str) else name, "at": at, "after_push": after_push,
                "lasting": lasting, "appears": appears,
                "race": race and [str(race[0]), *race[1:]]}
        written = self.control.with_suffix(".new")
        write_lf(written, json.dumps(plan))
        os.replace(written, self.control)

    @staticmethod
    def short_waits(seconds: float) -> dict[str, str]:
        """With `env`, a command that waits `seconds` for an engine to start, in place of the client's own bound."""
        return {WAITS_ENV: str(seconds)}

    def disarm(self) -> None:
        self.control.unlink(missing_ok=True)

    def steps(self) -> list[tuple[str, str]]:
        """The steps logged since `arm`, `(step, path below the tree)` each, in order."""
        return [(line["step"], line["path"]) for line in self._lines()]

    def fired(self) -> bool:
        """Whether the armed fault was made."""
        return any(line["fired"] for line in self._lines())

    def _lines(self) -> list[dict]:
        text = self.log.read_text("utf-8") if self.log.exists() else ""
        return [json.loads(line) for line in text.splitlines()]


def files(tree: Path) -> dict[str, bytes]:
    """Every file of the working tree at `tree`, `.git` left out and temporary files included: its path and bytes."""
    return {path.relative_to(tree).as_posix(): path.read_bytes() for path in sorted(tree.rglob("*"))
            if path.is_file() and path.relative_to(tree).parts[0] != ".git"}


def temporary(path: str) -> bool:
    """Whether `path` is a write's temporary file, whatever helper names it: it ends in `.tmp`, or it is a hidden file
    other than the `.gitattributes` Tessera writes."""
    name = path.rsplit("/", 1)[-1]
    return name.endswith(".tmp") or name.startswith(".") and name != ".gitattributes"


def whole(tree: dict[str, bytes]) -> dict[str, bytes]:
    """`files` less the temporary ones."""
    return {path: data for path, data in tree.items() if not temporary(path)}


def refuse_writes(monkeypatch, name: str) -> None:
    """For a test that serves a request in its own process: each `os.write` to a file whose name holds `name`
    raises `ENOSPC`."""
    named, real_open, real_close, real_write = {}, os.open, os.close, os.write

    def opened(path, *rest, **options):
        fd = real_open(path, *rest, **options)
        named[fd] = os.path.basename(os.fspath(path))
        return fd

    def closed(fd):
        named.pop(fd, None)
        real_close(fd)

    def write(fd, data):
        if name in str(named.get(fd, "")):
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        return real_write(fd, data)

    for attribute, value in (("open", opened), ("close", closed), ("write", write)):
        monkeypatch.setattr(os, attribute, value)
