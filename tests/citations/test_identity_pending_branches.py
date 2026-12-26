"""Drawn histories of two branches that a merge or a squash joins, judged by what each author meant his rows to cite
(ADR-6.2, `support.pendingbranches`)."""

from __future__ import annotations

import pytest

from support.pendingbranches import ALL, NAMED, Campaign


@pytest.mark.parametrize("how, seed", [("merge", 1), ("cross", 5), ("squash", 1)])
def test_drawn_branches_are_joined_with_no_row_wrong_in_silence_and_no_right_row_moved(world, how, seed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-draft-8a5aff-1
    """One change by commit on each side, and each question answered in full; a conflict is answered row by row, or with
    the whole list of one side, and the rows of some lists end with a mark. A merge is read four ways, staged and
    committed, on either branch. A row that ends wrong with nothing said does so in a case that the decision names."""
    told = Campaign(world, seed, histories=20, how=how, shapes=tuple(ALL)).run(rounds=2 if how == "merge" else 1)
    assert dict(told.shown) == {}, "\n".join(line for lines in told.shown.values() for line in lines)
    assert {case.partition(": ")[2] for case in told.named} <= NAMED
    assert told.counts["changes on a branch"] > 30 and told.counts["joins by git"] > 3, told.counts
    assert told.counts[f"{'squash' if how == 'squash' else 'merge'}: lists asked about"], "no join asked: nothing is proved"
