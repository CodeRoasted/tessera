"""A number that an earlier reset released stays released when a later one joins a history that never knew it, though a file
states the number by then (ADR-13.2, *The rows rule*)."""

from __future__ import annotations

from support.held import mint, number, three
from support.installed import land, ok
from support.stale import applied, cloned, plan
from support.world import write_lf


def test_a_number_that_an_earlier_reset_released_stays_released_though_a_file_now_states_it(world):
    # refs: ADR-13.2, AC-draft-63bdd2-5
    held = three(world, granted=True)
    write_lf(held.a / "docs/adr/loose.md", "# A loose decision\n\nIts name states no number.\n")
    assert "DEC-4" in ok(world, held.a, "adopt", "docs/adr/loose.md").out
    land(world, held.a, "A loose decision")
    active = held.head()
    applied(world, held.a)
    held.set_to(active)
    assert number(mint(held, cloned(world, held.remote, "c"))) == "DEC-5", "the premise: a history that knows no reset"
    world.git(held.a, "mv", "docs/adr/loose.md", "docs/adr/DEC-4.md")
    land(world, held.a, "The loose decision takes the number's name")
    joined = plan(world, held.a)
    assert len(joined["parents"]) == 2, joined["parents"]
    assert [(item["id"], item["reason"]) for item in joined["released"]] == [("DEC-4", "released by an earlier reset")]
    assert "DEC-4" not in joined["kept"], joined["kept"]
