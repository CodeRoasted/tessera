"""A shift whose first name holds a new text (AC-28, ADR-5.2): `other.md` moved to `third.md`, `old.md` to `other.md`,
and a text of nobody's written at `old.md`. No line can tell a new document from a page rewritten, so each finding gives
the author a choice of two `git mv`. Each action is followed as printed to the landing and past `tessr sync`."""

from __future__ import annotations

import pytest

from support.exchanged import (SUBJECTS, Names, actions, at, beside, document, exchanged, new_or_rewritten, new_text,
                               own, plan, relink, relinks, unnumbered)

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"
CHOICE = new_or_rewritten("old", 5, "other")
ASKED = {(UNBOUND, at("old")): CHOICE, (UNBOUND, at("other")): CHOICE, (UNREGISTERED, at("third")): CHOICE}
ORDERS = ["staged", "one-commit", "three-commits", "lines-first"]


def shifted(world, order: str) -> Names:
    names = exchanged(world, "shift", 2 if order == "three-commits" else 1)
    if order == "lines-first":
        for line in relinks("shift"):
            names.run(line)
        assert names.errors() == [], "the premise: the lines hold"
        names.commit("the shift and its lines")
    names.holds({"old": new_text("Arrivals")})
    if order in ("one-commit", "three-commits"):
        names.commit("the new text")
    return names


@pytest.mark.parametrize("order", ORDERS)
def test_every_finding_asks_whether_the_first_name_holds_a_new_document(world, order):
    # refs: AC-28, ADR-5.2
    """The whole answer: no finding besides, so no relink line written before is an `E-MOVES-LINE`."""
    names = shifted(world, order)
    assert names.lines("staged") == ASKED
    names.commit()
    assert names.lines("HEAD") == ASKED


def test_a_page_rewritten_with_its_old_text_over_another_kept_page_is_the_same_tree(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.holds({"third": document(6), "other": document(5), "old": new_text("Arrivals")})
    assert names.lines() == ASKED


@pytest.mark.parametrize("order, how", [(order, how) for order in ORDERS for how in ("merge", "squash")])
def test_a_new_document_is_renamed_and_the_two_lines_of_the_shift_hold(world, order, how):
    # refs: AC-28, ADR-5.2
    names = shifted(world, order)
    for line in actions(CHOICE, at("fourth"))[0]:
        names.run(line)
    if order != "lines-first":
        waiting = {(UNREGISTERED, at("fourth")): relink(5, "other")}
        assert {**waiting, **names.lines()} == {
            **waiting, (UNBOUND, at("old")): relink(5, "other"), (UNBOUND, at("other")): relink(6, "third"),
            (UNREGISTERED, at("third")): relink(6, "third")}
        for line in relinks("shift"):
            names.run(line)
    assert names.lines() == {(UNREGISTERED, at("fourth")): unnumbered("fourth")}
    names.run(plan("fourth"))
    ends = {**own(_5="other", _6="third"), "DEC-7": (at("fourth"), "Arrivals")}
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("the choice made")
    names.lands(how, ends)


@pytest.mark.parametrize("order, how", [(order, how) for order in ORDERS for how in ("merge", "squash")])
def test_a_page_rewritten_keeps_its_name_and_its_old_text_is_adopted(world, order, how):
    # refs: AC-28, ADR-5.2
    names = shifted(world, order)
    for line in actions(CHOICE, at("fourth"))[1]:
        names.run(line)
    if order == "lines-first":
        lines = names.lines()
        [stale] = [key for key in lines if key[0] == "E-MOVES-LINE"]
        assert set(lines) == {stale, (UNREGISTERED, at("fourth"))}
        assert "DEC-5" in names.moves()[0]
        names.write(".tessera/moves", "\n".join(names.moves()[1:]) + "\n")
        names.git("add", "-A")
    elif order != "staged":
        assert names.lines().get((UNBOUND, at("other"))) == relink(6, "third")
        names.run(relink(6, "third"))
    asked = beside(5, "old", "fourth")
    assert names.lines() == {(UNREGISTERED, at("fourth")): asked}
    for line in actions(asked, "")[1]:
        names.run(line)
    ends = {"DEC-5": (at("old"), "Arrivals"), **own(_6="third"), "DEC-7": (at("fourth"), SUBJECTS[5])}
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("the choice made")
    names.lands(how, ends)


def test_three_names_that_end_on_a_lost_page_are_settled_by_the_printed_lines(world):
    # refs: AC-28, ADR-5.2
    """`last.md` holds DEC-5's document, `old.md` DEC-6's, `other.md` a new text; DEC-7's stands nowhere."""
    names = Names(world, numbers=(5, 6, 7))
    names.holds({"last": document(5), "old": document(6), "other": new_text("Arrivals")})
    names.commit("the act")
    choice = new_or_rewritten("other", 6, "old")
    assert choice in names.lines().values()
    for line in actions(choice, at("fresh"))[1]:
        names.run(line)
    retire = "tessr retire DEC-5 --by DEC-7"
    assert any(retire in line for line in names.lines().values()), names.lines()
    names.run(retire)
    asked = beside(6, "other", "fresh")
    lines = names.lines()
    assert lines == {(UNREGISTERED, at("fresh")): asked}
    names.run(actions(asked, "")[1][0])
    ends = {"DEC-6": (at("other"), "Arrivals"), "DEC-7": (at("last"), SUBJECTS[5]), "DEC-8": (at("fresh"), SUBJECTS[6])}
    assert (names.errors(), names.ends(6, 7, 8)) == ([], ends)
    names.commit("settled")
    names.lands("squash", ends)
    answer = names.service.resolve("DEC-5", "default")
    assert (answer["state"], [hop["address"] for hop in answer["superseded_by"]]) == ("retired", ["DEC-7"])
