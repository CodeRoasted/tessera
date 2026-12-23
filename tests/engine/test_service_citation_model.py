"""Random work over a small repository, judged by a model of which section each Citation meant (`support.meaning`):
AC-draft-afeeb4-2, AC-draft-afeeb4-5 and AC-draft-afeeb4-6 in the orders nobody wrote down."""

from __future__ import annotations

from support import meaning


def test_a_green_check_never_leaves_a_citation_meaning_another_section(world, meaning_seed, pytestconfig):
    # refs: AC-draft-afeeb4-1, AC-draft-afeeb4-2, AC-draft-afeeb4-5, AC-draft-afeeb4-6
    """`--meaning 200x25` runs 200 repositories of 25 steps; by default a few short ones, their seeds fixed."""
    held = meaning.model(world, meaning_seed)
    held.judge()
    for _ in range(pytestconfig.getoption(meaning.OPTION)[1]):
        held.step()
        held.judge()
