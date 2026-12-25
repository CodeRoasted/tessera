"""The model that judges every tree of four names (`support.nametrees`), against the trees AC-28 and ADR-5.2 describe in
words. The search passes each number the model leaves out: a document missing from it here would hide a bad tree."""

from __future__ import annotations

import itertools

import pytest

from support.nametrees import AUTHORS, HOME, NAMES, NOTHING, OWNER, every_tree, exchanged, moved, one_of_each_kind, settled

# old, other, last, third: a, b and c are the documents of the first three; n is a new text, - is nothing
WORDS = [
    # the contract's words, the tree, its change of names, what each author settles
    ("nothing changed", "abc-", "", "abc", "abc"),
    ("a shift", "-acb", "ab", "abc", "abc"),
    ("an exchange", "bac-", "ab", "abc", "c"),
    ("three names that turn", "cab-", "abc", "abc", ""),
    ("a shift of three", "-abc", "abc", "abc", "abc"),
    ("a shift whose first name holds a new text", "nacb", "ab", "abc", "bc"),
    ("an exchange beside a document renamed under a new text", "banc", "ab", "abc", ""),
    ("three names that end on a lost page", "bna-", "ab", "ab", ""),
    ("a document put over another's", "-ac-", "a", "ac", "c"),
    ("a document put over another's, its old name taken", "ca--", "ac", "ac", "c"),
    ("a page rewritten, its text over a page no file holds", "nac-", "", "c", "c"),
    ("a page rewritten, its old text kept", "nbca", "", "abc", "bc"),
    ("a document renamed under a new text", "ancb", "", "abc", "ac"),
    ("a document renamed under a copy", "aa-b", "", "ab", "a"),
    ("a document renamed", "-bca", "", "abc", "abc"),
    ("a copy", "abca", "", "abc", "abc"),
    ("a copy whose original was rewritten", "nbaa", "", "b", "b"),
    ("a document over a page that stands twice", "-abb", "a", "a", ""),
    ("a page deleted", "-bc-", "", "bc", "bc"),
    ("every page rewritten", "nnn-", "", "", ""),
]


@pytest.mark.parametrize("words, tree, change, first, second", WORDS, ids=[row[0].replace(" ", "-") for row in WORDS])
def test_the_model_reads_a_tree_as_the_contract_says_it(words, tree, change, first, second):
    # refs: AC-28, ADR-5.2
    held = tuple(tree)
    assert "".join(sorted(exchanged(held))) == change
    assert ["".join(sorted(settled(held, author))) for author in AUTHORS] == [first, second]


def test_the_model_reads_two_trees_of_one_kind_alike():
    # refs: ADR-5.2
    """Exchanging `main`'s documents, each with its name, exchanges them in every answer."""
    for tree, order in itertools.product(every_tree(False), itertools.permutations("abc")):
        to = dict(zip("abc", order))
        held = {HOME[to[each]]: to.get(tree[NAMES.index(home)], tree[NAMES.index(home)]) for each, home in HOME.items()}
        twin = (held["old"], held["other"], held["last"], to.get(tree[3], tree[3]))
        assert exchanged(twin) == {to[each] for each in exchanged(tree)}, (tree, twin)
        for author in AUTHORS:
            assert settled(twin, author) == {to[each] for each in settled(tree, author)}, (tree, twin, author)


def test_a_moved_document_is_left_out_only_where_the_rule_is_silent():
    # refs: ADR-5.2
    """The first author's number of a moved document is settled, save one that took the name of a document that did not
    move, and left at its own a text that is no moved document."""
    left_out = 0
    for tree in every_tree(False):
        held, away = dict(zip(NAMES, tree)), moved(tree)
        for each in set(away) - settled(tree, "first"):
            left_out += 1
            assert OWNER[away[each]] not in away, tree
            assert held[HOME[each]] != NOTHING and held[HOME[each]] not in away, tree
    assert left_out, "the premise: the rule is silent somewhere"


def test_the_kinds_stand_for_every_tree():
    # refs: ADR-5.2
    assert (len(one_of_each_kind(False)), len(every_tree(False))) == (130, 625)
    assert (len(one_of_each_kind(True)), len(every_tree(True))) == (160, 256)
    assert len({*one_of_each_kind(False), *one_of_each_kind(False, 1)}) > 200, "each author has trees of his own"
