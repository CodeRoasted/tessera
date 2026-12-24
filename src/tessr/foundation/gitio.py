"""Every git invocation goes through `Git`: one place to run, capture and fail explicitly."""

from __future__ import annotations

import contextvars
import hashlib
import mmap
import ntpath
import os
import posixpath
import re
import signal
import struct
import subprocess
import threading
import zlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache, cached_property
from pathlib import Path
from typing import Any, BinaryIO, TypeVar

from .errors import Diagnostic, TesseraError, fail, literal
from .runtime import remove, remove_tree, write_atomic

INDEX_FILE_ENV = "GIT_INDEX_FILE"
OBJECT_DIRECTORY_ENV = "GIT_OBJECT_DIRECTORY"
ALTERNATES_ENV = "GIT_ALTERNATE_OBJECT_DIRECTORIES"
SCRATCH_PREFIX = "tessr-objects-"
"""The name's prefix of every scratch entry an object read makes in the temporary directory, each deleted before the
read returns: a converted blob's object directory (`Git.committed_bytes`), a reader's standard error (`_Reader`), the
repository `ignored_paths` asks git in."""
NONINTERACTIVE_ENV = "GCM_INTERACTIVE"
"""What makes Git Credential Manager show no dialog, set to `never` for the session's fetch (`Git.noninteractive`)."""
_GIT_ENV_OVERRIDES = {
    "LC_ALL": "C",
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ASKPASS": "",
    "SSH_ASKPASS": "",
    "GIT_NO_REPLACE_OBJECTS": "1",
}
"""What every git that Tessera starts finds in its environment. No replace ref is read (ADR-5.2): one that hides a commit
of the Default branch or of a Ledger would have a number given again, or a live Ledger deleted."""
SETTINGS_ENV = "GIT_CONFIG_PARAMETERS"
"""What `git -c` hands the processes it starts, a commit hook among them: git reads it after every file and after
`GIT_CONFIG_COUNT`, and its last value wins."""
_SETTINGS = ("'log.showSignature'='false' 'log.diffMerges'='separate' 'i18n.logOutputEncoding'='UTF-8' "
             "'i18n.commitEncoding'='UTF-8'")
"""The settings that would change what git answers about a tree, each at git's default (ADR-6.2), written after those
`SETTINGS_ENV` holds, which reach git as the user wrote them."""
_PATHSPEC_MODES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
"""What `git --literal-pathspecs` and its like hand a commit hook: each changes which files a pathspec names, so none
reaches a git Tessera starts (ADR-6.2)."""


def _subcommand_at(args: tuple[str, ...]) -> int:
    """The index of the git subcommand in `args`: the first argument that is neither an option nor a `-c` value;
    `len(args)` when none is."""
    skip = False
    for at, arg in enumerate(args):
        if skip:
            skip = False
        elif arg == "-c":
            skip = True
        elif not arg.startswith("-"):
            return at
    return len(args)


def _subcommand(args: tuple[str, ...]) -> str:
    """The git subcommand of an invocation (`_subcommand_at`), else its first argument."""
    at = _subcommand_at(args)
    return args[at] if at < len(args) else args[0] if args else ""


class SpawnRefused(Exception):
    """The OS refused to start git: `error` is its refusal. When it is a limit, a descriptor or a process
    (`E-ENGINE-EXHAUSTED` in full: an
    engine out of descriptors, threads or processes), the engine answers `E-ENGINE-EXHAUSTED`, never `E-GIT`."""

    def __init__(self, error: OSError):
        super().__init__(str(error))
        self.error = error


# -- Which file a program Tessera starts is ----------------------------------------------------------------------
# Always an absolute path, never a name the operating system looks up: such a lookup can reach the current directory,
# which is a clone's root for the engine and for most commands (Windows' `CreateProcess` searches it before PATH; on
# POSIX an empty or relative PATH entry names it).


def absolute_directory(entry: str, windows: bool) -> bool:
    """Whether one PATH entry names a directory independent of the current one: on Windows a drive or UNC root with a
    root path (`C:\\bin`, `\\\\host\\share\\bin`; `C:bin` and `\\bin` depend on the current directory or drive), on
    POSIX a path from `/`. An empty entry is the current directory."""
    if windows:
        drive, rest = ntpath.splitdrive(entry)
        return bool(drive) and rest[:1] in ("\\", "/")
    return posixpath.isabs(entry)


def on_path(name: str, path: str | None) -> str | None:
    """The program `name` in the first absolute directory of `path` (a PATH value) that holds it, as an absolute path;
    None when none does. On Windows the file is `<name>.exe`, never a `.bat` or `.cmd`, which `CreateProcess` would
    hand to `cmd.exe`; on POSIX a regular file this process may execute."""
    windows = os.name == "nt"
    for entry in (path or "").split(os.pathsep):
        if not absolute_directory(entry, windows):
            continue
        candidate = os.path.join(entry, f"{name}.exe" if windows else name)
        if os.path.isfile(candidate) and (windows or os.access(candidate, os.X_OK)):
            return candidate
    return None


def windows_system_program(name: str) -> str:
    """The absolute path of `name` in the Windows system directory (`GetSystemDirectoryW`), which no environment
    variable and no current directory can move."""
    import ctypes  # Windows only: no other process loads it for this

    size = 260
    while True:
        buffer = ctypes.create_unicode_buffer(size)
        written = ctypes.WinDLL("kernel32", use_last_error=True).GetSystemDirectoryW(buffer, size)
        if written == 0:
            raise ctypes.WinError(ctypes.get_last_error())
        if written < size:
            return ntpath.join(buffer.value, name)
        size = written


def _unrunnable(found: str) -> TesseraError:
    return fail("E-GIT", "git", "the git executable cannot be run", "git in an absolute directory of PATH", found,
                "install git and make it available on PATH")


_GIT_PROGRAMS: dict[str, str] = {}
"""The git each PATH value names (`git_program`), found once per process and value."""


def git_program(path: str | None) -> str:
    """The absolute path of the git that `path`, a PATH value, names (`on_path`): looked up once per process
    and value, never in the current directory, which is the clone's root for the engine. None found is `E-GIT`, and
    is looked up again by the next call, so that a git installed under a running engine is found."""
    key = path or ""
    found = _GIT_PROGRAMS.get(key)
    if found is None:
        found = on_path("git", path)
        if found is None:
            raise _unrunnable(f"no git in an absolute directory of the PATH {literal(key)}")
        _GIT_PROGRAMS[key] = found
    return found


# -- Which git a subcommand starts (ADR-29.2.3) ---------------------------------------------------------------------

CLONE_REACH = "clone"
REMOTE_REACH = "remote"
SUBCOMMANDS: dict[str, str] = {
    **dict.fromkeys(("fetch", "push", "ls-remote", "remote"), REMOTE_REACH),
    **dict.fromkeys(("--version", "add", "blame", "cat-file", "check-attr", "check-ignore", "check-ref-format", "config",
                     "diff", "diff-files", "diff-index", "diff-tree", "for-each-ref", "gc", "grep", "hash-object",
                     "init", "log", "ls-files", "ls-tree", "merge-base", "mv", "rev-list", "rev-parse", "rm", "show",
                     "show-ref", "status", "symbolic-ref", "update-ref", "var"), CLONE_REACH),
}
"""Every git subcommand Tessera runs, with its reach (ADR-29.2.3): `remote` for one whose forms contact a remote or run
a credential helper, `clone` for every other. A subcommand not declared here is refused before any process starts."""

MSYSTEM = "MSYSTEM"
"""The variable whose presence stops Git for Windows' own binary from setting up its environment (ADR-29.2.3), removed
from the environment of every git started by that binary."""


# -- Repository operands (ADR-29.2.4) ------------------------------------------------------------------------------

REPOSITORY_SUBCOMMANDS = frozenset({"fetch", "push", "ls-remote"})
"""The subcommands whose repository operand a configured value gives (ADR-29.2.4): each is started with one
`Repository`, after its options and `END_OF_OPTIONS`."""
END_OF_OPTIONS = "--end-of-options"
"""What git reads as the end of a command's options, written immediately before its repository operand (git 2.24 and
later, below the 2.34.1 floor)."""
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_REF_REFUSED = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{")
"""What `git check-ref-format` refuses anywhere in a ref name: a control character, a space, `~^:?*[\\`, `..` and
`@{`."""


class Repository(str):
    """The repository operand of a `fetch`, `push` or `ls-remote` that passed ADR-29.2.4's checks: a remote's name
    (`remote_fault`, and the clone's remotes) or a scope's URL (`scope_url_fault`). The spawn point starts those
    subcommands with one alone (`Git.popen`). It refuses on its own a value that is empty, begins with `-` or holds a
    control character, so a call that builds one unchecked still hands git no option."""

    __slots__ = ()

    def __new__(cls, value: str) -> "Repository":
        if not value or value.startswith("-") or _CONTROL.search(value):
            raise fail("E-ENGINE-INTERNAL", "git", "a repository operand was built from a value no check passed",
                       "a remote's name or a scope's URL that passed ADR-29.2.4's checks", literal(value),
                       "report this defect with the engine log")
        return super().__new__(cls, value)


def remote_fault(name: str) -> bool:
    """Whether a remote's name may not reach git (ADR-29.2.4): it begins with `-`, or `refs/remotes/<name>/HEAD` is no
    ref name `git check-ref-format` accepts: an empty component or one that begins with `.` or ends with `.lock`, a
    control character, a space, one of `~^:?*[\\`, `..` or `@{`. Judged here, with no git started, so that the check
    precedes every git process that takes the name and adds none to a request."""
    if name.startswith("-"):
        return True
    ref = f"refs/remotes/{name}/HEAD"
    return _REF_REFUSED.search(ref) is not None or any(
        not part or part.startswith(".") or part.endswith(".lock") for part in ref.split("/"))


_URL_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")
_URL_TRANSPORT = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*::")
_WINDOWS_ABSOLUTE = re.compile(r"[A-Za-z]:[\\/]|\\\\")


def _absolute(path: str, windows: bool) -> bool:
    return path.startswith("/") or windows and _WINDOWS_ABSOLUTE.match(path) is not None


def _host_fault(host: str) -> bool:
    return not host or host.startswith("-")


def scope_url_fault(url: str, windows: bool = os.name == "nt") -> bool:
    """Whether a scope's URL is none of the forms ADR-33.2.3 admits: `https://` or `ssh://` with a host that does not
    begin with `-`; git's short form `[<user>@]<host>:<path>`, no `/` before its first `:`, so too; an absolute local
    path, `/…`, and where `windows`, `<drive>:\\…`, `<drive>:/…` or `\\\\<server>\\…`; or `file://` followed by an
    absolute path. A value that begins with `-` or holds a control character is none, nor is `<transport>::…`, a remote
    helper the commit would choose."""
    if not url or url.startswith("-") or _CONTROL.search(url) or _URL_TRANSPORT.match(url):
        return True
    scheme = _URL_SCHEME.match(url)
    if scheme is not None:
        name, rest = url[:scheme.end() - 3], url[scheme.end():]
        if name in ("https", "ssh"):
            return _host_fault(rest.split("/", 1)[0].rpartition("@")[2])
        return name != "file" or not _absolute(rest, windows)
    if _absolute(url, windows):
        return False
    colon, slash = url.find(":"), url.find("/")
    if colon <= 0 or 0 <= slash < colon or colon == len(url) - 1:
        return True
    return _host_fault(url[:colon].rpartition("@")[2])


def scope_repository(url: str) -> Repository:
    """A scope's URL as the repository operand of its fetch: refused `E-ENGINE-INTERNAL` when it is none of ADR-33.2.3's
    forms, which the configuration's validation refuses first, at its key (`tessera-git-url`)."""
    if scope_url_fault(url):
        raise fail("E-ENGINE-INTERNAL", "git fetch", "a scope's URL reached its fetch unchecked",
                   "an https or ssh URL, or an absolute local path", literal(url), "report this defect with the engine log")
    return Repository(url)


_CREDENTIALS = re.compile(r"(?<=://)[^/@\s'\"]+@")


def stripped(line: str) -> str:
    """`line` with the user and the password of every URL in it removed (ADR-33.2.3, ADR-33.2.8, ADR-2.2): nothing
    Tessera prints holds a credential the configuration or git wrote."""
    return _CREDENTIALS.sub("", line)


def operands_marked(args: tuple[str, ...]) -> tuple[str, ...]:
    """`args` with `END_OF_OPTIONS` immediately before the repository operand of a `fetch`, `push` or `ls-remote`
    (ADR-29.2.4), every other invocation as given. One `Repository` after the subcommand, every argument between them
    an option, or `E-ENGINE-INTERNAL` and no process: a call site that misses the check fails in the tests."""
    at = _subcommand_at(args)
    if at == len(args) or args[at] not in REPOSITORY_SUBCOMMANDS:
        return args
    rest = args[at + 1:]
    checked = [index for index, arg in enumerate(rest) if isinstance(arg, Repository)]
    if len(checked) != 1 or not all(arg.startswith("-") for arg in rest[:checked[0]]):
        raise fail("E-ENGINE-INTERNAL", f"git {args[at]}", f"a git {args[at]} was started without one checked repository "
                   "operand after its options", "one Repository after the subcommand's options",
                   f"{len(checked)} checked operands among {len(rest)} arguments", "report this defect with the engine log")
    operand = at + 1 + checked[0]
    return (*args[:operand], END_OF_OPTIONS, *args[operand:])


def reach(args: tuple[str, ...]) -> str:
    """The reach `SUBCOMMANDS` declares for the subcommand of `args`; an undeclared one is `E-ENGINE-INTERNAL`."""
    subcommand = _subcommand(args)
    found = SUBCOMMANDS.get(subcommand)
    if found is None:
        raise fail("E-ENGINE-INTERNAL", f"git {subcommand}", "a git subcommand was run that declares no reach",
                   "a subcommand of gitio.SUBCOMMANDS", literal(subcommand), "report this defect with the engine log")
    return found


@dataclass(frozen=True)
class Installation:
    """What `real_binary` asks of the file system and of git, so that a fabricated installation answers it on every
    platform: whether a path is a file, whether two paths are one file, and what a git answers to `--exec-path` (its
    standard output's bytes; None when it does not exit 0)."""

    is_file: Callable[[str], bool]
    same_file: Callable[[str, str], bool]
    exec_path: Callable[[str], bytes | None]


def real_binary(launcher: str, installation: Installation) -> str:
    """The git the engine starts for a `clone` subcommand on Windows, when `launcher` is L, the git PATH names
    (ADR-29.2.3): with E what L answers to `--exec-path`, R is `E\\..\\..\\bin\\git.exe` when E is an absolute path with a
    drive or a UNC root, R is a file and not L, L is the same file as `<root>\\cmd\\git.exe` or `<root>\\bin\\git.exe`,
    `<root>` being `E\\..\\..\\..`, and R answers E byte for byte; L otherwise. Paths are read as Windows paths."""
    answer = installation.exec_path(launcher)
    exec_path = (answer or b"").decode("utf-8", "surrogateescape").rstrip("\r\n")
    if not absolute_directory(exec_path, True):
        return launcher
    candidate = ntpath.normpath(ntpath.join(exec_path, "..", "..", "bin", "git.exe"))
    if not installation.is_file(candidate) or installation.same_file(candidate, launcher):
        return launcher
    root = ntpath.normpath(ntpath.join(exec_path, "..", "..", ".."))
    launchers = (ntpath.join(root, "cmd", "git.exe"), ntpath.join(root, "bin", "git.exe"))
    if not any(installation.is_file(known) and installation.same_file(known, launcher) for known in launchers):
        return launcher
    return candidate if installation.exec_path(candidate) == answer else launcher


def without_msystem(env: dict[str, str]) -> dict[str, str]:
    """`env` less `MSYSTEM`, whatever the case of its name: Windows' variable names are."""
    return {name: value for name, value in env.items() if name.upper() != MSYSTEM}


_REAL_BINARIES: dict[str, str] = {}
"""What `real_binary` answered for each launcher, in the engine on Windows: asked once per launcher, forgotten with the
launcher when either no longer starts."""
_RESOLVING = threading.Lock()
_REPORT: list[Callable[[str], None]] = []
"""The engine's log, once `look_behind_launcher` named it: only the engine looks behind a launcher (ADR-29.2.3), and
only the engine names a remote it skips (`_skipped_remote`)."""
_SKIPPED: set[str] = set()
_SKIPPING = threading.Lock()


def _skipped_remote(name: str) -> None:
    """Name `name`, a remote the clone lists whose name fails the check, in the engine's log, once per engine
    (ADR-29.2.4)."""
    with _SKIPPING:
        if name in _SKIPPED:
            return
        _SKIPPED.add(name)
    if _REPORT:
        _REPORT[0](f"skipped the remote {literal(name)}: its name begins with - or is no valid ref component, so "
                   "Tessera reads this clone as if it did not have it (ADR-29.2.4)")


def look_behind_launcher(report: Callable[[str], None]) -> None:
    """Make this process, the engine, start Git for Windows' own binary for a `clone` subcommand (`started_by`), naming
    the launcher and the binary to `report`, its log, when it resolves them."""
    _REPORT[:] = [report]


def _exec_path(launcher: str, env: dict[str, str]) -> Callable[[str], bytes | None]:
    """What a git answers to `--exec-path`, started in `env`, less `MSYSTEM` for any git but `launcher`, as each would
    be started for a request: a candidate that does not start answers nothing; a launcher that does not start is the
    caller's failure to start git."""

    def asked(program: str) -> bytes | None:
        try:
            done = subprocess.run([program, "--exec-path"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, env=env if program == launcher else without_msystem(env))
        except OSError:
            if program == launcher:
                raise
            return None
        return done.stdout if done.returncode == 0 else None

    return asked


def _same_file(first: str, second: str) -> bool:
    return os.path.samefile(first, second)


def started_by(path: str | None, args: tuple[str, ...], env: dict[str, str]) -> tuple[str, dict[str, str]]:
    """The file git is started by for `args` in a view whose environment is `env` and its PATH `path`, and the
    environment it is started in (ADR-29.2.3). Its subcommand's reach is asked first, on every platform, so an undeclared
    one is refused before any process starts. In the engine on Windows a `clone` subcommand starts the real binary
    behind Git for Windows' launcher (`real_binary`), `MSYSTEM` removed; every other git starts by the file PATH names."""
    scope = reach(args)
    launcher = git_program(path)
    if not _REPORT or os.name != "nt" or scope == REMOTE_REACH:
        return launcher, env
    with _RESOLVING:
        real = _REAL_BINARIES.get(launcher)
        if real is None:
            try:
                real = real_binary(launcher, Installation(os.path.isfile, _same_file, _exec_path(launcher, env)))
            except FileNotFoundError as exc:
                forget_git(path, launcher)
                raise _unrunnable(f"{launcher}: {exc}") from exc
            except OSError as exc:
                raise SpawnRefused(exc) from exc
            _REAL_BINARIES[launcher] = real
            _REPORT[0](f"git is {launcher} for a remote subcommand and {real} for a clone subcommand")
    return (launcher, env) if real == launcher else (real, without_msystem(env))


def forget_git(path: str | None, launcher: str | None) -> None:
    """Forget the git `path` names and the binary behind `launcher`: one of them no longer starts, and the next git
    call looks both up again."""
    _GIT_PROGRAMS.pop(path or "", None)
    if launcher is not None:
        _REAL_BINARIES.pop(launcher, None)


WATCH_SECONDS = 0.1
"""How often `Git.run_watched` asks its watch whether to end git."""


def _end_tree(proc: subprocess.Popen) -> None:
    """End `proc` and every process it started (`Git.run_within`), then reap it: on POSIX its session, which it leads;
    on Windows its Job object (`_JOBS`), whose every process `TerminateJobObject` ends from this process, starting no
    program (`taskkill.exe`, started before, took up to 2.4 s on a loaded runner, where AC-307 gives a reader's request
    3 s from its input closed; hosted windows-2025, 2026-12-18). A session whose every process has exited is ended
    already, and `killpg` refuses it as each system does: `ESRCH` once its leader is reaped; before that, Linux signals
    the unreaped leader and succeeds, where macOS passes over an exited process and, having signalled none, answers
    `EPERM` (XNU's `killpg1`; a reader whose git died, hosted macOS 26 runner, 2026-12-06). The reap after it ends
    either; a job's processes all exited, `TerminateJobObject` succeeds."""
    if os.name != "nt":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()
        return
    import ctypes  # Windows only, as in `windows_system_program`

    kernel32 = _windows_api().kernel32
    job = _JOBS.pop(proc)
    ended = kernel32.TerminateJobObject(job, 1)
    refusal = ctypes.get_last_error()
    kernel32.CloseHandle(job)
    proc.wait()
    if not ended:
        raise ctypes.WinError(refusal)


def _session_left(proc: subprocess.Popen) -> None:
    """`proc`, started in a session of its own and exited by itself, no longer tracked: on Windows its Job object's
    handle closed, which ends any process of the job still running (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`); nothing on
    POSIX, whose session ends with its last process."""
    if os.name == "nt":
        _windows_api().kernel32.CloseHandle(_JOBS.pop(proc))


_JOBS: dict[subprocess.Popen, int] = {}
"""On Windows, the handle of the Job object of each process started in a session of its own (`_joined`) and not yet
ended (`_end_tree`) nor left (`_session_left`)."""
CREATE_SUSPENDED = 0x00000004
"""`CreateProcess`'s flag that starts a process with its first thread suspended, so it runs nothing before `_joined`
puts it in its Job object; `subprocess` does not name it."""
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
"""The limit that ends every process of a Job object once its last handle is closed: the engine's own end, however it
comes, ends every git it started on Windows."""


@cache
def _windows_api() -> Any:
    """kernel32 and ntdll, each function `_joined` and `_end_tree` call declared once per process, with the extended
    limit structure of a Job object (`JOBOBJECT_EXTENDED_LIMIT_INFORMATION`)."""
    import ctypes  # Windows only, as in `windows_system_program`
    from ctypes import wintypes
    from types import SimpleNamespace

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class Limits(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.TerminateJobObject.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    ntdll.NtResumeProcess.restype = ctypes.c_long
    ntdll.RtlNtStatusToDosError.argtypes = [ctypes.c_long]
    ntdll.RtlNtStatusToDosError.restype = wintypes.ULONG
    return SimpleNamespace(kernel32=kernel32, ntdll=ntdll, Limits=Limits)


def _joined(proc: subprocess.Popen) -> None:
    """On Windows, `proc`, started suspended (`_session`), put in a Job object of its own, then resumed: every process
    it starts is in the job from its first instruction, a nested job when the engine runs in one already (Windows 8
    and later), and `_end_tree` ends the job, never a process found by its number, which the system can give again to
    a process outside the tree. `proc` is opened by its number, which names it alone while Popen holds its handle; Popen
    has closed the handle of its first thread, so the process is resumed whole (`NtResumeProcess`). A refusal ends
    `proc`, and is raised. Nothing on POSIX."""
    if os.name != "nt":
        return
    import ctypes  # Windows only, as in `windows_system_program`

    api = _windows_api()
    kernel32 = api.kernel32
    set_quota_terminate_resume = 0x0100 | 0x0001 | 0x0800
    extended_limits = 9
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        proc.kill()
        _reaped(proc)
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        limits = api.Limits()
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel32.SetInformationJobObject(job, extended_limits, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        handle = kernel32.OpenProcess(set_quota_terminate_resume, False, proc.pid)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not kernel32.AssignProcessToJobObject(job, handle):
                raise ctypes.WinError(ctypes.get_last_error())
            status = api.ntdll.NtResumeProcess(handle)
            if status != 0:
                raise ctypes.WinError(api.ntdll.RtlNtStatusToDosError(status))
        finally:
            kernel32.CloseHandle(handle)
    except BaseException:
        kernel32.CloseHandle(job)
        proc.kill()
        _reaped(proc)
        raise
    _JOBS[proc] = job


def _reaped(proc: subprocess.Popen) -> None:
    """`proc`, ended, with its pipes closed and its exit awaited."""
    for pipe in (proc.stdin, proc.stdout, proc.stderr):
        if pipe is not None:
            try:
                pipe.close()
            except OSError:
                pass
    proc.wait()


def named_lines(data: bytes) -> list[str]:
    """The lines of `data`, which name refs, remotes or paths, parted at a line feed alone: such a name may hold any
    other character that parts lines, and bytes that are no UTF-8, which stand as surrogates."""
    return data.decode("utf-8", "surrogateescape").removesuffix("\n").split("\n") if data else []


@dataclass(frozen=True)
class Completed:
    returncode: int
    stdout: bytes
    stderr: bytes

    @property
    def text(self) -> str:
        return self.stdout.decode("utf-8")

    @property
    def lines(self) -> list[str]:
        return named_lines(self.stdout)


NO_OUTPUT = "no output from git"
SQUASHED = b"Squashed commit of the following:"
"""The first line `git merge --squash` writes in `SQUASH_MSG`; `git rebase -i` leaves another text under that name."""
HEADS_ASKED = 200
"""The most commits one `git merge-base --independent` is given (`Git.heads`)."""


@dataclass(frozen=True)
class PushRefusal:
    """A refused push to `refs/tessera/*`, or its local-mode `git update-ref`, read: `words` git's words as quoted,
    `code` chosen from them, `next` what to do about it."""

    code: str
    words: str
    next: str

    @property
    def permanent(self) -> bool:
        """Whether the words name a refusal that no second push can pass, a ruleset's or an archived repository's
        (ADR-2.2, *Each Ledger is judged alone*). No other refusal is told from its words: one they do not name costs
        one more push, never a wrong verdict."""
        return self.code in PERMANENT_REFUSALS


PERMANENT_REFUSALS = frozenset({"E-ALLOC-REMOTE-RULESET", "E-ALLOC-REMOTE-ARCHIVED"})
"""The codes `push_refusal` gives a refusal that holds however often the write is pushed (`PushRefusal.permanent`)."""


def _lines(data: bytes) -> list[str]:
    """git's lines: a line ends at a line feed or a carriage return."""
    return data.decode("utf-8", "replace").replace("\r", "\n").split("\n")


def _of_ref(line: str, ref: str | None) -> bool:
    """Whether the porcelain line `line`, `<flag>\t<from>:<to>\t<summary>`, reports `ref`; every line for no `ref`."""
    fields = line.split("\t")
    return ref is None or (len(fields) > 1 and fields[1].endswith(f":{ref}"))


def push_refusal(result: Completed, remote: str | None, ref: str | None = None) -> PushRefusal:
    """The quote and the code of a refused push to `remote` (None: local mode): every line of git's standard error,
    then every line of its standard output whose flag is `!`, each stripped, a blank line and a bare `remote:` left
    out, joined by ` | ` after `git said: `, else `no output from git`. With `ref`, one ref of a push of several
    (ADR-2.2, *One push for several ledgers*), only the `!` line whose destination is `ref` is quoted. The rest of the
    standard output, the per-ref report, is never quoted: on GitHub it can name a ref that did not land (measured
    2026-10-26: a losing atomic push's report listed its rolled-back ref as updated)."""
    said = [line.strip() for line in _lines(result.stderr)]
    said += [line.strip() for line in _lines(result.stdout) if line.startswith("!") and _of_ref(line, ref)]
    said = [line for line in said if line and line != "remote:"]
    words = f"git said: {' | '.join(said)}" if said else NO_OUTPUT
    if remote is None:
        return PushRefusal("E-GIT", words, "check the repository's ref locks and permissions")
    if "GH013" in words:
        return PushRefusal("E-ALLOC-REMOTE-RULESET", words, "ask a repository admin to let refs/tessera/* pushes pass")
    if "archived" in words and "read-only" in words:
        return PushRefusal("E-ALLOC-REMOTE-ARCHIVED", words, "unarchive the repository")
    return PushRefusal("E-ALLOC-REMOTE", words, f"check that the remote {remote} accepts refs/tessera/*")


class Git:
    """A git repository, driven through the git executable. The index git reads is the clone's own unless
    `index_file` names another (`GIT_INDEX_FILE`, which a pre-commit hook sets for the tree the commit will
    record); a `GIT_INDEX_FILE` inherited from the environment is never used, because the engine outlives the
    hook that may have started it."""

    def __init__(self, worktree: Path, options: tuple[str, ...] = (), index_file: str | None = None,
                 extra_env: dict[str, str] | None = None, git_dir: Path | None = None):
        self.worktree = worktree
        self.options = options
        self.index_file = index_file
        self.extra_env = dict(extra_env or {})
        env = dict(os.environ)
        for name in (INDEX_FILE_ENV, *_PATHSPEC_MODES):
            env.pop(name, None)
        env.update(_GIT_ENV_OVERRIDES)
        env[SETTINGS_ENV] = f"{env.get(SETTINGS_ENV, '')} {_SETTINGS}".lstrip()
        if index_file is not None:
            env[INDEX_FILE_ENV] = index_file
        env.update(self.extra_env)
        self._env = env
        self.reader_key = (str(worktree), options,
                           tuple(sorted(item for item in env.items() if item[0] != INDEX_FILE_ENV)))
        """What identifies this view's object reader within a request (ADR-29.2.1): its options and environment, its
        index file excepted, since it reads no index path."""
        self._object_format: str | None = None
        self._git_dir = git_dir
        self._objects_dir: Path | None = None

    def history(self) -> "Git":
        """The same repository with `--no-replace-objects` on every invocation: the view the identity of
        cited sections reads, so files, attributions and meanings are judged on one
        history whatever replace refs the clone holds."""
        return self._as((*self.options, "--no-replace-objects"), self.index_file, self.extra_env)

    def noninteractive(self) -> "Git":
        """The same repository with no credential dialog either (ADR-22.2.5): Git Credential Manager non-interactive
        (`GCM_INTERACTIVE`), beside the terminal prompt and the askpass programs every invocation turns off
        (`_GIT_ENV_OVERRIDES`). A credential a configured helper gives silently is used; one that needs the user fails
        the git that asked for it."""
        return self._as(self.options, self.index_file, {**self.extra_env, NONINTERACTIVE_ENV: "never"})

    def with_index(self, index_file: str | None) -> "Git":
        """The same repository reading the index at `index_file` (None: the clone's own)."""
        return self._as(self.options, index_file, self.extra_env)

    def _as(self, options: tuple[str, ...], index_file: str | None, extra_env: dict[str, str]) -> "Git":
        """The same worktree read in another way: its git directory, once known, is asked no second time."""
        other = Git(self.worktree, options, index_file, extra_env)
        other._git_dir = self._git_dir
        return other

    def run(self, *args: str, input_bytes: bytes | None = None) -> Completed:
        """Run git; with no `input_bytes` its standard input is the null device, never the caller's: on Windows a door
        whose reader thread waits on its standard input pipe would hold a git that inherited the pipe at its start. In a
        request that remembers them (`remember_histories`), a question on commits named by their ids is asked once."""
        memory = _memory() if input_bytes is None else None
        if memory is None or memory.histories is None or not _of_commits_alone(args):
            return self._run(args, input_bytes)
        key = (self.reader_key, args)
        found = memory.histories.get(key)
        if found is None:
            found = self._run(args, None)
            if found.returncode == 0 or found.returncode == 1 and args[0] == "merge-base":
                memory.histories[key] = found
        return found

    def _run(self, args: tuple[str, ...], input_bytes: bytes | None) -> Completed:
        proc = self._spawn(args, subprocess.DEVNULL if input_bytes is None else subprocess.PIPE)
        with proc:
            try:
                stdout, stderr = proc.communicate(input_bytes)
            except BaseException:
                proc.kill()
                raise
        return Completed(proc.returncode, stdout, stderr)

    def run_within(self, seconds: float, *args: str) -> Completed | None:
        """Run git under a deadline: its answer, or None when it has not exited `seconds` after its start, every process
        it started then ended (`_end_tree`). Its output goes to files, never pipes, so a process git started that
        outlived its end would hold nothing this call waits on. git runs in a session of its own (`_session`)."""
        import tempfile  # the engine's alone: a CLI process, which never calls this, does not load it

        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = self.popen(args, subprocess.DEVNULL, out, err, True)
            try:
                proc.wait(seconds)
            except subprocess.TimeoutExpired:
                _end_tree(proc)
                return None
            except BaseException:
                _end_tree(proc)
                raise
            _session_left(proc)
            out.seek(0)
            err.seek(0)
            return Completed(proc.returncode, out.read(), err.read())

    def run_watched(self, watch: Callable[[], str | None], *args: str) -> tuple[Completed | None, str | None]:
        """Run git, asking `watch` every `WATCH_SECONDS` while it runs: its answer and None; or, once `watch` gives a
        reason, None and that reason, git and every process it started then ended (`_end_tree`). Its output goes to
        files, as `run_within`'s."""
        import tempfile  # the engine's alone, as `run_within`'s

        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = self.popen(args, subprocess.DEVNULL, out, err, True)
            try:
                while True:
                    try:
                        proc.wait(WATCH_SECONDS)
                        break
                    except subprocess.TimeoutExpired:
                        reason = watch()
                        if reason is not None:
                            _end_tree(proc)
                            return None, reason
            except BaseException:
                _end_tree(proc)
                raise
            _session_left(proc)
            out.seek(0)
            err.seek(0)
            return Completed(proc.returncode, out.read(), err.read()), None

    def start(self, *args: str, piped_input: bool = False) -> subprocess.Popen:
        """Start git and return without waiting for it, so that the processes a caller starts one after another run
        at once; `finish` reads each. Its standard input is a pipe `finish` writes when `piped_input`, else the null
        device, as `run`'s. Used as a context manager, an unfinished process has its pipes closed and is waited."""
        return self._spawn(args, subprocess.PIPE if piped_input else subprocess.DEVNULL)

    def _spawn(self, args: tuple[str, ...], stdin: int) -> subprocess.Popen:
        return self.popen(args, stdin, subprocess.PIPE, subprocess.PIPE, False)

    def popen(self, args: tuple[str, ...], stdin, stdout, stderr, session: bool) -> subprocess.Popen:
        """git started with `args` in this view (`-C`, the view's options and environment), by the file `started_by`
        names, its streams as given, in a session of its own when `session` (`_session`, `_joined`); a `fetch`, `push` or `ls-remote` with its repository operand
        checked and marked (`operands_marked`), or refused before any process starts. A git that cannot be found or no longer starts is `E-GIT`
        naming its file, the files found forgotten (`forget_git`); any other refusal of its start is `SpawnRefused`, which
        the engine answers as a limit when it is one."""
        args = operands_marked(args)
        path = self._env.get("PATH")
        program, env = started_by(path, args, self._env)
        try:
            proc = subprocess.Popen([program, "-C", str(self.worktree), *self.options, *args], stdin=stdin,
                                    stdout=stdout, stderr=stderr, env=env, **(_session() if session else {}))
        except FileNotFoundError as exc:
            forget_git(path, _GIT_PROGRAMS.get(path or ""))
            raise _unrunnable(f"{program}: {exc}") from exc
        except OSError as exc:
            raise SpawnRefused(exc) from exc
        if session:
            try:
                _joined(proc)
            except OSError as exc:
                raise SpawnRefused(exc) from exc
        return proc

    @staticmethod
    def finish(proc: subprocess.Popen, input_bytes: bytes | None = None) -> Completed:
        """Wait for a process `start` started, writing `input_bytes` to its standard input first when it is a pipe."""
        stdout, stderr = proc.communicate(input_bytes)
        return Completed(proc.returncode, stdout, stderr)

    def check(self, *args: str, input_bytes: bytes | None = None) -> Completed:
        result = self.run(*args, input_bytes=input_bytes)
        if result.returncode != 0:
            raise fail(
                "E-GIT", f"git {_subcommand(args)}", "a git command failed",
                "exit status 0",
                f"exit status {result.returncode}: {result.stderr.decode('utf-8', 'replace').strip()}",
                "run the command by hand in this clone to see why git refuses it",
            )
        return result

    # -- repository facts -------------------------------------------------

    def git_dir(self) -> Path:
        """The clone's git directory, asked of git once per `Git`: the directory of a worktree's repository does not
        move under it, so a caller that asks per finding (`tracked_names`) starts no process per finding."""
        found = self._git_dir
        if found is None:
            found = Path(self.check("rev-parse", "--absolute-git-dir").text.strip())
            if not failed():
                self._git_dir = found
        return found

    def remotes(self) -> list[Repository]:
        """The clone's remotes, sorted, each a `Repository`: asked of git once per request (`Scope.remembered`), every
        configuration a request validates reading the same, and once per call outside a request. A remote whose name
        fails the check (`remote_fault`) is read as if the clone did not have it, and named once in the engine's log
        (ADR-29.2.4)."""
        scope = _SCOPE.get()
        if scope is None:
            return self._remotes()
        return list(scope.remembered((self.reader_key, "remotes"), self._remotes))

    def first_parent_changes(self, commit: str, path: str) -> list[str]:
        """The commits of `commit`'s first-parent history that change `path`, newest first (`git log --first-parent
        --format=%H <commit> -- <path>`). Named by a full object id (`_FULL_ID`), `commit`'s answer depends only on the
        objects and this view's options, so a request asks git once (`Scope.remembered`): every Registry judged at one
        commit reads the history of its configuration, once per judgement. A ref name is asked each time."""
        def logged() -> list[str]:
            return self.check("log", "--first-parent", "--format=%H", commit, "--", path).text.split()

        scope = _SCOPE.get()
        if scope is None or not _FULL_ID.fullmatch(commit):
            return logged()
        return list(scope.remembered((self.reader_key, "first-parent-changes", commit, path), logged))

    def git_path(self, name: str) -> Path:
        """The path of `$GIT_DIR/<name>` as git resolves it (`git rev-parse --git-path`: a linked worktree's own file
        or the common directory's), absolute. Where a file lives never changes while a request runs, so a request asks
        git once per name (`Scope.remembered`); asked each time outside one."""
        def resolved() -> Path:
            path = Path(self.check("rev-parse", "--git-path", name).text.strip())
            return path if path.is_absolute() else Path(self.worktree) / path

        scope = _SCOPE.get()
        return resolved() if scope is None else scope.remembered((self.reader_key, "git-path", name), resolved)

    def is_shallow(self) -> bool:
        """Whether the clone is shallow (`git rev-parse --is-shallow-repository`), asked once per request
        (`Scope.remembered`): no request deepens or shallows the clone; asked each time outside one."""
        def asked() -> bool:
            return self.check("rev-parse", "--is-shallow-repository").text.strip() == "true"

        scope = _SCOPE.get()
        return asked() if scope is None else scope.remembered((self.reader_key, "shallow"), asked)

    def _remotes(self) -> list[Repository]:
        named = []
        for line in self.check("remote").lines:
            if line and remote_fault(line):
                _skipped_remote(line)
            elif line:
                named.append(Repository(line))
        return sorted(named)

    def object_format(self) -> str:
        found = self._object_format
        if found is None:
            result = self.run("rev-parse", "--show-object-format")
            found = result.text.strip() if result.returncode == 0 else "sha1"
            if not failed():
                self._object_format = found
        return found

    def zero_oid(self) -> str:
        return "0" * (64 if self.object_format() == "sha256" else 40)

    def resolve(self, ref: str) -> str | None:
        """The commit `ref` names, None when it names none: an object name (`OBJECT_NAME`) is asked of the request's
        object reader, a name (a ref, `HEAD`, an abbreviated id) of `git rev-parse` (ADR-29.4.3); a full ref name the
        running plan reads from the remote (`overlaid`) is answered from what the plan read."""
        read = _OVERLAY.get()
        if read is not None and ref in read:
            return None if read[ref] is None else self.resolve(read[ref])
        question = f"{ref}^{{commit}}"
        if OBJECT_NAME.match(question):
            found = self.objects([question])[0]
            return found[0] if found is not None else None
        result = self.run("rev-parse", "--verify", "--quiet", question)
        return result.text.strip() if result.returncode == 0 else None

    def refs(self, prefix: str, *more: str) -> dict[str, str]:
        """Every ref under `prefix` and each of `more`, by full name, in one `git for-each-ref`; within a plan that
        reads the remote (`overlaid`), each ref it read in place of the clone's."""
        out = self.check("for-each-ref", "--format=%(refname) %(objectname)", prefix, *more).lines
        pairs = (line.split(" ", 1) for line in out if line)
        found = {name: oid for name, oid in pairs}
        read = _OVERLAY.get()
        if read is None:
            return found
        for name, oid in read.items():
            if any(name == asked or name.startswith(asked if asked.endswith("/") else f"{asked}/")
                   for asked in (prefix, *more)):
                if oid is None:
                    found.pop(name, None)
                else:
                    found[name] = oid
        return dict(sorted(found.items()))

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        result = self.run("merge-base", "--is-ancestor", ancestor, descendant)
        if result.returncode in (0, 1):
            return result.returncode == 0
        raise fail(
            "E-GIT", "git merge-base", "an ancestry check failed", "exit status 0 or 1",
            f"exit status {result.returncode}: {result.stderr.decode('utf-8', 'replace').strip()}",
            "check that both commits exist in this clone",
        )

    def heads(self, commits: list[str]) -> list[str]:
        """The commits of `commits` no other of them reaches (`git merge-base --independent`), asked `HEADS_ASKED` at a
        time, so that no number of commits makes a command line the system refuses."""
        found = list(dict.fromkeys(commits))[:1]
        rest = list(dict.fromkeys(commits))[1:]
        for at in range(0, len(rest), HEADS_ASKED):
            found = self.check("merge-base", "--independent", *found, *rest[at:at + HEADS_ASKED]).lines
        return found

    def shares_history(self, one: str, other: str) -> bool:
        return self.run("merge-base", one, other).returncode == 0

    def has_parent(self, commit: str) -> bool:
        return self.resolve(f"{commit}^") is not None

    def valid_branch_name(self, name: str) -> bool:
        return self.run("check-ref-format", f"refs/heads/{name}").returncode == 0

    # -- object reads -------------------------------------------------------

    def objects(self, questions: list[str]) -> list[Found | None]:
        """Each question's object (`Found`), in the order asked, None where git answers it `missing` or `ambiguous`
        (ADR-29.2.1). Every question is an object name (`OBJECT_NAME`), any other refused as a defect before a byte is
        written. Within a request they are asked of its reader of this view (`serve`); outside one, of a reader of
        their own, ended before this returns. A question one line cannot carry is asked outside the batch."""
        refused = [question for question in questions if not OBJECT_NAME.match(question)]
        if refused:
            raise _refused_question(refused[0])
        scope = _SCOPE.get()
        if scope is None:
            return serve(lambda: self.objects(questions))
        batched = [question for question in questions if _batchable(question)]
        found = iter(scope.reader(self).ask(batched) if batched else [])
        return [next(found) if _batchable(question) else self._unbatched(question) for question in questions]

    def _unbatched(self, question: str) -> Found | None:
        """A question one line of `--batch` cannot carry (ADR-29.2.1): its type by `git cat-file -t`, then its bytes by
        `git cat-file <type>`, the question on the command line; its id computed from them."""
        typed = self.run("cat-file", "-t", question)
        if typed.returncode != 0:
            return None
        kind = typed.text.strip()
        data = self.check("cat-file", kind, question).stdout
        algorithm = _ID_LENGTHS[len(question) - len(question.lstrip("0123456789abcdef"))]
        return algorithm(kind.encode("ascii") + b" %d\0" % len(data) + data).hexdigest(), kind, data

    def read_objects(self, specs: list[str]) -> dict[str, tuple[str, bytes] | None]:
        """Blobs by object name: (oid, bytes), or None when absent or not a blob."""
        return {spec: ((found[0], found[2]) if found is not None and found[1] == "blob" else None)
                for spec, found in zip(specs, self.objects(specs))}

    def object_ids(self, specs: list[str]) -> dict[str, tuple[str, str] | None]:
        """Objects by object name, their bytes dropped: (oid, kind), or None when absent."""
        return {spec: ((found[0], found[1]) if found is not None else None)
                for spec, found in zip(specs, self.objects(specs))}

    def has_commit(self, oid: str) -> bool:
        return self.objects([f"{oid}^{{commit}}"])[0] is not None

    def read_paths(self, specs: list[str]) -> dict[str, bytes | None]:
        return {spec: (found[1] if found else None) for spec, found in self.read_objects(specs).items()}

    def committed_bytes(self, disk: dict[str, bytes], buffers: dict[str, bytes]) -> dict[str, tuple[str, bytes]]:
        """The blob git would commit for each working-tree file of `disk` (path -> the bytes the caller read from the
        disk) and each editor buffer of `buffers` (path -> bytes): (blob id, bytes), the path's clean filter, `text`,
        `eol` and `core.autocrlf` applied by git itself (ADR-6.2), `core.safecrlf=false` pinned.

        A read writes no object: git names each blob with `hash-object` without `-w` (`hashed`: by its path in one
        batch, or from the bytes read), and a buffer's from its bytes; and where that id is the id of the bytes read
        (the disk's, the buffer's), git's conversion left them as they are and they are the blob. A blob git converted
        is read from the repository's store when it holds it. Only a converted blob the store does not hold is computed
        by `hash-object -w` (`hashed` again) into a scratch object directory whose alternate is the repository's
        store, read back by a `cat-file --batch` of its own, ended before the scratch directory is deleted with it before
        this returns (ADR-29.2.1): the repository's own store never gains an object."""
        if not disk and not buffers:
            return {}
        plain = Git(self.worktree, (*self.options, "-c", "core.safecrlf=false"), self.index_file, self.extra_env)
        oids = plain.hashed(list(disk), disk.__getitem__)
        buffered = {path: plain.check("hash-object", "--stdin", f"--path={path}", input_bytes=data).text.strip()
                    for path, data in buffers.items()}
        out: dict[str, tuple[str, bytes]] = {}
        converted: dict[str, str] = {}
        for path, oid, data in [*((path, oid, disk[path]) for path, oid in oids.items()),
                                *((path, oid, buffers[path]) for path, oid in buffered.items())]:
            if self.object_oid("blob", data) == oid:
                out[path] = (oid, data)
            else:
                converted[path] = oid
        stored = self.read_objects(sorted(set(converted.values()))) if converted else {}
        for path, oid in converted.items():
            if stored.get(oid) is not None:
                out[path] = (oid, stored[oid][1])
        unstored = [path for path in converted if path not in out]
        if unstored:
            out.update(self._scratch_bytes({path: disk[path] for path in unstored if path in oids},
                                           {path: buffers[path] for path in unstored if path in buffered}))
        return out

    def hashed(self, paths: list[str], read: Callable[[str], bytes], write: tuple[str, ...] = ()) -> dict[str, str]:
        """The blob id `hash-object` (with `write`, `("-w",)` or nothing) gives each working-tree file of `paths`: by its
        path in one `--stdin-paths` batch, or from its bytes, `read(path)`, by `--stdin --path=<path>`, for a path one
        line of that batch cannot carry (`_path_line`), and for every path when git cannot open one of them
        (`docs/nul.md` on Windows, whose git takes it for the device NUL; a file gone since its read)."""
        oids: dict[str, str] = {}
        listed = [path for path in paths if _path_line(path)]
        if listed:
            names = "".join(f"{path}\n" for path in listed).encode("utf-8", "surrogateescape")
            batch = self.run("hash-object", *write, "--stdin-paths", input_bytes=names)
            if batch.returncode == 0:
                oids.update(zip(listed, batch.text.split()))
        for path in paths:
            if path not in oids:
                oids[path] = self.check("hash-object", *write, "--stdin", f"--path={path}",
                                        input_bytes=read(path)).text.strip()
        return oids

    def _scratch_bytes(self, disk: dict[str, bytes], buffers: dict[str, bytes]) -> dict[str, tuple[str, bytes]]:
        """`committed_bytes` of blobs the repository does not hold, computed by `hash-object -w` in a scratch object
        directory, read back by a reader of its own (`serve`), ended before the directory is deleted."""
        alternates = os.pathsep.join(item for item in (str(self.objects_dir()), self._env.get(ALTERNATES_ENV, ""))
                                     if item)
        with scratch_directory() as scratch:
            view = Git(self.worktree, (*self.options, "-c", "core.safecrlf=false"), self.index_file,
                       {**self.extra_env, OBJECT_DIRECTORY_ENV: scratch, ALTERNATES_ENV: alternates})
            oids = view.hashed(list(disk), disk.__getitem__, ("-w",))
            buffered = {path: view.check("hash-object", "-w", "--stdin", f"--path={path}", input_bytes=data).text.strip()
                        for path, data in buffers.items()}
            found = serve(lambda: view.read_objects(sorted({*oids.values(), *buffered.values()})))
        out = {path: (oid, found[oid][1]) for path, oid in oids.items()}
        out.update({path: (oid, found[oid][1]) for path, oid in buffered.items()})
        return out

    # -- object writes ------------------------------------------------------

    def object_oid(self, kind: str, data: bytes) -> str:
        """The oid git gives this object, computed without a subprocess."""
        algorithm = hashlib.sha256 if self.object_format() == "sha256" else hashlib.sha1
        return algorithm(kind.encode("ascii") + b" %d\0" % len(data) + data).hexdigest()

    def objects_dir(self) -> Path:
        found = self._objects_dir
        if found is None:
            path = Path(self.check("rev-parse", "--git-path", "objects").text.strip())
            found = path if path.is_absolute() else self.worktree / path
            if not failed():
                self._objects_dir = found
        return found

    def write_object(self, kind: str, data: bytes) -> str:
        """Store one object as a loose object, git's documented on-disk format.

        Written in-process rather than by `git hash-object -w`: three git processes per mint sat inside
        the window between reading the ledger head and pushing its child, and that window is what a
        concurrent minter loses against. A writer racing another for one object finds it in place: Windows refuses
        to replace that read-only file, and the content is identical by construction, so the temporary file is
        deleted and the id returned (`PermissionError` on Windows 11, CPython 3.12.10, surveyed 2026-10-28)."""
        oid = self.object_oid(kind, data)
        directory = self.objects_dir() / oid[:2]
        path = directory / oid[2:]
        if path.exists():
            return oid
        directory.mkdir(exist_ok=True)

        def stored(tmp: Path, target: Path) -> None:
            os.chmod(tmp, 0o444)
            try:
                os.replace(tmp, target)
            except PermissionError:
                os.chmod(tmp, 0o644)
                if not target.exists():
                    raise
                tmp.unlink()

        write_atomic(path, zlib.compress(kind.encode("ascii") + b" %d\0" % len(data) + data), sync=False, place=stored)
        return oid


APPLYING = ("CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
"""What stands in the git directory while git applies commits, and writes in `MERGE_MSG` the message of the one it
applies."""
_LISTED = re.compile(rb"^commit ([0-9a-f]{40}|[0-9a-f]{64})$", re.MULTILINE)


@dataclass(frozen=True)
class Squash:
    """A squash git staged and nobody committed yet: `tips`, the heads of the commits it lists, `absent`, those the clone
    does not hold, and `kept`, whether its author keeps the lines as written."""

    tips: list[str]
    absent: list[str]
    kept: bool


def squash_waiting(git: Git) -> Squash | None:
    """The squash not yet committed in this worktree: `SQUASH_MSG`, which git removes at the commit, or the same text
    under `MERGE_MSG`, by which the author keeps the lines as written; None when no squash stands, a merge is in
    progress, or git itself writes `MERGE_MSG` (`APPLYING`). These files are the worktree's own, so no process asks git
    where they are."""
    folder = git.git_dir()
    if (folder / "MERGE_HEAD").is_file():
        return None
    message = folder / "SQUASH_MSG"
    kept = not message.is_file()
    if kept:
        message = folder / "MERGE_MSG"
        if not message.is_file() or any((folder / name).exists() for name in APPLYING):
            return None
    text = message.read_bytes()
    if text.split(b"\n", 1)[0] != SQUASHED:
        return None
    listed = [commit.decode("ascii") for commit in _LISTED.findall(text)]
    held = [commit for commit, found in zip(listed, git.objects(listed)) if found is not None and found[1] == "commit"]
    return Squash(git.heads(held), [commit for commit in listed if commit not in set(held)], kept)


class StoredCommits:
    """The commits of a clone read from its own files, with no process: a loose object, or one of a pack its version-2
    index names, whole or as a delta, all documented formats. What it cannot read so, a commit of an alternate or that
    is absent, it does not know (None), and its caller asks git."""

    STEPS = 1000
    """The most commits `holds` reads."""
    SKEW = 86400
    """How many seconds a commit may be dated before its parent, clocks differing, and `holds` still read past it."""
    _COMMIT, _BY_OFFSET, _BY_NAME = 1, 6, 7
    _LARGE = 1 << 31
    _PARENT = re.compile(rb"^parent ([0-9a-f]+)$", re.MULTILINE)
    _DATE = re.compile(rb"^committer .*> (\d+) ", re.MULTILINE)

    def __init__(self, common: Path):
        """`common`: the clone's git directory, which its worktrees share."""
        self.objects = common / "objects"
        self._packs: list[tuple[Path, mmap.mmap]] | None = None
        self._known: dict[str, tuple[list[str], int] | None] = {}

    def parents(self, commit: str) -> list[str] | None:
        read = self._read(commit)
        return None if read is None else read[0]

    def _read(self, commit: str) -> tuple[list[str], int] | None:
        """The parents of a commit and the second it was made; None where it cannot be read."""
        if commit not in self._known:
            try:
                data = self._loose(commit) or self._packed(commit)
            except (OSError, ValueError, zlib.error, struct.error, IndexError):
                data = None
            head = b"" if data is None else data.split(b"\n\n", 1)[0]
            made = self._DATE.search(head)
            self._known[commit] = None if made is None else (
                [parent.decode("ascii") for parent in self._PARENT.findall(head)], int(made.group(1)))
        return self._known[commit]

    def holds(self, commit: str, ancestor: str) -> bool | None:
        """Whether `ancestor`, another commit, is an ancestor of `commit`: False where each commit back to the date of
        `ancestor` is read and none is it; None where one cannot be read, or after `STEPS`."""
        sought = self._read(ancestor)
        if sought is None:
            return None
        seen, asked, unread = {commit}, [commit], False
        for at in range(self.STEPS):
            if at == len(asked):
                return None if unread else False
            read = self._read(asked[at])
            if read is None:
                unread = True
                continue
            if ancestor in read[0]:
                return True
            if read[1] + self.SKEW < sought[1]:
                continue
            for parent in read[0]:
                if parent not in seen:
                    seen.add(parent)
                    asked.append(parent)
        return None

    def _loose(self, commit: str) -> bytes | None:
        path = self.objects / commit[:2] / commit[2:]
        return zlib.decompress(path.read_bytes()) if path.is_file() else None

    def _packed(self, commit: str) -> bytes | None:
        if self._packs is None:
            self._packs = []
            for path in sorted((self.objects / "pack").glob("*.idx")):
                with path.open("rb") as file:
                    index = mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ)
                if index[:8] == b"\xfftOc\0\0\0\2":
                    self._packs.append((path.with_suffix(".pack"), index))
        name = bytes.fromhex(commit)
        for path, index in self._packs:
            at = self._offset(index, name)
            if at is not None:
                with path.open("rb") as pack:
                    return self._entry(pack, index, at, len(name))
        return None

    def _entry(self, pack: BinaryIO, index: mmap.mmap, at: int, size: int) -> bytes | None:
        """The commit a pack holds at the offset `at`, whose object names are of `size` bytes; None for another
        object."""
        pack.seek(at)
        byte = pack.read(1)[0]
        kind = byte >> 4 & 7
        while byte & 0x80:
            byte = pack.read(1)[0]
        base: int | None = None
        if kind == self._BY_OFFSET:
            byte = pack.read(1)[0]
            back = byte & 0x7F
            while byte & 0x80:
                byte = pack.read(1)[0]
                back = (back + 1 << 7) | byte & 0x7F
            base = at - back
        elif kind == self._BY_NAME:
            base = self._offset(index, pack.read(size))
        if kind != self._COMMIT and base is None:
            return None
        reader, data = zlib.decompressobj(), b""
        while not reader.eof and (read := pack.read(4096)):
            data += reader.decompress(read)
        if base is None:
            return data
        whole = self._entry(pack, index, base, size)
        return None if whole is None else self._patched(whole, data)

    @staticmethod
    def _patched(base: bytes, delta: bytes) -> bytes:
        """The object a delta makes of `base`: after the two sizes, each instruction copies a part of `base` or inserts
        the bytes that follow it."""
        at = 0
        for _ in range(2):
            while delta[at] & 0x80:
                at += 1
            at += 1
        out = bytearray()
        while at < len(delta):
            order = delta[at]
            at += 1
            if not order & 0x80:
                out += delta[at:at + order]
                at += order
                continue
            read = [0] * 7
            for place in range(7):
                if order >> place & 1:
                    read[place] = delta[at]
                    at += 1
            start = int.from_bytes(bytes(read[:4]), "little")
            out += base[start:start + (int.from_bytes(bytes(read[4:]), "little") or 0x10000)]
        return bytes(out)

    def _offset(self, index: mmap.mmap, name: bytes) -> int | None:
        """Where the pack of `index` holds the object `name`, None where it does not."""
        def counted(byte: int) -> int:
            return struct.unpack_from(">I", index, 8 + 4 * byte)[0] if byte >= 0 else 0

        names, size, count = 8 + 4 * 256, len(name), counted(255)
        low, high = counted(name[0] - 1), counted(name[0])
        while low < high:
            middle = (low + high) // 2
            found = index[names + middle * size:names + (middle + 1) * size]
            if found == name:
                offsets = names + count * (size + 4)
                offset = struct.unpack_from(">I", index, offsets + 4 * middle)[0]
                if offset & self._LARGE:
                    offset = struct.unpack_from(">Q", index, offsets + 4 * count + 8 * (offset - self._LARGE))[0]
                return offset
            low, high = (middle + 1, high) if found < name else (low, middle)
        return None


# -- the object reader (ADR-29) ---------------------------------------------------------------------------------------

Found = tuple[str, str, bytes]
"""An object a question names: its id, its type and its bytes."""

T = TypeVar("T")
K = TypeVar("K")
V = TypeVar("V")

OBJECT_TYPES = frozenset({"blob", "tree", "commit", "tag"})
OBJECT_NAME = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})(?![0-9a-f])(?:\^\{(?:blob|tree|commit|tag)\}|\^[0-9]*|~[0-9]*)*"
                         r"(?::.*)?\Z", re.DOTALL)
"""A question the object reader is asked (ADR-29.2.1): a full object id, then any of `^{<type>}`, `^<n>` and `~<n>`,
then optionally `:<path>`. Never a ref name, `HEAD`, an abbreviated id or an index path: its answer depends only on
the objects the repository holds and on the replace view."""
_ID_LENGTHS = {40: hashlib.sha1, 64: hashlib.sha256}
_FULL_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
"""A full object id, the one name of a commit whose history a request may remember (`Git.first_parent_changes`)."""
READER_EXIT_SECONDS = 1.0
"""How long a reader whose input is closed is given to exit (ADR-29.2.2): one that exits with a status other than 0
within it fails the request; one still running then, having answered every question, is ended with every process it
started and the request's answer stands."""
INLINE_QUESTIONS_BYTES = 512
"""The most question bytes written on the asking thread: POSIX's least pipe buffer, which a pipe a reader has emptied
always takes whole. More are written by a thread of their own while the answers are read, so no exchange blocks on a
full pipe whatever its number of questions or the size of its answers."""


@contextmanager
def scratch_directory() -> Iterator[str]:
    """A directory of its own under the temporary directory, named `SCRATCH_PREFIX`, deleted with everything under it
    when the block ends (`runtime.remove_tree`): its git processes, ended by then, may hold a file a moment longer on
    Windows, and git writes its objects read-only, which `tempfile.TemporaryDirectory` deletes once, refused."""
    import tempfile  # the engine's alone, as in `Git.run_within`

    scratch = tempfile.mkdtemp(prefix=SCRATCH_PREFIX)
    try:
        yield scratch
    finally:
        remove_tree(scratch)


def ignored_paths(gitignores: dict[str, bytes], paths: list[str]) -> set[str]:
    """The paths of `paths` that the `.gitignore` files `gitignores` (each repository path with its bytes) exclude, as
    git reads them, in one `git check-ignore`: run in a scratch repository whose work tree holds those files alone,
    with no template, so no `info/exclude`, and `core.excludesFile` an empty file, so no global excludes, and with
    `--no-index`, so no path is spared for being tracked (ADR-8.2). A path git is told ends in `/` is a directory."""
    if not gitignores or not paths:
        return set()
    with scratch_directory() as scratch:
        root = Path(scratch)
        for path, data in gitignores.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(data)
        (root / ".git").mkdir()
        nothing = root / ".git" / "excludes"
        nothing.write_bytes(b"")
        view = Git(root, ("-c", f"core.excludesFile={nothing}"),
                   extra_env={"GIT_DIR": str(root / ".git"), "GIT_WORK_TREE": scratch})
        view.check("init", "-q", "--template=")
        asked = b"".join(path.encode("utf-8", "surrogateescape") + b"\0" for path in paths)
        result = view.run("check-ignore", "--no-index", "--stdin", "-z", input_bytes=asked)
        if result.returncode not in (0, 1):
            raise fail("E-GIT", "git check-ignore", "a git command failed", "exit status 0 or 1",
                       f"exit status {result.returncode}: {result.stderr.decode('utf-8', 'replace').strip()}",
                       "run the command by hand in this clone to see why git refuses it")
        return {record.decode("utf-8", "surrogateescape") for record in result.stdout.split(b"\0") if record}


def _session() -> dict:
    """Popen's options that start a process in a session of its own, which `_end_tree` ends with every process it
    started: on POSIX a session it leads; on Windows a process group, started suspended for `_joined` to put it in its
    Job object."""
    if os.name != "nt":
        return {"start_new_session": True}
    return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | CREATE_SUSPENDED}


def _batchable(question: str) -> bool:
    """Whether one line of `git cat-file --batch` carries `question`: it reads a line up to its line feed and drops a
    trailing carriage return (ADR-29.2.1)."""
    return "\n" not in question and not question.endswith("\r")


def _path_line(path: str) -> bool:
    """Whether one line of `git hash-object --stdin-paths` carries `path`: it reads a line up to its line feed, drops a
    trailing carriage return and C-unquotes a line that opens with `"`, so such a path would name another file, whose
    bytes it would hash. A path it cannot carry is hashed by its own `hash-object --stdin --path=<path>`."""
    return "\n" not in path and not path.endswith("\r") and not path.startswith('"')


def _refused_question(question: str) -> TesseraError:
    return fail("E-ENGINE-INTERNAL", "git cat-file", "a git object was asked by a name that is not an object name",
                "a full object id, optionally followed by ^{<type>}, ^<n>, ~<n> or :<path>", literal(question),
                "report this defect with the engine log")


def _after_request() -> TesseraError:
    return fail("E-ENGINE-INTERNAL", "git cat-file", "a git object was read after its request was answered",
                "every object read within its request",
                f"a read on thread {threading.current_thread().name} after its request ended",
                "report this defect with the engine log")


class ReaderFailed(TesseraError):
    """The object reader of a request failed (ADR-29.2.2): `found` says how, git's standard error quoted. Every later
    read of the request raises it again, and it replaces the request's answer (`serve`)."""

    def __init__(self, found: str):
        super().__init__(Diagnostic(
            "E-GIT", "git cat-file", "a git cat-file --batch read failed",
            "every question answered in protocol, then exit status 0 within 1 s of its input being closed", found,
            "see why git cannot read the objects of this clone, then send the request again: git fsck"))
        self.found = found
        self.phase: str | None = None


class Scope:
    """A request's object readers (ADR-29.2.1): one `git cat-file --batch` per reader key (`Git.reader_key`, a view's
    options and environment, its index file excepted), started at the first read through it and ended by `close`.
    The request's threads share it; `failure` is the first reader failure, after which every read of the request
    fails the same way and no reader starts again. `phase`, when given, is asked the request's phase at a failure, so
    a side effect's answer names it; a scope with a `parent` records its failure there too."""

    def __init__(self, phase: Callable[[], str] | None = None, parent: Scope | None = None):
        self._lock = threading.Lock()
        self._readers: dict[tuple, _Reader] = {}
        self._phase = phase
        self._parent = parent
        self.failure: ReaderFailed | None = None
        self.closed = False
        self._memory = Memory()
        self.request = _REQUEST.get() or (parent.request if parent is not None else None)
        """The request this scope serves (`requesting`), else its parent's, else None."""

    def memory(self) -> Memory:
        """Where the request this scope serves remembers its facts: the one `remembering` opened, when one is, so every
        scope and thread serving one request answers alike; else the outermost scope's."""
        opened = _MEMORY.get()
        if opened is not None:
            return opened
        scope = self
        while scope._parent is not None:
            scope = scope._parent
        return scope._memory

    def remembered(self, key: tuple, compute: Callable[[], T]) -> T:
        """What `compute` answers, asked once per request and `key` (`memory`): a fact of the clone a request reads
        many times and never changes while it runs (`Git.remotes`)."""
        return self.memory().remembered(key, compute)

    def forget(self, key: tuple) -> None:
        """What `remembered` answers for `key` dropped, so the request's next ask computes it again: a fact the request
        itself changed."""
        self.memory().forget(key)

    def failed(self) -> ReaderFailed | None:
        """The failure recorded in this scope or in one enclosing it: the request's, which every later read of the
        request raises, and after which nothing that outlives the request is written (ADR-29.2.2)."""
        scope: Scope | None = self
        while scope is not None:
            if scope.failure is not None:
                return scope.failure
            scope = scope._parent
        return None

    def reader(self, git: Git) -> _Reader:
        """The reader of `git`'s view, created on its first read; none once the request's reader failed."""
        with self._lock:
            if self.closed:
                raise _after_request()
            failure = self.failed()
            if failure is not None:
                raise failure
            reader = self._readers.get(git.reader_key)
            if reader is None:
                reader = self._readers[git.reader_key] = _Reader(git, self)
            return reader

    def record(self, failure: ReaderFailed) -> None:
        """`failure` kept as the request's, the first one only, with the request's phase when it happened."""
        with self._lock:
            if self.failure is None:
                failure.phase = self._phase() if self._phase is not None else None
                self.failure = failure
        if self._parent is not None:
            self._parent.record(failure)

    def close(self) -> None:
        """Every reader ended: its input closed, then waited for (`_Reader.end`). Any read after this is a defect."""
        with self._lock:
            self.closed = True
            readers = list(self._readers.values())
        for reader in readers:
            reader.end()


class Memory:
    """The facts one request remembers (`remembered`), shared by the threads that serve it."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._facts: dict[tuple, Any] = {}
        self.histories: dict[tuple, Completed] | None = None
        """What git answered of commits named by their ids, None where the request does not remember it."""

    def remembered(self, key: tuple, compute: Callable[[], T]) -> T:
        with self._lock:
            if key in self._facts:
                return self._facts[key]
        found = compute()
        with self._lock:
            return self._facts.setdefault(key, found)

    def forget(self, key: tuple) -> None:
        with self._lock:
            self._facts.pop(key, None)


class remembering:
    """A context within which every scope of this thread or task remembers in `memory` (`Scope.memory`), as does a
    fact asked outside any scope (`remembered`): the engine opens one request's memory on each thread that serves it,
    its operation's and the one its answer's coordinate is located on, so a fact the request asked of the network is
    asked once."""

    def __init__(self, memory: Memory):
        self.memory = memory
        self._token: contextvars.Token | None = None

    def __enter__(self) -> "remembering":
        self._token = _MEMORY.set(self.memory)
        return self

    def __exit__(self, *_: object) -> None:
        _MEMORY.reset(self._token)


_MEMORY: contextvars.ContextVar[Memory | None] = contextvars.ContextVar("tessr_git_memory", default=None)
_SCOPE: contextvars.ContextVar[Scope | None] = contextvars.ContextVar("tessr_git_request", default=None)
_REQUEST: contextvars.ContextVar[str | None] = contextvars.ContextVar("tessr_git_request_name", default=None)
_LATE_READERS: list[Callable[[str], None]] = []


def report_late_readers(write: Callable[[str], None]) -> None:
    """Each reader ended late (ADR-29.2.2) told to `write`, one line naming it: the engine's log. A process that sets
    none writes nothing of a reader ended late."""
    _LATE_READERS[:] = [write]


class requesting:
    """A context within which every scope of this thread or task names the request it serves (`name`, such as `POST
    /v1/check`), so a line about one of its readers says which request it served."""

    def __init__(self, name: str | None):
        self._name = name
        self._token: contextvars.Token | None = None

    def __enter__(self) -> None:
        self._token = _REQUEST.set(self._name)

    def __exit__(self, *_: object) -> None:
        assert self._token is not None
        _REQUEST.reset(self._token)
_OVERLAY: contextvars.ContextVar[dict[str, str | None] | None] = contextvars.ContextVar("tessr_git_overlay",
                                                                                       default=None)
"""The refs a plan read from the remote without moving one (ADR-26.2.24.3), by full name, None for a ref the remote
no longer holds: within `overlaid`, `Git.resolve` and `Git.refs` answer them in place of the clone's."""


class overlaid:
    """A context within which `Git.resolve` and `Git.refs` answer `read`, the refs a plan read from the remote
    (ADR-26.2.24.3), in place of the clone's, in this thread or task alone: a plan computes against the heads it read,
    and the clone's refs stay where they were. Within another one, its refs are read over that one's."""

    def __init__(self, read: dict[str, str | None]):
        self.read = read
        self._token: contextvars.Token | None = None

    def __enter__(self) -> "overlaid":
        self._token = _OVERLAY.set({**outer, **self.read} if (outer := _OVERLAY.get()) else self.read)
        return self

    def __exit__(self, *_: object) -> None:
        _OVERLAY.reset(self._token)


def failed() -> bool:
    """Whether the current request's object reader has failed (ADR-29.2.2): its failure recorded in the request's scope
    or in one enclosing it. Every store that outlives a request asks it before each write, and makes none while it
    holds: the write is not buffered, it is not made. Outside a request, False."""
    scope = _SCOPE.get()
    return scope is not None and scope.failed() is not None


_FIXED = re.compile(r"\^?(?:[0-9a-f]{40}|[0-9a-f]{64})(?:\.\.\.?(?:[0-9a-f]{40}|[0-9a-f]{64}))?|[0-9]{1,9}")
_FIXED_COMMANDS = frozenset({"diff-tree", "log", "ls-tree", "merge-base", "rev-list"})
_MOVING = ("--stdin", "--all", "--branches", "--tags", "--remotes", "--glob", "--not", "-g", "--walk-reflogs", "--reflog")


def _of_commits_alone(args: tuple[str, ...]) -> bool:
    """Whether git's answer to `args` depends on the commits they name by full ids and on nothing that moves: no ref, no
    index, no file of the disk."""
    if args[0] not in _FIXED_COMMANDS:
        return False
    asked = args[1:args.index("--")] if "--" in args else args[1:]
    return all(not arg.startswith(_MOVING) if arg.startswith("-") else _FIXED.fullmatch(arg) is not None for arg in asked)


def _memory() -> Memory | None:
    """The memory of the request this thread serves, None outside one."""
    scope = _SCOPE.get()
    return _MEMORY.get() if scope is None else scope.memory()


def remember_histories() -> None:
    """From now on this request asks git each question on commits named by their ids once (`Git.run`): it judges one
    tree more than once."""
    memory = _memory()
    if memory is not None and memory.histories is None:
        memory.histories = {}


def remembered(key: tuple, compute: Callable[[], T]) -> T:
    """What `compute` answers, asked once per request and `key` (`Scope.remembered`, `remembering`); asked each time
    outside a request."""
    scope = _SCOPE.get()
    if scope is not None:
        return scope.remembered(key, compute)
    opened = _MEMORY.get()
    return compute() if opened is None else opened.remembered(key, compute)


def forget(key: tuple) -> None:
    """The request's remembered answer for `key` dropped (`Scope.forget`, `remembering`); nothing outside a request."""
    scope = _SCOPE.get()
    if scope is not None:
        scope.forget(key)
    elif (opened := _MEMORY.get()) is not None:
        opened.forget(key)


class Memo(dict[K, V]):
    """A dict that outlives the request writing to it (ADR-29.2.2): a write made while the request's reader has failed
    (`failed`) is not made, whoever makes it, so no later request reads what a failed one computed. Removing an item
    is no such write, and is made. `keep` is the write a memo's owner makes: it returns the value either way."""

    def keep(self, key: K, value: V) -> V:
        """`value`, kept under `key` unless the request's reader has failed."""
        if not failed():
            super().__setitem__(key, value)
        return value

    def __setitem__(self, key: K, value: V) -> None:
        self.keep(key, value)

    def setdefault(self, key: K, default: Any = None) -> Any:
        """The value held under `key`, else `default`, kept unless the request's reader has failed: of two concurrent
        writers the first one's is kept, and both get it."""
        if failed():
            return self.get(key, default)
        return super().setdefault(key, default)

    def update(self, *args: Any, **kwargs: Any) -> None:
        if not failed():
            super().update(*args, **kwargs)

    def __ior__(self, other: Any) -> Memo[K, V]:
        self.update(other)
        return self


class kept_property(cached_property):
    """A `cached_property` of an object that outlives a request (ADR-29.2.2): computed at its first read, and kept
    only when the request reading it has no failed reader; read in one that has, it is computed and not kept."""

    def __get__(self, instance: Any, owner: type | None = None) -> Any:
        if instance is None:
            return self
        held = instance.__dict__
        if self.attrname in held:
            return held[self.attrname]
        value = self.func(instance)
        if not failed():
            held[self.attrname] = value
        return value


def serve_apart(job: Callable[[], T]) -> T:
    """`job` served as `serve` does, a part of the request that its answer can do without: a failure of its object
    reader is raised here, and is not the request's. It remembers in the request's memory."""
    outer = _SCOPE.get()
    memory = Memory() if outer is None else outer.memory()
    token = _SCOPE.set(None)
    try:
        with remembering(memory):
            return serve(job)
    finally:
        _SCOPE.reset(token)


def serve(job: Callable[[], T], phase: Callable[[], str] | None = None) -> T:
    """`job` run as one request (ADR-29.2.1): its object reads share one reader per view, each ended before this
    returns. A reader failure replaces the request's answer (ADR-29.2.2), whatever `job` did with it: it is raised
    whether `job` returned or raised. A scope opened inside another (a scratch object directory's) records its failure
    in the enclosing one too."""
    scope = Scope(phase, _SCOPE.get())
    token = _SCOPE.set(scope)
    try:
        try:
            result = job()
        finally:
            _SCOPE.reset(token)
            scope.close()
    except BaseException:
        if scope.failure is None:
            raise
        raise scope.failure from None
    if scope.failure is not None:
        raise scope.failure
    return result


class _Reader:
    """One `git cat-file --batch` of a request and view (ADR-29.2.1): binary pipes, started in a group of its own, its
    standard error in a file this process does not hold open, read when it fails or ends. One exchange at a time."""

    def __init__(self, git: Git, scope: Scope):
        self._git = git
        self._scope = scope
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._stderr: str | None = None
        self._ended = False

    def ask(self, questions: list[str]) -> list[Found | None]:
        """Each question's object, None when git answers it `missing` or `ambiguous`; every question one `_batchable`
        line. A reader that ends early or answers out of protocol is ended and fails the request."""
        with self._lock:
            failure = self._scope.failed()
            if failure is not None:
                raise failure
            if self._ended:
                raise _after_request()
            if self._proc is None:
                self._start()
            assert self._proc is not None and self._proc.stdin is not None and self._proc.stdout is not None
            payload = "".join(f"{question}\n" for question in questions).encode("utf-8", "surrogateescape")
            writer = None
            if len(payload) <= INLINE_QUESTIONS_BYTES:
                self._write(payload)
            else:
                writer = threading.Thread(target=self._write, args=(payload,), name="tessr-cat-file-input",
                                          daemon=True)
                writer.start()
            try:
                return [self._answer(question) for question in questions]
            finally:
                if writer is not None:
                    writer.join()

    def _start(self) -> None:
        import tempfile  # the engine's alone, as in `Git.run_within`

        fd, self._stderr = tempfile.mkstemp(prefix=SCRATCH_PREFIX)
        try:
            self._proc = self._git.popen(("cat-file", "--batch"), subprocess.PIPE, subprocess.PIPE, fd, True)
        except BaseException:
            os.close(fd)
            os.unlink(self._stderr)
            self._stderr = None
            raise
        os.close(fd)

    def _write(self, payload: bytes) -> None:
        """The questions written and flushed; a reader that went away is found by the reads of its answers."""
        assert self._proc is not None and self._proc.stdin is not None
        try:
            self._proc.stdin.write(payload)
            self._proc.stdin.flush()
        except (BrokenPipeError, OSError, ValueError):
            pass

    def _answer(self, question: str) -> Found | None:
        assert self._proc is not None and self._proc.stdout is not None
        out = self._proc.stdout
        line = out.readline()
        if not line.endswith(b"\n"):
            raise self._failed(f"git cat-file --batch ended before its answer to {literal(question)} was complete")
        header = line[:-1].decode("utf-8", "surrogateescape")
        if header in (f"{question} missing", f"{question} ambiguous"):
            return None
        fields = header.split(" ")
        if not (len(fields) == 3 and len(fields[0]) in _ID_LENGTHS and all(c in "0123456789abcdef" for c in fields[0])
                and fields[1] in OBJECT_TYPES and fields[2].isascii() and fields[2].isdigit()):
            raise self._failed(f"git cat-file --batch answered {literal(question)} out of protocol: the header "
                               f"{literal(header)} is neither <id> <type> <size>, <question> missing nor <question> ambiguous")
        size = int(fields[2])
        data = out.read(size + 1)
        if len(data) < size + 1:
            raise self._failed(f"git cat-file --batch ended before its answer to {literal(question)} was complete")
        if data[size:] != b"\n":
            raise self._failed(f"git cat-file --batch answered {literal(question)} out of protocol: its {size} bytes are "
                               "not followed by a line feed")
        return fields[0], fields[1], data[:size]

    def _failed(self, reason: str) -> ReaderFailed:
        """The reader ended with every process it started, and its failure recorded as the request's."""
        assert self._proc is not None
        _end_tree(self._proc)
        failure = ReaderFailed(f"{reason}; {self._said()}")
        self._close_pipes()
        self._ended = True
        self._scope.record(failure)
        return failure

    def end(self) -> None:
        """Its input closed, then its exit awaited for `READER_EXIT_SECONDS`: one that exits with a status other than 0
        fails the request; one that has not exited by then, having answered every question in protocol (a reader that
        did not has failed already), is ended and reaped with every process it started, records nothing, and is told
        to the engine's log (`report_late_readers`)."""
        with self._lock:
            if self._ended or self._proc is None:
                self._ended = True
                return
            self._ended = True
            proc = self._proc
            assert proc.stdin is not None
            try:
                proc.stdin.close()
            except OSError:
                pass
            reason, late = None, False
            try:
                code = proc.wait(READER_EXIT_SECONDS)
            except subprocess.TimeoutExpired:
                _end_tree(proc)
                late = True
            else:
                _session_left(proc)
                if code != 0:
                    reason = f"git cat-file --batch exited with status {code} once its input was closed"
            said = self._said()
            self._close_pipes()
            if reason is not None:
                self._scope.record(ReaderFailed(f"{reason}; {said}"))
            if late and _LATE_READERS:
                served = f" serving {self._scope.request}" if self._scope.request is not None else ""
                _LATE_READERS[0](f"git cat-file --batch{served} had not exited {READER_EXIT_SECONDS:g} s after its input "
                             f"was closed, having answered every question: ended with its processes, and the "
                             f"answer served; {said}")

    def _said(self) -> str:
        """git's standard error, quoted once and its file deleted: `git said: ` and its lines joined by ` | `. The
        deletion waits as `runtime.remove` does: on Windows a git just ended with its Job object (`_end_tree`) can hold the
        file a moment longer (`PermissionError [WinError 32]`, hosted windows-2025, 2026-12-13)."""
        if self._stderr is None:
            return NO_OUTPUT
        path, self._stderr = self._stderr, None
        try:
            with open(path, "rb") as err:
                data = err.read()
        finally:
            remove(Path(path))
        said = [line.strip() for line in _lines(data) if line.strip()]
        return f"git said: {' | '.join(said)}" if said else NO_OUTPUT

    def _close_pipes(self) -> None:
        assert self._proc is not None
        for pipe in (self._proc.stdin, self._proc.stdout):
            if pipe is not None:
                try:
                    pipe.close()
                except OSError:
                    pass
