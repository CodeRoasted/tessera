"""Who is old under `enforce = "new"` among the rows of a file (ADR-21.2), whose text holds their own id: a row moved in
its file is the same row, and one given another id has another text and another number."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.capped import count, entry, names, names_no_baseline
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.engine.service import Service

HEAD = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "old-rows"\n'
REGISTRY = """
[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
"""
FILE = "docs/jobs.md"
CAP = 400
KINDS = {
    "headings": ('on = "heading"\nlevel = 2\n', '\n[[registries.jobs.shape.fields]]\nname = "Owner"\n',
                 ["E-SHAPE-BYTES", "E-SHAPE-FIELD"]),
    "table": ('on = "table"\ncolumn = "ID"\nkey = "id"\ntitle_column = "Title"\n', "", ["E-SHAPE-BYTES"]),
}
"""Each kind of row: its form, what its shape asks beside `max_bytes`, and the findings of a new row over the cap."""


def row(kind: str, number: int, size: int, fill: str = "t") -> str:
    if kind == "headings":
        return entry(f"## JOB-{number} — Job", size).rstrip("\n").replace("p", fill)
    start = f"| JOB-{number} | "
    return start + fill * (size - len(start) - 2) + " |"


def written(kind: str, rows: list[str]) -> str:
    if kind == "headings":
        return "# Jobs\n\n" + "\n\n".join(rows) + "\n"
    return "# Jobs\n\n| ID | Title |\n|---|---|\n" + "\n".join(rows) + "\n"


class Rows:
    def __init__(self, world, kind: str):
        self.world, self.kind = world, kind
        self.one, self.two = row(kind, 1, 600), row(kind, 2, 500, "u")
        form, fields, self.as_new = KINDS[kind]
        self.repo: Path = local_repo_with(world, {FILE: written(kind, [self.one, self.two])}, HEAD + REGISTRY + form)
        world.write_config(self.repo, HEAD + REGISTRY + form +
                           f'\n[registries.jobs.shape]\nenforce = "new"\nmax_bytes = {CAP}\n' + fields, remote="")
        world.commit_all(self.repo, "B: the shape of the jobs, on new entries")

    def land(self, *rows: str) -> None:
        write_lf(self.repo / FILE, written(self.kind, list(rows)))
        self.world.commit_all(self.repo, "the jobs written")

    def errors(self) -> list[dict]:
        return Service(self.repo).check("default", False, None)["errors"]


@pytest.fixture(params=KINDS)
def rows(world, request) -> Rows:
    return Rows(world, request.param)


def test_a_row_moved_in_its_file_passes(rows):
    # refs: AC-draft-26e73e-2
    rows.land(rows.two, rows.one)
    assert rows.errors() == []


def test_a_row_edited_is_held_to_its_size_at_the_baseline(rows):
    # refs: AC-draft-26e73e-2
    rows.land(rows.two, row(rows.kind, 1, 600, "w"))
    assert rows.errors() == []
    rows.land(rows.two, row(rows.kind, 1, 601, "w"))
    error, = rows.errors()
    assert error["code"] == "E-SHAPE-BYTES" and names(error, "JOB-1", CAP, 600, 601), error


def test_a_row_whose_id_changed_is_new(rows):
    # refs: AC-draft-26e73e-2
    changed = rows.one.replace("JOB-1", "JOB-7")
    assert count(changed) == 600
    rows.land(changed, rows.two)
    Service(rows.repo).adopt([FILE], False)
    found = [error for error in rows.errors() if error["code"].startswith("E-SHAPE-")]
    assert sorted(error["code"] for error in found) == rows.as_new, found
    bytes_, = [error for error in found if error["code"] == "E-SHAPE-BYTES"]
    assert names(bytes_, "JOB-7", CAP, 600) and names_no_baseline(bytes_), bytes_
