"""A validation gives numbers of two kinds at once: those that the names of its files bear, then one to each draft, counted
from the counter and never from the greatest number a file states (ADR-2.2, AC-275). `decide` judges the two in turn, so
the two together are judged here, on every case up to a stated size, through the methods of the allocator that write them:
`drafts_start`, `numbers` and `child`. Git, the network and the clone's own files are out. Nothing is drawn."""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from functools import cache
from itertools import combinations, product
from types import SimpleNamespace
from typing import NamedTuple

import pytest

from support.deciding import ENDED, GONE, HELD, READ, Case, Objects
from support.numbercases import NEW, cases
from tessr.config.config import make_registry
from tessr.foundation.errors import TesseraError
from tessr.registries import ledger
from tessr.registries.allocator import Allocator
from tessr.registries.granting import LandedNumbers, Removal
from tessr.registries.held_head import Held

NIGHT = pytest.mark.skipif(not os.environ.get("TESSERA_TESTS_EVERY_CASE"),
                           reason="a million validations: TESSERA_TESTS_EVERY_CASE=1 runs them, as the nightly run does")
DAY, CLONE, ADR = "2026-12-30", "c" * 6, make_registry("adr", "ADR", "Decisions", 1, "docs/adr", "{PREFIX}-{n}.md")


class Validation(NamedTuple):
    case: Case
    claims: tuple[str, ...]
    """The files it takes at the number that their names bear."""
    drafts: tuple[str, ...]
    lacking: frozenset[str]
    """Those of `claims` that the default branch lacks."""

    def landed(self) -> dict[str, int]:
        """What the names of the default branch bear that no Entry has."""
        return {place: held[1] for place, held in self.case.files.items() if held and held[0] == READ
                and place not in self.lacking and place not in self.case.rows.values()}


def validations(files: int, numbers: int, most: int) -> Iterator[Validation]:
    """Each validation of `most` drafts at most, whose files bear each a number of its own that no Entry has: such a
    file is known, or refused, before any row is written."""
    for case in cases(files, numbers):
        if case.act != ("mint", NEW) or not case.seen:
            continue
        free = [place for place, held in case.files.items() if held and held[0] == READ and place not in case.rows.values()
                and case.rows.get(held[1], ENDED) == ENDED]
        for size in range(len(free) + 1):
            for claims in combinations(free, size):
                if len({case.files[place] for place in claims}) < size:
                    continue
                for count, lacks in product(range(0 if claims else 1, most + 1), range(size + 1)):
                    for lacking in combinations(claims, lacks):
                        yield Validation(case, claims, tuple(f"draft-{at}" for at in range(count)), frozenset(lacking))


def expected(of: Validation) -> dict[int, str] | None:
    """The rows it adds, or None where the contract refuses it."""
    (files, rows, counter, _, hist, kept, rec, _), claims, drafts, _ = of
    claimed = {files[place][1]: place for place in claims}
    for number, place in claimed.items():
        removed = number in hist or rows.get(number) == ENDED
        alone = [held for held in files.values()].count((READ, number)) == 1
        if not alone or removed and rec[number][1].get(place) != "text":
            return None
    above = [number for number in (*of.landed().values(), *(number for number in hist if number not in kept))
             if number > counter and number not in rows]
    last = max(above, default=0)
    if last and last not in claimed and (drafts or any(counter < number < last for number in claimed)):
        return None
    number, taken = last if last in claimed else counter, {held[1] for held in files.values() if held} | {*rows, *hist}
    for draft in drafts:
        number = next(free for free in range(number + 1, number + len(taken) + 2) if free not in taken)
        claimed[number] = draft
    return claimed


class Landings:
    """What the default branch says of the documents of one validation."""

    def __init__(self, of: Validation):
        self.of_, case = of, of.case
        landed: dict[int, tuple[str, ...]] = {}
        for place, number in of.landed().items():
            landed[number] = (*landed.get(number, ()), place)
        self.numbers = LandedNumbers("t" * 40, landed, {number: "r" * 40 for number in case.hist if number not in case.kept},
                                     case.files, frozenset(case.kept))

    def of(self, key: str) -> LandedNumbers:
        return self.numbers

    def files(self, key: str) -> Mapping[str, tuple[str, int] | None]:
        return {place: (HELD, held[1]) if place in self.of_.lacking else held for place, held in self.of_.case.files.items()}

    def removal(self, key: str, head: ledger.LedgerHead, number: int) -> Removal | None:
        return Removal("r" * 40, "elsewhere", blob(f"the text of {number}")) if number in self.of_.case.rec else None

    def removals(self, key: str, numbers) -> dict[int, Removal]:
        return {}

    def cut(self) -> None:
        return None

    def refusal(self, *_: object) -> TesseraError:
        return Allocator._remote_error(SimpleNamespace(remote="origin"), "a number landed", b"")


class InMemory(Allocator):
    """The allocator over a Ledger held in memory, whose counter is the one on record and that no other head stands beside."""

    def counter(self, registry, head) -> int:
        return head.counter

    def floor_counter(self, prefix: str) -> None:
        return None

    def held(self, registry, head, whole: bool = False) -> Held:
        return Held()


GIT = Objects()


@cache
def blob(text: str) -> str:
    return GIT.object_oid("blob", text.encode())


@cache
def ledger_of(rows: tuple[tuple[int, str], ...], counter: int) -> ledger.LedgerHead:
    held = [ledger.Row(number, *((ledger.REMOVED, f"was-{number}") if place == ENDED else
                                 (ledger.ACTIVE, f"was-{number}" if place == GONE else place)), blob(place)) for number, place in rows]
    files = {"counter": f"{counter}\n", "registry": "adr\n", "prefixes": "ADR\n",
             "granted": "".join(f"{row.number}\t{DAY}\n" for row in held),
             **({"entries": "".join(row.line() for row in held)} if held else {})}
    built = ledger._build(GIT, {name: text.encode() for name, text in files.items()}, (), "a Ledger\n")
    built.write(GIT)
    return ledger.read_heads(GIT, [built.commit])[built.commit]


def given(of: Validation) -> dict[int, str] | None:
    """The rows that the allocator writes for it, None where it refuses: with the act's words, or, for a number that is
    another document's, by the builder of the row, since the act's own words are its caller's."""
    case = of.case
    head = ledger_of(tuple(sorted(case.rows.items())), case.counter)
    allocator = InMemory(GIT, SimpleNamespace(clone_id=lambda: CLONE), SimpleNamespace(
        registries={"adr": ADR}, remote="origin", local_mode=False, names=None), today=lambda: DAY, landings=Landings(of))
    claimed = {case.files[place][1]: place for place in of.claims}
    start = allocator.drafts_start(ADR, head, frozenset(claimed))
    numbers = dict(zip(allocator.numbers(ADR, head, frozenset(claimed), start), of.drafts)) if of.drafts else {}
    texts = {place: f"the text of {number}" if case.rec.get(number, ("", {}))[1].get(place) == "text" else place
             for number, place in claimed.items()}
    rows = [ledger.Row(number, ledger.ACTIVE, place, blob(texts.get(place, place)))
            for number, place in sorted({**claimed, **numbers}.items())]
    fresh = {row.number: DAY for row in rows}
    try:
        built = allocator.child(head, max(case.counter, *fresh), ledger.with_rows(head, rows), "", "A validation\n", dates=fresh,
                                claimed=frozenset(claimed), taken=lambda found: AssertionError(found), start_of_drafts=start)
    except TesseraError:
        return None
    except ValueError as refused:
        assert "no Grant names the row" in str(refused), of
        return None
    built.write(GIT)
    read = ledger.read_heads(GIT, [built.commit])[built.commit]
    return {row.number: row.locator for row in read.rows if row.state == ledger.ACTIVE and case.rows.get(row.number, ENDED) == ENDED}


@pytest.mark.parametrize(("files", "numbers", "drafts", "count"), [
    (2, 2, 2, 49_158), (1, 3, 2, 21_168), pytest.param(3, 2, 2, 833_992, marks=NIGHT),
    pytest.param(2, 3, 2, 673_688, marks=NIGHT)])
def test_a_validation_numbers_its_files_by_their_names_and_its_drafts_from_the_counter(files, numbers, drafts, count):
    # refs: AC-draft-38e81b-9
    judged = 0
    for judged, of in enumerate(validations(files, numbers, drafts), 1):
        assert given(of) == expected(of), of
    assert judged == count
