"""No citing line that a branch written again several times left wrong passes in silence, and none that is right is asked
about, but where the documents state it (ADR-6.2, AC-draft-0b0003-3): random lives of a clone (support/lived.py), the hooks
run by git. A pull request plays a few lives, the slow part more."""

from __future__ import annotations

from collections import Counter

import pytest

from support.lived import EVERY, RESETS, Life
from support.meant import Twins
from support.rewritten import desk

QUICK, MANY = range(3), range(200, 230)


@pytest.mark.parametrize("operations", [RESETS, EVERY], ids=["resets", "every-operation"])
@pytest.mark.parametrize("seeds", [pytest.param(QUICK, id="quick"), pytest.param(MANY, id="many", marks=pytest.mark.slow)])
def test_no_line_left_wrong_is_silent_but_by_a_stated_limit(world, seeds, operations):
    # refs: AC-draft-0b0003-3, AC-draft-0b0003-2, ADR-6.2
    twins, seen, wrongs = Twins(desk(world)), Counter(), []
    for seed in seeds:
        life = Life(twins, seed, operations)
        life.run()
        seen += life.seen
        wrongs += life.wrongs
    print(dict(seen))
    assert not wrongs, f"{len(wrongs)} lines: " + "\n".join(wrongs)
    assert seen["operations"] >= len(seeds) and seen["wrong, and told"], f"the lives prove too little: {seen}"
