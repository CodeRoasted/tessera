"""Two changes of names on the default branch, the second landed with no check before `tessr sync` recorded the lines of
the first (AC-28, ADR-5.2, *A change of names that landed with no check*): `main` is refused as the branch was, and
`tessr sync` never clears it while a number is on another document."""

from __future__ import annotations

import pytest

from support.exchanged import HOMES, SUBJECTS, Names, at

UNBOUND = "E-ENTRY-UNBOUND"
TURN = {"old": "other", "other": "last", "last": "old"}
PAIR_AND_MOVE = {"old": "other", "other": "old", "last": "third"}

SILENT = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "check of the default branch finds nothing, though two numbers are on each other's documents: over landed lines that "
    "no sync has recorded, an Entry's home falls back to its recorded path, which another Entry holds"))
CLEARED = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "sync records the landed lines of two entries whose documents have exchanged names since, and the red main is green"))


def swapped(names: Names, renames: dict[str, str]) -> None:
    """Every rename of `renames` at once."""
    for name in renames:
        names.git("mv", at(name), at(f"{name}-between"))
    for name, to in renames.items():
        names.git("mv", at(f"{name}-between"), at(to))


def landed_twice(world, first: dict[str, str], pair: tuple[str, str], edited: bool) -> tuple[Names, set[str], set[str]]:
    """`main` holds `first` with its lines, unrecorded, then the exchange of the two files `pair`, which nobody answered.
    With it, the ids whose documents the second change moved, and those that the branch was refused for it."""
    names = Names(world, numbers=HOMES)
    swapped(names, first)
    if edited:
        for name in first.values():
            names.append(name)
    names.git("add", "-A")
    for number, home in HOMES.items():
        names.service.relink(f"DEC-{number}", at(first[home]))
    names.git("add", "-A")
    names.commit("the first change, with its lines")
    names.land("squash")
    assert names.errors("default") == [], "the premise: the first change landed whole"
    names.git("checkout", "-q", "-B", "work", "main")
    one, other = pair
    swapped(names, {one: other, other: one})
    names.commit("the second change, unanswered")
    moved = {f"DEC-{number}" for number, home in HOMES.items() if first[home] in pair}
    branch = refused_ids(names, "HEAD")
    names.land("squash")
    return names, moved, branch


def refused_ids(names: Names, tree: str) -> set[str]:
    return {error["message"].split(" ", 1)[0] for error in names.errors(tree) if error["code"] == UNBOUND}


def astray(names: Names) -> list[str]:
    """The ids that resolve on `main` to another number's document."""
    ends = names.ends(*HOMES, tree="default")
    return [entry for entry, (_, title) in ends.items() if title in SUBJECTS.values()
            and title != SUBJECTS[int(entry.removeprefix("DEC-"))]]


@SILENT
@pytest.mark.parametrize("edited", [False, True], ids=["texts-kept", "edited"])
@pytest.mark.parametrize("pair", [("old", "other"), ("other", "last")], ids=["first-two", "last-two"])
def test_two_files_of_an_unrecorded_turn_exchanged_with_no_check_leave_main_refused(world, pair, edited):
    # refs: AC-28, ADR-5.2
    names, moved, branch = landed_twice(world, TURN, pair, edited)
    assert branch == moved, "the branch is refused for both"
    assert refused_ids(names, "default") == moved, f"main is green, with {astray(names)} on another's document"


@pytest.mark.parametrize("edited", [False, pytest.param(True, marks=CLEARED)], ids=["texts-kept", "edited"])
def test_sync_clears_no_red_main_while_a_number_is_on_anothers_document(world, edited):
    # refs: AC-28, ADR-5.2
    names, _, _ = landed_twice(world, PAIR_AND_MOVE, ("other", "third"), edited)
    assert names.errors("default") != [], "the premise: main is refused before the sync"
    names.git("checkout", "-q", "main")
    names.service.sync()
    names.commit("what sync wrote")
    assert names.errors("default") != [], f"main is green, with {astray(names)} on another's document"


def test_a_document_that_takes_the_name_of_one_put_over_a_moved_entry_is_refused(world):
    # refs: AC-28, ADR-5.2
    """DEC-5's landed line names a file that a copy of DEC-6's document has filled since: DEC-7's document, put there in
    its turn, still belongs to DEC-7."""
    names = Names(world, numbers=HOMES)
    names.git("mv", at("old"), at("third"))
    names.service.relink("DEC-5", at("third"))
    names.commit("a move, with its line")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    names.write("third", names.text("other"))
    names.commit("the copy over it")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    swapped(names, {"third": "last", "last": "third"})
    names.commit("the exchange, unanswered")
    refusals = {error["location"].split(":")[0]: error["next"] for error in names.errors("HEAD")}
    assert refusals.get(at("last")) == f"tessr relink DEC-7 {at('third')}", (refusals, names.ends(*HOMES, tree="HEAD"))
