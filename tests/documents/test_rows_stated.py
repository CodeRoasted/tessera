"""A row that states its number (AC-draft-4b6ca5-2): what `tessr init` grants, withholds and names, what `check` says of
a cell that states none, what cites a row, and the mint that is refused."""

from __future__ import annotations

import re

import pytest

from support.rowrepo import FILE, at, coins, findings, has, key_cell, ran, refused, told, within
from support.stated import (CLASSIC, ETHER, FORM_ROWS, FULL, GEEQ, HEADER, LATER, SOUND, TESTNET, VERTCOIN, ZENOTTA,
                            ZERO, put, stated)

GRANTED = {1: ("active", "#COIN-1"), 28: ("active", "#COIN-28"), 60: ("active", "#COIN-60"), 61: ("active", "#COIN-61")}
NOT_NUMBERS = ["tbd", "0x10", "6.2.1", "COIN-60", "-1", "1 505", "+5", "1_000", "²"]
"""The cells of the criterion, then three that a reading by `int()` or `str.isdigit()` would take for a number."""


def of_the_document(answer) -> list[str]:
    """The lines a command printed that are neither a finding nor its `next:`."""
    return [line for line in (answer.out + answer.err).splitlines()
            if not line.startswith(("tessr: ", "  next: "))]


def naming(answer, *words: int) -> list[str]:
    """The lines of `of_the_document` that hold each of `words` as a word of its own."""
    return [line for line in of_the_document(answer) if all(re.search(rf"(?<!\d){word}(?!\d)", line) for word in words)]


@pytest.mark.parametrize("order", ["as-published", "reversed", "by-name"])
def test_init_grants_each_row_the_number_it_states(world, order):
    # refs: AC-draft-4b6ca5-2
    rows = {"as-published": FULL, "reversed": FULL[::-1], "by-name": tuple(sorted(FULL, key=lambda row: row[2]))}[order]
    fixture = stated(world, rows, converge=False)
    clone = fixture.on_main(fixture.a)
    answer = fixture.tessr(clone, "init")
    assert fixture.rows() == GRANTED, told(answer)
    assert (clone / FILE).read_bytes() == coins(rows, HEADER).encode("utf-8"), "init changed the file"
    for number, row in ((1, TESTNET), (28, VERTCOIN), (60, ETHER), (61, CLASSIC)):
        line = at(rows, row)
        resolved = ran(fixture.tessr(clone, "resolve", f"COIN-{number}"), "resolve")
        assert f"\t{FILE}:{line}-{line}\t" in resolved.out, told(resolved)
    zero = [line for line in of_the_document(answer) if "an id's number is at least 1" in line]
    assert len(zero) == 1 and zero[0] in naming(answer, at(rows, ZERO)), f"row 0 is named once: {told(answer)}"
    pair = naming(answer, 1019, at(rows, GEEQ), at(rows, ZENOTTA))
    assert len(pair) == 1 and pair[0].startswith("withheld"), f"the pair 1019 is named once, with both lines: {told(answer)}"


@pytest.mark.parametrize("cell", NOT_NUMBERS)
def test_a_cell_that_states_no_number_is_refused_for_its_row_alone(world, cell):
    # refs: AC-draft-4b6ca5-2
    word = (cell, *LATER[1:])
    rows = put(FULL, LATER, word)
    fixture = stated(world, rows)
    assert fixture.rows() == GRANTED, "the row of the word holds back no other"
    refused(fixture.check_main(), (FORM_ROWS, key_cell(rows, word)), (FORM_ROWS, key_cell(rows, ZENOTTA)))


def test_zero_and_a_free_place_give_no_finding_and_no_entry(world):
    # refs: AC-draft-4b6ca5-2
    """`00` states 0 too, leading zeros aside."""
    rows = (*SOUND, ("00", "NIL", "Nil"))
    fixture = stated(world, rows)
    answer = ran(fixture.check_main(), "the check of a table with 0 and an empty name")
    assert "notice[" not in answer.out, told(answer)
    assert sorted(fixture.rows()) == [1, 28, 60, 61, 1019]


def test_the_id_cites_a_row_and_its_bare_number_does_not(world):
    # refs: AC-draft-4b6ca5-2
    notes = {"docs/a.md": "# A\n\nSee COIN-60 here.\n", "docs/b.md": "# B\n\nCoin type 60 and 60.\n"}
    fixture = stated(world, FULL, more=notes)
    clone = fixture.on_main(fixture.a)
    brief = ran(fixture.tessr(clone, "brief", "COIN-60"), "brief COIN-60")
    assert "Ether" in brief.out and "docs/a.md:3" in brief.out and "docs/b.md" not in brief.out, told(brief)


@pytest.mark.parametrize("number", [70, 1019])
def test_a_row_that_holds_no_number_is_cited_by_none(world, number):
    # refs: AC-draft-4b6ca5-2
    fixture = stated(world, FULL, more={"docs/a.md": f"# A\n\nSee COIN-{number} here.\n"})
    has(fixture.check_main(), "E-CITE-UNKNOWN", "docs/a.md:3:5")


def test_a_mint_is_refused_and_writes_nothing(world):
    # refs: AC-draft-4b6ca5-2
    fixture = stated(world)
    clone = fixture.on_main(fixture.a)
    head, held = fixture.head(), (clone / FILE).read_bytes()
    answer = fixture.tessr(clone, "mint", "coins", "Vault")
    [finding] = findings(answer.err)
    assert answer.code == 1 and finding.code == "E-MINT-GIVEN", told(answer)
    assert FILE in finding.next and "row" in finding.next and "number it was given" in finding.next, finding
    assert (fixture.head(), (clone / FILE).read_bytes()) == (head, held)
    assert world.git(clone, "status", "--porcelain") == ""


@pytest.mark.slow
def test_the_greatest_number_costs_no_more_than_its_row(world):
    # refs: AC-draft-4b6ca5-2
    rows = (*SOUND, ("2147483647", "MAX", "Maximum"))
    fixture = stated(world, rows, converge=False)
    ran(within(world, fixture.on_main(fixture.a), 10, "init"), "init with a row 2147483647")
    assert sorted(fixture.rows()) == [1, 28, 60, 61, 1019, 2147483647]
