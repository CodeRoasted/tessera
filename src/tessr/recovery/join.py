"""The names rule of a reset of the Global registry (ADR-34.2.4): a join of its Ledger histories by their names.

A global row states no number (ADR-23.2.2), so the rows rule of a reset would release every global entry.
The names rule replaces it:

1. **An Entry is its locator** across the joined heads: the Declaring file and the slug of the name it was minted
   under, which no rename moves. Its state is the most ended a head records, retired before active. Two histories that
   minted one name in one file hold one Entry, whatever number each gave it: it is listed `merged`.
2. **Its number** is the lowest number it holds that no other Entry holds in any head. When every number it holds is
   another Entry's too, it takes the next number above the floor, the entries in the byte order of their locators. A
   number two entries hold is released, and so is every number a head granted that no Entry keeps.
3. **A name one Entry holds in every head that binds it** is kept, in the most ended state a head records: released,
   then retired, then active. Two heads that record two successors for it keep none, and both are listed.
4. **A name two heads bound to two entries** was granted twice: released when any head records it released, else
   bound to no Entry, one `unbind-name <n> <name>` per binding voided.
5. **A name a branch tip declares and no head binds** is listed `declared, bound by no history`.
6. **An active Entry the join leaves with no active name** is retired, and listed `left with no name`; and an active
   name of an Entry the join holds retired is retired with it, so that no active name is left on a retired Entry.

Nothing here reads the order of the heads: the join is a function of their set, so two clones that join the same
histories write the same rows (`join`). A successor that named a renumbered Entry is rewritten to its new id; one that
two heads record otherwise is kept by none."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from ..config.config import GlobalRegistry
from ..foundation.numbers import number_of as numbered
from ..registries.ledger import ACTIVE, RELEASED, RETIRED, LedgerHead, NameBinding, Row

_ENDED = {ACTIVE: 0, RETIRED: 1, RELEASED: 2}
"""How ended a state is: a join keeps the most ended a head records."""


@dataclass(frozen=True)
class Joined:
    """The epoch the names rule writes (ADR-34.2.4): its rows, its names record, its successors, the numbers it
    releases, the bindings it voids (`unbound`, each `(number, name)`), its counter, and what the plan lists: each
    Entry that moved to another number (`moves`, `(old, new, primary name)`), each Entry two heads minted (`merged`),
    each Entry retired for its names (`nameless`), each name bound to two entries (`twice`), each name kept with no
    successor of the two heads recorded (`successors`), and each name a branch tip declares that no head binds
    (`declared`)."""

    rows: tuple[Row, ...]
    days: tuple[tuple[int, str], ...]
    """Each row's grant day: the earliest any head records for a number the Entry held, or for the released number."""
    names: tuple[NameBinding, ...]
    superseded: tuple[tuple[int, str], ...]
    released: tuple[int, ...]
    unbound: tuple[tuple[int, str], ...]
    counter: int
    moves: tuple[tuple[int, int, str], ...]
    merged: tuple[int, ...]
    nameless: tuple[int, ...]
    twice: tuple[str, ...]
    successors: tuple[tuple[str, tuple[str, ...]], ...]
    declared: tuple[str, ...]


def entry_of(joined: Joined) -> Callable[[LedgerHead, Row], int | None]:
    """The number in the epoch `joined` of a head's row (rule 1): the Entry its locator is, None for a released row
    or one with no locator, which is no Entry."""
    numbers = {row.locator: row.number for row in joined.rows if row.state != RELEASED and row.locator}
    return lambda head, row: numbers.get(row.locator) if row.state != RELEASED and row.locator else None


def _bytes(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def recorded(head: LedgerHead, declared: frozenset[str]) -> Joined:
    """The one history `head` as it records itself, for a deleted Ledger the reset has only to put back: nothing is
    released, moved or voided. `declared`, as `join` takes it."""
    return Joined(head.rows, head.granted, head.names, head.superseded, (), (), head.counter, (), (), (), (), (),
                  tuple(sorted(declared - {bound.name for bound in head.names}, key=_bytes)))


def join(registry: GlobalRegistry, heads: list[LedgerHead], floor: int, declared: frozenset[str]) -> Joined:
    """The epoch of the Global registry's histories `heads`, above `floor`; `declared`, the names the branch tips
    declare (rule 5). A row with no locator, a number released under `--unknown released`, is no Entry: it is released
    again."""
    located: dict[str, list[tuple[LedgerHead, Row]]] = {}
    held: dict[int, set[str]] = {}
    for head in heads:
        for row in head.rows:
            if row.locator and row.state != RELEASED:
                located.setdefault(row.locator, []).append((head, row))
                held.setdefault(row.number, set()).add(row.locator)
    granted = {row.number for head in heads for row in head.rows}
    number_of: dict[str, int] = {}
    homeless: list[str] = []
    for locator in sorted(located, key=_bytes):
        own = sorted({row.number for _, row in located[locator] if held[row.number] == {locator}})
        if own:
            number_of[locator] = own[0]
        else:
            homeless.append(locator)
    counter = max([floor, *granted]) if granted else floor
    for locator in homeless:
        counter += 1
        number_of[locator] = counter
    entry_of = {(head.commit, row.number): row.locator for locator, records in located.items()
                for head, row in records}
    names, unbound, twice, successors = _names(registry, heads, entry_of, number_of)
    active = {binding.number for binding in names if binding.state == ACTIVE}
    granted_day = {(head.commit, number): day for head in heads for number, day in head.granted}
    days: dict[int, str] = {}
    rows: dict[int, Row] = {}
    moves: list[tuple[int, int, str]] = []
    merged: list[int] = []
    nameless: list[int] = []
    for locator, records in located.items():
        number = number_of[locator]
        kept = min((row for _, row in records), key=lambda row: (-_ENDED[row.state], row.number, row.blob))
        state = kept.state
        if state == ACTIVE and number not in active:
            state = RETIRED
            nameless.append(number)
        rows[number] = Row(number, state, locator, kept.blob)
        days[number] = min(granted_day[(head.commit, row.number)] for head, row in records)
        numbers = sorted({row.number for _, row in records})
        if len(numbers) > 1:
            merged.append(number)
        primary = _primary(names, number, locator, registry)
        moves.extend((old, number, primary) for old in numbers if old != number)
    released = sorted(granted - set(rows))
    for number in released:
        record = min((row for head in heads for row in head.rows if row.number == number),
                     key=lambda row: (row.locator == "", _bytes(row.locator), row.blob))
        rows[number] = Row(number, RELEASED, record.locator, record.blob)
        days[number] = min(day for (_, granted), day in granted_day.items() if granted == number)
    names = tuple(replace(binding, state=RETIRED) if binding.state == ACTIVE and rows[binding.number].state != ACTIVE
                  else binding for binding in names)
    superseded = _successors(heads, entry_of, number_of, rows, registry)
    return Joined(tuple(rows[number] for number in sorted(rows)), tuple(sorted(days.items())), names, superseded, tuple(released), unbound,
                  max([counter, *rows]) if rows else counter, tuple(sorted(set(moves))), tuple(sorted(merged)),
                  tuple(sorted(nameless)), twice, successors,
                  tuple(sorted(declared - {name for head in heads for name in (b.name for b in head.names)},
                               key=_bytes)))


def _names(registry: GlobalRegistry, heads: list[LedgerHead], entry_of: dict[tuple[str, int], str],
           number_of: dict[str, int]) -> tuple[tuple[NameBinding, ...], tuple[tuple[int, str], ...], tuple[str, ...],
                                               tuple[tuple[str, tuple[str, ...]], ...]]:
    """Rules 3 and 4: each name's binding in the epoch, the bindings voided, the names bound to two entries, and the
    names two heads gave two successors."""
    bindings: dict[str, list[tuple[str | None, NameBinding]]] = {}
    for head in heads:
        for bound in head.names:
            bindings.setdefault(bound.name, []).append((entry_of.get((head.commit, bound.number)), bound))
    names: list[NameBinding] = []
    unbound: list[tuple[int, str]] = []
    twice: list[str] = []
    successors: list[tuple[str, tuple[str, ...]]] = []
    for name in sorted(bindings, key=_bytes):
        records = bindings[name]
        entries = sorted({locator for locator, _ in records if locator is not None}, key=_bytes)
        state = max((bound.state for _, bound in records), key=lambda item: _ENDED[item])
        if len(entries) == 1:
            recorded = sorted({bound.successor for _, bound in records if bound.successor}, key=_bytes)
            if len(recorded) > 1:
                successors.append((name, tuple(recorded)))
            names.append(NameBinding(name, number_of[entries[0]], state, recorded[0] if len(recorded) == 1 else ""))
        elif len(entries) > 1:
            twice.append(name)
            numbers = sorted(number_of[locator] for locator in entries)
            if state == RELEASED:
                names.append(NameBinding(name, numbers[0], RELEASED, ""))
            else:
                unbound.extend((number, name) for number in numbers)
    return tuple(names), tuple(unbound), tuple(twice), tuple(successors)


def _primary(names: tuple[NameBinding, ...], number: int, locator: str, registry: GlobalRegistry) -> str:
    """The primary name of the Entry at `locator`, the epoch's `number`: the name its locator's fragment is the slug
    of, else the first of its names in the record's order, else its locator."""
    from ..registries.names import name_key

    held = [binding.name for binding in names if binding.number == number]
    fragment = locator.rpartition("#")[2]
    return next((name for name in held if name_key(name, registry.slugs) == fragment), held[0] if held else locator)


def _successors(heads: list[LedgerHead], entry_of: dict[tuple[str, int], str], number_of: dict[str, int],
                rows: dict[int, Row], registry: GlobalRegistry) -> tuple[tuple[int, str], ...]:
    """Each retired Entry's successor, as every head that records one records it, rewritten to the epoch's numbers; an
    Entry whose heads record two successors keeps none."""
    found: dict[int, set[str]] = {}
    for head in heads:
        for number, address in head.superseded:
            locator = entry_of.get((head.commit, number))
            if locator is None:
                continue
            target = address
            prefix, _, digits = address.rpartition("-")
            if prefix == registry.prefix and (named := numbered(digits)) is not None:
                successor = entry_of.get((head.commit, named))
                if successor is not None:
                    target = registry.entry_id(number_of[successor])
            found.setdefault(number_of[locator], set()).add(target)
    return tuple(sorted((number, next(iter(targets))) for number, targets in found.items()
                        if len(targets) == 1 and rows[number].state == RETIRED))
