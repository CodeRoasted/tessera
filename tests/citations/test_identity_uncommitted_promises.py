"""AC-290: `tessr fix renumber` writes its rewrite into a citing file that holds uncommitted work, and keeps that work:
it stands nowhere else."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "kept"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
SPEC = "docs/specs/SPEC-1.md"
NOTES = "# Notes\n\nThe layout is in SPEC-1.frames.\n\nA line to change.\n"
WORK = NOTES.replace("A line to change.", "A day of work.") + "\nAnd one more line.\n"


def test_a_renumber_keeps_the_uncommitted_changes_of_the_citing_file_it_rewrites(world):
    # refs: AC-290
    repo = local_repo_with(world, {SPEC: "# SPEC-1 — Wire format\n\n## Frames\n\nA frame has a length.\n",
                                   "NOTES.md": NOTES}, registries=REGISTRIES, name="kept")
    write_lf(repo / SPEC, "# SPEC-1 — Wire format\n\n## Packets\n\nA packet has a checksum.\n")
    world.commit_all(repo, "the section renamed and rewritten")
    write_lf(repo / "NOTES.md", WORK)
    renumbered = world.tessr(repo, "fix", "renumber", "SPEC-1.frames=SPEC-1.packets", "--json")
    assert renumbered.code == 0, renumbered.out
    assert (repo / "NOTES.md").read_text("utf-8") == WORK.replace("SPEC-1.frames", "SPEC-1.packets")
