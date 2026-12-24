"""A link to a directory follows a relocation only when every file of the directory lands together, each under its own
name; else it is left as written."""

from __future__ import annotations

from support.world import local_repo_with

REGISTRIES = """\
schema = 15

[project]
name = "folders"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{n:03}-{title}.md"
"""
FILES = {"docs/notes/001-one.md": "# One\n", "docs/other.md": "# Other\n",
         "guide/index.md": "# Guide\n\n[all](../docs/) and [notes](../docs/notes/)\n"}


def planned_links(world, repo, *argv: str) -> list[tuple[str, str]]:
    plan = world.tessr(repo, "registry", "move", "notes", *argv, "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    return [(link["from"], link["to"]) for link in plan.json()["links"]]


def test_a_link_to_a_directory_follows_only_a_move_of_the_whole_directory(world):
    repo = local_repo_with(world, FILES, REGISTRIES)
    assert planned_links(world, repo, "--path", "kept/notes") == [("../docs/notes/", "../kept/notes/")], \
        "`docs/other.md` stays, so the link to `docs/` does too"
    assert planned_links(world, repo, "--path", "docs/kept", "--template", "{n}-{title}.md") == [], \
        "the one file of `docs/notes/` takes another name, so no directory is the one the link named"
