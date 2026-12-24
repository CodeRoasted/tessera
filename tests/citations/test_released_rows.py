"""`tessr fix renumber <released id>=<id>` in a table of rows, given the id of a document."""

from __future__ import annotations

from support.released import released_row
from support.world import write_lf

NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def test_a_released_row_renumbered_to_a_document_is_refused_with_the_way_to_adopt_the_row(world):
    # refs: AC-273
    _, b, _, _ = released_row(world, slug=True, table=True)
    config = b / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + NOTES)
    world.commit_all(b, "declare notes")
    world.git(b, "push", "-q", "origin", "HEAD:main")
    minted = world.tessr(b, "mint", "notes", "Shipping", "--json")
    assert minted.code == 0 and minted.json()["id"] == "NOTE-1", minted.out + minted.err
    write_lf(b / "docs/plan.md", "# Plan\n\nSee TSK-2.\n")
    world.git(b, "add", "-A")
    refused = world.tessr(b, "fix", "renumber", "TSK-2=NOTE-1", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["found"]) == (
        1, "E-RENUMBER-SOURCE", "NOTE-1, bound to no row of the working tree"), refused.out
    assert error["next"].startswith("adopt the row: tessr adopt docs/tasks.md#ship-it --plan; "), error
