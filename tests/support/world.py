"""The test sandbox: isolated git configuration, local bare remotes, and a CLI runner that also enforces AC-2
(no diagnostic that is not an error) on every invocation of the suite; the configurations most tests start from."""

from __future__ import annotations

import datetime
import importlib.resources
import io
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import sysconfig
import textwrap
import threading
import time
import tomllib
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar
from urllib.request import url2pathname

import pytest

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
FIXTURES = REPO / "tests/fixtures"
sys.path.insert(0, str(SRC))
os.environ["PYTHONPATH"] = os.pathsep.join([str(SRC), *filter(None, [os.environ.get("PYTHONPATH")])])
"""The tree under test is this one, in this process and in every process it starts with its environment: an engine an
in-process client starts, a `python -m tessr` given `os.environ`. Without it such a child imports whichever `tessr`
the interpreter's site directories hold, on a desk the editable install of another worktree (measured 2026-11-05: the
engines `test_ac238_a_replacement_during_a_long_mint_waits_for_it_and_is_answered_by_its_own_build` started ran the main
tree's build), and on a runner that installs none, no `tessr` at all. `foreign_tessr` proves it holds."""

from support import forks
from support.appending import APPEND
from tessr.doors.client import ENGINE_FLAGS, LOCK_WAIT_SECONDS, START_TIMEOUT_SECONDS, Client, Lost, NotSent
from tessr.foundation.lock import held
from tessr.foundation.gitio import Git
from tessr.foundation import runtime
from tessr.foundation.runtime import Runtime, write_private
from tessr.foundation.wire import STOPPING_MESSAGE, build_digest

TREE_UNDER_TEST = (SRC / "tessr" / "__init__.py").resolve()
T = TypeVar("T")

COMMAND = [sys.executable, "-m", "tessr"]
ENGINE = [sys.executable, *ENGINE_FLAGS, "-m", "tessr.engine.engine"]
"""The lines that start a command and the engine it starts, and so the lines that `support.forks` serves."""
COMMAND_SECONDS = 300
"""How long the harness waits for a process it runs to exit: above a `tessr` command's own longest wait, the client's
start deadline, lock wait and answer wait end to end (15 s, 15 s and 90 s); past it the process is killed and
the test fails, naming the command (`run_bounded`)."""


def run_bounded(argv: list[str], seconds: float | None = None, run: Callable[..., subprocess.CompletedProcess] | None = None,
                **options) -> subprocess.CompletedProcess:
    """`subprocess.run(argv, **options)`, or `run` in its place, bounded: a process that has not exited `seconds`, by default `COMMAND_SECONDS`, after it started
    is killed, and the test fails with a message naming the command, where it ran, and what it wrote to its error
    stream. A program named bare is the one the PATH of the environment it is given names, on Windows as on POSIX
    (`on_its_path`)."""
    seconds = COMMAND_SECONDS if seconds is None else seconds
    try:
        return (run or subprocess.run)(on_its_path(argv, options.get("env")), timeout=seconds, **options)
    except subprocess.TimeoutExpired as expired:
        told = expired.stderr.decode("utf-8", "replace") if isinstance(expired.stderr, bytes) else expired.stderr
        raise AssertionError(f"{' '.join(map(str, argv))} in {options.get('cwd') or os.getcwd()} had not exited "
                             f"{seconds} s after it started; its error stream: {told!r}") from None


def on_its_path(argv: list, env: dict[str, str] | None) -> list:
    """`argv`, its program found on `env`'s PATH when it is named bare on Windows. A POSIX exec searches the PATH of the
    environment the child is given; Windows' CreateProcess searches the PATH of the process that starts it, so a test
    that put a shim first on its own PATH (`catfile.log_this_process`) ran it where it meant the world's git, without
    the shim's environment."""
    if os.name != "nt" or env is None or "PATH" not in env or os.path.dirname(argv[0]):
        return argv
    found = shutil.which(argv[0], path=env["PATH"])
    return argv if found is None else [found, *argv[1:]]


def finished(proc: subprocess.Popen, what: str) -> tuple[int, Any, Any]:
    """The exit code, output and error output of `proc`, a child started with its streams piped, read as it runs: one
    that has not exited `COMMAND_SECONDS` after the test began to wait is killed, and the test fails naming `what` it
    ran and what it wrote to its error stream."""
    try:
        out, err = proc.communicate(timeout=COMMAND_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        _, err = proc.communicate(timeout=WAIT_SECONDS)
        raise AssertionError(f"{what} had not exited {COMMAND_SECONDS} s after the test began to wait for it; its "
                             f"error stream: {err!r}") from None
    return proc.returncode, out, err


WAIT_SECONDS = 60.0
"""How long a test waits for an event that a healthy run reaches in well under a second (a thread's end, a child's
line or its exit, a barrier's other party): a bound on a defect, never a condition of a pass. A wait whose healthy
length is longer names its own bound."""


def joined(thread: threading.Thread, what: str, seconds: float = WAIT_SECONDS) -> None:
    """`thread` joined; one still running `seconds` later fails the test, naming `what` it was doing."""
    thread.join(timeout=seconds)
    assert not thread.is_alive(), f"{what} still ran {seconds:g} s after the test began to wait for it"


def within(read: Callable[[], T], what: str, seconds: float = WAIT_SECONDS) -> T:
    """What `read()` returned, called on a daemon thread: a blocking read with no timeout of its own, a child's pipe
    read to a line or to its end. One not returned `seconds` later fails the test, naming `what` it waited for; the
    thread then ends when the test's teardown closes what it reads."""
    returned: list[T] = []
    raised: list[BaseException] = []

    def call() -> None:
        try:
            returned.append(read())
        except BaseException as exc:  # what the read raised is the caller's to see
            raised.append(exc)

    thread = threading.Thread(target=call, name=f"reading {what}", daemon=True)
    thread.start()
    thread.join(timeout=seconds)
    if raised:
        raise raised[0]
    assert returned, f"no {what} within {seconds:g} s"
    return returned[0]


class Drained:
    """A child's output pipe read on a daemon thread as the child writes it, its bytes kept: a child writing a pipe no
    one reads blocks once the pipe's buffer is full, 4 KiB on Windows and 64 KiB on Linux. A door writes every engine
    failure to its standard error (UGD-5), about 860 bytes each, so a session that read that stream only once the door
    had exited stopped the door at its sixth failing read on Windows (2026-12-03, the AC-192 machine)."""

    def __init__(self, stream: Any, what: str):
        self.what = what
        self._stream = stream
        self._read: list[bytes] = []
        self._thread = threading.Thread(target=self._drain, name=f"draining {what}", daemon=True)
        self._thread.start()

    def _drain(self) -> None:
        while chunk := self._stream.read1(65536):
            self._read.append(chunk)

    def so_far(self) -> bytes:
        """What the child has written so far, as far as the thread has read it."""
        return b"".join(list(self._read))

    def whole(self, seconds: float = WAIT_SECONDS) -> bytes:
        """Everything the child wrote, once the pipe has ended: the child has exited, or closed it."""
        joined(self._thread, f"the end of {self.what}", seconds)
        return b"".join(self._read)


def foreign_tessr() -> list[str]:
    """Where this process, and a process it starts with its environment, import `tessr` from when that is not
    `TREE_UNDER_TEST`: empty when both import this tree's. The child runs from the repository's root, as a CLI or an
    engine does from a clone; it is asked the package's file, not its build, so a copy of the tree is still foreign."""
    found = []
    here = Path(sys.modules["tessr"].__file__).resolve()
    if here != TREE_UNDER_TEST:
        found.append(f"this process imports {here}")
    child = run_bounded([sys.executable, "-c", "import tessr; print(tessr.__file__)"], cwd=REPO, capture_output=True,
                        encoding="utf-8")
    imported = child.stdout.strip()
    if child.returncode != 0 or Path(imported).resolve() != TREE_UNDER_TEST:
        what = Path(imported).resolve() if imported else child.stderr.strip()
        found.append(f"a process this session starts imports {what}")
    return found

FETCH_LEDGERS = ("+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",
                 "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")
"""The refspecs a test passes to `git fetch` to fill a clone's view of `origin`'s ledgers and floors by git alone, as a
reader's own plain fetch would: deliberately not the fetch tessr runs, whose `next:` form is `support.check.NEXT_FETCH`
(AC-216)."""

EXAMPLE_REGISTRIES = """\
schema = 15

[project]
name = "tessera"

[registries.design-notes]
prefix = "DN"
title = "Design notes"
counter_start = 1

[registries.design-notes.storage]
kind = "directory"
path = "docs/design-notes"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.rulings]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "directory"
path = "docs/rulings"

[registries.roadmap]
prefix = "RM"
title = "Roadmap items"
counter_start = 1

[registries.roadmap.storage]
kind = "directory"
path = "docs/roadmap"

[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "directory"
path = "docs/wip"

[registries.acceptance]
prefix = "AC"
title = "Acceptance criteria"
counter_start = 1

[registries.acceptance.storage]
kind = "directory"
path = "docs/acceptance"
"""
"""A schema-14 configuration without its `[allocator]` table, which `World.write_config` appends (`configured`)."""

LOCAL_BRANCH = "main"
"""The default branch a Local-mode configuration names (`configured`): in remote mode none is named, the clone's record
of the remote's HEAD being the default branch (ADR-1.2)."""


CLONE_BRANCH = "main"
"""The default branch `clone_under_test` gives a clone of a remote-mode repository: the configuration names none, and
the clone's record of the remote's HEAD, which the fixture writes, names this one (ADR-1.2)."""


def allocator(remote: str) -> str:
    """The `[allocator]` table naming `remote` ("" for local mode), as a configuration's last table."""
    return f'\n[allocator]\nremote = "{remote}"\n'


def configured(registries: str, remote: str) -> str:
    """`registries`, a configuration without `[allocator]` and naming no default branch, completed for `remote`: the
    `[allocator]` table appended, and in Local mode (`remote` "") `default_branch = "main"` as the first key of
    `[project]`, the one statement of the default branch Local mode has (ADR-1.2)."""
    return (local_project(registries) if remote == "" else registries) + allocator(remote)


def local_project(registries: str) -> str:
    """`registries`, naming no default branch, with `default_branch = "main"` as the first key of `[project]`: the one
    statement of the default branch Local mode has (ADR-1.2)."""
    assert "\ndefault_branch = " not in registries, f"a configuration naming its own default branch: {registries}"
    assert registries.count("[project]\n") == 1, registries
    return registries.replace("[project]\n", f'[project]\ndefault_branch = "{LOCAL_BRANCH}"\n', 1)


def package_copy(root: Path) -> Path:
    """A runnable copy of the package under test laid out as its source tree is, `root/src/tessr` beside
    `root/pyproject.toml`, the file its one version is read from (ADR-3.2); the directory to put on `PYTHONPATH`."""
    source = root / "src"
    shutil.copytree(SRC / "tessr", source / "tessr", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(REPO / "pyproject.toml", root / "pyproject.toml")
    return source


def index_root(repo: Path) -> Path:
    """The directory of this build's Derived index in the plain clone `repo` (ADR-6.2): `.git/tessera/index/<build>/`,
    `<build>` the build digest of the package under test, the one every engine a test starts runs."""
    return repo / ".git/tessera/index" / build_digest()


def removed(path: Path) -> None:
    """The directory `path` deleted with everything under it, as the engine deletes one (`runtime.remove_tree`: a file
    made writable first, a deletion refused while a process that has just ended still holds a file retried), and absent
    once this returns; an absent `path` is no failure. A test that makes an index cold must know it is: deleted with
    `ignore_errors=True`, a record a stopped engine's process still held stayed behind on Windows and was read as
    warm, the test then counting fewer files scanned (hosted windows-2025, 2026-12-18)."""
    if path.exists():
        runtime.remove_tree(path)
    assert not path.exists(), f"{path} still exists once deleted"


def write_lf(path: Path, text: str) -> int:
    """The suite's one text writer (AC-189): `text` as UTF-8 bytes, its line ends exactly as written, so a fixture holds
    LF on every OS where `Path.write_text` would write CR LF on Windows."""
    return path.write_bytes(text.encode("utf-8"))


def write_endpoint(path: Path, text: str) -> None:
    """A fake engine's `engine.json`, written as an engine writes it (`write_private`): the whole file replaced at once.
    A client reads the file while it polls; a write that truncates then fills it can be read empty or half written,
    which names no engine, and the client then starts a real one. That engine waits for the lock the fake
    holds and takes it the moment the fake lets go, so it outlives the test that wrote the file."""
    write_private(path, text.encode("utf-8"))


def clone_of(repo: Path) -> tuple[str, str]:
    """The clone id and the canonical `$GIT_DIR` of `repo`, which both proofs carry (ADR-3.2): what a fake
    engine of `repo` proves, and what a test's own request to `repo`'s engine proves; read as the client reads them,
    which draws the clone id when the clone has none."""
    runtime = Runtime(Git(repo).git_dir())
    return runtime.clone_id(), runtime.git_dir


ANSWERING = """
import os as _os, sys as _sys
_at = [_os.path.splitext(_os.path.basename(_arg))[0] == "tessr" for _arg in _sys.orig_argv]
_typed = _sys.orig_argv[_at.index(True) + 1:] if True in _at else []
if (_typed[:1] == ["init"] and _os.path.exists(".tessera/registries.toml")
        or _typed[:2] in (["setup", "converge"], ["draft", "stop"])) \\
        and not {"--plan", "--json", "--defaults"} & set(_typed):
    import tessr.foundation.runtime as _runtime
    if not _runtime.is_terminal(_sys.stdin):
        _out, _in = _os.pipe()
        _os.write(_in, b"y\\n")
        _os.close(_in)
        _os.dup2(_out, 0)
        _os.close(_out)
        _runtime.is_terminal = lambda stream: stream is _sys.stdin or stream is _sys.stderr
"""
"""Python that makes a `tessr` command find the owner of the numbers at its terminal, who answers `y` to the one question
a new Ledger asks: the three commands that ask it, with a declared configuration, find standard input and standard error
on a terminal and `y` typed. At a real terminal the test or the page answers: `is_terminal` says so, since `isatty()` is
true on Windows of the null device, which a pytest-xdist worker gives every command it starts for standard input."""

TESSR_SHIM = ANSWERING + "import runpy\nrunpy.run_module('tessr', run_name='__main__', alter_sys=True)\n"
"""A shim's source that runs `python -m tessr` with the shim's arguments, the package found on `PYTHONPATH`: the `tessr`
of every shell line a test runs, a `next:` line as printed among them, typed by the owner of the numbers (`ANSWERING`)."""


OLD_GIT = APPEND + """import subprocess, sys
calls = {calls!r}
if calls:
    _append(calls, " ".join(sys.argv[1:]) + "\\n")
if "--version" in sys.argv[1:]:
    print("git version {version}")
    sys.exit(0)
sys.exit(subprocess.run([{real!r}, *sys.argv[1:]]).returncode)
"""
"""A `git` shim's source: `--version` answers `version`, every other call runs the real git at `real`; with `calls` a
path, each call's arguments are appended to it as one line."""


def pause(pid: int) -> None:
    """Every thread of process `pid` stopped until `resume`: `SIGSTOP` on POSIX; on Windows, which has no signal to
    stop a process, ntdll's `NtSuspendProcess`, which suspends each of its threads."""
    if os.name != "nt":
        os.kill(pid, signal.SIGSTOP)
    else:
        _suspension(pid, "NtSuspendProcess")


def resume(pid: int) -> None:
    """Process `pid`, which `pause` stopped, run again: `SIGCONT` on POSIX, ntdll's `NtResumeProcess` on Windows."""
    if os.name != "nt":
        os.kill(pid, signal.SIGCONT)
    else:
        _suspension(pid, "NtResumeProcess")


def alive(pid: int) -> bool:
    """Whether process `pid` still runs: on POSIX, `ps` lists it and not as a zombie; on Windows, a handle to it opens
    and has not been signalled, which a process is once it has ended. Never a signal: on Windows `os.kill` ends the
    process it names (AC-189)."""
    if os.name != "nt":
        listed = run_bounded(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, encoding="utf-8")
        return listed.returncode == 0 and not listed.stdout.strip().startswith("Z")
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return False
    try:
        return kernel32.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT: not signalled, still running
    finally:
        kernel32.CloseHandle(handle)


def _suspension(pid: int, call: str) -> None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    ntdll = ctypes.WinDLL("ntdll")
    getattr(ntdll, call).argtypes = [wintypes.HANDLE]
    getattr(ntdll, call).restype = ctypes.c_long
    handle = kernel32.OpenProcess(0x0800, False, pid)  # PROCESS_SUSPEND_RESUME
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        status = getattr(ntdll, call)(handle)
        assert status == 0, f"{call} of process {pid}: NTSTATUS {status & 0xFFFFFFFF:#010x}"
    finally:
        kernel32.CloseHandle(handle)


@contextmanager
def refusing_port() -> Iterator[int]:
    """A loopback port a connect to is refused at once, while the block runs. Linux and Windows refuse a port bound and
    not listening, which no other socket takes while it is held; macOS drops the SYN to such a port, and a connect waits
    out its timeout (hosted macOS 26 runner, 2026-12-06: a client's 15 s wait and git's 10 s spent), so there the port is
    bound only to draw a free one, then let go, and refused while nothing binds it."""
    held = socket.socket()
    try:
        held.bind(("127.0.0.1", 0))
        port = held.getsockname()[1]
        if sys.platform == "darwin":
            held.close()
        yield port
    finally:
        held.close()


def command_shim(directory: Path, name: str, source: str) -> Path:
    """A command `name` in `directory` that runs the Python `source` with this interpreter (AC-189): a Python file whose
    first line names the interpreter, which a POSIX exec and Git for Windows' `sh` both honour, and on Windows a
    `name.exe` beside it, which every Windows lookup runs: CreateProcess by the bare name, as tessr starts git
    (ADR-29.2.3), the command interpreter and PATHEXT (`windows_launcher`)."""
    directory.mkdir(parents=True, exist_ok=True)
    script = directory / name
    write_lf(script, f"#!{Path(sys.executable).as_posix()}\n{source}")
    script.chmod(0o755)
    if os.name == "nt":
        (directory / f"{name}.exe").write_bytes(windows_launcher(source))
    return script


LAUNCHERS = {"win-amd64": "t64.exe", "win-arm64": "t64-arm.exe", "win32": "t32.exe"}
"""The console launcher distlib, a pinned test requirement, ships for each Windows platform, by `sysconfig`'s name."""


def windows_launcher(source: str) -> bytes:
    """A Windows program that runs the Python `source` with this interpreter, in the form pip writes a console script:
    distlib's launcher, then a first line naming the interpreter in quotes, then a zip archive whose `__main__.py` is
    `source`. The launcher starts the interpreter on its own file as the interpreter's child, with the standard handles
    it was given and the rest of its command line, waits for it and exits with its exit code."""
    launcher = importlib.resources.files("distlib").joinpath(LAUNCHERS[sysconfig.get_platform()]).read_bytes()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("__main__.py", source)
    return launcher + f'#!"{sys.executable}"\n'.encode() + archive.getvalue()


ENGINE_STARTS_ENV = "TESSR_TEST_ENGINE_STARTS"
"""The directory where every engine process a world's environment starts records itself (`ENGINE_STARTS_SHIM`)."""
LAZY_FETCH_ENV = "TESSR_TEST_LAZY_FETCH_SECONDS"
"""The deadline, in seconds, that every engine process a world's environment starts gives a lazy fetch and a session's
fetch, in place of the product's `LAZY_FETCH_SECONDS` and `SESSION_FETCH_SECONDS` (`ENGINE_STARTS_SHIM`): set to
`WAIT_SECONDS` in every world but one whose test is marked `lazy_fetch_deadline`, whose engines keep the product's 5 s of
each. The product reads no such variable: the harness's own `sitecustomize` rebinds the constants before the engine
reads them."""
SPAWNS_RECORDED = """import os as _os, subprocess as _subprocess, uuid as _uuid


class _Spawned(_subprocess.Popen):
    def __init__(self, args, *rest, **options):
        env = _os.environ if options.get("env") is None else options["env"]
        starts = env.get("TESSR_TEST_ENGINE_STARTS")
        if not starts or "tessr.engine.engine" not in args:
            super().__init__(args, *rest, **options)
            return
        name = f"{_uuid.uuid4().hex}.spawned"
        record = _os.path.join(starts, name)
        _os.close(_os.open(record, _os.O_WRONLY | _os.O_CREAT, 0o600))
        options["env"] = {**env, "TESSR_TEST_ENGINE_SPAWN": name}
        try:
            super().__init__(args, *rest, **options)
        except BaseException:
            _os.remove(record)
            raise
"""
"""`subprocess.Popen` recording each engine process it creates under the world its environment names: `<token>.spawned`
written in `ENGINE_STARTS_ENV`'s directory before the process exists, and named in its environment, which the engine
deletes once its own record is locked (`ENGINE_STARTS_SHIM`). Any other process it creates as `subprocess.Popen` does.
A `tessr` process installs it (`ENGINE_STARTS_SHIM`), and so does this process under a world
(`World.sandbox_this_process`): one source, so an engine a door process starts and one an in-process client starts are
in flight by the same record."""
ENGINE_STARTS_SHIM = """import os as _os, sys as _sys
if "tessr.engine.engine" in _sys.orig_argv and _os.environ.get("TESSR_TEST_ENGINE_STARTS"):
    if _os.environ.get("TESSR_TEST_LAZY_FETCH_SECONDS"):
        import tessr.engine.service as _service
        _service.LAZY_FETCH_SECONDS = float(_os.environ["TESSR_TEST_LAZY_FETCH_SECONDS"])
        _service.SESSION_FETCH_SECONDS = _service.LAZY_FETCH_SECONDS
    import tessr.foundation.lock as _lock
    _start = [_lock.open_lock(_os.path.join(_os.environ["TESSR_TEST_ENGINE_STARTS"], f"{_os.getpid()}.lock"))]
    _lock.try_lock(_start[0])
    if _os.environ.get("TESSR_TEST_ENGINE_SPAWN"):
        _os.remove(_os.path.join(_os.environ["TESSR_TEST_ENGINE_STARTS"], _os.environ.pop("TESSR_TEST_ENGINE_SPAWN")))
    if "--kb" in _sys.orig_argv:
        import pathlib as _pathlib
        import tessr.kb.kbfolder as _kbfolder
        _folder = _pathlib.Path(_sys.orig_argv[_sys.orig_argv.index("--kb") + 1])
        _engine_lock = str(_kbfolder.cache_dir(_folder, dict(_os.environ)) / "engine.lock")
    else:
        _repo = _sys.orig_argv[_sys.orig_argv.index("--repo") + 1]
        _git = _os.path.join(_repo, ".git")
        if _os.path.isfile(_git):
            with open(_git, encoding="utf-8") as _file:
                _git = _os.path.join(_repo, _file.read().split("gitdir:", 1)[1].strip())
        _engine_lock = _os.path.join(_git, "tessera", "engine.lock")
    _try_lock = _lock.try_lock

    def _taken(fd):
        took = _try_lock(fd)
        if (took and _start and _os.path.exists(_engine_lock)
                and _os.path.samestat(_os.fstat(fd), _os.stat(_engine_lock))):
            _os.close(_start.pop())
        return took

    _lock.try_lock = _taken
elif (_sys.orig_argv[1:3] == ["-m", "tessr"]
      or _os.path.basename("".join(_sys.orig_argv[1:2])) in ("tessr", "tessr.exe")) and _os.environ.get("TESSR_TEST_ENGINE_STARTS"):
""" + textwrap.indent(SPAWNS_RECORDED, "    ") + """
    _subprocess.Popen = _Spawned
"""
"""The head of every `sitecustomize` the tests write (`write_sitecustomize`): an engine process locks a file of its own
under `ENGINE_STARTS_ENV`'s directory, `<pid>.lock`, before it runs and holds it until it takes its engine lock, its
clone's or, for an engine started `--kb`, its knowledge folder's under the user's cache directory (`kbfolder.cache_dir`),
or exits having given up on it, so `World.stop_all` sees an engine whose start is in flight by the same liveness truth
as the engine lock's (`held`). The record's descriptor is closed the moment the engine lock is taken, so a serving
engine holds no descriptor of the harness's: a test that bounds its open files measures the engine alone. A `tessr`
process that starts an engine writes `<token>.spawned` there before it spawns it and names it in the engine's
environment (`SPAWNS_RECORDED`), as this process does under a world: the engine's own record comes only once its
interpreter has started, and a door that starts an engine without waiting for it (a completion's `unanswered`,
ADR-31.2.7) can exit, and a stop run after it, before then. The engine deletes it once its own record is locked, so an
engine's start is in flight from its spawn until it takes its clone's engine lock or exits, with no instant uncounted
(`starts_in_flight`). Any other process, or one that runs outside a world's environment, records nothing.

An engine process first takes, as the deadline of its lazy fetch and of its session's fetch, the seconds `LAZY_FETCH_ENV`
names, when it names any. The product's fixed 5 s is a property that the tests of each deadline prove (AC-287, AC-560),
with the product's own value; any other test needs the fetch to succeed, and its verdict must not depend on how loaded
the runner is (hosted Windows, 8 workers: AC-314's fetch test, run 40 times beside tests/citations, once answered as a
run whose fetch passed its 5 s; the first read of a fresh clone, once in 240, as one whose session's fetch did)."""


def _spawns_recorded() -> type[subprocess.Popen]:
    namespace: dict[str, Any] = {}
    exec(SPAWNS_RECORDED, namespace)
    return namespace["_Spawned"]


RECORDED_POPEN = _spawns_recorded()
"""`SPAWNS_RECORDED`'s `subprocess.Popen`, made once over this process's own, which `World.sandbox_this_process` installs
in this process."""


def write_sitecustomize(directory: Path, source: str = "") -> None:
    """`directory/sitecustomize.py`: `ENGINE_STARTS_SHIM`, then `source`. Every `sitecustomize` the tests write is
    written here, since a process imports only the first one on its path, and one written otherwise would hide the
    engine starts `World.stop_all` waits for."""
    directory.mkdir(parents=True, exist_ok=True)
    write_lf(directory / "sitecustomize.py", ENGINE_STARTS_SHIM + source)


CLIENT_WAITS_SHIM = """import tessr.doors.client
tessr.doors.client.START_TIMEOUT_SECONDS = {seconds!r}
tessr.doors.client.LOCK_WAIT_SECONDS = {seconds!r}
"""


def shortened_client_waits(directory: Path, seconds: float) -> dict[str, str]:
    """The environment that gives a `tessr` process the client's start deadline and lock wait, each `seconds`
    long instead of `START_TIMEOUT_SECONDS` and `LOCK_WAIT_SECONDS`: a `sitecustomize` in `directory`, first on its
    `PYTHONPATH`. For a test whose property holds whatever their length and which would otherwise wait them out;
    AC-183's tests of the deadline keep the real one, and test_client_waits.py proves both lengths."""
    directory.mkdir(parents=True, exist_ok=True)
    write_sitecustomize(directory, CLIENT_WAITS_SHIM.format(seconds=float(seconds)))
    return {"PYTHONPATH": path_first(directory, str(SRC))}


ONE_START_SHIM = """if _sys.orig_argv[1:3] == ["-m", "tessr"]:
    import tessr.doors.client as _client
    _client.START_TIMEOUT_SECONDS = _client.START_INTERVAL_SECONDS = {seconds!r}
"""


def one_start(directory: Path, engine: str = "") -> dict[str, str]:
    """The environment in which a `tessr` command starts its engine once, however late that engine takes its lock: a
    `sitecustomize` in `directory`, first on its `PYTHONPATH`, gives the client's wait before another start, 2 s, and its
    start deadline, `WAIT_SECONDS`. For a test that counts what a command starts: on a slow machine the client starts a
    second engine, which finds the lock taken and ends, having run git (ADR-3.2). `engine`: what else each process runs."""
    write_sitecustomize(directory, ONE_START_SHIM.format(seconds=float(WAIT_SECONDS)) + engine)
    return {"PYTHONPATH": path_first(directory, str(SRC))}


def executable(directory: Path, name: str) -> Path:
    """The program `name` in `directory` as this OS names it: `name.exe` on Windows, `name` elsewhere."""
    return directory / f"{name}{sysconfig.get_config_var('EXE') or ''}"


def _symlinks_allowed() -> bool:
    """Whether this account may create a symbolic link: always on POSIX; on Windows only with Developer Mode on or the
    SeCreateSymbolicLinkPrivilege, which a standard account lacks (WinError 1314)."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        try:
            os.symlink(scratch, os.path.join(scratch, "link"), target_is_directory=True)
        except OSError:
            return False
    return True


SYMLINKS = pytest.mark.skipif(not _symlinks_allowed(), reason="this Windows account may not create a symbolic link "
                                                              "(no Developer Mode, no SeCreateSymbolicLinkPrivilege)")
"""A test that creates a symbolic link on disk."""


REDIRECTED = os.name == "nt" and os.path.normcase(sys.executable) != os.path.normcase(sys._base_executable)
"""Whether this interpreter is a Windows virtual environment's `python.exe`: a launcher that starts the base
interpreter as its child and waits on it, so the process `sys.executable` starts is not the one that runs the
command, and its pid is not the one the command writes (a door's log line)."""
INTERPRETER = sys._base_executable if REDIRECTED else sys.executable
"""The interpreter a test starts when it judges the pid the command writes: the process it starts is the one that runs
the command. Under a Windows virtual environment's launcher, the base interpreter, given `INTERPRETER_ENV`."""
INTERPRETER_ENV = {"__PYVENV_LAUNCHER__": sys.executable} if REDIRECTED else {}
"""What the launcher gives the base interpreter it starts (`__PYVENV_LAUNCHER__`, the launcher's path), so that
`INTERPRETER` runs as that virtual environment's, its `sys.executable` and its packages the launcher's."""


def venv_executable(venv: Path, name: str) -> Path:
    """The program `name` a virtual environment at `venv` holds: in `Scripts\\` on Windows, `bin/` elsewhere."""
    scripts = sysconfig.get_path("scripts", "venv", vars={"base": str(venv), "platbase": str(venv)})
    return executable(Path(scripts), name)


def remove_tree(path: Path) -> None:
    """`path` and everything below it, read-only files included (git's loose objects are read-only, and Windows refuses
    to delete a read-only file); an absent path is no failure."""
    def writable(function, name, _error) -> None:
        os.chmod(name, stat.S_IWRITE)
        function(name)

    if path.exists():
        shutil.rmtree(path, onexc=writable)


def deletable(path: Path) -> Path:
    """`path`, a file that git made read-only, as POSIX lets the owner of its folder delete it: Windows refuses to delete
    a read-only file. An absent path is no failure."""
    if path.is_file() and not path.is_symlink():
        os.chmod(path, 0o644)
    return path


LONG_PATHS = ("-c", "core.longpaths=true")
"""`git clone`'s option that lets Git for Windows check out a path past Windows' 260 characters, which a file of this
repository and the depth of pytest's temporary directories reach together: the longest name under `docs/adr/` is 157
characters, and a hosted runner refused a test's clone of the repository `Filename too long` (2026-12-05). Without
effect elsewhere."""


def clone_under_test(path: Path, source: Path = REPO) -> str:
    """A clone at `path` of the commit under test, `source`'s `HEAD`, and that commit's id. Its checkout, its `HEAD`,
    its default branch (the one a Local-mode configuration names, else `CLONE_BRANCH`) and the remote-tracking default
    branch the default tree reads (`source_ref`) all hold it, never `source`'s local `main`, which a branch, or a merged
    tree before `main` moves to it, does not hold; the remote's HEAD it records names that default branch (AC-272),
    never the branch `source` has checked out, which `git clone` records. Only committed bytes travel, as the landing gate commits before its suite runs. The ledgers are the caller's to fetch,
    into `refs/tessera/fetched/*`: the clone holds none of `source`'s `refs/tessera/*`."""
    def git(cwd: Path, *args: str) -> str:
        proc = run_bounded(["git", *args], cwd=cwd, capture_output=True, encoding="utf-8")
        assert proc.returncode == 0, f"git {' '.join(args)} in {cwd}: exit {proc.returncode}: {proc.stderr}"
        return proc.stdout.strip()

    head = git(source, "rev-parse", "HEAD")
    configuration = tomllib.loads(git(source, "show", "HEAD:.tessera/registries.toml"))
    remote = configuration["allocator"]["remote"]
    branch = configuration["project"]["default_branch"] if remote == "" else CLONE_BRANCH
    git(path.parent, "clone", "-q", "--no-local", "--no-checkout", *LONG_PATHS, "--origin", remote or "origin",
        str(source), str(path))
    git(path, "fetch", "-q", "--no-tags", str(source), "HEAD")
    assert git(path, "rev-parse", "FETCH_HEAD") == head, f"{source} moved while it was cloned"
    git(path, "checkout", "-q", "-B", branch, head)
    if remote:
        git(path, "update-ref", f"refs/remotes/{remote}/{branch}", head)
        git(path, "remote", "set-head", remote, branch)
    return head


def fetch_origin_ledgers(clone: Path, launcher: dict[str, str], tip: str | None = None) -> None:
    """The origin's ledgers fetched into `clone`, a clone of the commit under test (`clone_under_test`), with the
    allocator's own refspecs (`ledger.fetch_refspecs`: ledgers, reset refs, floors), over the network as the allocator
    reads them; then served. The suite's one git process that runs under the launcher's environment (`launcher`, the
    `launcher_environment` fixture), for the credentials the network origin asks of it (a developer's credential
    helper, a CI job's `GIT_CONFIG_COUNT` header): it writes only those refs, which every verdict then reads under the
    sandbox.

    Served: the clone's remote becomes a bare repository beside it, `<clone>.origin.git`, holding the clone's default
    branch and every ref fetched, each at the remote name it was fetched from. A fetch the clone itself makes (`check`'s
    lazy fetch on a finding the ledger answers, ADR-26.2.8; `tessr system fetch`) then moves nothing, where `source`'s
    checkout, the remote `clone_under_test` leaves, holds no ledger and would prune every one into `E-CHECK-LEDGER`. The
    network origin is read once, here, and never written: the clone's push URL is the served repository too. With
    `tip`, a ref name, the origin's default branch (its `HEAD`) is fetched there by the same fetch, so the ledgers and
    that tip are one snapshot of the origin, read from one advertisement of its refs."""
    from tessr.registries.ledger import fetch_refspecs

    def git(*args: str, cwd: Path = REPO, env: dict[str, str] | None = None) -> str:
        proc = run_bounded(["git", *args], cwd=cwd, env=env, capture_output=True, encoding="utf-8")
        assert proc.returncode == 0, f"git {' '.join(args[:2])} in {cwd}: exit {proc.returncode}: {proc.stderr}"
        return proc.stdout.strip()

    remote = tomllib.loads(git("show", "HEAD:.tessera/registries.toml"))["allocator"]["remote"]
    origin = git("remote", "get-url", remote)
    specs = fetch_refspecs(remote)
    git("fetch", "-q", origin, *specs, *([f"+HEAD:{tip}"] if tip else []), cwd=clone, env=launcher)
    branch = git("symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD", cwd=clone).removeprefix(f"{remote}/")
    served = clone.with_name(f"{clone.name}.origin.git")
    git("init", "-q", "--bare", str(served), cwd=clone.parent)
    served_back = [f"+{spec.split(':')[1]}:{spec.split(':')[0].removeprefix('+')}" for spec in specs]
    git("fetch", "-q", str(clone), f"+refs/remotes/{remote}/{branch}:refs/heads/{branch}", *served_back, cwd=served)
    git("symbolic-ref", "HEAD", f"refs/heads/{branch}", cwd=served)
    git("remote", "set-url", remote, str(served), cwd=clone)


def git_shell(program: str) -> str:
    """`sh` or `bash` as git runs hooks and the Action runs its script: on PATH on POSIX; on Windows the one Git for
    Windows ships beside its `git` (a `bash` on PATH there may be WSL's)."""
    if os.name != "nt":
        found = shutil.which(program)
        assert found is not None, f"no {program} on PATH"
        return found
    exec_path = run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout
    return str(Path(exec_path.strip()).parents[2] / "bin" / f"{program}.exe")


def shell_path(path: str) -> str:
    """`path`, a PATH value, as a line of `sh` assigns it: Git for Windows' `sh` reads `/c/dir:/d/dir`, not `C:\\dir;D:\\dir`,
    though it converts the PATH it inherits."""
    if os.name != "nt":
        return path
    return ":".join(re.sub("^([A-Za-z]):", lambda drive: f"/{drive[1].lower()}", entry.replace("\\", "/"))
                    for entry in path.split(os.pathsep) if entry)


def path_first(directory: Path, path: str) -> str:
    """A search path (`PATH`, `PYTHONPATH`) with `directory` searched first, joined with the OS's separator."""
    return f"{directory}{os.pathsep}{path}"


CACHE_ENV = "XDG_CACHE_HOME"
"""The user's cache directory a world names, `<home>/.cache` (`kbfolder.cache_root`): a knowledge folder's engine keeps
its runtime there, under the world's root, where `knowledge_engines_left` reads it. No world passes `%LOCALAPPDATA%`,
which Windows reads first, and a Windows process given no `USERPROFILE` would read `~` as a relative path, each process
then under its own working directory (hosted Windows run 49344081604: every door outside a clone found no engine)."""
WINDOWS_ENVIRONMENT = ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "PATHEXT", "COMSPEC")
"""What a Windows process needs from its parent (AC-189): without SYSTEMROOT Winsock does not load and an engine dies at
start (`OSError [WinError 10106]`, Windows 11, CPython 3.12.10, surveyed 2026-10-28); the others locate the
temporary directory, the profile and the command interpreter."""


def windows_environment() -> dict[str, str]:
    """`WINDOWS_ENVIRONMENT`'s variables, as this process holds them: the base of every environment a test builds by
    hand for a process it starts. On POSIX none is set, and it is empty. AC-189's harness rules refuse a hand-built
    environment with no base."""
    return {name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}

UPKEEP_ENDS = "[gc]\n\tautoDetach = false\n[maintenance]\n\tautoDetach = false\n"
"""The configuration of a fixture's git by which the automatic maintenance a command starts ends before that command
returns, so that nothing changes a repository a test then copies; `gc` for a git older than 2.47, which reads that key
alone. The maintenance itself stays on, as a user has it."""

TEMPLATE_DONE = ".template-built"
"""The file a template's directory holds once its repository is whole, beside it: a name no repository a test builds
takes (a repository named `built` once found this file in its place)."""

TEMPLATE_LEFT_BEHIND = frozenset({"engine.json", "engine.lock", "engine.log", "index"})
"""What a template's `.git/tessera` holds that a copy leaves behind: its engine's files and the derived index."""

_ERROR_LINE = re.compile(r"^(?:\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z tessr (?:lsp|mcp) \d+: (?=  )"
                         r"|\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z tessr (?:lsp|mcp) \d+: error (?=tessr: ))?"
                         r"(tessr: error\[E-[A-Z-]+\]: .+|  did you mean: .+| {16}[\"(].+|  next: .+|history: .+)$")
"""An error's line on standard error: the CLI's as it prints it, or a door's as its log writes it, each line after
the door's prefix (`<time> tessr <door> <pid>: `), the first after `error ` (UGD-5). The line of sixteen spaces is
the one under a `did you mean:` item, which says what its command names: a title in double quotes, a state in
parentheses (ADR-26.2.24.8). A `history:` line follows a history read's last `E-HISTORY-NUMBER` (ADR-5.2)."""
_DIAGNOSTIC_LINE = re.compile(r"^(?:tessr: (?P<said>[a-z]+)|(?:tessr: )?(?P<coded>[a-z]+)\[(?P<code>[^\]]*)\]:)", re.I)
"""A line printed as a diagnostic, in the two shapes tessr prints one: `tessr: <severity>...` and `<word>[<code>]:`
(`error[E-...]`, `ignored[E-...]`, `notice[age]`). Document text tessr echoes (a title, an excerpt, a path) is not a
diagnostic, whatever words it holds."""

_DIAGNOSTIC_KEYS = {"warning", "warnings"}
"""Keys a JSON answer would carry a warning under; an answer's own diagnostics are `error` and, in `status`, `notices`."""


def _diagnostics_in(value) -> list[str]:
    """The keys of a parsed JSON answer, at any depth, that name a diagnostic other than an error."""
    if isinstance(value, list):
        return [key for item in value for key in _diagnostics_in(item)]
    if not isinstance(value, dict):
        return []
    return [key for key in value if key.lower() in _DIAGNOSTIC_KEYS] + \
        [key for item in value.values() for key in _diagnostics_in(item)]


@dataclass
class Result:
    code: int
    out: str
    err: str

    def json(self):
        return json.loads(self.out)

    def drafted(self) -> dict[str, Any]:
        """The draft's answer in a `tessr init --json` answer (ADR-26.2.3), its first step; an answer whose chain holds
        no draft fails here with its exit and its whole output."""
        steps = self.json().get("steps") or [{}]
        assert steps[0].get("step") == "draft", \
            f"expected init's chain, found exit {self.code}\nstdout:\n{self.out}\nstderr:\n{self.err}"
        return steps[0]["answer"]

    def error(self) -> Any:
        """The `error` of a refused `--json` answer, one object or, for a verb that refuses several, a list. An answer that is no refusal, a wrong success above all, fails
        here with its exit and its whole output, never with a bare KeyError."""
        try:
            answer = json.loads(self.out)
        except ValueError:
            answer = None
        assert isinstance(answer, dict) and "error" in answer, \
            f"expected a refusal as JSON, found exit {self.code}\nstdout:\n{self.out}\nstderr:\n{self.err}"
        return answer["error"]


def ask_to_stop(client: Client) -> bytes | None:
    """Send the clone's engine `shutdown`, which every build accepts, and say whether the stop was sent, as `tessr system engine
    stop` counts it (a stop the client asks for): answered 200, answered that the engine is stopping, or its
    answer lost, which includes an answer not come within the answer bound the engine's `engine.json` names, the bound
    every socket operation waits (`Client._shutdown`); to an engine of a build before the key, whose answer is not
    taken, once sent. The stop sent, the bytes of the `engine.json` it was sent to, which the caller's lock wait compares
    (`World.stop_all`). An engine with the lock but no endpoint yet, a connection not opened, or an answer that does not
    prove the key reads None, the stop not sent, so the caller asks again."""
    endpoint, before = client._endpoint_read()
    if endpoint is None:
        return None
    try:
        answer = client._shutdown(endpoint)
    except Lost:
        return before
    except (NotSent, ValueError):
        return None
    if answer is None or answer[0] == 200:
        return before
    error = answer[1].get("error")
    return before if isinstance(error, dict) and error.get("message") == STOPPING_MESSAGE else None


LEDGER_NOTICE = "tessr: notice[ledger]: "
"""The notices of a missing Ledger (AC-2), each printed by its own commands (`LEDGER_SAID`)."""
LEDGER_SAID = {
    "init": re.compile(r"tessr: notice\[ledger\]: (?:refs/tessera/alloc/\S+|\S.* at [0-9a-f]{12}): "),
    "converge": re.compile(r"tessr: notice\[ledger\]: \S+: a new ledger, though "),
    "read": re.compile(r"tessr: notice\[ledger\]: \S+: (?:\S+ holds|this clone holds) no ledger of \S+, though \S+ landed "),
}
"""`tessr init` prints the refusal of a missing Ledger, or of an older version of a file that may state a number, at its
path and commit, and goes on; `tessr setup converge --new-ledger` says that it
created one despite ADR-2.2's evidence; `tessr check`, the commit hook and `tessr status` say that they judged without
one (AC-460)."""
NAMES_COUNTED = re.compile(r"tessr: notice\[ledger\]: (\S+): this clone holds no ledger of \1: its numbers here only count the "
                           r"rows$")
NAMES_UNREAD = re.compile(r"tessr: notice\[ledger\]: (\S+): this clone holds no ledger of \1: this answer reads the files "
                          r"alone, where a retired name reads as bound$")
_NAMES_FILE = r"(?:[^\s\"]+|\"[^\"]+\"|the file named (?:above|below))"
NAMES_LEFT_OUT = re.compile(r"tessr: notice\[ledger\]: (\S+): this clone's ledger of \1 (?:holds no number for \".+, which "
                            rf"{_NAMES_FILE} declares|does not hold every name that {_NAMES_FILE} declares, and this answer may "
                            r"leave one out)$")
"""What an absent or an older Ledger of the Global registry adds, on standard error (AC-2): the first by the commands
whose text gives a name's number, or finds none (`COUNTING`), the second by `tessr check`, the third by `tessr find` and
`tessr status`."""
COUNTING = (("find",), ("resolve",), ("brief",), ("adopt",))
COUNTED_STAMP = re.compile(r"^  (\S+) absent, judged as its initialisation: counter \d+, adopted \S+-\d", re.M)
"""A Ledger's line of the full stamp that `tessr fix --plan` and `tessr check --verbose` print, where it holds a counted
number: the first notice then stands beside it, and beside no other text of the two."""
PASSED_OVER = re.compile(r"tessr: notice\[ledger\]: \S+: \S+(?: to \S+)? (?:is|are) passed over: [0-9a-f]{12}, a ledger head "
                         r"this clone holds, records (?:it|them)(?: and \S.*)?, and (?:\S+|this clone)'s ledger does not$")
"""What a run that steps over a number says, once, on standard error (ADR-2.2, *A Ledger head that git holds is on record
too*): printed by the commands that give a number (`GIVING`)."""
GIVING = (("mint",), ("adopt",), ("sync",), ("draft", "stop"))
HORIZON_NOTICE = "tessr: notice[horizon]: "
"""The numbers that a move of the horizon leaves unread (ADR-6.2): printed by `tessr setup horizon`, and by `check` on any tree that moves
it, the commit hook's included."""
MOVES_NOTICE = "tessr: notice[moves]: "
"""A line of the Default branch's Moves file `tessr sync` has not recorded (ADR-26.2.24.13): printed by `check` of the
working tree and of the staged tree, and the commit hook, on standard output as every notice; `status` prints it too,
among its notices."""
ADOPT_NOTICE = "tessr: notice[adopt]: "
"""`tessr check`'s line for the candidates of the working tree the commit hook adopts under `policy.adopt_on_commit`
(ADR-26.2.13), on standard output as every notice."""
BEHIND_NOTICE = re.compile(r"tessr: notice\[ledger\]: \S+: this clone's view of the ledger, at [0-9a-f]{12}, is behind ")
"""The notice of a Ledger read at the mark (AC-2, AC-628): `tessr check` in every tree, the commit hook and
`tessr status` print it, and no other command."""
CHECK_NOTICES = ("tessr: notice[draft]: ", "tessr: notice[move]: ", "tessr: notice[shape]: this change edits ",
                 "tessr: notice[sync]: ", HORIZON_NOTICE)
"""The notices `tessr check --tree staged` and the commit hook print (AC-2): the draft, move, held-shape and sync
notices (AC-288); `tessr status`'s `notice[shape]: <key>:` is another notice, which neither prints, and no other
command or tree prints these."""


UNFINISHED_NOTICE = re.compile(r"^tessr: notice\[unfinished\]: E-[A-Z-]+: .+$")
"""An unfinished notice (AC-350): a finding `tessr check` on the working tree allows and a commit refuses, printed on
standard error beside the findings, in the error's shape with `notice[unfinished]: <CODE>: ` for its label."""


DEBT_NOTICE = re.compile(r"^tessr: debt\[E-[A-Z-]+\]: .+$")
"""A finding counted as debt (ADR-26.2.25.5), listed by `tessr check --debt` alone, on standard error after the findings
and the unfinished notices, in the error's shape with `debt[<CODE>]` for its label."""


def _unfinished(argv: tuple[str, ...]) -> bool:
    """Whether `argv` is a run that prints unfinished notices (AC-350): `check` judging the working tree, its default."""
    if argv[:1] != ("check",):
        return False
    trees = [following for word, following in zip(argv, argv[1:]) if word == "--tree"]
    return "--propose" not in argv and trees in ([], ["worktree"])


DEBT_GROWN = re.compile(r"^tessr: notice\[debt\]: (this commit|the working tree|commit [0-9a-f]{12}) adds \d+ findings? "
                        r"to the debt of .+ \(\d+ → \d+\)$|"
                        r"^tessr: notice\[debt\]: .+ could not be read whole before this change, so what it adds to the debt "
                        r"is unknown$")
"""A debt file a judged tree's debt grows in, or whose growth is unknown (ADR-8.2): printed by `tessr check` on standard error, after the findings,
the unfinished notices and the debt list, one line per file."""

EXPORT_NOTICE = re.compile(r"^tessr: notice\[export\]: .+$|^withheld titles, addresses and files the text may still show:$|^  \S.*$")
"""What `tessr kb export` alone prints before it writes the file of a view that withholds something (AC-2,
AC-645), on standard error where no terminal reads it: its notice, the notice's second line, and the list."""


HOOK_NOTICE = "tessr: notice[hook]: this clone has no pre-commit hook: its commits are not checked"
"""The line a command that writes what a commit carries prints on standard error in a clone with no pre-commit hook,
whatever standard error is (AC-303, ADR-26.2.24.5), its `next:` after it: a notice, which AC-2 sets aside."""
REWRITE_HOOK_NOTICE = "tessr: notice[hook]: this clone has no post-rewrite hook: what a rebase moves is not checked"
"""What the same commands print where the hooks are an earlier build's (AC-320): its `pre-commit` hook, and no fourth."""

RUNTIME_KEPT = re.compile(r"tessr: notice\[clear\]: \S.* could not be deleted: \S.*$")
"""What `tessr setup clear` prints on standard error, after its answer, where the clear landed and `$GIT_DIR/tessera/` could
not be deleted (AC-354)."""


UNREAD_NOTICE = "tessr: notice[unread]: "
"""A file that Tessera failed to read, named on standard error by a read that went on without it. `check` prints it of an
older version alone: a file of the tree it judges is a finding."""


NAME_NOTICE = "tessr: notice[name]: "
"""A file of a `"named"` storage whose name starts with a number its template does not name (ADR-5.2): printed on
standard output by `check` on any tree and by the commit hook, never a finding; `tessr status` prints it without its
`tessr: `."""
TITLE_NOTICE = "tessr: notice[title]: "
"""A document that keeps its number under a title the branch changed (ADR-5.2): printed on standard output by `check` on
any tree and by the commit hook, never a finding."""
REWRITE_NOTICES = ("tessr: notice[rewrite]: ", "tessr: notice[squash]: ", "tessr: notice[anchor]: ")
"""The notices of work that git wrote again (ADR-6.2, AC-640 to -3): the lines alike that were not matched, the
lines of a squash kept as written, and the Anchor offered; of `check` and the commit hook."""
FLOOR_NOTICE = "tessr: notice[floor]: "
"""A floor ref holding no floor commit of its prefix (ADR-13.2): printed on standard output after its answer by every
command that reads the floors and writes nothing under that prefix, `check`, `status` and `setup horizon` among
them (`FLOOR_NOTICE_COMMANDS`)."""
FLOOR_NOTICE_COMMANDS = (("check",), ("status",), ("mint",), ("adopt",), ("sync",), ("setup", "horizon"),
                         ("setup", "converge"), ("draft", "stop"))
"""The commands that print `FLOOR_NOTICE`, each by its command words."""
SCOPE_NOTICE = "tessr: notice[scope]: "
"""A foreign scope's notice (ADR-33.2.3): its Citations unverified, or its fetch failed. Printed on standard output by
`check` on any tree and the commit hook, by `tessr system fetch` and `tessr sync` for a scope they could not fetch, and
by `tessr resolve` and `tessr brief` for one they answer at its last fetch, a later one having failed."""


CONFIG_NOTICE = "tessr: notice[config]: "
"""The notice `check`, on any tree, and the commit hook print while the judged tree repairs a configuration the default
branch holds refused (AC-381, ADR-8.2), or declares the first one while that branch holds none (AC-421)."""
UNREGISTERED_NOTICE = "tessr: notice[unregistered]: "
"""The notice `check`, on any tree, and the commit hook print of the files with no number that they do not refuse."""
FOREIGN_HOOK_NOTICE = "tessr: notice[hook]: "
"""The notice every command that installs the hooks, `setup hooks`, `init` and a `setup declare` that creates the
configuration, prints on standard output at a hook Tessera did not write and does not recognise as running the gate
(AC-421, ADR-26.2.18)."""


def unhooked(err: str) -> str:
    """`err` without `notice[hook]` and its `next:`, which a command that writes prints in a clone with no pre-commit
    hook (AC-303): what the command itself printed on standard error."""
    lines = err.splitlines(keepends=True)
    out, skip = [], False
    for line in lines:
        if line.rstrip("\n") in (HOOK_NOTICE, REWRITE_HOOK_NOTICE):
            skip = True
            continue
        if skip and line.startswith("  next: "):
            skip = False
            continue
        skip = False
        out.append(line)
    return "".join(out)


def _gate(argv: tuple[str, ...]) -> bool:
    """Whether `argv` is one of the runs that print `CHECK_NOTICES` (AC-2): the commit hook or the merge hook, each
    judging the staged tree, or `check` judging it."""
    if argv[:2] in (("system", "pre-commit"), ("system", "pre-merge-commit")):
        return True
    return argv[:1] == ("check",) and any(word == "--tree" and following == "staged"
                                          for word, following in zip(argv, argv[1:]))


def check_only_errors(result: Result, argv: tuple[str, ...]) -> None:
    """AC-2: stderr holds only error-shaped lines, from `check` on the working tree its unfinished notices (AC-350), and
    from `check --debt` its debt findings (ADR-26.2.25.5), from `check` its debt growth notices (ADR-8.2),
    and from any command the file it left unread; standard output prints no diagnostic but an error (a finding the
    ignore list waives stays one, `ignored[E-...]`, AC-122), from `tessr status` its notices, and from `tessr check
    --tree staged` and the commit hook their draft, move, held-shape and sync notices, `CHECK_NOTICES` (AC-277, AC-28,
    AC-160, AC-288, AC-2: the notices of another verb, printed by no other command or tree,
    on standard output as every notice); a JSON answer carries none under a warning key. A refusal exits other
    than 0 with its error on stderr, except `tessr fix` and `tessr fix --plan`, which exit with the judgement's code
    while they leave a finding, their counts on standard output and no finding (AC-289, AC-368), and `tessr check
    --code` or `--path`, whose exit is the whole judgement's while they may print none of its findings (AC-411), and the
    commit hook, which prints the whole of `check`'s output, its refusal included, on standard output (AC-75). The
    rule reads a diagnostic's shape, not its
    words: an echoed document that says "warning" is content, not a diagnostic."""
    told = f"tessr {' '.join(argv)}"
    unfinished = _unfinished(argv)
    for line in result.err.splitlines():
        assert (_ERROR_LINE.match(line) or unfinished and UNFINISHED_NOTICE.match(line)
                or line in (HOOK_NOTICE, REWRITE_HOOK_NOTICE)
                or argv[:1] == ("check",) and "--debt" in argv and DEBT_NOTICE.match(line)
                or argv[:1] == ("check",) and DEBT_GROWN.match(line)
                or argv[:2] == ("kb", "export") and EXPORT_NOTICE.match(line)
                or argv[:2] == ("setup", "clear") and RUNTIME_KEPT.match(line)
                or any(argv[:len(words)] == words for words in COUNTING) and NAMES_COUNTED.match(line)
                or argv[:1] in (("check",), ("fix",)) and (counted := NAMES_COUNTED.match(line)) is not None
                and counted[1] in COUNTED_STAMP.findall(result.out)
                or argv[:1] == ("check",) and NAMES_UNREAD.match(line)
                or argv[:1] in (("find",), ("status",)) and NAMES_LEFT_OUT.match(line)
                or any(argv[:len(words)] == words for words in GIVING) and PASSED_OVER.match(line)
                or line.startswith(UNREAD_NOTICE)), \
            f"{told}: non-error diagnostic on stderr: {line!r}"
    allowed = {"error", "notice"} if argv[:1] == ("status",) else {"error"}
    for line in result.out.splitlines():
        shape = _DIAGNOSTIC_LINE.match(line)
        if shape:
            severity = (shape["said"] or shape["coded"]).lower()
            if severity == "ignored" and shape["code"].startswith("E-"):
                continue
            if line.startswith(CHECK_NOTICES) and _gate(argv):
                continue
            if line.startswith((CONFIG_NOTICE, UNREGISTERED_NOTICE)) and (argv[:1] == ("check",) or _gate(argv)):
                continue
            if line.startswith(FOREIGN_HOOK_NOTICE) and (argv[:1] == ("init",)
                                                         or argv[:2] in (("setup", "declare"), ("setup", "hooks"))):
                continue
            if line.startswith(HORIZON_NOTICE) and (argv[:1] == ("check",) or argv[:2] == ("setup", "horizon")):
                continue
            if line.startswith(ADOPT_NOTICE) and argv[:1] == ("check",):
                continue
            if line.startswith(MOVES_NOTICE) and (argv[:1] == ("check",) or _gate(argv)):
                continue
            if LEDGER_SAID["converge"].match(line) and argv[:2] == ("setup", "converge") and "--new-ledger" in argv:
                continue
            if LEDGER_SAID["init"].match(line) and argv[:1] == ("init",):
                continue
            if LEDGER_SAID["read"].match(line) and (argv[:1] == ("check",) or _gate(argv)):
                continue
            if BEHIND_NOTICE.match(line) and (argv[:1] == ("check",) or _gate(argv)):
                continue
            if line.startswith((NAME_NOTICE, TITLE_NOTICE)) and (argv[:1] == ("check",) or _gate(argv)):
                continue
            if line.startswith(REWRITE_NOTICES) and (argv[:1] == ("check",) or _gate(argv)):
                continue
            if line.startswith(FLOOR_NOTICE) and any(argv[:len(words)] == words for words in FLOOR_NOTICE_COMMANDS):
                continue
            if line.startswith(SCOPE_NOTICE) and (argv[:1] in (("check",), ("sync",), ("resolve",), ("brief",))
                                                  or _gate(argv)
                                                  or argv[:2] == ("system", "fetch")):
                continue
            assert not line.startswith(CHECK_NOTICES), f"{told}: a notice of the staged tree's check: {line!r}"
            assert severity in allowed, f"{told}: {severity} diagnostic on standard output: {line!r}"
    try:
        answer = json.loads(result.out)
    except ValueError:
        answer = None
    if answer is not None:
        assert not _diagnostics_in(answer), f"{told}: JSON answer carries {_diagnostics_in(answer)}: {result.out!r}"
        if isinstance(answer, dict) and argv[:1] != ("status",):
            assert "notices" not in answer, f"{told}: notices outside tessr status: {result.out!r}"
    fixed = argv[:1] == ("fix",) and all(word.startswith("-") or before == "--was" for before, word in zip(argv, argv[1:]))
    selected = argv[:1] == ("check",) and any(word in ("--code", "--path") or word.startswith(("--code=", "--path="))
                                              for word in argv[1:])
    if result.code != 0 and "--json" not in argv and not fixed and not selected:
        refusal = result.out if argv == ("system", "pre-commit") else result.err
        assert result.err or refusal, f"{told}: exit {result.code} without an error on stderr"


UNWORDED = re.compile(r"(this clone|[^\s\"]+) holds no ledger of ([a-z0-9, -]+), and nothing here shows that these numbers "
                      r"are new: ask the repository's owner")
"""The refusal of a Ledger nobody gave the word for (ADR-2.2, AC-627): where the numbers are taken, and the
keys of the registries that wait."""


def worded(keys: list[str]) -> list[str]:
    return [part for key in keys for part in ("--new-ledger", key)]


class World:
    """A sandbox: its own git configuration, bare remotes, clones and their engines. Its `PATH` finds `tessr` first in
    its own `build-under-test/`, a shim of this build: the hooks `tessr init` installs `exec tessr`, and a hook a
    commit of the world runs must run the build under test, never a `tessr` the machine installed, or none at all."""

    def __init__(self, root: Path, templates: Path | None = None, lazy_fetch_seconds: float | None = WAIT_SECONDS):
        """`templates`: the session's directory of repositories built once and copied per test (`from_template`);
        None builds each in place. `lazy_fetch_seconds`: the lazy fetch's deadline every engine of this world gives
        (`LAZY_FETCH_ENV`); None keeps the product's."""
        self.root = root
        self.templates = templates
        home = root / "home"
        home.mkdir()
        gitconfig = home / ".gitconfig"
        write_lf(gitconfig, "[user]\n\tname = Test\n\temail = test@example.invalid\n"
            "[init]\n\tdefaultBranch = main\n[protocol \"file\"]\n\tallow = always\n"
            "[advice]\n\tdetachedHead = false\n" + UPKEEP_ENDS)
        self.env = {
            "PATH": path_first(command_shim(root / "build-under-test", "tessr", TESSR_SHIM).parent,
                               os.environ["PATH"]),
            "HOME": str(home), "GIT_CONFIG_GLOBAL": str(gitconfig),
            "GIT_CONFIG_NOSYSTEM": "1", "PYTHONPATH": path_first(root / "engine-starts-shim", str(SRC)),
            ENGINE_STARTS_ENV: str(root / "engine-starts"), "TESSR_ENGINE_IDLE_SECONDS": "60",
            **({} if lazy_fetch_seconds is None else {LAZY_FETCH_ENV: str(float(lazy_fetch_seconds))}),
            "LANG": "C.UTF-8", "PYTHONUTF8": "1", CACHE_ENV: str(home / ".cache"),
            **windows_environment(),
        }
        self.clones: list[Path] = []
        # The repositories whose numbers this world owns: each bare remote and each repository it made, but those made
        # with `started` false. Then each Ledger it gave the word for, once (`_worded`).
        self.owned: set[Path] = set()
        self.words: set[tuple[Path, str, str]] = set()
        self.asked: set[tuple[Path, str, str]] = set()
        # The door processes (`tessr system lsp`, `tessr system mcp`) this world's sessions started, each ended at
        # teardown if its test left it running (`_end_doors`).
        self.doors: list[subprocess.Popen] = []
        self.starts = root / "engine-starts"
        self.starts.mkdir()
        write_sitecustomize(root / "engine-starts-shim")

    def sandbox_this_process(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """This process's environment, as git reads it, made this world's until the test ends (`monkeypatch`): for a
        `Git` or an engine served in this process, whose git inherits it. Git's configuration comes from the world's
        `HOME` and global file alone, as for a process this world spawns; no `GIT_` variable and no `XDG_CONFIG_HOME`
        of the developer's reaches it. A knowledge folder's engine keeps its runtime under the world's cache directory
        (`CACHE_ENV`), never the developer's `%LOCALAPPDATA%`, which Windows would otherwise name first.

        An engine an in-process client starts (`Client._start`, which gives it this process's environment) records its
        start in this world's `engine-starts`, as an engine this world spawns does (`ENGINE_STARTS_SHIM`, first on
        `PYTHONPATH`), so `stop_all` waits for it too. Unrecorded, a second engine whose start was in flight, started
        beside the first by a concurrent request or once the start interval passed, takes the lock once
        `stop_all` has stopped the first and serves past the test (measured 2026-12-05: AC-230's buffer-change tests,
        under 12 busy processes on 8 CPUs, left one in 14 runs of 30). Its start is recorded from before its process
        exists (`RECORDED_POPEN`, installed here), not only once its interpreter runs: in between, as long as the
        runner's load makes it, `stop_all` saw no start in flight (hosted run 49261275952, AC-230's buffer-change tests
        again). That engine gives a lazy fetch this world's deadline (`LAZY_FETCH_ENV`), or the product's when the world
        keeps it."""
        for name in list(os.environ):
            if name.startswith("GIT_") or name in ("XDG_CONFIG_HOME", "LOCALAPPDATA"):
                monkeypatch.delenv(name)
        for name in ("HOME", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", CACHE_ENV):
            monkeypatch.setenv(name, self.env[name])
        monkeypatch.setenv(ENGINE_STARTS_ENV, str(self.starts))
        monkeypatch.setattr(subprocess, "Popen", RECORDED_POPEN)
        if LAZY_FETCH_ENV in self.env:
            monkeypatch.setenv(LAZY_FETCH_ENV, self.env[LAZY_FETCH_ENV])
        else:
            monkeypatch.delenv(LAZY_FETCH_ENV, raising=False)
        monkeypatch.setenv("PYTHONPATH", path_first(self.root / "engine-starts-shim", os.environ["PYTHONPATH"]))

    def from_template(self, name: str, key: str, build: Callable[[World, str], Path]) -> Path:
        """The repository `build(world, name)` makes, at `self.root / name`: built once per session (per pytest-xdist
        worker) for `key`, in a world of its own under `templates` whose engines are then stopped, whether the build
        returned or failed, and copied here for each test. The copy is what a build of its own would leave, its refs,
        objects and high-water mark included, less what an engine of the template left (`TEMPLATE_LEFT_BEHIND`), so
        no test shares an engine, a lock or a cache with another; its `$GIT_DIR` on another inode, it draws its own
        clone id at its first command (ADR-3.2). A world without
        `templates` builds in place.

        `build` makes each repository where it stays, one of several below its directory as `<name>/<its name>`, and
        moves none: on Windows a folder cannot be moved while the process of an engine that served it runs, which it does
        for a moment after its lock is free, and a move that falls back to a copy cannot delete git's read-only objects."""
        if self.templates is None:
            return build(self, name)
        template = self.templates / key
        if not (template / TEMPLATE_DONE).exists():
            remove_tree(template)
            template.mkdir(parents=True)
            builder = World(template)
            try:
                built = build(builder, name)
            finally:
                builder.stop_all()
            assert built == template / name, f"{key}: built at {built}, not at {template / name}"
            write_lf(template / TEMPLATE_DONE, name + "\n")

        def left_behind(directory: str, names: list[str]) -> set[str]:
            return set(names) & TEMPLATE_LEFT_BEHIND if Path(directory).parts[-2:] == (".git", "tessera") else set()

        path = self.root / name
        shutil.copytree(template / name, path, symlinks=True, ignore=left_behind)
        self.clones.append(path)
        return path

    def git(self, cwd: Path, *args: str, check: bool = True) -> str:
        proc = run_bounded(["git", *args], cwd=cwd, env=self.env, capture_output=True, encoding="utf-8")
        if check and proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} in {cwd} failed ({proc.returncode}): {proc.stderr}")
        return proc.stdout.strip()

    def tessr(self, cwd: Path, *argv: str, env: dict[str, str] | None = None, stdin: bytes | None = None) -> Result:
        """`tessr <argv>` in `cwd`, `stdin` its standard input when given (none read otherwise). `env` goes over
        this world's; a `PYTHONPATH` it names keeps its order, behind the world's shim when nothing on it records engine
        starts (`_recording`). Where the command is refused for a first Ledger of a repository this world owns, the
        world gives the word and the command runs again (`_worded`)."""
        if argv == ("init",) and stdin is None and self._answers_init(cwd):
            from support.question import answered

            result = answered(self, cwd, *argv, env=env)
            place = self._place(cwd, "origin") if self._place(cwd, "origin") in self.owned else cwd
            self.words |= {(place, ref.rpartition("/")[2], self._ended(place))
                           for ref in self.git(place, "for-each-ref", "--format=%(refname)", "refs/tessera/alloc/").split()}
            return result
        result = self._ran(cwd, argv, env, stdin)
        if result.code == 0 and not self._goes_on(argv, result):
            return result
        asked = set(self.asked)
        answer = self._worded(cwd, argv, env, stdin, result)
        for place, key, ended in self.asked - asked:  # given: the Ledger stands now, so its loss is refused from here on
            if self.git(place, "for-each-ref", f"refs/tessera/alloc/{key}"):
                self.words.add((place, key, ended))
        self.asked -= {*self.asked} - asked
        return answer

    def _ran(self, cwd: Path, argv: tuple[str, ...], env: dict[str, str] | None, stdin: bytes | None) -> Result:
        proc = run_bounded([*COMMAND, *argv], run=forks.run, cwd=cwd, env=self.variables(env),
                           input=stdin if stdin is not None else b"")
        result = Result(proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8"))
        check_only_errors(result, argv)
        if cwd not in self.clones:
            self.clones.append(cwd)
        return result

    def _worded(self, cwd: Path, argv: tuple[str, ...], env: dict[str, str] | None, stdin: bytes | None,
                refused: Result) -> Result:
        """What `argv` answers once the owner of the numbers has given the word (ADR-2.2), `refused` when this world may
        not give it: "in every other criterion, each Ledger that a step creates is started on the word, given by the
        harness, though the criterion does not say it" (AC-627).

        It is given only after the product asked for it by its whole refusal, in a repository this world owns, and once
        for each Ledger until a clear or a purge ends it: one lost otherwise is refused to the test, as to any user. A remote made with `started`
        false, a `git clone --bare` and a clone in Local mode are none of its own, so a test of the word is never helped.
        `setup converge` runs again with the option, `draft stop` with `y` typed at a terminal, and any other command as
        it was typed, after a `setup converge` with the option, whose `.gitattributes` is taken back. `tessr init` is
        refused nothing: it names the ledgers that wait and goes on (`_goes_on`), and it too runs again."""
        keys = self._may_word(cwd, refused)
        if not keys:
            return refused
        if argv[:2] == ("draft", "stop"):
            from support.question import answered

            return answered(self, cwd, *argv, env=env)
        if argv[:2] == ("setup", "converge"):
            return self._ran(cwd, (*argv, *worded(keys)), env, stdin)
        attributes = cwd / ".gitattributes"
        before = attributes.read_bytes() if attributes.is_file() else None
        started = self._ran(cwd, ("setup", "converge", *worded(keys)), None, None)
        if more := self._may_word(cwd, started):  # `argv` named the Registry it writes in; a convergence starts them all
            started = self._ran(cwd, ("setup", "converge", *worded([*keys, *more])), None, None)
        elif "E-DRAFT-SHARED" in started.err:  # a tree that drafts starts nothing: the owner's own clone does
            owner = self.clone(Path(self.git(cwd, "remote", "get-url", "origin")), f"owner-{len(self.words)}")
            started = self._ran(owner, ("setup", "converge", *worded(keys)), None, None)
            if more := self._may_word(owner, started):
                started = self._ran(owner, ("setup", "converge", *worded([*keys, *more])), None, None)
        where = UNWORDED.search(refused.out + refused.err)[1]
        held = self.git(cwd, "for-each-ref", "--format=%(refname)") if where == "this clone" else \
            self.git(cwd, "ls-remote", where)
        assert all(f"refs/tessera/alloc/{key}" in held for key in keys), \
            f"the word of {keys} in {cwd}: {started.out}{started.err}"
        if before is not None:
            attributes.write_bytes(before)
        elif attributes.is_file():
            attributes.unlink()
        return self._ran(cwd, argv, env, stdin)

    @staticmethod
    def _goes_on(argv: tuple[str, ...], result: Result) -> bool:
        """Whether `argv` is a `tessr init` that did the rest and says which ledgers wait for the word, in a tree that
        does not draft: in one that does, the validation starts them, never this world."""
        told = result.out + result.err
        return argv[:1] == ("init",) and UNWORDED.search(told) is not None and "tessr draft stop" not in told

    def _place(self, cwd: Path, remote: str) -> Path:
        url = self.git(cwd, "remote", "get-url", remote, check=False)
        return Path(url2pathname(url.removeprefix("file://"))) if url.startswith("file://") else Path(url)

    def _ended(self, place: Path) -> str:
        """What records that a Ledger of `place` ended on purpose: what an earlier build's clear and purges left."""
        return self.git(place, "for-each-ref", "refs/tessera/cleared", "refs/tessera/floor/")

    def _answers_init(self, cwd: Path) -> bool:
        """Whether a plain `tessr init` in `cwd` meets the owner, at a terminal, who answers `y` to its question if it
        asks one: a declared configuration, which leaves it no other question, in a repository this world owns none of
        whose worded Ledgers was lost since. `init` starts its ledgers and writes the rest in one run, so the word
        cannot be given beside it."""
        place = self._place(cwd, "origin")
        place = place if place in self.owned else cwd
        if place not in self.owned or not (cwd / ".tessera/registries.toml").is_file():
            return False
        ended, held = self._ended(place), self.git(place, "for-each-ref", "--format=%(refname)").split()
        return all(f"refs/tessera/alloc/{key}" in held for at, key, when in self.words if (at, when) == (place, ended))

    def _may_word(self, cwd: Path, refused: Result) -> list[str]:
        """The registries `refused` waits for the word of, where this world may give it (`_worded`), none
        otherwise."""
        told = UNWORDED.search(refused.out + refused.err)
        if "E-ALLOC-ABSENT" not in refused.out + refused.err or told is None:
            return []
        place = cwd if told[1] == "this clone" else self._place(cwd, told[1])
        if place not in self.owned:
            return []
        ended = self._ended(place)
        given = {(place, key, ended) for key in told[2].split(", ")}
        if given & (self.words | self.asked):
            return []
        self.asked |= given
        return told[2].split(", ")

    def variables(self, env: dict[str, str] | None = None) -> dict[str, str]:
        """The variables that `tessr(cwd, …, env=env)` runs in: those a request of the same environment brings."""
        return self._recording({**self.env, **(env or {})})

    def _recording(self, env: dict[str, str]) -> dict[str, str]:
        """`env` with a `sitecustomize` on its `PYTHONPATH`: its own, which `write_sitecustomize` wrote, or this world's.
        A test that runs another build names that build's package there and nothing else, and its commands' engine starts
        were then recorded nowhere: a command starts an engine again when the first has not answered within the start
        interval, the second waits for the first's lock, takes it once the first is stopped, and served past the test,
        since `stop_all` saw no start in flight (hosted run 51131218732, a build before schema 15)."""
        path = env["PYTHONPATH"]
        if any((Path(entry) / "sitecustomize.py").is_file() for entry in path.split(os.pathsep) if entry):
            return env
        return {**env, "PYTHONPATH": path_first(self.root / "engine-starts-shim", path)}

    def bare(self, name: str = "remote.git", started: bool = True) -> Path:
        """An empty bare remote, whose ledgers this world gives the word for as they are first needed (`_worded`). With
        `started` false it gives none: what a test of the word needs."""
        path = self.root / name
        self.git(self.root, "init", "--bare", "-q", str(path))
        if started:
            self.owned.add(path)
        return path

    def repo(self, name: str, started: bool = True) -> Path:
        """A new repository, one of this world's clones (`stop_all`) from its creation: an in-process client may start
        its engine though no `tessr` this world runs ever names it. `started` as `bare` reads it, for Local mode."""
        path = self.root / name
        path.mkdir(parents=True)
        self.git(path, "init", "-q")
        self.clones.append(path)
        if started:
            self.owned.add(path)
        return path

    def write_config(self, repo: Path, registries: str = EXAMPLE_REGISTRIES, remote: str | None = "origin") -> None:
        """`.tessera/registries.toml` holding `registries` and, unless `remote` is None (a text that declares its own),
        completed for `remote` (`configured`)."""
        (repo / ".tessera").mkdir(exist_ok=True)
        write_lf(repo / ".tessera/registries.toml", registries if remote is None else configured(registries, remote))

    def commit_all(self, repo: Path, message: str = "commit") -> str:
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", message)
        return self.git(repo, "rev-parse", "HEAD")

    def seeded_remote(self, registries: str = EXAMPLE_REGISTRIES, extra: dict[str, str] | None = None,
                      remote: str = "origin", started: bool = True, name: str = "remote.git") -> Path:
        """A bare remote whose main branch holds the configuration, its allocator naming `remote` (and optional extra
        files); `started` and `name` as `bare` reads them."""
        bare = self.bare(name, started)
        seed = self.repo("seed")
        self.write_config(seed, registries, remote)
        for rel, text in (extra or {}).items():
            (seed / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(seed / rel, text)
        self.commit_all(seed, "configuration")
        self.git(seed, "remote", "add", "origin", str(bare))
        self.git(seed, "push", "-q", "origin", "main")
        return bare

    def record_default(self, repo: Path, remote: Path, branch: str = "main", name: str = "origin") -> None:
        """`branch`, already pushed from `repo` to the bare `remote`, made the remote's HEAD, and recorded in `repo` as
        `refs/remotes/<name>/HEAD`, as `git clone` records it: in remote mode every verb reads the default branch there
        (AC-272), and a repository given its remote by `git remote add` records none."""
        self.git(remote, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
        self.git(repo, "remote", "set-head", name, "--auto")

    def clone(self, remote: Path, name: str) -> Path:
        """A clone of `remote`, one of this world's clones (`stop_all`) from its creation, as `repo`'s is. It holds what git
        sends, as a clone of a real remote does: a clone of a local path copies the objects no ref names too, and with
        them each Ledger head that a test had the remote lose, whose numbers a mint then passes over (ADR-2.2)."""
        path = self.root / name
        self.git(self.root, "clone", "-q", "--no-local", str(remote), str(path))
        self.clones.append(path)
        return path

    def remote_refs(self, remote: Path, prefix: str = "refs/tessera/") -> dict[str, str]:
        out = self.git(remote, "for-each-ref", "--format=%(refname) %(objectname)", prefix)
        return dict(line.split(" ", 1) for line in out.splitlines() if line)

    def first_ledgers(self, repo: Path, *keys: str) -> None:
        """The ledgers of `keys`, every one `main` declares and no Ledger holds, created from `repo` by an owner
        who answers `y` (ADR-2.2): for a fixture that then runs `tessr` by another way than `World.tessr`, whose remote
        this world gives no word for, or that starts a lost Ledger again."""
        from support.question import answered

        created = answered(self, repo, "setup", "converge")
        place = self._place(repo, "origin")
        held = self.git(place if place != Path() else repo, "for-each-ref", "--format=%(refname)").split()
        assert created.code == 0 and {f"refs/tessera/alloc/{key}" for key in keys} <= set(held), \
            created.out + created.err

    def unseen(self, repo: Path, *keys: str, remote: str = "origin") -> None:
        """`repo` as a clone whose fetches never found the ledgers of `keys`: no ref in its view, and no mark in its
        High-water file. With the mark left, a Ledger is a lost one, refused `E-ALLOC-REGRESSION`
        (AC-628)."""
        marks = repo / ".git/tessera/high-water.json"
        held = json.loads(marks.read_text(encoding="utf-8"))
        for key in keys:
            self.git(repo, "update-ref", "-d", f"refs/tessera/fetched/{remote}/{key}")
            assert held.pop(key, None) is not None, f"{key} has no mark in {marks}"
        write_lf(marks, json.dumps(held))

    def ledger_file(self, repo: Path, ref: str, name: str) -> str | None:
        proc = run_bounded(["git", "cat-file", "-p", f"{ref}:{name}"], cwd=repo, env=self.env,
                           capture_output=True, encoding="utf-8")
        return proc.stdout if proc.returncode == 0 else None

    def stop_all(self) -> None:
        """Ends only once every engine of this world's clones has let its lock go, and no engine start its environment
        made is in flight (`starts_in_flight`): an engine spawned whose interpreter has not run yet, by its spawn
        record, and one still starting, by its own. One started while another held the lock tries it again for a
        bounded while and serves when it frees, and one spawned by a process that did not wait for it can
        still be starting when that process has exited, so an engine stopped here can be followed by one whose start
        was in flight; each such engine is stopped in turn (`_stop_engines`), within `START_TIMEOUT_SECONDS` of
        teardown's beginning. Every door process still running is ended first (`_end_doors`): a door is a client of
        those engines."""
        self._end_doors()
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while True:
            starting = starts_in_flight(self.starts)  # read before the sweep: one that locks during it is swept next
            self._stop_engines()
            if not starting:
                return
            assert time.monotonic() < deadline, (
                f"engine starts {starting} still in flight {START_TIMEOUT_SECONDS:g} s after teardown began, holding "
                "no engine lock of this world's clones")
            time.sleep(0.01)

    def _end_doors(self) -> None:
        """Every door process this world's sessions started that its test left running, a test that failed before its
        session's `close` among them, ended as an editor ends one: its input closed, at whose end a door exits (UGD-5).
        One still running `WAIT_SECONDS` later is killed, and fails the test: a door that outlives its input is a
        defect. Left running, a door would hold its session's reader threads alive to the session's end, and, on
        Windows, outlive the run."""
        running = [door for door in self.doors if door.poll() is None]
        for door in running:
            try:
                door.stdin.close()
            except OSError:
                pass  # its end of the pipe gone with it: the door has exited meanwhile
        outlived = []
        for door in running:
            try:
                door.wait(timeout=WAIT_SECONDS)
            except subprocess.TimeoutExpired:
                door.kill()
                door.wait(timeout=WAIT_SECONDS)
                outlived.append(door.args)
        assert not outlived, f"door processes still running {WAIT_SECONDS:g} s after their input ended: {outlived}"

    def engine_starts(self) -> list[int]:
        """The pids of the engine processes this world's environment started that are still starting."""
        return engine_starts(self.starts)

    def _stop_engines(self) -> None:
        """Ends only once every engine of this world's clones has let its lock go, the liveness truth (ADR-3.2). Each is
        given what `tessr system engine stop` gives it (a stop the client asks for): its stop sent within the start
        deadline, `START_TIMEOUT_SECONDS` from teardown's beginning; its answer within the answer bound its `engine.json`
        names (`ask_to_stop`); then its lock released within `LOCK_WAIT_SECONDS` of that answer or its loss, unless
        `engine.json` names another engine meanwhile: that stop reached no engine of the file's, and the new one is asked
        in turn, as the client counts it (a stop the client asks for). An engine
        still alive past its own bound fails the test, once every other engine has stopped or passed its own. So an
        engine whose shutdown waits behind connections it has yet to accept, a flood a test made, is not failed for a
        stop it never received. They are asked in-process and in one pass, so a world pays no interpreter per clone and
        waits for its engines together. A linked worktree, whose `.git` is a file, keeps the spawned stop."""
        engines = []
        for clone in self.clones:
            git = clone / ".git"
            lock = git / "tessera/engine.lock"
            if git.is_file():
                run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone, env=self.env,
                            capture_output=True)
                engines.append(Client(clone))
            elif lock.is_file() and held(lock):
                engines.append(Client(clone))
        began = time.monotonic()
        bounds = {client: began + START_TIMEOUT_SECONDS for client in engines}
        sent: dict[Client, bytes] = {}
        while True:
            engines = [client for client in engines if client.engine_running()]
            for client in engines:
                now_bytes = client._endpoint_bytes()
                if client in sent and now_bytes is not None and now_bytes != sent[client]:
                    del sent[client]
                    bounds[client] = time.monotonic() + START_TIMEOUT_SECONDS
                if client not in sent and (asked := ask_to_stop(client)) is not None:
                    sent[client] = asked
                    bounds[client] = time.monotonic() + LOCK_WAIT_SECONDS
            now = time.monotonic()
            if all(now > bounds[client] for client in engines):
                break
            time.sleep(0.01)
        assert not engines, "engines still alive at teardown: " + "; ".join(
            f"{client.worktree}: "
            + (f"its lock still held {LOCK_WAIT_SECONDS:g} s after its shutdown was answered or lost" if client in sent
               else f"no shutdown sent within {START_TIMEOUT_SECONDS:g} s") for client in engines)


def engine_starts(directory: Path) -> list[int]:
    """The pids of the engine processes that recorded their start in `directory` (`ENGINE_STARTS_SHIM`) and are still
    starting: alive and holding no engine lock yet."""
    return sorted(int(record.stem) for record in directory.glob("*.lock") if held(record))


def starts_in_flight(directory: Path) -> list[str]:
    """Every engine start recorded in `directory` that has not settled (`ENGINE_STARTS_SHIM`): each engine process
    still starting, by its pid (`engine_starts`), then each engine spawned that has not locked its own record yet, by
    its spawn record's name. The spawn records are read first: an engine locks its own record before it deletes its
    spawn record, so a start that hands one over to the other while this reads is seen in one or both. Read the other
    way round, a hand-over between the two reads is seen in neither (hosted run 49297747367)."""
    spawned = sorted(record.name for record in directory.glob("*.spawned"))
    return [*map(str, engine_starts(directory)), *spawned]


def engines_left(root: Path) -> list[Path]:
    """The worktree of every clone under `root` whose engine lock a live process holds (the liveness truth, ADR-3.2),
    in path order. A lock lives in its clone's git directory, `tessera/engine.lock`: under the worktree's `.git`, or
    for a linked worktree under the main clone's `.git/worktrees/<name>`, whose `gitdir` file names the worktree's
    `.git`. Git's object stores are not walked: no lock lives there."""
    found = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if name != "objects")
        here = Path(directory)
        if here.name == "tessera" and "engine.lock" in files and held(here / "engine.lock"):
            git_dir = here.parent
            linked = git_dir / "gitdir"
            found.append(Path(linked.read_text("utf-8").strip()).parent if linked.is_file() else git_dir.parent)
    return sorted(found)


def knowledge_engines_left(root: Path) -> list[Path]:
    """The runtime directory of every knowledge folder's engine under `root` whose engine lock a live process holds, in
    path order: `tessera/kb/<id>/engine.lock` under a user's cache directory (`kbfolder.cache_dir`, ADR-30.2.7), which
    lies under `root` for every world's and every replay's home. Such an engine serves no clone, so `engines_left`,
    which reads clones' git directories, never names it."""
    found = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if name != "objects")
        here = Path(directory)
        if (here.parent.name == "kb" and here.parent.parent.name == "tessera" and "engine.lock" in files
                and held(here / "engine.lock")):
            found.append(here)
    return sorted(found)


def end_knowledge_engine(runtime: Path) -> None:
    """The knowledge folder's engine whose runtime is `runtime` (`knowledge_engines_left`) ended by its pid, which its
    `engine.json` names, and waited for until its engine lock is free, within `WAIT_SECONDS`: what serves no clone has
    no worktree `tessr system engine stop` can be run in, and its folder is not named under its runtime."""
    pid = json.loads((runtime / "engine.json").read_bytes())["pid"]
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + WAIT_SECONDS
    while held(runtime / "engine.lock"):
        assert time.monotonic() < deadline, f"the engine {pid} of {runtime} still held its lock {WAIT_SECONDS} s on"
        time.sleep(0.01)


SPEC_FORM = """
[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true

[[registries.spec.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
scope = "parent"
"""


FORMS_REGISTRIES = """\
schema = 15

[project]
name = "forms"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
""" + SPEC_FORM


def padded_storage(registries: str, path: str, width: int) -> str:
    """`registries` with the directory registry stored at `path` naming its files `{PREFIX}-{n:0W}.md`, W = `width`,
    under the cite policy `strict` (`strict_policy`): a token of its prefix padded to W digits is `E-CITE-PADDED`, to
    any other count `E-CITE-WIDTH` (ADR-7.2)."""
    line = f'path = "{path}"\n'
    assert registries.count(line) == 1, f"no single storage at {path}"
    key = re.findall(r"^\[registries\.([a-z][a-z0-9-]*)\.storage\]$", registries[:registries.index(line)], re.M)[-1]
    return strict_policy(registries.replace(line, line + f'file_name = "{{PREFIX}}-{{n:0{width}}}.md"\n'), key)


def strict_policy(registries: str, *keys: str) -> str:
    """`registries` with `cite_policy = "strict"` declared on each Registry of `keys` (ADR-7.2): a token of its prefix
    padded with zeros is a lookalike, `E-CITE-PADDED` or `E-CITE-WIDTH`, never a Citation."""
    for key in keys:
        header = f"[registries.{key}]\n"
        assert registries.count(header) == 1, f"no single table [registries.{key}]"
        registries = registries.replace(header, header + 'cite_policy = "strict"\n')
    return registries


def local_repo_with(world: World, files: dict[str, str], registries: str = FORMS_REGISTRIES,
                    name: str = "repo", adopt: tuple[str, ...] = ()) -> Path:
    """A local-mode repository: the configuration and `files` committed on main, the ledgers converged,
    and each directory of `adopt` adopted."""
    repo = world.repo(name)
    world.write_config(repo, registries, remote="")
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(text.encode("utf-8"))
    world.commit_all(repo, "configuration and documents")
    converge = world.tessr(repo, "setup", "converge", "--json")
    assert converge.code == 0, converge.out
    if adopt:
        adopted = world.tessr(repo, "adopt", *adopt, "--json")
        assert adopted.code == 0, adopted.out
    return repo


def utc_day(world, repo: Path, commit: str) -> str:
    """The UTC day of `commit`'s committer date, as a history read's finding names it (ADR-5.2)."""
    stamp = int(world.git(repo, "show", "-s", "--format=%ct", commit))
    return datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc).date().isoformat()
