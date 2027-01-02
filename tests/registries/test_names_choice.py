"""No Entry is offered the document of another (ADR-5.2): where names changed hands and one file was retitled, where a retired
page was adopted again, and where a new page passed through two names that others had left."""

from __future__ import annotations

import pytest

from support.exchanged import (ACTS, SUBJECTS, Names, at, exchanged, files, new_text, own, plan, relink, unnumbered)

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"


# -- each number is right where it stands ----------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["old", "other", "last"])
def test_one_new_title_of_the_three_of_a_turn_is_no_answer(world, name):
    # refs: AC-28
    names = exchanged(world, "turn")
    names.retitle(name)
    names.git("add", "-A")
    assert names.errors() != []
    assert names.wrong_offers() == []


# -- edited in the same change ---------------------------------------------------------------------------------------

EDITED = [(act, edited) for act in ACTS for edited in ([[name] for name in files(act)] + [files(act)])
          if (act, edited) != ("shift", ["third"])]
"""In the shift, `third.md` edited and retitled is nobody's by the record: the question is asked there, of each Entry with no file."""


def edits(names: Names, edited: list[str], retitled: bool = False) -> None:
    for name in edited:
        names.append(name)
        if retitled:
            names.retitle(name)
    names.git("add", "-A")


@pytest.mark.parametrize("act, edited", EDITED, ids=lambda value: value if isinstance(value, str) else "-".join(value))
def test_a_document_edited_and_retitled_is_offered_to_no_other_entry(world, act, edited):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, act)
    edits(names, edited, retitled=True)
    assert names.wrong_offers() == []
    names.commit()
    assert names.wrong_offers("HEAD") == []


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
