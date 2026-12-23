"""`tessr` installed from the wheel of Linux x86-64 and run as a user runs it: the program on the `PATH`, beside the
Python command it must equal, `python -m tessr` of the same install (AC-605).

Nothing here reads how the program is made. What a run did is read from outside it: its bytes and its exit; every
Python that it, or a process it started, became, which a module that the install's own site directory loads at each
start (a `.pth` line) writes down with the command line, the environment, the folder and the descriptors it was given;
every git it started, by a shim first on the `PATH`; and what it sent its engine, by a relay whose port `engine.json`
names (`Relay`).

While the script that builds the wheel of this platform, `NATIVE_WHEEL`, does not exist, the wheel is the one
`pip wheel` builds, whose `tessr` is a Python script: every test of the program then fails on the Python that ran."""

from __future__ import annotations

import json
import os
import platform
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from support.appending import APPEND
from support.brief import brief_repo
from support.builds import built_wheel, installed_from
from support.world import (COMMAND_SECONDS, REPO, WAIT_SECONDS, World, joined, run_bounded, write_endpoint, write_lf)
from tessr.doors.client import Client

LINUX_X86_64 = pytest.mark.skipif(not (sys.platform == "linux" and platform.machine() == "x86_64"),
                                  reason="the native command is built for Linux x86-64 alone")
NATIVE_WHEEL = "tools/native_wheel.py"
"""The script that writes the wheel of Linux x86-64 into the directory `--out` names, from the tree it stands in."""
HOOK = ("system", "hint", "--hook", "claude-code")
BOUND_SECONDS = 3
"""The answer bound a test that makes an engine silent writes in `engine.json`, for the engine's own of 90 s."""

STARTS = "python-starts.jsonl"
WITNESS = APPEND + """

def _witness():
    import json, os, sys
    waits, unhurried = os.environ.get("TESSR_TEST_CLIENT_WAITS"), os.environ.get("TESSR_TEST_HINT_SECONDS")
    engine = "tessr.engine.engine" in sys.orig_argv
    late = os.environ.get("TESSR_TEST_LATE_START")
    if late and not engine:
        import time
        time.sleep(float(late))
    read = os.environ.get("TESSR_TEST_STDIN")
    if read and not engine:
        # What this Python is given to read, kept in the file named, then given to it from its first byte.
        parts = []
        while part := os.read(0, 1 << 20):
            parts.append(part)
        given = os.memfd_create("given")
        os.write(given, b"".join(parts))
        os.lseek(given, 0, 0)
        os.dup2(given, 0)
        os.close(given)
        with open(read, "wb") as kept:
            kept.write(b"".join(parts))
    chain, pid = [], os.getpid()
    while pid > 1:
        chain.append(pid)
        with open(f"/proc/{pid}/stat", "rb") as stat:
            line = stat.read()
        pid = int(line[line.rindex(b")") + 2:].split()[1])
    descriptors = {}
    for name in os.listdir("/proc/self/fd"):
        try:
            descriptors[name] = os.readlink(f"/proc/self/fd/{name}")
        except OSError:
            pass  # the one this listing was read through
    # The `.pth` file this module is loaded from is open meanwhile.
    descriptors = {name: to for name, to in descriptors.items() if not to.endswith("/tessr-witness.pth")}
    with open("/proc/self/status") as status:
        signals = {line[:6]: line.split()[1] for line in status if line[:6] in ("SigBlk", "SigIgn")}
    try:
        folder = os.getcwd()
    except OSError as gone:
        folder = str(gone)
    os.umask(mask := os.umask(0))
    told = {"chain": chain, "argv": sys.orig_argv, "env": dict(os.environ), "cwd": folder, "fds": descriptors,
            "signals": signals, "umask": mask, "engine": engine}
    _append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "python-starts.jsonl"),
            json.dumps(told) + "\\n")
    if waits and not engine:
        import tessr.doors.client as client
        client.START_TIMEOUT_SECONDS = client.LOCK_WAIT_SECONDS = float(waits)
    if unhurried and not engine:
        import tessr.doors.hint as hint
        hint.DEADLINE_SECONDS = float(unhurried)
    held = os.environ.get("TESSR_TEST_HOLD")
    if held and not engine:
        # The package is imported, and nothing is asked before the file named exists.
        import time
        import tessr.doors.client
        with open(held + ".reached", "w"):
            pass
        while not os.path.exists(held):
            time.sleep(0.01)


_witness()
"""
"""The module each Python of the install loads as it starts: by a `.pth` file and not as `sitecustomize`, a name the
interpreter of a Linux distribution already gives to a module of its own. `TESSR_TEST_CLIENT_WAITS` gives a client the start deadline and the lock
wait it names, and `TESSR_TEST_HINT_SECONDS` the hook door its deadline, as `support.hint` does by `PYTHONPATH`, which
no run here may set: Python reads it, so it is one of the cases. `TESSR_TEST_LATE_START` makes each Python lose the
seconds it names before its first line, as a loaded machine does; `TESSR_TEST_STDIN` names the file that keeps what
Python was given on its standard input; `TESSR_TEST_HOLD` names a file that a Python waits for once it has imported the
package, having made the file of that name and `.reached`."""

UNHURRIED = {"TESSR_TEST_HINT_SECONDS": str(WAIT_SECONDS)}
"""The hook's Python door given a minute, so that a loaded machine changes how long it takes, never what it prints."""


SHORT_WAITS = {"TESSR_TEST_CLIENT_WAITS": "2"}
"""Python's client given two seconds to find an engine that proves itself, for its own 15 s, where none will."""


def native_wheel(into: Path, source: Path = REPO, env: Mapping[str, str] | None = None) -> Path:
    """The wheel of this platform, built from the tree `source` into `into`."""
    tool = source / NATIVE_WHEEL
    if not tool.is_file():
        return built_wheel(into, source)
    built = run_bounded([sys.executable, str(tool), "--out", str(into)], capture_output=True, encoding="utf-8",
                        cwd=source, env=dict(env) if env is not None else None)
    assert built.returncode == 0, f"{NATIVE_WHEEL} exited {built.returncode}:\n{built.stdout}\n{built.stderr}"
    (wheel,) = into.glob("tessr-*.whl")
    return wheel


def source_tree(into: Path) -> Path:
    """What a wheel is built from, copied to `into`: every tracked file of the tree under test but the tests and the
    documentation, the readme of the package's page aside."""
    listed = run_bounded(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True).stdout.decode("utf-8")
    for name in filter(None, listed.split("\0")):
        if name.startswith(("tests/", "editors/", "models/")) or (name.startswith("docs/")
                                                                  and not name.startswith("docs/pypi/")):
            continue
        if (REPO / name).is_file():
            (into / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / name, into / name)
    return into


OTHER_BUILD = " [another build]"


def of_another_build(text: str) -> str:
    """The text of `doors/cli.py` in another build, which a reader tells by what it prints: its long brief heads the
    citers `cited by [another build]`."""
    heading = '"cited_by": "cited by'
    assert text.count(heading) == 1, f"doors/cli.py heads the citers otherwise than {heading!r}"
    return text.replace(heading, heading + OTHER_BUILD)


def other_source(into: Path) -> Path:
    """`source_tree` of another build (`of_another_build`)."""
    tree = source_tree(into)
    cli = tree / "src/tessr/doors/cli.py"
    write_lf(cli, of_another_build(cli.read_text("utf-8")))
    return tree


@dataclass(frozen=True)
class Install:
    """One install of `tessr`: the program of its `bin` directory, the interpreter it was installed with, its
    package."""

    program: Path
    python: Path
    package: Path

    @property
    def starts(self) -> Path:
        return self.package.parent / STARTS


def install(wheel: Path, venv: Path) -> Install:
    """`wheel` installed in a virtual environment of its own, which writes down every Python it runs."""
    return witnessed(venv / "bin/tessr", venv / "bin/python", installed_from(wheel, venv))


def witnessed(program: Path, python: Path, package: Path) -> Install:
    """The install whose files these are, every Python it runs written down from now on."""
    write_lf(package.parent / "_tessr_witness.py", WITNESS)
    write_lf(package.parent / "tessr-witness.pth", "import _tessr_witness\n")
    made = Install(program, python, package)
    run_bounded([str(python), "-c", ""], check=True, capture_output=True)
    assert made.starts.exists(), f"{python} started and was not written down in {made.starts}"
    return made


class Cover:
    """Another `tessr` package that takes the installed one's place in the install's own Python while it is `on`, as
    `pip install --user` does over a system's: a copy of the installed one, its metadata included, in a directory that
    a `.pth` line puts first. It is of the same build until it is `edited`."""

    def __init__(self, installed: Install, root: Path):
        self.site = root / "covering"
        self.package = self.site / "tessr"
        for part in (installed.package, *installed.package.parent.glob("tessr-*.dist-info")):
            shutil.copytree(part, self.site / part.name, ignore=shutil.ignore_patterns("__pycache__"))
        self._line = installed.package.parent / "tessr-cover.pth"

    def on(self) -> None:
        write_lf(self._line, f"import sys; sys.path.insert(0, {str(self.site)!r})\n")

    def off(self) -> None:
        self._line.unlink()

    def edited(self) -> None:
        cli = self.package / "doors/cli.py"
        write_lf(cli, of_another_build(cli.read_text("utf-8")))


@dataclass
class Ran:
    """What one command did. `pythons`: the record of each Python that it or a process it started became, an engine it
    started aside; `gits`: the command line of each git it started itself."""

    argv: list[str]
    code: int
    out: bytes
    err: bytes
    pythons: list[dict[str, Any]] = field(default_factory=list)
    gits: list[str] = field(default_factory=list)
    seconds: float = 0.0
    """From just before the process was created to its end, its outputs closed."""

    @property
    def said(self) -> tuple[int, bytes, bytes]:
        return self.code, self.out, self.err


def shown(argv: Sequence[str | bytes]) -> str:
    line = " ".join(repr(os.fsdecode(word)) if len(word) < 80 else f"<{len(word)} bytes>" for word in argv)
    return line if len(line) < 600 else line[:600] + "…"


def difference(native: Ran, python: Ran) -> str | None:
    """What a user would see of the difference between the two commands; None when there is nothing to see."""
    told = []
    for name, ours, theirs in (("exit", native.code, python.code), ("standard output", native.out, python.out),
                               ("standard error", native.err, python.err)):
        if ours != theirs:
            told.append(f"  {name}: {_cut(ours, theirs)}, Python's: {_cut(theirs, ours)}")
    return "\n".join([f"tessr {shown(native.argv)}", *told]) if told else None


def _cut(value: Any, other: Any) -> str:
    """`value` as a failure shows it: some bytes from a little before the first that differs."""
    if not isinstance(value, bytes):
        return repr(value)
    at = next((at for at, (a, b) in enumerate(zip(value, other)) if a != b), min(len(value), len(other)))
    begin = max(0, at - 60)
    return f"{len(value)} bytes, at {begin} {value[begin:at + 240]!r}"


def assert_alike(native: Ran, python: Ran, where: str = "") -> None:
    told = difference(native, python)
    assert told is None, f"{where}: {told}" if where else told


def by_python(ran: Ran, where: str) -> None:
    """The program handed `ran` over."""
    assert ran.pythons, f"{where}: tessr {shown(ran.argv)} was served by the program, and not by its Python"


def by_itself(ran: Ran, where: str) -> None:
    """The program served `ran` itself: no Python and no git ran for it but the engine's own."""
    assert not ran.pythons and not ran.gits, (
        f"{where}: tessr {shown(ran.argv)} was not served by the program itself: it started "
        + (f"Python as {shown(ran.pythons[0]['argv'])}" if ran.pythons else f"git {ran.gits[0]}"))


GIT_SHIM = """#!/bin/sh
printf '%s %s\\n' "$PPID" "$*" >> '{log}'
exec '{git}' "$@"
"""


class Bench:
    """One clone, one install of `tessr`, and the two commands run over it: `native`, the program on the `PATH`, and
    `python`, `python -m tessr` of the same install. The environment is a user's: no variable that Python or git
    reads but the ones every session has."""

    def __init__(self, world: World, installed: Install, clone: Path | None = None):
        self.world = world
        self.installed = installed
        self.clone = brief_repo(world, extended=True) if clone is None else clone
        self.gits = world.root / "gits.log"
        shim = world.root / "git-shim/git"
        if not shim.exists():
            shim.parent.mkdir()
            git = shutil.which("git", path=os.environ["PATH"])
            write_lf(shim, GIT_SHIM.format(log=self.gits, git=git))
            shim.chmod(0o755)
        self.env = {name: value for name, value in world.env.items() if not name.startswith(("PYTHON", "GIT_"))}
        self.env["PATH"] = os.pathsep.join([str(installed.program.parent), str(shim.parent), "/usr/local/bin",
                                            "/usr/bin", "/bin"])

    def native(self, *argv: str | bytes, **options: Any) -> Ran:
        return self.run([self.installed.program], argv, **options)

    def python(self, *argv: str | bytes, **options: Any) -> Ran:
        return self.run([self.installed.python, "-m", "tessr"], argv, **options)

    def both(self, *argv: str | bytes, where: str = "", **options: Any) -> Ran:
        """The program's run, which says what Python's does on the engine and the tree as they stand."""
        python = self.python(*argv, **options)
        native = self.native(*argv, **options)
        assert_alike(native, python, where)
        return native

    def named(self, **options: Any) -> None:
        """The clone's engine serves this install's program: one command that Python runs for the program was answered
        by an engine of its own package (AC-605), whichever engine served before it."""
        ran = self.native("status", **options)
        assert ran.code == 0, ran

    def warm(self) -> Ran:
        """The clone's engine serving this install's program, and the bytes of a brief asked of it by Python."""
        self.named()
        ran = self.python("brief", "DEC-1")
        assert ran.code == 0, ran
        return ran

    def served(self, *argv: str | bytes, where: str, **options: Any) -> Ran:
        """The program, once named to the engine, serves `argv` itself with Python's bytes."""
        self.named(cwd=options.get("cwd"))
        ran = self.both(*argv, where=where, **options)
        by_itself(ran, where)
        return ran

    def hooked(self, stdin: bytes, where: str, **options: Any) -> Ran:
        """The program serves the hook's event `stdin` itself with Python's bytes. It hands over an answer that takes it
        600 ms, which a loaded machine may bring: each run says what Python says, and one of ten is the program's."""
        for _ in range(10):
            ran = self.both(*HOOK, stdin=stdin, where=where, **{"env": UNHURRIED, **options})
            if not ran.pythons:
                break
        by_itself(ran, where)
        return ran

    def run(self, command: Sequence[str | Path], argv: Sequence[str | bytes], cwd: Path | bytes | None = None,
            env: Mapping[str, str | None] | None = None, stdin: bytes | int | None = None, before: Sequence[str] = (),
            started: Callable[[subprocess.Popen], None] | None = None, only: bool = False, **popen: Any) -> Ran:
        """`command` run with `argv`, its standard input the bytes `stdin`, that descriptor, or empty: `env` changes the
        environment, a None removing its variable, and with `only` is the whole of it; `before` is a command that
        execs the one after it (`env --ignore-signal=INT`); `started` is called with the process once it exists."""
        given = {} if only else dict(self.env)
        for name, value in (env or {}).items():
            given.pop(name, None)
            if value is not None:
                given[name] = value
        folder = self.clone if cwd is None else cwd
        starts, gits = self._size(self.installed.starts), self._size(self.gits)
        options: dict[str, Any] = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
                                   "stdin": subprocess.PIPE if isinstance(stdin, bytes) else
                                   subprocess.DEVNULL if stdin is None else stdin, **popen}
        began = time.monotonic()
        process = subprocess.Popen([*before, *map(os.fspath, command), *argv], cwd=folder, env=given, **options)
        try:
            if started is not None:
                started(process)
            out, err = process.communicate(stdin if isinstance(stdin, bytes) else None, timeout=COMMAND_SECONDS)
        except BaseException:
            process.kill()
            process.communicate(timeout=WAIT_SECONDS)
            raise
        ran = Ran([os.fsdecode(word) for word in argv], process.returncode, out or b"", err or b"",
                  seconds=time.monotonic() - began)
        ran.pythons = [record for record in self.records(starts) if process.pid in record["chain"]
                       and not record["engine"]]
        ran.gits = [line.partition(" ")[2] for line in self._since(self.gits, gits).splitlines()
                    if line.startswith(f"{process.pid} ")]
        self._leaks_no_key(ran)
        return ran

    def records(self, since: int = 0) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self._since(self.installed.starts, since).splitlines()]

    def _leaks_no_key(self, ran: Ran) -> None:
        """The engine's key is in nothing that a command prints or hands to another process."""
        key = (self.endpoint() or {}).get("key")
        if not isinstance(key, str) or len(key) != 64:
            return
        told = ran.out + ran.err + json.dumps([[record["argv"], record["env"]] for record in ran.pythons]).encode()
        assert key.encode("utf-8", "surrogateescape") not in told, f"tessr {shown(ran.argv)} shows its engine's key"

    @staticmethod
    def _size(path: Path) -> int:
        return path.stat().st_size if path.exists() else 0

    @staticmethod
    def _since(path: Path, at: int) -> str:
        if not path.exists():
            return ""
        with open(path, "rb") as file:
            file.seek(at)
            return file.read().decode("utf-8", "surrogateescape")

    @property
    def runtime(self) -> Path:
        return self.clone / ".git/tessera"

    def endpoint(self) -> dict[str, Any] | None:
        """What `engine.json` holds now."""
        try:
            found = json.loads((self.runtime / "engine.json").read_bytes())
        except (OSError, ValueError):
            return None
        return found if isinstance(found, dict) else None

    def write_endpoint(self, **changed: Any) -> dict[str, Any]:
        """`engine.json` written again with `changed`; what it held before."""
        held = self.endpoint()
        assert held is not None, "no engine serves the clone"
        write_endpoint(self.runtime / "engine.json", json.dumps({**held, **changed}))
        return held

    def serving(self) -> bool:
        return Client(self.clone).engine_running()

    def stopped(self) -> None:
        """No engine serves the clone, by the stop a user gives it."""
        ran = self.python("system", "engine", "stop")
        assert ran.code == 0 and not self.serving(), ran

    def killed(self) -> None:
        """The clone's engine ended as the system ends one, its `engine.json` left behind."""
        held = self.endpoint()
        assert held is not None and self.serving(), "no engine serves the clone"
        os.kill(held["pid"], signal.SIGKILL)
        deadline = time.monotonic() + WAIT_SECONDS
        while self.serving():
            assert time.monotonic() < deadline, f"the engine {held['pid']} outlived its kill"
            time.sleep(0.005)


@dataclass
class Asked:
    """One connection the program itself opened: its request's head, and every byte it sent after it."""

    head: bytes
    after: bytearray = field(default_factory=bytearray)


Told = bytes | float | None
"""What the relay does next in place of the engine: writes bytes, or waits these seconds; None resets the
connection."""


class Relay:
    """Stands between a clone's clients and its engine, on a port that `engine.json` names while the block runs. A
    connection of a Python client is relayed as it is. One that the program itself opened, the process `watch` was
    given while it is no Python yet, is relayed up to the engine's final answer, which `answer` replaces: it is given
    the whole answer and says what is written, after which the connection is closed. `ahead` does it to the go-ahead,
    after which nothing is relayed. `hold` leaves every connection unanswered, a Python client's included, and `every`
    gives a Python client's connection what `answer` and `ahead` give the program's. `heads` holds the head of each
    request that a Python client sent."""

    def __init__(self, bench: Bench, answer: Callable[[bytes], Sequence[Told]] | None = None,
                 ahead: Callable[[bytes], Sequence[Told]] | None = None, hold: bool = False,
                 met: Callable[[], None] | None = None, bound: float | None = None, every: bool = False):
        self.bench, self.answer, self.ahead, self.hold, self.met = bench, answer, ahead, hold, met
        self.bound, self.every = bound, every
        self.heads: list[bytes] = []
        self.asked: list[Asked] = []
        self.arrived = threading.Event()
        self.silent = threading.Event()
        """Set once a client has been left with no answer: from its request under `hold`, else at the first wait that
        `answer` or `ahead` asks for."""
        self.errors: list[BaseException] = []
        self._pid: int | None = None
        self._known = threading.Event()
        self._ended = threading.Event()
        self._threads: list[threading.Thread] = []

    def __enter__(self) -> "Relay":
        self._listening = socket.create_server(("127.0.0.1", 0))
        self.port = self._listening.getsockname()[1]
        self.held = self.bench.write_endpoint(port=self.port, **({} if self.bound is None else
                                                                 {"answer_seconds": self.bound}))
        self._spawn(self._accept)
        return self

    def __exit__(self, *_: Any) -> None:
        self._ended.set()
        self._known.set()
        self._listening.shutdown(socket.SHUT_RDWR)
        self._listening.close()
        for thread in self._threads:
            joined(thread, "a relayed connection")
        now = self.bench.endpoint()
        if now is not None and now.get("port") == self.port and self.bench.serving():
            write_endpoint(self.bench.runtime / "engine.json", json.dumps(self.held))
        if self.errors:
            raise self.errors[0]

    def watch(self, process: subprocess.Popen) -> None:
        """`process` is the program whose connections are answered in the engine's place."""
        self._pid = process.pid
        self._known.set()

    def _spawn(self, target: Callable[..., None], *args: Any) -> threading.Thread:
        def run() -> None:
            try:
                target(*args)
            except (ConnectionError, TimeoutError):
                pass  # a client that left, as a fault makes it do
            except BaseException as exc:
                self.errors.append(exc)

        thread = threading.Thread(target=run, daemon=True)
        self._threads.append(thread)
        thread.start()
        return thread

    def _accept(self) -> None:
        while not self._ended.is_set():
            try:
                client, address = self._listening.accept()
            except OSError:
                return
            client.settimeout(WAIT_SECONDS)
            self._spawn(self._serve, client, address[1])

    def _is_program(self, port: int) -> bool:
        """Whether the client's end, at `port`, is held by the watched process, and that process runs no Python."""
        self._known.wait(5.0)  # the process may ask before its caller has had the time to `watch` it
        if self._pid is None:
            return False
        try:
            held = {os.readlink(entry.path) for entry in os.scandir(f"/proc/{self._pid}/fd")}
            running = os.path.basename(os.readlink(f"/proc/{self._pid}/exe"))
        except OSError:
            return False
        with open("/proc/net/tcp", encoding="ascii") as table:
            for line in list(table)[1:]:
                cells = line.split()
                if int(cells[1].split(":")[1], 16) == port and f"socket:[{cells[9]}]" in held:
                    return not running.startswith("python")
        return False

    def _serve(self, client: socket.socket, port: int) -> None:
        with client:
            program = self._is_program(port)
            head = _head(client)
            if program:
                self.asked.append(Asked(head))
                self.arrived.set()
                if self.met is not None:
                    self.met()
            else:
                self.heads.append(head)
            if self.hold:
                self.arrived.set()
                self.silent.set()
                self._ended.wait(WAIT_SECONDS)
                return
            answered = threading.Event()
            kept = self.asked[-1] if program else Asked(head)
            with socket.create_connection(("127.0.0.1", self.held["port"]), timeout=WAIT_SECONDS) as engine:
                engine.sendall(head.replace(b"127.0.0.1:%d" % self.port, b"127.0.0.1:%d" % self.held["port"]))
                forward = self._spawn(self._forward, client, engine, kept, answered)
                while True:
                    answer = _head(engine)
                    if not answer:
                        break
                    interim = answer.split(b" ", 2)[1][:1] == b"1"
                    if not interim:
                        length = re.search(rb"(?i)\r\ncontent-length: *(\d+)", answer)
                        answer += _body(engine, int(length[1]) if length else None)
                    change = (self.ahead if interim else self.answer) if program or self.every else None
                    if change is None:
                        client.sendall(answer)
                    else:
                        told = change(answer)
                        answered.set()  # the only reader of the client from here on is `_write`
                        joined(forward, "a request's relay")
                        self._write(client, told, kept)
                        break
                    if not interim:
                        break
                answered.set()
                joined(forward, "a request's relay")

    def _write(self, client: socket.socket, told: Sequence[Told], asked: Asked) -> None:
        """Does each of `told`, and keeps in `asked` what the program sends meanwhile. The connection ends when the
        caller closes it, for which no other thread may still hold it."""
        def listened(seconds: float) -> None:
            deadline = time.monotonic() + seconds
            while (left := deadline - time.monotonic()) > 0:
                client.settimeout(left)
                try:
                    sent = client.recv(65536)
                except TimeoutError:
                    return
                if not sent:
                    return
                asked.after += sent

        for part in told:
            if part is None:
                client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            elif isinstance(part, bytes):
                client.sendall(part)
            else:
                self.silent.set()
                listened(part)
        if told and told[-1] is not None:
            try:
                client.shutdown(socket.SHUT_WR)
            except OSError:
                return  # the client has left
            listened(0.2)

    def _forward(self, client: socket.socket, engine: socket.socket, asked: Asked,
                 answered: threading.Event) -> None:
        while not answered.is_set():
            if not select.select([client], [], [], 0.02)[0]:
                continue
            try:
                sent = client.recv(65536)
            except OSError:
                return
            if not sent:
                return
            asked.after += sent
            try:
                engine.sendall(sent)
            except OSError:
                return


def _body(end: socket.socket, length: int | None) -> bytes:
    """The next `length` bytes of `end`, or what it sends until it closes."""
    body = b""
    while length is None or len(body) < length:
        part = end.recv(65536 if length is None else length - len(body))
        if not part:
            break
        body += part
    return body


def _head(end: socket.socket) -> bytes:
    """A request's or an answer's lines up to the empty one."""
    head = b""
    while not head.endswith(b"\r\n\r\n"):
        byte = end.recv(1)
        if not byte:
            return head
        head += byte
    return head
