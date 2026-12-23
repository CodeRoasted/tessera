"""AC-396: `tessr fix renumber` rewrites a debt file's Address and never a history file's, though the history file was
written after the adoption, where its Citation's identity is judged as any other's."""

from __future__ import annotations

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

ONE = "ADR" + "-1"
ENTRY = f"docs/adr/{ONE}.md"
SECTION = ONE + "."
"""The record's Address followed by a section's dot, spelled so that this file cites no section."""
PLAN, FIRST = SECTION + "plan", SECTION + "first"
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "renumbered"

[citations]
history = ["hist.md"]
debt = ["debt.md"]

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "token"
syntax = " {{{{#{{label}}}}}}"
at = "end"
required = true
"""


def test_a_renumber_leaves_a_history_file_written_after_the_adoption_unchanged(world):
    # refs: AC-396
    remote = world.seeded_remote(REGISTRIES, {
        ENTRY: "# ADR-1 — One\n\n## Plan {#plan}\n\nThe first plan, kept as written.\n"})
    clone = world.clone(remote, "renumbered")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    for path in ("debt.md", "hist.md"):
        write_lf(clone / path, f"See {PLAN}.\n")
    world.commit_all(clone, "the plan cited once in debt and once in history")
    write_lf(clone / ENTRY, "# ADR-1 — One\n\n## Another matter {#plan}\n\nA wholly other text.\n\n"
             "## The plan, redrafted {#first}\n\nWritten anew.\n")
    world.commit_all(clone, "another matter takes the plan's anchor")
    renumbered = world.tessr(clone, "fix", "renumber", f"{PLAN}={FIRST}")
    assert renumbered.code == 0, renumbered.out + renumbered.err
    assert (clone / "debt.md").read_text("utf-8") == f"See {FIRST}.\n", renumbered.out
    assert (clone / "hist.md").read_text("utf-8") == f"See {PLAN}.\n", "fix renumber rewrote history"
