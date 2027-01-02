"""Two files that can be one Entry's document are asked about once (ADR-5.2, AC-draft-90a03e-2): the trees that ask, each
answer run to its end, and what asks nothing. An adoption answers nothing."""

from __future__ import annotations

import json

import pytest

from support.asked import question as unnumbered
from support.exchanged import (ADOPTING, REGISTRIES, SUBJECTS, UNTITLED, Names, at, document, hooked, item_of, new_text, own,
                               relink)
from support.filenames import (A_NEW_NAME, RENAME, TITLE_AND_NAME, UNREGISTERED, Author, asked, findings, landed, lands_right,
                               messages, name_line, question, right, title)

PAGE = new_text("Arrivals")


def rewritten(world, text: str, **options) -> Names:
    """`old.md` rewritten under a new title, and `text` at `third.md`."""
    names = Names(world, **options)
    names.holds({"old": new_text("Warm store"), "third": text})
    return names


def went_back(world, recorded: bool, kept: str, **options) -> Names:
    """DEC-5's document renamed `fresh.md` with its line and landed, then back at `old.md`, edited, a new page at `fresh.md`."""
    names = Names(world, **options)

    def act() -> None:
        names.renamed([("old", "fresh")])
        names.append("fresh", "\nA line of the move.\n")
        names.git("add", "-A")
        names.run(relink(5, "fresh"))
    landed(names, act, recorded)
    names.renamed([("fresh", "old")])
    names.append("old")
    if kept == "retitled":
        names.retitle("old", "Warm store")
    names.holds({"fresh": PAGE})
    return names


TREES = {
    "rewritten, its text beside it": (lambda world, **o: rewritten(world, document(5), **o), "third", "old",
                                      question(5, "third", title("third"))),
    "rewritten, its title beside it": (lambda world, **o: rewritten(world, f"# {SUBJECTS[5]}\n\nAnother text.\n", **o), "third",
                                       "old", question(5, "third", title("third"))),
    "moved and edited, a page at its name": (
        lambda world, **o: moved_with_no_line(world, **o), "fresh", "old", question(5, "fresh", title("fresh"))),
    "gone back, its line in the tree": (
        lambda world, **o: went_back(world, False, "kept", **o), "old", "fresh", question(5, "old", TITLE_AND_NAME)),
    "gone back, its line recorded": (
        lambda world, **o: went_back(world, True, "kept", **o), "old", "fresh", question(5, "old", TITLE_AND_NAME)),
    "gone back and retitled": (
        lambda world, **o: went_back(world, True, "retitled", **o), "old", "fresh", question(5, "old", RENAME, first="renamed"))}


def moved_with_no_line(world, **options) -> Names:
    names = Names(world, **options)
    names.renamed([("old", "fresh")])
    names.append("fresh")
    names.holds({"old": PAGE})
    return names


@pytest.mark.parametrize("tree", TREES)
def test_the_question_stands_alone_and_says_what_the_entry_was(world, tree):
    # refs: AC-draft-90a03e-2, AC-649, AC-684
    build, place, held, line = TREES[tree]
    names = build(world)
    answer = names.answer()
    assert [(one["code"], one["location"], one["next"]) for one in answer["errors"]] == [(UNREGISTERED, at(place), line)]
    assert answer["errors"][0]["message"] == asked(5, held)
    notices = [key for key, value in answer.items() if key != "errors" and "DEC-5" in json.dumps(value)]
    assert notices == [], [answer[key] for key in notices]
    names.commit("two files")
    assert findings(names, "HEAD") == {(UNREGISTERED, at(place)): line}


@pytest.mark.parametrize("each", [False, True], ids=["staged", "a commit each"])
@pytest.mark.parametrize("meant", ["the file asked about", "the file at the place"])
@pytest.mark.parametrize("tree", TREES)
def test_each_answer_ends_on_no_finding_and_lands(world, tree, meant, each):
    # refs: AC-draft-90a03e-2
    build, place, held, _ = TREES[tree]
    names = build(world)
    names.commit("two files")
    truth = place if meant == "the file asked about" else held
    author = Author(names, {5: truth, 6: "other"}, each=each).until_green()
    right(names, author)
    lands_right(names, author)


@pytest.mark.parametrize("tree", ["rewritten, its text beside it", "gone back, its line in the tree"])
def test_landed_with_no_check_main_asks_the_same_and_sync_records_no_place(world, tree):
    # refs: AC-draft-90a03e-2, AC-683
    build, place, held, line = TREES[tree]
    names = build(world)
    names.commit("two files")
    names.land("squash")
    assert findings(names, "default") == {(UNREGISTERED, at(place)): line}
    row = names.row(5)
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert names.row(5) == row
    names.commit("what sync wrote")
    names.git("checkout", "-q", "-B", "work", "main")
    lands_right(names, Author(names, {5: place, 6: "other"}).until_green())


@pytest.mark.parametrize("tree", ["rewritten, its text beside it", "gone back, its line recorded"])
def test_an_adoption_does_not_answer(world, tmp_path, tree):
    # refs: AC-draft-90a03e-2
    build, place, held, line = TREES[tree]
    names = build(world, registries=REGISTRIES + ADOPTING)
    for planned in (True, False):
        refusal = names.refusal(lambda planned=planned: names.service.adopt([at(place)], planned))
        assert (refusal["code"], refusal["next"]) == ("E-ADOPT-KNOWN", line)
    plan = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert [item["path"] for item in plan["withheld"]] == [at(place)], plan
    said = "\n".join(hooked(world, names, tmp_path))
    assert f"(it may be DEC-5, whose file {at(held)} holds another text)" in said, said


@pytest.mark.parametrize("text, began", [
    (UNTITLED[5], UNTITLED[5].strip()), ("x" * 60 + "\n\nMore.\n", "x" * 60), ("x" * 61 + "\n\nMore.\n", "x" * 60 + "…")],
    ids=["a short line", "sixty characters", "sixty-one"])
def test_a_document_with_no_title_is_told_by_its_first_line(world, text, began):
    # refs: AC-draft-90a03e-2
    names = Names(world, texts={"old": text, "other": document(6)})
    names.holds({"old": PAGE, "third": text})
    assert messages(names)[at("third")] == \
        f'the file may be DEC-5\'s document: DEC-5 began "{began}", and its file {at("old")} holds another text'


# -- what asks nothing ---------------------------------------------------------------------------------------------------

STUB = "# Title\n\nWhat was decided, and why.\n"


@pytest.mark.parametrize("text", [STUB, ""], ids=["a template", "an empty file"])
def test_a_blank_filled_in_and_copied_again_is_a_file_like_another(world, text):
    # refs: AC-draft-90a03e-2, AC-685
    names = Names(world, texts={"old": text, "other": document(6)}, extra={"docs/templates/decision.md": STUB})
    names.holds({"old": new_text("Filled in"), "third": text})
    assert findings(names) == {(UNREGISTERED, at("third")): unnumbered("adr", at("third"), item_of("third"))}


@pytest.mark.parametrize("where", ["its newest text", "its newest title"])
def test_a_copy_beside_a_settled_entry_offers_no_relink(world, where):
    # refs: AC-draft-90a03e-2
    names = Names(world)
    if where == "its newest title":
        names.append("old")
    names.holds({"copy": document(5)})
    line = findings(names)[UNREGISTERED, at("copy")]
    assert relink(5, "copy") not in line, line
    if where == "its newest text":
        assert line == unnumbered("adr", at("copy"), item_of("copy"))


def test_a_file_with_the_text_of_two_entries_is_never_offered_to_a_third(world):
    # refs: AC-draft-90a03e-2
    one = "# One text\n\nTwo pages began with it.\n"
    names = Names(world, texts={"old": one, "other": one, "last": document(7)})
    names.holds({"old": None, "other": None, "last": None, "fresh": one})
    line = findings(names)[UNREGISTERED, at("fresh")]
    assert relink(5, "fresh") in line and relink(6, "fresh") in line and "DEC-7" not in line, line


@pytest.mark.parametrize("where", ["main", "another branch"])
def test_a_number_given_on_a_branch_that_has_not_landed_changes_no_finding(world, where):
    # refs: AC-draft-90a03e-2
    """The question stands on `main` and elsewhere as if the file had never been adopted on that branch."""
    names = rewritten(world, document(5))
    names.commit("two files")
    names.land("squash")
    before = findings(names, "default")
    assert before, "the premise: main asks"
    names.git("checkout", "-q", "-B", "elsewhere", "main")
    names.renamed([("third", "fourth")])
    names.retitle("fourth", "Of its own")
    names.git("add", "-A")
    names.run(f"tessr adopt {at('fourth')} --plan")
    names.commit("given a number on a branch")
    names.git("checkout", "-q", "-B", "work", "main")
    assert findings(names, "default") == before
    if where == "another branch":
        names.write("docs/beside.md", "# Beside\n\nAnother page.\n")
        names.commit("a commit beside it")
        assert findings(names, "HEAD") == before


def test_a_page_with_no_title_at_the_entrys_old_name_is_asked_as_any_other(world):
    # refs: AC-draft-90a03e-2
    names = moved_with_no_line(world)
    names.holds({"old": "Written today, with no title.\n"})
    assert findings(names) == {(UNREGISTERED, at("fresh")): question(5, "fresh", title("fresh"))}
    names.run(relink(5, "fresh"))
    assert findings(names) == {(UNREGISTERED, at("old")): name_line("old")}
    assert A_NEW_NAME in name_line("old") and names.ends(5, 6) == own(_5="fresh", _6="other")
