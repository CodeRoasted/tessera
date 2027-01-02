"""Names that an earlier build let change hands stand as the Ledger records them, and each Citation from before keeps its
meaning or is questioned (ADR-5.2, ADR-6.2; AC-draft-90a03e-3). Each history is read by this build."""

from __future__ import annotations

import re

import pytest

from support.earlierexchange import SWAPPED, cited, exchange, later, recorded
from support.exchanged import SUBJECTS, Names, at, new_text, own
from support.filenames import NAME, UNREGISTERED, Author, choice, findings, name_line, right


def identities(names: Names, tree: str) -> dict[str, set[str]]:
    """The ids that each line of `docs/plan.md` is asked about."""
    found: dict[str, set[str]] = {}
    for error in names.errors(tree):
        if error["code"] == "E-CITE-IDENTITY":
            line = error["location"].split(":")[1]
            found.setdefault(line, set()).add(re.search(r"DEC-\d\.1", error["message"])[0])
    return found


def test_an_exchange_recorded_by_a_sync_stands_and_no_citation_is_a_finding(world):
    # refs: AC-draft-90a03e-3, AC-28, ADR-6.2
    names = cited(world)
    exchange(names, lines=True)
    recorded(names)
    later(names)
    assert (names.errors("default"), names.ends(5, 6, tree="default")) == ([], SWAPPED)
    exchange(names, lines=True)
    recorded(names)
    later(names)
    assert (names.errors("default"), names.ends(5, 6, tree="default")) == ([], own(_5="old", _6="other"))


def test_each_entry_of_a_recorded_exchange_leaves_its_name_and_comes_back_and_a_page_at_either_is_refused(world):
    # refs: AC-draft-90a03e-3
    """`other.md` is a name of DEC-5 and no more of DEC-6."""
    names = cited(world)
    exchange(names, lines=True)
    recorded(names)
    later(names)
    names.renamed([("other", "third")])
    assert names.errors() == []
    names.holds({"other": new_text("Arrivals")})
    assert findings(names) == {(UNREGISTERED, at("other")): name_line("other")}
    assert names.errors()[0]["message"].endswith("; DEC-5 has had this name")
    names.holds({"other": None})
    names.commit("DEC-5 leaves its name")
    names.renamed([("third", "other")])
    assert (names.errors(), names.ends(5, 6)) == ([], SWAPPED)


@pytest.mark.parametrize("synced", [False, True], ids=["before sync", "after sync"])
def test_an_exchange_landed_under_new_titles_asks_of_the_citations_from_before_alone(world, synced):
    # refs: AC-draft-90a03e-3, AC-57, ADR-6.2
    names = cited(world)
    exchange(names, lines=False, titles=True)
    later(names)
    found = identities(names, "default")
    assert found == {"1": {"DEC-5.1", "DEC-6.1"}}, found
    assert {error["code"] for error in names.errors("default")} == {"E-CITE-IDENTITY"}
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1", "DEC-6.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("confirmed")
    names.land("squash")
    if synced:
        names.recorded()
    assert names.errors("default") == []


@pytest.mark.parametrize("lines", [True, False], ids=["with its lines", "with no line"])
def test_an_exchange_landed_and_not_recorded_is_refused_as_a_branch_and_sync_records_neither(world, lines):
    # refs: AC-draft-90a03e-3, AC-draft-90a03e-1
    names = cited(world)
    exchange(names, lines=lines)
    later(names)
    found = {key: line for key, line in findings(names, "default").items() if key[0] == NAME}
    assert found == {(NAME, at("old")): choice("old"), (NAME, at("other")): choice("other")}
    rows = names.row(5), names.row(6)
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert (names.row(5), names.row(6)) == rows
    names.git("checkout", "-q", "-B", "work", "main")
    author = Author(names, {5: "other", 6: "old"}).until_green(but=later_citation)
    right(names, author)
    names.commit("answered")
    names.land("squash")
    assert not [error for error in names.errors("default") if not later_citation(error)], "a Citation has changed its section"
    assert [title for _, title in names.ends(5, 6, tree="default").values()] == [SUBJECTS[5], SUBJECTS[6]]


def later_citation(error: dict) -> bool:
    """A Citation written while the refused exchange stood on `main`: nothing says which section its author read."""
    return error["code"] == "E-CITE-IDENTITY" and error["location"].startswith("docs/plan.md:3:")
