"""AC-190: two writers of the same loose object, racing, both return its id and leave no temporary file, on every OS
(Windows refuses to replace the read-only object another writer just put in place: `PermissionError` on
Windows 11, CPython 3.12.10, surveyed 2026-10-28)."""

from __future__ import annotations

import threading

import pytest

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


@pytest.mark.parametrize("name", ['"{stem}"', "{stem}\r"], ids=["quoted", "trailing-cr"])
def test_a_path_one_line_of_stdin_paths_cannot_carry_is_named_from_its_own_bytes(tmp_path, name):
    """ADR-6.2: `committed_bytes` returns the blob git would commit for each path read, never another file's.
    `git hash-object --stdin-paths` drops a line's trailing carriage return and C-unquotes a line that opens with `"`,
    so a batch line for `"a.txt"` or `a.txt<CR>` names `a.txt`. Each such path beside the file it would name:
    unconverted, whose lookalike's blob the store holds, and converted (`text eol=lf`), computed in the scratch store.
    The paths are not created: a quote and a carriage return are refused in a file name on Windows, and the bytes read
    are what the blob is made of."""
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / ".gitattributes").write_bytes(b"* text eol=lf\n")
    (tmp_path / "a.txt").write_bytes(b"lookalike\n")
    (tmp_path / "a.md").write_bytes(b"lookalike md\r\n")
    run_bounded(["git", "add", "a.txt"], cwd=tmp_path, check=True, capture_output=True)
    git = Git(tmp_path)
    read = {name.format(stem="a.txt"): b"own\n", name.format(stem="a.md"): b"own md\r\n"}
    expected = {name.format(stem="a.txt"): (git.object_oid("blob", b"own\n"), b"own\n"),
                name.format(stem="a.md"): (git.object_oid("blob", b"own md\n"), b"own md\n")}
    got = git.committed_bytes(read, {})
    assert got == expected, (
        f"committed_bytes of {sorted(read)!r}:\n  got      {got!r}\n  expected {expected!r}\n"
        f"(a.txt holds b'lookalike\\n', a.md b'lookalike md\\r\\n')")


def test_a_converted_file_gone_since_its_read_is_named_from_the_bytes_read(tmp_path):
    """ADR-6.2: a file read, then deleted before `committed_bytes` names it, whose bytes git converts (`text eol=lf`)
    and whose blob the store does not hold, is computed in the scratch store from the bytes read, as an unconverted one
    is named, and the other converted file beside it is computed from its own."""
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / ".gitattributes").write_bytes(b"* text eol=lf\n")
    (tmp_path / "kept.md").write_bytes(b"# Kept\r\n")
    git = Git(tmp_path)
    read = {"kept.md": b"# Kept\r\n", "gone.md": b"# Gone\r\n"}
    expected = {path: (git.object_oid("blob", data.replace(b"\r\n", b"\n")), data.replace(b"\r\n", b"\n"))
                for path, data in read.items()}
    got = git.committed_bytes(read, {})
    assert got == expected, f"committed_bytes of {sorted(read)!r}:\n  got      {got!r}\n  expected {expected!r}"
