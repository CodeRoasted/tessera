"""AC-388's two clauses on what `citations.debt` covers: one path exactly, never what a pattern would match, and never a
file the list does not name."""

from __future__ import annotations

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "exact"

[citations]
debt = ["docs/*.md", "docs/old.md"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def test_debt_covers_the_paths_it_lists_and_neither_a_pattern_s_matches_nor_a_new_file(world):
    # refs: AC-388
    dead = "See [x](missing.md).\n"
    clone = world.clone(world.seeded_remote(REGISTRIES, {"docs/old.md": dead, "docs/x.md": dead}), "exact")
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / "docs/new.md", dead)
    world.git(clone, "add", "docs/new.md")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1, judged.out + judged.err
    errors = [(error["code"], error["location"].split(":")[0], error["found"]) for error in judged.json()["errors"]]
    assert errors == [("E-DEBT-STALE", ".tessera/registries.toml", "no such file"),
                      ("E-LINK-TARGET", "docs/new.md", "docs/missing.md"),
                      ("E-LINK-TARGET", "docs/x.md", "docs/missing.md")], judged.out
    assert [error["location"] for error in judged.json()["debt"]] == ["docs/old.md:1:5"], judged.out
