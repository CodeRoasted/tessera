"""An Entry is judged at its own place, and no other file answers for it (ADR-5.2): the line before the files, an old copy that
closes no question, a newest version that a reader fails on, and one file for one number."""

from __future__ import annotations

import pytest

from support.exchanged import MOVES, Names, at, document, line_of, new_text, own, relink
from support.filenames import (A_NEW_NAME, LINE, RENAME, UNBOUND, UNREGISTERED, Author, asked, findings, landed, lands_right, messages,
                               name_line, question, right, title)

PAGE = new_text("Arrivals")


def moved(names: Names) -> None:
    """DEC-5's document renamed `fresh.md` and edited, with its line."""
    names.renamed([("old", "fresh")])
    names.append("fresh")
    names.git("add", "-A")
    names.run(relink(5, "fresh"))


@pytest.mark.parametrize("retitled", [False, True], ids=["title kept", "retitled"])
@pytest.mark.parametrize("when", ["in the same commit", "landed", "recorded"])
def test_a_line_holds_whatever_is_written_later_at_the_name_that_the_entry_left(world, when, retitled):
    # refs: AC-draft-495df9-1, AC-675
    names = Names(world)

    def act() -> None:
        moved(names)
        if retitled:
            names.retitle("fresh", "Warm store")
    if when == "in the same commit":
        act()
    else:
        landed(names, act, recorded=when == "recorded")
    names.holds({"old": PAGE})
    found = findings(names)
    if retitled and when == "in the same commit":  # DEC-5 is not settled: the second row of the table, or the criterion's line
        assert [*found] == [(UNREGISTERED, at("old"))]
        assert RENAME in found[UNREGISTERED, at("old")]
    else:
        assert found == {(UNREGISTERED, at("old")): name_line("old")}
        assert messages(names)[at("old")].endswith("; DEC-5 has had this name")
    assert names.ends(5)["DEC-5"][0] == at("fresh")
    assert names.refusal(lambda: names.service.adopt([at("fresh")], False))["code"].startswith("E-ADOPT")
    assert names.ends(5)["DEC-5"][0] == at("fresh"), "no second number"


def test_with_its_landed_line_deleted_by_hand_the_entry_stays_at_its_document(world):
    # refs: AC-draft-495df9-1
    names = Names(world)
    landed(names, lambda: moved(names))
    names.holds({"old": PAGE})
    names.untyped(5)
    assert findings(names) == {(UNREGISTERED, at("old")): name_line("old")}
    assert names.ends(5)["DEC-5"][0] == at("fresh")


@pytest.mark.parametrize("copy", ["old", "copy"])
def test_an_old_copy_closes_no_question(world, copy):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-2
    """DEC-5's newest title is "Cold room"; its first version is put back at its place, or beside a new page there."""
    names = Names(world)
    landed(names, lambda: [names.retitle("old", "Cold room"), names.append("old"), names.git("add", "-A")])
    names.renamed([("old", "fresh")])
    names.append("fresh")
    names.holds({copy: document(5), **({} if copy == "old" else {"old": PAGE})})
    found = findings(names)
    assert found[UNREGISTERED, at("fresh")] == question(5, "fresh", title("fresh"))
    assert messages(names)[at("fresh")] == asked(5, "old", "Cold room")
    assert relink(5, "copy") in found.get((UNREGISTERED, at("copy")), relink(5, "copy"))
    author = Author(names, {5: "fresh", 6: "other"}).until_green()
    right(names, author)
    lands_right(names, author)


def test_a_copy_of_an_old_version_changes_no_finding_of_another_file(world):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-1
    names = Names(world, numbers=(5, 6, 7))
    landed(names, lambda: [names.retitle("old", "Cold room"), names.git("add", "-A")])
    names.renamed([("other", "third"), ("old", "other")])
    before = {key: line for key, line in findings(names).items()}
    assert before, "the premise: a name changed hands"
    names.holds({"copy": document(5)})
    after = findings(names)
    assert {key: line for key, line in after.items() if key[1] != at("copy")} == before


# -- one file, one number ------------------------------------------------------------------------------------------------

ONE = "# One text\n\nTwo pages began with it.\n"


def alike(world) -> Names:
    names = Names(world, texts={"old": ONE, "other": ONE})
    names.renamed([("old", "fresh")])
    names.git("rm", "-q", at("other"))
    return names


def test_one_file_with_the_text_of_two_entries_is_the_place_of_neither(world):
    # refs: AC-draft-495df9-1
    names = alike(world)
    found = findings(names)
    assert {key for key in found if key[0] == UNBOUND} == {(UNBOUND, at("old")), (UNBOUND, at("other"))}
    assert all(names.ends(n)[f"DEC-{n}"][0].startswith("E-") for n in (5, 6))
    offered = found[UNREGISTERED, at("fresh")]
    assert relink(5, "fresh") in offered and relink(6, "fresh") in offered
    rows = names.row(5), names.row(6)
    names.commit("both gone")
    names.land("squash")
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert (names.row(5), names.row(6)) == rows, "sync recorded a move that nothing proves"


def test_with_the_line_of_one_the_other_alone_is_unbound(world):
    # refs: AC-draft-495df9-1
    names = alike(world)
    names.run(relink(6, "fresh"))
    assert [*findings(names)] == [(UNBOUND, at("old"))]
    assert names.ends(6)["DEC-6"][0] == at("fresh")


def test_two_lines_that_name_one_file_bind_neither(world):
    # refs: AC-draft-495df9-1, AC-28
    names = alike(world)
    names.typed((5, "fresh"), (6, "fresh"))
    found = findings(names)
    kept = f"keep the line of the entry whose document {at('fresh')} is, and delete the other"
    assert {line for (code, _), line in found.items() if code == LINE} == {kept}
    assert sum(code == LINE for code, _ in found) == 2
    assert all(names.ends(n)[f"DEC-{n}"][0].startswith("E-") for n in (5, 6))
    names.untyped(6)
    assert [*findings(names)] == [(UNBOUND, at("other"))]


# -- a line, and a name or a document of another -------------------------------------------------------------------------

def test_a_line_to_a_name_that_landed_for_another_is_asked_about_and_never_just_deleted(world):
    # refs: AC-draft-495df9-1
    names = Names(world)
    names.renamed([("old", "fresh")])
    names.append("fresh")
    names.retitle("fresh", "Warm store")
    names.holds({"old": PAGE})
    names.run(relink(5, "fresh"))
    names.commit("moved, with its line")
    names.git("branch", "-q", "side")
    names.on_main(lambda: names.renamed([("other", "fresh")]))
    names.git("checkout", "-q", "-B", "work", "side")
    mine = names.text("fresh")
    names.world.git(names.repo, "merge", "-q", "--no-commit", "--no-ff", "main", check=False)
    names.holds({"fresh": mine})
    if (names.repo / at("other")).exists():
        names.git("rm", "-q", "-f", at("other"))
    names.commit("merged, its own file kept")
    found = findings(names, "HEAD")
    place = f"{MOVES}:{names.moves().index(line_of(5, 'fresh')) + 1}:1"
    assert found[LINE, place] == (f"if {at('fresh')} is DEC-5's document: rename it to {A_NEW_NAME}, then: tessr relink DEC-5 "
                                  f"{A_NEW_NAME}; if it is not: delete the line")
    names.renamed([("fresh", "warm")])
    names.untyped(5)
    names.run(relink(5, "warm"))
    assert names.ends(5)["DEC-5"][0] == at("warm")
    [left] = [error for error in names.errors() if error["location"] != at("old")]
    assert left["code"] == UNBOUND and "DEC-6" in left["message"], left


def test_a_line_binds_no_document_of_another(world):
    # refs: AC-draft-495df9-1, AC-28
    names = Names(world)
    moved(names)
    names.holds({"fresh": document(6), "other": None})
    assert names.ends(5)["DEC-5"][0].startswith("E-")
    fresh = Names(world, at_root="fresh")
    fresh.holds({"fresh": document(6) + "\nEdited.\n", "other": None, "old": None})
    refusal = fresh.refusal(lambda: fresh.service.relink("DEC-5", at("fresh")))
    assert refusal["code"] == "E-RELINK-TARGET"
    assert fresh.moves() == []


def test_the_same_name_given_back_to_its_own_entry_is_no_finding(world):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-1
    names = Names(world)
    landed(names, lambda: moved(names), recorded=True)
    names.renamed([("fresh", "old")])
    assert (names.errors(), names.ends(5, 6)) == ([], own(_5="old", _6="other"))


def test_a_document_rewritten_at_a_new_name_is_relinked_once_the_page_at_its_old_one_is_out_of_the_folder(world):
    # refs: AC-28
    """Nothing but the author knows that `new.md` is DEC-5's: no title and no text of it is recorded."""
    names = Names(world)
    names.holds({"old": PAGE, "new": new_text("Warm store")})
    names.commit("a page at old.md, the document at new.md")
    refusal = names.refusal(lambda: names.service.relink("DEC-5", at("new")))
    assert (refusal["code"], refusal["next"]) == (
        "E-RELINK-STATE", f"if {at('old')} is not DEC-5's document: take it out of docs/adr, then: {relink(5, 'new')}")
    assert names.moves() == []
    names.git("mv", at("old"), "docs/arrivals.md")
    names.run(relink(5, "new"))
    assert names.ends(5)["DEC-5"][0] == at("new")
    names.git("mv", "docs/arrivals.md", at("arrivals"))
    assert names.ends(5)["DEC-5"][0] == at("new")
    assert {key for key in findings(names)} == {(UNREGISTERED, at("arrivals"))}
    names.run(f"tessr adopt {at('arrivals')}")
    assert names.errors() == []


@pytest.mark.parametrize("fresh", [True, False], ids=["the document at its line", "no document"])
def test_a_page_at_the_old_name_of_an_unrecorded_line_is_judged_by_whether_the_document_stands(world, fresh):
    # refs: AC-675, AC-draft-90a03e-1
    """With its document at `fresh.md` DEC-5 stays there, and the page needs a name; with no such file it is asked for."""
    names = Names(world)
    landed(names, lambda: moved(names))
    names.holds({"old": PAGE, **({} if fresh else {"fresh": None})})
    found = findings(names)
    if fresh:
        assert found == {(UNREGISTERED, at("old")): name_line("old")}
        assert names.ends(5)["DEC-5"][0] == at("fresh")
    else:
        assert relink(5, "old") in found[UNREGISTERED, at("old")]
        assert names.refusal(lambda: names.service.adopt([at("old")], False))["code"] == "E-ADOPT-KNOWN"
