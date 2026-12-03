"""The citation table's declarations (UGD-8.2): an entry document's declaring line is kept in the derived index by the
document's blob id, so a staged check right after a commit (row P of `tools/measure/perf_rows.py`), whose staged tree
and new `HEAD` hold the blobs the previous check judged, reads no document of the new `HEAD` to find where each declares
its own id (the identity judge still reads the documents it judges): the staged documents are read once, by C2's form
errors. The answers are unchanged."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.foundation.gitio import Git
from tessr.registries.trees import IndexTree

REGISTRIES = """\
schema = 14

[project]
name = "declarations"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
DOCUMENTS = 30


def documents() -> dict[str, str]:
    """Each decision cites a section of the next, so the identity judge judges the staged tree against `HEAD`'s."""
    return {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — Number {number}\n\n## Why\n\nThe reason of decision "
            f"{number}, after DEC-{number % DOCUMENTS + 1}.why.\n" for number in range(1, DOCUMENTS + 1)}


@pytest.fixture
def reads(monkeypatch) -> list[str]:
    """Every spec a `git cat-file --batch` of the process is asked for; a staged file the index tree reads, which it
    asks by the blob id of its listing (ADR-29.2.1), recorded by its index path `:0:<path>` for each blob id the read
    asks of git, every path the listing gives that blob."""
    asked: list[str] = []
    read_objects = Git.read_objects
    read_staged = IndexTree.read_many
    staged = threading.local()

    def recorded(self, specs):
        tree = getattr(staged, "tree", None)
        if tree is None:
            asked.extend(specs)
        else:
            entries = tree.index_entries()
            asked.extend(f":0:{path}" for spec in specs for path in sorted(entries) if entries[path][1] == spec)
        return read_objects(self, specs)

    def recorded_staged(self, paths):
        staged.tree = self
        try:
            return read_staged(self, paths)
        finally:
            staged.tree = None

    monkeypatch.setattr(Git, "read_objects", recorded)
    monkeypatch.setattr(IndexTree, "read_many", recorded_staged)
    return asked


def staged_check(service: Service) -> dict:
    service.begin_operation()
    return service.check("staged", True, None)


def document_reads(world, repo: Path, asked: list[str]) -> tuple[list[str], list[str]]:
    """The entry documents whose bytes a read asked for: by a commit's path or a blob id, then by the index's path,
    one item per read."""
    listed = world.git(repo, "ls-files", "-s", "docs/dec").splitlines()
    blobs = {line.split()[1]: line.split("\t")[1] for line in listed}
    paths = set(blobs.values())
    committed, staged = [], []
    for spec in asked:
        if spec.startswith(":0:") and spec[len(":0:"):] in paths:
            staged.append(spec[len(":0:"):])
        elif spec in blobs:
            committed.append(blobs[spec])
        elif ":" in spec and spec.split(":", 1)[1] in paths:
            committed.append(spec.split(":", 1)[1])
    return sorted(committed), sorted(staged)


def test_a_check_right_after_a_commit_reads_no_document_of_the_new_head(world, reads):
    repo = local_repo_with(world, documents(), REGISTRIES, adopt=("docs/dec",))
    service = Service(repo)
    edited = repo / "docs/dec/DEC-1.md"

    def edit_and_stage(edit: int) -> None:
        write_lf(edited, edited.read_text("utf-8") + f"Edit {edit}, after DEC-{edit + 3}.why.\n")
        world.git(repo, "add", "docs/dec/DEC-1.md")

    for edit in range(2):
        edit_and_stage(edit)
        before = staged_check(service)
        assert before["errors"] == [], before["errors"]
        world.git(repo, "commit", "-q", "-m", f"edit {edit}")
    edit_and_stage(2)
    reads.clear()
    after = staged_check(service)
    assert after["errors"] == [], after["errors"]
    committed, staged = document_reads(world, repo, reads)
    judged = {"docs/dec/DEC-1.md", "docs/dec/DEC-5.md", f"docs/dec/DEC-{DOCUMENTS}.md"}
    others = sorted(set(committed) - judged)
    assert others == [], (f"{len(others)} of the {DOCUMENTS - len(judged)} documents the identity judge does not "
                          f"judge (neither edited, nor cited by the staged edit, nor citing it) read: {others}")
    twice = sorted({path for path in staged if staged.count(path) > 1})
    assert twice == [], f"{len(twice)} staged documents read more than once: {twice}"
