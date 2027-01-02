"""An exclusion changes no Entry (ADR-5.2, *A file that is an Entry's place stays so, excluded or not*; AC-draft-495df9-1): with its
file under `exclude`, an Entry has the answers that it has without it, whatever text that file holds, and no command fails."""

from __future__ import annotations

import re

import pytest

from support.exchanged import EXCHANGE, REGISTRIES, Names, at, document, new_text, own, relink
from support.filenames import NAME, UNREGISTERED, Author, choice, exclude, findings, lands_right, right

LISTED = REGISTRIES.replace('path = "docs/adr"\n', 'path = "docs/adr"\nexclude = ["aside/*.md"]\n', 1)
"""The list stands from the start, so that the words of the other files' exclusions are the same with one item more."""
ACTS = {"as main has it": {}, "edited": {"old": document(5) + "\nEdited.\n"}, "rewritten": {"old": new_text("Arrivals")},
        "a copy of another over it": {"old": document(6)}, "the other moved over it": {"old": document(6), "other": None},
        "exchanged": {"old": document(6), "other": document(5)}, "gone": {"old": None},
        "moved, with a page there": {"old": new_text("Arrivals"), "fresh": document(5) + "\nEdited.\n"}}


def answers(names: Names, tree: str) -> tuple:
    return findings(names, tree), names.ends(5, 6, tree=tree)


@pytest.mark.parametrize("when", ["landed", "in the same commit"])
@pytest.mark.parametrize("act", ACTS)
def test_with_its_file_excluded_an_entry_has_the_answers_that_it_has_without(world, act, when):
    # refs: AC-draft-495df9-1
    found = []
    for excluded in (False, True):
        names = Names(world, registries=LISTED, at_root=f"excluded-{excluded}")
        if excluded and when == "landed":
            names.on_main(lambda names=names: exclude(names, "old"))
        names.holds(ACTS[act])
        if excluded and when != "landed":
            exclude(names, "old")
        staged = answers(names, "staged")
        names.commit("the act")
        found.append((staged, answers(names, "HEAD")))
        names.land("squash")
        found[-1] += (answers(names, "default"),)
        names.git("checkout", "-q", "main")
        names.service.sync()
    without, beside = found
    assert _said(beside) == _said(without)


def _said(found: tuple) -> list:
    """The commits that the lines name are each repository's own."""
    return [({key: re.sub(r"\b[0-9a-f]{12}\b", "<commit12>", line) for key, line in lines.items()}, ends) for lines, ends in found]


def test_of_two_files_that_exchange_their_documents_an_excluded_one_is_refused_as_the_other(world):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-1
    names = Names(world, registries=LISTED)
    names.renamed(EXCHANGE)
    exclude(names, "old")
    assert findings(names) == {(NAME, at("old")): choice("old"), (NAME, at("other")): choice("other")}
    author = Author(names, {5: "other", 6: "old"}).until_green()
    right(names, author)
    lands_right(names, author)


@pytest.mark.parametrize("edited", [False, True], ids=["moved", "moved and edited"])
def test_the_page_at_the_old_name_is_excluded_in_the_commit_of_the_move(world, edited):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-1
    names = Names(world, registries=LISTED)
    names.renamed([("old", "fresh")])
    if edited:
        names.append("fresh")
    names.holds({"old": new_text("Moved")})
    names.run(relink(5, "fresh"))
    exclude(names, "old")
    assert (names.errors(), names.ends(5, 6)) == ([], own(_5="fresh", _6="other"))
    names.commit("moved, and a page that says where")
    names.lands("squash", own(_5="fresh", _6="other"))


def test_out_of_the_list_again_the_page_at_the_old_name_is_asked_about(world):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-1
    """The nearest case where the exclusion is what keeps the file silent."""
    names = Names(world, registries=LISTED)
    names.renamed([("old", "fresh")])
    names.holds({"old": new_text("Moved")})
    names.run(relink(5, "fresh"))
    assert [*findings(names)] == [(UNREGISTERED, at("old"))]
