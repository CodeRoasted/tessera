"""The prompt hint's hook door run so that what it prints is never a race (ADR-22): the door waits for an engine only
within its one-second deadline, and prints why no answer came when none came by it, both by design (AC-203,
ADR-22.2.4). A test of what the door prints (AC-202, AC-300) starts the engine first and lifts the deadline to
`WAIT_SECONDS`, so a cold engine or a loaded machine changes how long the door takes, never what it prints. A test
can make the door lose time before it asks (`LOST_TIME_SHIM`), as a loaded runner does, to prove that."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import SRC, WAIT_SECONDS, World, path_first, write_sitecustomize

HINT_DEADLINE_SHIM = """import tessr.doors.hint
tessr.doors.hint.DEADLINE_SECONDS = {seconds!r}
"""
"""A `sitecustomize` giving the hook door a deadline of `WAIT_SECONDS` in place of its one second."""

LOST_TIME_SHIM = """import time as _time
import tessr.doors.client as _client
_within = _client.Client.within


def _late(self, method, path, body, deadline, session=False):
    _time.sleep({seconds!r})
    return _within(self, method, path, body, deadline, session)


_client.Client.within = _late
"""
"""A `sitecustomize` tail making the door lose `seconds` of real time just before it asks its engine
(`Client.within`), with its deadline already counted: what a loaded runner does to it, made exact. The time is slept,
so the door's deadline is passed by the clock it reads, never by a faked one."""


def unhurried_hint(world: World, lost: float = 0.0) -> dict[str, str]:
    """The environment that loads `HINT_DEADLINE_SHIM` into a `tessr` process of `world`; with `lost`, also
    `LOST_TIME_SHIM`, the door losing that many seconds before it asks."""
    return unhurried_at(world.root, lost)


def unhurried_at(root: Path, lost: float = 0.0) -> dict[str, str]:
    """`unhurried_hint`'s environment, its `sitecustomize` written under `root`."""
    directory = root / f"unhurried-hint-{lost:g}"
    directory.mkdir(exist_ok=True)
    source = HINT_DEADLINE_SHIM.format(seconds=float(WAIT_SECONDS))
    if lost:
        source += LOST_TIME_SHIM.format(seconds=float(lost))
    write_sitecustomize(directory, source)
    return {"PYTHONPATH": path_first(directory, str(SRC))}


def hook_printed(world: World, repo: Path, prompt: str, lost: float = 0.0) -> str:
    """What the hook prints for `prompt`, its engine started by `tessr status` and its deadline lifted: the door exits
    0 and writes nothing to standard error, and prints nothing only when the prompt names nothing. `lost`: the seconds
    the door loses before it asks (`unhurried_hint`)."""
    started = world.tessr(repo, "status")
    assert started.code == 0, f"status, starting the engine: exit {started.code}\n{started.out}{started.err}"
    hook = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode("utf-8")
    result = world.tessr(repo, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world, lost), stdin=hook)
    assert result.code == 0 and result.err == "", f"{prompt!r}: {result}"
    return result.out


def hook_answer(world: World, repo: Path, prompt: str, lost: float = 0.0) -> dict:
    """The JSON object the hook prints for `prompt` (`hook_printed`), which must name something."""
    printed = hook_printed(world, repo, prompt, lost)
    assert printed, f"{prompt!r}: the hook printed nothing"
    return json.loads(printed)
