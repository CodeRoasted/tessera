"""AC-392: `tessr fix` deletes the debt entry it proves paid and keeps, in the same run, one whose file is gone."""

from __future__ import annotations

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

CONFIG = ".tessera/registries.toml"
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "mixed"
default_branch = "main"

[allocator]
remote = ""

[citations]
debt = ["gone.md", "paid.md"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def test_a_fix_that_removes_a_paid_entry_keeps_the_entry_of_a_file_that_is_gone(world):
    # refs: AC-392
    repo = world.repo("mixed")
    world.write_config(repo, REGISTRIES, remote=None)
    write_lf(repo / "paid.md", "Nothing cited.\n")
    world.commit_all(repo, "a paid file listed as debt, and one that moved")
    assert world.tessr(repo, "setup", "converge").code == 0
    before = (repo / CONFIG).read_bytes()
    fixed = world.tessr(repo, "fix")
    assert (repo / CONFIG).read_bytes() == before.replace(b'"gone.md", "paid.md"', b'"gone.md"'), fixed.out + fixed.err
    assert fixed.code == 1 and "fixed: 1 rewritten, 1 left" in fixed.out, fixed.out + fixed.err
