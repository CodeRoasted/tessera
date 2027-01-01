"""The two rules that read what an earlier build left of a deleted Ledger (AC-130, ADR-13.2), each a function of values alone
in `tessr.registries.ledger`, tried on every value up to a size. Neither takes the Horizon: a rule that cannot ask for it
cannot free a number by it.

- `counts_from(own, floor, witness)`: the counter that a grant counts from. `own` is the Ledger's; `floor` and `witness` are
  what the floor of the prefix and the clear's witness hold for it, None where there is none, `Unread(ref, commit)` where the
  ref does not read.
- `covers(mark, floors, cleared, reaches)`: whether a record covers `mark`, `Mark(key, head, counter, prefixes)`, its
  `prefixes` those that the Ledger at its head recorded, None where the clone does not hold that head; else the Ledger is
  lost. `reaches(head)` says whether `head` is the mark's or after it."""

from __future__ import annotations

from itertools import product

import pytest

from tessr.foundation.errors import TesseraError
from tessr.registries import ledger

COUNTERS = range(4)
ABSENT, SOME = None, "a" * 40
MINE, OTHERS = "plan", "notes"


def rule(name: str):
    assert hasattr(ledger, name), f"the rule is no function of values: tessr.registries.ledger has no {name}"
    return getattr(ledger, name)


def test_a_grant_counts_from_the_greatest_counter_on_record_and_from_nothing_that_it_cannot_read():
    # refs: AC-130, AC-621
    counts_from, unread = rule("counts_from"), rule("Unread")
    held = [ABSENT, *COUNTERS]
    wrong = [(own, floor, witness) for own, floor, witness in product(COUNTERS, held, held)
             if counts_from(own, floor, witness) != max([own, *(kept for kept in (floor, witness) if kept is not ABSENT)])]
    assert not wrong, wrong
    at_floor, at_witness = unread("refs/tessera/floor/PLN", SOME), unread("refs/tessera/cleared", SOME)
    for own, other in product(COUNTERS, held):
        for lost, given in ((at_floor, (at_floor, other)), (at_witness, (other, at_witness))):
            with pytest.raises(TesseraError) as refused:
                counts_from(own, *given)
            [told] = refused.value.diagnostics
            assert (told.code, told.location) == ("E-ALLOC-REGRESSION", lost.ref), (own, given)


def floors_of_plan() -> list[list]:
    """No floor, or the floor of PLN with one `purged` line of either key, its counter the line's or a greater one that the
    purge of another Registry raised."""
    return [[], *([ledger.Floor(SOME, "PLN", counter, ((key, "b" * 40, line, SOME),))]
                  for key, line, counter in product((MINE, OTHERS), COUNTERS, COUNTERS) if counter >= line)]


def witnesses() -> list:
    """No witness, or one that lists the Ledger of either key deleted, and a counter or none for each of two prefixes."""
    counters = [ABSENT, *COUNTERS]
    return [None, *(ledger.Cleared(SOME, ((ledger.ledger_ref(key), "c" * 40),), None, tuple(
        (prefix, counter, SOME) for prefix, counter in (("OLD", old), ("PLN", new)) if counter is not ABSENT))
        for key, old, new in product((MINE, OTHERS), counters, counters))]


def test_a_mark_is_dropped_where_a_record_covers_it_and_is_a_lost_ledgers_everywhere_else():
    # refs: AC-130
    """A record covers by the head of the mark's own key that it lists deleted, at the mark's or after it; or by a counter, of a
    floor or the witness, for each prefix that the mark's Ledger recorded, which a clone without that head cannot name."""
    covers, mark_of = rule("covers"), rule("Mark")
    wrong, seen = [], set()
    for counter, prefixes, reached, floors, cleared in product(
            COUNTERS, (None, frozenset(), frozenset({"PLN"}), frozenset({"OLD", "PLN"})), (False, True), floors_of_plan(),
            witnesses()):
        recorded = {prefix: kept for prefix, kept, _ in cleared.counters} if cleared else {}
        for floor in floors:
            recorded[floor.prefix] = max(floor.counter, recorded.get(floor.prefix, -1))
        listed = (any(key == MINE for floor in floors for key, *_ in floor.purged)
                  or cleared is not None and cleared.deleted[0][0] == ledger.ledger_ref(MINE))
        expected = (listed and reached
                    or bool(prefixes) and all(recorded.get(prefix, -1) >= counter for prefix in prefixes))
        found = covers(mark_of(MINE, "d" * 40, counter, prefixes), floors, cleared, lambda head: reached)
        seen.add(expected)
        if found is not expected:
            wrong.append((counter, prefixes, reached, floors, cleared, found))
    assert seen == {True, False} and not wrong, f"{len(wrong)} wrong, the first: {wrong[:1]}"
