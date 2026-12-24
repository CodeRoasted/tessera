"""What a write and a clone id leave when another process, or the file system, comes first: read in this process, so
that the moment is made and never waited for."""

from __future__ import annotations

import pytest

from tessr.foundation import lock
from tessr.foundation.runtime import CLONE_ID_FILE, Runtime, write_atomic

THEIRS = "0123456789abcdef0123456789abcdef"


def test_a_file_that_cannot_be_put_in_place_leaves_no_temporary_file_beside_it(tmp_path):
    """A folder stands where the document goes: the rename is refused, and `git add -A` finds nothing to take."""
    (tmp_path / "note.md").mkdir()
    with pytest.raises(OSError):
        write_atomic(tmp_path / "note.md", b"# Note\n")
    assert [path.name for path in tmp_path.iterdir()] == ["note.md"]


def test_a_clone_id_drawn_by_another_process_while_this_one_waited_for_the_lock_is_the_one_answered(tmp_path,
                                                                                                    monkeypatch):
    git_dir = tmp_path / ".git"
    (git_dir / "tessera").mkdir(parents=True)
    place = f"{git_dir.stat().st_dev} {git_dir.stat().st_ino}"
    taken = lock.exclusive

    def after_the_other(fd):
        (git_dir / "tessera" / CLONE_ID_FILE).write_bytes(f"{THEIRS}\n{place}\n".encode("ascii"))
        return taken(fd)

    monkeypatch.setattr(lock, "exclusive", after_the_other)
    assert Runtime(git_dir).clone_id() == THEIRS
    assert (git_dir / "tessera" / CLONE_ID_FILE).read_bytes() == f"{THEIRS}\n{place}\n".encode("ascii")
