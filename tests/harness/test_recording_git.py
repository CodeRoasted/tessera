"""Proof of the harness's count of git processes (`support.recording_git.counting`): on a machine so slow that the client
starts a second engine, which runs git and then finds the lock taken, the count holds one engine's git alone."""

from __future__ import annotations

import pytest

from support.recording_git import counting, recorded, recording, told
from support.view import ok
from support.world import SRC, local_repo_with, one_start, path_first, write_sitecustomize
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


@pytest.mark.parametrize("counted", [True, False], ids=["counting", "recording"])
def test_an_engine_that_starts_late_is_started_twice_unless_its_git_is_counted(world, counted):
    repo = local_repo_with(world, {})
    ok(world.tessr(repo, "status"), "what a clone pays once is paid")
    ran = {}
    for late in (False, True):
        ok(world.tessr(repo, "system", "engine", "stop"), "stop")
        before = set(world.starts.glob("*.lock"))
        env, log = (counting if counted else recording)(world, f"late-{late}")
        if late:
            shim, folder = LATE.format(first=str(world.root / "first")), world.root / "late"
            if counted:
                env |= one_start(folder, shim)
            else:
                write_sitecustomize(folder, shim)
                env["PYTHONPATH"] = path_first(folder, str(SRC))
        ok(world.tessr(repo, "status", env=env), "status")
        world.stop_all()
        ran[late] = [told(call) for call in recorded(log)]
        assert len(set(world.starts.glob("*.lock")) - before) == (2 if late and not counted else 1)
    assert ran[False] and (sorted(ran[True]) == sorted(ran[False])) == counted, ran
