"""What an engine killed between the write of a temporary file and the rename that ends the write (`write_atomic`)
leaves in the working tree: the document whole, and the temporary file beside it."""

from __future__ import annotations

import pytest

from support.world import SRC, path_first, write_lf, write_sitecustomize

KILLED_AT_THE_RENAME = '''
import os, signal, sys
if "tessr.engine.engine" in sys.orig_argv:
    def _killed(event, args):
        if event == "os.rename" and os.path.basename(str(args[0])).startswith(".notes.md."):
            os.kill(os.getpid(), signal.SIGKILL)
    sys.addaudithook(_killed)
'''


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "nothing removes the temporary file a killed write leaves beside a document, and `git add -A` commits it"))
def test_the_temporary_file_of_a_killed_write_is_gone_once_the_same_command_has_run_again(world):
    clone = world.clone(world.seeded_remote(), "clone")
    minted = world.tessr(clone, "mint", "dec", "Cache reads", "--provisional")
    assert minted.code == 0, minted.err
    write_lf(clone / "notes.md", f"As {minted.out.split()[0]} says.\n")
    world.git(clone, "switch", "-q", "-c", "work")
    world.commit_all(clone, "a draft")
    world.tessr(clone, "system", "engine", "stop")
    write_sitecustomize(world.root / "killed", KILLED_AT_THE_RENAME)
    killed = world.tessr(clone, "sync", env={"PYTHONPATH": path_first(world.root / "killed", str(SRC))})
    left = [path.name for path in clone.glob(".notes.md.*")]
    if killed.code == 0 or not left:
        pytest.fail(f"the engine was not killed at the rename: exit {killed.code}, {left}", pytrace=False)
    for argv in (("sync",), ("fix",), ("check",)):
        world.tessr(clone, *argv)
    world.git(clone, "add", "-A")
    staged = world.git(clone, "diff", "--cached", "--name-only").splitlines()
    assert not [name for name in staged if name.endswith(".tmp")], staged
