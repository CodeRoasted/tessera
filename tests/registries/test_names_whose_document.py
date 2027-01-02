"""Whose a document is by the record (ADR-5.2, *Whose a document is, the Ledger says*), where one source of the record alone
says it: the title of a text recorded after the number was given, and a number that a reset released."""

from __future__ import annotations

import pytest

from support.exchanged import EXCHANGE, SUBJECTS, Names, at, relink
from support.filenames import NAME, Author, at_anothers, choice, findings, messages, right


@pytest.mark.parametrize("tree", ["staged", "default"])
def test_a_title_that_a_later_text_brought_says_whose_a_document_is(world, tree):
    # refs: AC-draft-90a03e-1, ADR-5.2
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
    assert findings(names, tree) == {(NAME, at(name)): choice(name) for name in ("old", "other")}
    names.git("checkout", "-q", *(["-B", "work", "main"] if tree == "default" else ["work"]))
    author = Author(names, {5: "other", 6: "old"}).until_green()
    right(names, author)
    assert [title for _, title in names.ends(5, 6).values()] == [later[5], later[6]]


@pytest.mark.parametrize("tree", ["staged", "default"])
def test_after_a_reset_released_the_numbers_the_documents_are_those_of_the_new_ones(world, tree):
    # refs: AC-draft-90a03e-1, ADR-5.2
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
    assert findings(names, tree) == {(NAME, at(name)): choice(name) for name in ("old", "other")}
    assert messages(names, tree)[at("old")] == at_anothers("old", 7, 8)
