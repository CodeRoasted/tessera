"""A recorded stated row over time (AC-draft-4b6ca5-6): edited, moved, renumbered, deleted, stated again, put back; the
branches made before each; and a change of the row form to `key = "number"` (AC-draft-4b6ca5-7)."""

from __future__ import annotations

import pytest

from support.rowrepo import CONFIG, FILE, at, coins, findings, has, key_cell, ran, refused, registry, rowrepo, told
from support.stated import (CONFIG_TEXT, ETHER, FREE, GAMMA, HEADER, SOUND, TAKEN, TESTNET, UNBOUND, file, passes,
                            put, row_notices, stated)
from support.world import configured, write_lf

WITHOUT = put(SOUND, ETHER)
ZETA = ("60", "ZET", "Zeta")
AT_60 = f"{FILE}#COIN-60"
NOTE = {"docs/note.md": "# Note\n\nPlain words.\n"}


def ether(symbol: str = "ETH", name: str = "Ether", number: str = "60"):
    """The table with the row Ether written so."""
    return put(SOUND, ETHER, (number, symbol, name))


def retired(fixture) -> None:
    """The row Ether deleted and its Entry retired in one commit of a branch, whose check passes, then landed; the
    retirement is not recorded yet."""
    clone = fixture.on_main(fixture.a)
    world = fixture.world
    world.git(clone, "switch", "-q", "-C", "gone")
    write_lf(clone / FILE, coins(WITHOUT, HEADER))
    ran(fixture.tessr(clone, "retire", "COIN-60", "--force"), "retire COIN-60 --force")
    fixture.commit(clone, {}, "Ether goes")
    passes(fixture.check(clone))
    world.git(clone, "push", "-q", "origin", "gone")
    fixture.merge("gone")


def test_another_symbol_or_another_order_passes_in_silence(world):
    # refs: AC-draft-4b6ca5-6
    fixture = stated(world)
    for name, rows in (("symbol", ether(symbol="ETX")), ("sorted", tuple(sorted(SOUND, key=lambda row: row[2])))):
        answer = fixture.check_branch(fixture.branch(name, file(*rows)))
        passes(answer, given=0, row=0)


def test_a_changed_name_is_told_on_the_branch_and_not_on_main(world):
    # refs: AC-draft-4b6ca5-6
    fixture = stated(world)
    answer = fixture.check_branch(fixture.branch("renamed", file(*ether(name="Aether"))))
    passes(answer, given=0, row=1)
    [notice] = row_notices(answer)
    assert "COIN-60" in notice and "Ether" in notice and "Aether" in notice, notice
    swapped = put(put(SOUND, ETHER, ("60", "ETH", "Testnet")), TESTNET, ("1", "TEST", "Ether"))
    answer = fixture.check_branch(fixture.branch("swapped", file(*swapped)))
    passes(answer, given=0, row=2)
    assert sorted("COIN-60" in line for line in row_notices(answer)) == [False, True], told(answer)
    fixture.merge("swapped")
    passes(fixture.check_main(), given=0, row=0)


GONE = {"renumbered": ether(number="62"), "deleted": WITHOUT, "emptied": ether(name="")}


@pytest.mark.parametrize("how", GONE)
def test_a_row_that_goes_leaves_its_entry_unbound(world, how):
    # refs: AC-draft-4b6ca5-6
    fixture = stated(world)
    refused(fixture.check_branch(fixture.branch("gone", file(*GONE[how]))), (UNBOUND, AT_60))


def test_a_retired_number_is_taken_by_no_later_branch(world):
    # refs: AC-draft-4b6ca5-6
    """Before the retirement is recorded and after it. Ether as it was passes, and stays retired; with another Symbol it
    is another row."""
    edited = ("60", "ETX", "Ether")
    fixture = stated(world)
    fixture.branch("old", NOTE)
    fixture.branch("old-edit", file(*ether(symbol="ETX")))
    retired(fixture)
    fixture.branch("zeta", file(*WITHOUT, ZETA))
    fixture.branch("edited", file(*WITHOUT, edited))
    fixture.branch("ether", file(*WITHOUT, ETHER))
    for recorded in (False, True):
        assert (fixture.rows()[60][0] == "retired") is recorded, fixture.rows()
        refused(fixture.check_branch("zeta"), (TAKEN, key_cell((*WITHOUT, ZETA), ZETA)))
        refused(fixture.check_branch("edited"), (TAKEN, key_cell((*WITHOUT, edited), edited)))
        passes(fixture.check_branch("ether"))
        passes(fixture.check_branch("old"))  # made before the deletion, it adds nothing
        passes(fixture.check_branch("old-edit"))
        if not recorded:
            fixture.record()
    assert fixture.rows()[60][0] == "retired"


def test_a_retired_row_put_back_lands_as_its_tombstone_and_the_restore_follows(world):
    # refs: AC-draft-4b6ca5-6
    fixture = stated(world)
    retired(fixture)
    fixture.record()
    fixture.branch("ether", file(*WITHOUT, ETHER))
    fixture.merge("ether")
    passes(fixture.check_main())
    fixture.record()
    assert fixture.rows()[60] == ("retired", "#COIN-60")
    clone = fixture.on_main(fixture.a)
    world.git(clone, "switch", "-q", "-C", "restore")
    ran(fixture.tessr(clone, "ledger", "restore", "COIN-60"), "ledger restore COIN-60")
    fixture.commit(clone, {}, "Ether returns")
    passes(fixture.check(clone))
    world.git(clone, "push", "-q", "origin", "restore")
    fixture.merge("restore")
    fixture.record()
    assert fixture.rows()[60] == ("active", "#COIN-60")
    passes(fixture.check_main())
    resolved = ran(fixture.tessr(fixture.b, "resolve", "COIN-60"), "resolve COIN-60").out
    line = at((*WITHOUT, ETHER), ETHER)
    assert f"\t{FILE}:{line}-{line}\t" in resolved and resolved.splitlines()[0].endswith("\tbound"), resolved


def test_a_row_lost_past_a_red_check_is_put_back_by_itself_alone(world):
    # refs: AC-draft-4b6ca5-6
    fixture = stated(world)
    fixture.land(file(*WITHOUT))
    refused(fixture.check_main(), (UNBOUND, AT_60))
    fixture.land(NOTE)
    refused(fixture.check_main(), (UNBOUND, AT_60))
    has(fixture.check_branch(fixture.branch("zeta", file(*WITHOUT, ZETA))), TAKEN, key_cell((*WITHOUT, ZETA), ZETA))
    edited = ("60", "ETX", "Ether")
    has(fixture.check_branch(fixture.branch("edited", file(*WITHOUT, edited))), TAKEN, key_cell((*WITHOUT, edited), edited))
    passes(fixture.check_branch(fixture.branch("back", file(*WITHOUT, ETHER))), row=0)
    fixture.merge("back")
    passes(fixture.check_main(), row=0)


def test_a_branch_older_than_a_row_passes_and_may_not_cite_it(world):
    # refs: AC-draft-4b6ca5-6
    fixture = stated(world)
    fixture.branch("old", NOTE)
    fixture.branch("citing", {"docs/note.md": "# Note\n\nAs COIN-1505 says.\n"})
    fixture.land(file(*SOUND, GAMMA))
    fixture.record()
    passes(fixture.check_branch("old"))
    refused(fixture.check_branch("citing"), ("E-CITE-PENDING", "docs/note.md:3:4"))


def test_a_spent_number_landed_past_a_red_check_is_red_at_that_commit_alone(world):
    # refs: AC-draft-4b6ca5-6
    """The stated limit."""
    rows = (*WITHOUT, ZETA)
    fixture = stated(world)
    retired(fixture)
    fixture.record()
    fixture.land(file(*rows))
    refused(fixture.check_main(), (TAKEN, key_cell(rows, ZETA)))
    fixture.land(NOTE)
    passes(fixture.check_main())
    status = ran(fixture.tessr(fixture.b, "status", "coins"), "status coins").out
    [line] = [line for line in status.splitlines() if line.startswith("COIN-60 ")]
    assert "retired" in line and "Zeta" in line, line


# A change of the row form to `key = "number"` (AC-draft-4b6ca5-7), the case that needs this key.

TEXT = registry('on = "table"\ncolumn = "Coin type"\nkey = "text"')


@pytest.mark.parametrize("agree", [False, True], ids=["numbers-that-differ", "numbers-that-agree"])
def test_a_change_from_text_to_number_moves_no_id(world, agree):
    # refs: AC-draft-4b6ca5-7
    """Adopted in file order, Alpha is `COIN-1` and Beta `COIN-2`, whatever their cells say."""
    cells = ("1", "2") if agree else ("2", "1")
    rows = ((cells[0], "ALP", "Alpha"), (cells[1], "BET", "Beta"))
    fixture = rowrepo(world, TEXT, file(*rows), ("adopt", FILE))
    name = fixture.branch("form", {CONFIG: configured(CONFIG_TEXT, "origin")})
    clone = fixture.of_branch(name)
    answer = fixture.check(clone)
    if agree:
        passes(answer, row=0)
        fixture.merge(name)
        fixture.record()
        assert fixture.rows() == {1: ("active", "#COIN-1"), 2: ("active", "#COIN-2")}
        passes(fixture.check_main())
    else:
        found = findings(answer.err)
        assert answer.code == 1 and [item.code for item in found] == [UNBOUND, UNBOUND], told(answer)
        assert all(item.next.startswith("keep ") and "text" in item.next for item in found), found
        assert "Beta" not in fixture.tessr(clone, "brief", "COIN-1").out


def test_a_free_place_was_never_an_entry(world):
    # refs: AC-draft-4b6ca5-6
    """Emptying a name that was empty, or dropping a free place, drops nothing."""
    fixture = stated(world)
    answer = fixture.check_branch(fixture.branch("tidy", file(*put(SOUND, FREE))))
    passes(answer, given=0, row=0)


COLUMNS = ("Old", "New", "Coin name")


@pytest.mark.parametrize("agree", [False, True], ids=["ids-exchanged", "ids-that-agree"])
def test_a_change_of_the_column_under_number_moves_no_id(world, agree):
    # refs: AC-draft-4b6ca5-7
    new = ("1", "2") if agree else ("2", "1")
    text = CONFIG_TEXT.replace('column = "Coin type"', 'column = "Old"')
    rows = (("1", new[0], "Alpha"), ("2", new[1], "Beta"))
    fixture = rowrepo(world, text, {FILE: coins(rows, COLUMNS)})
    changed = configured(text.replace('column = "Old"', 'column = "New"'), "origin")
    answer = fixture.check_branch(fixture.branch("form", {CONFIG: changed}))
    if agree:
        passes(answer, row=0)
    else:
        found = findings(answer.err)
        assert answer.code == 1 and [item.code for item in found] == [UNBOUND, UNBOUND], told(answer)
        assert {number for number in (1, 2) for item in found if f"COIN-{number} is " in item.message} == {1, 2}, found
