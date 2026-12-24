"""AC-448: the join of the Global registry's histories does not depend on which history is read first."""

from __future__ import annotations

from tessr.config.config import GlobalRegistry
from tessr.recovery.join import join
from tessr.registries.ledger import ACTIVE, LedgerHead, NameBinding, Row

LEXICON = GlobalRegistry("lexicon", "TERM", "Lexicon", ("docs/lexicon.md",), "Name", "Aliases")


def history(commit: str, name: str) -> LedgerHead:
    """A head that granted the ninth name's number to `name`."""
    return LedgerHead(commit * 40, 9, "lexicon", (Row(9, ACTIVE, f"docs/lexicon.md#{name.lower()}", commit * 40),), None,
                      prefixes=("TERM",), granted=((9, "2026-01-01"),), names=(NameBinding(name, 9, ACTIVE),))


def test_the_join_of_three_histories_gives_the_same_numbers_in_every_order():
    # refs: AC-448
    a, b, c = history("a", "Portal"), history("b", "Gate"), history("c", "Door")
    joined = join(LEXICON, [a, b, c], 9, frozenset())
    assert [(name.name, name.number) for name in joined.names] == [("Door", 10), ("Gate", 11), ("Portal", 12)]
    for order in ([c, b, a], [b, a, c]):
        assert join(LEXICON, order, 9, frozenset()) == joined, [head.commit for head in order]
