"""The successor of a retired name's entry, where a reset of the global registry joins two histories."""

from __future__ import annotations

from tessr.config.config import GlobalRegistry
from tessr.recovery.join import join
from tessr.registries.ledger import ACTIVE, RETIRED, LedgerHead, NameBinding, Row

NAMES = GlobalRegistry("global", "WORD", "Names", ("docs/names.md",), "Name")
BLOB = "0" * 40


def head(commit: str, second: str, successor: str) -> LedgerHead:
    """One history: entry 1, "Door", retired for `successor`, and entry 2, minted under the name `second`."""
    rows = (Row(1, RETIRED, "docs/names.md#door", BLOB), Row(2, ACTIVE, f"docs/names.md#{second.lower()}", BLOB))
    return LedgerHead(commit * 40, 2, "global", rows, None, granted=((1, "2026-01-01"), (2, "2026-01-02")),
                      superseded=((1, successor),),
                      names=(NameBinding("Door", 1, RETIRED), NameBinding(second, 2, ACTIVE)))


def joined(first: str, second: str) -> tuple[list[str], tuple[tuple[int, str], ...]]:
    """The names of the entries in the epoch's order, and the successors it records: "Gate" and "Hatch", both minted
    as 2, take 3 and 4."""
    epoch = join(NAMES, [head("a", "Gate", first), head("b", "Hatch", second)], 2, frozenset())
    return [row.locator.partition("#")[2] for row in epoch.rows if row.state == ACTIVE], epoch.superseded


def test_a_successor_in_another_registry_keeps_its_id_though_a_name_held_its_number():
    assert joined("DEC-2", "DEC-2") == (["gate", "hatch"], ((1, "DEC-2"),))
    assert joined("WORD-2.usage", "WORD-2.usage") == (["gate", "hatch"], ((1, "WORD-2.usage"),))


def test_two_histories_that_name_two_successors_leave_the_entry_none():
    """One number, `WORD-2`, is two entries: each history names its own."""
    assert joined("WORD-2", "WORD-2") == (["gate", "hatch"], ())
