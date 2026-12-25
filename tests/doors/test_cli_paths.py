"""AC-192: the CLI's paths on Windows: a command-line path on another drive than the repository is a usage error, and
every path a message names is written with `/` (the hook's, and the engine lock's in the step that finds its holder,
AC-242)."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import SimpleNamespace

import pytest

from support.world import local_repo_with
from tessr.foundation import runtime
from tessr.foundation.runtime import lock_holder_step


@pytest.mark.skipif(os.name != "nt", reason="a drive letter exists on Windows only")
def test_ac192_a_path_on_another_drive_is_a_usage_error(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"})
    other = "Y:" if Path(repo).drive.upper() == "Z:" else "Z:"
    refused = world.tessr(repo, "adopt", f"{other}/notes.md", "--json")
    error = refused.error()
    assert (refused.code, error["code"]) == (1, "E-CLI-USAGE"), refused.out
    assert error["message"] == "the path is on another drive than the repository", error


def test_ac192_the_hooks_path_is_written_with_slashes(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"})
    installed = world.tessr(repo, "setup", "hooks", "--json")
    assert installed.code == 0 and [hook["path"] for hook in installed.json()["hooks"]] == [
        ".git/hooks/pre-commit", ".git/hooks/pre-merge-commit", ".git/hooks/post-merge",
        ".git/hooks/post-rewrite"], installed.out


LOCKS = {
    "nt": (PureWindowsPath(r"C:\Users\dev\repo\.git\tessera\engine.lock"),
           "Resource Monitor (resmon), CPU, Associated Handles, searching engine.lock, lists the processes that "
           "hold an engine lock; end the one whose handle name is C:/Users/dev/repo/.git/tessera/engine.lock"),
    "posix": (PurePosixPath("/home/dev/repo/.git/tessera/engine.lock"),
              "end the process that holds this clone's engine lock, which this command names: lsof "
              "/home/dev/repo/.git/tessera/engine.lock"),
}
"""Per OS (`os.name`), a clone's engine lock as that OS writes it, and the step that finds its holder (AC-242):
each names the clone's lock path, written with `/`."""


@pytest.mark.parametrize("os_name", sorted(LOCKS))
def test_ac242_an_engine_that_keeps_its_lock_is_reported_by_the_oss_step_naming_its_lock_path(monkeypatch, os_name):
    """Both OS's steps run on every OS: the OS `lock_holder_step` reads is `runtime`'s `os.name`, which the test sets,
    and the lock is a pure path of that OS, so no file is touched."""
    lock, expected = LOCKS[os_name]
    monkeypatch.setattr(runtime, "os", SimpleNamespace(name=os_name))
    step = lock_holder_step(lock)
    assert step == expected, f"the step that finds the lock's holder on {os_name} (AC-242, AC-192): {step!r}"
    assert "\\" not in step, f"a path in the step is written with \\: {step!r}"
