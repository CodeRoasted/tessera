"""A tree where the rule on names (ADR-5.2) still answers wrongly, a page changed three ways at once, beside the nearest ones
that it answers right."""

from __future__ import annotations

import pytest

from support.exchanged import Names, new_text, plan, unnumbered


def limit(reason: str):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)


@pytest.mark.parametrize("act", [
    pytest.param("moved-and-retitled", marks=limit("neither the text nor the title is the one that the number was given "
                                                   "under, and no commit holds the page: its adoption is offered alone")),
    "moved", "retitled", "committed-then-moved-and-retitled"])
def test_a_page_numbered_then_changed_before_its_first_commit_is_never_offered_a_second_number_alone(world, act):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.holds({"page": new_text("Arrivals")})
    names.run(plan("page"))
    if act.startswith("committed"):
        names.commit("the page, with its number")
    name = "page"
    if "moved" in act:
        name = "elsewhere"
        names.renamed([("page", name)])
    if "retitled" in act:
        names.retitle(name, "Departures")
    names.git("add", "-A")
    offered = [error["next"] for error in names.errors()]
    assert unnumbered(name) not in offered, offered
