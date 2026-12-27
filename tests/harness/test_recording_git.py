"""Proof of the harness's count of git processes (`support.recording_git.counting`): on a machine so slow that the client
starts a second engine, which runs git and then finds the lock taken, the count holds one engine's git alone."""

from __future__ import annotations

import time

import pytest

from support.recording_git import counting, recorded, recording, told
from support.view import ok
from support.world import SRC, local_repo_with, path_first, starts_in_flight, write_sitecustomize
from tessr.doors.client import START_INTERVAL_SECONDS

LATE = f"""
if "tessr.engine.engine" in _sys.orig_argv:
    import time as _time
    try:
        _os.close(_os.open({{first!r}}, _os.O_CREAT | _os.O_EXCL | _os.O_WRONLY))
        _time.sleep({START_INTERVAL_SECONDS + 3})
    except FileExistsError:
        pass
"""
"""Appended to the harness's `sitecustomize`: the first engine started runs only after the client's wait for it."""


def left_starting(world, name: str) -> dict[str, str]:
    """The environment whose first engine runs only after the client's wait for it, and nothing held to one start."""
    write_sitecustomize(world.root / name, LATE.format(first=str(world.root / f"{name}-first")))
    return {"PYTHONPATH": path_first(world.root / name, str(SRC))}


def test_an_engine_left_starting_by_an_earlier_command_serves_no_counted_one(world):
    repo = local_repo_with(world, {})
    ok(world.tessr(repo, "status"), "what a clone pays once is paid")
    ran = []
    for earlier in ({}, left_starting(world, "earlier")):
        world.stop_all()
        ok(world.tessr(repo, "status", env=earlier), "the earlier command")
        ok(world.tessr(repo, "system", "engine", "stop"), "stop")
        env, log = counting(world, f"counted-{len(ran)}")
        while starts_in_flight(world.starts):  # `counting` has waited for it: without that, it takes the lock here
            time.sleep(0.01)
        ok(world.tessr(repo, "status", env=env), "the counted command")
        world.stop_all()
        ran.append(sorted(told(call) for call in recorded(log)))
    assert ran[0] == ran[1] != [], ran


@pytest.mark.parametrize("counted", [True, False], ids=["counting", "recording"])
def test_an_engine_that_starts_late_is_started_twice_unless_its_git_is_counted(world, counted):
    """The `recording` side is the control: with nothing held to one start, a second engine is started and the git of
    both is recorded. Only its late run may start more than one: what it is compared with is counted, since a slow
    machine starts a second engine unasked (hosted run 52079780398)."""
    repo = local_repo_with(world, {})
    ok(world.tessr(repo, "status"), "what a clone pays once is paid")
    ran = {}
    for late in (False, True):
        world.stop_all()
        before = set(world.starts.glob("*.lock"))
        if counted or not late:
            env, log = counting(world, f"late-{late}", LATE.format(first=str(world.root / "first")) if late else "")
        else:
            env, log = recording(world, "late-True")
            env |= left_starting(world, "late")
        ok(world.tessr(repo, "status", env=env), "status")
        world.stop_all()
        ran[late] = [told(call) for call in recorded(log)]
        started = len(set(world.starts.glob("*.lock")) - before)
        assert started > 1 if late and not counted else started == 1, (late, started)
    assert ran[False] and (sorted(ran[True]) == sorted(ran[False])) == counted, ran
