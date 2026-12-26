"""A file is written whole or not at all: every byte, its sync, its close and its rename seen to succeed before the old
file is replaced, else the old file keeps its bytes, the temporary file is gone and the refusal names the file. A disk
is full in two ways here: `filling`, a write that takes only the bytes that are free, then is refused `ENOSPC`, as a full
file system answers on every OS; and `RLIMIT_FSIZE`, where the kernel itself cuts a write at the limit."""

from __future__ import annotations

import errno
import os
import sys
import textwrap

import pytest

from support.world import SRC, run_bounded
from tessr.foundation.gitio import Git
from tessr.foundation.runtime import Unwritten, write_atomic, write_new, write_private
from tessr.kb.export import write as export
from tessr.foundation.errors import TesseraError

OLD = b"the user's words\n" * 100
NEW = b"the rewritten words\n" * 2000
FREE = 4096


def filling(monkeypatch, free: int, refusal: int = errno.ENOSPC) -> None:
    """`os.write` on a disk of `free` bytes: it stores what fits and answers how many, and refuses a write once nothing
    does."""
    real, left = os.write, [free]

    def write(fd: int, data) -> int:
        taken = min(len(data), left[0])
        if taken == 0 and len(data):
            raise OSError(refusal, os.strerror(refusal))
        left[0] -= taken
        return real(fd, bytes(data[:taken]))

    monkeypatch.setattr(os, "write", write)


def names(directory) -> list[str]:
    return sorted(entry.name for entry in directory.iterdir())


@pytest.mark.parametrize("write", [write_atomic, write_private])
@pytest.mark.parametrize("refusal", [errno.ENOSPC, errno.EDQUOT] if hasattr(errno, "EDQUOT") else [errno.ENOSPC])
@pytest.mark.parametrize("free", [0, 1, FREE, len(NEW) - 1])
def test_a_file_that_does_not_fit_keeps_its_old_bytes_and_the_refusal_names_it(tmp_path, monkeypatch, write, refusal,
                                                                               free):
    path = tmp_path / "notes.md"
    path.write_bytes(OLD)
    filling(monkeypatch, free, refusal)
    with pytest.raises(Unwritten) as refused:
        write(path, NEW)
    assert path.read_bytes() == OLD, f"{len(path.read_bytes())} bytes of {len(OLD)}"
    assert names(tmp_path) == ["notes.md"], "a temporary file was left"
    assert (refused.value.errno, refused.value.filename) == (refusal, str(path))


@pytest.mark.parametrize("write", [write_atomic, write_private])
def test_a_write_taken_in_pieces_is_stored_whole(tmp_path, monkeypatch, write):
    real = os.write
    monkeypatch.setattr(os, "write", lambda fd, data: real(fd, bytes(data[:1000])))
    write(tmp_path / "notes.md", NEW)
    assert (tmp_path / "notes.md").read_bytes() == NEW


@pytest.mark.parametrize("step", ["fsync", "close", "replace"])
def test_a_disk_that_refuses_only_at_a_later_step_replaces_nothing(tmp_path, monkeypatch, step):
    """A file system that gives its room late refuses at the sync or at the close, never at the write."""
    path = tmp_path / "notes.md"
    path.write_bytes(OLD)
    real = getattr(os, step)

    def refuse(*args):
        if step == "close":
            real(*args)
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    with monkeypatch.context() as patch:
        patch.setattr(os, step, refuse)
        with pytest.raises(Unwritten) as refused:
            write_atomic(path, NEW)
    assert path.read_bytes() == OLD and names(tmp_path) == ["notes.md"]
    assert refused.value.filename == str(path)


def test_a_refused_write_keeps_the_kind_of_its_error(tmp_path):
    with pytest.raises(FileNotFoundError) as refused:
        write_atomic(tmp_path / "gone" / "notes.md", NEW)
    assert isinstance(refused.value, Unwritten)


@pytest.mark.parametrize("free", [0, 1, FREE, len(NEW) - 1])
def test_a_new_file_that_does_not_fit_is_not_there(tmp_path, monkeypatch, free):
    filling(monkeypatch, free)
    with pytest.raises(Unwritten) as refused:
        write_new(tmp_path / "docs" / "DEC-1.md", NEW)
    assert names(tmp_path / "docs") == []
    assert refused.value.filename == str(tmp_path / "docs" / "DEC-1.md")


def test_a_new_file_never_replaces_one_that_stands(tmp_path):
    path = tmp_path / "docs" / "DEC-1.md"
    assert write_new(path, NEW) is True and path.read_bytes() == NEW
    assert write_new(path, OLD) is False and path.read_bytes() == NEW
    assert write_new(path / "under-a-file.md", OLD) is False


@pytest.mark.parametrize("name", ["p" * 251 + ".md", "\u00e9" * 126 + ".md"])
def test_a_file_whose_name_is_as_long_as_a_name_may_be_is_written(tmp_path, name):
    path = tmp_path / name
    assert write_new(path, OLD) is True
    write_atomic(path, NEW)
    assert path.read_bytes() == NEW and names(tmp_path) == [name]


def test_a_process_killed_while_it_makes_a_new_file_leaves_no_part_of_it(tmp_path, monkeypatch):
    """The process as it stands at its first write, half of the bytes taken: what a kill would leave at the path."""
    path = tmp_path / "DEC-1.md"
    real, seen = os.write, []

    def halfway(fd: int, data) -> int:
        taken = real(fd, bytes(data[:len(data) // 2 or 1]))
        seen.append(path.read_bytes())
        return taken

    monkeypatch.setattr(os, "write", halfway)
    assert write_new(path, NEW) is True and path.read_bytes() == NEW
    assert set(seen) == {b""}


def test_a_git_object_that_does_not_fit_is_not_in_the_store(tmp_path, monkeypatch):
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True)
    git = Git(tmp_path)
    data = os.urandom(3 * FREE)
    objects = git.objects_dir()
    before = sorted(path for path in objects.rglob("*") if path.is_file())
    with monkeypatch.context() as patch:
        filling(patch, FREE)
        with pytest.raises(Unwritten):
            git.write_object("blob", data)
    assert sorted(path for path in objects.rglob("*") if path.is_file()) == before
    oid = git.write_object("blob", data)
    assert run_bounded(["git", "cat-file", "blob", oid], cwd=tmp_path, capture_output=True).stdout == data


def test_a_knowledge_file_that_does_not_fit_is_refused_naming_it(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # an export asks whether its working directory is in a clone
    path = tmp_path / "team.kb"
    path.write_bytes(OLD)
    filling(monkeypatch, FREE)
    with pytest.raises(TesseraError) as refused:
        export(path, NEW)
    diag = refused.value.diagnostics[0]
    assert (diag.location, "No space left on device" in diag.found) == (str(path), True), diag
    assert path.read_bytes() == OLD and names(tmp_path) == ["team.kb"]


@pytest.mark.skipif(os.name == "nt", reason="Windows sets no limit on a file's size")
@pytest.mark.parametrize("call", ["write_atomic(path, NEW)", "write_new(path.with_name('new.md'), NEW)"])
def test_a_write_the_kernel_cuts_short_changes_no_file(tmp_path, call):
    """`RLIMIT_FSIZE` stands for a full disk as the kernel's own short write: `write(2)` stores the bytes up to the limit
    and answers their count, and the next is refused, as on a disk whose last free block it filled."""
    path = tmp_path / "notes.md"
    path.write_bytes(OLD)
    source = f"""
        import resource, sys
        from pathlib import Path
        from tessr.foundation.runtime import write_atomic, write_new
        resource.setrlimit(resource.RLIMIT_FSIZE, ({FREE}, resource.RLIM_INFINITY))
        path, NEW = Path(sys.argv[1]), b"x" * {len(NEW)}
        try:
            {call}
        except OSError as refused:
            print(refused.filename)
            sys.exit(3)
    """
    done = run_bounded([sys.executable, "-c", textwrap.dedent(source), str(path)], capture_output=True,
                       encoding="utf-8", env={**os.environ, "PYTHONPATH": str(SRC)})
    assert done.returncode == 3, (done.returncode, done.stdout, done.stderr)
    assert path.read_bytes() == OLD and names(tmp_path) == ["notes.md"]
