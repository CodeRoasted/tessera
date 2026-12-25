"""A name asked by its slug, `keel` for `Keel`, in a clone that never fetched its Ledgers: refused as the name itself is,
since its number, counted from the rows that stand, is another's once a row has left."""

from __future__ import annotations

import pytest

from support.mcp import Mcp
from support.unfetched import cut_off, names_that_lost_a_row, never_fetched, or_start, refusals, then_brief


@pytest.mark.parametrize("tool", ["brief", "cites", "citers"])
def test_offline_a_name_asked_by_its_slug_is_refused_as_the_name_is(world, tool):
    # refs: AC-560, ADR-22.2.5
    clone = never_fetched(world, names_that_lost_a_row(world))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, [(tool, {"address": "keel"}, "aaa", or_start(then_brief("keel")))]) == {}
    assert door.close() == 0
