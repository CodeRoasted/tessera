"""How the ratchet of ADR-21.2 follows a section, and the caps a declared section takes under it: a section is followed
by its label, else its title, the k-th of one label or title matched to the k-th in B's tree, and each is judged against
the larger of its own cap and its size there. And the size kept in the Derived index gives the verdict the blob gave.

The history is AC-592's (test_check_shape_ratchet): P, then B, the shape under `enforce = "new"`; every size is
`support.capped.count`, the contract's."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from support.capped import HEADING_COLUMN, block, count, entry, names
from support.world import local_repo_with
from test_check_shape_ratchet import (NOTE_1, NOTE_2, ONE, REGISTRIES, SHAPE, TITLE, TWO, errors_of, grown, located,
                                      ratchet, staged)

NEW = SHAPE.format(enforce="new")
LABELS = """
[registries.notes.document]
kind = "markdown"

[[registries.notes.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = false
"""
"""A Document form whose headings may carry a number as their label."""


def shaped(world, one: str, shape: str = NEW, form: str = "") -> Path:
    """P, holding `one` as NOTE-1, then B declaring `shape`; both entries old, so the default branch has no finding."""
    repo = local_repo_with(world, {NOTE_1: one, NOTE_2: TWO}, registries=REGISTRIES + form, name="sections")
    world.write_config(repo, REGISTRIES + form + shape, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed)) == (0, []), landed.out
    return repo


def at_heading(text: str, heading: str, nth: int = 0) -> str:
    """The location of the `nth` line of `text` that is `heading`, in NOTE-1."""
    lines = [n for n, line in enumerate(text.split("\n"), 1) if line == heading]
    return f"{NOTE_1}:{lines[nth]}:{HEADING_COLUMN}"


def test_the_second_section_of_one_title_is_held_to_the_size_of_the_second_at_the_baseline(world):
    """One byte moved from the first `## Same`, of 300 bytes, into the second, of 210."""
    repo = shaped(world, entry(TITLE, 600, block("## Same", 300), block("## Same", 210)))
    text = entry(TITLE, 600, block("## Same", 299), block("## Same", 211))
    refused = staged(world, repo, NOTE_1, text)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", at_heading(text, "## Same", 1))]), refused.out
    error, = errors_of(refused)
    assert names(error, "section_max_bytes", 200, 210, 211) and not names(error, 300), error


def test_a_labelled_section_retitled_under_its_label_keeps_its_size_at_the_baseline(world):
    context, notes = block("## 1. Context", 300), block("## 2. Notes", 250)
    repo = shaped(world, entry(TITLE, 600, context, notes), form=LABELS)
    kept = staged(world, repo, NOTE_1, entry(TITLE, 600, context, block("## 2. Ideas", 250)))
    assert (kept.code, errors_of(kept)) == (0, []), kept.out
    text = entry(TITLE, 600, block("## 1. Context", 299), block("## 2. Ideas", 251))
    refused = staged(world, repo, NOTE_1, text)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", at_heading(text, "## 2. Ideas"))]), refused.out
    assert names(errors_of(refused)[0], 200, 250, 251), refused.out


def test_a_title_written_in_another_normal_form_is_the_same_title(world):
    composed = "## Caf\u00e9"
    decomposed = unicodedata.normalize("NFD", composed)
    assert composed != decomposed
    repo = shaped(world, entry(TITLE, 600, block(composed, 300)))
    passed = staged(world, repo, NOTE_1, entry(TITLE, 600, block(decomposed, 300)))
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


DECLARED = """
[registries.notes.shape]
enforce = "new"

[[registries.notes.shape.sections]]
title = "Context"
{cap}
"""


@pytest.mark.parametrize("cap, code, bound, more", [
    ("max_bytes = 200", "E-SHAPE-BYTES", (200, 300, 301), block("## Context", 301, lines=13)),
    ("max_lines = 10", "E-SHAPE-LINES", (10, 13, 14), block("## Context", 300, lines=14))], ids=["bytes", "lines"])
def test_a_declared_section_is_held_to_the_larger_of_its_own_cap_and_its_size_at_the_baseline(world, cap, code, bound,
                                                                                              more):
    """`## Context` of 300 bytes in 13 lines at the baseline, over its declared cap: edited at that size it passes, and
    one byte, or one line, more is refused."""
    repo = shaped(world, entry(TITLE, 600, block("## Context", 300, lines=13)), DECLARED.format(cap=cap))
    kept = staged(world, repo, NOTE_1, entry(TITLE, 600, block("## Context", 300, lines=13, fill="y")))
    assert (kept.code, errors_of(kept)) == (0, []), kept.out
    text = entry(TITLE, 600, more)
    refused = staged(world, repo, NOTE_1, text)
    assert (refused.code, located(refused)) == (1, [(code, at_heading(text, "## Context"))]), refused.out
    assert names(errors_of(refused)[0], *bound), refused.out


def test_a_size_kept_in_the_index_gives_a_new_engine_the_verdict_the_blob_gave(world):
    repo, _, _ = ratchet(world)
    text = grown(ONE, "## Notes")
    assert count(text) == 601
    first = staged(world, repo, NOTE_1, text)
    assert first.code == 1 and len(errors_of(first)) == 2, first.out
    world.tessr(repo, "system", "engine", "stop")
    again = staged(world, repo, NOTE_1, text)
    assert (again.code, errors_of(again)) == (first.code, errors_of(first)), again.out
    kept = staged(world, repo, NOTE_1, ONE)
    assert (kept.code, errors_of(kept)) == (0, []), kept.out


def test_a_form_declared_after_the_sizes_were_kept_reads_the_baseline_again_through_it(world):
    """The numbers of `## 1. Context` and `## 2. Notes` become labels once the form declares them. No Entry is edited,
    so none is refused, though the sizes kept before name each section by its whole title."""
    repo = shaped(world, entry(TITLE, 600, block("## 1. Context", 300), block("## 2. Notes", 250)))
    world.write_config(repo, REGISTRIES + LABELS + NEW, remote="")
    world.commit_all(repo, "the notes' headings carry a label")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed)) == (0, []), landed.out
