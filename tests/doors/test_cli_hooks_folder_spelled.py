"""Each ordinary way to name the hooks folder leads Tessera to the folder that git runs its hooks from: `tessr setup hooks`
writes there, git runs what stands there, and each command that tells whether the hooks stand agrees."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.linked import outcome, stranger
from support.world import SYMLINKS, run_bounded, write_lf, write_sitecustomize

pytestmark = SYMLINKS

UNHOOKED = "notice[hook]: this clone has no pre-commit hook"
AT_A_TERMINAL = """
import sys as _sys
import tessr.foundation.runtime as _runtime
_runtime.is_terminal = lambda stream: stream is _sys.stderr
"""
"""Standard error is a terminal to each command: a read tells of the hooks nowhere else."""


SPELLED = {
    "git-s-own": (None, None), "relative": ("hk", "hk"), "beside-the-clone": ("../shared", "../shared"),
    "dots-before-a-link": ("deep/../way/hk", "deep/er/hk"), "with-dots": ("./deep/../hk/", "hk"), "husky": (".husky/_", ".husky/_"),
    "a-link": ("way", "deep/er"), "whole": ("{top}/hk", "hk"), "whole-with-dots": ("{top}/deep/../hk", "hk"),
    "whole-beside": ("{top}/../shared", "../shared"),
}
"""Each way: what `core.hooksPath` holds, and the folder of the working tree that it names; `way` is a link to `deep/er`."""
CASES = [("clone", way) for way in SPELLED] + [
    (where, way) for where in ("linked-worktree", "through-a-link") for way in list(SPELLED)[:4]]


@pytest.mark.parametrize(("where", "way"), CASES, ids=map("-".join, CASES))
def test_the_hooks_stand_in_the_folder_that_git_runs_them_from(world, where, way):
    # refs: AC-320, AC-303
    spelled, stands = SPELLED[way]
    clone = stranger(world)
    for hook in (clone.path / ".git/hooks").iterdir():
        if not hook.suffix:  # one that made the clone, and none of git's samples
            hook.unlink()
    top = clone.path
    if where == "linked-worktree":
        top = world.root / "trees" / "other"
        world.git(clone.path, "worktree", "add", "-q", "-b", "other", str(top))
    (top / "deep/er").mkdir(parents=True)
    os.symlink(Path("deep/er"), top / "way", target_is_directory=True)  # Windows follows no link whose text holds a "/"
    here = top
    if where == "through-a-link":
        here = world.root / "elsewhere" / "seen"
        here.parent.mkdir()
        os.symlink(top, here, target_is_directory=True)
    folder = clone.path / ".git/hooks" if stands is None else Path(os.path.normpath(top / stands))
    if spelled is not None:
        world.git(clone.path, "config", "core.hooksPath", spelled.format(top=top.as_posix()))
    write_sitecustomize(world.root / "engine-starts-shim", AT_A_TERMINAL)

    def unhooked() -> dict[str, bool]:
        """Whether each command says that no hook stands, `check` and `status` as they read, `mint` as it writes."""
        told = {}
        for argv in (("status",), ("check",), ("mint", "dec", "A title")):
            result = world.tessr(here, *argv)
            assert result.code == 0 or argv == ("check",), outcome(result)
            told[argv[0]] = UNHOOKED in result.err
        return told

    assert set(unhooked().values()) == {True}
    result = world.tessr(here, "setup", "hooks")
    assert result.code == 0, outcome(result)
    assert sorted(hook.name for hook in folder.iterdir() if hook.suffix != ".sample") == \
        ["post-merge", "post-rewrite", "pre-commit", "pre-merge-commit"]
    assert set(unhooked().values()) == {False}

    ours = (folder / "pre-commit").read_bytes()
    write_lf(folder / "pre-commit", "#!/bin/sh\necho the hook of this folder\n")
    ran = run_bounded(["git", "commit", "--allow-empty", "-m", "a change"], cwd=here, env=world.env, capture_output=True,
                      encoding="utf-8")
    assert (ran.returncode, "the hook of this folder" in ran.stdout + ran.stderr) == (0, True), ran
    (folder / "pre-commit").write_bytes(ours)

    result = world.tessr(here, "setup", "clear", "--plan")
    assert result.code == 0 and "pre-commit" in result.out, outcome(result)
