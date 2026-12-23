"""AC-323: a Citation of a section, written inside an Entry, names that section in the graph, never its Entry alone."""

from __future__ import annotations

from support.world import local_repo_with
from tessr.config.config import SCHEMA_VERSION

SECTION = "NOTE" + "-1.1"
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "sections"
default_branch = "main"

[allocator]
remote = ""

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.document]
kind = "markdown"

[[registries.notes.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""


def test_the_graph_names_the_section_that_an_entry_cites_and_not_its_entry(world):
    # refs: AC-323
    repo = local_repo_with(world, {"docs/notes/one.md": "# NOTE-1 — One\n\n## 1. Scope\n\nText.\n",
                                   "docs/notes/two.md": f"# NOTE-2 — Two\n\nIt follows {SECTION}.\n"}, REGISTRIES)
    answered = world.tessr(repo, "system", "graph", "--tree", world.git(repo, "rev-parse", "HEAD"), "--json")
    assert answered.code == 0, answered.out + answered.err
    assert [(each["root"], each["span"], each["to"]) for each in answered.json()["citations"]] == [
        ("NOTE-2", SECTION, SECTION)], answered.out
