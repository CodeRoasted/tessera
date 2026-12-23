"""The Moves file read after a prefix change (AC-277): a drafted retirement written in the former prefix is read as
written in the declared one, so the sync still retires that entry. The remote is a local bare repository."""

from __future__ import annotations

from support.view import ok

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""


def test_ac277_a_retire_line_in_the_former_prefix_retires_its_entry_after_the_prefix_change(world):
    # refs: AC-277
    remote = world.seeded_remote(REGISTRIES, {"docs/doc/DOC-1.md": "# DOC-1 — One\n\nBody.\n"})
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "retire", "DOC-1", "--force"), "the drafted retirement")
    line = (clone / ".tessera/moves").read_text("utf-8")
    assert line.startswith("retire\tDOC-1\t"), line
    world.write_config(clone, REGISTRIES.replace('prefix = "DOC"', 'prefix = "MEMO"'))
    world.commit_all(clone, "adr takes MEMO, a retirement drafted in DOC")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "setup", "converge"), "the prefix change converges")
    ok(world.tessr(clone, "sync"), "sync")
    entries = world.ledger_file(remote, "refs/tessera/alloc/adr", "entries")
    assert entries.startswith("1\tretired\t"), f"the entry its line names is retired: {entries!r}"
