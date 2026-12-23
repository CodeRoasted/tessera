"""An engine whose clock a test moves, and a remote that answers when a test says so: the contract of the session's
fetch (ADR-22.2.5.1) holds waits of 20, 40 and 80 s, and no test waits one of them.

**The clock.** `Steered` gives the package, in every engine one clone's processes start, a `time.monotonic` that stands
still, moved by `Steered.at` alone. A wait of `LONG_SECONDS` or more, by a `threading` condition, event or thread, a future, a queue, a
child process, a selector or `time.sleep`, ends once that clock has passed its deadline; a shorter one, a poll, lasts
what it lasts. So a wait of 20 s is proved by an answer absent at 19.8 s and there at 20.2 s, on a machine of any speed:
a slow one makes the test longer, never red. The door and the command line keep the machine's clock.

An absence is looked for once the engine has turned a while on the new time (`Steered.settle`): a thread of the engine
counts its own turns, so a loaded machine gives the others as many. A look that comes too soon misses a defect, and
never makes one.

**The gates.** `Steered` can also hold, in the engine, the start of its `git fetch` (`FETCH`), and that of the git that
moves the clone's view (`MOVE`), slow the start of every git (`slow`), or refuse that of `git fetch` (`refuse`).

**The remote.** `Remote` is what the clone's `remote.<name>.uploadpack` runs: a real `git upload-pack`, whose bytes it
hands over one pkt-line at a time as the test allows. Every connection is numbered, so a test holds the first and
serves the others."""

from __future__ import annotations

import itertools
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from functools import cached_property
from pathlib import Path

from support.appending import APPEND
from support.world import LAZY_FETCH_ENV, WAIT_SECONDS, World, alive, path_first, write_lf, write_sitecustomize
from tessr.foundation.settings import IDLE_ENV

FETCH, MOVE = "fetch", "move"
"""The gates: the start of the session's `git fetch` from the remote; and the start of the git that writes the clone's
view of it, an `update-ref`, or a `fetch` out of `refs/worktree/`."""
STEER_ENV = "TESSR_TEST_STEERED"
LONG_SECONDS = 2.0
TURNS = 10
"""How many turns of 20 ms the engine makes before a test looks for an absence (`Steered.settle`)."""
LOOK_SECONDS = 0.02
ENDED = re.compile(r"the session's fetch from (?P<remote>\S+): ended after (?P<seconds>\d+\.\d) s: (?P<outcome>.*)$", re.M)
"""The line the engine's log gains when a session's fetch ends (AC-draft-41622a-2)."""
STARTED = re.compile(r"the session's fetch from (?P<remote>\S+): git started after (?P<seconds>\d+\.\d) s$", re.M)
"""The line it gains when git starts."""

SHIM = APPEND + r"""
import os as _os, sys as _sys
_steer = _os.environ.get("TESSR_TEST_STEERED")
if _steer and "tessr.engine.engine" in _sys.orig_argv and "--repo" in _sys.orig_argv:
    _steer = _os.path.join(_steer, _os.path.basename(_os.path.normpath(
        _sys.orig_argv[_sys.orig_argv.index("--repo") + 1])))
    if not _os.path.isdir(_steer):
        _steer = None
else:
    _steer = None
if _steer:
    import http.server as _server, queue as _queue, selectors as _selectors, subprocess as _subprocess
    import threading as _threading, time as _time
    _real, _sleep = _time.monotonic, _time.sleep
    _base, _last, _slowed = _real(), [0.0], [0.0]
    _LONG = 2.0

    def _path(name):
        return _os.path.join(_steer, name)

    def _read(name):
        try:
            with open(_path(name), encoding="utf-8") as file:
                return file.read()
        except OSError:
            return ""

    def _line(name, text):
        _append(_path(name), text + "\n")

    def _now():
        try:
            _last[0] = max(_last[0], float(_read("clock")))
        except ValueError:
            pass
        return _base + _last[0] + _slowed[0]

    def _long(seconds):
        return seconds is not None and seconds >= _LONG

    def _wait(self, timeout=None, _plain=_threading.Condition.wait):
        if not _long(timeout):
            return _plain(self, timeout)
        if not self._is_owned():
            raise RuntimeError("cannot wait on un-acquired lock")
        until = _now() + timeout
        waiter = _threading.Lock()
        waiter.acquire()
        self._waiters.append(waiter)
        saved, got = self._release_save(), False
        try:
            while not got and _now() < until:
                got = waiter.acquire(True, 0.02)
        finally:
            self._acquire_restore(saved)
            got = got or waiter.acquire(False)
            if not got:
                try:
                    self._waiters.remove(waiter)
                except ValueError:
                    pass
        return got

    def _wait_for(self, predicate, timeout=None, _plain=_threading.Condition.wait_for):
        if not _long(timeout):
            return _plain(self, predicate, timeout)
        until = _now() + timeout
        result = predicate()
        while not result and _now() < until:
            self.wait(0.02)
            result = predicate()
        return result

    def _sliced(plain, timed_out):
        def waiting(self, *args, **kwargs):
            timeout = kwargs.get("timeout", args[-1] if args else None)
            if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not _long(timeout):
                return plain(self, *args, **kwargs)
            until = _now() + timeout
            args = args if "timeout" in kwargs else args[:-1]
            while True:
                try:
                    found = plain(self, *args, **{**kwargs, "timeout": 0.02})
                    if not timed_out(self, found) or _now() >= until:
                        return found
                except (_subprocess.TimeoutExpired, _queue.Empty):
                    if _now() >= until:
                        raise
        return waiting

    def _slept(seconds):
        if not _long(seconds):
            _sleep(seconds)
            if _threading.current_thread() is _threading.main_thread():
                # An engine's start tries its lock again once its short sleep has passed on the clock, which is still.
                _slowed[0] += seconds
            return
        until = _now() + seconds
        while _now() < until:
            _sleep(0.02)

    _threading.Condition.wait, _threading.Condition.wait_for = _wait, _wait_for
    _threading.Thread.join = _sliced(_threading.Thread.join, lambda self, found: self.is_alive())
    _subprocess.Popen.wait = _sliced(_subprocess.Popen.wait, lambda self, found: False)
    _subprocess.Popen.communicate = _sliced(_subprocess.Popen.communicate, lambda self, found: False)
    _queue.Queue.get = _sliced(_queue.Queue.get, lambda self, found: False)
    _selectors.DefaultSelector.select = _sliced(_selectors.DefaultSelector.select, lambda self, found: not found)
    def _read_by(name):
        # The standard library's own short waits (a pool's start, a child's exit) loop on the clock: it keeps the real one.
        # The engine's own module runs as `__main__`.
        return name == "__main__" or name.partition(".")[0] == "tessr"

    def _monotonic():
        return _now() if _read_by(_sys._getframe(1).f_globals.get("__name__", "")) else _real()

    def _monotonic_ns():
        return int((_now() if _read_by(_sys._getframe(1).f_globals.get("__name__", "")) else _real()) * 1e9)

    _time.monotonic, _time.monotonic_ns, _time.sleep = _monotonic, _monotonic_ns, _slept

    _parse = _server.BaseHTTPRequestHandler.parse_request

    def _parsed(self):
        read = _parse(self)
        if read:
            _line("requests", f"{self.command} {self.path}")
        return read

    _server.BaseHTTPRequestHandler.parse_request = _parsed

    _init = _subprocess.Popen.__init__

    def _kind(args):
        words = [str(word) for word in args]
        if "update-ref" in words or "for-each-ref" in words and any("refs/worktree/" in word for word in words):
            return "move"
        if "fetch" in words:
            return "move" if any(word.lstrip("+").startswith("refs/worktree/") for word in words) else "fetch"
        return None

    def _started(self, args, *rest, **options):
        listed = isinstance(args, (list, tuple)) and args and "git" in _os.path.basename(str(args[0])).lower()
        if listed:
            kind = _kind(args)
            _line("gits", " ".join(str(word) for word in args))
            slow = _read("slow")
            if slow:
                _slowed[0] += float(slow)
            if kind == "fetch" and _os.path.exists(_path("refuse")):
                raise FileNotFoundError(2, "No such file or directory", str(args[0]))
            if kind and _os.path.exists(_path(kind + ".gate")):
                _line(kind + ".held", str(_os.getpid()))
                while _os.path.exists(_path(kind + ".gate")):
                    _sleep(0.01)
        _init(self, args, *rest, **options)

    _subprocess.Popen.__init__ = _started

    def _turns():
        told = ""
        while True:
            asked = _read("settle")
            if asked and asked != told:
                for _ in range(10):
                    _sleep(0.02)
                with open(_path("settled.new"), "w", encoding="utf-8") as file:
                    file.write(asked)
                _os.replace(_path("settled.new"), _path("settled"))
                told = asked
            _sleep(0.01)

    _threading.Thread(target=_turns, name="steered", daemon=True).start()
"""

UPLOAD_PACK = r"""import json, os, subprocess, sys, time
where = {where!r}
number = 1
while True:
    try:
        fd = os.open(os.path.join(where, f"connection-{{number}}.new"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        break
    except FileExistsError:
        number += 1
os.write(fd, json.dumps({{"pids": [os.getpid(), os.getppid()]}}).encode())
os.close(fd)
os.link(os.path.join(where, f"connection-{{number}}.new"), os.path.join(where, f"connection-{{number}}"))


def read(name):
    try:
        with open(os.path.join(where, name), encoding="utf-8") as file:
            return file.read()
    except OSError:
        return None


def told(name):
    own = read(f"{{name}}-{{number}}")
    return own if own is not None else read(name)


def allowed(sent):
    while True:
        if os.path.exists(os.path.join(where, "end")):
            os._exit(1)
        mode = told("mode") or "serve"
        if mode == "fail":
            sys.stderr.write("fatal: the remote refused\n")
            sys.stderr.flush()
            os._exit(1)
        if mode == "serve" or sent < int(told("allow") or 0):
            return
        time.sleep(0.01)


def exactly(stream, size):
    data = b""
    while len(data) < size:
        more = stream.read(size - len(data))
        if not more:
            break
        data += more
    return data


allowed(0)
child = subprocess.Popen(["git", "upload-pack", *sys.argv[1:]], stdout=subprocess.PIPE)
sent = 0
while head := exactly(child.stdout, 4):
    size = int(head, 16)
    data = head + (exactly(child.stdout, size - 4) if size > 4 else b"")
    if b" refs/" in data:
        open(os.path.join(where, f"listed-{{number}}"), "w").close()
    allowed(sent)
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()
    sent += 1
    with open(os.path.join(where, f"sent-{{number}}"), "w") as file:
        file.write(str(sent))
sys.exit(child.wait())
"""


def until(true: Callable[[], object], what: str, seconds: float = WAIT_SECONDS) -> None:
    """Until `true()`, for `seconds` of the machine's clock at most, a bound on a defect."""
    start = time.monotonic()
    while not true():
        assert time.monotonic() - start < seconds, f"{what}: not within {seconds:g} s"
        time.sleep(LOOK_SECONDS)


def written(path: Path, text: str) -> None:
    """`path` holding `text`, replaced whole: an engine and a remote read these files while a test writes them."""
    new = path.with_name(path.name + ".writing")
    write_lf(new, text)
    for _ in range(200):
        try:
            os.replace(new, path)
            return
        except PermissionError:  # Windows, while another process reads the file
            time.sleep(0.01)
    os.replace(new, path)


class Remote:
    """What the clone at `clone` reaches as its remote `name`: `git upload-pack`, held as `mode` and `allow` say."""

    def __init__(self, world: World, clone: Path, name: str = "origin"):
        self.where = world.root / f"{clone.name}-{name[:8]}-remote"
        self.where.mkdir()
        script = self.where / "upload-pack.py"
        write_lf(script, UPLOAD_PACK.format(where=str(self.where)))
        world.git(clone, "config", f"remote.{name}.uploadpack",
                  f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"')

    def _tell(self, name: str, value: str, connection: int | None) -> None:
        written(self.where / (name if connection is None else f"{name}-{connection}"), value)

    def hold(self, connection: int | None = None) -> None:
        """Hand over nothing more than `allow` says, to every connection or to the one numbered `connection`."""
        self._tell("mode", "hold", connection)

    def serve(self, connection: int | None = None) -> None:
        self._tell("mode", "serve", connection)

    def fail(self, connection: int | None = None) -> None:
        self._tell("mode", "fail", connection)

    def allow(self, lines: int, connection: int = 1) -> None:
        """Hand `connection` its first `lines` pkt-lines, and return once they are sent."""
        self._tell("allow", str(lines), connection)
        until(lambda: self.sent(connection) >= lines or self.gone(connection),
              f"{lines} pkt-lines sent to connection {connection}")
        assert self.sent(connection) >= lines, f"connection {connection} was cut after {self.sent(connection)} pkt-lines"

    def listed(self, connection: int = 1) -> None:
        """Hand `connection` what comes before the refs: it has read the remote's refs as they are now, and no more."""
        done = self.where / f"listed-{connection}"
        while not done.exists():
            sent = self.sent(connection)
            assert sent < 100, "the remote never listed its refs"
            self.allow(sent + 1, connection)
            before = time.monotonic()
            while not done.exists() and time.monotonic() - before < 0.2:
                time.sleep(LOOK_SECONDS)

    def sent(self, connection: int = 1) -> int:
        path = self.where / f"sent-{connection}"
        return int(path.read_text("utf-8") or 0) if path.exists() else 0

    def asked(self) -> int:
        """How many fetches the remote was asked for."""
        return sum(1 for path in self.where.glob("connection-*") if path.suffix != ".new")

    def reached(self, connection: int = 1) -> None:
        until(lambda: self.asked() >= connection, f"connection {connection} to the remote")

    def pids(self, connection: int = 1) -> list[int]:
        """The processes of `connection` on the clone's side: the one that serves it, and the one that started it."""
        return json.loads((self.where / f"connection-{connection}").read_text("utf-8"))["pids"]

    def gone(self, connection: int = 1) -> bool:
        """Whether no process of `connection` is left."""
        return not any(alive(pid) for pid in self.pids(connection))

    def end(self) -> None:
        """Every connection still held ends."""
        written(self.where / "end", "")


class Steered:
    """The engine of `clone`, on a clock this test moves. Made before the engine starts, since the engine takes its
    clock from the environment `world` gives it. `idle`: its idle period, long enough by default that no jump of the
    clock ends it."""

    def __init__(self, world: World, clone: Path, idle: float = 1e6):
        root = world.root / "steered"
        if STEER_ENV not in world.env:
            write_sitecustomize(root / "shim", SHIM)
            world.env["PYTHONPATH"] = path_first(root / "shim", world.env["PYTHONPATH"])
            world.env[STEER_ENV] = str(root)
        world.env[IDLE_ENV] = str(idle)
        # Its shim would import the engine before this one's: the defaults that name the clock would keep the real one.
        world.env.pop(LAZY_FETCH_ENV, None)
        self.world, self.clone, self.where = world, clone, root / clone.name
        self.where.mkdir(parents=True)
        self.now, self._settles = 0.0, 0
        written(self.where / "clock", "0")

    def at(self, seconds: float) -> None:
        """The engine's clock moved to `seconds` after its start, and the engine left to turn on it."""
        self.moved(seconds)
        self.settle()

    def moved(self, seconds: float) -> None:
        """The engine's clock at `seconds`, the engine not yet left to turn on it: a question asked next leaves it to."""
        assert seconds >= self.now, f"a clock moved back from {self.now} to {seconds}"
        self.now = seconds
        written(self.where / "clock", repr(float(seconds)))

    def settle(self) -> None:
        """Until a thread of the engine has made `TURNS` turns, or no engine runs."""
        self._settles += 1
        written(self.where / "settle", str(self._settles))
        looks = itertools.count(1)
        until(lambda: self._read("settled") == str(self._settles) or next(looks) % 50 == 0 and not self.runs(),
              "the engine turned")

    def runs(self) -> bool:
        pid = self.pid()
        return pid is not None and alive(pid)

    def pid(self) -> int | None:
        try:
            return json.loads((self.runtime / "engine.json").read_text("utf-8"))["pid"]
        except (OSError, ValueError):
            return None

    @cached_property
    def runtime(self) -> Path:
        return Path(self.world.git(self.clone, "rev-parse", "--absolute-git-dir")) / "tessera"

    def _read(self, name: str) -> str:
        path = self.where / name
        try:
            return path.read_text("utf-8")
        except OSError:
            return ""

    def requests(self) -> int:
        """How many requests the engine has read."""
        return len(self._read("requests").splitlines())

    def shut(self, gate: str) -> None:
        """Hold the next git of `gate` (`FETCH`, `MOVE`) at its start, and every one after it, until `open`."""
        (self.where / f"{gate}.held").unlink(missing_ok=True)
        written(self.where / f"{gate}.gate", "")

    def held(self, gate: str) -> None:
        def past() -> bool:
            return gate == MOVE and bool(self.world.remote_refs(self.clone, "refs/tessera/fetched/"))

        until(lambda: self._read(f"{gate}.held") or past(), f"a git held at the gate {gate}")
        assert self._read(f"{gate}.held"), "the fetch wrote the clone's view of the ledgers itself, with no move after it"

    def open(self, gate: str) -> None:
        (self.where / f"{gate}.gate").unlink(missing_ok=True)

    def slow(self, seconds: float) -> None:
        """Every git the engine starts takes `seconds` of its clock before it runs."""
        written(self.where / "slow", str(seconds))

    def refuse(self) -> None:
        """The operating system finds no git to start for a fetch."""
        written(self.where / "refuse", "")

    def log(self) -> str:
        path = self.runtime / "engine.log"
        return path.read_text("utf-8", "replace") if path.exists() else ""

    def outcomes(self) -> list[str]:
        """The outcome of each session's fetch that has ended, in the log's order."""
        return [found["outcome"] for found in ENDED.finditer(self.log())]

    def ended(self, count: int) -> list[str]:
        """The outcomes, once `count` session's fetches have ended."""
        try:
            until(lambda: len(self.outcomes()) >= count, "")
        except AssertionError:
            raise AssertionError(f"the engine's log never says how {count} session's fetches ended: {self.log()}") from None
        return self.outcomes()

    def kill(self) -> None:
        """The engine's process alone ended, as by a crash."""
        pid = self.pid()
        assert pid is not None, "no engine to kill"
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, timeout=30, check=True)
        else:
            import signal
            os.kill(pid, signal.SIGKILL)
        until(lambda: not alive(pid), "the killed engine's end")


def release(world: World) -> None:
    """Every gate of the world's engines opened and every connection it holds ended, so that the world can stop them."""
    for gate in (world.root / "steered").glob("*/*.gate"):
        gate.unlink(missing_ok=True)
    for remote in world.root.glob("*-remote/upload-pack.py"):
        written(remote.with_name("end"), "")
