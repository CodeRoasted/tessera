"""A row that the ledger's head lost, and that its history still holds, is given back by a reset with the day its
document came to the default branch."""

from __future__ import annotations

import pytest

from support.restore import hand_commit
from support.world import local_repo_with, write_lf

FOLDER = """\
schema = 15

[project]
name = "days"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
FILE = (FOLDER.replace('kind = "directory"\npath = "docs/dec"', 'kind = "file"\npath = "docs/dec.md"')
        + '\n[registries.dec.rows]\non = "heading"\nlevel = 2\n')
REF = "refs/tessera/alloc/dec"


def on_day(world, day: str) -> None:
    world.env["GIT_COMMITTER_DATE"] = world.env["GIT_AUTHOR_DATE"] = f"{day}T12:00:00Z"


@pytest.mark.parametrize(("config", "files", "adopted"), [
    (FOLDER, {"docs/dec/DEC-1.md": "# One\n", "docs/dec/DEC-2.md": "# Two\n"}, "docs/dec"),
    (FILE, {"docs/dec.md": "# Decisions\n\n## DEC-1 — One\n\nText.\n\n## DEC-2 — Two\n\nText.\n"}, "docs/dec.md"),
], ids=["a folder", "a file of rows"])
def test_a_row_the_head_lost_is_dated_by_the_commit_that_brought_its_document(world, config, files, adopted):
    on_day(world, "2020-01-01")
    repo = local_repo_with(world, files, config, adopt=(adopted,))
    on_day(world, "2023-01-01")
    write_lf(repo / "note.txt", "later\n")
    world.commit_all(repo, "a later commit")
    kept = {name: "".join(line for line in world.ledger_file(repo, REF, name).splitlines(True)
                          if not line.startswith("2\t")) for name in ("entries", "granted")}
    head = world.git(repo, "rev-parse", REF)
    world.git(repo, "update-ref", REF, hand_commit(world, repo, head, kept, "a head without its second row"))
    argv = ("ledger", "reset", "dec", "--floor", "7")
    digest = world.tessr(repo, *argv, "--plan", "--json").json()["digest"]
    applied = world.tessr(repo, *argv, "--confirm", "dec", "--digest", digest, "--json")
    assert applied.code == 0, applied.out
    assert "2\t2020-01-01" in world.ledger_file(repo, REF, "granted").splitlines()
