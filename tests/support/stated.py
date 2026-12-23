"""The coin fixture of AC-draft-4b6ca5-2: a table whose rows state their own number, under `key = "number"` and
`numbers_from`. `FULL` is its table, cut from the published list of coin types; `SOUND` is the table of
AC-draft-4b6ca5-4, without the rows `tbd` and Zenotta. "Recorded" means that `tessr sync` ran after the landing
(`Repo.record`), and what `tessr init` granted is recorded from the start."""

from __future__ import annotations

from support.rowrepo import FILE, Repo, Row, coins, registry, rowrepo, told
from support.world import GIVEN_NOTICE, ROW_NOTICE, Result, World

HEADER = ("Coin type", "Symbol", "Coin name")
FROM = 'numbers_from = "the pull request that asks for the coin type"'
FORM = 'on = "table"\ncolumn = "Coin type"\nkey = "number"\ntitle_column = "Coin name"'
CONFIG_TEXT = registry(FORM, FROM)
ZERO = ("0", "BTC", "Bitcoin")
ETHER = ("60", "ETH", "Ether")
TESTNET = ("1", "TEST", "Testnet")
VERTCOIN = ("**28**", "VTC", "Vertcoin")
CLASSIC = ("0061", "ETC", "Classic")
FREE = ("70", "", "")
GEEQ = ("1019", "GEEQ", "Geeq")
ZENOTTA = ("1019", "ZENO", "Zenotta")
LATER = ("tbd", "LTR", "Later")
FULL: tuple[Row, ...] = (ZERO, ETHER, TESTNET, VERTCOIN, CLASSIC, FREE, GEEQ, ZENOTTA, LATER)
SOUND: tuple[Row, ...] = (ZERO, ETHER, TESTNET, VERTCOIN, CLASSIC, FREE, GEEQ)
GAMMA = ("1505", "GAM", "Gamma")
DELTA = ("1505", "DEL", "Delta")
UNBOUND, TAKEN, UNRECORDED, FORM_ROWS = "E-ENTRY-UNBOUND", "E-ENTRY-TAKEN", "E-ENTRY-UNRECORDED", "E-FORM-ROWS"


def file(*rows: Row) -> dict[str, str]:
    """The registry's file holding `rows`, as a commit writes it."""
    return {FILE: coins(rows, HEADER)}


def put(rows: tuple[Row, ...], old: Row, *new: Row) -> tuple[Row, ...]:
    """`rows` with `new` in the place of `old`; without `old` when `new` is empty."""
    index = rows.index(old)
    return (*rows[:index], *new, *rows[index + 1:])


def stated(world: World, rows: tuple[Row, ...] = SOUND, converge: bool = True,
           more: dict[str, str] | None = None) -> Repo:
    return rowrepo(world, CONFIG_TEXT, {**file(*rows), **(more or {})}, converge=converge)


def given_notices(result: Result) -> list[str]:
    return [line for line in result.out.splitlines() if line.startswith(GIVEN_NOTICE)]


def row_notices(result: Result) -> list[str]:
    return [line for line in result.out.splitlines() if line.startswith(ROW_NOTICE)]


def passes(result: Result, given: int | None = None, row: int | None = None) -> None:
    """`result` is a check with no finding, with `given` lines of `notice[given]` and `row` lines of `notice[row]` where
    a count is given."""
    assert result.code == 0, told(result)
    for wanted, found in ((given, given_notices(result)), (row, row_notices(result))):
        assert wanted is None or len(found) == wanted, f"expected {wanted}, found {found}\n{told(result)}"
