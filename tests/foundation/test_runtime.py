"""Per-clone runtime writes hold exactly their bytes on every OS (AC-188): no line-ending
translation by a text-mode descriptor, so a CR LF already in the data is never doubled; and a write survives a
reader holding the file (AC-190): retried for 2 s, then refused naming the path, the old bytes intact."""

from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager

import pytest

from support.world import SYMLINKS, WAIT_SECONDS, joined, write_lf
from tessr.foundation import clonefiles, opened, runtime
from tessr.foundation.runtime import RETRY_INTERVAL_SECONDS, RETRY_SECONDS, write_atomic

MIXED = b"one\ntwo\r\nthree\n"
SECOND_NS = 1_000_000_000


class Clock:
    """The retry's clock, read by `write_atomic` in place of the `time` module: `monotonic()` reads `now_ns`, which
    only `sleep` moves, by the whole nanoseconds asked. The retry's length is then a count of its sleeps, whatever the
    machine's load."""

    def __init__(self) -> None:
        self.now_ns = 0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now_ns / SECOND_NS

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now_ns += round(seconds * SECOND_NS)


def test_write_atomic_stores_exactly_its_bytes(tmp_path):
    path = tmp_path / "record"
    write_atomic(path, MIXED)
    assert path.read_bytes() == MIXED, f"wrote {MIXED!r}, stored {path.read_bytes()!r}"
    write_atomic(path, path.read_bytes())
    assert path.read_bytes() == MIXED, f"rewriting its own bytes stored {path.read_bytes()!r}"
    assert [entry.name for entry in tmp_path.iterdir()] == ["record"], "a temporary file was left"


@contextmanager
def reading(path, seconds: float):
    opened = threading.Event()

    def hold() -> None:
        with open(path, "rb"):
            opened.set()
            time.sleep(seconds)

    reader = threading.Thread(target=hold)
    reader.start()
    try:
        assert opened.wait(timeout=WAIT_SECONDS), f"the reader had not opened {path.name} {WAIT_SECONDS:g} s later"
        yield
    finally:
        joined(reader, f"the reader holding {path.name} for {seconds:g} s", seconds + WAIT_SECONDS)


def test_ac190_a_write_completes_while_a_reader_holds_the_file_briefly(tmp_path):
    path = tmp_path / "engine.json"
    write_atomic(path, b"old\n")
    with reading(path, 0.2):
        write_atomic(path, b"new\n")
    assert path.read_bytes() == b"new\n", path.read_bytes()
    assert [entry.name for entry in tmp_path.iterdir()] == ["engine.json"], "a temporary file was left"


@pytest.mark.skipif(os.name != "nt", reason="POSIX replaces a file a reader holds open")
def test_ac190_a_write_held_off_for_5_s_fails_after_2_s_naming_the_path(tmp_path, monkeypatch):
    path = tmp_path / "engine.json"
    write_atomic(path, b"old\n")
    clock = Clock()
    monkeypatch.setattr(runtime, "time", clock)
    with reading(path, 5.0):
        with pytest.raises(PermissionError) as refused:
            write_atomic(path, b"new\n")
    assert clock.sleeps and set(clock.sleeps) == {RETRY_INTERVAL_SECONDS}, f"slept {sorted(set(clock.sleeps))} s"
    waited = clock.now_ns / SECOND_NS
    assert waited == RETRY_SECONDS, f"gave up {waited} s after the first refusal, expected {RETRY_SECONDS} s"
    assert "engine.json" in str(refused.value), str(refused.value)
    assert path.read_bytes() == b"old\n", path.read_bytes()
    assert [entry.name for entry in tmp_path.iterdir()] == ["engine.json"], "a temporary file was left"


def refused_twice(monkeypatch, owner, name: str, target) -> list[object]:
    """`owner.name` refusing its first two calls on `target` with `PermissionError`, as Windows refuses a file a
    process that has just ended, or a rename onto it, still holds; the calls refused, in order."""
    real = getattr(owner, name)
    refused: list[object] = []

    def flaky(subject, *args, **kwargs):
        if str(subject) == str(target) and len(refused) < 2:
            refused.append(subject)
            raise PermissionError(13, "Permission denied", str(subject))
        return real(subject, *args, **kwargs)

    monkeypatch.setattr(owner, name, flaky)
    return refused


def test_a_read_refused_for_a_moment_is_retried(tmp_path, monkeypatch):
    path = tmp_path / "record.json"
    path.write_bytes(MIXED)
    clock = Clock()
    monkeypatch.setattr(runtime, "time", clock)
    refused = refused_twice(monkeypatch, clonefiles, "content", path)
    assert runtime.read_bytes(path) == MIXED
    assert len(refused) == 2 and clock.sleeps == [RETRY_INTERVAL_SECONDS] * 2, (refused, clock.sleeps)


def test_a_tree_whose_deletion_is_refused_for_a_moment_is_deleted(tmp_path, monkeypatch):
    import shutil

    tree = tmp_path / "tessr-objects-x"
    (tree / "ab").mkdir(parents=True)
    (tree / "ab" / "cdef").write_bytes(b"object")
    os.chmod(tree / "ab" / "cdef", 0o444)
    clock = Clock()
    monkeypatch.setattr(runtime, "time", clock)
    refused = refused_twice(monkeypatch, shutil, "rmtree", tree)
    runtime.remove_tree(tree)
    assert not tree.exists() and len(refused) == 2, refused


@SYMLINKS
def test_a_link_made_for_a_file_leads_to_a_file_only_while_its_target_is_one(tmp_path):
    """The configuration as C1 opens it (AC-225, key 17): a symbolic link made for a file, whose target is a file, then
    a directory, then nothing. On Windows the stat of such a link is refused while its target is a directory
    (`PermissionError [WinError 5]`, which made `Path.is_file()` raise and the warm key fail); it leads to no file."""
    target = tmp_path / "registries.toml"
    target.write_bytes(b"schema = 15\n")
    link = tmp_path / "link.toml"
    link.symlink_to(target.name)
    assert clonefiles.leads_to_file(link)
    target.unlink()
    target.mkdir()
    assert not clonefiles.leads_to_file(link)
    target.rmdir()
    assert link.is_symlink() and not clonefiles.leads_to_file(link)


def test_what_is_open_and_is_no_regular_file_is_closed(tmp_path):
    # refs: ADR-29.2.5
    """A reader that refuses a pipe or a folder leaves no descriptor of it: an engine meets thousands."""
    read, write = os.pipe()
    os.close(write)
    assert not opened.opened_regular(read)
    with pytest.raises(OSError):
        os.fstat(read)
    write_lf(tmp_path / "a.md", "A.\n")
    kept = os.open(tmp_path / "a.md", os.O_RDONLY)
    try:
        assert opened.opened_regular(kept) and os.read(kept, 3) == b"A.\n"
    finally:
        os.close(kept)
