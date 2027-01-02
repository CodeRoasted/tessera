"""One function says whose document each file is, and nothing else answers (ADR-5.2, *A file name that an Entry has had is
never given to another Entry*): on every tree up to a stated size, beside the rule said apart from it (`support.placerule`).
Nothing is drawn, no process starts and no git is read. The trees of the model are put to the same function in
`test_entries_whose_model_states.py`."""

from __future__ import annotations

import itertools
import os
from collections import Counter
from collections.abc import Iterator

import pytest

from support import placecases as small
from support import placerule as rule
from support import whose
from support.placerule import COPY, FAILS, HAD, MAY, MERGE, NAME, NOT_READ, Doc, Tree

WHOLE = bool(os.environ.get("TESSERA_TESTS_EVERY_CASE"))
NIGHT = pytest.mark.skipif(not WHOLE,
                           reason="millions of trees: TESSERA_TESTS_EVERY_CASE=1 runs them, as the nightly run does")
SHARE = 1 if WHOLE else 7
"""By day, the two searches that judge several trees for each one take one tree in seven, always the same."""
FREE = "z"
"""A name that no Entry has had."""


def promised(tree: Tree, told: rule.Told) -> None:
    """What AC-draft-495df9-2 promises of each tree, read in the product's own answer."""
    homes = [home for home in told.places.values() if home]
    assert len(homes) == len(set(homes)), "a file is the place of two entries"
    for n, home in told.places.items():
        assert not any(home in entry.names for m, entry in tree.entries.items() if m != n), "a place at another's name"
    for name, held in tree.files.items():
        found = told.files.get(name)
        assert (held.title is None) == (found == (FAILS,)), "a file that a reader fails on passes, or is taken for another"
        by = {n for n, entry in tree.entries.items() if held.text in entry.texts or held.title and held.title in entry.titles}
        if found and found[0] == MAY:
            assert not by or found[1] <= by, "a line offers an Entry a document of another"
        if found is None and name not in homes and name not in tree.behind and held.text not in tree.blank:
            assert not any(told.places[n] is None for n in by if not tree.entries[n].retired), \
                "a second number is offered to a document whose Entry has no file"


def judged(trees: Iterator[Tree]) -> Counter:
    found = Counter()
    for tree in trees:
        told, expected = whose.told(tree), rule.whose(tree)
        assert told == expected, f"{tree}: {told}, expected {expected}"
        promised(tree, told)
        found["trees"] += 1
        found.update(one[0] for one in (*told.files.values(), *told.lines.values()))
    return found


def test_every_tree_of_two_entries_and_three_names_has_the_findings_of_the_rule():
    # refs: AC-draft-495df9-2, AC-draft-90a03e-1, AC-draft-90a03e-2
    found = judged(small.two_entries())
    assert found["trees"] == 236_352
    assert all(found[kind] for kind in (NAME, MAY, HAD, NOT_READ, COPY, FAILS)), found


def test_every_tree_with_a_blank_a_late_branch_a_retired_entry_or_gits_moves_has_the_findings_of_the_rule():
    # refs: AC-draft-495df9-2, AC-draft-90a03e-1, AC-draft-90a03e-2
    found = judged(small.beside_it())
    assert found["trees"] == 59_212
    assert found[MERGE], found


@NIGHT
@pytest.mark.parametrize("held_by_d, count", [(0, 621_265), (1, 840_625), (2, 1_089_573), (3, 1_089_573)],
                         ids=["a free name", "a name of the first", "a name of the second", "a name of the third"])
def test_every_tree_of_three_entries_and_four_names_has_the_findings_of_the_rule(held_by_d, count):
    # refs: AC-draft-495df9-2
    assert judged(small.three_entries(held_by_d))["trees"] == count


def test_an_old_copy_at_a_free_name_changes_the_answer_at_no_other_file():
    # refs: AC-draft-495df9-1, AC-draft-495df9-2
    seen = 0
    for tree in itertools.islice(small.two_entries(), 0, None, SHARE):
        if len(tree.files) < 2 or "d" in tree.files:
            continue
        before = whose.told(tree)
        for n in tree.entries:
            copy = Doc(f"old {n}", f"old {n}", f"old title {n}")
            after = whose.told(tree._replace(files={**tree.files, "d": copy}, changed=tree.changed | {"d"}))
            assert after.places == before.places, tree
            assert _asked(after) == _asked(before), tree
            seen += 1
    assert seen > 300_000 // SHARE


def _asked(told: rule.Told) -> dict:
    return {name: found for name, found in told.files.items() if name != "d" and found[0] != NOT_READ}


def test_each_printed_action_changes_the_answer_that_printed_it():
    # refs: AC-draft-495df9-2, AC-draft-90a03e-1, AC-draft-90a03e-2
    """A relink puts the Entry at the file it names; what makes a new document of a file leaves it nothing to answer."""
    done = Counter()
    for tree in itertools.islice(small.two_entries(), 0, None, SHARE):
        for name, found in whose.told(tree).files.items():
            for act, after, at, n in acts(tree, name, found):
                told = whose.told(after)
                if n:
                    assert told.places[n] == at and at not in told.files, (tree, name, act)
                elif act == "new":
                    assert at not in told.files, (tree, name, act)
                else:
                    assert told.files.get(at) != found, (tree, name, act)
                done[found[0], act] += 1
    assert set(done) == {(NAME, "rename"), (NAME, "retitle"), (MAY, "relink"), (MAY, "new"), (HAD, "rename"), (HAD, "exclude"),
                         (NOT_READ, "relink")}, done


def acts(tree: Tree, name: str, found: tuple) -> Iterator[tuple[str, Tree, str, int]]:
    """Each action of the line of `found`, at `name`: its word, the tree it leaves, the file then, and the Entry of a relink."""
    match found[0]:
        case rule.NAME:
            yield "rename", renamed(tree, name), FREE, 0
            yield "retitle", titled(tree, name), name, 0
        case rule.MAY:
            for n in found[1]:
                if any(line == name for m, line in tree.lines.items() if m != n):
                    continue  # two lines that name one file: the author keeps one of them
                moved = n in found[2]
                yield "relink", lined(renamed(tree, name) if moved else tree, n, FREE if moved else name), FREE if moved else name, n
            new = titled(tree, name) if found[3] else tree
            yield "new", renamed(new, name) if found[4] else new, FREE if found[4] else name, 0
        case rule.HAD:
            yield "rename", renamed(tree, name), FREE, 0
            yield "exclude", tree._replace(files={at: held for at, held in tree.files.items() if at != name}), name, 0
        case rule.NOT_READ if not found[2]:
            yield "relink", lined(tree, found[1], name), name, found[1]


def renamed(tree: Tree, name: str) -> Tree:
    return tree._replace(files={FREE if at == name else at: held for at, held in tree.files.items()}, changed=tree.changed | {name, FREE})


def titled(tree: Tree, name: str) -> Tree:
    return tree._replace(files={**tree.files, name: Doc("its own", "its own", "its own")}, changed=tree.changed | {name})


def lined(tree: Tree, n: int, name: str) -> Tree:
    return tree._replace(lines={**tree.lines, n: name})


def test_a_document_that_a_reader_fails_on_is_a_value_of_its_own_type():
    # refs: AC-draft-495df9-2
    """So nothing reads it as an absent file, nor as a document with no title."""
    names = whose.core()
    assert not isinstance(names.Unread("text"), names.Document)
    assert not hasattr(names.Unread("text"), "title")
    assert names.Unread("text") is not None and names.Unread("text") != names.Document("text", "", "")
