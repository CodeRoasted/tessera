"""What an engine killed between the write of a temporary file and the rename that ends the write (`write_atomic`)
leaves in the working tree: the document whole, and the temporary file beside it.

No record says who removes that file, so this is a gap in the records and no broken promise: the test states what a
reader would expect, and it stays an expected failure until a record decides it. A step before the last `git add -A`
that fails raises `RuntimeError` (`arranging`), never the failure expected."""

from __future__ import annotations

import pytest

from support.arranging import arranging
from support.world import SRC, path_first, write_lf, write_sitecustomize

# `os._exit` ends the process at once: Windows has no `SIGKILL`, and on macOS the rename ran before the signal came.
KILLED_AT_THE_RENAME = '''
import os, sys
if "tessr.engine.engine" in sys.orig_argv:
    def _killed(event, args):
        if event == "os.rename" and os.path.basename(str(args[0])).startswith(".notes.md."):
            os._exit(9)
    sys.addaudithook(_killed)
'''


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a gap in the records, no broken promise: no record says who removes the temporary file that a killed write leaves "
    "beside a document; nothing does, and `git add -A` takes it"))
def test_the_temporary_file_of_a_killed_write_is_gone_once_the_same_command_has_run_again(world):
    with arranging("the set-up"):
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
        assert killed.code != 0 and left, f"the engine was not killed at the rename: exit {killed.code}, {left}"
    with arranging("a command after the kill"):
        for argv in (("sync",), ("fix",), ("check",)):
            world.tessr(clone, *argv)
        world.git(clone, "add", "-A")
        staged = world.git(clone, "diff", "--cached", "--name-only").splitlines()
    assert not [name for name in staged if name.endswith(".tmp")], staged
