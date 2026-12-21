"""AC-591's clause on who reads the byte caps, for `tessr mint`: it reads none of `max_bytes`, `section_max_bytes`
and `max_sections` before it allocates, so it allocates with NOTE-1 over every cap."""

from __future__ import annotations

from support.capped import block, count, entry
from support.world import local_repo_with
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "mint-caps"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
max_bytes = 400
section_max_bytes = 120
max_sections = 3

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_bytes = 200
"""


def test_ac591_mint_allocates_with_note_1_over_every_cap(world):
    over = entry("# NOTE-1 — One", 1200, block("## Context", 201), *(block(f"## Part {k}", 121) for k in range(1, 4)))
    assert count(over) == 1200
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": over}, registries=REGISTRIES, name="mint-caps")
    committed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    codes = sorted({error["code"] for error in committed.json()["errors"]})
    assert codes == ["E-SHAPE-BYTES", "E-SHAPE-SECTIONS"], f"NOTE-1 is over every cap: {committed.out}"
    minted = world.tessr(repo, "mint", "notes", "Two", "--json")
    assert (minted.code, minted.json().get("id")) == (0, "NOTE-2"), minted.out + minted.err
