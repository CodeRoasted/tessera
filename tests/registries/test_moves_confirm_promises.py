"""A confirmation answers one change of a section, never the next one: AC-56 and AC-57."""

from __future__ import annotations

from pathlib import Path

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "confirmations"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def note(title: str, body: str) -> str:
    return f"# NOTE-1 — First\n\n## {title} {{#rule}}\n\n{body}\n"


def refused(world, repo: Path) -> tuple[int, list[tuple[str, str]]]:
    checked = world.tessr(repo, "check", "--json")
    return checked.code, [(error["code"], error["location"]) for error in checked.json()["errors"]]


def test_a_confirmed_change_does_not_cover_the_next_change_of_the_same_section(world):
    """`docs/plan.md` cites a section that changes title and body: refused, then confirmed, and `check` passes. The
    section changes title and body once more, and its citation is refused again: the line covers the first change."""
    # refs: AC-56
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": note("Old", "The old rule."),
                                   "docs/plan.md": "# Plan\n\nSee NOTE-1.rule for the rule.\n"}, REGISTRIES)
    broken = (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")])
    write_lf(repo / "docs/notes/NOTE-1.md", note("New", "A rule written again."))
    world.commit_all(repo, "a first change of title and body")
    assert refused(world, repo) == broken
    confirmed = world.tessr(repo, "fix", "confirm", "NOTE-1.rule")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    world.commit_all(repo, "the first change confirmed")
    assert refused(world, repo) == (0, []), "the confirmation covers the change it names"
    write_lf(repo / "docs/notes/NOTE-1.md", note("Third", "Something else entirely."))
    world.commit_all(repo, "a second change of title and body")
    assert refused(world, repo) == broken, "the confirmation of the first change covered the second one"
