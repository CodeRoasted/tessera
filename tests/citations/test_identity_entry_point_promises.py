"""AC-263: a citing line a merged branch wrote is judged from the commit where that branch enters the first-parent
chain, step by step, so two edits made since, each provable alone, do not add up to a break."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "entered"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
SPEC = "docs/specs/SPEC-1.md"
TEXT = "# SPEC-1 — Wire format\n\n## Frames\n\n{body}\n"


def test_a_section_edited_then_renamed_after_the_merge_is_followed_from_the_merged_line(world):
    # refs: AC-263
    repo = local_repo_with(world, {SPEC: TEXT.format(body="A frame has a length."), "docs/plan.md": "# Plan\n"},
                           registries=REGISTRIES, name="entered")
    world.git(repo, "checkout", "-q", "-b", "side")
    write_lf(repo / "NOTES.md", "See SPEC-1.frames.\n")
    world.commit_all(repo, "the side cites the section")
    world.git(repo, "checkout", "-q", "main")
    write_lf(repo / "docs/plan.md", "# Plan\n\nMoved on.\n")
    world.commit_all(repo, "main moves")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the side enters", "side")
    edited = TEXT.format(body="A frame has a length and a checksum.")
    write_lf(repo / SPEC, edited)
    world.commit_all(repo, "the body edited")
    write_lf(repo / SPEC, edited.replace("## Frames", "## Packets"))
    world.commit_all(repo, "the section renamed")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    found = [(error["code"], error["location"], error["expected"]) for error in checked.json()["errors"]]
    assert (checked.code, found) == (1, [("E-CITE-STALE", "NOTES.md:1:5", "SPEC-1.packets")]), checked.out
