"""AC-270: `tessr system engine stop` waits for an engine still starting, and names the working tree when none runs (UG-19.1, under
`tessr system engine stop`).

The stop is a client: it reads the engine lock, then `engine.json`, sends `shutdown` and waits for the lock. So each
state is set up by the test holding the lock itself, or through the scripted engine (`support.scripted.Scripted`),
which holds the lock, names its port and answers each connection with the bytes its script names; and the stop runs in
a process of its own, as a person runs it.

Nothing here reads a clock to decide a pass. "Started meanwhile", in the criterion "a test process writes
`engine.json` 2 s later", is an order the test fixes: the file is written once the stop is seen waiting, a thread of
its process asleep in `nanosleep` on Linux's `/proc/<pid>/task/*/wchan`, which it can only be once it has read the lock
held and found no file; so these clauses run where that wait channel is read. "Only once the lock is released" is the
same order: the second stop is seen waiting after the engine answered it that it is stopping, and the lock is released
only then. The 15 s deadline with no file is waited at 2 s, through the existing knob
(`support.world.shortened_client_waits`); that its real length is 15 s is read from the client's constant, which the
shortened run shows the message is written from."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support import scripted
from support.scripted import STOPPING, WHOLE, Scripted
from support.world import COMMAND_SECONDS, WAIT_SECONDS, World, shortened_client_waits
from tessr.doors.client import START_TIMEOUT_SECONDS
from tessr.foundation.lock import held, open_lock, try_lock, unlock
from tessr.foundation.wire import build_digest

ONE_REGISTRY = """\
schema = 14

[project]
name = "engine-stop"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
SHORT_START = 2
"""The start deadline the no-file clause is run with, in seconds, instead of `START_TIMEOUT_SECONDS`."""
LINUX_WAIT_CHANNEL = pytest.mark.skipif(not os.path.exists("/proc/self/wchan"),
                                        reason="a thread's wait channel is read from Linux's /proc")


@pytest.fixture
def clone(world: World) -> Path:
    """A clone of a repository with one Registry declared, converged, then its engine stopped and its log removed: no
    engine runs, and a log that comes back is an engine a command started."""
    remote = world.seeded_remote(ONE_REGISTRY)
    path = world.clone(remote, "clone")
    assert world.tessr(path, "setup", "converge", "--json").code == 0
    assert world.tessr(path, "system", "engine", "stop").code == 0
    (path / ".git/tessera/engine.log").unlink()
    return path


def worktree(path: Path) -> str:
    return path.resolve().as_posix()


def stop(world: World, path: Path, *flags: str, env: dict[str, str] | None = None) -> subprocess.Popen:
    if path not in world.clones:
        world.clones.append(path)
    return subprocess.Popen([sys.executable, "-m", "tessr", "system", "engine", "stop", *flags], cwd=path,
                            env={**world.env, **(env or {})}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL)


def ended(proc: subprocess.Popen) -> tuple[int, str, str]:
    try:
        out, err = proc.communicate(timeout=COMMAND_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise AssertionError(f"tessr system engine stop had not exited {COMMAND_SECONDS} s after it started") from None
    return proc.returncode, out.decode("utf-8"), err.decode("utf-8")


def asleep(proc: subprocess.Popen) -> None:
    """Returns once a thread of `proc` sleeps in `nanosleep`, the client's wait between two readings of the lock and
    the file; `proc` ending first fails the test with what it printed."""
    deadline = time.monotonic() + WAIT_SECONDS
    tasks = Path(f"/proc/{proc.pid}/task")
    while True:
        try:
            channels = [(task / "wchan").read_text("utf-8") for task in tasks.iterdir()]
        except (FileNotFoundError, ProcessLookupError):
            channels = []
        if any("nanosleep" in channel for channel in channels):
            return
        assert proc.poll() is None, f"tessr system engine stop ended before it waited: {ended(proc)}"
        assert time.monotonic() < deadline, f"tessr system engine stop never waited: {channels}"
        time.sleep(0.01)


def reached(holds, what: str) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while not holds():
        assert time.monotonic() < deadline, f"no {what} within {WAIT_SECONDS:g} s"
        time.sleep(0.01)


class LockHeld:
    """The clone's engine lock, held by the test process with no `engine.json`: an engine that has taken its lock and
    not yet written its file. `serve` then hands the lock to a scripted engine, which writes its file, without the lock
    ever being free."""

    def __init__(self, path: Path):
        self.runtime = path / ".git/tessera"
        self.fd = open_lock(self.runtime / "engine.lock")
        assert try_lock(self.fd), "an engine holds the lock"
        assert not (self.runtime / "engine.json").exists(), "engine.json exists"
        self.engine: Scripted | None = None

    def serve(self, monkeypatch: pytest.MonkeyPatch, path: Path, script: list[bytes], release_after: int | None):
        """A scripted engine of this build, on the lock this object holds: `Scripted` takes the descriptor given it."""
        monkeypatch.setattr(scripted, "open_lock", lambda _: self.fd)
        monkeypatch.setattr(scripted, "try_lock", lambda _: True)
        self.engine = Scripted(path, build_digest(), script, release_after=release_after)
        return self.engine

    def release(self) -> None:
        if self.engine is not None:
            self.engine.stop()
        else:
            unlock(self.fd)
            os.close(self.fd)


# -- no engine --------------------------------------------------------------------------------------------------

def test_ac270_with_no_engine_it_says_so_and_names_the_working_tree_as_engine_status_does(world, clone):
    text = ended(stop(world, clone))
    assert text == (0, "no engine running\n", ""), text
    code, out, err = ended(stop(world, clone, "--json"))
    assert (code, out, err) == (0, f'{{"engine":"not running","worktree":"{worktree(clone)}"}}\n', ""), (code, out, err)
    status = world.tessr(clone, "system", "engine", "status", "--json")
    assert json.loads(out)["worktree"] == status.json()["worktree"], (out, status.out)
    assert not (clone / ".git/tessera/engine.log").exists(), "the stop started an engine"


# -- an engine still starting -----------------------------------------------------------------------------------

@LINUX_WAIT_CHANNEL
def test_ac270_a_stop_started_before_the_engine_wrote_its_file_waits_for_it_and_stops_it(world, clone, monkeypatch):
    holder = LockHeld(clone)
    try:
        proc = stop(world, clone)
        asleep(proc)
        assert not (clone / ".git/tessera/engine.json").exists()
        engine = holder.serve(monkeypatch, clone, [WHOLE], release_after=1)
        code, out, err = ended(proc)
    finally:
        holder.release()
    assert (code, out, err) == (0, "engine stopped\n", ""), (code, out, err)
    assert engine.paths == ["/v1/shutdown"], engine.paths
    assert not (clone / ".git/tessera/engine.log").exists(), "the stop started an engine"


def test_ac270_with_the_lock_held_and_no_file_it_fails_unreachable_and_starts_no_engine(world, clone):
    holder = LockHeld(clone)
    try:
        waits = shortened_client_waits(world.root / "short-waits", SHORT_START)
        code, out, err = ended(stop(world, clone, "--json", env=waits))
        lock_still_held = held(clone / ".git/tessera/engine.lock")
    finally:
        holder.release()
    assert (code, err) == (2, ""), (code, out, err)
    error = json.loads(out)["error"]
    assert (error["code"], error["found"]) == (
        "E-ENGINE-UNREACHABLE", f"no answer within {SHORT_START} seconds after 0 engine starts"), error
    assert START_TIMEOUT_SECONDS == 15, "the deadline the criterion names, written by the rule the run above shows"
    assert lock_still_held, "the stop took the lock from its holder"
    assert not (clone / ".git/tessera/engine.log").exists(), "the stop started an engine"
    assert not (clone / ".git/tessera/engine.json").exists(), "an engine wrote its file"


# -- a stop during a stop ---------------------------------------------------------------------------------------

@LINUX_WAIT_CHANNEL
def test_ac270_a_stop_during_a_stop_ends_only_once_the_lock_is_released(world, clone, monkeypatch):
    """The first stop is answered and waits for the lock; the second is answered that the engine is stopping, and is
    seen waiting before the lock is released; both then end, exit 0."""
    holder = LockHeld(clone)
    try:
        engine = holder.serve(monkeypatch, clone, [WHOLE, STOPPING], release_after=None)
        first = stop(world, clone)
        reached(lambda: len(engine.paths) == 1 or first.poll() is not None, "first shutdown request")
        second = stop(world, clone)
        reached(lambda: len(engine.paths) == 2 or second.poll() is not None, "second shutdown request")
        asleep(second)
        asleep(first)
        waiting = (first.poll(), second.poll())
    finally:
        holder.release()
    assert waiting == (None, None), f"a stop ended before the lock was released: {waiting}"
    results = [ended(first), ended(second)]
    for code, out, err in results:
        assert code == 0 and err == "" and out in ("engine stopped\n", "no engine running\n"), results
    assert engine.paths == ["/v1/shutdown", "/v1/shutdown"], engine.paths


def _engine_pids(clone: Path) -> list[int]:
    """The pid of every process whose command line runs the engine for `clone`: `ps` on Linux and macOS, the CIM
    process table on Windows."""
    if os.name == "nt":
        query = "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"
        argv = ["powershell", "-NoProfile", "-NonInteractive", "-Command", query]
    else:
        argv = ["ps", "-ww", "-eo", "pid=,args="]
    listing = subprocess.run(argv, capture_output=True, encoding="utf-8", check=True, timeout=60).stdout
    return sorted(int(line.split()[0]) for line in listing.splitlines()
                  if "tessr.engine.engine" in line and f"--repo {clone}" in line)


def test_the_engine_is_the_one_process_engine_json_names(world, clone):
    """A stop on Windows waits for the process `engine.json` names to end, since until then Windows keeps the files it
    holds open from being moved or deleted (UG-19.1): so that process is the engine's only one. Started from a virtual
    environment, whose `python.exe` on Windows is a launcher that runs the interpreter as a child and outlives it by
    its own exit, holding the same engine log, the engine is started as that child directly; every process running the
    engine for the clone is the one `engine.json` names."""
    assert world.tessr(clone, "status").code == 0
    named = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    found = _engine_pids(clone)
    assert found == [named], f"engine.json names pid {named}; the processes running the clone's engine are {found}"
