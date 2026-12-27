"""Whose a document is by the record (ADR-5.2, *Whose a document is, the Ledger says*), where one source of the record alone
says it: the title of a text recorded after the number was given, a number that a reset released, a title that `main`
changed under the same text."""

from __future__ import annotations

import pytest

from support.exchanged import EXCHANGE, SUBJECTS, Names, answered, at, refused, relink


@pytest.mark.parametrize("tree", ["staged", "default"])
def test_a_title_that_a_later_text_brought_says_whose_a_document_is(world, tree):
    # refs: AC-28, ADR-5.2
    """Each number was given under one title, and the texts recorded with its later moves have another."""
    names = Names(world)
    later = {5: "Warm store", 6: "Day shift"}

    def moved(pairs: dict[int, tuple[str, str]]) -> None:
        for number, (name, to) in pairs.items():
            names.renamed([(name, to)])
            names.retitle(to, later[number])
            names.git("add", "-A")
            names.run(relink(number, to))

    for pairs in ({5: ("old", "third"), 6: ("other", "fourth")}, {5: ("third", "old"), 6: ("fourth", "other")}):
        names.on_main(lambda pairs=pairs: moved(pairs))
        names.recorded()
    names.renamed(EXCHANGE)
    for name in ("old", "other"):
        names.append(name)
    names.git("add", "-A")
    if tree == "default":
        names.commit("the exchange, unanswered")
        names.land("squash")
    assert answered(names.lines(tree)) == refused("exchange")
    names.git("checkout", "-q", "work")
    names.run(relink(5, "other"))
    names.run(relink(6, "old"))
    ends = {"DEC-5": (at("other"), later[5]), "DEC-6": (at("old"), later[6])}
    assert (names.errors(), names.ends(5, 6)) == ([], ends)


@pytest.mark.parametrize("tree", ["staged", "default"])
def test_after_a_reset_released_the_numbers_the_documents_are_those_of_the_new_ones(world, tree):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.git("checkout", "-q", "main")
    reset = ("ledger", "reset", "adr")
    planned = world.tessr(names.repo, *reset, "--plan", "--json").json()
    assert [item["id"] for item in planned["released"]] == ["DEC-5", "DEC-6"], planned
    done = world.tessr(names.repo, *reset, "--confirm", "adr", "--digest", planned["digest"])
    assert done.code == 0, done.out + done.err
    for name in ("old", "other"):
        names.service.adopt([at(name)], False)
    names.commit("adopted again")
    assert names.ends(7, 8, tree="default") == {"DEC-7": (at("old"), SUBJECTS[5]), "DEC-8": (at("other"), SUBJECTS[6])}
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed(EXCHANGE)
    if tree == "default":
        names.commit("the exchange, unanswered")
        names.land("squash")
    both = (at("old"), at("other"))
    assert answered(names.lines(tree)) == {
        ("E-ENTRY-UNBOUND", at("old")): (relink(7, "other"), both),
        ("E-ENTRY-UNBOUND", at("other")): (relink(8, "old"), both)}


@pytest.mark.parametrize("tree", ["staged", "default"])
def test_two_titles_exchanged_over_texts_that_stay_move_no_number(world, tree):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.retitle("old", SUBJECTS[6])
    names.retitle("other", SUBJECTS[5])
    names.git("add", "-A")
    if tree == "default":
        names.commit("the titles")
        names.land("squash")
    assert names.errors(tree) == []
    assert names.ends(5, 6, tree=tree) == {"DEC-5": (at("old"), SUBJECTS[6]), "DEC-6": (at("other"), SUBJECTS[5])}
    if tree == "default":
        names.renamed([("other", "third"), ("old", "other")])
        assert names.lines()["E-ENTRY-UNBOUND", at("old")] == relink(5, "other")
