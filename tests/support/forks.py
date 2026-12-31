"""Commands and engines forked from a process that has imported their modules already.

Most of the seconds of a `tessr` that a test runs, and of the engine it starts, go in starting Python and importing the
same modules. On Linux each process that runs tests keeps `SEEDS` servers for each line that starts Python (`-m tessr`,
and the engine's, its flags included), asked in turn. A server is Python started by that line's own flags; it imports what
that line's module imports, runs none of it, and forks for each process asked of it. The child takes what a new process
is given: the arguments, the environment, the folder, the umask, the descriptors, the session. Then it imports the
harness's `sitecustomize`, runs the module as `python -m` does, and ends as Python ends.

`Popen` is `subprocess.Popen`, whose process is forked when a real start would begin in the same state, and started
for real otherwise (`fits`): a test that changes what Python reads as it starts gets a real start without asking for it.
A test whose verdict reads the start itself, its time or its memory, carries the mark `real_start`, or `slow`.
`TESSERA_TESTS_REAL_STARTS=1` starts every process for real.

tests/harness/test_forks.py compares the state of a forked process with a real one's, and holds what a fork would hide:
a module of `src/tessr` that reads its environment, its folder or its process's number as it is imported.

This file is also the server's program: it imports nothing that `tessr` does not."""

from __future__ import annotations

import importlib.machinery
import itertools
import json
import os
import socket
import stat
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager

START_READS = ("PYTHON", "LD_", "LC_", "GLIBC_", "MALLOC_", "COVERAGE")
"""The first letters of the variables that Python, the C library or the linker reads as a process starts."""
START_READS_NAMED = frozenset({"LANG", "LANGUAGE", "TZ"})
INHERITED = ("Uid", "Gid", "Groups", "SigBlk", "SigIgn", "CapEff", "CapBnd", "NoNewPrivs", "Seccomp", "Cpus_allowed")
"""The fields of `/proc/<pid>/status` that a process hands on to those it starts."""
IMPORTS = {"tessr": "tessr.doors.cli", "tessr.engine.engine": "tessr.engine.engine"}
"""What the module of each line imports: `tessr`'s `__main__` the CLI alone, and the engine's own, run again."""

ROOM = 16384
"""The bytes that a server's own command line holds, over which each child writes its own (`_named`)."""

SEEDS = 4
"""The servers of one line. Python draws its hash seed as it starts and hashes by it the names of every module it imports,
so a fork cannot take a seed of its own: it has its server's. Four commands in a row, or four engines, have four."""

SERVERS: list[dict] = []
"""The servers this process may ask, by line, `each` the process and the socket of every one: both lines in a process
that runs tests, the engine's in a forked command, none in an engine."""
TURNS = itertools.count()
"""Which of a line's servers is asked next. An engine takes the turn of the command that starts it."""


def _exactly(sock: socket.socket, size: int) -> bytes:
    data = b""
    while len(data) < size:
        more = sock.recv(size - len(data))
        if not more:
            raise EOFError("the process that forks has ended")
        data += more
    return data


def _status(pid: int | str) -> dict[str, str]:
    with open(f"/proc/{pid}/status", encoding="utf-8", errors="replace") as file:
        return dict(line.rstrip("\n").split(":\t", 1) for line in file if ":\t" in line)


def _limits(pid: int | str) -> str:
    with open(f"/proc/{pid}/limits", encoding="utf-8") as file:
        return file.read()


def _start_reads(env: dict[str, str]) -> dict[str, str]:
    return {name: value for name, value in env.items()
            if name != "PYTHONPATH" and (name.startswith(START_READS) or name in START_READS_NAMED)}


def _holds_a_module(folder: str, but: str = "") -> bool:
    """Whether Python, with `folder` first on its path, could import a module of it in the place of another's: a file or a
    package, in any form Python imports. `but` is one it holds."""
    suffixes = tuple(importlib.machinery.all_suffixes())
    try:
        with os.scandir(folder) as entries:
            return any(entry.name == "tessr" or entry.name.endswith(suffixes) or (
                entry.name.isidentifier() and any(os.path.exists(f"{entry.path}/__init__{one}") for one in suffixes))
                for entry in entries if entry.name != but)
    except OSError:
        return True


def fits(server: dict, args: list[str], cwd: str, env: dict[str, str], streams: list[int]) -> bool:
    """Whether `args`, started for real in `cwd` and `env` on `streams`, would begin in the state that a child of
    `server` begins in."""
    if args[:len(server["line"])] != server["line"] or sum(len(os.fsencode(one)) + 1 for one in args) > ROOM:
        return False
    first, _, rest = env.get("PYTHONPATH", "").partition(os.pathsep)
    try:
        with open(os.path.join(first, "sitecustomize.py"), encoding="utf-8") as file:
            shim = file.read()
    except OSError:
        return False
    its_pid = server["each"][0][0]
    mine, its = _status("thread-self"), _status(its_pid)
    return (rest == server["src"] and shim == server["shim"] and _start_reads(env) == server["reads"]
            and [stat.S_IFMT(os.fstat(fd).st_mode) for fd in streams] == server["streams"]
            and all(mine.get(field) == its.get(field) for field in INHERITED)
            and _limits("self") == _limits(its_pid)
            and os.getpriority(os.PRIO_PROCESS, 0) == os.getpriority(os.PRIO_PROCESS, its_pid)
            and not _holds_a_module(first, but="sitecustomize.py")
            and os.access(cwd, os.X_OK) and ("-P" in server["line"] or not _holds_a_module(cwd)))


class Popen(subprocess.Popen):
    """`subprocess.Popen`, its process forked by one of `SERVERS` that `fits`."""

    _forked: socket.socket | None = None
    """The connection on which a forked process's status comes when it ends: the server is its parent."""
    _server = 0
    """The server's number."""

    def _execute_child(self, args, executable, preexec_fn, close_fds, pass_fds, cwd, env, startupinfo, creationflags,
                       shell, p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, restore_signals, gid, gids, uid,
                       umask, start_new_session, process_group):
        streams = [p2cread, c2pwrite, errwrite]
        plain = (isinstance(args, list) and executable is None and preexec_fn is None and close_fds and not shell
                 and cwd is not None and env is not None and -1 not in streams and restore_signals and umask < 0
                 and gid is None and gids is None and uid is None and process_group == -1)
        server = next((one for one in SERVERS if plain and fits(one, args, os.fspath(cwd), env, streams)), None)
        if server is None:
            super()._execute_child(
                args, executable, preexec_fn, close_fds, pass_fds, cwd, env, startupinfo, creationflags, shell, p2cread,
                p2cwrite, c2pread, c2pwrite, errread, errwrite, restore_signals, gid, gids, uid, umask,
                start_new_session, process_group)
            return
        sys.audit("subprocess.Popen", args[0], args, cwd, env)  # as the standard library's does: tests/support/reads.py
        turn = next(TURNS)
        self._server, path = server["each"][turn % len(server["each"])]
        asked = json.dumps({
            "args": args, "env": dict(env), "session": bool(start_new_session), "umask": _status("thread-self")["Umask"],
            "numbers": [0, 1, 2, *pass_fds], "turn": turn,
            "servers": [one for one in SERVERS if one is not server]}).encode()
        folder = os.open(cwd, os.O_PATH | os.O_DIRECTORY)
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            with _short(path) as short:
                connection.connect(short)
            socket.send_fds(connection, [len(asked).to_bytes(4, "big")], [folder, *streams, *pass_fds])
            connection.sendall(asked)
            self.pid = int.from_bytes(_exactly(connection, 4), "big")
        except (ConnectionError, FileNotFoundError, EOFError) as error:
            connection.close()
            raise RuntimeError(f"{self._ended()}: no more can be started by it, {args} the first") from error
        except BaseException:
            connection.close()
            raise
        finally:
            os.close(folder)
        self._forked, self._child_created = connection, True
        self._close_pipe_fds(p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite)

    def _ended(self) -> str:
        return (f"the process that forks this run's `tessr`, {self._server}, ended before the run: a test or the system "
                "killed it, and the tests that follow fail by it")

    def _try_wait(self, wait_flags):
        if self._forked is None:
            return super()._try_wait(wait_flags)
        try:
            status = self._forked.recv(4, socket.MSG_DONTWAIT if wait_flags & os.WNOHANG else 0)
        except BlockingIOError:
            return 0, 0
        self._forked.close()
        if len(status) < 4:
            raise EOFError(f"{self._ended()}: how {self.args} ended is lost")
        return self.pid, int.from_bytes(status, "big")

    def _internal_poll(self, _deadstate=None, **bound):
        if self._forked is None:
            return super()._internal_poll(_deadstate, **bound)
        if self.returncode is None and self._waitpid_lock.acquire(False):
            try:
                pid, status = self._try_wait(os.WNOHANG) if self.returncode is None else (0, 0)
                if pid:
                    self._handle_exitstatus(status)
            except (EOFError, OSError):
                if _deadstate is None:
                    raise
                self.returncode = _deadstate  # as this object is deleted
            finally:
                self._waitpid_lock.release()
        return self.returncode


def run(args: list[str], *, input: bytes, timeout: float, cwd, env: dict[str, str]) -> subprocess.CompletedProcess:
    """`subprocess.run(args, input=…, capture_output=True, …)`, by `Popen`."""
    pipe = subprocess.PIPE
    with Popen(args, stdin=pipe, stdout=pipe, stderr=pipe, cwd=cwd, env=env) as proc:
        try:
            out, err = proc.communicate(input, timeout=timeout)
        except BaseException:
            proc.kill()
            raise
    return subprocess.CompletedProcess(args, proc.returncode, out, err)


@contextmanager
def _short(path: str) -> Iterator[str]:
    """A name of the socket `path` that fits in the 107 bytes the system gives one, however long its folder's is."""
    folder = os.open(os.path.dirname(path), os.O_PATH | os.O_DIRECTORY)
    try:
        yield f"/proc/self/fd/{folder}/{os.path.basename(path)}"
    finally:
        os.close(folder)


class Server:
    """A process that forks for one line, from its start until `end`, or until the process that started it ends."""

    def __init__(self, path: str, line: list[str], env: dict[str, str], streams: dict):
        """`path` is its socket's; `line` the start of the arguments of those it forks; `env` the variables of a usual
        start; `streams` those Python is given, of the kinds a usual start is given: Python reads the kind as it starts."""
        self.path, self.line, self.streams = path, line, streams
        at = line.index("-m")
        self.ends, theirs = socket.socketpair()
        with theirs:
            self.proc = Popen(
                [*line[:at], os.path.abspath(__file__), path, str(theirs.fileno()), line[at + 1],
                 "-" * ROOM], env=env, cwd="/",
                pass_fds=(theirs.fileno(),), **streams)

    def kinds(self) -> list[int]:
        """The kinds of its streams, once it can be asked for a process."""
        try:
            told = _exactly(self.ends, 12)
        except EOFError:
            said = self.proc.communicate(timeout=60)[1]
            if said is None:
                self.streams["stderr"].seek(0)
                said = self.streams["stderr"].read()
            raise RuntimeError(f"no process can be forked for {self.line}: {said.decode('utf-8', 'replace')}") from None
        return [int.from_bytes(told[at:at + 4], "big") for at in (0, 4, 8)]

    def end(self) -> None:
        self.ends.close()
        self.proc.communicate(timeout=60)


@contextmanager
def serving(lines: list[list[str]], env: dict[str, str]) -> Iterator[list[dict]]:
    """What `SERVERS` holds while `SEEDS` servers for each of `lines` run, a command's first and its engine's second."""
    import tempfile

    pipe, null = subprocess.PIPE, subprocess.DEVNULL
    shim, _, src = env["PYTHONPATH"].partition(os.pathsep)
    with open(os.path.join(shim, "sitecustomize.py"), encoding="utf-8") as file:
        usual = {"src": src, "shim": file.read(), "reads": _start_reads(env)}
    with tempfile.TemporaryDirectory(prefix="forks") as folder, tempfile.TemporaryFile("a+b") as log:
        kinds = [{"stdin": pipe, "stdout": pipe, "stderr": pipe}, {"stdin": null, "stdout": log, "stderr": log}]
        servers: list[list[Server]] = []
        try:
            for line, streams in zip(lines, kinds, strict=True):
                servers.append([])
                for one in range(SEEDS):
                    servers[-1].append(Server(os.path.join(folder, f"{len(servers)}-{one}"), line, env, streams))
            yield [{**usual, "line": line, "streams": [one.kinds() for one in of_line][0],
                    "each": [[one.proc.pid, one.path] for one in of_line]}
                   for line, of_line in zip(lines, servers, strict=True)]
        finally:
            for of_line in servers:
                for one in of_line:
                    one.end()


def _served(path: str, ends: socket.socket) -> tuple[dict, list[int]]:
    """The server's whole life. It returns in each child, with what was asked and the descriptors given."""
    import select

    listening = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    with _short(path) as short:
        listening.bind(short)
    listening.listen(64)
    running: dict[int, tuple[int, socket.socket]] = {}
    poll = select.poll()
    poll.register(listening, select.POLLIN)
    poll.register(ends, select.POLLIN)
    ends.sendall(b"".join(stat.S_IFMT(os.fstat(fd).st_mode).to_bytes(4, "big") for fd in (0, 1, 2)))
    while True:
        for ready, _ in poll.poll():
            if ready == ends.fileno():
                os.unlink(path)
                os._exit(0)
            if ready in running:
                pid, connection = running.pop(ready)
                poll.unregister(ready)
                os.close(ready)
                _, status = os.waitpid(pid, 0)
                try:
                    connection.sendall(status.to_bytes(4, "big"))
                except OSError:
                    pass  # who asked for it has ended: a command that left its engine serving
                connection.close()
                continue
            connection, _ = listening.accept()
            try:
                size, given, _, _ = socket.recv_fds(connection, 4, 64)
                asked = json.loads(_exactly(connection, int.from_bytes(size, "big")))
            except (EOFError, OSError):
                connection.close()  # who asked was killed as it asked
                continue
            pid = os.fork()
            if not pid:
                return asked, given
            for fd in given:
                os.close(fd)
            ended = os.pidfd_open(pid)
            running[ended] = pid, connection
            poll.register(ended, select.POLLIN)
            try:
                connection.sendall(pid.to_bytes(4, "big"))
            except OSError:
                pass


def _named(args: list[str]) -> None:
    """The command line that `ps` and `/proc` show for this process, written over the server's: tests find a process by
    it, and look in it for what may not be shown."""
    with open("/proc/self/stat", encoding="utf-8", errors="replace") as file:
        begins, ends = map(int, file.read().rpartition(")")[2].split()[45:47])
    with open("/proc/self/mem", "r+b", buffering=0) as memory:
        memory.seek(begins)
        memory.write(b"".join(os.fsencode(one) + b"\0" for one in args).ljust(ends - begins, b"\0"))


def _become(asked: dict, given: list[int], module: str) -> None:
    """This process made what a new one would be: its descriptors, session, umask, folder and environment, then the
    `sitecustomize` its `PYTHONPATH` names, then its own folder on `sys.path`, in the order Python takes them."""
    opened = [int(name) for name in os.listdir("/proc/self/fd")]
    above = max([*opened, *asked["numbers"]]) + 1
    held = [os.dup2(fd, above + place) for place, fd in enumerate(given)]
    os.closerange(3, above)
    folder, *rest = held
    for fd, number in zip(rest, asked["numbers"], strict=True):
        os.dup2(fd, number)
    os.fchdir(folder)
    for fd in held:
        os.close(fd)
    if asked["session"]:
        os.setsid()
    os.umask(int(asked["umask"], 8))
    before = os.environ["PYTHONPATH"].partition(os.pathsep)[0]
    os.environ.clear()
    os.environ.update(asked["env"])
    _named(asked["args"])
    sys.orig_argv, sys.argv = asked["args"], ["-m", *asked["args"][asked["args"].index("-m") + 2:]]
    sys.path[sys.path.index(before)] = os.environ["PYTHONPATH"].partition(os.pathsep)[0]
    if asked["servers"]:
        global TURNS
        SERVERS[:], TURNS = asked["servers"], itertools.count(asked["turn"])
        subprocess.Popen = Popen
    bare = type(sys)("__main__")
    vars(bare).update(__builtins__=sys.modules["builtins"], __loader__=sys.__spec__.loader)
    if sys.version_info < (3, 14):
        bare.__annotations__ = {}
    sys.modules["__main__"] = bare
    if "__mp_main__" in sys.modules:  # the name `multiprocessing` gives it, as it is imported
        sys.modules["__mp_main__"] = bare
    sys.modules.pop("sitecustomize", None)
    import sitecustomize  # noqa: F401 -- the harness's, imported for what it does
    if not sys.flags.safe_path:
        sys.path.insert(0, os.getcwd())


def _left() -> set[str]:
    """The threads and the open files of this process, by name."""
    held = {f"thread {name}" for name in os.listdir("/proc/self/task")}
    for name in os.listdir("/proc/self/fd"):
        try:
            held.add(f"descriptor {name}: {os.readlink(f'/proc/self/fd/{name}')}")
        except FileNotFoundError:
            pass  # the listing's own
    return held


def main() -> None:
    import gc
    import importlib
    import runpy

    if not sys.flags.safe_path:
        del sys.path[0]  # this file's folder
    path, ends, module = sys.argv[1], socket.socket(fileno=int(sys.argv[2])), sys.argv[3]
    before = _left()
    importlib.import_module(IMPORTS[module])
    if (after := _left()) != before:
        raise SystemExit(f"importing {IMPORTS[module]} left threads or open files, which no fork hands on: {after - before}")
    if module in sys.modules and module == IMPORTS[module]:  # run by `python -m`, it is `__main__` and no module of its name
        parent, _, name = module.rpartition(".")
        delattr(sys.modules.pop(module) and sys.modules[parent], name)
    gc.freeze()  # no collection in a child writes to the pages it shares with the others
    asked, given = _served(path, ends)
    ends.detach()
    _become(asked, given, module)
    runpy._run_module_as_main(module)


if __name__ == "__main__":
    main()
