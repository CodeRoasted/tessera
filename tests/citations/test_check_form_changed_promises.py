"""AC-280: the commit hook judges a commit that changes a Document form as a full check, though it asks for the
changed files alone: the citations the form moves stand in files the commit does not touch."""

from __future__ import annotations

from support.world import local_repo_with

REGISTRIES = """\
schema = 15

[project]
name = "reformed"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
NUMBERED = """
[registries.specs.document]
kind = "markdown"

[[registries.specs.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
FILES = {"docs/specs/SPEC-1.md": "# SPEC-1 — Wire format\n\n## 1. Frames\n\nx\n",
         "NOTES.md": "# Notes\n\nThe frames are in SPEC-1.1-frames.\n"}


def test_a_staged_form_change_checked_for_its_changed_files_reports_a_stale_citation_of_an_untouched_file(world):
    # refs: AC-280
    repo = local_repo_with(world, FILES, registries=REGISTRIES, name="reformed")
    world.write_config(repo, REGISTRIES + NUMBERED, remote="")
    world.git(repo, "add", ".tessera/registries.toml")
    assert world.git(repo, "diff", "--cached", "--name-only") == ".tessera/registries.toml"
    checked = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    assert (checked.code, [(error["code"], error["location"]) for error in checked.json()["errors"]]) == (
        1, [("E-CITE-STALE", "NOTES.md:3:19")]), checked.out
