"""AC-290: a form or storage rewrite that meets a file with uncommitted changes refuses, and the refused
command leaves every byte as it was: those changes stand nowhere else."""

from __future__ import annotations

from support.move import linked_guide_repo
from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "dirty"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
ANCHORED = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""
NOTES = "See DEC-1.context.\n"


def held(world, repo) -> tuple[dict[str, bytes], str, str]:
    """Every file git lists or would list, by its bytes, with the index and the branch."""
    listed = world.git(repo, "ls-files", "-z", "-c", "-o", "--exclude-standard").split("\0")
    return ({path: (repo / path).read_bytes() for path in listed if path and (repo / path).is_file()},
            world.git(repo, "ls-files", "-s"), world.git(repo, "rev-parse", "HEAD"))


def test_a_form_migration_refused_for_an_uncommitted_change_rewrites_no_file(world):
    # refs: AC-290
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1\n\n## Context\n\nx\n", "docs/notes.md": NOTES},
                           registries=REGISTRIES, adopt=("docs/dec",))
    world.write_config(repo, REGISTRIES + ANCHORED, remote="")
    write_lf(repo / "docs/dec/DEC-1.md", "# DEC-1\n\n## Context\n\nx, and a day of work.\n")
    before = held(world, repo)
    refused = world.tessr(repo, "registry", "migrate", "dec", "--json")
    assert held(world, repo) == before, "a refused migration wrote"
    assert (refused.code, refused.error()["code"]) == (1, "E-REWRITE-DIRTY"), refused.out


def test_a_storage_move_refused_for_an_uncommitted_change_moves_and_stages_no_file(world):
    # refs: AC-290
    repo = linked_guide_repo(world, "dirty")
    entry = repo / world.git(repo, "ls-files", "docs/guide").splitlines()[0]
    write_lf(entry, entry.read_text("utf-8") + "\nA day of work.\n")
    before = held(world, repo)
    refused = world.tessr(repo, "registry", "move", "guide", "--path", "docs/manual", "--json")
    assert held(world, repo) == before, "a refused move wrote"
    assert (refused.code, refused.error()["code"]) == (1, "E-REWRITE-DIRTY"), refused.out
