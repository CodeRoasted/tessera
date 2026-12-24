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
    # refs: AC-56
    """`docs/plan.md` cites a section that changes title and body: refused, then confirmed, and `check` passes. The
    section changes title and body once more, and its citation is refused again: the line covers the first change."""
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


def test_a_confirmed_change_of_title_does_not_cover_a_change_from_another_title_to_the_same_one(world):
    # refs: AC-56
    """The change from `Old` to `New` is confirmed. Under a third title, the plan's line is written again, so it means
    that third section; the section then becomes `New` once more, with another body. Its citation is refused: the line
    covers the change from `Old` alone."""
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": note("Old", "The old rule."),
                                   "docs/plan.md": "# Plan\n\nSee NOTE-1.rule for the rule.\n"}, REGISTRIES)
    write_lf(repo / "docs/notes/NOTE-1.md", note("New", "A rule written again."))
    world.commit_all(repo, "a first change of title and body")
    confirmed = world.tessr(repo, "fix", "confirm", "NOTE-1.rule")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    world.commit_all(repo, "the first change confirmed")
    write_lf(repo / "docs/notes/NOTE-1.md", note("Third", "Something else entirely."))
    world.commit_all(repo, "a second change of title and body")
    write_lf(repo / "docs/plan.md", "# Plan\n\nRead NOTE-1.rule before you start.\n")
    world.commit_all(repo, "the plan cites the third section")
    assert refused(world, repo) == (0, []), "a line written now means the section as it is now"
    write_lf(repo / "docs/notes/NOTE-1.md", note("New", "A fourth body."))
    world.commit_all(repo, "a third change of title and body, back to a title that a line confirms")
    assert refused(world, repo) == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:6")]), \
        "the confirmation of Old to New covered Third to New"
