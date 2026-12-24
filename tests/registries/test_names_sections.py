"""The sections of a document that changed names (AC-28, ADR-6.2): a Citation of a section follows the document its
Entry numbers, through the step where the names changed hands. Read in `HEAD` and in `main`, where the history is."""

from __future__ import annotations

import pytest

from support.exchanged import (ACTS, ENDS, SECTIONED, SUBJECTS, Names, at, new_text, relinks, sectioned)

CITING = "See DEC-5.1 and DEC-6.1.\n"
CITED = {"docs/plan.md": CITING}
OF = {"old": 5, "other": 6, "last": 7}


def cited(world, act: str = "shift", where: str = "main") -> Names:
    texts = {name: sectioned(number) for name, number in OF.items() if act == "turn" or number < 7}
    names = Names(world, texts=texts, registries=SECTIONED, extra=CITED if where == "main" else {})
    if where == "branch":
        names.write("docs/plan.md", CITING)
        names.commit("a line that cites two sections")
    assert names.errors("HEAD") == [], "the premise: both sections are cited"
    return names


def changed(names: Names, act: str) -> None:
    names.renamed(ACTS[act])
    for line in relinks(act):
        names.run(line)


@pytest.mark.parametrize("act, where, how", [
    *((act, "main", how) for act in ("shift", "exchange") for how in ("fast-forward", "merge", "squash")),
    ("turn", "main", "squash"), ("shift", "branch", "merge"), ("exchange", "branch", "fast-forward")])
def test_a_cited_section_follows_its_document_through_a_change_of_names(world, act, where, how):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = cited(world, act, where)
    changed(names, act)
    names.commit("the change of names")
    assert names.errors("HEAD") == []
    assert not [line for line in names.moves() if "confirm" in line]
    names.lands(how, ENDS[act])
    names.on_main(lambda: names.append("docs/plan.md", "\nA later line.\n"))
    assert names.errors("default") == [], "the history read from a later commit"


def test_edited_in_the_same_squash_each_section_asks_for_its_confirmation(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = cited(world, "exchange")
    changed(names, "exchange")
    names.commit("the exchange")
    for name in ("old", "other"):
        names.append(name)
    names.commit("both edited")
    names.land("squash")
    found = names.errors("default")
    assert [error["code"] for error in found] == ["E-CITE-IDENTITY"] * 2, found
    assert {entry for entry in ("DEC-5.1", "DEC-6.1") if any(entry in error["message"] for error in found)} == \
        {"DEC-5.1", "DEC-6.1"}
    names.git("checkout", "-q", "-B", "work")
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1", "DEC-6.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("both confirmed")
    names.lands("squash", ENDS["exchange"])


def test_the_section_of_a_page_that_no_file_holds_is_never_followed_to_the_text_put_there(world):
    # refs: AC-28, ADR-6.2
    """`old.md`'s text put over `other.md`, whose own is lost: DEC-6 names the other page, and its section says so."""
    names = cited(world)
    names.holds({"other": sectioned(5), "old": new_text("Arrivals") + "\n## 1. Rules of the arrivals\n\nNone yet.\n"})
    names.commit("the act")
    found = names.errors("HEAD")
    assert {error["code"] for error in found} == {"E-CITE-IDENTITY"}, found
    assert any("DEC-6.1" in error["message"] for error in found), found
    assert names.ends(6, tree="HEAD") == {"DEC-6": (at("other"), SUBJECTS[5])}
