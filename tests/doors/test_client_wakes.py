"""The client waits for its engine on what the engine tells it, not on a poll (UG-21.1): a cold command wakes once the
engine it started writes its ready descriptor, and `tessr system engine stop` once the connection its stop was
answered on ends, which the engine ends only after releasing its lock.

Each command runs with the client's poll period set past the harness's bound on a command (`COMMAND_SECONDS`), so a
client that waited for the period would be killed there and the test would fail naming the command: the pass is the
command's exit, never a measured latency."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.world import COMMAND_SECONDS, SRC, path_first, write_sitecustomize

POLL_SHIM = """import tessr.doors.client
tessr.doors.client.POLL_SECONDS = {seconds!r}
"""
"""A `sitecustomize` giving a `tessr` process the client's poll period `seconds` long."""


def _no_poll(directory: Path) -> dict[str, str]:
    """The environment that gives a `tessr` process a poll period twice the harness's bound on a command."""
    directory.mkdir(parents=True, exist_ok=True)
    write_sitecustomize(directory, POLL_SHIM.format(seconds=2.0 * COMMAND_SECONDS))
    return {"PYTHONPATH": path_first(directory, str(SRC))}


@pytest.fixture
def clone(world) -> Path:
    """A converged clone whose engine is stopped: the next command starts one."""
    clone = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    stopped = world.tessr(clone, "system", "engine", "stop")
    assert (stopped.code, stopped.out) == (0, "engine stopped\n"), (stopped.code, stopped.out, stopped.err)
    return clone


@pytest.mark.skipif(os.name == "nt", reason="the client gives a starting engine a pipe on POSIX alone")
def test_a_cold_command_is_answered_once_the_engine_it_started_serves(world, clone):
    status = world.tessr(clone, "status", env=_no_poll(world.root / "no-poll"))
    assert status.code == 0, status.err
    assert "registries:" in status.out, status.out


def test_engine_stop_returns_once_the_engine_lock_is_released(world, clone):
    started = world.tessr(clone, "status")
    assert started.code == 0, started.err
    stopped = world.tessr(clone, "system", "engine", "stop", env=_no_poll(world.root / "no-poll"))
    assert (stopped.code, stopped.out) == (0, "engine stopped\n"), (stopped.code, stopped.out, stopped.err)
    gone = world.tessr(clone, "system", "engine", "status")
    assert gone.out.startswith("no engine running"), gone.out
