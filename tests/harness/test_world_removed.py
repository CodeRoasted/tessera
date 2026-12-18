"""Proof of `support.world.removed`, how a test makes a derived index cold: the directory is gone once it returns, or
the test fails. `shutil.rmtree(..., ignore_errors=True)`, which the tests used before, left behind a record a stopped
engine's process still held on Windows, and the test read the index as warm: `check` scanned 3 notes of 6
(`test_a_file_the_working_tree_holds_as_committed_is_scanned_once`, hosted windows-2025, runs 50195192089 and its
second attempt, 2026-12-18).

Determinism: a file held open by this process stands for the stopped engine's; its handle is closed at the deletion's
first retry (`runtime.time.sleep` patched), never after a time."""

from __future__ import annotations

import os

import pytest

from support.world import removed, write_lf
from tessr.foundation import runtime

WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="an open file refuses its deletion on Windows alone")


def test_a_directory_is_absent_once_removed_and_an_absent_one_is_no_failure(tmp_path):
    index = tmp_path / "index"
    (index / "1" / "citations").mkdir(parents=True)
    write_lf(index / "1" / "citations" / "a.json", "{}\n")
    removed(index)
    assert not index.exists()
    removed(index)


@WINDOWS_ONLY
def test_a_record_held_while_its_index_is_removed_is_waited_for_never_left_behind(monkeypatch, tmp_path):
    """A record held open when the deletion starts and let go at its first retry: the index is gone once `removed`
    returns."""
    record = tmp_path / "index" / "1" / "citations" / "a.json"
    record.parent.mkdir(parents=True)
    write_lf(record, "{}\n")
    held = open(record, "rb")
    sleep = runtime.time.sleep

    def let_go(seconds: float) -> None:
        if not held.closed:
            held.close()
        sleep(seconds)

    monkeypatch.setattr(runtime.time, "sleep", let_go)
    try:
        removed(tmp_path / "index")
    finally:
        held.close()
    assert not (tmp_path / "index").exists()


@WINDOWS_ONLY
def test_a_record_held_past_the_retries_fails_the_removal(monkeypatch, tmp_path):
    """A record held open throughout: `removed` raises the refusal, so the test that wanted a cold index fails there,
    naming the file, never later on a warm one."""
    record = tmp_path / "index" / "1" / "citations" / "a.json"
    record.parent.mkdir(parents=True)
    write_lf(record, "{}\n")
    monkeypatch.setattr(runtime, "RETRY_SECONDS", 0.05)
    with open(record, "rb"), pytest.raises(PermissionError):
        removed(tmp_path / "index")
    assert record.exists()
