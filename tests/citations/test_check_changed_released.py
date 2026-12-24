"""An accepted finding of a released id that changes through an Entry its Citation never names (ADR-8.2, AC-74): the
document of `DEC-2` was adopted again as `DEC-3`, a `released` line says so, and `docs/plan.md` cites
`DEC-2.decision`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import (CONFIGURATION, IGNORE, MOVES, assert_passes_as_debt, assert_refused_alike, committed, ignoring, item,
                            judged, listed_debt, placed, staged)
from support.released import STATED, ok, released_twice

PLAN, AGAIN = "docs/plan.md", "docs/adr/cache.md"
HEADINGS = {"E-CITE-STALE": "## Decision", "E-CITE-RELEASED": "## Choice"}
"""The finding of `DEC-2.decision`, by the heading that `DEC-3` holds: the section is still there, or is retitled."""
OTHER_OF = {"E-CITE-STALE": "E-CITE-RELEASED", "E-CITE-RELEASED": "E-CITE-STALE"}


def accepted_as(world, code: str, accepted: str) -> tuple[Path, str]:
    """A clone, its `HEAD` landed, whose `docs/plan.md` holds the finding `code`, accepted by an item or as debt; and the
    text of `DEC-3` that turns it into the other finding."""
    clone = released_twice(world)[1]
    world.git(clone, "mv", STATED, AGAIN)
    ok(world.tessr(clone, "adopt", AGAIN), "adopt")
    text = (clone / AGAIN).read_text("utf-8").replace("DEC-2", "DEC-3")
    assert text.count("## Decision") == 1, text
    texts = {each: text.replace("## Decision", heading) for each, heading in HEADINGS.items()}
    committed(world, clone, {AGAIN: texts[code], PLAN: "# Plan\n\nSee DEC-2.decision.\n",
                             MOVES: "released\tDEC-2\tDEC-3\n"}, "DEC-2's document adopted again")
    world.git(clone, "push", "-q", "--no-verify", "origin", "main")
    assert placed(judged(world, clone)[1]) == [(code, PLAN)]
    if accepted == "item":
        committed(world, clone, {IGNORE: ignoring(item(code, PLAN, "DEC-2.decision"))}, "the finding ignored")
    else:
        registries = (clone / CONFIGURATION).read_text("utf-8")
        committed(world, clone, {CONFIGURATION: registries + listed_debt(PLAN)}, "the finding accepted as debt")
    world.git(clone, "push", "-q", "--no-verify", "origin", "main")
    assert judged(world, clone) == (0, []), "the full check passes HEAD"
    return clone, texts[OTHER_OF[code]]


@pytest.mark.parametrize("code", HEADINGS)
def test_ac74_an_ignored_finding_of_a_released_id_that_its_new_entry_turns_is_refused(world, code):
    clone, turned = accepted_as(world, code, "item")
    staged(world, clone, {AGAIN: turned})
    assert world.git(clone, "diff", "--cached", "--name-only") == AGAIN
    assert_refused_alike(world, clone, [(OTHER_OF[code], PLAN), ("E-IGNORE-STALE", IGNORE)])


@pytest.mark.parametrize("code", HEADINGS)
def test_ac74_a_finding_of_a_released_id_held_as_debt_passes_whatever_it_becomes(world, code):
    clone, turned = accepted_as(world, code, "debt")
    staged(world, clone, {AGAIN: turned})
    assert_passes_as_debt(world, clone)
