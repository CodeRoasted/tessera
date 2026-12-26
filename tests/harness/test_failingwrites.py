"""`support.failingwrites` sees a file named from an open folder as it sees one named by its path, step for step, and makes
the fault at the same step; a write that no function of `os` makes is seen as none."""

from __future__ import annotations

import os
import sys

import pytest

from support.failingwrites import CREATE, DELETE, FOLDER, PUBLISH, SYNC, WRITE, FailingWrites
from support.world import run_bounded

BY_PATH = """
import os, sys
at = sys.argv[1] + "/docs/"
os.mkdir(at + "made")
fd = os.open(at + ".new.tmp", os.O_WRONLY | os.O_CREAT, 0o644)
os.write(fd, b"text")
os.fsync(fd)
os.close(fd)
os.replace(at + ".new.tmp", at + "new.md")
os.unlink(at + "old.md")
"""
FROM_THE_FOLDER = """
import os, sys
at = os.open(sys.argv[1] + "/docs", os.O_RDONLY)
os.mkdir("made", dir_fd=at)
fd = os.open(".new.tmp", os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=at)
os.write(fd, b"text")
os.fsync(fd)
os.close(fd)
os.replace(".new.tmp", "new.md", src_dir_fd=at, dst_dir_fd=at)
os.unlink("old.md", dir_fd=at)
"""
UNSEEN = "import pathlib, sys\npathlib.Path(sys.argv[1], 'docs/new.md').write_bytes(b'text')\n"
STEPS = [(FOLDER, "docs/made"), (CREATE, "docs/.new.tmp"), (WRITE, "docs/.new.tmp"), (SYNC, "docs/.new.tmp"),
         (PUBLISH, "docs/new.md"), (DELETE, "docs/old.md")]
WAYS = {"by-path": BY_PATH, "from-the-folder": pytest.param(FROM_THE_FOLDER, marks=pytest.mark.skipif(
    os.open not in os.supports_dir_fd, reason="this system names no file from an open folder"))}


def played(world, source: str, fault: str | None = None, at: int | None = None):
    """The exit code of `source`, run in another folder than the tree's, the steps seen and the names left in `docs`."""
    docs = world.root / "tree/docs"
    docs.mkdir(parents=True)
    (docs / "old.md").write_bytes(b"old")
    faults = FailingWrites(world)
    faults.arm(docs.parent, fault, at=at)
    ran = run_bounded([sys.executable, "-c", source, str(docs.parent)], cwd=world.root, env={**world.env, **faults.env},
                      capture_output=True)
    return ran.returncode, faults.steps(), sorted(os.listdir(docs))


@pytest.mark.parametrize("source", WAYS.values(), ids=WAYS)
def test_each_step_of_a_write_is_seen_by_its_whole_path(world, source):
    assert played(world, source) == (0, STEPS, ["made", "new.md"])


@pytest.mark.parametrize("at, left", list(enumerate([["old.md"], ["made", "old.md"], *[[".new.tmp", "made", "old.md"]] * 3,
                                                ["made", "new.md", "old.md"]])), ids=[step for step, _ in STEPS])
@pytest.mark.parametrize("source", WAYS.values(), ids=WAYS)
def test_a_fault_is_made_at_its_step_alone(world, source, at, left):
    code, steps, names = played(world, source, "EIO", at)
    assert (code != 0, steps, names) == (True, STEPS[:at + 1], left)


def test_a_write_that_no_function_of_os_makes_is_no_step(world):
    assert played(world, UNSEEN) == (0, [], ["new.md", "old.md"])
