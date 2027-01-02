"""The document of one Entry at a name that another has had (ADR-5.2; AC-draft-90a03e-1): refused with one line that holds both
readings, answered as it is, and landed by any merge with each number on its own document."""

from __future__ import annotations

import pytest

from support.exchanged import EXCHANGE, REGISTRIES, SHIFT, SUBJECTS, TURN, Names, at, document, new_text, relink
from support.filenames import (NAME, UNBOUND, UNREGISTERED, Author, at_anothers, choice, findings, in_turn, landed, lands_right,
                               messages, of_files, right)

ACTS = {"shift": (SHIFT, {5: "other", 6: "third"}), "exchange": (EXCHANGE, {5: "other", 6: "old"}),
        "turn": (TURN, {5: "other", 6: "last", 7: "old"})}
HOWS = ("fast-forward", "rebase", "merge", "squash")


def acted(world, act: str, edited: tuple[int, ...] = (), **options) -> tuple[Names, dict[int, str]]:
    pairs, truth = ACTS[act]
    names = Names(world, numbers=(5, 6, 7), **options)
    names.renamed(pairs)
    for number in edited:
        names.append(truth[number])
    names.git("add", "-A")
    return names, {7: "last"} | truth


def test_a_document_at_the_name_of_another_gets_the_choice_and_the_other_its_relink(world):
    # refs: AC-draft-90a03e-1
    names, _ = acted(world, "shift", edited=(6,))
    found = findings(names)
    assert found[NAME, at("other")] == choice("other")
    assert found[UNREGISTERED, at("third")].startswith(f"if it is DEC-6: {relink(6, 'third')}; ") or \
        found[UNREGISTERED, at("third")] == relink(6, "third")
    assert messages(names)[at("other")] == at_anothers("other", 6, 5)
    [error] = [error for error in names.errors() if error["code"] == NAME]
    assert (error["expected"], error["found"]) == ("the document of DEC-6, or no file", "the document of DEC-5")


@pytest.mark.parametrize("where", ["third", None], ids=["stands elsewhere", "stands nowhere"])
@pytest.mark.parametrize("copy", [None, 5, 6], ids=["no copy", "an old copy of the one", "an old copy of the other"])
def test_the_line_is_the_same_whatever_else_stands(world, where, copy):
    # refs: AC-draft-90a03e-1, AC-draft-495df9-1
    names = Names(world)
    landed(names, lambda: [names.retitle("old", "Cold room"), names.retitle("other", "Night watch"), names.git("add", "-A")])
    names.holds({"other": names.text("old"), "old": None, **({where: names.text("other") + "\nEdited.\n"} if where else {}),
                 **({"copy": document(copy)} if copy else {})})
    assert findings(names)[NAME, at("other")] == choice("other")
    assert messages(names)[at("other")] == at_anothers("other", 6, 5)


@pytest.mark.parametrize("how", HOWS)
@pytest.mark.parametrize("act, edited", [("shift", ()), ("shift", (5,)), ("exchange", ()), ("exchange", (5,)), ("exchange", (5, 6)),
                                         ("turn", ()), ("turn", (6,))], ids=lambda value: str(value))
def test_answered_as_it_is_each_number_lands_on_its_own_document(world, act, edited, how):
    # refs: AC-draft-90a03e-1, AC-28
    names, truth = acted(world, act, edited)
    assert findings(names), "the premise: a name changed hands"
    author = Author(names, truth).until_green()
    right(names, author)
    lands_right(names, author, how)


@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_through_a_remote_and_in_a_tree_that_drafts_the_answers_are_the_same(world, act):
    # refs: AC-draft-90a03e-1
    local, _ = acted(world, act)
    remote, truth = acted(world, act, remote=True, at_root="remote")
    drafting, _ = acted(world, act, drafting=True, at_root="drafting")
    expected = of_files(findings(local))
    assert of_files(findings(local, changed=True)) == expected
    assert of_files(findings(remote)) == expected
    assert of_files(findings(drafting)) == expected
    author = Author(remote, truth).until_green()
    lands_right(remote, author, "merge")


def put_over(world) -> Names:
    names = Names(world)
    names.git("mv", "-f", at("old"), at("other"))
    names.git("add", "-A")
    return names


def test_a_text_written_over_another_entrys_file_is_that_entrys_once_it_has_a_title_of_its_own(world):
    # refs: AC-draft-90a03e-1
    names = put_over(world)
    assert findings(names)[NAME, at("other")] == choice("other")
    names.retitle("other", "Written here")
    names.git("add", "-A")
    assert names.ends(6)["DEC-6"] == (at("other"), "Written here")
    assert [*findings(names)] == [(UNBOUND, at("old"))], "DEC-5's file is gone"


@pytest.mark.parametrize("how", ["merge", "squash"])
def test_put_over_and_landed_the_other_document_is_restored_from_the_history(world, how):
    # refs: AC-draft-90a03e-1, AC-683
    names = put_over(world)
    last = names.git("rev-parse", "main")
    names.commit("one document put over another")
    names.land(how)
    rows = names.row(5), names.row(6)
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert (names.row(5), names.row(6)) == rows
    names.git("checkout", "-q", "-B", "work", "main")
    assert findings(names, "default")[NAME, at("other")] == choice("other")
    names.renamed([("other", "third")])
    line = findings(names)[UNBOUND, at("other")]
    commit = names.git("rev-list", "-1", "--first-parent", "main^", "--", at("other")) or last
    assert line.startswith(f"to restore it: put {at('other')} back as "), line
    named = line.split(" back as ")[1][:12]
    assert names.git("show", f"{named}:{at('other')}") == document(6).strip(), (named, commit)
    author = Author(names, {5: "third", 6: None}).until_green()
    right(names, author)
    lands_right(names, author)


@pytest.mark.parametrize("act, edited", [("shift", False), ("exchange", False), ("exchange", True)])
def test_landed_with_no_check_main_gives_what_the_branch_would_have_got(world, act, edited):
    # refs: AC-draft-90a03e-1, AC-683
    names, truth = acted(world, act, edited=(5,) if edited else ())
    branch = of_files(findings(names))
    names.commit("with no check")
    names.land("squash")
    assert of_files(findings(names, "default")) == branch
    rows = [names.row(n) for n in (5, 6, 7)]
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert [names.row(n) for n in (5, 6, 7)] == rows
    names.commit("what sync wrote")
    names.git("checkout", "-q", "-B", "work", "main")
    author = Author(names, truth).until_green()
    right(names, author)
    lands_right(names, author)


# -- links ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("act", ["shift", "exchange", "turn"])
def test_each_link_leads_to_its_document_or_is_named_as_dead(world, act):
    # refs: AC-draft-90a03e-1
    """`docs/links.md` links each document by its path, and keeps every path."""
    homes = {"old": 5, "other": 6, "last": 7}
    names, truth = acted(world, act, extra={
        "docs/links.md": "# Links\n\n" + "".join(f"See [{name}](adr/{name}.md).\n\n" for name in homes)})
    author = Author(names, truth)
    for _ in range(12):
        ours = [error for error in names.errors() if not error["location"].startswith("docs/links.md")]
        if not ours:
            break
        author.answer(min(ours, key=in_turn))
        names.git("add", "-A")
    dead = {error["location"].split(":")[1] for error in names.errors()}
    for line, (name, number) in zip(("3", "5", "7"), homes.items()):
        path = names.repo / at(name)
        if path.exists():
            assert names.text(name).startswith(f"# {SUBJECTS[number]}"), f"{name} leads to another document"
            assert line not in dead
        else:
            assert line in dead, f"the dead link to {name} is not named"


# -- a template of numbers alone -----------------------------------------------------------------------------------------

NUMBERED = REGISTRIES + 'file_name = "{n}.md"\ncandidates = "named"\n'


def numbered(world, pairs: list[tuple[str, str]], count: int = 2) -> Names:
    names = Names(world, texts={str(n): document(n) for n in range(5, 5 + count)}, registries=NUMBERED)
    names.renamed(pairs)
    return names


@pytest.mark.parametrize("edited", [False, True], ids=["as it was", "edited"])
def test_two_numbered_files_exchange_back_in_three_moves(world, edited):
    # refs: AC-draft-90a03e-1
    names = numbered(world, [("5", "between"), ("6", "5"), ("between", "6")])
    assert findings(names)[NAME, at("6")] == choice("6")
    names.renamed([("5", "aside")])
    if edited:
        names.append("aside")
        names.git("add", "-A")
    assert findings(names)[NAME, at("6")] == choice("6", at("5"))
    names.renamed([("6", "5")])
    assert findings(names) == {(NAME, at("aside")): f"rename {at('aside')} to {at('6')}"}
    names.renamed([("aside", "6")])
    if edited and names.errors():
        names.run(relink(6, "6"))
    assert names.errors() == []
    assert names.ends(5, 6) == {f"DEC-{n}": (at(str(n)), SUBJECTS[n]) for n in (5, 6)}


def test_three_numbered_files_turn_back_in_four_moves(world):
    # refs: AC-draft-90a03e-1
    names = numbered(world, [("5", "between"), ("7", "5"), ("6", "7"), ("between", "6")], count=3)
    author = Author(names, {5: "6", 6: "7", 7: "5"})
    names.renamed([("5", "aside")])
    author.truth[7] = "aside"
    author.until_green(steps=4)
    assert len(author.ran) == 3, author.ran
    assert names.ends(5, 6, 7) == {f"DEC-{n}": (at(str(n)), SUBJECTS[n]) for n in (5, 6, 7)}


def test_a_file_renamed_to_a_number_that_no_entry_has_is_renamed_back(world):
    # refs: AC-draft-90a03e-1
    names = numbered(world, [("5", "9")])
    assert findings(names) == {(NAME, at("9")): f"rename {at('9')} to {at('5')}"}


# -- a copy, and titles alone --------------------------------------------------------------------------------------------

def told(names: Names, number: int, was: str, now: str, whose: int) -> None:
    line = (f'tessr: notice[title]: DEC-{number} was "{was}" on main and is "{now}" here, the title of DEC-{whose}; if this is '
            "another document, it needs a number of its own")
    assert line in names.told("title"), names.told("title")
    [item] = [item for item in names.answer()["retitled"] if item["id"] == f"DEC-{number}"]
    assert (item["on"], item["of"]) == ("main", f"DEC-{whose}")


@pytest.mark.parametrize("retired", [False, True], ids=["of an active entry", "of a retired entry"])
def test_a_copy_over_another_entrys_file_is_told_and_never_refused(world, retired):
    # refs: AC-draft-90a03e-1, AC-649
    names = Names(world)
    if retired:
        names.retired_on_main(5, recorded=True)
    names.holds({"other": document(5)})
    assert names.errors() == []
    told(names, 6, SUBJECTS[6], SUBJECTS[5], 5)


def test_two_titles_exchanged_alone_are_told(world):
    # refs: AC-draft-90a03e-1, AC-649
    names = Names(world)
    names.retitle("old", SUBJECTS[6])
    names.retitle("other", SUBJECTS[5])
    names.git("add", "-A")
    assert names.errors() == []
    told(names, 5, SUBJECTS[5], SUBJECTS[6], 6)
    told(names, 6, SUBJECTS[6], SUBJECTS[5], 5)


def test_a_number_given_in_another_clone_changes_no_finding(world):
    # refs: AC-draft-90a03e-1, AC-draft-90a03e-2
    """Its row is in the Ledger that this clone fetched, and its text in no commit here."""
    names = Names(world, remote=True)
    names.renamed(EXCHANGE)
    before = findings(names)
    other = names.colleague("colleague")
    other.holds({"far": new_text("Far away")})
    other.service.adopt([at("far")], False)
    names.fetch()
    assert "far.md" in names.row(7) and "far.md" in names.git("show", "refs/tessera/fetched/origin/adr:entries")
    assert findings(names) == before
    assert names.refusal(lambda: names.service.relink("DEC-5", at("other")))["code"] != "E-GIT"
