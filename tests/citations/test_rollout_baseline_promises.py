"""The baseline of a shape enforced on new entries is the commit before the one that sets it, once that commit has
landed too: what the commit itself brings is new."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

NOTES = """\
schema = 15

[project]
name = "rollout"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
SHAPE = """
[registries.notes.shape]
enforce = "new"

[[registries.notes.shape.fields]]
name = "Status"
required = true
"""


def test_the_entry_the_enforcing_commit_brings_is_judged_once_landed_and_the_older_one_is_not(world):
    # refs: AC-180
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n\nNo status.\n"}, NOTES, name="rollout")
    write_lf(repo / "docs/notes/NOTE-2.md", "# NOTE-2 — Two\n\nNo status.\n")
    world.git(repo, "add", "-A")
    adopted = world.tessr(repo, "adopt", "docs/notes/NOTE-2.md")
    assert adopted.code == 0, adopted.err
    world.write_config(repo, NOTES + SHAPE, remote="")
    world.commit_all(repo, "the shape, and an entry it refuses")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, [(error["code"], error["location"].split(":")[0]) for error in landed.json()["errors"]]) == (
        1, [("E-SHAPE-FIELD", "docs/notes/NOTE-2.md")]), landed.out
