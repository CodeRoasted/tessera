"""The environment of a command (ADR-3.2.2): the variables and the working tree a request brings, in which the engine runs
every git and program for it, and what the engine remembers for it alone."""
from __future__ import annotations

import contextvars
import hashlib
import os
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generic, TypeVar

T = TypeVar("T")

AUTHOR_DATE = "GIT_AUTHOR_DATE"
SHELL_S_OWN = frozenset({"PWD", "OLDPWD", "SHLVL", "_"})
LEFT_OUT = SHELL_S_OWN | {"GIT_COMMITTER_DATE", "GIT_INDEX_FILE"}
"""What a client never sends: a shell changes the first four at each step, Tessera's commits have a date of their own,
and a request names its index in `index_file`."""
TEMPORARY = ("TMPDIR", "TEMP", "TMP")


class Unnamed(Exception):
    """A git, or a read of a caller's variable, asked for in an engine that serves, for no command's environment."""

    def __init__(self) -> None:
        super().__init__("no command's environment is named")


def digest(variables: dict[str, str], worktree: str) -> bytes:
    """What two environments are compared by: every name and value, in order, and the working tree."""
    whole = hashlib.sha256()
    for part in (worktree, *(text for name in sorted(variables) for text in (name, variables[name]))):
        data = part.encode("utf-8", "surrogatepass")
        whole.update(len(data).to_bytes(8, "big") + data)
    return whole.digest()


class Environment:
    """One command's environment. Its variables are held while a request of it is at work (`held`) and dropped with the
    last one; `kept`, what the engine remembers for it, stays."""

    def __init__(self, identity: bytes, worktree: str, git_dir: str | None = None):
        self.identity = identity
        self.worktree = worktree
        self.git_dir = git_dir
        """The git directory of the engine that serves the command; None in a process that serves none."""
        self.kept: dict[Any, Any] = {}
        self._variables: dict[str, str] | None = None
        self._uses = 0
        self._lock = threading.Lock()

    def __repr__(self) -> str:
        return f"<environment of {self.worktree}>"

    @property
    def variables(self) -> dict[str, str]:
        found = self._variables
        if found is None:
            raise Unnamed()
        return found

    @property
    def at_work(self) -> bool:
        return self._uses > 0

    def hold(self, variables: dict[str, str]) -> None:
        with self._lock:
            self._variables = variables
            self._uses += 1

    def let_go(self) -> None:
        with self._lock:
            self._uses -= 1
            if self._uses == 0:
                self._variables = None


class _Process(Environment):
    """This process's own environment, that of a client and of an engine that does not serve yet."""

    def __init__(self) -> None:
        super().__init__(b"", "")
        self.read: Callable[[], dict[str, str]] = dict
        """The process's own variables, which `gitio` reads for the gits of a client."""

    @property
    def variables(self) -> dict[str, str]:
        if _SERVING.is_set():
            raise Unnamed()
        return self.read()


class Caller:
    """Who asks: a request's environment, and the author's date it brought, which is no part of it."""

    def __init__(self, environment: Environment, variables: dict[str, str], author_date: str | None = None):
        self.environment = environment
        self.variables = variables
        self.author_date = author_date
        self.tree: Any = None
        """The working tree of root's command, the `opened.Folder` that names what it writes there."""

    def of(self, environment: Environment) -> "Caller":
        """The same request, of the environment the engine remembers in place of an equal one."""
        same = Caller(environment, self.variables, self.author_date)
        same.tree = self.tree
        return same

    @contextmanager
    def asking(self) -> Iterator[None]:
        """This caller's environment is the one of what runs on this thread, its variables held."""
        self.environment.hold(self.variables)
        token = _CALLER.set(self)
        try:
            yield
        finally:
            _CALLER.reset(token)
            self.environment.let_go()


def carried(run: Callable[[], None]) -> Callable[[], None]:
    """`run`, for another thread: in the environment that asks now, whose variables are held from now until it ends."""
    asking = caller()
    if asking is None:
        return run
    asking.environment.hold(asking.variables)

    def held() -> None:
        try:
            with asking.asking():
                run()
        finally:
            asking.environment.let_go()

    return held


_SERVING, _STARTING = threading.Event(), threading.Event()
PROCESS = _Process()
_CALLER: contextvars.ContextVar[Caller | None] = contextvars.ContextVar("tessr_caller", default=None)


def serve_callers(serving: bool) -> None:
    """From here on, this process runs nothing in its own environment; or, its serving ended, does again."""
    _STARTING.clear()
    _SERVING.set() if serving else _SERVING.clear()


def start_engine() -> None:
    """This process is an engine that has no caller yet: what refuses a command is for its first request to say."""
    _STARTING.set()


def starting() -> bool:
    return _STARTING.is_set()


def serving() -> bool:
    return _SERVING.is_set()


def caller() -> Caller | None:
    return _CALLER.get()


def current() -> Environment:
    asking = _CALLER.get()
    return PROCESS if asking is None else asking.environment


def author_date() -> str | None:
    asking = _CALLER.get()
    return None if asking is None else asking.author_date


def expanded(path: str) -> Path:
    """`path`, a leading `~` read as the caller's home folder, never the engine's."""
    if path != "~" and not path.startswith(("~/", "~" + os.sep)):
        return Path(path)
    home = current().variables.get("USERPROFILE" if os.name == "nt" else "HOME")
    if not home and os.name != "nt":
        import pwd

        home = pwd.getpwuid(os.geteuid()).pw_dir
    return Path(home + path[1:]) if home else Path(path)


def temporary_folder() -> str:
    """Where a request's scratch files go: the first folder its variables name that this process can write in, else the
    system's. For root, the system's first: a variable can name another account's folder (ADR-3.2.2). Root's holds no link,
    as each path that root's process compares: macOS names `/private/tmp` by the link `/tmp`."""
    if os.name != "nt" and os.geteuid() == 0:
        return os.path.realpath(_first_writable(system_temporary_folder()))
    return _first_writable()


def _first_writable(system: str | None = None) -> str:
    if system is not None and _writable(system):
        return system
    variables = current().variables
    for name in TEMPORARY:
        folder = variables.get(name)
        if folder and os.path.isabs(folder) and _writable(folder):
            return folder
    return system_temporary_folder()


def may(path: str | os.PathLike[str], way: int) -> bool:
    """Whether the system lets this process use `path` in that way. `os.access` alone asks it of the real account, which is not
    the one that a setuid program runs as."""
    return os.access(path, way, effective_ids=os.access in os.supports_effective_ids)


def _writable(folder: str) -> bool:
    """Whether the account this process acts as, its effective one, may make a file in `folder`."""
    return os.path.isdir(folder) and may(folder, os.W_OK | os.X_OK)


def system_temporary_folder() -> str:
    """The system's temporary folder, whatever a variable says: what outlives a request goes there."""
    folders = ("C:\\Windows\\Temp", "C:\\Temp") if os.name == "nt" else ("/tmp", "/var/tmp")
    return next(filter(_writable, folders), folders[0])


def sent(own: Mapping[str, str], worktree: str, git_dir: str) -> dict[str, Any]:
    """The two fields a request brings (UGD-21.4.3): the variables `own` of this process and its working tree. `GIT_DIR` and
    `GIT_WORK_TREE` name the folders that git found, each only where the caller sets it: a repair line names what the
    caller's shell holds (ADR-29.2.5)."""
    variables = {name: value for name, value in own.items() if name not in LEFT_OUT}
    found = {"GIT_DIR": git_dir, "GIT_WORK_TREE": worktree}
    variables.update({name: folder for name, folder in found.items() if name in variables})
    return {"environment": variables, "worktree": worktree}


def tied(variables: Mapping[str, str], worktree: str, git_dir: str) -> dict[str, str]:
    """`variables` for a git or an engine: both of `GIT_DIR` and `GIT_WORK_TREE` where one is set, since a git that starts in
    the folder of the second alone finds no git directory (ADR-3.2.2)."""
    both = {"GIT_DIR": git_dir, "GIT_WORK_TREE": worktree}
    return {**variables, **both} if any(name in variables for name in both) else dict(variables)


def in_utf8() -> None:
    """Start this command again in Python's UTF-8 mode, in the same process and by the command line that started it,
    where this Python reads names in another encoding: before it reads an argument or its input (ADR-3.2.2)."""
    if os.name != "nt" and sys.getfilesystemencoding().lower() not in ("utf-8", "utf8"):
        os.execv(sys.executable, [sys.executable, "-X", "utf8", *sys.orig_argv[1:]])


class Remembered(MutableMapping, Generic[T]):
    """A mapping of what this process remembers, one for each environment: a command finds what a command of its own
    environment left there, and nothing else."""

    def __init__(self, name: str, make: Callable[[], Any]):
        self._name, self._make = name, make

    def here(self) -> Any:
        kept = current().kept
        found = kept.get(self._name)
        return found if found is not None else kept.setdefault(self._name, self._make())

    def __getitem__(self, key: Any) -> Any:
        return self.here()[key]

    def __setitem__(self, key: Any, value: Any) -> None:
        self.here()[key] = value

    def __delitem__(self, key: Any) -> None:
        del self.here()[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self.here())

    def __len__(self) -> int:
        return len(self.here())

    def keep(self, key: Any, value: Any) -> Any:
        return self.here().keep(key, value)


class Pauses:
    """What no command of one environment tries again before an instant of the monotonic clock. A pause outlives its
    environment's memory, and ends by itself: it is held by the environment's digest, with no value of a variable."""

    def __init__(self) -> None:
        self._until: dict[tuple[bytes, Any], tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def begin(self, what: Any, now: float, until: float, why: Any = None) -> None:
        with self._lock:
            self._until = {key: held for key, held in self._until.items() if held[0] > now}
            self._until[(current().identity, what)] = (until, why)

    def end(self, what: Any) -> None:
        with self._lock:
            self._until.pop((current().identity, what), None)

    def forget(self, ended: Callable[[Any], bool]) -> None:
        """Every environment's pause of what `ended` says is no more."""
        with self._lock:
            for key in [key for key in self._until if ended(key[1])]:
                self._until.pop(key)

    def held(self, what: Any, now: float) -> tuple[float, Any] | None:
        with self._lock:
            found = self._until.get((current().identity, what))
        return found if found is not None and now < found[0] else None


PAUSES = Pauses()
