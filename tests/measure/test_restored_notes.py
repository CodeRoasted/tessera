"""The counter of documents deleted, then restored with an edit (tools/measure/restored_notes.py), AC-351's second
measurement: it keys a document by the number its file name states, reads the first-parent history oldest first, and
tells a restore with an edit from a restore unchanged and from a document never deleted. The counter is a measurement
script, not a module of the package, so it is loaded from its path, and registered under its name, as its
dataclass needs."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from support.world import REPO, write_lf

COUNTER = REPO / "tools" / "measure" / "restored_notes.py"
NOTES = "notes"


def load_counter():
    spec = importlib.util.spec_from_file_location("restored_notes", COUNTER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


restored_notes = load_counter()


def commit(world, repo: Path, written: dict[str, str], deleted: tuple[str, ...] = ()) -> str:
    for rel in deleted:
        (repo / rel).unlink()
    for rel, text in written.items():
        write_lf(repo / rel, text)
    return world.commit_all(repo)


@pytest.mark.reads_repository
def test_a_note_restored_with_an_edit_is_counted_once_and_one_restored_unchanged_apart(world):
    repo = world.repo("notes")
    (repo / NOTES).mkdir()
    commit(world, repo, {f"{NOTES}/DN-001-a.md": "# A\n", f"{NOTES}/DN-002-b.md": "# B\n",
                         f"{NOTES}/DN-003-c.md": "# C\n", f"{NOTES}/DN-004-d.md": "# D\n"})
    deleting = commit(world, repo, {}, (f"{NOTES}/DN-001-a.md", f"{NOTES}/DN-002-b.md", f"{NOTES}/DN-003-c.md"))
    restoring = commit(world, repo, {f"{NOTES}/DN-001-renamed.md": "# A, revised\n", f"{NOTES}/DN-002-b.md": "# B\n"})
    commit(world, repo, {f"{NOTES}/DN-004-d.md": "# D, edited in place\n"})
    found = restored_notes.restored(repo, NOTES)
    assert found.edited == {1: (deleting, restoring)}, found
    assert found.unchanged == {2}, found


@pytest.mark.reads_repository
def test_a_history_with_no_deletion_counts_none(world):
    repo = world.repo("kept")
    (repo / NOTES).mkdir()
    commit(world, repo, {f"{NOTES}/DN-001-a.md": "# A\n"})
    commit(world, repo, {f"{NOTES}/DN-001-a.md": "# A, edited\n"})
    found = restored_notes.restored(repo, NOTES)
    assert (found.edited, found.unchanged) == ({}, set()), found


@pytest.mark.reads_repository
def test_a_rename_with_an_edit_within_one_commit_is_no_restore(world):
    """AC-355 counts a restore only across a gap, a first-parent tree holding no file stating the number: a commit
    that deletes a note and adds it back under another slug, edited, leaves no such tree."""
    repo = world.repo("renamed")
    (repo / NOTES).mkdir()
    commit(world, repo, {f"{NOTES}/DN-001-a.md": "# A\n", f"{NOTES}/DN-002-b.md": "# B\n"})
    commit(world, repo, {f"{NOTES}/DN-001-renamed.md": "# A, revised\n", f"{NOTES}/DN-002-b.md": "# B, edited\n"},
           (f"{NOTES}/DN-001-a.md",))
    found = restored_notes.restored(repo, NOTES)
    assert (found.edited, found.unchanged) == ({}, set()), found
