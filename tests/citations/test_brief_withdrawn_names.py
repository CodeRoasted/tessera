"""The brief of a withdrawn name still says what it meant, the commands a brief prints run as printed, and its short
form hides no broken citation (ADR-10.2)."""

from __future__ import annotations

import pytest

from support.installed import LEXICON, decision, drop_row, edit, installed, land, ok, run_line, with_names
from support.world import write_lf

MEANING = "It opens the main line."


@pytest.mark.parametrize("gone", [False, True], ids=["its-row-stands", "its-row-is-gone"])
def test_the_brief_of_a_withdrawn_name_shows_what_it_meant(world, gone):
    # refs: AC-82, ADR-10.2
    repo, _ = installed(world)
    with_names(world, repo, "Valve")
    edit(repo / LEXICON, "| Valve |  |  |", f"| Valve |  | {MEANING} |")
    land(world, repo, "What a valve is")
    ok(world, repo, "retire", "WORD-1", "--now", "--force")
    if gone:
        drop_row(repo, "Valve")
        land(world, repo, "The row dropped")
    shown = ok(world, repo, "brief", "Valve").out
    assert MEANING in shown, shown


def test_the_commands_a_short_brief_prints_for_a_name_of_two_words_run(world):
    # refs: AC-199, ADR-10.2
    repo, _ = installed(world)
    with_names(world, repo, "Read cache")
    write_lf(repo / "page.md", "The Read cache opens.\n")
    land(world, repo, "A page")
    lines = [line.removeprefix("list: ") for line in ok(world, repo, "brief", "Read cache", "--short").out.splitlines()
             if line.startswith("list: ")]
    assert lines, "the short brief prints the commands that list what it counted"
    failed = [(line, ran.stderr) for line in lines if (ran := run_line(world, repo, line)).returncode != 0]
    assert not failed, failed


def test_the_command_a_withdrawn_names_brief_prints_for_a_successor_of_two_words_runs(world):
    # refs: ADR-10.2
    repo, _ = installed(world)
    with_names(world, repo, "Buffer", "Write cache")
    ok(world, repo, "retire", "WORD-1", "--by", "WORD-2", "--now")
    drop_row(repo, "Buffer")
    land(world, repo, "Write cache in its place")
    [line] = [line.removeprefix("next: ") for line in ok(world, repo, "brief", "Buffer").out.splitlines()
              if line.startswith("next: ")]
    ran = run_line(world, repo, line)
    assert ran.returncode == 0, ran.stderr


def test_the_short_brief_counts_no_dead_citation_as_a_neighbour_outside_the_registries(world):
    # refs: AC-199, ADR-10.2
    repo, _ = installed(world)
    decision(world, repo, "One", "See DEC-9 and DEC-1.nowhere.")
    land(world, repo)
    shown = ok(world, repo, "brief", "DEC-1", "--short").out
    assert "not in a numbered document" not in shown, f"DEC-9 and DEC-1.nowhere resolve to nothing:\n{shown}"
