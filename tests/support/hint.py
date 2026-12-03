"""The prompt hint's hook door run so that whether it prints is never a race (ADR-22, UG-6.3): the door prints nothing
when no engine runs (it requests a start and never waits for it) or when the answer comes after its one-second
deadline, both by design (AC-203). A test of what the door prints (AC-202, AC-300) starts the engine first and lifts
the deadline to `WAIT_SECONDS`, so a cold engine or a loaded machine changes how long the door takes, never what it
prints."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import SRC, WAIT_SECONDS, World, path_first, write_sitecustomize

HINT_DEADLINE_SHIM = """import tessr.doors.hint
tessr.doors.hint.DEADLINE_SECONDS = {seconds!r}
"""
"""A `sitecustomize` giving the hook door a deadline of `WAIT_SECONDS` in place of its one second."""


def unhurried_hint(world: World) -> dict[str, str]:
    """The environment that loads `HINT_DEADLINE_SHIM` into a `tessr` process of `world`."""
    directory = world.root / "unhurried-hint"
    directory.mkdir(exist_ok=True)
    write_sitecustomize(directory, HINT_DEADLINE_SHIM.format(seconds=float(WAIT_SECONDS)))
    return {"PYTHONPATH": path_first(directory, str(SRC))}


def hook_printed(world: World, repo: Path, prompt: str) -> str:
    """What the hook prints for `prompt`, its engine started by `tessr status` and its deadline lifted: the door exits
    0 and writes nothing to standard error, and prints nothing only when the prompt names nothing."""
    started = world.tessr(repo, "status")
    assert started.code == 0, f"status, starting the engine: exit {started.code}\n{started.out}{started.err}"
    hook = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode("utf-8")
    result = world.tessr(repo, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world), stdin=hook)
    assert result.code == 0 and result.err == "", f"{prompt!r}: {result}"
    return result.out


def hook_answer(world: World, repo: Path, prompt: str) -> dict:
    """The JSON object the hook prints for `prompt` (`hook_printed`), which must name something."""
    printed = hook_printed(world, repo, prompt)
    assert printed, f"{prompt!r}: the hook printed nothing"
    return json.loads(printed)
