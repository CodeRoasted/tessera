"""Every git invocation goes through `Git`: one place to run, capture and fail explicitly."""

from __future__ import annotations

import contextvars
import hashlib
import heapq
import mmap
import ntpath
import os
import posixpath
import re
import signal
import stat
import struct
import subprocess
import threading
import zlib
from collections.abc import Callable, Generator, Iterable, Iterator, MutableMapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import cache, cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any, BinaryIO, NamedTuple, TypeVar

from . import environment as environments
from . import clonefiles, opened
from .environment import Environment
from .errors import Diagnostic, TesseraError, fail, file_in_next, in_next, literal, operand
from .runtime import Runtime, read_bytes, read_message_file, remove, remove_tree, unseal, write_atomic
from .wire import FETCHED_IDENTITY_PREFIX, LEDGER_PREFIX, VIEW_PREFIXES

if TYPE_CHECKING:
    from . import objectview

INDEX_FILE_ENV = "GIT_INDEX_FILE"
environments.PROCESS.read = lambda: dict(os.environ)
ITSELF = {"GIT_DIR": "."}
"""What names, to a git that starts in it, a repository of Tessera's own: Git for Windows refuses a `GIT_DIR` of more than
220 characters, and a relative one is short wherever the clone lies."""
OBJECT_DIRECTORY_ENV = "GIT_OBJECT_DIRECTORY"
ALTERNATES_ENV = "GIT_ALTERNATE_OBJECT_DIRECTORIES"
ELSEWHERE = frozenset({ALTERNATES_ENV, "GIT_COMMON_DIR", "GIT_CONFIG", "GIT_GRAFT_FILE", "GIT_IMPLICIT_WORK_TREE",
                       INDEX_FILE_ENV, "GIT_NAMESPACE", OBJECT_DIRECTORY_ENV, "GIT_PREFIX", "GIT_QUARANTINE_PATH",
                       "GIT_REFERENCE_BACKEND", "GIT_REPLACE_REF_BASE", "GIT_SHALLOW_FILE", "GIT_WORK_TREE"})
"""The variables that lead git from the repository that `GIT_DIR` names to another. A git that runs on one of Tessera's
own, a Scope's store above all, inherits none (ADR-29.2.5): it would write, and delete, in its caller's."""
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
SETTINGS_COUNT_ENV = "GIT_CONFIG_COUNT"
_SETTINGS = ("'log.showSignature'='false' 'log.diffMerges'='separate' 'i18n.logOutputEncoding'='UTF-8' "
             "'i18n.commitEncoding'='UTF-8' 'core.commitGraph'='false'")
"""The settings that would change what git answers about a tree, each at git's default (ADR-6.2), and no commit-graph,
whose bytes git trusts (ADR-29.2.5), written after those
`SETTINGS_ENV` holds, which reach git as the user wrote them."""
_NO_BORROWED = "'core.alternateRefsCommand'=': '"
"""What keeps a fetch of root's from starting a git in each repository that the clone borrows objects from. The blank has git
give the word to the shell, which alone knows it."""
PROTOCOLS_ENV = "GIT_ALLOW_PROTOCOL"
"""A list of protocols, which git reads in place of each `protocol.<name>.allow`: a git of root's can use no other, for a
repository that it contacts by itself either (ADR-3.2.2)."""
PROTOCOLS = {"https": "always", "http": "always", "ssh": "always", "git": "always"}
"""The protocols by which a git of root's contacts a remote, each with git's own setting where nobody wrote one."""
FILE = {"file": "user"}
"""The one for a repository on this machine, which root's own settings name."""
_ALLOWING = r"^protocol\.(.*\.)?allow$"
_PROTOCOL_REFUSED = re.compile(rb"transport '([^'\n]*)' not allowed")
_LONG_PATHS = "'core.longPaths'='true'"
"""What lets Git for Windows, and the processes it starts, write a path of 260 characters or more in a repository of
Tessera's own, which lies deeper than the clone."""
_PATHSPEC_MODES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
"""What `git --literal-pathspecs` and its like hand a commit hook: each changes which files a pathspec names, so none
reaches a git Tessera starts (ADR-6.2) but by `_as_named`."""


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
        if os.path.isfile(candidate) and (windows or environments.may(candidate, os.X_OK)):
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


def unrunnable(found: str) -> TesseraError:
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
            raise unrunnable(f"no git in an absolute directory of the PATH {literal(key)}")
        _GIT_PROGRAMS[key] = found
    return found


# -- Which git a subcommand starts (ADR-29.2.3) ---------------------------------------------------------------------

CLONE_REACH = "clone"
REMOTE_REACH = "remote"
IN_VIEW = "view"
IN_CLONE = "clone"


class Runs(NamedTuple):
    """How a git subcommand runs: its `reach` (ADR-29.2.3), `remote` for one whose forms contact a remote or run a
    credential helper, `clone` for every other; and `where` (ADR-29.2.5), in the object view or in the clone."""

    reach: str
    where: str


COMMANDS: dict[str, Runs] = {
    **dict.fromkeys(("blame", "cat-file", "diff-tree", "log", "ls-tree", "merge-base", "rev-list", "show"),
                    Runs(CLONE_REACH, IN_VIEW)),
    **dict.fromkeys(("fetch", "push", "ls-remote", "remote"), Runs(REMOTE_REACH, IN_CLONE)),
    **dict.fromkeys(("--version", "add", "check-attr", "check-ignore", "check-ref-format", "config", "diff",
                     "diff-files", "diff-index", "for-each-ref", "gc", "grep", "hash-object", "init", "ls-files", "mv",
                     "reflog", "rev-parse", "rm", "show-ref", "status", "symbolic-ref", "update-index", "update-ref", "var",
                     "write-tree"), Runs(CLONE_REACH, IN_CLONE)),
}
"""Every git subcommand Tessera runs. One not declared here is refused before any process starts."""
SUBCOMMANDS: dict[str, str] = {name: runs.reach for name, runs in COMMANDS.items()}
CUTTING = frozenset({"fetch", "gc"})
"""The subcommands that may rewrite `shallow`: the request's view is chosen again after one."""
SYMREF_DEPTH = 5
"""How many refs git reads one after another, each naming the next, before it gives up."""
CLONE_ARGUMENTS = {"diff-index": ("--ignore-submodules=none",)}
"""What a subcommand takes in the clone, against the one setting that changes what it says of the index."""
ROOT_ARGUMENTS = dict.fromkeys(("diff-files", "diff-index", "status"), ("--ignore-submodules=dirty",))
"""The same for root, which starts no git in a submodule: git tells that one where its repository is, so it checks no owner
and runs what the `config` there names. The commit that a submodule is at is still compared."""
TREE_READERS = {"diff-index": False, "diff": False, "status": True, "rm": True}
"""The subcommands that read a commit's trees in the clone, each with whether that commit is `HEAD`, unnamed: it is named
in the arguments otherwise (`Git._prove_trees`)."""
LISTED = frozenset({"blame", "log", "rev-list"})
"""The object commands that read a history, whose lacking objects `git rev-list` lists for the same revisions."""
class Pathspec(str):
    """A pathspec that Tessera wrote, with its magic. Every other path given to git is the name of a file or a folder,
    whatever its first characters."""


_PATHSPEC = re.compile(r":\((?:top,)?literal\)")
_FETCH_APART = ("-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "--no-tags", "--no-write-fetch-head",
                "--no-auto-maintenance", "--recurse-submodules=no")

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


def _relative(url: str) -> bool:
    """Whether git reads `url`, a remote's on POSIX, as a path from the folder it starts in: one with no `:` before its first
    `/`, as git tells a path from a host, neither from the root nor from a home."""
    colon, slash = url.find(":"), url.find("/")
    return bool(url) and url[0] not in "/~" and (colon < 0 or 0 <= slash < colon)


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


PROMISING = r"^(remote\..*\.(promisor|partialclonefilter)|extensions\.partialclone)$"
"""The settings that make a remote a promisor, as `git config --get-regexp` takes them: the three that git reads, the same from
2.34.1 to 2.56.1 (`promisor-remote.c`)."""


def settings(listed: str) -> list[tuple[str, str]]:
    """Each setting of `listed`, what `git config --null` wrote, with its value; one that is written with none is true."""
    return [(key, value if equals else "true") for key, equals, value in (one.partition("\n") for one in listed.split("\0")[:-1])]


def promised(listed: str) -> list[str]:
    """The names of the remotes that the settings `listed` call promisors, as they are written."""
    found = []
    for key, value in settings(listed):
        name, _, last = key.removeprefix("remote.").rpartition(".")
        if key == "extensions.partialclone":
            found.append(value)
        elif key.startswith("remote.") and (last == "partialclonefilter" or
                                            last == "promisor" and value.lower() not in ("", "false", "no", "off", "0")):
            found.append(name)
    return list(dict.fromkeys(found))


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


def _as_named(args: tuple[str, ...], env: dict[str, str]) -> tuple[tuple[str, ...], dict[str, str]]:
    """`args` and `env` under which git reads each path after the `--` as the one file or folder of that name, whatever
    character it holds, and each `Pathspec` by its magic: by the environment, which a command that takes no pathspec
    ignores, or, beside a `Pathspec`, by a magic of its own."""
    at = args.index("--") + 1 if "--" in args else len(args)
    if at == len(args):
        return args, env
    if not any(isinstance(path, Pathspec) for path in args[at:]):
        return args, {**env, _PATHSPEC_MODES[0]: "1"}
    return (*args[:at], *(path if isinstance(path, Pathspec) else f":(literal){path}" for path in args[at:])), env


def declared(args: tuple[str, ...]) -> Runs:
    """How `COMMANDS` declares that the subcommand of `args` runs; an undeclared one is `E-ENGINE-INTERNAL`."""
    subcommand = _subcommand(args)
    found = COMMANDS.get(subcommand)
    if found is None:
        raise fail("E-ENGINE-INTERNAL", f"git {subcommand}",
                   "a git subcommand was run that declares neither its reach nor where it runs",
                   "a subcommand of gitio.COMMANDS", literal(subcommand), "report this defect with the engine log")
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


_REAL_BINARIES: MutableMapping[str, str] = environments.Remembered("real binaries", dict)
"""What `real_binary` answered for each launcher, in the engine on Windows: asked once per launcher, forgotten with the
launcher when either no longer starts."""
_RESOLVING = threading.Lock()
_TOLD: dict[str, str] = {}
"""The binary of each launcher as the engine's log last told it: the environments that find the same one share its line."""
_REPORT: list[Callable[[str], None]] = []
"""The engine's log, once `look_behind_launcher` named it: only the engine looks behind a launcher (ADR-29.2.3), and
only the engine says that it skipped a remote (`_skipped_remote`)."""
_SKIPPED: set[str] = set()
_SKIPPING = threading.Lock()


def _skipped_remote(name: str) -> None:
    """Say once in the engine's log that it skipped a remote, `name`, whose name fails the check (ADR-29.2.4), and not its
    name, which a variable can give (ADR-3.2.2)."""
    with _SKIPPING:
        first = not _SKIPPED
        _SKIPPED.add(name)
    if first and _REPORT:
        _REPORT[0]("skipped a remote: its name begins with - or is no valid ref component, so Tessera reads this clone as "
                   "if it did not have it (ADR-29.2.4)")


def look_behind_launcher(report: Callable[[str], None]) -> None:
    """Make this process, the engine, start Git for Windows' own binary for a `clone` subcommand (`started_by`), saying
    by which it starts git to `report`, its log, when it resolves them."""
    _REPORT[:] = [report]


def start_folder() -> str | None:
    """Where a git starts, before the `-C` that names its folder: for root, `/`, so that a wrapper which picks its git by that
    folder gives the one that `ownercheck` tried (ADR-3.2.2); for any other account, where this process is."""
    return "/" if opened.is_root() else None


def _exec_path(launcher: str, env: dict[str, str]) -> Callable[[str], bytes | None]:
    """What a git answers to `--exec-path`, started in `env`, less `MSYSTEM` for any git but `launcher`, as each would
    be started for a request: a candidate that does not start answers nothing; a launcher that does not start is the
    caller's failure to start git."""

    def asked(program: str) -> bytes | None:
        try:
            done = subprocess.run([program, "--exec-path"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, cwd=start_folder(),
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
    scope = declared(args).reach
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
                raise unrunnable(f"{launcher}: {exc}") from exc
            except OSError as exc:
                raise SpawnRefused(exc) from exc
            _REAL_BINARIES[launcher] = real
            if _TOLD.get(launcher) != real:
                _TOLD[launcher] = real
                _REPORT[0]("a clone subcommand starts git by " + ("the file that PATH names" if real == launcher else "its own binary"))
    return (launcher, env) if real == launcher else (real, without_msystem(env))


def forget_git(path: str | None, launcher: str | None) -> None:
    """Forget the git `path` names and the binary behind `launcher`: one of them no longer starts, and the next git
    call looks both up again."""
    _GIT_PROGRAMS.pop(path or "", None)
    if launcher is not None:
        _REAL_BINARIES.pop(launcher, None)
        _TOLD.pop(launcher, None)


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

    @property
    def name(self) -> str:
        """The one ref or branch that git printed, whatever characters its name begins or ends with."""
        return self.stdout.decode("utf-8", "surrogateescape").removesuffix("\n")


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
    said += [line.strip() for line in _lines(unrepeated(result.stdout)) if line.startswith("!") and _of_ref(line, ref)]
    said = [line for line in said if line and line != "remote:"]
    words = f"git said: {' | '.join(said)}" if said else NO_OUTPUT
    if remote is None:
        return PushRefusal("E-GIT", words, "check the repository's ref locks and permissions")
    if "GH013" in words:
        return PushRefusal("E-ALLOC-REMOTE-RULESET", words, "ask a repository admin to let refs/tessera/* pushes pass")
    if "archived" in words and "read-only" in words:
        return PushRefusal("E-ALLOC-REMOTE-ARCHIVED", words, "unarchive the repository")
    words += "" if in_next(remote, "") else f"; the remote: {literal(remote)}"
    return PushRefusal("E-ALLOC-REMOTE", words, f"check that the remote {in_next(remote, 'named above')} accepts refs/tessera/*")


_NAMED_DATA = re.compile(r"\bpack-(?:[0-9a-f]{64}|[0-9a-f]{40})\.pack\b")
"""A pack itself, not its index, in git's words: git found an object in it and cannot read it."""
_NAMED_ID = re.compile(r"(?<![\w/\\-])(?:[0-9a-f]{64}|[0-9a-f]{40})(?![\w/\\-]|\.\w)")
"""A full object id in git's words, never one that is part of a path, as in a pack's name."""
_COMMITTER_DATE = re.compile(rb"^committer [^\n]*>[^\S\n]*(\d+)", re.MULTILINE)
_BROKEN_REF = re.compile(r"ignoring broken ref (\S+)")


OWNER_SETTING = b"safe.directory"
"""What git names where it refuses the owner of a clone, in whatever language it speaks."""
NOT_REPEATED = b"(a command that tessr does not repeat)"
_TRUSTING = re.compile(rb"[^\n]*" + re.escape(OWNER_SETTING) + rb"[^\n]*", re.IGNORECASE)


def unrepeated(said: bytes) -> bytes:
    """What git `said`, for root each line that holds `OWNER_SETTING` replaced: git suggests the command that trusts another
    account with root's rights, and a remote's git, or whoever answers in its place, chooses the folder (ADR-3.2.2)."""
    return _TRUSTING.sub(NOT_REPEATED, said) if opened.is_root() else said


def _named_objects(words: str) -> list[str]:
    """The ids of the objects that git names in `words`, each once, in their order."""
    return list(dict.fromkeys(_NAMED_ID.findall(words)))


def _allowed(known: dict[str, str], listed: str, env: dict[str, str]) -> list[str]:
    """Those of the protocols `known` that the settings `listed` leave to a command of `env`, as git reads them."""
    said = {key: value.lower() for key, value in settings(listed)}
    asked = env.get("GIT_PROTOCOL_FROM_USER", "1").lower() not in ("", "0", "false", "no", "off")
    values = {name: said.get(f"protocol.{name}.allow", said.get("protocol.allow", usual)) for name, usual in known.items()}
    return [name for name, value in values.items() if value == "always" or value == "user" and asked]


def _protocol_refused(done: Completed) -> str | None:
    """The protocol that a git of root's was not allowed, or None."""
    found = _PROTOCOL_REFUSED.search(done.stderr) if done.returncode != 0 and opened.is_root() else None
    return None if found is None else os.fsdecode(found[1])


def _answered(proc: subprocess.Popen, stdout: bytes, stderr: bytes, finding: bool = False, at: str = "") -> Completed:
    """What the git `proc` answered. One of root's that refuses the owner of the folder it started in fails its request, save
    where it looks for a clone (`finding`). In any other words of root's git, `unrepeated` holds."""
    if proc.returncode != 0 and not finding:
        failure = _disowned(proc.args[2], os.fsdecode(stderr), at)
        if failure is not None:
            raise failure
    return Completed(proc.returncode, stdout, unrepeated(stderr))


def _disowned(folder: str, said: str, at: str = "") -> TesseraError | None:
    """The refusal of the repository whose owner git refused, by its words `said`: the folder that this git of root's started
    in, or another one of this machine that it read as a remote. None where git said nothing of the kind, or named no
    folder here that another account owns, as a git on a remote's machine does."""
    if not opened.is_root() or os.fsdecode(OWNER_SETTING) not in said:
        return None
    from . import cloneowner  # a refusal's alone

    refusal = cloneowner.refused_by_git(folder, said, at)
    if refusal is None:
        return None
    failure = _refused(refusal.diagnostics[0])
    failure.denied = True
    return failure


def _words(done: Completed) -> str:
    return done.stderr.decode("utf-8", "replace").strip()


def _unanswered(args: tuple[str, ...], done: Completed) -> bool:
    """Whether an object command run in the view, the object reader aside, gave no answer (ADR-29.2.5): it exited with
    another status than 0, save `merge-base`, whose 1 says that there is no such ancestor; or, whatever its status, git
    said that it failed to read an object: a line that starts with `error:` or `fatal:` and names one. A line of that
    kind that names none, as for an alternate whose folder is gone, is no failure."""
    if done.returncode not in ((0, 1) if _subcommand(args) == "merge-base" else (0,)):
        return True
    return any(line.startswith(("error:", "fatal:")) and _named_objects(line) for line in _lines(done.stderr))


def _lines_of(oids: list[str]) -> bytes:
    return "".join(f"{oid}\n" for oid in oids).encode("ascii")


def _operands(args: tuple[str, ...]) -> tuple[tuple[str, ...], list[str]]:
    """What stands between the subcommand of `args` and its `--`, and each path after it that names one file or folder."""
    after = args[_subcommand_at(args) + 1:]
    at = after.index("--") if "--" in after else len(after)
    named = [_PATHSPEC.sub("", path) if isinstance(path, Pathspec) else path for path in after[at + 1:]
             if not isinstance(path, Pathspec) or _PATHSPEC.match(path)]
    return after[:at], [path for path in (name.rstrip("/") for name in named) if path]


def broken_ref(done: Completed) -> str | None:
    """The first ref that git called broken in `done`, which its listing leaves out."""
    found = _BROKEN_REF.search(_words(done))
    return None if found is None else found.group(1)


def _git_failed(args: tuple[str, ...], done: Completed) -> TesseraError:
    return fail("E-GIT", f"git {_subcommand(args)}", "a git command failed", "exit status 0",
                f"exit status {done.returncode}: {done.stderr.decode('utf-8', 'replace').strip()}",
                "run the command by hand in this clone to see why git refuses it")


class Git:
    """A git repository, driven through the git executable. A command that answers about objects runs in the
    repository's object view (`COMMANDS`, `view`), every other in the clone. The index git reads is the clone's own unless
    `index_file` names another (`GIT_INDEX_FILE`, which a pre-commit hook sets for the tree the commit will
    record); a `GIT_INDEX_FILE` inherited from the environment is never used, because the engine outlives the
    hook that may have started it."""

    def __init__(self, worktree: Path, options: tuple[str, ...] = (), index_file: str | None = None,
                 extra_env: dict[str, str] | None = None, places: tuple | None = None,
                 of_scope: bool = False, views: Path | None = None, apart: Path | None = None,
                 environment: Environment | None = None, opened: Path | None = None, finding: bool = False):
        self.worktree = worktree
        self.options = options
        self.index_file = index_file
        self.extra_env = dict(extra_env or {})
        self.environment = environments.current() if environment is None else environment
        self._places = places
        """Where this repository and its objects lie, the fields of an `objectview.Store`, once git was asked."""
        self._of_scope = of_scope
        self._views = views
        """The folder of this repository's object views; None, its own (`objectview.FOLDER`)."""
        self._apart = apart
        """The empty repository that a `fetch` runs in, in place of the clone (`objectview.fetching`)."""
        self._finding = finding
        """Whether git is asked which clone `worktree` lies in, so that it looks in the folders above too."""
        self._opened = opened
        """The git directory that the engine opened at its start, whose folders hold every object view: a command's
        `GIT_DIR` can spell it otherwise."""
        self._key = str(worktree)

    @property
    def _env(self) -> dict[str, str]:
        """What git starts in: the variables of the command it serves (ADR-3.2.2), less the author's date, which one git
        alone is given (`signer`), and those Tessera sets for every git."""
        asking = self.environment
        env = dict(asking.variables) if asking.git_dir is None else environments.tied(asking.variables, asking.worktree, asking.git_dir)
        led = (*ELSEWHERE, SETTINGS_ENV, SETTINGS_COUNT_ENV) if self._own else (INDEX_FILE_ENV,)
        for name in (*led, environments.AUTHOR_DATE, *_PATHSPEC_MODES):
            env.pop(name, None)
        env.update(_GIT_ENV_OVERRIDES)
        env[SETTINGS_ENV] = f"{env.get(SETTINGS_ENV, '')} {self._ours}".lstrip()
        if self.index_file is not None:
            env[INDEX_FILE_ENV] = self.index_file
        env.update(self.extra_env)
        return env

    @property
    def _own(self) -> bool:
        """Whether this is a repository of Tessera's own, whose git directory it names."""
        return "GIT_DIR" in self.extra_env

    @property
    def _ours(self) -> str:
        """The settings that Tessera writes after those of the command."""
        return f"{_SETTINGS} {_LONG_PATHS}" if self._own else _SETTINGS

    def _with_settings(self) -> dict[str, str]:
        """What a fetch starts in: `_env`, with the settings that the command brings for a repository of Tessera's own too,
        since a login can be one (ADR-29.2.5), Tessera's after them."""
        given = self.environment.variables if self._own else {}
        settings = {name: given[name] for name in (SETTINGS_ENV, SETTINGS_COUNT_ENV) if name in given}
        if not settings:
            return self._env
        return {**self._env, **settings, SETTINGS_ENV: f"{settings.get(SETTINGS_ENV, '')} {self._ours}".lstrip()}

    def signer(self, author_date: str | None) -> Completed:
        """The author that git names for a signed Ledger act, at `author_date`, its command's."""
        dated = {} if author_date is None else {environments.AUTHOR_DATE: author_date}
        return self._derived(extra_env={**self.extra_env, **dated}).run("var", "GIT_AUTHOR_IDENT")

    @staticmethod
    def bare(path: Path, object_format: str | None = None) -> "Git":
        """A Scope's store, the bare repository at `path`, its own git directory named, whatever the environment says.
        Given its `object_format`, no git is asked where it lies."""
        from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        places = None if object_format is None else (path, path / "objects", path / objectview.SHALLOW,
                                                     path / objectview.GRAFTS, object_format)
        trust_store(path)
        return Git(path, extra_env=dict(ITSELF), places=places, of_scope=True)

    def _derived(self, **changed: Any) -> "Git":
        """The same repository, run otherwise."""
        given = {"options": self.options, "index_file": self.index_file, "extra_env": self.extra_env,
                 "places": self._places, "of_scope": self._of_scope, "views": self._views, "apart": self._apart,
                 "environment": self.environment, "opened": self._opened, "finding": self._finding, **changed}
        return Git(self.worktree, **given)

    def tracing(self, traces: dict[str, str]) -> "Git":
        """The same repository, whose gits write the `traces`, a file for each of git's variables."""
        return self._derived(extra_env={**self.extra_env, **traces})

    def beside(self, objects: str) -> "Git":
        """The same repository, whose object view also reads the objects of the directory `objects`."""
        return self._derived(extra_env={**self.extra_env, ALTERNATES_ENV: self._alternates(objects)})

    def _alternates(self, objects: str) -> str:
        from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        return os.pathsep.join(item for item in (objectview.alternate(objects), self._env.get(ALTERNATES_ENV, "")) if item)

    def store(self) -> objectview.Store:
        """Where this repository and its objects lie, asked of git once: neither moves under its engine."""
        from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        places = self._places
        if places is None:
            names = ("objects", objectview.SHALLOW, objectview.GRAFTS)
            answer = self.check("rev-parse", "--show-object-format", *(arg for name in names for arg in ("--git-path", name)),
                                "--absolute-git-dir").text.removesuffix("\n")
            object_format, objects, shallow, grafts, git_dir = answer.split("\n", 4)
            root = Path(os.path.abspath(self.worktree))
            places = (Path(git_dir), root / objects, root / shallow, root / grafts, object_format)
            if not failed():
                self._places = places
        found = objectview.Store(*places)
        return found if self._opened is None else found._replace(git_dir=self._opened)

    def opened_at(self, git_dir: Path) -> "Git":
        """The same repository, whose git directory is `git_dir`, however git spells it."""
        return self._derived(opened=git_dir)

    def view(self) -> objectview.View:
        """The object view this repository's objects are read through, one per request (`remembered`), chosen again
        after a command that may cut its history elsewhere (`CUTTING`)."""
        from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        return remembered(self._view_key(), lambda: objectview.current(self.store(), self._views))

    def _view_key(self) -> tuple:
        return (self._key, "object view", self._views)

    @property
    def reader_key(self) -> tuple:
        """What identifies this repository's object reader within a request (ADR-29.2.1): its view and its object
        directory."""
        return (str(self.view().path), self._objects())

    def _objects(self) -> str:
        return self.extra_env.get(OBJECT_DIRECTORY_ENV) or str(self.store().objects)

    def noninteractive(self) -> "Git":
        """The same repository with no credential dialog either (ADR-22.2.5): Git Credential Manager non-interactive
        (`GCM_INTERACTIVE`), beside the terminal prompt and the askpass programs every invocation turns off
        (`_GIT_ENV_OVERRIDES`). A credential a configured helper gives silently is used; one that needs the user fails
        the git that asked for it."""
        return self._derived(extra_env={**self.extra_env, NONINTERACTIVE_ENV: "never"})

    def with_index(self, index_file: str | None) -> "Git":
        """The same repository reading the index at `index_file` (None: the clone's own)."""
        return self._derived(index_file=index_file)

    def run(self, *args: str, input_bytes: bytes | None = None) -> Completed:
        """Run git; with no `input_bytes` its standard input is the null device, never the caller's: on Windows a door
        whose reader thread waits on its standard input pipe would hold a git that inherited the pipe at its start.
        A command that the view leaves unanswered (`_unanswered`) is asked again once what it reads is fetched
        (`_fetched`); one that reads a commit's trees in the clone starts once they are proved (`_prove_trees`). A listing in which git calls a ref broken is `E-GIT`, and so is a `symbolic-ref` that
        neither names a ref nor says that there is none (ADR-29.2.5). In a request that remembers them
        (`remember_histories`), a question on commits named by their ids is asked once."""
        memory = _memory() if input_bytes is None else None
        if memory is None or memory.histories is None or not _of_commits_alone(args):
            return self._answered(args, input_bytes)
        key = (self.reader_key, args)
        found = memory.histories.get(key)
        if found is None:
            found = memory.histories[key] = self._answered(args, None)
        return found

    def _answered(self, args: tuple[str, ...], input_bytes: bytes | None) -> Completed:
        if _subcommand(args) in TREE_READERS:
            self._prove_trees(args)
        done = self._run(args, input_bytes)
        if self._in_view(args):
            return self._fetched(args, input_bytes, done) if _unanswered(args, done) else done
        subcommand = _subcommand(args)
        if subcommand == "for-each-ref" and (broken := broken_ref(done)) is not None:
            raise self._broken(broken, _words(done))
        if subcommand == "symbolic-ref" and done.returncode not in (0, 1):
            raise self._broken(args[-1], _words(done))
        return done

    def _fetched(self, args: tuple[str, ...], input_bytes: bytes | None, done: Completed) -> Completed:
        """The view's answer to `args`, which it left unanswered (`done`), once what the store lacks for it is fetched by
        its id, one turn after another, as long as a turn names an id that no turn named (ADR-29.2.5). An id that the
        store holds by now, fetched by another command, is a new one too. What is still lacking fails the request."""
        command = f"git {_subcommand(args)}"
        asked: set[str] = set()
        while _unanswered(args, done):
            said = _words(done)
            named = _named_objects(said)
            wanted = self._lacking(named)
            if _NAMED_DATA.search(said):
                raise self._unread(command, said, wanted)
            wanted = wanted or self._on_the_way(args, named)
            if asked.issuperset([*named, *wanted]):
                raise self._unread(command, said, wanted)
            asked.update(named, wanted)
            if wanted:
                self._bring(wanted, lambda: self._listed_missing(args))
            done = self._run(args, input_bytes)
        return done

    def left_history(self, *args: str, input_bytes: bytes | None = None) -> Completed | None:
        """`git rev-list` of commits that nothing need name any more; None where the store lacks one on the way: git may have
        thrown it away, so that a no is an answer, and nothing is fetched. A commit that is there and cannot be read fails
        the request."""
        done = self._run(("rev-list", *args), input_bytes)
        if not _unanswered(("rev-list", *args), done):
            return done
        said = _words(done)
        lacked = [oid for oid in _named_objects(said) if not self.stored([oid])]
        if not lacked or _NAMED_DATA.search(said):
            raise self._unread("git rev-list", said, self._lacking(_named_objects(said)))
        return None

    def _on_the_way(self, args: tuple[str, ...], named: list[str]) -> list[str]:
        """The first object that the store lacks on the way of what `args` reads: each commit that git `named` or that the
        arguments name, its tree, then each path that they give. Asked of a reader of its own: the request's may not
        read what lies beside this store."""
        before, paths = _operands(args)
        questions = [arg for arg in before if OBJECT_NAME.match(arg) and ":" in arg]
        for oid in dict.fromkeys([*named, *(oid for arg in before for oid in _named_objects(arg))]):
            questions += [oid, f"{oid}^{{tree}}", *(f"{oid}:{path}" for path in paths)]
        if not questions:
            return []

        def walked() -> list[str]:
            proved = self._proved(questions)
            ids = list(dict.fromkeys(proved[question] for question in questions if question in proved))
            held = self.stored(ids)
            return [oid for oid in ids if oid not in held][:1]
        return serve(walked)

    def _listed_missing(self, args: tuple[str, ...]) -> list[str]:
        """What `git rev-list` calls missing for the revisions and the paths of `args`, else, with no path, the trees: so
        that one fetch brings a history. Its failure counts for nothing."""
        if _subcommand(args) not in LISTED:
            return []
        before, _ = _operands(args)
        revisions = [arg for arg in before if not arg.startswith("-") and _named_objects(arg)]
        after = args[args.index("--"):] if "--" in args else ()
        for narrowed in ((*revisions, *after), ("--filter=blob:none", *revisions)):
            listed = self._run(("rev-list", "--objects", "--missing=print", *narrowed), None).text
            if missing := [line[1:] for line in listed.splitlines() if line.startswith("?")]:
                return missing
        return []

    def _bring(self, wanted: list[str], listed: Callable[[], list[str]] = list) -> str:
        """`wanted`, and what `listed` adds to save turns, fetched where the clone has a promisor remote; what git says of
        `wanted` and of a fetch that failed. An object that git finds in a damaged pack fails the request, never
        fetched, and so does one at which git stops without a word."""
        seen = self._run(("cat-file", "--batch"), _lines_of(wanted))
        said = _words(seen)
        if _NAMED_DATA.search(said) or seen.returncode != 0 and not said:
            raise self._unread("git cat-file", said, wanted if said else [])
        return "\n".join(filter(None, (said, self._fetch_apart(wanted, listed))))

    def _fetch_apart(self, wanted: list[str], listed: Callable[[], list[str]]) -> str:
        """`wanted` fetched from each promisor remote until one gives them (`fetch_apart`): "", or what git said of the last
        failure."""
        remotes, said = self.promisors() if clonefiles.is_folder(self.store().objects / "pack") else None, ""
        if not remotes:
            return ""
        more = list(dict.fromkeys([*wanted, *listed()]))
        for remote in remotes:
            for oids in (more, wanted) if len(more) > len(wanted) else (wanted,):
                done = self.fetch_apart(remote, oids, "--filter=blob:none")
                if done.returncode == 0:
                    return ""
                said = stripped(_words(done))
        return said

    def fetch_apart(self, remote: Repository, oids: list[str], filtered: str) -> Completed:
        """One `git fetch` of `oids` from `remote`, a promisor, run in an empty repository of the engine's own, and the pack
        moved into the store once it succeeds (ADR-29.2.5). `filtered`, the `--filter` of what comes beside `oids`: with
        none, git unpacks a small pack."""
        from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        store = self.store()
        origin = objectview.Origin(self.shared_dir() / "config", self._whole_urls([remote]) if opened.is_root() else {})
        included = () if opened.is_root() else ("-c", f"include.path={origin.config}")
        with objectview.fetching(store, self.view(), origin) as made:
            done = self._derived(options=(), apart=made)._run(
                (*included, "-c", f"remote.{remote}.promisor=true", *_FETCH_APART, filtered, "--stdin", remote), _lines_of(oids))
            if done.returncode == 0:
                self._taken(made, store)
        return done

    def _taken(self, made: Path, store: objectview.Store) -> None:
        """What was fetched into `made` put in the store. A folder of another account's that is in the way there is told as
        for any file that the system denies (ADR-3.2.2)."""
        from . import denied, objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        try:
            objectview.take(made, store.objects, store.object_format)
        except PermissionError:
            if not self._of_scope:
                try:
                    denied.writable(self)
                except TesseraError as refusal:
                    raise refused_read(refusal) from None
            raise

    def _whole_urls(self, remotes: list[Repository]) -> dict[str, str]:
        """The whole path of each of `remotes` whose URL is a relative one, by the URL as the configuration writes it: root's
        git, which starts in a folder of its own, would count that path from there (ADR-29.2.5)."""
        from . import remoteowner  # root's alone

        found = {}
        for remote in remotes:
            url = self.check("ls-remote", "--get-url", remote).text.removesuffix("\n")
            if not _relative(url):
                continue
            written = self._run(("config", "-z", "--get-all", f"remote.{remote}.url"), None).text.split("\0")[:-1]
            path = remoteowner.whole(url, os.path.realpath(self.worktree))
            if "\n" not in path:
                found[next((one for one in written if one), str(remote))] = path
        return found

    def promisors(self) -> list[Repository] | None:
        """The remotes that the configuration calls promisors: some in a partial clone, none in another; None where git
        fails to list them."""
        listed = self._run(("config", "--null", "--get-regexp", PROMISING), None)
        if listed.returncode not in (0, 1):  # 1: there is none
            return None
        return [Repository(name) for name in promised(listed.name) if not remote_fault(name) or not scope_url_fault(name)]

    def shared_dir(self) -> Path:
        """The git directory that all worktrees of the clone share."""
        shared = self.check("rev-parse", "--git-common-dir").text.removesuffix("\n")
        return Path(os.path.abspath(Path(self.worktree) / shared))

    def _prove_trees(self, args: tuple[str, ...]) -> None:
        """Each tree of the commits that `args` reads in the clone read in the view first, once per request: what the store
        lacks is fetched, and a damaged pack is refused before a git that would fetch from it without end starts."""
        if TREE_READERS[_subcommand(args)]:
            named = ["HEAD"]
        else:
            named = [arg for arg in _operands(args)[0] if not arg.startswith("-")]
        for name in named:
            commit = name if _NAMED_ID.fullmatch(name) else self._named(name)
            if commit is not None:
                remembered((self.reader_key, "trees", commit), lambda: self.check("ls-tree", "-r", commit).returncode)

    def _lacking(self, oids: list[str]) -> list[str]:
        """Those of `oids`, ids that git names in a failure, that this store lacks or cannot read (ADR-29.2.5): git also
        names a commit that is there, whose tree is not. Each is asked by a process of its own, since the request's
        reader may be the one that failed."""
        return [oid for oid in oids if (done := self._run(("cat-file", "--batch"), f"{oid}\n".encode("ascii"))).returncode
                or done.stdout.startswith(f"{oid} missing\n".encode("ascii"))]

    def _run(self, args: tuple[str, ...], input_bytes: bytes | None, files: bool = False) -> Completed:
        proc = self._spawn(args, subprocess.DEVNULL if input_bytes is None else subprocess.PIPE, files)
        with proc:
            try:
                stdout, stderr = proc.communicate(input_bytes)
            except BaseException:
                proc.kill()
                raise
        self._ended(args)
        done = _answered(proc, stdout, stderr, self._finding, self._remote_at(args))
        if self._refuse_protocol(args, proc.args[2], done, files):
            return self._run(args, input_bytes, True)
        return done

    def _ended(self, args: tuple[str, ...]) -> None:
        if _subcommand(args) in CUTTING and self._apart is None:
            forget(self._view_key())
        if opened.is_root():
            unseal()

    def run_within(self, seconds: float, *args: str) -> Completed | None:
        """Run git under a deadline: its answer, or None when it has not exited `seconds` after its start, every process
        it started then ended (`_end_tree`). Its output goes to files, never pipes, so a process git started that
        outlived its end would hold nothing this call waits on. git runs in a session of its own (`_session`)."""
        import tempfile  # the engine's alone: a CLI process, which never calls this, does not load it

        with tempfile.TemporaryFile(dir=environments.temporary_folder()) as out, tempfile.TemporaryFile(dir=environments.temporary_folder()) as err:
            proc = self.popen(args, subprocess.DEVNULL, out, err, True)
            try:
                proc.wait(seconds)
            except subprocess.TimeoutExpired:
                _end_tree(proc)
                self._ended(args)
                return None
            except BaseException:
                _end_tree(proc)
                raise
            _session_left(proc)
            self._ended(args)
            out.seek(0)
            err.seek(0)
            return self._reached(args, proc, _answered(proc, out.read(), err.read(), at=self._remote_at(args)))

    def run_watched(self, watch: Callable[[], str | None], *args: str) -> tuple[Completed | None, str | None]:
        """Run git, asking `watch` every `WATCH_SECONDS` while it runs: its answer and None; or, once `watch` gives a
        reason, None and that reason, git and every process it started then ended (`_end_tree`). Its output goes to
        files, as `run_within`'s."""
        import tempfile  # the engine's alone, as `run_within`'s

        with tempfile.TemporaryFile(dir=environments.temporary_folder()) as out, tempfile.TemporaryFile(dir=environments.temporary_folder()) as err:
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
                            self._ended(args)
                            return None, reason
            except BaseException:
                _end_tree(proc)
                raise
            _session_left(proc)
            self._ended(args)
            out.seek(0)
            err.seek(0)
            return self._reached(args, proc, _answered(proc, out.read(), err.read(), at=self._remote_at(args))), None

    def start(self, *args: str, piped_input: bool = False) -> subprocess.Popen:
        """Start git and return without waiting for it, so that the processes a caller starts one after another run
        at once; `finish` reads each. Its standard input is a pipe `finish` writes when `piped_input`, else the null
        device, as `run`'s. Used as a context manager, an unfinished process has its pipes closed and is waited."""
        return self._spawn(args, subprocess.PIPE if piped_input else subprocess.DEVNULL)

    def _spawn(self, args: tuple[str, ...], stdin: int, files: bool = False) -> subprocess.Popen:
        return self.popen(args, stdin, subprocess.PIPE, subprocess.PIPE, False, files)

    def _reached(self, args: tuple[str, ...], proc: subprocess.Popen, done: Completed) -> Completed:
        self._refuse_protocol(args, proc.args[2], done, False)
        return done

    def popen(self, args: tuple[str, ...], stdin, stdout, stderr, session: bool,
              files: bool = False) -> subprocess.Popen:
        """git started with `args`, the one place a git process of this class starts: in the object view or in the
        clone, as `COMMANDS` declares its subcommand (`_place`), by the file `started_by` names, its streams as given,
        in a session of its own when `session` (`_session`, `_joined`); a `fetch`, `push` or `ls-remote` with its
        repository operand checked and marked (`operands_marked`), or refused before any process starts; its paths read
        as they are named (`_as_named`). A git that
        cannot be found or no longer starts is `E-GIT` naming its file, the files found forgotten (`forget_git`); any
        other refusal of its start is `SpawnRefused`, which the engine answers as a limit when it is one. `files`: root's own
        settings name each repository on this machine that it can contact by itself."""
        args, named = _as_named(operands_marked(args), {})
        placed, env, folder = self._place(args)
        if opened.is_root():
            self._refuse_quoted()
            env = {**env, SETTINGS_ENV: " ".join(filter(None, (env.get(SETTINGS_ENV), _NO_BORROWED)))}
            env[PROTOCOLS_ENV] = self._protocols(args, env, files or self._opens_files(args, folder))
        path = env.get("PATH")
        program, env = started_by(path, args, {**env, **named})
        try:
            proc = subprocess.Popen([program, "-C", folder, *placed], stdin=stdin, cwd=start_folder(),
                                    stdout=stdout, stderr=stderr, env=env, **(_session() if session else {}))
        except FileNotFoundError as exc:
            forget_git(path, _GIT_PROGRAMS.get(path or ""))
            raise unrunnable(f"{program}: {exc}") from exc
        except OSError as exc:
            raise SpawnRefused(exc) from exc
        if session:
            try:
                _joined(proc)
            except OSError as exc:
                raise SpawnRefused(exc) from exc
        return proc

    def _refuse_quoted(self) -> None:
        """Refuse root's git that would read, and quote, a file of its git directory which leads elsewhere, before it starts:
        looked at once per request (`cloneowner.refuse_quoted`). An engine that starts has nobody to tell, and its log
        keeps no word of git's."""
        if environments.starting():
            return
        from . import cloneowner  # root's alone

        def looked() -> bool:
            place = None if self._of_scope else cloneowner.nearest(Path(self.worktree))
            if place is not None or self._of_scope:
                cloneowner.refuse_quoted(Path(self.worktree) if place is None else place.git_dir)
            return True

        try:
            remembered(("quoted", str(self.worktree), self._of_scope), looked)
        except TesseraError as refusal:
            raise refused_read(refusal, self._of_scope) from None
        except OSError:  # no git directory there, or none that opens: git says which
            return

    def _opens_files(self, args: tuple[str, ...], folder: str) -> bool:
        """Whether root's git may open a repository on this machine: for the one that this git is given, where root's own
        settings name it; refused where they do not, as the failure of its request, before it starts."""
        subcommand = _subcommand(args)
        if subcommand not in REPOSITORY_SUBCOMMANDS or "--get-url" in args:
            return False
        from . import remoteowner  # root's alone

        repository = next(arg for arg in args if isinstance(arg, Repository))
        try:
            return remoteowner.refuse(self, args[:_subcommand_at(args)], subcommand == "push", repository, folder,
                                      self.environment.variables.get("HOME"), self._remote_at(args))
        except TesseraError as refusal:
            raise refused_read(refusal, self._of_scope) from None

    def _remote_at(self, args: tuple[str, ...]) -> str:
        """Where a refusal is located for the remote that git is given in `args`: its name, or the Scope's; "" for none."""
        given = next((str(arg) for arg in args if isinstance(arg, Repository)), "")
        return Path(self.worktree).name.removesuffix(".git") if given and self._of_scope else given

    def _protocols(self, args: tuple[str, ...], env: dict[str, str], files: bool) -> str:
        """The protocols that root's git started with `args` may use, as `PROTOCOLS_ENV` holds them: those of `PROTOCOLS`, and
        `file` where `files`, less each that the command or git's settings refuse. `git config` contacts nothing."""
        known = {**PROTOCOLS, **FILE} if files else PROTOCOLS
        if _subcommand(args) == "config":
            return ""
        if PROTOCOLS_ENV in env:
            return ":".join(name for name in env[PROTOCOLS_ENV].split(":") if name in known)
        return ":".join(_allowed(known, remembered((self._key, str(self._apart), _ALLOWING), self._allowing), env))

    def _allowing(self) -> str:
        """Git's settings on protocols, as it lists them; refused where it fails to."""
        done = self._run(("config", "--null", "--get-regexp", _ALLOWING), None)
        if done.returncode not in (0, 1):
            from . import remoteowner  # root's alone

            raise refused_read(remoteowner.untold("git's configuration", _words(done)), self._of_scope)
        return done.name

    def _refuse_protocol(self, args: tuple[str, ...], folder: str, done: Completed, files: bool) -> bool:
        """Whether root's git, which was allowed `files` or not, is to run again with them: it was about to open by itself, for an
        object that it lacks, a repository on this machine that root's own settings name. Refused where they do not, where no
        address tells it, and where the address asks for another protocol than those of root's."""
        name = _protocol_refused(done)
        if name is None or name in PROTOCOLS or files and name in FILE:
            return False
        from . import remoteowner  # root's alone

        at = self._remote_at(args) or f"git {_subcommand(args)}"
        line = next(line for line in _words(done).splitlines() if _PROTOCOL_REFUSED.search(line.encode()))
        given = next((arg for arg in args if isinstance(arg, Repository)), None)
        try:
            if name not in FILE:
                raise remoteowner.refused_protocol(at, line)
            if not remoteowner.named_beside(self, given, folder, self.environment.variables.get("HOME")) or given is not None:
                raise remoteowner.refused(at, line)
        except TesseraError as refusal:
            raise refused_read(refusal, self._of_scope) from None
        return True

    def _in_view(self, args: tuple[str, ...]) -> bool:
        return declared(args).where == IN_VIEW

    def _place(self, args: tuple[str, ...]) -> tuple[list[str], dict[str, str], str]:
        """What git is started with for `args`, its environment and the folder it starts in: for the object view, for the
        repository of a fetch apart, or for the clone."""
        options, env, folder, own = self._placed(args)
        if not opened.is_root():
            return options, env, str(folder)
        return self._unplaced(options, env, os.path.abspath(self.worktree if own is None else own), own is not None)

    def _unplaced(self, options: list[str], env: dict[str, str], folder: str, own: bool
                  ) -> tuple[list[str], dict[str, str], str]:
        """The same git, for root: it finds the git directory itself in `folder`, and so checks its owner (ADR-3.2.2). A
        store of the clone is named from there, never from the root of the disk. `own`: a view or the repository of a fetch
        apart, a bare one, as a Scope's store is, which root's settings can tell git not to find by itself."""
        from . import cloneowner  # root's alone

        cloneowner.refuse_sudo(self.environment.variables)
        env = {name: value for name, value in env.items() if name not in ("GIT_DIR", "GIT_WORK_TREE")}
        real = os.path.realpath(folder)
        if not self._finding and real != "/":
            env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(real)
        if OBJECT_DIRECTORY_ENV in env:
            env[OBJECT_DIRECTORY_ENV] = opened.from_folder(env[OBJECT_DIRECTORY_ENV], real)
        if ALTERNATES_ENV in env:
            from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

            env[ALTERNATES_ENV] = objectview.renamed(env[ALTERNATES_ENV], lambda item: opened.from_folder(item, real))
        bare = ["-c", "safe.bareRepository=all"] if self._of_scope or own else []
        at = _subcommand_at(tuple(options))
        if options[at:at + 1] in (["fetch"], ["push"]):  # a submodule's remote is one that `_opens_files` never read
            end = options.index(END_OF_OPTIONS)
            options = [*options[:end], "--recurse-submodules=no", *options[end:]]
        return [*bare, *options], env, folder

    def _placed(self, args: tuple[str, ...]) -> tuple[list[str], dict[str, str], Path, Path | None]:
        """What git is started with for `args`, its environment, the folder that it starts in, and the git directory of the
        engine's own that it is started for, None for the clone. A fetch apart starts in the working tree, from which a
        relative URL counts."""
        if self._in_view(args) or self._apart is not None:
            from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

            if self._apart is not None:
                folder, named = objectview.named_from(self.worktree, self._apart)
                return list(args), objectview.fetch_environment(self._with_settings(), named), folder, self._apart
            view = self.view()
            return list(args), objectview.environment(self._env, view, self._objects(), self.worktree), view.within, view.path
        subcommand = _subcommand(args)
        after = args.index(subcommand) + 1
        env = self._with_settings() if subcommand in REPOSITORY_SUBCOMMANDS or subcommand == "config" else self._env
        added = {**CLONE_ARGUMENTS, **ROOT_ARGUMENTS} if opened.is_root() else CLONE_ARGUMENTS
        return ([*self.options, *args[:after], *added.get(subcommand, ()), *args[after:]], env, self.worktree, None)

    @staticmethod
    def finish(proc: subprocess.Popen, input_bytes: bytes | None = None) -> Completed:
        """Wait for a process `start` started, writing `input_bytes` to its standard input first when it is a pipe."""
        stdout, stderr = proc.communicate(input_bytes)
        return _answered(proc, stdout, stderr)

    def check(self, *args: str, input_bytes: bytes | None = None) -> Completed:
        result = self.run(*args, input_bytes=input_bytes)
        if result.returncode != 0:
            raise _git_failed(args, result)
        return result

    # -- repository facts -------------------------------------------------

    def git_dir(self) -> Path:
        """The clone's git directory."""
        return self.store().git_dir

    def remotes(self) -> list[Repository]:
        """The clone's remotes, sorted, each a `Repository`: asked of git once per request (`Scope.remembered`), every
        configuration a request validates reading the same, and once per call outside a request. A remote whose name
        fails the check (`remote_fault`) is read as if the clone did not have it, and named once in the engine's log
        (ADR-29.2.4)."""
        scope = _SCOPE.get()
        if scope is None:
            return self._remotes()
        return list(scope.remembered((self._key, "remotes"), self._remotes))

    def first_parent_changes(self, commit: str, path: str) -> list[str]:
        """The commits of the first-parent history of `commit`, a full object id, that change `path`, newest first
        (`git log --first-parent --format=%H <commit> -- <path>`): its answer depends on the object view alone, so a
        request asks git once (`Scope.remembered`): every Registry judged at one commit reads the history of its
        configuration, once per judgement."""
        def logged() -> list[str]:
            return self.check("log", "--first-parent", "--format=%H", commit, "--", path).text.split()

        scope = _SCOPE.get()
        if scope is None:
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
        return resolved() if scope is None else scope.remembered((self._key, "git-path", name), resolved)

    def is_shallow(self) -> bool:
        """Whether the clone is shallow, as the request's view says: git calls a repository shallow when it holds the
        file, an empty one included."""
        return self.view().shallow is not None

    def _remotes(self) -> list[Repository]:
        named = []
        for line in self.check("remote").lines:
            if line and remote_fault(line):
                _skipped_remote(line)
            elif line:
                named.append(Repository(line))
        return sorted(named)

    def fetch_address(self, remote: str) -> str | None:
        """The address a fetch of `remote` reads now, as git reads the clone's configuration (the first of several URLs,
        the `insteadOf` rules applied), as a SHA-256 digest: two are compared, and none is shown, since it may hold a
        login. None where git gives none."""
        found = self.run("remote", "get-url", "--", remote)
        return hashlib.sha256(found.stdout).hexdigest() if found.returncode == 0 else None

    def object_format(self) -> str:
        return self.store().object_format

    def zero_oid(self) -> str:
        return "0" * (64 if self.object_format() == "sha256" else 40)

    def resolve(self, ref: str) -> str | None:
        """The commit `ref` names, None when there is no such ref, or when it names no commit: an object name
        (`OBJECT_NAME`) is asked of the request's object reader; `HEAD`, or a full ref name, of `git rev-parse` for its
        id alone, whose object must then be there (ADR-29.2.5), read once per request (`remembered`); a full ref name the running plan reads from the remote
        (`overlaid`) is answered from what the plan read. A revision the user wrote is `revision`'s."""
        read = _OVERLAY.get()
        if read is not None and ref in read:
            return None if read[ref] is None else self.resolve(read[ref])
        if not OBJECT_NAME.match(ref):
            oid = self._named(ref)
            if oid is None:
                return None
            ref = oid
        question = f"{ref}^{{commit}}"

        def read_commit() -> str | None:
            found = self.objects([question])[0]
            return found[0] if found is not None else None

        return remembered((self.reader_key, question), read_commit)

    def _named(self, ref: str) -> str | None:
        """The id that `HEAD` or the full ref name `ref` gives, its object not read; None once it is proved that no ref
        gives one (ADR-29.2.5): `HEAD` names a branch with no commit yet, or git lists no such ref and calls none
        broken."""
        done = self.run("rev-parse", "--verify", "--quiet", ref)
        if done.returncode == 0:
            return self._given(ref, done.text.strip())
        if ref == "HEAD":
            return self._unborn()[0]
        return self._listed(ref).get(ref)

    def _given(self, ref: str, oid: str) -> str:
        """`oid`, the id that git gives for `ref`; a file that holds zeros alone, which git reads as an id, is a broken
        ref (ADR-29.2.5)."""
        if not oid.strip("0"):
            raise self._broken(ref, "")
        return oid

    def _unborn(self) -> tuple[str | None, str]:
        """No id and the branch that `HEAD` names, where git gives no id for `HEAD`: proved to have no commit yet. The id
        of a commit made meanwhile."""
        branch = self.run("symbolic-ref", "--quiet", "HEAD")
        name = branch.name
        if branch.returncode != 0 or not self._ref_name(name):
            raise self._broken("HEAD", "")
        return self._listed(name).get(name), name

    def head_and_branch(self) -> tuple[str | None, str | None]:
        """`HEAD`'s commit and the branch it names, read by one git process: (None, the branch) with no commit yet, (the
        commit, None) with `HEAD` detached."""
        found = self.run("rev-parse", "HEAD", "--symbolic-full-name", "HEAD")
        if found.returncode == 0:
            oid, name = found.lines
            self._given("HEAD", oid)
        else:
            oid, name = self._unborn()
        branch = name.removeprefix("refs/heads/") if name.startswith("refs/heads/") else None
        return self.resolve(oid) if oid is not None else None, branch

    def revision(self, written: str) -> str | None:
        """The commit that `written`, a revision the user wrote, names; None, which its reader refuses, when git gives it
        no id or this clone does not hold the id it is (`stored`). Git gives in the clone the id of the name that it
        starts with, and reads no object for it; the way from there is read in the view, as every object is
        (ADR-29.2.5)."""
        read = _OVERLAY.get()
        if written == "HEAD" or read is not None and written in read:
            return self.resolve(written)
        if written.startswith("-"):
            return None
        if OBJECT_NAME.match(written):
            return self.resolve(written) if self.stored([f"{written}^{{commit}}"]) else None
        if written.startswith(":/"):
            return self._youngest(written)
        parts = _REVISION.match(written)
        if parts is None:
            return None
        named, way = parts["named"], parts["way"]
        if named == "HEAD" or named.startswith("refs/"):
            oid = read[named] if read is not None and named in read else self._named(named)
        else:
            oid = self._written(named)
        if _SEARCH not in way:
            return None if oid is None else self._walked(oid, way)
        walked = ""
        for step in _steps(way):
            if oid is None or step is None:
                return None
            if step.startswith(_SEARCH):
                start = self._walked(oid, walked)
                oid, walked = None if start is None else self._searched(f"{start}{step}"), ""
            else:
                walked += step
        return None if oid is None else self._walked(oid, walked)

    def _written(self, name: str) -> str | None:
        """The id that git gives the short name `name` of a ref, a place in a reflog, a short id or a name of
        `git describe`; None when it gives none."""
        done = self.run("rev-parse", "--verify", "--quiet", name)
        oid = done.text.strip()
        if done.returncode != 0 or not _NAMED_ID.fullmatch(oid):
            return None
        if oid.strip("0"):
            return oid
        ref = self.run("rev-parse", "--symbolic-full-name", name).name
        return self._given(ref, oid) if ref and "@{" not in name else None

    def _walked(self, oid: str, way: str) -> str | None:
        """The commit that the operators `way` lead to from `oid`; None too for one that names no commit."""
        question = oid + _PEELED.sub("", way)
        return self.resolve(question) if OBJECT_NAME.match(question) else None

    def _youngest(self, written: str) -> str | None:
        """The commit that `written`, `:/<text>`, names: git searches from `HEAD` and from each ref, so it is asked in a view
        of its own that names them, gone once it is answered. Each of them is there first: git passes over one that is not."""
        head, refs = self._named("HEAD"), self._listed()
        self.objects([f"{oid}^{{commit}}" for oid in dict.fromkeys([*([head] if head else []), *refs.values()])])
        from . import objectview  # the engine's alone: a CLI process, which reads no object, does not load it

        with scratch_directory() as views:
            among = self._derived(views=Path(views))
            objectview.name(among.view(), head, refs)
            return among._searched(written)

    def _searched(self, written: str) -> str | None:
        """The commit that `written`, a search of a message by its text, names, as git itself finds it: no other reading of
        the text gives the same one. None where it finds none, or where one line cannot carry the text."""
        if not _batchable(written):
            return None
        args, asked = ("cat-file", "--batch-check"), f"{written}\n".encode("utf-8", "surrogateescape")
        done = self._run(args, asked)
        if _unanswered(args, done):
            done = self._fetched(args, asked, done)
        found = _FOUND_COMMIT.fullmatch(done.stdout)
        return None if found is None else found[1].decode("ascii")

    def head_holds(self, path: str) -> bool:
        """Whether the commit of `HEAD` holds `path`: the question of a client, which has no engine, asked through a view of
        its own that is gone once it is answered (ADR-29.2.5). False with no commit yet."""
        commit = self._named("HEAD")
        if commit is None:
            return False
        with self.visited() as git:
            return git.objects([f"{commit}:{path}"])[0] is not None

    @contextmanager
    def visited(self) -> Iterator["Git"]:
        """The same repository for a process that holds no engine's lock: its object views lie in a folder of their own,
        gone when the block ends (ADR-29.2.5)."""
        with scratch_directory() as views:
            yield self._derived(views=Path(views))

    def indexed(self, paths: Iterable[str]) -> set[str]:
        """Those of `paths`, from the root, that the index holds. Git lists every file: names whose number a branch decides
        never stand on a command line, whose length the system bounds, and none is a pattern."""
        listed = self.check("ls-files", "-z", "--cached").stdout.split(b"\0")
        return {path.decode("utf-8", "surrogateescape") for path in listed if path}.intersection(paths)

    def refs(self, prefix: str, *more: str) -> dict[str, str]:
        """Every ref under `prefix` and each of `more`, by full name, in one `git for-each-ref`; within a plan that
        reads the remote (`overlaid`), each ref it read in place of the clone's."""
        found = self._listed(prefix, *more)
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

    def _listed(self, *prefixes: str) -> dict[str, str]:
        out = self.check("for-each-ref", "--format=%(refname) %(objectname)", *prefixes).lines
        return {name: oid for name, oid in (line.split(" ", 1) for line in out if line)}

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        return self.run("merge-base", "--is-ancestor", ancestor, descendant).returncode == 0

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
        """Each question's object (`Found`), in the order asked, None where it is proved that there is none: an object
        that the store lacks is fetched, or fails the request (ADR-29.2.5). Every question is an object name (`OBJECT_NAME`), any other refused as a defect before a byte is
        written. Within a request they are asked of its reader of this view (`serve`); outside one, of a reader of
        their own, ended before this returns. A question one line cannot carry is asked outside the batch."""
        refused = [question for question in questions if not OBJECT_NAME.match(question)]
        if refused:
            raise _refused_question(refused[0])
        scope = _SCOPE.get()
        if scope is None:
            return serve(lambda: self.objects(questions))
        found = dict(zip(questions, self._answers(scope, questions)))
        asked: set[str] = set()
        said = ""
        while lacked := self._proved([question for question, item in found.items() if item is None]):
            wanted = sorted(set(lacked.values()))
            if asked.issuperset(wanted):
                raise self._unread("git cat-file", said, wanted)
            asked.update(wanted)
            said = self._bring(wanted)
            found.update(zip(lacked, self._answers(scope, list(lacked))))
        return [found[question] for question in questions]

    def _answers(self, scope: Scope, questions: list[str]) -> list[Found | None]:
        """What git answers of `questions` in the view, None where it says `missing`."""
        batched = [question for question in questions if _batchable(question)]
        found = iter(scope.reader(self).ask(batched) if batched else [])
        return [next(found) if _batchable(question) else self._unbatched(question) for question in questions]

    def _proved(self, questions: list[str]) -> dict[str, str]:
        """The proof of each absence (ADR-29.2.5): of `questions`, which git answers `missing`, those whose object must be
        there, each with the first id on its way that the store lacks (or that the question names, where the store holds
        it by now). A question left out names nothing."""
        if not questions:
            return {}
        scope = _SCOPE.get()
        if scope is None:
            return serve(lambda: self._proved(questions))
        proofs = {question: self._way(question) for question in questions}
        waiting = {question: next(proof) for question, proof in proofs.items()}
        read: dict[str, Found | None] = {}
        lacked: dict[str, str] = {}
        while waiting:
            unread = sorted(set(waiting.values()) - read.keys())
            if unread:
                read.update(zip(unread, scope.reader(self).ask(unread)))
            stepped = {}
            for question, oid in waiting.items():
                try:
                    stepped[question] = proofs[question].send(read[oid])
                except StopIteration as ended:
                    if ended.value is not None:
                        lacked[question] = ended.value
            waiting = stepped
        return lacked

    def _way(self, question: str) -> Way:
        """The objects that git reads to answer `question`, each asked by its id alone: what the walk answers is None
        where one of them says that there is no such object, else the id where it stopped."""
        parts = _QUESTION.match(question)
        assert parts is not None
        oid = parts["oid"]
        found = yield oid
        if found is None:
            return oid
        for operator in _OPERATOR.finditer(parts["chain"]):
            kind, sign, digits = operator.groups()
            found, lacked = yield from _peeled(found, kind or "commit")
            if found is None:
                return lacked
            if kind:
                continue
            count = int(digits or 1)
            for _ in range(count if sign == "~" else min(count, 1)):
                parents = self.parents(found)
                nth = 1 if sign == "~" else count
                if len(parents) < nth:
                    return None
                oid = parents[nth - 1]
                found = yield oid
                if found is None:
                    return oid
        if parts["path"] is None:
            return found[0]
        found, lacked = yield from _peeled(found, "tree")
        if found is None:
            return lacked
        rest = parts["path"].encode("utf-8", "surrogateescape")
        while rest:
            name, slash, rest = rest.partition(b"/")
            mode, oid = _tree_entry(found, name)
            if not mode or stat.S_IFMT(mode) == _SUBMODULE or slash and not stat.S_ISDIR(mode):
                return None
            if not rest:
                return oid
            found = yield oid
            if found is None:
                return oid
        return found[0]

    def parents(self, commit: Found) -> list[str]:
        """The parents of `commit` as the view gives them: none for a commit that `shallow` lists, else those of its line
        in `info/grafts`, else its own."""
        view = self.view()
        if commit[0] in view.cut():
            return []
        grafted = view.grafted().get(commit[0])
        return recorded_parents(commit) if grafted is None else grafted

    def stored(self, names: list[str]) -> set[str]:
        """Those of the object names `names` whose object this store holds (ADR-29.2.5): a question of its own, whose no
        is an answer. It fetches nothing, and serves the request alone. A reader of an object that must be there asks
        `objects`."""
        return {name for name, item in zip(names, self.stored_objects(names)) if item is not None}

    def stored_objects(self, names: list[str]) -> list[Found | None]:
        """The object of each of `names`, None where this store does not hold it, as `stored` asks."""
        if not names:
            return []
        scope = _SCOPE.get()
        if scope is None:
            return serve(lambda: self.stored_objects(names))
        return scope.reader(self).ask(names)

    def has_commit(self, oid: str) -> bool:
        """Whether this store holds the commit `oid` (`stored`)."""
        return bool(self.stored([f"{oid}^{{commit}}"]))

    def obtained(self, oids: list[str]) -> set[str]:
        """Those of `oids` that this store holds, once those it does not are fetched, all of them together: for objects that
        may be in no repository, whose no is an answer (ADR-29.2.5)."""
        held = self.stored(oids)
        lacked = [oid for oid in oids if oid not in held]
        if not lacked:
            return held
        self._bring(lacked)
        return held | self.stored(lacked)

    def recorded(self, oids: list[str]) -> set[str]:
        """`obtained`, for the texts that a Ledger recorded, which every check asks for: a whole store is asked with no
        process and no fetch."""
        held = self.stored(oids)
        return held if len(held) == len(set(oids)) or self._whole() else self.obtained(oids)

    def _whole(self) -> bool:
        """Whether this store lacks nothing that its history names: git filled no pack of it from a promisor remote, each of
        which it marks, and it borrows from no other store."""
        objects = self.store().objects
        try:
            packs = clonefiles.names(objects / "pack")
        except OSError:  # git says why
            return False
        return not clonefiles.stands(objects / "info" / "alternates") and not any(
            name.startswith("pack-") and name.endswith(".promisor") for name in packs)

    def merge_base(self, left: str, right: str) -> str | None:
        """The best common ancestor of two commits; of several, the newest, then the one of the smallest id: git alone
        names one or another as a commit-graph comes or goes (ADR-29.2.5). None when they share none."""
        bases = self.run("merge-base", "--all", left, right).text.split()
        if len(bases) < 2:
            return bases[0] if bases else None
        dates = {base: committed_at(item[2]) for base, item in zip(bases, self.objects(bases))}
        return min(bases, key=lambda base: (-dates[base], base))

    def _unbatched(self, question: str) -> Found | None:
        """A question one line of `--batch` cannot carry (ADR-29.2.1): its type by `git cat-file -t`, then its bytes by
        `git cat-file <type>`, the question on the command line; its id computed from them."""
        typed = self._run(("cat-file", "-t", question), None)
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
        plain = self._derived(options=(*self.options, "-c", "core.safecrlf=false"))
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
        stored = self.read_objects(sorted(self.stored(sorted(set(converted.values()))))) if converted else {}
        for path, oid in converted.items():
            if oid in stored:
                out[path] = (oid, stored[oid][1])
        unstored = [path for path in converted if path not in out]
        if unstored:
            out.update(self._scratch_bytes({path: disk[path] for path in unstored if path in oids},
                                           {path: buffers[path] for path in unstored if path in buffered}))
        return out

    def hashed(self, paths: list[str], read: Callable[[str], bytes], write: tuple[str, ...] = ()) -> dict[str, str]:
        """The blob id `hash-object` (with `write`, `("-w",)` or nothing) gives each working-tree file of `paths`: by its
        path in one `--stdin-paths` batch, or from its bytes, `read(path)`, by `--stdin --path=<path>`, for a path one
        line of that batch cannot carry (`path_line`), and for every path when git cannot open one of them
        (`docs/nul.md` on Windows, whose git takes it for the device NUL; a file gone since its read). For root every path is
        hashed from its bytes: git follows a link at the path, and what it hashes can come back as the file's text."""
        oids: dict[str, str] = {}
        listed = [path for path in paths if path_line(path)] if not opened.is_root() else []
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

    def hashed_as_they_stand(self, paths: list[str]) -> list[str]:
        """The blob id of each file of `paths` in the working tree, a failure of git's where one is not there."""
        if not opened.is_root():
            return self.check("hash-object", "--", *paths).text.split()
        read = {path: read_private(self.worktree / path) for path in paths}
        gone = next((path for path, data in read.items() if data is None), None)
        if gone is not None:
            raise _refused(Diagnostic("E-GIT", gone, "a file of the working tree cannot be read", "its bytes", "no file",
                                      "run the command again"))
        return [oid for _, oid in sorted(self.hashed(paths, read.__getitem__).items(), key=lambda item: paths.index(item[0]))]

    def stage(self, paths: list[str]) -> None:
        """The files `paths`, which the command has just written, put in the index. Root's command gives git their bytes, since
        `git add` would store what a link at the path leads to; each keeps the mode that the index gives it."""
        if not opened.is_root():
            self.check("--literal-pathspecs", "add", "--pathspec-from-file=-", "--pathspec-file-nul",
                       input_bytes="\0".join(paths).encode("utf-8", "surrogateescape"))
            return
        listed = self.check("ls-files", "-s", "-z").stdout.split(b"\0")
        modes = {os.fsdecode(path): os.fsdecode(meta.split()[0]) for meta, _, path in
                 (record.partition(b"\t") for record in listed if record)}
        oids = self.hashed(paths, lambda path: clonefiles.content(self.worktree / path), ("-w",))
        self.check("update-index", "--add", "-z", "--index-info", input_bytes=b"".join(
            os.fsencode(f"{modes.get(path, '100644')} {oids[path]}\t{path}\0") for path in paths))

    def _scratch_bytes(self, disk: dict[str, bytes], buffers: dict[str, bytes]) -> dict[str, tuple[str, bytes]]:
        """`committed_bytes` of blobs the repository does not hold, computed by `hash-object -w` in a scratch object
        directory, read back by a reader of its own (`serve`), ended before the directory is deleted."""
        alternates = self._alternates(str(self.objects_dir()))
        with scratch_directory() as scratch:
            view = self._derived(options=(*self.options, "-c", "core.safecrlf=false"),
                                 extra_env={**self.extra_env, OBJECT_DIRECTORY_ENV: scratch, ALTERNATES_ENV: alternates})
            oids = view.hashed(list(disk), disk.__getitem__, ("-w",))
            buffered = {path: view.check("hash-object", "-w", "--stdin", f"--path={path}", input_bytes=data).text.strip()
                        for path, data in buffers.items()}
            found = serve(lambda: view.read_objects(sorted({*oids.values(), *buffered.values()})))
        out = {path: (oid, found[oid][1]) for path, oid in oids.items()}
        out.update({path: (oid, found[oid][1]) for path, oid in buffered.items()})
        return out

    # -- what cannot be read (ADR-29.2.5) -------------------------------------

    def private_file(self, name: str) -> bytes | None:
        """The bytes of the file `name` of the git directory; None only where the system says that there is none."""
        return read_private(self.git_path(name))

    def merge_heads(self) -> tuple[str, ...]:
        """The commits `MERGE_HEAD` names while a merge is in progress, each there; none when none is. One that names no
        commit is damaged: git would end the merge with a commit of one parent."""
        held = self.private_file("MERGE_HEAD")
        if held is None:
            return ()
        named = held.decode("ascii", "replace").split()
        for item in named or [""]:
            if not _NAMED_ID.fullmatch(item):
                raise _refused(Diagnostic("E-GIT", str(self.git_path("MERGE_HEAD")), "git's file of a merge in progress "
                                          "cannot be read", "the id of each merged commit", literal(item),
                                          opened.repair(f"write in {file_in_next(Path(self.git_path('MERGE_HEAD')).as_posix())}, one on a line, the id of each "
                                          f"commit that you were merging, which {in_next(Path(self.git_path('MERGE_MSG')).as_posix(), 'MERGE_MSG beside it')} "
                                          "names; to read an id, where that branch has not moved since: git rev-parse <the "
                                          "branch merged>; if you cannot find it, keep every file and let the next commit "
                                          "be no merge: git merge --quit")))
        self.objects([f"{item}^{{commit}}" for item in named])
        return tuple(named)

    def _unread(self, location: str, said: str, lacked: list[str]) -> ReaderFailed:
        """The request's failure for the first of `lacked`, the ids that the store lacks, that git names in what it `said`,
        else the first of them; for none, what git said. A file that the system denies comes before both."""
        refused = self._denied(lacked)
        if refused is not None:
            failure = _refused(refused.diagnostics[0])
            failure.denied = True
            return failure
        lacked = [oid for oid in _named_objects(said) if oid in lacked][:1] or lacked[:1]
        words = f"git said: {' | '.join(line.strip() for line in said.splitlines() if line.strip())}" if said else ""
        named = f"no object {lacked[0]} that git can read" if lacked else ""
        return _refused(self.advised(Diagnostic(
            "E-GIT", location, "the answer needs an object that this repository cannot read",
            f"object {lacked[0]}" if lacked else "every object that the answer needs",
            "; ".join(filter(None, (named, words))) or NO_OUTPUT, self.repair(said, lacked))))

    def _denied(self, lacked: list[str]) -> TesseraError | None:
        """The refusal where the system denies the store's files that git could not read (ADR-3.2.2): no damage."""
        from . import denied  # a failure's alone

        return None if self._of_scope else denied.objects(self, self.objects_dir(), lacked)

    def repair(self, said: str, lacked: list[str]) -> str:
        """The `next:` that repairs this store (ADR-29.2.5), from what git `said` of its failure and the id in `lacked`, if
        any, that the store lacks."""
        if self._of_scope:
            return f"delete the folder {operand(str(self.worktree))}, then run: tessr system fetch"
        from . import repair  # a failure's alone

        return repair.store_line(self, said, lacked)

    def advised(self, finding: Diagnostic) -> Diagnostic:
        """`finding`, its `next:` a `repair`, as the account of the command is told it."""
        return replace(finding, next=self.for_root(opened.repair(finding.next)))

    def for_root(self, line: str) -> str:
        """`line`, what a command is given to be typed; for root, a refusal's words where it would contact a remote that root's
        `tessr` is refused (ADR-3.2.2)."""
        if not opened.is_root():
            return line
        from . import remoteowner  # root's alone

        return remoteowner.Lines(self).given(line)

    def kept_from_promisors(self) -> str | None:
        """What root is given in place of a line after which git fetches from the promisors by itself, where his `tessr` is
        refused one; None where he is served, and for whoever else runs the line."""
        if not opened.is_root() or opened.CLONE.owner != opened.ROOT:
            return None
        from . import remoteowner  # root's alone

        return remoteowner.Lines(self).instead(False, None)

    def root_s_protocols(self) -> list[str]:
        """The protocols by which root's `tessr` may contact a remote, `file` left out."""
        return self._protocols(("fetch",), self._with_settings(), False).split(":")

    def _ref_name(self, name: str) -> bool:
        """Whether `name` is a full ref name, which git keeps under `refs/`."""
        return name.startswith("refs/") and "\0" not in name and self.run("check-ref-format", name).returncode == 0

    def _target(self, ref: str) -> str:
        """The ref that `ref` leads to, read as git reads it from the `ref:` line of each file, `SYMREF_DEPTH` refs at
        most: a line that gives no ref name (`_ref_name`) is a broken line of the ref that holds it."""
        for _ in range(SYMREF_DEPTH - 1):
            held = (self.private_file(ref) or b"").decode("utf-8", "replace")
            named = held.removeprefix("ref:").strip()
            if not held.startswith("ref:") or not self._ref_name(named):
                break
            ref = named
        return ref

    def _broken(self, asked: str, said: str) -> ReaderFailed:
        """The request's failure for the ref that `asked` leads to (`_target`), which git cannot read, as a crash leaves it
        with an empty file. No line names the file of `HEAD`."""
        ref = self._target(asked)
        found = f"a broken ref; git said: {said}" if said else "a broken ref"
        broken = Diagnostic("E-GIT", ref, "git cannot read a ref", "the id of an object", found, self._rewritten(ref))
        return _refused(self.advised(broken))

    def _rewritten(self, ref: str) -> str:
        """The `next:` that writes the broken `ref` again, its file moved aside first (ADR-29.2.5). Where the reader's
        shell can hold a variable that leads git elsewhere, the line unsets it, and its git names the folder that holds
        that file, which such a variable can have made another clone's."""
        from . import repair  # a failure's alone

        unset, file = repair.Unset.of(self.environment.variables), self.git_path(ref)
        holder = file.parents[ref.count("/")]
        leads = repair.at_git_dir(holder) if unset.first else ""
        if ref == "HEAD" and not self._of_scope:
            return f"name the branch of this worktree again: {unset.first}git {leads}symbolic-ref HEAD refs/heads/<branch>{unset.last}"
        find = ""
        if self._of_scope or ref.startswith((*VIEW_PREFIXES, FETCHED_IDENTITY_PREFIX)):
            again = "tessr system fetch"
        elif ref.startswith("refs/remotes/"):
            remotes = [remote for remote in self._remotes() if ref.startswith(f"refs/remotes/{remote}/")]
            stands = repair.at_git_dir(holder, Path(os.path.abspath(self.worktree))) if leads else ""
            again = f"git {stands}fetch {operand(max(remotes, key=len)) if remotes else '<remote>'}"
        else:
            known = self._last_known(ref)
            again = f"git {leads}update-ref {operand(ref)} {known or '<id>'}"
            if known is None:
                find = "; <id> the lost commit, listed as `dangling commit` by: git fsck --no-reflogs"
        if ref == "HEAD" or not clonefiles.stands(file):
            return f"write the ref again: {unset.first}{again}{find}{unset.last}"
        return (f"move the ref's file aside, then write the ref again: {unset.first}"
                f"{repair.aside(self, file, ref.replace('/', '-'))} && {again}{find}{unset.last}")

    def _last_known(self, ref: str) -> str | None:
        """The id `ref` last named: a Ledger's by its High-water mark, any other by its reflog, else, for the branch of
        `HEAD`, by `HEAD`'s."""
        if ref.startswith(LEDGER_PREFIX):
            mark = (Runtime(self.git_dir()).high_water_read() or {}).get(ref[len(LEDGER_PREFIX):])
            if mark is not None:
                return mark["ledger"]
        known = self._last_logged(ref)
        return self._last_logged("HEAD") if known is None and self._target("HEAD") == ref else known

    def _last_logged(self, ref: str) -> str | None:
        """The id that the last line of `ref`'s reflog gives it."""
        entries = self.reflog(ref)
        return entries[-1][0] if entries else None

    def reflog(self, ref: str) -> list[tuple[str | None, str]]:
        """The entries of `ref`'s reflog, the oldest first: the id that each gives the ref, None for none, and its words. Read
        from its file: `git log -g` looks a ref up, which no view holds, and in the clone it fetches what it lacks. A clone
        of the `reftable` format has no such file: git reads its log there, and fetches nothing."""
        kept = self.private_file(f"logs/{ref}")
        if kept is None:
            return self._reftable_log(ref) if clonefiles.is_folder(self.git_path("reftable")) else []
        entries: list[tuple[str | None, str]] = []
        for line in kept.decode("utf-8", "replace").split("\n"):
            fields, _, words = line.partition("\t")
            oid = [*fields.split(" ", 2), "", ""][1]
            if line:
                entries.append((oid if _NAMED_ID.fullmatch(oid) and oid.strip("0") else None, words))
        return entries

    def _reftable_log(self, ref: str) -> list[tuple[str | None, str]]:
        """`reflog` as git tells it, which starts at the newest entry; none where git cannot tell all of it. Each git that
        knows the format knows the option."""
        done = self.run("--no-lazy-fetch", "reflog", "show", "--no-show-signature", "--format=%H%x09%gs", ref, "--")
        if done.returncode != 0:
            return []
        return [(oid, words) for oid, _, words in (line.partition("\t") for line in reversed(done.lines))]

    # -- object writes ------------------------------------------------------

    def object_oid(self, kind: str, data: bytes) -> str:
        """The oid git gives this object, computed without a subprocess."""
        algorithm = hashlib.sha256 if self.object_format() == "sha256" else hashlib.sha1
        return algorithm(kind.encode("ascii") + b" %d\0" % len(data) + data).hexdigest()

    def objects_dir(self) -> Path:
        return self.store().objects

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
        data = zlib.compress(kind.encode("ascii") + b" %d\0" % len(data) + data)
        if opened.is_root():
            opened.make_folder(directory)
            if not clonefiles.stands(path):
                write_atomic(path, data, mode=0o444, sync=False)
            return oid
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

        write_atomic(path, data, sync=False, place=stored)
        return oid


MOST_WORKS = 32
"""The most heads of a squash that are judged, each at the cost of git processes of its own (ADR-6.2)."""
APPLYING = ("CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
"""What stands in the git directory while git applies commits, and writes in `MERGE_MSG` the message of the one it
applies."""
_LISTED = re.compile(rb"^commit ([0-9a-f]{40}|[0-9a-f]{64})$", re.MULTILINE)


@dataclass(frozen=True)
class Squash:
    """A squash git staged and nobody committed yet: `tips`, the heads of the commits it lists, `absent`, those the clone
    does not hold, `kept`, whether its author keeps the lines as written, and `works`, how many heads it lists where they
    are more than `MOST_WORKS`: `tips` is then empty."""

    tips: list[str]
    absent: list[str]
    kept: bool
    works: int = 0


def squash_waiting(git: Git) -> Squash | None:
    """The squash not yet committed in this worktree: `SQUASH_MSG`, which git removes at the commit, or the same text
    under `MERGE_MSG`, by which the author keeps the lines as written; None when no squash stands, a merge is in
    progress, or git itself writes `MERGE_MSG` (`APPLYING`). These files are the worktree's own, so no process asks git
    where they are. A commit listed that is a parent of another is no head, so what git is asked for does not grow with the
    commits of a branch."""
    folder = git.git_dir()
    if clonefiles.is_file(folder / "MERGE_HEAD"):
        return None
    text = read_message(folder / "SQUASH_MSG")
    kept = text is None
    if text is None:
        text = None if any(clonefiles.exists(folder / name) for name in APPLYING) else read_message(folder / "MERGE_MSG")
    if text is None or text.split(b"\n", 1)[0] != SQUASHED:
        return None
    listed = [commit.decode("ascii") for commit in dict.fromkeys(_LISTED.findall(text))]
    held, absent = serve(lambda: _listed_parents(git, listed))
    parents = {parent for before in held.values() for parent in before}
    heads = [commit for commit in held if commit not in parents]
    if len(heads) > MOST_WORKS:
        return Squash([], absent, kept, len(heads))
    return Squash(git.heads(heads), absent, kept)


def _listed_parents(git: Git, listed: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """The parents of each commit of `listed`, whose text a stranger may have written, and those the clone does not hold: from
    its header, else from git, one commit at a time, so that no more than one message is ever held."""
    files = StoredCommits(git.objects_dir().parent)
    held, absent = {}, []
    for commit in listed:
        parents = files.parents(commit)
        if parents is None:
            [found] = git.stored_objects([f"{commit}^{{commit}}"])
            if found is None:
                absent.append(commit)
                continue
            commit, parents = found[0], git.parents(found)
        held[commit] = parents
    return held, absent


class StoredCommits:
    """The commits of a clone read from its own files, with no process: a loose object, or one of a pack its version-2
    index names, whole or as a delta, all documented formats. What it cannot read so, a commit of an alternate or that
    is absent, it does not know (None), and its caller asks git. Of a commit it reads the header alone, whatever the size of
    its message; a commit whose date says nothing has its parents all the same. For root it knows none: another account can
    have written these files, and root's git alone reads their formats (ADR-3.2.2)."""

    STEPS = 1000
    """The most commits `holds` reads."""
    SKEW = 86400
    """How many seconds a commit may be dated before its parent, clocks differing, and a reading that dates end still go
    past it."""
    CHAIN = 50
    """The longest chain of deltas read: the most that git writes unless it is told otherwise."""
    _COMMIT, _BY_OFFSET, _BY_NAME = 1, 6, 7
    _LARGE = 1 << 31
    _PARENTS = re.compile(rb"tree [0-9a-f]+\n((?:parent [0-9a-f]+\n)*)")
    _DATE = re.compile(rb"^committer .*> (\d{1,18}) ", re.MULTILINE)

    def __init__(self, common: Path):
        """`common`: the clone's git directory, which its worktrees share."""
        self.objects = common / "objects"
        self._packs: list[tuple[Path, mmap.mmap]] | None = None
        self._known: dict[str, tuple[list[str], int | None] | None] = {}

    def parents(self, commit: str) -> list[str] | None:
        read = self._read(commit)
        return None if read is None else read[0]

    def _read(self, commit: str) -> tuple[list[str], int | None] | None:
        """The parents of a commit and the second it was made, None where its date is no number a clock gives; None where the
        commit cannot be read."""
        if opened.is_root():
            return None
        if commit not in self._known:
            try:
                data = self._loose(commit) or self._packed(commit)
            except (OSError, ValueError, zlib.error, struct.error, IndexError):
                data = None
            head = b"" if data is None else data.partition(b"\n\n")[0] + b"\n"
            found, made = self._PARENTS.match(head), self._DATE.search(head)
            self._known[commit] = None if found is None else (
                found.group(1).decode("ascii").split()[1::2], None if made is None else int(made.group(1)))
        return self._known[commit]

    def holds(self, commit: str, ancestor: str, dated: bool = False) -> bool | None:
        """Whether `ancestor`, another commit, is an ancestor of `commit`, the newest commits read first: False where every
        ancestor is read and none is it; None where one cannot be read, or after `STEPS`. `dated`, for a caller to whom a
        wrong False only adds a notice: False too where each commit back to the date of `ancestor` is read, though a date
        proves nothing."""
        sought = self._read(ancestor)
        if sought is None:
            return None
        since = sought[1] if dated else None
        seen, asked, unread = {commit}, [(0, 0, commit)], False
        while len(seen) <= self.STEPS:
            if not asked:
                return None if unread else False
            read = self._read(heapq.heappop(asked)[2])
            if read is None:
                unread = True
                continue
            if ancestor in read[0]:
                return True
            if since is not None and read[1] is not None and read[1] + self.SKEW < since:
                continue
            for parent in read[0]:
                if parent not in seen:
                    seen.add(parent)
                    of = self._read(parent)
                    heapq.heappush(asked, (0 if of is None or of[1] is None else -of[1], len(seen), parent))
        return None

    def _loose(self, commit: str) -> bytes | None:
        path = self.objects / commit[:2] / commit[2:]
        if not path.is_file():
            return None
        with path.open("rb") as file:
            kind, _, data = self._inflated(file, header=True).partition(b"\0")
        return data if kind.startswith(b"commit ") else None

    @staticmethod
    def _inflated(file: BinaryIO, header: bool) -> bytes:
        """What the compressed bytes at the place of `file` hold; with `header`, no more than its first empty line needs."""
        reader, parts, end = zlib.decompressobj(), [], b""
        while not reader.eof and (read := file.read(4096)):
            part = reader.decompress(read)
            parts.append(part)
            if header and b"\n\n" in end + part:
                break
            end = part[-1:] or end
        return b"".join(parts)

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
        """The commit a pack holds at the offset `at`, whose object names are of `size` bytes, its header at least; None for
        another object, or past `CHAIN` deltas."""
        deltas: list[bytes] = []
        while len(deltas) <= self.CHAIN:
            kind, base = self._opened(pack, index, at, size)
            if kind == self._COMMIT:
                data = self._inflated(pack, header=not deltas)
                for delta in reversed(deltas):
                    data = self._patched(data, delta)
                return data
            if base is None:
                return None
            deltas.append(self._inflated(pack, header=False))
            at = base
        return None

    def _opened(self, pack: BinaryIO, index: mmap.mmap, at: int, size: int) -> tuple[int, int | None]:
        """The kind of the entry at the offset `at`, and where the object stands that it is a delta of, None for no delta;
        `pack` is then at its compressed bytes."""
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
        return kind, base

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

Way = Generator[str, "Found | None", "str | None"]
"""A walk that yields the id of each object it reads and is sent the object, None where the store lacks it."""

T = TypeVar("T")
K = TypeVar("K")
V = TypeVar("V")

OBJECT_TYPES = frozenset({"blob", "tree", "commit", "tag"})
OBJECT_NAME = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})(?![0-9a-f])(?:\^\{(?:blob|tree|commit|tag)\}|\^[0-9]*|~[0-9]*)*"
                         r"(?::.*)?\Z", re.DOTALL)
"""A question the object reader is asked (ADR-29.2.1): a full object id, then any of `^{<type>}`, `^<n>` and `~<n>`,
then optionally `:<path>`. Never a ref name, `HEAD`, an abbreviated id or an index path: its answer depends only on
the objects the repository holds."""
_REVISION = re.compile(r"(?P<named>(?:@\{[^}]*\}|[^\^~:])+)(?P<way>.*)\Z", re.DOTALL)
"""A revision that a user writes: the name that it starts with, then the operators that lead from there."""
_SEARCH = "^{/"
"""What opens the operator `^{/<text>}`, which leads to the youngest commit whose message holds the text."""
_LAST_STEP = re.compile(r"(.*)(\^\{.*\}|[\^~][0-9]*)", re.DOTALL)
_FOUND_COMMIT = re.compile(rb"([0-9a-f]{40}|[0-9a-f]{64}) commit [0-9]+\n")
_PEELED = re.compile(r"\^\{(?:object)?\}")
_QUESTION = re.compile(r"(?P<oid>[0-9a-f]+)(?P<chain>[^:]*)(?::(?P<path>.*))?\Z", re.DOTALL)
_OPERATOR = re.compile(r"\^\{(\w+)\}|([\^~])([0-9]*)")
"""One operator of a question's chain: `^{<type>}`, or `^<n>` or `~<n>`."""
_SUBMODULE = 0o160000
_ID_LENGTHS = {40: hashlib.sha1, 64: hashlib.sha256}
READER_EXIT_SECONDS = 1.0
"""How long a reader whose input is closed is given to exit (ADR-29.2.2): one that exits with a status other than 0
within it fails the request; one still running then, having answered every question, is ended with every process it
started and the request's answer stands."""
INLINE_QUESTIONS_BYTES = 512
"""The most question bytes written on the asking thread: POSIX's least pipe buffer, which a pipe a reader has emptied
always takes whole. More are written by a thread of their own while the answers are read, so no exchange blocks on a
full pipe whatever its number of questions or the size of its answers."""


def _peeled(found: Found, kind: str) -> Generator[str, Found | None, tuple[Found | None, str | None]]:
    """The object of type `kind` that `found` is or leads to, a tag to what it names and a commit to its tree; else None,
    with the id that the store lacks, None where `found` leads to none."""
    while found[1] != kind:
        if found[1] != "tag" and (found[1], kind) != ("commit", "tree"):
            return None, None
        oid = found[2].partition(b"\n")[0].partition(b" ")[2].decode("ascii")
        below = yield oid
        if below is None:
            return None, oid
        found = below
    return found, None


def _tree_entry(tree: Found, name: bytes) -> tuple[int, str]:
    """The mode and the id of the entry `name` of `tree`; the mode 0 where it holds none."""
    data, size, at = tree[2], len(tree[0]) // 2, 0
    if b" " + name + b"\0" not in data:
        return 0, ""
    while at < len(data):
        space, end = data.index(b" ", at), data.index(b"\0", at)
        if data[space + 1:end] == name:
            return int(data[at:space], 8), data[end + 1:end + 1 + size].hex()
        at = end + 1 + size
    return 0, ""


def recorded_parents(commit: Found) -> list[str]:
    """The parents that `commit`'s own bytes name, whatever cuts the history (`Git.parents`)."""
    header = commit[2].partition(b"\n\n")[0]
    return [line[len(b"parent "):].decode("ascii") for line in header.split(b"\n") if line.startswith(b"parent ")]


def committed_at(commit: bytes) -> int:
    """The committer date of a commit's bytes as git reads it: 0 where its line holds none, or one of more digits
    than a number has (`number_of`)."""
    from .numbers import number_of

    found = _COMMITTER_DATE.search(commit.partition(b"\n\n")[0])
    return 0 if found is None else number_of(found.group(1)) or 0


def read_private(path: Path) -> bytes | None:
    """The bytes of `path`, a file of a git directory; None only where the system says that there is no such file, any
    other refusal to read it `E-GIT` (ADR-29.2.5)."""
    try:
        return read_bytes(path)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _refused(Diagnostic("E-GIT", str(path), "a file of the git directory cannot be read", "its bytes",
                                  str(exc), opened.repair(f"make it a file that you can read: {file_in_next(path.as_posix())}"))) from exc


def trust_store(path: Path) -> None:
    """For root, the Scope's store at `path` is root's or one that its `safe.directory` names (`cloneowner.store`)."""
    if opened.is_root():
        from . import cloneowner  # root's alone

        cloneowner.store(path)


def read_message(path: Path) -> bytes | None:
    """The bytes of `path`, a file in which git keeps the text of a commit not made yet; None where nothing stands there. The
    one reader of `SQUASH_MSG` and `MERGE_MSG`: it follows no link there and waits for no writer, and what is no ordinary
    file is refused (ADR-6.2)."""
    found = ""
    try:
        data = read_message_file(path)
    except FileNotFoundError:
        return None
    except OSError as exc:
        data, found = None, str(exc)
    if data is not None:
        return data
    try:
        mode = clonefiles.standing(path) if opened.is_root() else os.lstat(path).st_mode
        if not mode:  # it went since the first look
            return None
        found = _STANDING.get(stat.S_IFMT(mode), found or "a device")
    except FileNotFoundError:  # it went since the first look
        return None
    except OSError as exc:
        found = found or str(exc)
    raise _refused(Diagnostic("E-GIT", str(path), "a file of the git directory cannot be read", "its bytes", found,
                              opened.repair(f"make it a file that you can read: {file_in_next(path.as_posix())}")))


_STANDING = {stat.S_IFLNK: "a symbolic link", stat.S_IFDIR: "a folder", stat.S_IFIFO: "a named pipe",
             stat.S_IFSOCK: "a socket", stat.S_IFBLK: "a device", stat.S_IFCHR: "a device"}
"""What stands in the place of an ordinary file, as a refusal names it."""


@contextmanager
def scratch_directory() -> Iterator[str]:
    """A directory of its own under the temporary directory, named `SCRATCH_PREFIX`, deleted with everything under it
    when the block ends (`runtime.remove_tree`): its git processes, ended by then, may hold a file a moment longer on
    Windows, and git writes its objects read-only, which `tempfile.TemporaryDirectory` deletes once, refused."""
    import tempfile  # the engine's alone, as in `Git.run_within`

    scratch = tempfile.mkdtemp(prefix=SCRATCH_PREFIX, dir=environments.temporary_folder())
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


def _steps(way: str) -> list[str | None]:
    """The operators of `way`, in their order, split from the end as git splits them, since the text of a search can hold
    a brace; None first where it starts with none."""
    steps: list[str | None] = []
    while way:
        found = _LAST_STEP.fullmatch(way)
        way, step = ("", None) if found is None else found.groups()
        steps.insert(0, step)
    return steps


def _batchable(question: str) -> bool:
    """Whether one line of `git cat-file --batch` carries `question`: it reads a line up to its line feed and drops a
    trailing carriage return (ADR-29.2.1)."""
    return "\n" not in question and not question.endswith("\r")


def path_line(path: str) -> bool:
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


READER_NEXT = "see why git cannot read the objects of this clone, then send the request again: git fsck"


class ReaderFailed(TesseraError):
    """A request could not read what it needs of its git objects or refs: its object reader failed (ADR-29.2.2), `found`
    saying how, git's standard error quoted; or `refusal` says what cannot be read (ADR-29.2.5). Every later read of the
    request raises it again, and it replaces the request's answer (`serve`)."""

    def __init__(self, found: str, next_action: str = READER_NEXT, refusal: Diagnostic | None = None):
        super().__init__(refusal or Diagnostic(
            "E-GIT", "git cat-file", "a git cat-file --batch read failed",
            "every question answered in protocol, then exit status 0 within 1 s of its input being closed", found,
            next_action))
        self.found = found
        self.phase: str | None = None
        self.denied = False
        """Whether the system denied the file, which is no damage: `refusal` then answers a side effect too."""
        self.of_scope = False
        """Whether it is a Scope's store alone that was refused, once the effect of the request on its own Ledgers is done."""


def _refused(refusal: Diagnostic) -> ReaderFailed:
    """`refusal` as the failure of the request it is met in, recorded there, for its caller to raise."""
    failure = ReaderFailed(refusal.found, refusal=refusal)
    scope = _SCOPE.get()
    if scope is not None:
        scope.record(failure)
    return failure


def refused_read(refusal: TesseraError, of_scope: bool = False) -> ReaderFailed:
    """The refusal of a read as the failure of the request it is met in: a caller that catches it, to go on as if no file
    stood there, changes no answer."""
    failure = _refused(refusal.diagnostics[0])
    failure.denied, failure.of_scope = True, of_scope
    return failure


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

    def started(self, git: Git) -> _Reader | None:
        """The reader of `git`'s view that the request has started; None where it has none, or failed."""
        with self._lock:
            return None if self.closed or self.failed() is not None else self._readers.get(git.reader_key)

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


def reads_overlaid() -> bool:
    """Whether the caller reads refs that the clone does not hold (`overlaid`), as a plan does."""
    return _OVERLAY.get() is not None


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


class _Notice(Scope):
    """The scope of what serves a notice alone (`noticing`): it reads through a reader that the request has started, or
    through one of its own, and its failure is not the request's."""

    def __init__(self, request: Scope | None):
        super().__init__(None, None)
        self._request = request

    def memory(self) -> Memory:
        return super().memory() if self._request is None else self._request.memory()

    def reader(self, git: Git) -> _Reader:
        started = None if self._request is None else self._request.started(git)
        return super().reader(git) if started is None else started


def noticing(job: Callable[[], T], none: T) -> T:
    """`job`, a notice asked for once the command's act is done; `none` where git, or a file, refuses it: a number that was
    granted is told all the same (ADR-3.2.2)."""
    scope = _Notice(_SCOPE.get())
    token = _SCOPE.set(scope)
    try:
        found = job()
        return none if scope.failure is not None else found
    except (TesseraError, OSError):
        return none
    finally:
        _SCOPE.reset(token)
        scope.close()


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

        fd, self._stderr = tempfile.mkstemp(prefix=SCRATCH_PREFIX, dir=environments.temporary_folder())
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
        fields = header.split(" ")
        if header in (f"{question} missing", f"{question} ambiguous") or (
                len(fields) == 2 and fields[1] == "submodule" and _NAMED_ID.fullmatch(fields[0])):
            return None
        if not (len(fields) == 3 and len(fields[0]) in _ID_LENGTHS and all(c in "0123456789abcdef" for c in fields[0])
                and fields[1] in OBJECT_TYPES and fields[2].isascii() and fields[2].isdigit()):
            raise self._failed(f"git cat-file --batch answered {literal(question)} out of protocol: the header "
                               f"{literal(header)} is neither <id> <type> <size>, <question> missing, <question> ambiguous "
                               "nor <id> submodule")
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
        disowned = _disowned(self._proc.args[2], self.complaints())
        said = self._said()
        self._close_pipes()
        if disowned is not None:
            self._ended = True
            raise disowned
        try:
            lacked = self._git._lacking(_named_objects(said))[:1]
            refused = self._git._denied(lacked)
            refusal = refused.diagnostics[0] if refused is not None else self._git.advised(
                ReaderFailed(f"{reason}; {said}", self._git.repair(said, lacked)).diagnostics[0])
        except (TesseraError, SpawnRefused):
            refusal, refused = ReaderFailed(f"{reason}; {said}").diagnostics[0], None
        failure = ReaderFailed(refusal.found, refusal=refusal)
        failure.denied = refused is not None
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
            disowned = None if reason is None else _disowned(proc.args[2], self.complaints())
            said = self._said()
            self._close_pipes()
            told = said if said == NO_OUTPUT else "git wrote to its standard error"
            if reason is not None and disowned is None:
                self._scope.record(ReaderFailed(f"{reason}; {said}"))
            if late and _LATE_READERS:
                served = f" serving {self._scope.request}" if self._scope.request is not None else ""
                _LATE_READERS[0](f"git cat-file --batch{served} had not exited {READER_EXIT_SECONDS:g} s after its input "
                             f"was closed, having answered every question: ended with its processes, and the "
                             f"answer served; {told}")

    def complaints(self) -> str:
        """What git has printed on its standard error so far."""
        if self._stderr is None:
            return ""
        with open(self._stderr, "rb") as err:
            return err.read().decode("utf-8", "replace")

    def _said(self) -> str:
        """git's standard error, quoted once and its file deleted: `git said: ` and its lines joined by ` | `. The
        deletion waits as `runtime.remove` does: on Windows a git just ended with its Job object (`_end_tree`) can hold the
        file a moment longer (`PermissionError [WinError 32]`, hosted windows-2025, 2026-12-13)."""
        if self._stderr is None:
            return NO_OUTPUT
        path, self._stderr = self._stderr, None
        try:
            with open(path, "rb") as err:
                data = unrepeated(err.read())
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
