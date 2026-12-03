"""A copy gets its own identity (ADR-3.2, UGD-15, UG-21.1; AC-241): `clone-id` records the clone id with the device and
inode of the `$GIT_DIR` it was drawn for. A `$GIT_DIR` copied to another inode draws a new id at its first read; one
renamed within its file system keeps its inode, so its id; a file not holding the two lines is drawn again under the
lock on `clone-id.lock`; two processes that find the file to draw at once draw one id between them."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.world import SRC
from tessr.foundation.runtime import CLONE_ID_FILE, CLONE_ID_LOCK, Runtime

LEGACY_ID = "0123456789abcdef0123456789abcdef"
PROCESSES = 8
"""How many processes read a copy's `clone-id` at once: each would draw its own id but for the file's lock."""


def _git_dir(root: Path, name: str) -> Path:
    path = root / name / ".git"
    path.mkdir(parents=True)
    return path


def _place(git_dir: Path) -> str:
    stat = os.stat(git_dir)
    return f"{stat.st_dev} {stat.st_ino}"


def test_the_first_read_draws_an_id_and_records_the_git_dir_s_device_and_inode(tmp_path):
    git_dir = _git_dir(tmp_path, "a")
    clone_id = Runtime(git_dir).clone_id()
    recorded = (git_dir / "tessera" / CLONE_ID_FILE).read_text("ascii")
    assert recorded == f"{clone_id}\n{_place(git_dir)}\n", recorded
    assert Runtime(git_dir).clone_id() == clone_id, "a second read drew another id"


def test_a_copied_git_dir_draws_a_new_id_and_the_original_keeps_its_own(tmp_path):
    original = _git_dir(tmp_path, "a")
    clone_id = Runtime(original).clone_id()
    copy = tmp_path / "b" / ".git"
    shutil.copytree(original, copy)
    assert (copy / "tessera" / CLONE_ID_FILE).read_text("ascii").startswith(clone_id), "the copy carries the id"
    drawn = Runtime(copy).clone_id()
    assert drawn != clone_id, f"the copy at {_place(copy)} kept the id drawn for {_place(original)}"
    assert (copy / "tessera" / CLONE_ID_FILE).read_text("ascii") == f"{drawn}\n{_place(copy)}\n"
    assert Runtime(original).clone_id() == clone_id, "the original's id changed after its copy drew one"


def test_a_git_dir_renamed_within_its_file_system_keeps_its_id(tmp_path):
    git_dir = _git_dir(tmp_path, "a")
    clone_id = Runtime(git_dir).clone_id()
    moved = tmp_path / "moved"
    os.rename(tmp_path / "a", moved)
    assert Runtime(moved / ".git").clone_id() == clone_id, "a clone moved within its file system drew a new id"


@pytest.mark.parametrize("held", [f"{LEGACY_ID}\n", f"{LEGACY_ID}\nnot a place\n", "edited by hand\n", ""],
                         ids=["one-line", "unparsable-place", "unparsable-id", "empty"])
def test_a_file_not_holding_both_lines_is_drawn_again(tmp_path, held):
    """A `clone-id` in any form but its two lines is drawn again: one line, a place or an id that does not parse, an
    empty file."""
    git_dir = _git_dir(tmp_path, "a")
    (git_dir / "tessera").mkdir()
    (git_dir / "tessera" / CLONE_ID_FILE).write_bytes(held.encode("ascii"))
    drawn = Runtime(git_dir).clone_id()
    assert drawn != LEGACY_ID, f"{held!r} kept its id"
    assert (git_dir / "tessera" / CLONE_ID_FILE).read_text("ascii") == f"{drawn}\n{_place(git_dir)}\n"
    assert (git_dir / "tessera" / CLONE_ID_LOCK).is_file(), "the draw ran under no lock on clone-id.lock"


def test_processes_reading_a_copy_at_once_draw_one_id(tmp_path):
    original = _git_dir(tmp_path, "a")
    clone_id = Runtime(original).clone_id()
    copy = tmp_path / "b" / ".git"
    shutil.copytree(original, copy)
    read = ("import sys; from pathlib import Path; from tessr.foundation.runtime import Runtime; "
            "print(Runtime(Path(sys.argv[1])).clone_id())")
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    readers = [subprocess.Popen([sys.executable, "-c", read, str(copy)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=env) for _ in range(PROCESSES)]
    answers = [reader.communicate(timeout=60) for reader in readers]
    ids = {out.decode("ascii").strip() for out, _ in answers}
    errors = [err.decode("utf-8") for _, err in answers if err]
    assert not errors, errors
    assert len(ids) == 1 and clone_id not in ids, f"{PROCESSES} readers of the copy answered {sorted(ids)}"
    assert Runtime(copy).clone_id() in ids
