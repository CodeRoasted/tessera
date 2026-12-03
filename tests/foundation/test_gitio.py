"""AC-190: two writers of the same loose object, racing, both return its id and leave no temporary file, on every OS
(Windows refuses to replace the read-only object another writer just put in place: `PermissionError` on
Windows 11, CPython 3.12.10, surveyed 2026-10-28)."""

from __future__ import annotations

import threading

from support.world import WAIT_SECONDS, joined, run_bounded
from tessr.foundation.gitio import Git

ROUNDS = 200


def test_ac190_two_writers_of_one_loose_object_both_return_its_id(tmp_path):
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    git = Git(tmp_path)
    for round_number in range(ROUNDS):
        data = b"round %d\n" % round_number
        expected = git.object_oid("blob", data)
        start = threading.Barrier(2)
        returned: list[str] = []
        failures: list[BaseException] = []

        def write() -> None:
            try:
                start.wait(timeout=WAIT_SECONDS)
                returned.append(git.write_object("blob", data))
            except BaseException as exc:
                failures.append(exc)

        writers = [threading.Thread(target=write) for _ in range(2)]
        for writer in writers:
            writer.start()
        for writer in writers:
            joined(writer, f"a writer of round {round_number}")
        assert not failures and returned == [expected, expected], (round_number, returned, failures)
    leftovers = sorted(path.name for path in (tmp_path / ".git/objects").rglob(".tmp-*"))
    assert leftovers == [], f"temporary files left: {leftovers}"
    fsck = run_bounded(["git", "fsck", "--strict"], cwd=tmp_path, capture_output=True, encoding="utf-8")
    assert fsck.returncode == 0, fsck.stderr


def test_ac224_a_blob_git_cannot_open_by_its_path_is_named_from_the_bytes_read(tmp_path):
    """`committed_bytes` names the blob of the bytes its caller read: where git cannot open a path that the caller read,
    as `docs/nul.md` on Windows 11, whose Python opens it and whose git takes it for the device NUL, or a file gone
    since its read, the blob is the id of those bytes, and the other paths' ids are unchanged."""
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    git = Git(tmp_path)
    (tmp_path / "kept.md").write_bytes(b"# Kept\n")
    read = {"kept.md": b"# Kept\n", "gone.md": b"# Gone\n"}
    assert git.committed_bytes(read, {}) == {path: (git.object_oid("blob", data), data) for path, data in read.items()}
