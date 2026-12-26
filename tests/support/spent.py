"""The processor time of a command, that of its clone's engine and of every git process either starts included
(AC-draft-f3c4e1-1), each measurement bounded: a command past its limit is killed, its engine with it. A clock is read
nowhere, so the load of the machine decides nothing."""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from support.strangers import Bench
from support.world import WAIT_SECONDS

ON_LINUX = pytest.mark.skipif(sys.platform != "linux", reason="the time of another process is read in /proc")
MOST_TIMES = 8
"""How many times the time of a text a text of four times the size may take: a linear reader takes 4, a quadratic one 16."""
LEAST_SECONDS = 0.15
"""Below it, the time of the smaller text is the noise of a process that starts."""


def below(pid: int) -> list[int]:
    """The processes below `pid` now."""
    found = []
    with contextlib.suppress(FileNotFoundError, ProcessLookupError):
        for task in Path(f"/proc/{pid}/task").iterdir():
            for child in map(int, (task / "children").read_text("ascii").split()):
                found += [child, *below(child)]
    return found


def spent(pid: int) -> float:
    """The processor time of `pid`, of the processes below it, and of its children that ended."""
    ticks = 0
    for one in (pid, *below(pid)):
        with contextlib.suppress(FileNotFoundError, ProcessLookupError):
            ticks += sum(map(int, Path(f"/proc/{one}/stat").read_text("ascii").rsplit(")", 1)[1].split()[11:15]))
    return ticks / os.sysconf("SC_CLK_TCK")


def _ended() -> float:
    """The processor time of the children of this process that ended."""
    times = os.times()
    return times.children_user + times.children_system


def _engine(repo: Path) -> int:
    pid = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    assert Path(f"/proc/{pid}").is_dir(), "no engine serves the clone"
    return pid


def _killed(*pids: int) -> None:
    for pid in pids:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)


def seconds_of(bench: Bench, *argv: str, code: int | None = None, limit: float) -> float:
    """The processor time of `argv`, `tessr` or git, and of the engine that serves the clone; `limit` once it is passed.
    The engine was started before, and is killed with the command where the limit is passed."""
    engine = _engine(bench.here.repo)
    before, ended = spent(engine), _ended()
    env = {**bench.here.world.env, "GIT_EDITOR": "false", **bench.here.env}
    proc = subprocess.Popen(argv, cwd=bench.here.repo, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        time.sleep(0.02)
        if spent(engine) - before + spent(proc.pid) > limit:
            _killed(engine, *below(engine), *below(proc.pid), proc.pid)
            proc.wait(timeout=WAIT_SECONDS)
            return limit
    if code is not None and proc.returncode != code:
        _killed(engine, *below(engine))  # a client that gave up leaves it at work
        raise AssertionError(f"{argv}: exit {proc.returncode}, not {code}")
    assert _engine(bench.here.repo) == engine, f"{argv}: another engine answered"
    return spent(engine) - before + _ended() - ended


def assert_linear(measured: Callable[[int, float], float], few: int, empty: Callable[[], float], tries: int = 2) -> None:
    """Four times `few` takes at most `MOST_TIMES` its time. `measured(size, limit)` gives the time of one run, whose cost
    with no text is `empty`; a time past `limit` is not waited for. One pair of runs that passes is enough: noise adds
    time to a run and takes none away."""
    told = []
    for _ in range(tries):
        fixed = empty()
        short = max(measured(few, 60.0) - fixed, LEAST_SECONDS)
        assert short < 50, f"{few} took {short:.1f} s: no measure"
        limit = fixed + short * MOST_TIMES
        long = measured(4 * few, limit + 0.5)
        print(f"{few}: {short:.2f} s, {4 * few}: {long - fixed:.2f} s, beside {fixed:.2f} s of a command with no text", flush=True)
        if long <= limit:
            return
        told.append(f"{few}: {short:.2f} s, {4 * few}: {'more than ' if long > limit + 0.49 else ''}{long - fixed:.2f} s")
    raise AssertionError("; ".join(told))
