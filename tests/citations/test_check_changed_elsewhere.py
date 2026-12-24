"""A change that edits a node elsewhere, against a finding that was there before (ADR-8.2, AC-74): an ignored finding it
turns into another is refused, and one whose message gives a line in another file, which the change only moves, is left
out."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from support.caused import (CONFIGURATION, IGNORE, MOVES, ONE, OTHER, README, REC_1, REC_2, REGISTRIES,
                            assert_left_out, assert_refused_alike, clean, committed, configure, ignoring, item, judged,
                            landed, listed_debt, staged, write)
from support.world import run_bounded

SHIFTED = "# REC-1 — One\n\n## 1. Before\n\nPut first.\n\n## 2. First\n\nText.\n"
"""`REC-1` once a section stands before its first, which moved from `REC-1.1` to `REC-1.2` unchanged."""
EDITS = {"rewritten": "## 2. Another\n\nNo longer the same subject.\n", "removed": ""}
EDITED = pytest.mark.parametrize("edit", EDITS)
STALE = item("E-CITE-STALE", README, "REC-1.1")


def moved_and_accepted(world, accepted: str | None) -> Path:
    """`README.md` cites `REC-1.1`, which moved to `REC-1.2`; the `E-CITE-STALE` landed, accepted by an item of the
    ignore list or an entry of `citations.debt`, or by nothing."""
    repo = landed(world, {README: "See REC-1.1.\n"})
    committed(world, repo, {REC_1: SHIFTED}, "a section put first")
    assert [error["code"] for error in judged(world, repo)[1]] == ["E-CITE-STALE"]
    if accepted == "item":
        committed(world, repo, {IGNORE: ignoring(STALE)}, "the finding ignored")
    elif accepted == "debt":
        configure(world, repo, REGISTRIES + listed_debt(README))
        committed(world, repo, {}, "the finding accepted as debt")
    return repo


def section_two(edit: str) -> str:
    return SHIFTED.split("## 2.")[0] + EDITS[edit]


@EDITED
def test_ac74_an_ignored_stale_citation_whose_section_the_change_edits_is_refused(world, edit):
    repo = moved_and_accepted(world, "item")
    clean(world, repo)
    staged(world, repo, {REC_1: section_two(edit)})
    assert_refused_alike(world, repo, [("E-CITE-IDENTITY", README), ("E-IGNORE-STALE", IGNORE)])


@EDITED
def test_ac74_a_stale_citation_held_as_debt_whose_section_the_change_edits_passes(world, edit):
    """The new finding is debt too, and the entry that holds it is not stale. The hook may say that the debt grew
    (AC-389)."""
    repo = moved_and_accepted(world, "debt")
    clean(world, repo)
    staged(world, repo, {REC_1: section_two(edit)})
    assert judged(world, repo) == judged(world, repo, "--changed") == (0, [])
    hook = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=repo, env=world.env,
                       capture_output=True, encoding="utf-8")
    assert hook.returncode == 0 and "error[" not in hook.stdout + hook.stderr, hook.stdout + hook.stderr


@EDITED
def test_ac74_a_stale_citation_no_list_accepts_keeps_its_refusal_out_of_the_hook(world, edit):
    """`HEAD` refuses the Citation already, and the change edits no node it names: the full check says how the refusal
    changed, and the hook does not."""
    repo = moved_and_accepted(world, None)
    staged(world, repo, {REC_1: section_two(edit)})
    assert_left_out(world, repo, [("E-CITE-IDENTITY", README)])


@EDITED
def test_ac74_an_ignored_citation_a_section_line_moved_passes_whatever_the_change_does_to_its_target(world, edit):
    """The guard of the first test: the line, not the node it leads to, decides the Citation's verdict."""
    target = "# REC-2 — Two\n\n## 1. Kept\n\nText.\n\n"
    repo = landed(world, {README: "See REC-1.1.\n", REC_2: target})
    write(repo, {REC_1: "# REC-1 — One\n\nNothing left.\n", REC_2: target + "## 2. First\n\nText.\n",
                 MOVES: "section\tREC-1.1\tFirst\tREC-2.2\tFirst\n"})
    committed(world, repo, {}, "the section moved to the other Entry")
    assert [error["code"] for error in judged(world, repo)[1]] == ["E-CITE-STALE"]
    committed(world, repo, {IGNORE: ignoring(STALE)}, "the finding ignored")
    clean(world, repo)
    staged(world, repo, {REC_2: target + EDITS[edit]})
    assert_left_out(world, repo, [])


# -- a list that takes the finding of another -------------------------------------------------------------------------

UNKNOWN = item("E-CITE-UNKNOWN", README, "REC-9")


def test_ac74_an_item_added_over_a_debt_entry_makes_the_entry_stale(world):
    """The item, added alone, takes the finding the entry counted, and `HEAD`'s own entry was not stale."""
    repo = landed(world, {README: "See REC-9.\n"}, REGISTRIES + listed_debt(README))
    clean(world, repo)
    staged(world, repo, {IGNORE: ignoring(UNKNOWN)})
    assert_refused_alike(world, repo, [("E-DEBT-STALE", CONFIGURATION)])


@pytest.mark.parametrize("key", ["exclude", "history"])
def test_ac74_a_pattern_added_over_an_ignore_item_makes_the_item_stale(world, key):
    repo = landed(world, {README: "See REC-9.\n", IGNORE: ignoring(UNKNOWN)})
    clean(world, repo)
    configure(world, repo, f'{REGISTRIES}\n[citations]\n{key} = ["{README}"]\n')
    staged(world, repo, {})
    assert_refused_alike(world, repo, [("E-IGNORE-STALE", IGNORE)])


@pytest.mark.parametrize("change", [{OTHER: "Any other file.\n"}, {"d/a.md": "See REC-9.\n\nOne line more.\n"}],
                         ids=["another-file", "the-listed-file"])
def test_ac74_a_debt_entry_that_waits_to_land_and_turns_stale_by_the_lists_alone_passes(world, change):
    """The control: a branch narrows a landed pattern and lists as debt the file it no longer covers, alone. The next
    commit, which touches no list, ends that change, so the landed pattern covers the file again: the entry is stale by the
    lists that judge the tree, and the base judged with them gives the same finding."""
    excluding = REGISTRIES + "\n[citations]\nexclude = "
    repo = landed(world, {"d/a.md": "See REC-9.\n", "d/b.md": "See REC-8.\n"}, excluding + '["d/**"]\n')
    world.git(repo, "checkout", "-q", "-b", "topic")
    configure(world, repo, excluding + '["d/b.md"]\ndebt = ["d/a.md"]\n')
    committed(world, repo, {}, "the pattern narrowed, the file listed as debt")
    clean(world, repo)
    staged(world, repo, change)
    assert_left_out(world, repo, [("E-DEBT-STALE", CONFIGURATION)])


# -- a message that gives a line in another file ----------------------------------------------------------------------

FIRST, SECOND = "docs/n1.md", "docs/n2.md"
HEADER = "# Names\n\n| Name | Meaning |\n|---|---|\n"
NAMES = REGISTRIES + f"""
[global]
files = ["{FIRST}", "{SECOND}"]
prefix = "GLOBAL"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
ENGINE = "| Engine | What answers. |\n"


def reworded(before: list[dict], after: list[dict], code: str) -> None:
    """The finding of `code` stands where it stood, under another message: what a place compared by its path is for."""
    old, = [error for error in before if error["code"] == code]
    new, = [error for error in after if error["code"] == code]
    assert old["location"] == new["location"] and old["message"] != new["message"], (old, new)


def test_ac74_an_old_duplicate_name_whose_other_row_moved_down_is_left_out(world):
    repo = landed(world, {FIRST: HEADER + ENGINE, SECOND: HEADER}, NAMES)
    committed(world, repo, {SECOND: HEADER + ENGINE}, "the name declared again")
    before = judged(world, repo)[1]
    staged(world, repo, {FIRST: HEADER.replace("# Names\n", "# Names\n\nA line of prose.\n") + ENGINE})
    reworded(before, judged(world, repo)[1], "E-NAME-DUPLICATE")
    assert_left_out(world, repo, [("E-NAME-DUPLICATE", SECOND)])


def test_ac74_an_old_section_finding_that_says_where_the_form_is_refused_is_left_out(world):
    required = REGISTRIES.replace('syntax = "{label}. "\n', 'syntax = "{label}. "\nrequired = true\n')
    refused = ONE + "\n## No label\n\nMore.\n"
    repo = landed(world, {README: "See REC-1.7.\n"}, required)
    committed(world, repo, {REC_1: refused}, "a heading with no label")
    before = judged(world, repo)[1]
    staged(world, repo, {REC_1: refused.replace("Text.\n", "Text.\n\nA line more.\n")})
    reworded(before, judged(world, repo)[1], "E-CITE-SECTION")
    assert_left_out(world, repo, [("E-CITE-SECTION", README)], [("E-FORM-LABEL", REC_1)])


def test_ac74_an_old_dead_link_that_a_gitignore_alone_rewords_is_left_out(world):
    repo = landed(world, {README: "See [the target](build/out.md).\n"})
    before = judged(world, repo)[1]
    staged(world, repo, {".gitignore": "build/\n"})
    write(repo, {"build/out.md": "Built.\n"})
    after = judged(world, repo)[1]
    reworded(before, after, "E-LINK-TARGET")
    assert_left_out(world, repo, [("E-LINK-TARGET", README)])
