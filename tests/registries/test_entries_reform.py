"""A change of a table's row form from `key = "text"` to `key = "id"` (AC-draft-4b6ca5-7): an id stays with its row, or
the change is refused. Adopted in file order, Alpha is `COIN-1` and Beta `COIN-2`, whatever their cells say."""

from __future__ import annotations

import pytest

from support.rowrepo import CONFIG, FILE, Repo, coins, findings, ran, registry, rowrepo, told
from support.world import World, configured, write_lf

HEADER = ("Coin", "Name")
TEXT = registry('on = "table"\ncolumn = "Coin"\nkey = "text"')
BY_ID = configured(registry('on = "table"\ncolumn = "Coin"\nkey = "id"\ntitle_column = "Name"'), "origin")
UNBOUND = "E-ENTRY-UNBOUND"


def adopted(world: World, *cells: str) -> Repo:
    """The rows Alpha, Beta, …, their key cells `cells`, adopted under their text and landed."""
    names = ("Alpha", "Beta", "Gamma")
    return rowrepo(world, TEXT, {FILE: coins(tuple(zip(cells, names)), HEADER)}, ("adopt", FILE))


def never_beta(fixture: Repo, clone) -> None:
    answer = fixture.tessr(clone, "brief", "COIN-1")
    assert "Beta" not in answer.out, told(answer)


def test_ids_that_the_cells_exchange_are_refused_by_the_hook(world):
    # refs: AC-draft-4b6ca5-7
    fixture = adopted(world, "COIN-2", "COIN-1")
    clone = fixture.on_main(fixture.a)
    world.git(clone, "switch", "-q", "-c", "form")
    write_lf(clone / CONFIG, BY_ID)
    never_beta(fixture, clone)
    answer = fixture.through_the_hook(clone)
    found = findings(answer.out + answer.err)
    assert answer.code != 0 and [item.code for item in found] == [UNBOUND, UNBOUND], told(answer)
    for number, states in ((1, 2), (2, 1)):
        [item] = [item for item in found if f"COIN-{number} is " in item.message]
        assert f"COIN-{states}" in item.message, item
        assert item.next.startswith("keep ") and "text" in item.next, f"the first way out keeps the declared form: {item}"


def test_no_tree_reads_the_other_row_even_past_the_hook(world):
    # refs: AC-draft-4b6ca5-7
    fixture = adopted(world, "COIN-2", "COIN-1")
    fixture.land({CONFIG: BY_ID})
    for clone in (fixture.on_main(fixture.a), fixture.on_main(fixture.b)):
        never_beta(fixture, clone)
        fixture.tessr(clone, "sync")
    assert fixture.rows() == {1: ("active", "#coin-2"), 2: ("active", "#coin-1")}, "a sync recorded the other row"
    never_beta(fixture, fixture.on_main(fixture.b))


def test_the_one_row_whose_number_differs_is_refused_alone(world):
    # refs: AC-draft-4b6ca5-7
    """It passes before the change as after it: Beta's cell states 3, a number no Entry has."""
    fixture = adopted(world, "COIN-1", "COIN-3")
    answer = fixture.check_branch(fixture.branch("form", {CONFIG: BY_ID}))
    codes = [item for item in findings(answer.err) if item.code == UNBOUND]
    assert answer.code == 1 and len(codes) == 1 and "COIN-2" in codes[0].message, told(answer)


def test_numbers_that_agree_pass_in_one_commit_and_sync_records_them(world):
    # refs: AC-draft-4b6ca5-7
    """It passes before the change as after it: the repair may not refuse a sound change of form."""
    fixture = adopted(world, "COIN-1", "COIN-2")
    clone = fixture.on_main(fixture.a)
    world.git(clone, "switch", "-q", "-c", "form")
    write_lf(clone / CONFIG, BY_ID)
    answer = fixture.through_the_hook(clone)
    assert answer.code == 0, told(answer)
    world.git(clone, "push", "-q", "origin", "form")
    fixture.merge("form")
    ran(fixture.check_main(), "the check of main after the change of form")
    fixture.record()
    assert fixture.rows() == {1: ("active", "#COIN-1"), 2: ("active", "#COIN-2")}
    ran(fixture.check_main(), "the check of main once recorded")


OLD = registry('on = "table"\ncolumn = "Old"\nkey = "id"\ntitle_column = "Name"')
NEW = configured(OLD.replace('column = "Old"', 'column = "New"'), "origin")


def columned(*new: str) -> tuple[tuple[str, str, str], ...]:
    """`COIN-1` Alpha and `COIN-2` Beta under `Old`, and `new` under `New`."""
    return (("COIN-1", new[0], "Alpha"), ("COIN-2", new[1], "Beta"))


def recolumned(world: World, rows, files: dict[str, str]):
    """The answer of the hook to a commit of `files`, on `rows` declared by the column `Old` and granted; the fixture and
    the clone it ran in."""
    fixture = rowrepo(world, OLD, {FILE: coins(rows, ("Old", "New", "Name"))})
    clone = fixture.on_main(fixture.a)
    world.git(clone, "switch", "-q", "-c", "form")
    for path, text in files.items():
        write_lf(clone / path, text)
    return fixture, clone, fixture.through_the_hook(clone)


def test_a_change_of_the_column_alone_gives_no_id_the_other_row(world):
    # refs: AC-draft-4b6ca5-7
    _, _, answer = recolumned(world, columned("COIN-2", "COIN-1"), {CONFIG: NEW})
    found = findings(answer.out + answer.err)
    assert answer.code != 0 and [item.code for item in found] == [UNBOUND, UNBOUND], told(answer)
    assert {number for number in (1, 2) for item in found if f"COIN-{number} is " in item.message} == {1, 2}, found


@pytest.mark.parametrize("how", ["columns-that-agree", "header-renamed"])
def test_a_change_of_the_column_that_moves_no_id_passes(world, how):
    # refs: AC-draft-4b6ca5-7
    """It passes before the change as after it. A renamed header leaves the former form no row to compare."""
    if how == "columns-that-agree":
        rows, files = columned("COIN-1", "COIN-2"), {CONFIG: NEW}
    else:
        rows = columned("a", "b")
        files = {CONFIG: NEW, FILE: coins(rows, ("New", "Note", "Name"))}
    fixture, clone, answer = recolumned(world, rows, files)
    assert answer.code == 0, told(answer)
    assert '"Alpha"' in ran(fixture.tessr(clone, "brief", "COIN-1"), "brief COIN-1").out
