"""The model of every tree of four names (`support.nametrees`), against trees that ADR-5.2 describes in words. A document missing
from it here would hide a bad tree."""

from __future__ import annotations

import pytest

from support.nametrees import HOME, NAMES, every_tree, one_of_each_kind, truth

# old, other, last, third: a, b and c are the documents of the first three; n is a new text, - is nothing
WORDS = [
    # the act, the tree, and where its author has each document
    ("nothing changed", "abc-", "old other last"),
    ("a shift", "-acb", "other third last"),
    ("an exchange", "bac-", "other old last"),
    ("three names that turn", "cab-", "other last old"),
    ("a shift whose first name holds a new text", "nacb", "other third last"),
    ("a document put over another's", "-ac-", "other - last"),
    ("a page rewritten, its old text kept", "nbca", "third other last"),
    ("a copy", "abca", "old other last"),
    ("a copy whose original was rewritten", "nbaa", "third other -"),
    ("every page rewritten", "nnn-", "- - -"),
]


@pytest.mark.parametrize("words, tree, places", WORDS, ids=[row[0].replace(" ", "-") for row in WORDS])
def test_the_model_reads_a_tree_as_its_words_say_it(words, tree, places):
    # refs: ADR-5.2
    assert [name or "-" for name in truth(tuple(tree)).values()] == places.split()


@pytest.mark.parametrize("equal", [False, True], ids=["three texts", "two equal texts"])
def test_each_document_is_at_a_name_that_holds_it_and_at_no_name_of_two(equal):
    # refs: ADR-5.2
    for tree in every_tree(equal):
        places = [name for name in truth(tree, equal).values() if name]
        assert len(places) == len(set(places)), tree
        for each, name in truth(tree, equal).items():
            text = "a" if equal and each == "b" else each
            assert name is None or tree[NAMES.index(name)] == text, tree
            assert name or tree.count(text) <= len([e for e in HOME if (e == "b" and equal or e == text) and truth(tree, equal)[e]]), tree


def test_one_tree_of_each_kind_stands_for_every_tree():
    # refs: ADR-5.2
    assert (len(every_tree(False)), len(one_of_each_kind(False))) == (625, 130)
    assert (len(every_tree(True)), len(one_of_each_kind(True))) == (256, 160)
