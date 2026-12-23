"""Where names did not change hands (AC-28): the ordinary acts on a folder of numbered documents get exactly the
answer they get without ADR-5.2's rule on names that change hands. A stub filled in, a copy of a blank, an empty file, a
text restored from history and a page rewritten in place are none of them a document that moved to another's name.

Each finding is compared whole, message included: the expected ones are written here, not read from a build."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.exchanged import HOMES, REGISTRIES, SUBJECTS, Names, at, document, new_text

STUB = "# Title\n\nWhat was decided, and why.\n"
STORES = REGISTRIES + """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def unregistered(path: str, registry: str = "adr") -> dict:
    """The finding of a new document: its message, and its adoption's plan as its `next:`."""
    return {"code": "E-ENTRY-UNREGISTERED", "location": path,
            "message": f"the file is a candidate of registry {registry} and no ledger row resolves to it; adopting it "
                       "gives it a number for good",
            "expected": "every candidate an entry", "found": "an unregistered file",
            "next": f"tessr adopt {path} --plan"}


def subjects(names: Names, tree: str) -> dict[str, tuple[str, str]]:
    return names.ends(5, 6, tree=tree)


def answers(names: Names, unfinished: list[dict], ends: dict[str, tuple[str, str]]) -> None:
    """The staged tree, then `HEAD`, give the findings `unfinished` and nothing else; the working tree, which refuses
    no unregistered file, lists them as unfinished; each number is where `ends` says in every tree."""
    names.git("add", "-A")
    assert names.errors("staged") == unfinished
    worktree = names.answer("worktree")
    assert worktree["errors"] == []
    assert [{key: item[key] for key in unfinished[0]} for item in worktree.get("unfinished", [])] == unfinished \
        if unfinished else not worktree.get("unfinished"), worktree
    assert subjects(names, "staged") == subjects(names, "worktree") == ends
    names.commit()
    assert names.errors("HEAD") == unfinished
    assert subjects(names, "HEAD") == ends


@pytest.mark.parametrize("source", ["copied", "restored-from-history"])
@pytest.mark.parametrize("text", [document(5), STUB, ""], ids=["document", "blank", "empty-file"])
def test_a_page_rewritten_in_place_with_its_old_text_under_a_new_name_leaves_a_new_document(world, text, source):
    # refs: AC-28
    names = Names(world, texts={"old": text, "other": document(6)})
    rewritten = new_text("Filled in")
    if source == "copied":
        names.holds({"third": names.text("old"), "old": rewritten})
    else:
        names.holds({"old": rewritten})
        names.commit("the page rewritten")
        assert names.errors() == []
        names.holds({"third": names.git("show", f"main:{at('old')}") + "\n" if text else ""})
        assert names.text("third") == text, "the premise: main's text, whole"
    ends = {"DEC-5": (at("old"), "Filled in"), "DEC-6": (at("other"), SUBJECTS[6])}
    answers(names, [unregistered(at("third"))], ends)


def test_landed_a_rewritten_page_keeps_its_number_and_its_old_text_takes_the_next(world):
    # refs: AC-28
    names = Names(world)
    names.holds({"third": document(5), "old": new_text("Filled in")})
    names.commit()
    names.service.adopt([at("third")], False)
    assert names.errors("HEAD") == []
    names.land("merge")
    assert names.errors("default") == []
    assert names.ends(5, 6, 7, tree="default") == {
        "DEC-5": (at("old"), "Filled in"), "DEC-6": (at("other"), SUBJECTS[6]), "DEC-7": (at("third"), SUBJECTS[5])}


@pytest.mark.parametrize("text", [document(5), STUB, ""], ids=["document", "blank", "empty-file"])
def test_the_old_text_written_over_another_page_leaves_both_numbers_on_their_names(world, text):
    # refs: AC-28
    names = Names(world, texts={"old": text, "other": document(6)})
    names.holds({"third": document(6), "other": text, "old": new_text("Filled in")})
    title = text.split("\n")[0].removeprefix("# ")
    answers(names, [unregistered(at("third"))], {"DEC-5": (at("old"), "Filled in"), "DEC-6": (at("other"), title)})


@pytest.mark.parametrize("edited", [None, "old", "third"], ids=["neither-edited", "the-first-edited", "the-copy-edited"])
def test_a_copy_of_a_document_is_a_new_document(world, edited):
    # refs: AC-28
    names = Names(world)
    names.holds({"third": document(5)})
    if edited:
        names.append(edited)
    answers(names, [unregistered(at("third"))], names_as_main())


def names_as_main() -> dict[str, tuple[str, str]]:
    return {f"DEC-{number}": (at(HOMES[number]), SUBJECTS[number]) for number in (5, 6)}


def test_a_new_text_at_the_name_a_document_left_takes_its_number(world):
    # refs: AC-28
    names = Names(world)
    names.holds({"third": document(6), "other": new_text("Arrivals")})
    answers(names, [unregistered(at("third"))], {"DEC-5": (at("old"), SUBJECTS[5]), "DEC-6": (at("other"), "Arrivals")})


def test_a_shift_whose_first_name_holds_a_new_text_is_no_change_of_names(world):
    # refs: AC-28
    names = Names(world)
    names.holds({"third": document(6), "other": document(5), "old": new_text("Arrivals")})
    answers(names, [unregistered(at("third"))], {"DEC-5": (at("old"), "Arrivals"), "DEC-6": (at("other"), SUBJECTS[5])})


def test_a_document_moved_to_the_folder_of_another_registry_takes_no_number_there(world):
    # refs: AC-28
    names = Names(world, registries=STORES, extra={"docs/notes/first.md": new_text("First note")})
    names.service.adopt(["docs/notes/first.md"], False)
    names.renamed([("old", "docs/notes/first-decision.md")])
    lines = names.lines()
    assert set(lines) == {("E-ENTRY-UNBOUND", at("old")), ("E-ENTRY-UNREGISTERED", "docs/notes/first-decision.md")}
    assert lines["E-ENTRY-UNREGISTERED", "docs/notes/first-decision.md"] == \
        "tessr adopt docs/notes/first-decision.md --plan"
    assert lines["E-ENTRY-UNBOUND", at("old")] == (
        f"main binds DEC-5 at {at('old')}: git checkout main -- {at('old')}; to bind it to another file: tessr relink "
        "DEC-5 <its file>; to end it, drafted, if it is superseded: tessr retire DEC-5 --by <its successor>; if it is "
        "withdrawn for good: tessr retire DEC-5 --force")


@pytest.mark.parametrize("edited", ["old", "other"])
def test_two_pages_exchanged_with_one_of_them_edited_get_no_finding(world, edited):
    # refs: AC-28, ADR-5.2
    """The rule compares texts with `main`'s, and a page copied over its previous version, then rewritten, gives the
    same tree: nothing is refused, and each number names the other document."""
    names = Names(world)
    names.holds({"old": document(6), "other": document(5)})
    names.append(edited)
    answers(names, [], {"DEC-5": (at("old"), SUBJECTS[6]), "DEC-6": (at("other"), SUBJECTS[5])})


@pytest.mark.parametrize("filled", [("old",), ("other",), ("old", "other")], ids=["one", "the-other", "both"])
def test_a_stub_of_two_equal_ones_filled_in_and_copied_again_leaves_a_new_document(world, filled):
    # refs: AC-28
    names = Names(world, texts={"old": STUB, "other": STUB})
    names.holds({**{name: new_text(f"Filled in at {name}") for name in filled}, "third": STUB})
    title: Callable[[str], str] = lambda name: f"Filled in at {name}" if name in filled else "Title"
    answers(names, [unregistered(at("third"))],
            {"DEC-5": (at("old"), title("old")), "DEC-6": (at("other"), title("other"))})
