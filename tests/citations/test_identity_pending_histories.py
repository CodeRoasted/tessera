"""Drawn histories of a list, judged by what its author meant each row to cite (ADR-6.2, `support.pendinghistories`):
what `check` asks, what `tessr fix` writes, and what neither of them says."""

from __future__ import annotations

import pytest

from support.pending import ALPHA, BETA, GAMMA, Scene, bare
from support.pendinghistories import NAMED, Campaign


@pytest.mark.parametrize("seed", [1, 2])
def test_drawn_histories_are_read_as_the_decision_says_and_fix_writes_once(world, seed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Each step is drawn among all an author does, and each question is answered in full before a commit. A row that
    ends on another item with nothing said does so in a history that the criterion names (`NAMED`)."""
    told = Campaign(world, seed, histories=80, steps=4).run()
    assert set(told.silent) <= NAMED, told.shown
    assert told.unread == []
    assert told.written_twice == [], "`tessr fix`, run again, changed a file"
    assert told.asked_again == [], "a question outlived its answer in one edit"
    assert told.red_once_committed == [], "a change that `check` passed is refused once committed"
    assert told.ends["asked"] > 5 and told.ends["right"] > 5 and told.answered, told


@pytest.mark.parametrize("seed", [11])
def test_an_author_of_one_change_by_commit_never_ends_on_a_wrong_item_unasked(world, seed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """One change, `tessr fix`, the answer to all that is asked, and the commit, four times: none of the silent cases
    is of him."""
    told = Campaign(world, seed, histories=80, steps=4, one=True).run()
    assert told.shown == []
    assert told.unread == [] and told.written_twice == []
    assert told.asked_again == [] and told.red_once_committed == []
    assert told.ends["right"] > 60 and told.answered > 5 and told.commits == 4, told


def test_a_row_whose_item_is_taken_out_never_passes_for_the_next_one(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The rows of `Alpha.` and `Gamma.`; `Alpha.` is taken out, and `tessr fix` is run. `Alpha.`'s row then reads as
    a row added for `Beta.`, unless it is asked about or refused."""
    scene = Scene(world, {"list.md": bare(1, 3)})
    scene.items(BETA, GAMMA)
    for command in ("before `tessr fix`", "after it"):
        assert any(one.line == 3 for one in scene.found()), f"{ALPHA} {command}"
        scene.fix()
