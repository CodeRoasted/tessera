"""The choice of an exchange and of a turn, followed to its end (AC-28, ADR-5.2). Two files whose names changed and two
files whose texts were rewritten leave one tree, so `check` asks. One relink line answers for the whole round, and so
does a new title in each file; either way the branch lands, and each number is where its author said."""

from __future__ import annotations

import pytest

from support.exchanged import (ACTS, ENDS, HOMES, SUBJECTS, Names, actions, answered, asked, at, changed_or_right,
                               exchanged, files, new_text, numbers, own, plan, refused, relink, relinks, unnumbered)

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"
ROUNDS = ("exchange", "turn")


def right_where_they_stand(act: str) -> dict[str, tuple[str, str]]:
    """Each number of `act` at the name it had, on the document that stands there, under its new title."""
    held = {path: title for path, title in ENDS[act].values()}
    return {f"DEC-{number}": (at(HOMES[number]), f"{held[at(HOMES[number])]}, as numbered") for number in numbers(act)}


# -- the files changed names -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("first", [5, 6, 7])
def test_one_relink_of_a_turn_answers_for_the_other_two(world, first):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, "turn")
    lines = dict(zip(numbers("turn"), relinks("turn")))
    names.run(lines.pop(first))
    assert names.lines() == {(UNBOUND, at(HOMES[number])): line for number, line in lines.items()}
    names.run(lines.pop(min(lines)))
    assert names.lines() == {(UNBOUND, at(HOMES[number])): line for number, line in lines.items()}


# -- each number is right where it stands ----------------------------------------------------------------------------

@pytest.mark.parametrize("act, how", [("exchange", "merge"), ("exchange", "squash"), ("exchange", "rebase"),
                                      ("turn", "squash")])
def test_a_new_title_in_each_file_keeps_each_number_at_its_name_and_lands_with_no_line(world, act, how):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, act)
    assert answered(names.lines()) == refused(act)
    [choice] = {tuple(asked(line)[1]) for line in names.lines().values()}
    for path in choice:
        names.run(f"retitle {path}")
    ends = right_where_they_stand(act)
    assert (names.errors(), names.ends(*numbers(act))) == ([], ends)
    names.commit("new titles")
    assert (names.errors("HEAD"), names.moves()) == ([], [])
    names.lands(how, ends)
    names.git("checkout", "-q", "-B", "work", "main")
    for name in files(act):
        names.append(name)
    names.git("add", "-A")
    assert (names.errors(), names.ends(*numbers(act))) == ([], ends), "edited again"


@pytest.mark.parametrize("name", ["old", "other", "last"])
def test_one_new_title_of_the_three_of_a_turn_is_no_answer(world, name):
    # refs: AC-28
    names = exchanged(world, "turn")
    names.retitle(name)
    names.git("add", "-A")
    assert names.errors() != []
    assert names.wrong_offers() == []


# -- edited in the same change ---------------------------------------------------------------------------------------

EDITED = [(act, edited) for act in ACTS for edited in ([[name] for name in files(act)] + [files(act)])]


def edits(names: Names, edited: list[str], retitled: bool = False) -> None:
    for name in edited:
        names.append(name)
        if retitled:
            names.retitle(name)
    names.git("add", "-A")


@pytest.mark.parametrize("act, edited", EDITED, ids=lambda value: value if isinstance(value, str) else "-".join(value))
def test_files_edited_with_their_titles_kept_get_the_answer_they_get_unedited(world, act, edited):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, act)
    edits(names, edited)
    assert answered(names.lines()) == refused(act)
    for line in relinks(act):
        names.run(line)
    assert (names.errors(), names.ends(*numbers(act))) == ([], ENDS[act])
    if len(edited) == len(files(act)):
        names.commit("the change of names, edited")
        names.lands("squash", ENDS[act])


@pytest.mark.parametrize("act, edited", EDITED, ids=lambda value: value if isinstance(value, str) else "-".join(value))
def test_a_document_edited_and_retitled_is_offered_to_no_other_entry(world, act, edited):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, act)
    edits(names, edited, retitled=True)
    assert names.wrong_offers() == []
    names.commit()
    assert names.wrong_offers("HEAD") == []


# -- an Entry that main does not hold --------------------------------------------------------------------------------

ARRIVALS, DEPARTURES = new_text("Arrivals"), new_text("Departures")


@pytest.mark.parametrize("first, second, ends", [
    ("old", "third", {"DEC-5": (at("third"), SUBJECTS[5]), "DEC-7": (at("old"), "Arrivals")}),
    ("third", "fourth", {"DEC-7": (at("fourth"), "Arrivals"), "DEC-8": (at("third"), "Departures")})],
    ids=["with-one-of-main", "both-of-the-branch"])
def test_a_page_adopted_on_the_branch_then_exchanged_gets_the_choice_and_lands(world, first, second, ends):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.holds({"third": ARRIVALS, **({"fourth": DEPARTURES} if second == "fourth" else {})})
    for name in ("third", "fourth") if second == "fourth" else ("third",):
        names.service.adopt([at(name)], False)
    names.commit("the pages adopted")
    assert names.errors("HEAD") == []
    names.renamed([(first, "between"), (second, first), ("between", second)])
    found = {(UNBOUND, at(name)): changed_or_right(relink(int(entry[4:]), path), *sorted((first, second)))
             for (entry, (path, _)), name in zip(ends.items(), (first, second))}
    assert names.lines() == found
    for entry, (path, _) in ends.items():
        names.run(f"tessr relink {entry} {path}")
    every = {**own(_5="old", _6="other"), **ends}
    assert (names.errors(), names.ends(*(int(entry[4:]) for entry in every))) == ([], every)
    names.commit("exchanged")
    names.lands("squash", every)


def test_a_page_that_another_clone_minted_changes_no_finding_and_is_no_git_error(world):
    # refs: AC-28, ADR-5.2
    """DEC-7's first text is in the other clone alone; this one has the Ledger that records it."""
    names = exchanged(world, "exchange", remote=True)
    other = world.clone(names.root / "remote.git", "beside")
    minted = world.tessr(other, "mint", "adr", "Arrivals", "--json")
    assert minted.code == 0 and minted.json()["id"] == "DEC-7", minted.out + minted.err
    names.fetch()
    assert names.ends(7)["DEC-7"][0] == "E-RESOLVE-PENDING", "the premise: this clone's Ledger records it"
    assert answered(names.lines()) == refused("exchange")
    for line in relinks("exchange"):
        names.run(line)
    names.commit("the exchange")
    names.lands("squash", ENDS["exchange"])


# -- a retired page adopted again ------------------------------------------------------------------------------------

def adopted_again(world) -> Names:
    """DEC-5 retired, its file moved to `third.md` and adopted there as DEC-7, on `main` and recorded."""
    names = Names(world)
    names.retired_on_main(5, True)
    names.git("checkout", "-q", "main")
    names.git("mv", at("old"), at("third"))
    names.service.adopt([at("third")], False)
    names.commit("the retired page adopted again")
    names.git("checkout", "-q", "-B", "work")
    assert (names.errors(), names.ends(6, 7)) == ([], {**own(_6="other"), "DEC-7": (at("third"), SUBJECTS[5])})
    return names


@pytest.mark.parametrize("way", [0, 1], ids=["changed-names", "right-where-they-stand"])
def test_a_retired_page_adopted_again_then_exchanged_gets_the_choice_of_its_new_number(world, way):
    # refs: AC-28, ADR-5.2
    names = adopted_again(world)
    names.renamed([("other", "between"), ("third", "other"), ("between", "third")])
    lines = {(UNBOUND, at("other")): changed_or_right(relink(6, "third"), "other", "third"),
             (UNBOUND, at("third")): changed_or_right(relink(7, "other"), "other", "third")}
    assert names.lines() == lines
    if way == 0:
        names.run(relink(6, "third"))
        assert names.lines() == {(UNBOUND, at("third")): relink(7, "other")}
        names.run(relink(7, "other"))
        ends = {"DEC-6": (at("third"), SUBJECTS[6]), "DEC-7": (at("other"), SUBJECTS[5])}
    else:
        for line in actions(lines[UNBOUND, at("other")], "")[1]:
            names.run(line)
        ends = {"DEC-6": (at("other"), f"{SUBJECTS[5]}, as numbered"), "DEC-7": (at("third"), f"{SUBJECTS[6]}, as numbered")}
    assert (names.errors(), names.ends(6, 7)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


def test_a_retired_page_adopted_again_and_landed_over_another_is_never_the_others(world):
    # refs: AC-28, ADR-5.2
    names = adopted_again(world)
    before = names.git("rev-parse", "main")
    names.on_main(lambda: names.git("mv", "-f", at("third"), at("other")))
    names.run(f"git mv {at('other')} {at('third')}")
    lines = names.lines()
    assert set(lines) == {(UNBOUND, at("other"))}
    assert at("third") not in lines[UNBOUND, at("other")] + names.ends(6)["DEC-6"][1]
    names.run(f"git checkout {before} -- {at('other')}")
    assert (names.errors(), names.ends(6, 7)) == ([], {**own(_6="other"), "DEC-7": (at("third"), SUBJECTS[5])})


# -- a new page that two freed names held ----------------------------------------------------------------------------

@pytest.mark.parametrize("commits", [1, 2, 3], ids=["one-commit", "two-commits", "three-commits"])
def test_a_new_page_that_took_two_freed_names_is_never_offered_to_the_entry_whose_document_stands_elsewhere(world, commits):
    # refs: AC-28, ADR-5.2
    """`main` moved `old.md` to `third.md`, which no `tessr sync` recorded. A new page written at `old.md` goes on to
    `last.md`, whose own document goes to `fourth.md`; then its author does what `fourth.md`'s finding says."""
    names = Names(world, numbers=(5, 6, 7))
    names.on_main(lambda: names.renamed([("old", "third")]))
    names.holds({"old": new_text("Arrivals")})
    if commits >= 2:
        names.commit("a page at the freed name")
    names.renamed([("last", "fourth"), ("old", "last")])
    if commits == 3:
        names.commit("the page passes on to the next name")
    ends = {**own(_5="third", _6="other", _7="fourth"), "DEC-8": (at("fresh"), "Arrivals")}
    assert names.wrong_offers() == []
    names.run(f"git mv {at('last')} {at('fresh')}")
    names.run(relink(7, "fourth"))
    assert names.wrong_offers() == []
    if names.ends(5) != own(_5="third"):
        names.run(relink(5, "third"))
    assert names.lines() == {(UNREGISTERED, at("fresh")): unnumbered("fresh")}
    names.run(plan("fresh"))
    assert (names.errors(), names.ends(5, 6, 7, 8)) == ([], ends)
    names.commit("settled")
    names.lands("squash", ends)


def test_two_untitled_pages_exchanged_are_told_by_their_recorded_texts(world):
    # refs: AC-28, ADR-5.2
    """No title to know them by, and none that can be new: the texts alone say whose each one is."""
    texts = {"old": "The cold store keeps it.\n", "other": "A night shift is two people.\n"}
    names = Names(world, texts=texts)
    names.renamed(ACTS["exchange"])
    assert answered(names.lines()) == refused("exchange")
    for line in relinks("exchange"):
        names.run(line)
    ends = {"DEC-5": (at("other"), texts["old"].strip()), "DEC-6": (at("old"), texts["other"].strip())}
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("the lines")
    names.lands("merge", ends)
