"""An engine's start against a refused engine lock (AC-236, UG-21.1). A refusal is not proof that an engine serves the clone: a
client waiting for its engine probes the lock (`held()`), taking it for an instant, and an engine starting in that
instant is refused too. So the engine tries the lock again for a bounded window before it reports another engine.

The race is made, not waited for. The test takes the lock as a probe does, and the engine runs under an audit hook
(`fcntl.flock`, `msvcrt.locking`: the OS lock calls of ADR-3.2) that counts its attempts on the engine lock and, at its
second attempt, waits until the test has let the lock go. The outcome depends on no sleep and no scheduler: the first
attempt is refused because the test holds the lock, the second is made after the test released it."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

from support.builds import engine_stopped
from tessr.doors.client import _engine_interpreter
from tessr.foundation.lock import open_lock, try_lock, unlock
from tessr.foundation.runtime import Runtime

REFUSAL = "another engine already serves this clone"
STAMP = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z"
"""The UTC time every line of the engine log starts with, followed by one space (UG-19.1)."""
LAST_ATTEMPT = 11
"""The most lock attempts a refused start makes: one at start, then each at least `SPACING_SECONDS` after the one
before."""
SPACING_SECONDS = 0.010
"""The least time between two lock attempts of one start."""
FAILURE_BOUND_SECONDS = 30
"""How long a test waits for an event before it fails: a bound on a defect, never a condition of a pass."""

HOOKED_ENGINE = r"""
import os, runpy, sys, time
lock, attempts_path, released_path, held_at = sys.argv[1:5]
target = os.stat(lock)
if os.name == "nt":
    import msvcrt
    EVENT, takes = "msvcrt.locking", lambda mode: mode != msvcrt.LK_UNLCK
else:
    import fcntl
    EVENT, takes = "fcntl.flock", lambda operation: bool(operation & fcntl.LOCK_EX)
attempts = 0

def hook(event, args):
    global attempts
    if event != EVENT or not takes(args[1]):
        return
    try:
        if not os.path.samestat(os.fstat(args[0]), target):
            return
    except OSError:
        return
    attempts += 1
    with open(attempts_path, "a", encoding="utf-8") as out:
        out.write(f"{time.monotonic()!r}\n")
    if attempts == int(held_at):
        while not os.path.exists(released_path):
            time.sleep(0.001)

sys.addaudithook(hook)
sys.argv = ["tessr.engine.engine", *sys.argv[5:]]
runpy.run_module("tessr.engine.engine", run_name="__main__", alter_sys=True)
"""
"""The engine, `python -m tessr.engine.engine`, under the hook, which writes the monotonic time of each attempt on the
engine lock to `attempts_path`, one line each. `held_at` is the attempt that waits for the test's release; 0 makes none
wait."""


def start_hooked_engine(world, clone: Path, scratch: Path, held_at: int) -> subprocess.Popen:
    """The engine started as the client starts it (`Client._start`): by the interpreter the client starts it with
    (`client._engine_interpreter`), so the process started is the one `engine.json` names, a virtual environment's
    launcher on Windows being bypassed, its output appended to the clone's `engine.log`."""
    runtime = Runtime(clone / ".git")
    env = dict(world.env)
    interpreter = _engine_interpreter(env)
    with open(runtime.log_path, "ab") as log:
        return subprocess.Popen(
            [interpreter, "-c", HOOKED_ENGINE, str(runtime.lock_path), str(scratch / "attempts"),
             str(scratch / "released"), str(held_at), "--repo", str(clone)],
            stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=clone, env=env)


def attempt_times(scratch: Path) -> list[float]:
    path = scratch / "attempts"
    return [float(line) for line in path.read_text("utf-8").split()] if path.exists() else []


def attempts(scratch: Path) -> int:
    return len(attempt_times(scratch))


def refusals(clone: Path) -> int:
    return Runtime(clone / ".git").log_path.read_text("utf-8").count(REFUSAL)


def wait_for(event, engine: subprocess.Popen, what: str, clone: Path) -> None:
    """Wait until `event()` holds; the engine exiting first, or the failure bound passing, fails the test."""
    deadline = time.monotonic() + FAILURE_BOUND_SECONDS
    while not event():
        log = Runtime(clone / ".git").log_path.read_text("utf-8")
        assert engine.poll() is None, f"the engine exited {engine.returncode} before {what}; engine.log:\n{log}"
        assert time.monotonic() < deadline, f"no {what} within {FAILURE_BOUND_SECONDS} s; engine.log:\n{log}"
        time.sleep(0.01)


def endpoint_pid(clone: Path) -> int | None:
    """The pid `engine.json` names; None while there is none, or it cannot be read, as the client reads it: on Windows a
    reader is refused while the engine renames the file into place (`PermissionError`)."""
    path = Runtime(clone / ".git").endpoint_path
    try:
        return json.loads(path.read_text("utf-8")).get("pid")
    except (FileNotFoundError, PermissionError, json.JSONDecodeError):
        return None


def stop(world, clone: Path, engine: subprocess.Popen) -> None:
    stopped = world.tessr(clone, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    engine.wait(timeout=FAILURE_BOUND_SECONDS)
    assert engine_stopped(clone), "the engine still holds the engine lock after its stop"


def test_ac236_an_engine_started_while_a_probe_holds_the_lock_serves(world, tmp_path):
    """The probe's instant is the first attempt's refusal: the engine tries again, takes the lock and serves, and
    writes no refusal to `engine.log`."""
    clone = world.clone(world.seeded_remote(), "clone")
    scratch = tmp_path / "hook"
    scratch.mkdir()
    probe = open_lock(Runtime(clone / ".git").lock_path)
    assert try_lock(probe), "nothing else may hold a fresh clone's engine lock"
    engine = start_hooked_engine(world, clone, scratch, held_at=2)
    try:
        wait_for(lambda: attempts(scratch) >= 2, engine, "a second lock attempt while the probe held the lock",
                 clone)
        unlock(probe)
        os.close(probe)
        probe = None
        (scratch / "released").touch()
        wait_for(lambda: endpoint_pid(clone) == engine.pid, engine, "the engine's endpoint", clone)
        served = world.tessr(clone, "status")
        assert served.code == 0, served.err
        assert endpoint_pid(clone) == engine.pid, "status was not served by the engine started during the probe"
        assert refusals(clone) == 0, f"engine.log reports another engine, and none served the clone:\n" \
                                     f"{Runtime(clone / '.git').log_path.read_text('utf-8')}"
    finally:
        if probe is not None:
            os.close(probe)
        (scratch / "released").touch()
        if engine.poll() is None:
            stop(world, clone, engine)


def test_ac236_an_engine_started_while_an_engine_serves_exits_after_its_bounded_retries(world, tmp_path):
    """A lock held by a serving engine stays refused: the starting engine makes exactly `LAST_ATTEMPT` attempts, then
    exits 1 having written the one refusal line to `engine.log`, and the serving engine keeps the clone."""
    clone = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(clone, "status").code == 0
    serving = endpoint_pid(clone)
    scratch = tmp_path / "hook"
    scratch.mkdir()
    log_path = Runtime(clone / ".git").log_path
    logged_before = log_path.stat().st_size if log_path.exists() else 0
    engine = start_hooked_engine(world, clone, scratch, held_at=0)
    try:
        code = engine.wait(timeout=FAILURE_BOUND_SECONDS)
        written = log_path.read_bytes()[logged_before:].decode("utf-8")
        assert code == 1, f"the second engine exited {code}; it wrote to engine.log:\n{written}"
        assert re.fullmatch(rf"{STAMP} tessr engine: {re.escape(REFUSAL)}\n", written), \
            f"the refused engine was to write the one line '<UTC time> tessr engine: {REFUSAL}' to engine.log; it " \
            f"wrote:\n{written!r}"
        times = attempt_times(scratch)
        assert len(times) == LAST_ATTEMPT, \
            f"the refused engine made {len(times)} lock attempts, not {LAST_ATTEMPT}"
        gaps = [later - earlier for earlier, later in zip(times, times[1:])]
        assert min(gaps) >= SPACING_SECONDS, \
            f"lock attempts {SPACING_SECONDS * 1000:.0f} ms apart at least were expected; the gaps, in ms: " \
            f"{[round(gap * 1000, 3) for gap in gaps]}"
        assert endpoint_pid(clone) == serving, "the refused engine changed the serving engine's endpoint"
        served = world.tessr(clone, "status")
        assert served.code == 0, served.err
        assert endpoint_pid(clone) == serving, "status was not served by the engine that held the lock"
    finally:
        if engine.poll() is None:
            engine.kill()
            engine.wait(timeout=FAILURE_BOUND_SECONDS)
        stopped = world.tessr(clone, "system", "engine", "stop")
        assert stopped.code == 0, stopped.err
        assert engine_stopped(clone), "the serving engine still holds the engine lock after its stop"
