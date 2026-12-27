"""The audit of what a test reads of this repository: every test that reads a file of the repository outside `src/` and
`tests/`, or runs a process in it, carries the `reads_repository` mark, or it fails; one that reads nothing there but
scripts, of `SCRIPTS`, may carry `runs_scripts` in its place. A landing that changes no path of `src/` or of the harness
runs only marked tests (`tools/suite.py`): a changed document those marked `reads_repository`, a changed script those
of both marks. So the marks are what the selection trusts, and this audit is what keeps them true as tests change: the
selection cannot go stale silently.

A test reads the repository when, while it is set up, run or torn down, its process

  * opens a path (`open`, the event of `builtins.open`, `io.open` and `os.open`) or lists a directory (`os.listdir`,
    `os.scandir`, behind `Path.iterdir`, `glob` and `os.walk`) under a top-level entry the repository tracks, other
    than `src/` and `tests/`, or `.git` (the repository's own history), or the repository's root itself; or
  * starts a process (`subprocess.Popen`, `os.system`, `os.posix_spawn`) that works in the repository (`_runs_where`:
    a git whose working or `-C` directory is in it, `src/` and `tests/` included, since git finds the repository from
    there; any process started in a directory of the repository the test names; `tessr` or `python -m tessr` left in
    the directory pytest runs in), or whose arguments or environment name an audited path: `git clone <the
    repository>`, a script of `tools/` or `ci/`.

On Windows `subprocess.Popen` audits the command line it builds (`subprocess.list2cmdline`), one string, not the
argument list; the audit splits it back into the arguments by the rules that string was written for
(`windows_arguments`), so a process is judged on the same arguments on every system.

A process the test starts reads what it reads unseen; its working directory and its arguments are what the audit
sees, and a child started elsewhere on a clone of its own reads that clone, not the repository. Paths under `src/` and
`tests/`, and the files of `EXEMPT_FILES`, are exempt: a change there selects every test. A compiled file under
`__pycache__/` is judged as its source. An entry the repository does not track (a `.venv/`) is not the repository's.

What a test is charged with: its own setup, call and teardown; every fixture of wider scope it uses that read the
repository while it was set up (a module's clone of the repository, built once by its first test, is read by every
test that uses it); and what its module read while it was imported, or imports of the repository (a scorer of
`tools/measure/`), whichever test module imported it first. The mark is checked on the test
(a class's or a module's `pytestmark` counting); a test charged and unmarked fails at its teardown, naming what it
read.

A test that takes an earlier build out of the repository's history reads `src/` as it was, which no landing changes: its
helper says so (`of_past_sources`), and is not charged.

Two kinds of event are not reads of the repository: the import system's listing of each directory of `sys.path`, the
working directory among them (a module it then loads is opened, and that open is audited); and a relative path opened
or listed by the standard library's walks over directory descriptors (`shutil.rmtree`, `os.fwalk`), relative to a
directory the event does not name.

A path named from an open folder (`os.open(…, dir_fd=…)`) is judged by the folder's own path, which the event does not
carry: `os.open` is wrapped with the hook, to say it. Where the folder is not known, the path is judged from the working
directory.

The hook is Python's audit hook (PEP 578), installed once per process at configuration and never removed: outside a
test, a fixture or a module's import it records nothing."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import types
from collections.abc import Callable, Generator
from functools import wraps
from pathlib import Path

import pytest

MARK = "reads_repository"
SCRIPTS_MARK = "runs_scripts"
SCRIPTS = frozenset({"tools", "ci"})
"""The top-level directories of the repository's scripts (`tools/suite.py`'s `SCRIPT_PREFIXES`)."""
REPO = Path(__file__).resolve().parents[2]
EXEMPT = frozenset({"src", "tests"})
"""The top-level directories whose change selects every test (`tools/suite.py`), so whose reads the mark need not
cover."""
EXEMPT_FILES = frozenset({"pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg", "conftest.py",
                          ".github/test-requirements.txt", "tools/suite.py"})
"""The files whose change selects every test too (`tools/suite.py`'s `EVERYTHING_FILES`): pytest's configuration and
the test tools' pins."""
COMMAND_SECONDS = 60
"""The bound on the one git this module runs, at configuration: a listing of the index."""
SHOWN = 3
"""How many of a test's reads its failure names; the first ones, in the order they happened."""

GIT_VALUED = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"})
"""git's options that take their value as the next argument, before the command."""
UNSET_UP = frozenset({"init", "clone", "version", "help"})
"""The git commands that find no repository from their working directory: `git init <dir>`, `git clone <from> <to>`
(whose arguments are audited)."""
UNREAD_ENVIRONMENT = frozenset({"PWD", "OLDPWD", "GITHUB_WORKSPACE", "TESSR_BUILD"})
"""The variables a process inherits that name a directory without making the process read it: the shell's working
directories, and the checkout a GitHub-hosted runner names in every step's environment. Neither `src/` nor `ci/`
reads that one; its one reader, `tools/measure/ci_clone_measure.sh`, is a script of `tools/`, whose run the audit
charges by its arguments. `TESSR_BUILD` names the checkout whose `src/` the action's validator runs
(`ci/validator.py`), and nothing else of it is read."""

_ROOT = str(REPO)
_STDLIB = os.path.dirname(os.__file__)
_TESTS = str(REPO / "tests") + os.sep
_ENDS = frozenset(f" \t\n'\"={os.pathsep}")
"""The characters that end a path written inside an argument or an environment value."""
_entries: frozenset[str] = frozenset()
"""The repository's tracked top-level entries outside `EXEMPT`, and `.git`: read at configuration."""



class Read(str):
    """A read as a failure names it, and the mark it asks for: `SCRIPTS_MARK` for a script's, else `MARK`."""

    mark: str

    def __new__(cls, text: str, mark: str) -> Read:
        read = super().__new__(cls, text)
        read.mark = mark
        return read


_sink: list[Read] | None = None
"""Where a read is recorded now: the reads of the test, fixture or module being run, or None outside them."""


def tracked_entries() -> frozenset[str]:
    """The top-level entries of the repository's index, `.git` added; `src/` and `tests/` left out."""
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, check=True, capture_output=True,
                            timeout=COMMAND_SECONDS).stdout
    names = {os.fsdecode(path).split("/", 1)[0] for path in listed.split(b"\0") if path}
    return frozenset((names | {".git"}) - EXEMPT)


def _named(path: str) -> str | None:
    """The mark a read of `path`, absolute, asks for: `path` is the repository's root or lies under one of its audited
    entries. None for any other."""
    if not path.startswith(_ROOT):
        return None
    tail = path[len(_ROOT):]
    if tail in ("", os.sep):
        return MARK
    if tail[0] != os.sep:
        return None
    relative = tail[1:].replace(os.sep, "/")
    directory, _, name = relative.rpartition("/")
    if directory == "__pycache__" or directory.endswith("/__pycache__"):
        relative = f"{directory.removesuffix('__pycache__')}{name.split('.', 1)[0]}.py"
    top = relative.split("/", 1)[0]
    if top not in _entries or relative in EXEMPT_FILES:
        return None
    return SCRIPTS_MARK if top in SCRIPTS else MARK


def _within(path: str) -> bool:
    """Whether `path`, absolute, is the repository's root or anything under it."""
    return path == _ROOT or path.startswith(_ROOT + os.sep)


def _text(value: object) -> str | None:
    if isinstance(value, (str, bytes, os.PathLike)):
        return os.fsdecode(value)
    return None


def _mentions(value: str) -> str | None:
    """The mark asked for by the audited paths of the repository that `value`, an argument or an environment value,
    names anywhere in it, `--git-dir=<the repository>/.git` as well as `<the repository>`: `MARK` when one of them does.
    None when it names none."""
    found = None
    start = value.find(_ROOT)
    while start != -1:
        rest = value[start + len(_ROOT):]
        if rest == "" or not (rest[0] == os.sep or rest[0].isalnum() or rest[0] in "._-"):
            return MARK
        end = next((index for index, char in enumerate(rest) if char in _ENDS), len(rest))
        asked = _named(_ROOT + rest[:end])
        if asked == MARK:
            return MARK
        found = found or asked
        start = value.find(_ROOT, start + 1)
    return found


def _absolute(path: str) -> str | None:
    """`path` made absolute against this process's working directory; None when that directory is gone, since an audit
    hook that raises would fail the operation it audits."""
    try:
        return os.path.abspath(path)
    except OSError:
        return None


def _runs_where(argv: list[str], where: str, inherited: bool) -> bool:
    """Whether the process `argv`, started in `where`, works in the repository. A git works in its `-C` directories,
    resolved against `where` in turn, and reads no repository when it runs no command (`git --list-cmds=…`) or one of
    `UNSET_UP`. Any process the test starts in a directory it names works there. A process that inherits this
    process's working directory (the repository, where pytest runs) works there when it is `tessr` or an interpreter
    running a module that finds a repository from its directory (`-m tessr`, `-m pytest`); any other (`bash -c`,
    `ps`, `python -c`) is judged on its arguments, so a test need not name a directory for a process that reads
    none."""
    program = os.path.basename(argv[0]) if argv else ""
    if program in ("git", "git.exe"):
        given, command, rest = [], None, iter(argv[1:])
        for arg in rest:
            if arg in GIT_VALUED:
                value = next(rest, "")
                given += [value] if arg == "-C" else []
            elif not arg.startswith("-"):
                command = arg
                break
        if command is None or command in UNSET_UP:
            return False
        for directory in given:
            where = _absolute(os.path.join(where, directory)) or ""
        return _within(where)
    if not _within(where):
        return False
    if not inherited or program in ("tessr", "tessr.exe"):
        return True
    if program.startswith("python") or argv[:1] == [sys.executable]:
        modules = [argv[index + 1] for index in range(len(argv) - 1) if argv[index] == "-m"]
        return modules[:1] in (["tessr"], ["pytest"])
    return False


def windows_arguments(line: str) -> list[str]:
    """The arguments of `line`, a Windows command line, as the C runtime of the process it starts splits it: the
    inverse of `subprocess.list2cmdline`. Unquoted spaces and tabs separate arguments; a double quote opens or closes
    a quoted run; backslashes are literal unless a double quote follows them, when each pair of them is one backslash
    and an odd one left over makes that quote literal."""
    arguments: list[str] = []
    current: list[str] = []
    quoted = started = False
    index = 0
    while index < len(line):
        char = line[index]
        if char == "\\":
            end = index
            while end < len(line) and line[end] == "\\":
                end += 1
            count = end - index
            if end < len(line) and line[end] == '"':
                current.append("\\" * (count // 2))
                if count % 2:
                    current.append('"')
                    end += 1
            else:
                current.append("\\" * count)
            index, started = end, True
        elif char == '"':
            quoted, started, index = not quoted, True, index + 1
        elif char in " \t" and not quoted:
            if started:
                arguments.append("".join(current))
                current, started = [], False
            index += 1
        else:
            current.append(char)
            index, started = index + 1, True
    if started:
        arguments.append("".join(current))
    return arguments


def _process(cwd: object, argv: object, env: object) -> Read | None:
    """The read a process makes as its working directory, its arguments and its environment show it: the first that asks
    for `MARK`, else the first."""
    where = _absolute(_text(cwd) or ".")
    if where is None:
        return None
    arguments = [_text(arg) or repr(arg) for arg in argv] if isinstance(argv, (list, tuple)) else [_text(argv) or ""]
    shown = " ".join(arguments)
    if _runs_where(arguments if isinstance(argv, (list, tuple)) else [], where, cwd is None):
        return Read(f"ran `{shown}` in {where}", MARK)
    found = None
    for arg in argv if isinstance(argv, (list, tuple)) else [argv]:
        text = _text(arg)
        asked = None if text is None else _mentions(text)
        if asked is not None and (found is None or asked == MARK != found.mark):
            found = Read(f"ran `{shown}`, which names {text}", asked)
    if isinstance(env, dict):
        for name, value in env.items():
            if _text(name) in UNREAD_ENVIRONMENT:
                continue
            text = _text(value)
            asked = None if text is None else _mentions(text)
            if asked is not None and (found is None or asked == MARK != found.mark):
                found = Read(f"ran `{shown}` with {_text(name)}={text}", asked)
    return found


def _importing(frame: types.FrameType | None) -> bool:
    """Whether a directory is listed by the import system, which lists each directory of `sys.path` (the working
    directory, the repository, among them) to find a module or a distribution: a module it then loads is opened, and
    that open is audited."""
    filename = frame.f_code.co_filename if frame is not None else ""
    return filename.startswith("<frozen importlib") or f"importlib{os.sep}metadata" in filename


def _walking(frame: types.FrameType | None) -> bool:
    """Whether a relative path is opened or listed by the standard library's walks over directory descriptors
    (`shutil.rmtree`, `os.fwalk`), whose paths are relative to a directory the event does not carry, not to the
    working directory: the walk's top was audited when it was opened."""
    filename = frame.f_code.co_filename if frame is not None else ""
    return os.path.dirname(filename) == _STDLIB and os.path.basename(filename) in ("shutil.py", "os.py")


class _Opening(threading.local):
    """What this thread opens: the true path of the file that `os.open` is asked for from an open folder, None for any other;
    and the last relative path that `open` was asked for, with the read recorded for it. Given an `opener`, `open` audits
    that path before the opener names the folder."""

    path: str | None = None
    named: tuple[str, Read] | None = None


_opening = _Opening()


def _folder_path(folder: int) -> str | None:
    """Where the open folder `folder` stands, None where the system does not say."""
    try:
        if sys.platform == "darwin":
            import fcntl
            return os.fsdecode(fcntl.fcntl(folder, fcntl.F_GETPATH, bytes(1024)).split(b"\0")[0])
        return os.readlink(f"/proc/self/fd/{folder}")
    except OSError:
        return None


def _telling(real: Callable[..., int]) -> Callable[..., int]:
    """`os.open`, which tells the audit the true path of a file named from an open folder."""
    @wraps(real)
    def opened(path, flags, mode=0o777, *, dir_fd=None):
        if _sink is None or dir_fd is None:
            return real(path, flags, mode, dir_fd=dir_fd)
        name, folder = _text(path), _folder_path(dir_fd)
        if name is not None and folder is not None and not os.path.isabs(name):
            _opening.path = os.path.normpath(os.path.join(folder, name))
        try:
            return real(path, flags, mode, dir_fd=dir_fd)
        finally:
            _opening.path = None
    return opened


def _caller() -> types.FrameType | None:
    """The frame that made the audited call, that of `_telling` passed over."""
    frame = sys._getframe(2)
    return frame.f_back if frame.f_code.co_filename == __file__ else frame


def _audit(event: str, args: tuple) -> None:
    sink = _sink
    if sink is None:
        return
    found = None
    if event in ("os.listdir", "os.scandir") and _importing(sys._getframe(1)):
        return
    if event == "open" or event in ("os.listdir", "os.scandir"):
        path = _text(args[0]) if args else None
        if event != "open" and args and args[0] is None:
            path = "."
        given, _opening.named = _opening.named, None
        if event == "open" and _opening.path is not None:
            if given is not None and given[0] == path and given[1] in sink:
                sink.remove(given[1])  # judged from the working directory, before its opener named the folder
            path = _opening.path
        relative = path
        if path is not None and not os.path.isabs(path):
            if _walking(_caller()):
                return
            path = _absolute(path)
        elif path is not None and ".." in path:
            path = os.path.normpath(path)
        asked = None if path is None else _named(path)
        if asked is not None:
            found = Read(f"{'opened' if event == 'open' else 'listed'} {path}", asked)
            if event == "open" and args[1] is not None and relative != path:
                _opening.named = relative, found
    elif event == "subprocess.Popen":
        found = _process(args[2], windows_arguments(args[1]) if isinstance(args[1], str) else args[1], args[3])
    elif event == "os.posix_spawn":
        found = _process(None, args[1], args[2])
    elif event == "os.system":
        found = _process(None, args[0], None)
    if found is not None and (len(sink) < 100 or found.mark == MARK and all(read.mark != MARK for read in sink)):
        sink.append(found)


class _Recording:
    """Records into `reads` while it is entered; restores the sink it found."""

    def __init__(self, reads: list[Read] | None) -> None:
        self.reads = reads

    def __enter__(self) -> list[Read] | None:
        global _sink
        self.outer, _sink = _sink, self.reads
        return self.reads

    def __exit__(self, *exc) -> None:
        global _sink
        _sink = self.outer


def of_past_sources() -> _Recording:
    """Entered around the git of a helper that reads `src/` out of a commit of the repository's history, and nothing
    else of it: what it reads is not charged, as a read of `src/` is not."""
    return _Recording(None)


_FIXTURE_READS: dict[int, list[Read]] = {}
"""The reads of each fixture of wider scope than a function, by the identity of its definition, while it was set up."""
_MODULE_READS: dict[str, list[Read]] = {}
"""The reads of each test module while it was imported, and what it imports of the repository, by its path."""
_TEST_READS = pytest.StashKey[list[Read]]()


def pytest_configure(config: pytest.Config) -> None:
    global _entries
    config.addinivalue_line("markers", f"{MARK}: the test reads this repository outside src/ and tests/ "
                                       "(tests/support/reads.py); a landing that changes only such paths runs these")
    config.addinivalue_line("markers", f"{SCRIPTS_MARK}: the test reads scripts of tools/ or ci/ and nothing else of "
                                       "this repository outside src/ and tests/ (tests/support/reads.py); a landing "
                                       "that changes such a script runs these")
    if not _entries:
        _entries = tracked_entries()
        sys.addaudithook(_audit)
        from_a_folder = os.open in os.supports_dir_fd
        os.open = _telling(os.open)
        if from_a_folder:
            os.supports_dir_fd.add(os.open)


def _imported(module: types.ModuleType) -> list[Read]:
    """The audited files of the repository that `module` reaches through what its namespace holds: a module, or an
    object defined in one, whose file is the repository's, followed through the repository's own modules (the
    harness's modules followed, the package's not). A second test module importing a module of `tools/` reads nothing when it does, the first
    having loaded it; this names it all the same."""
    seen: set[str] = set()
    found: list[Read] = []
    pending = [module]
    while pending:
        current = pending.pop()
        for value in list(vars(current).values()):
            held = value if isinstance(value, types.ModuleType) else sys.modules.get(getattr(value, "__module__", None)
                                                                                    or "")
            path = getattr(held, "__file__", None)
            if not isinstance(path, str) or path in seen or not _within(path):
                continue
            seen.add(path)
            asked = _named(path)
            if asked is not None:
                found.append(Read(f"imported {path}", asked))
                pending.append(held)
            elif path.startswith(_TESTS):
                pending.append(held)
    return found


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector: pytest.Collector) -> Generator[None, pytest.CollectReport,
                                                                         pytest.CollectReport]:
    """What a test module reads while it is imported, and the repository's files it imports, are charged to each of
    its tests."""
    if not isinstance(collector, pytest.Module):
        return (yield)
    with _Recording([]) as reads:
        report = yield
    if report.passed:
        reads.extend(Read(f"while its module was imported, {read}", read.mark) for read in _imported(collector.obj))
        if reads:
            _MODULE_READS[str(collector.path)] = reads
    return report


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef: pytest.FixtureDef, request: pytest.FixtureRequest) -> Generator[None, object,
                                                                                                    object]:
    if fixturedef.scope == "function":
        return (yield)
    with _Recording([]) as reads:
        try:
            return (yield)
        finally:
            if reads:
                _FIXTURE_READS[id(fixturedef)] = reads


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item: pytest.Item) -> Generator[None, object, object]:
    item.stash[_TEST_READS] = []
    with _Recording(item.stash[_TEST_READS]):
        return (yield)


def _charged(item: pytest.Item) -> list[Read]:
    reads = list(item.stash.get(_TEST_READS, []))
    reads.extend(_MODULE_READS.get(str(item.path), ()))
    info = getattr(item, "_fixtureinfo", None)
    for definitions in (info.name2fixturedefs.values() if info is not None else ()):
        for definition in definitions:
            reads.extend(Read(f"through its fixture `{definition.argname}`, {read}", read.mark)
                         for read in _FIXTURE_READS.get(id(definition), ()))
    return reads


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Generator[None, pytest.TestReport,
                                                                                     pytest.TestReport]:
    report = yield
    if call.when != "teardown" or item.get_closest_marker(MARK) is not None:
        return report
    reads = _charged(item)
    documents = [read for read in reads if read.mark == MARK]
    if item.get_closest_marker(SCRIPTS_MARK) is not None:
        reads = documents
    if reads and report.passed:
        mark, changed = (MARK, "documents") if documents else (SCRIPTS_MARK, "scripts")
        reads = documents or reads
        report.outcome = "failed"
        report.longrepr = (f"{item.nodeid} reads this repository outside src/ and tests/ and is not marked "
                           f"`@pytest.mark.{mark}` (tests/support/reads.py): a landing that changes only {changed} "
                           f"would not run it. It {'; '.join(reads[:SHOWN])}"
                           + (f"; and {len(reads) - SHOWN} more" if len(reads) > SHOWN else ""))
    return report
