"""Five trees where the rule on names (ADR-5.2) still answers wrongly, each beside the nearest tree that it answers right.
The trees need a slip as well as a rare shape: a landing that `check` refused, or a page changed three ways at once."""

from __future__ import annotations

import pytest

from support.exchanged import SECTIONED, Names, at, document, new_text, plan, relink, unnumbered
from support.world import write_lf

UNTITLED = {"old": "The cold store keeps its doors shut from dusk.\n", "other": "A night shift is two people.\n"}
ONE_TITLE = {name: f"# Notes\n\n{text}" for name, text in UNTITLED.items()}
KINDS = {"no-title": UNTITLED, "one-title": ONE_TITLE}


def limit(reason: str):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)


def exchanged(names: Names, first: str, second: str, edited: str, line: str) -> None:
    """`first` and `second` change names, and the page that then stands at `edited` takes one line more."""
    names.renamed([(first, "between"), (second, first), ("between", second)])
    names.append(edited, f"\n{line}\n")
    names.git("add", "-A")


@pytest.mark.parametrize("edited", [
    pytest.param(True, marks=limit("both texts have changed since the Ledger recorded them: the branch is refused, and "
                                   "main, where it lands all the same, is green with each number on the other document")),
    False], ids=["edited-again", "not-edited-again"])
@pytest.mark.parametrize("texts", KINDS.values(), ids=list(KINDS))
def test_an_exchange_undone_before_a_sync_with_no_line_leaves_main_refused(world, texts, edited):
    # refs: AC-28, ADR-5.2
    names = Names(world, texts=dict(texts))
    exchanged(names, "old", "other", "other", "A first line more.")
    names.service.relink("DEC-5", at("other"))
    names.service.relink("DEC-6", at("old"))
    names.commit("the exchange, with its lines")
    names.land("squash")
    assert names.errors("default") == [], "the premise"
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed([("old", "between"), ("other", "old"), ("between", "other")])
    if edited:
        names.append("other", "\nA second line more.\n")
    names.commit("the names back, with no line")
    assert names.errors("HEAD") != [], "the premise: the branch is refused"
    names.land("squash")
    assert names.errors("default") != [], names.ends(5, 6, tree="default")


@pytest.mark.parametrize("answered", [
    pytest.param(False, marks=limit("main is red for a page at the freed name, nobody answers, and the names change again: "
                                    "the page is taken for DEC-5's document, which is offered its adoption alone")),
    True], ids=["red-main-left", "red-main-answered"])
def test_names_changed_again_never_offer_a_second_number_alone(world, answered):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.renamed([("old", "fresh")])
    names.append("fresh")
    names.write("old", new_text("Arrivals"))
    names.commit("the document renamed and edited, and a page at its old name")
    if answered:
        names.renamed([("old", "page")])
        names.run(relink(5, "fresh"))
        names.run(plan("page"))
        names.commit("answered")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed([("fresh", "far"), ("page" if answered else "old", "fresh")])
    offered = [error["next"] for error in names.errors()]
    assert offered and unnumbered("far") not in offered, offered


@pytest.mark.parametrize("act", [
    pytest.param("moved-and-retitled", marks=limit("neither the text nor the title is the one that the number was given "
                                                   "under, and no commit holds the page: its adoption is offered alone")),
    "moved", "retitled", "committed-then-moved-and-retitled"])
def test_a_page_numbered_then_changed_before_its_first_commit_is_never_offered_a_second_number_alone(world, act):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.holds({"page": new_text("Arrivals")})
    names.run(plan("page"))
    if act.startswith("committed"):
        names.commit("the page, with its number")
    name = "page"
    if "moved" in act:
        name = "elsewhere"
        names.renamed([("page", name)])
    if "retitled" in act:
        names.retitle(name, "Departures")
    names.git("add", "-A")
    offered = [error["next"] for error in names.errors()]
    assert unnumbered(name) not in offered, offered


@pytest.mark.parametrize("line", [
    pytest.param(False, marks=limit("the move that landed has no line, and git follows it: it is no place of the record, so "
                                    "main does not answer as the branch does")),
    True], ids=["git-alone-follows", "with-its-line"])
@pytest.mark.parametrize("texts", KINDS.values(), ids=list(KINDS))
def test_an_exchange_after_a_landed_move_is_refused_on_main_as_on_its_branch(world, texts, line):
    # refs: AC-28, ADR-5.2
    names = Names(world, texts=dict(texts))
    names.renamed([("old", "third")])
    if line:
        names.service.relink("DEC-5", at("third"))
    names.commit("a move")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    exchanged(names, "third", "other", "third", "One line more.")
    names.commit("the exchange, with no line")
    branch = [(error["code"], error["location"]) for error in names.errors("HEAD")]
    assert len(branch) == 2, "the premise: the branch is refused for both"
    names.land("squash")
    assert [(error["code"], error["location"]) for error in names.errors("default")] == branch


def sectioned(number: int, title: str | None) -> str:
    body = f"{document(number)}\n## 1. Rules of {number}\n\nThey hold for {number}.\n\n## 2. Bounds of {number}\n\nNone for {number}.\n"
    return body if title else body.split("\n\n", 1)[1]


@pytest.mark.parametrize("title", [pytest.param(None, marks=limit(
    "a document with no title, turned, then exchanged and edited, each recorded by sync: the merge asks about a citation of "
    "a section that nobody edited")), "own"], ids=["no-title", "own-title"])
def test_a_branch_that_cited_before_two_recorded_changes_merges_main_with_nothing_to_confirm(world, title):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = Names(world, texts={name: sectioned(number, title) for number, name in ((5, "old"), (6, "other"), (7, "last"))},
                  registries=SECTIONED)
    names.git("checkout", "-q", "-b", "citing", "main")
    write_lf(names.repo / "docs/plan.md", "See DEC-5.1, DEC-6.2 and DEC-7.1.\n")
    names.commit("cites three sections")
    for renames, edited in (({"last": "other", "other": "old", "old": "last"}, None), ({"last": "other", "other": "last"}, 6)):
        names.git("checkout", "-q", "-B", "work", "main")
        held = {name: names.text(name) for name in renames}
        names.holds({to: held[name] for name, to in renames.items()})
        for number in (5, 6, 7):
            home = next(name for name in ("old", "other", "last") if f"Rules of {number}" in names.text(name))
            if names.ends(number)[f"DEC-{number}"][0] != at(home):
                names.service.relink(f"DEC-{number}", at(home))
            if number == edited:
                names.append(home)
        names.commit("the names changed, with their lines")
        names.land("squash")
        names.recorded()
        assert names.errors("default") == [], "the premise"
    names.git("checkout", "-q", "citing")
    names.git("merge", "-q", "--no-edit", "main")
    found = [error["message"][:120] for error in names.errors("HEAD")]
    assert found == [], found
