"""The lines of a change of names as they are printed (AC-39, ADR-5.2): one that starts with a command is pasted whole, so
it holds no blank, and one whose command holds a blank opens with words. Each kind of change is asked where its lines can
hold and where they cannot, with one of its lines typed and with none."""

from __future__ import annotations

import re

import pytest

from support.exchanged import (ACTS, ENDS, PUT_BACK, REGISTRIES, Names, actions, at, back_in_a_round, new_text,
                               numbers)

COMMAND = re.compile(r"(?:tessr|git|mv|rm) ")
TEMPORARY = REGISTRIES.replace("counter_start = 5\n", 'counter_start = 5\nlifetime = "temporary"\n')
PLACES = ["numbered", "temporary", "retired", "filled"]


def changed(world, act: str, place: str, typed: bool) -> Names:
    """`act`, staged: as it is, in a temporary Registry, beside a retired Entry, or with a new text at its first name."""
    names = Names(world, numbers=numbers(act), registries=TEMPORARY if place == "temporary" else REGISTRIES)
    if place == "retired":
        names.retired_on_main(6, recorded=True)
    names.renamed(ACTS[act])
    if place == "filled" and act == "shift":
        names.holds({"old": new_text("Arrivals")})
    if typed:
        path, _ = ENDS[act]["DEC-5"]
        names.typed((5, path))
    return names


def printed(names: Names) -> list[str]:
    """Every `next:` that `check` gives and that `resolve` gives of an id it refuses."""
    ends = names.ends(*names.numbers).values()
    return [error["next"] for error in names.errors()] + [end[1] for end in ends if end[0].startswith("E-")]


@pytest.mark.parametrize("typed", [False, True], ids=["no-line", "one-line-typed"])
@pytest.mark.parametrize("act, place", [(act, place) for act in ACTS for place in PLACES
                                        if act == "shift" or place != "filled"])
def test_a_printed_line_that_starts_with_a_command_holds_no_blank(world, act, place, typed):
    # refs: AC-39, ADR-5.2
    lines = printed(changed(world, act, place, typed))
    assert lines, "the premise: the change of names is refused"
    found = [line for line in lines if COMMAND.match(line) and ("<" in line or ">" in line)]
    assert found == [], "\n".join(found)


@pytest.mark.parametrize("place", ["temporary", "retired"])
def test_once_a_line_is_typed_the_names_are_put_back_by_a_line_that_opens_with_words(world, place):
    # refs: AC-28, AC-39, ADR-5.2
    """A typed line says that the files changed names, so the choice is gone; no line can hold, so the round is."""
    names = changed(world, "exchange", place, typed=True)
    round_back = PUT_BACK + back_in_a_round("old", "other")
    lines = names.lines()
    assert round_back in lines.values(), lines
    for command in actions(round_back, at("fresh"))[0]:
        names.run(command)
    names.untyped(5)
    assert names.errors() == []
    assert {entry: end[0] for entry, end in names.ends(5).items()} == {"DEC-5": at("old")}
