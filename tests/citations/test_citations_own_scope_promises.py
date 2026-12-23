"""AC-423, AC-424: the repository's own scope is the one its configuration declares, whatever folder the clone is in."""

from __future__ import annotations

import shutil
from pathlib import Path

from support.world import local_repo_with

CONFIG = """\
schema = 15

[project]
name = "acme"
scope = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""
FILES = {"docs/doc/DOC-1.md": "# DOC-1 — One\n", "docs/notes.md": "# Notes\n\nSee acme::DOC-1 and acme::DOC-9.\n"}


def test_a_citation_after_the_own_scope_reads_the_same_in_a_clone_moved_to_another_folder(world):
    # refs: AC-423, AC-424
    repo = local_repo_with(world, FILES, CONFIG, "acme", adopt=("docs/doc",))

    def found(clone: Path) -> list[tuple[str, str]]:
        return [(error["code"], error["location"]) for error in world.tessr(clone, "check", "--json").json()["errors"]]

    unknown = [("E-CITE-UNKNOWN", "docs/notes.md:3:27")]
    assert found(repo) == unknown
    world.tessr(repo, "system", "engine", "stop")
    moved = repo.with_name("elsewhere")
    shutil.move(repo, moved)
    assert found(moved) == unknown
    world.tessr(moved, "system", "engine", "stop")
