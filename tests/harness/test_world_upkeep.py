"""A fixture's git ends its automatic maintenance before the command that starts it returns. Detached, as git runs it by
default, the maintenance of a remote goes on after the push that filled it: a test that copies the repository then meets
`objects/maintenance.lock`, there when the copy lists the folder and gone when it reads the file (hosted run
51527355905)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.kbrepos import Sandbox
from support.world import EXAMPLE_REGISTRIES, write_lf

SLOW = '#!/bin/sh\nsleep 1\ntouch "{done}"\n'


def with_slow_upkeep(git, remote: Path) -> Path:
    """`remote`, whose next push starts a maintenance of a second or more; the file it leaves when it is done."""
    done = remote.parent / "upkeep-done"
    for key, value in (("receive.unpackLimit", "1"), ("gc.autoPackLimit", "1")):
        git(remote, "config", key, value)
    hook = remote / "hooks/pre-auto-gc"
    hook.parent.mkdir(exist_ok=True)
    write_lf(hook, SLOW.format(done=done.as_posix()))
    hook.chmod(0o755)
    return done


def pushed_until_kept(push, done: Path) -> None:
    """`push` run until a push ends with the maintenance done: the third holds more packs than the limit."""
    for number in range(3):
        push(number)
    assert done.exists(), "the push returned while the remote's maintenance still ran"


@pytest.mark.parametrize("act", ["git push", "tessr mint"])
def test_a_push_of_a_world_ends_the_remote_s_maintenance(world, act):
    remote = world.seeded_remote(EXAMPLE_REGISTRIES)
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    done = with_slow_upkeep(world.git, remote)

    def push(number: int) -> None:
        if act == "tessr mint":
            minted = world.tessr(clone, "mint", "dec", f"Decision {number}")
            assert minted.code == 0, minted.err
        else:
            write_lf(clone / f"{number}.txt", f"{number}\n")
            world.commit_all(clone, f"file {number}")
            world.git(clone, "push", "-q", "origin", "main")
    pushed_until_kept(push, done)


def test_a_push_of_a_knowledge_sandbox_ends_the_remote_s_maintenance(tmp_path):
    box = Sandbox(tmp_path / "box")
    remote, clone = box.root / "remote.git", box.root / "clone"
    box.git(box.root, "init", "-q", "--bare", str(remote))
    box.git(box.root, "clone", "-q", str(remote), str(clone))
    done = with_slow_upkeep(box.git, remote)

    def push(number: int) -> None:
        box.write(clone / f"{number}.txt", f"{number}\n")
        box.git(clone, "add", "-A")
        box.git(clone, "commit", "-q", "-m", f"file {number}")
        box.git(clone, "push", "-q", "origin", "main")
    pushed_until_kept(push, done)
