"""A row keyed by its text that a `draft` line of the Moves file names is a draft of the tree (AC-277): its Provisional
id, which the row itself never writes, answers that row. The remote is a local bare repository."""

from __future__ import annotations

from pathlib import Path

from support.view import ok

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "table"
column = "Name"
key = "text"
"""


def drafts_branch(world) -> Path:
    """A clone on the branch `drafts`, whose remote declares the text-keyed registry `notes`, converged."""
    clone = world.clone(world.seeded_remote(REGISTRIES, {"docs/notes.md": "# Notes\n\n| Name |\n|---|\n"}), "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    world.git(clone, "checkout", "-q", "-b", "drafts")
    return clone


def test_ac277_a_provisional_id_a_draft_line_gives_a_row_answers_that_row(world):
    # refs: AC-277
    clone = drafts_branch(world)
    drafted = ok(world.tessr(clone, "mint", "notes", "Quokka", "--provisional", "--json"), "mint").json()["id"]
    assert (clone / ".tessera/moves").read_text("utf-8") == f"draft\t{drafted}\tdocs/notes.md#quokka\n"
    resolved = ok(world.tessr(clone, "resolve", drafted, "--json"), "resolve the Provisional id").json()
    assert (resolved["state"], resolved["path"]) == ("draft", "docs/notes.md"), resolved
