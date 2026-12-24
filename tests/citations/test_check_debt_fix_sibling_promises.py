"""AC-396: a path given to `tessr fix` names itself or the files under it, never a file whose name merely starts so."""

from __future__ import annotations

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

ONE = "ADR" + "-001"
"""`ADR-1` written padded, spelled so that this file cites nothing."""
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "sibling"
default_branch = "main"

[allocator]
remote = ""

[citations]
debt = ["notes-old.md", "notes/old.md"]

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{{PREFIX}}-{{n:03}}.md"
"""


def test_a_fix_of_a_folder_leaves_the_file_beside_it_whose_name_starts_as_the_folder_s(world):
    # refs: AC-396
    repo = world.repo("sibling")
    world.write_config(repo, REGISTRIES, remote=None)
    for path, text in ((f"docs/adr/{ONE}.md", "# One\n"), ("notes-old.md", f"See {ONE}.\n"),
                       ("notes/old.md", f"See {ONE}.\n")):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    world.commit_all(repo, "a folder, and a file whose name starts as its name")
    assert world.tessr(repo, "setup", "converge").code == 0
    fixed = world.tessr(repo, "fix", "notes")
    assert (repo / "notes/old.md").read_text("utf-8") == "See ADR-1.\n", fixed.out + fixed.err
    assert (repo / "notes-old.md").read_text("utf-8") == f"See {ONE}.\n", fixed.out + fixed.err
