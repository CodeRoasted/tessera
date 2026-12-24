"""AC-279: a file the declared `exclude` covers changes no template `setup detect` proposes, even one that stands beside
the entries and that the best template would refuse."""

from __future__ import annotations

from support.world import write_lf

REGISTRIES = """\
schema = 15

[project]
name = "excluded"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
exclude = ["003-old.md", "7-older.md"]
"""


def proposal(world, name: str, files: tuple[str, ...]) -> str:
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, remote="")
    (repo / "docs/dec").mkdir(parents=True)
    for file in files:
        write_lf(repo / "docs/dec" / file, "# A title\n")
    world.commit_all(repo, "documents")
    planned = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert planned.code == 0, planned.out
    return planned.json()["diff"]


def test_an_excluded_file_beside_the_entries_changes_no_template_detect_proposes(world):
    # refs: AC-279
    alone = proposal(world, "alone", ("0001-a.md", "0002-b.md"))
    assert '+file_name = "{n:04}-{title}.md"' in alone.splitlines(), alone
    assert proposal(world, "beside", ("0001-a.md", "0002-b.md", "003-old.md", "7-older.md")) == alone
