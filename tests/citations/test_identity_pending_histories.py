"""Drawn histories of a list between two commits, judged by what its author meant each row to cite (ADR-6.2,
`support.pendinghistories`): what `check` asks, what `tessr fix` writes, and what neither of them says."""

from __future__ import annotations

import pytest

from support.pendinghistories import NAMED, UNNAMED, Campaign


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_drawn_histories_are_read_as_the_decision_says_and_fix_writes_once(world, seed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Every row of every list that ADR-6.2 decides, each step drawn among all an author does. A row that ends on
    another item with nothing said does so in a history that the criterion names (`NAMED`), or in one of
    three that the rule leaves silent and that it does not name (`UNNAMED`)."""
    told = Campaign(world, seed, histories=50, steps=5).run()
    assert set(told.silent) <= {*NAMED, *UNNAMED}, told.shown
    assert told.unread == []
    assert told.written_twice == [], "`tessr fix`, run again, changed a file"
    assert told.red_once_committed == [], "a change that `check` passed is refused once committed"
    assert told.ends["asked"] > 5 and told.ends["right"] > 5, told.ends


@pytest.mark.parametrize("seed", [11, 12])
def test_an_author_who_inserts_and_runs_fix_never_ends_on_a_wrong_item_unasked(world, seed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """No row is added, taken out or repaired by hand, and no item is taken back: none of the silent cases applies."""
    told = Campaign(world, seed, histories=50, steps=5, plain=True).run()
    assert told.shown == []
    assert told.unread == [] and told.written_twice == [] and told.red_once_committed == []
    assert told.ends["asked"] > 5 and told.ends["right"] > 5, told.ends
