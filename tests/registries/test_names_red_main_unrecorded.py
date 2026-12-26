"""Several changes of names on the default branch, the last landed with no check before `tessr sync` recorded the lines of
those before it (AC-28, ADR-5.2, *A change of names that landed with no check*): `main` is refused as the branch was, and
`tessr sync` never clears it while a number is on another document."""

from __future__ import annotations

import re

import pytest

from support.exchanged import HOMES, SUBJECTS, Names, asked, at, document

UNBOUND = "E-ENTRY-UNBOUND"
TURN = {"old": "other", "other": "last", "last": "old"}
PAIR_AND_MOVE = {"old": "other", "other": "old", "last": "third"}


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


@pytest.mark.parametrize("edited", [False, True], ids=["texts-kept", "edited"])
@pytest.mark.parametrize("pair", [("old", "other"), ("other", "last")], ids=["first-two", "last-two"])
def test_two_files_of_an_unrecorded_turn_exchanged_with_no_check_leave_main_refused(world, pair, edited):
    # refs: AC-28, ADR-5.2
    names, moved, branch = landed_twice(world, TURN, pair, edited)
    assert branch == moved, "the branch is refused for both"
    assert refused_ids(names, "default") == moved, f"main is green, with {astray(names)} on another's document"


@pytest.mark.parametrize("edited", [False, True], ids=["texts-kept", "edited"])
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


# -- more than two changes ----------------------------------------------------------------------------------------------

PAIR, LATER = {"old": "other", "other": "old"}, {"other": "last", "last": "other"}
STEPS = {
    "three-in-a-row": [("lines", TURN), ("lines", PAIR), ("no-check", LATER)],
    "two-unanswered": [("lines", TURN), ("no-check", PAIR), ("no-check", LATER)],
    "never-checked": [("no-check", PAIR), ("no-check", LATER)],
    "a-line-met-again": [("lines", PAIR), ("sync", {}), ("lines", PAIR), ("no-check", LATER)],
    "a-retirement-between": [("lines", PAIR), ("retire", {}), ("no-check", PAIR)],
}
"""Each act of `main` in turn. `lines` are run and landed with the change; the retired number is the one at `last.md`,
which has no line."""


class Main:
    """`main` as its authors mean it: where each document stands (`stands`), and where its number was last put
    (`bound`), by the Ledger (`recorded`) or by a line."""

    def __init__(self, world, edited: bool):
        self.names, self.edited = Names(world, numbers=HOMES), edited
        self.stands, self.bound, self.recorded, self.retired = dict(HOMES), dict(HOMES), dict(HOMES), set()

    def moved(self) -> set[int]:
        return {number for number in HOMES if number not in self.retired and self.stands[number] != self.bound[number]}

    def act(self, how: str, renames: dict[str, str]) -> None:
        names = self.names
        names.git("checkout", "-q", "-B", "work", "main")
        if how == "sync":
            names.service.sync()
            self.recorded = dict(self.bound)
        elif how == "retire":
            [gone] = [number for number, name in self.stands.items() if name == "last"]
            names.service.retire(f"DEC-{gone}", "", force=True)
            self.retired.add(gone)
        swapped(names, renames)
        self.stands = {number: renames.get(name, name) for number, name in self.stands.items()}
        for name in renames.values() if self.edited else ():
            names.append(name)
        names.git("add", "-A")
        if how == "lines":
            names.untyped(*sorted(self.moved()))
            for number in sorted(n for n in self.moved() if self.stands[n] != self.recorded[n]):
                names.service.relink(f"DEC-{number}", at(self.stands[number]))
            names.git("add", "-A")
            self.bound = dict(self.stands)
        names.commit(f"{how} {renames}")
        names.land("squash")


def followed(names: Names, titles: dict[int, str]) -> None:
    """Every printed line run on the branch until nothing is found, for the author who says that the files changed names.
    `titles` tells the documents apart; with an empty one, no line is judged by the title of its file."""
    for _ in range(9):
        errors = names.errors()
        if not errors:
            return
        assert "" in titles.values() or names.wrong_offers(titles=titles) == []
        error = errors[0]
        line = choice[0] if (choice := asked(error["next"])) else error["next"]
        if "edit or delete the line in .tessera/moves" in line:
            located = re.fullmatch(r"\.tessera/moves:(\d+)(?::\d+)?", error["location"])
            said = names.moves()[int(located[1]) - 1] if located else line
            names.untyped(int(re.search(r"DEC-(\d+)", said)[1]))
        else:
            names.run(line)
    raise AssertionError((names.errors(), names.moves()))


@pytest.mark.parametrize("edited", [False, True], ids=["texts-kept", "edited"])
@pytest.mark.parametrize("steps", STEPS.values(), ids=list(STEPS))
def test_after_several_changes_with_no_sync_main_is_refused_until_each_number_is_on_its_document(world, steps, edited):
    # refs: AC-28, ADR-5.2
    main = Main(world, edited)
    names = main.names
    for how, renames in steps:
        main.act(how, renames)
        assert refused_ids(names, "default") == {f"DEC-{number}" for number in main.moved()}, (how, renames, astray(names))
    refused = refused_ids(names, "default")
    names.git("checkout", "-q", "main")
    names.service.sync()
    names.commit("what sync wrote")
    assert refused and refused_ids(names, "default") == refused, f"after the sync, {astray(names)} on another's document"
    names.git("checkout", "-q", "-B", "work", "main")
    followed(names, SUBJECTS)
    active = {number: name for number, name in main.stands.items() if number not in main.retired}
    ends = {f"DEC-{number}": (at(name), SUBJECTS[number]) for number, name in sorted(active.items())}
    assert names.ends(*sorted(active)) == ends
    names.commit("answered")
    names.lands("squash", ends)


# -- one of the two edited, over a line that no sync has recorded --------------------------------------------------------

ONE_EDITED = {"no-title": ("The cold store keeps it.\n", document(6)),
              "one-title": ("# Untold\n\nThe cold store keeps it.\n", "# Untold\n\nA night shift is two people.\n")}


@pytest.mark.parametrize("synced", [False, True], ids=["unrecorded", "recorded"])
@pytest.mark.parametrize("mover", [("DEC-6", "other", "old"), ("DEC-5", "old", "other")], ids=["the-other", "the-edited"])
@pytest.mark.parametrize("kind", ONE_EDITED)
def test_one_edited_page_exchanged_over_a_landed_line_leaves_main_refused(world, kind, mover, synced):
    # refs: AC-28, ADR-5.2
    """One of the two moved to `third.md` with its line; then DEC-5 and DEC-6 exchange names, DEC-5's document edited,
    with no check."""
    first, second = ONE_EDITED[kind]
    names = Names(world, texts={"old": first, "other": second})
    entry, home, still = mover
    names.git("mv", at(home), at("third"))
    names.service.relink(entry, at("third"))
    names.commit("a move, with its line")
    names.land("squash")
    if synced:
        names.git("checkout", "-q", "main")
        names.service.sync()
        names.commit("what sync wrote")
    names.git("checkout", "-q", "-B", "work", "main")
    swapped(names, {still: "third", "third": still})
    names.append("third" if still == "old" else still)
    names.commit("the exchange, unanswered")
    assert refused_ids(names, "HEAD") == {"DEC-5", "DEC-6"}, "the branch is refused for both"
    names.land("squash")
    assert refused_ids(names, "default") == {"DEC-5", "DEC-6"}, names.ends(5, 6, tree="default")


LANDINGS = {
    "one-moved-twice": [{"other": "third"}, {"third": "fourth"}, {"old": "fourth", "fourth": "old"}],
    "each-moved": [{"other": "third"}, {"old": "fourth"}, {"third": "fourth", "fourth": "third"}],
    "exchanged-then-moved": [{"old": "other", "other": "old"}, {"old": "third"}, {"other": "third", "third": "other"}]}
"""Three landings of `main`: two with their lines, then an exchange that nobody answered."""


@pytest.mark.parametrize("synced", [False, True], ids=["never-recorded", "recorded-between"])
@pytest.mark.parametrize("landings", LANDINGS.values(), ids=list(LANDINGS))
@pytest.mark.parametrize("kind", ONE_EDITED)
def test_after_three_landings_one_edited_page_is_refused_the_same_recorded_or_not(world, kind, landings, synced):
    # refs: AC-28, ADR-5.2
    """DEC-5's document is edited with the last exchange. The answer puts each number on its own text, whatever its title."""
    texts = dict(zip((5, 6), ONE_EDITED[kind]))
    names = Names(world, texts={"old": texts[5], "other": texts[6]})
    stands, recorded = {5: "old", 6: "other"}, {5: "old", 6: "other"}
    for renames in landings:
        names.git("checkout", "-q", "-B", "work", "main")
        swapped(names, renames)
        moved = {number: renames[name] for number, name in stands.items() if name in renames}
        stands.update(moved)
        if renames is landings[-1]:
            names.append(stands[5])
        else:
            names.untyped(*moved)
            for number, name in moved.items():
                if name != recorded[number]:
                    names.service.relink(f"DEC-{number}", at(name))
        names.commit("a landing")
        if renames is not landings[-1]:
            assert names.errors("HEAD") == [], "the premise: the branch is answered"
        names.land("squash")
        if synced and renames is not landings[-1]:
            names.recorded()
            recorded.update(stands)
    assert refused_ids(names, "default") == {"DEC-5", "DEC-6"}, names.ends(5, 6, tree="default")
    names.git("checkout", "-q", "main")
    lines = names.moves()
    names.service.sync()
    assert names.moves() == lines, "sync deletes no line of theirs"
    names.commit("what sync wrote")
    assert refused_ids(names, "default") == {"DEC-5", "DEC-6"}, names.ends(5, 6, tree="default")
    names.git("checkout", "-q", "-B", "work", "main")
    followed(names, {5: "", 6: ""})
    names.commit("answered")
    names.land("squash")
    for state in ("landed", "recorded"):
        assert names.errors("default") == [], state
        for number, text in texts.items():
            path, _ = names.ends(number, tree="default")[f"DEC-{number}"]
            assert (path, text.strip() in names.held(path, "default")) == (at(stands[number]), True), (state, number)
        names.recorded()
