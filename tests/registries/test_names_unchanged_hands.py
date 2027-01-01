"""Where names did not change hands (AC-28): the ordinary acts on a folder of numbered documents get exactly the
answer they get without ADR-5.2's rule on names that change hands. A template filled in and copied again, an empty file, a
copy, and a page put over another whose text no file holds are none of them a document that moved to another's name.

Each finding is compared whole, message included: the expected ones are written here, not read from a build."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.asked import question
from support.exchanged import (EXCHANGE, HOMES, REGISTRIES, SUBJECTS, UNTITLED, Names, answered, at, document,
                               new_text, relink, title_of)

STUB = "# Title\n\nWhat was decided, and why.\n"
TEMPLATE = {"docs/templates/decision.md": STUB}
"""A second path of `main` that holds STUB: a text at two paths is a blank."""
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
    """The finding of a new document: its message, and its question as its `next:`."""
    return {"code": "E-ENTRY-UNREGISTERED", "location": path,
            "message": f"the file is a candidate of registry {registry} and no ledger row resolves to it; adopting it "
                       "gives it a number for good",
            "expected": "every candidate an entry", "found": "an unregistered file",
            "next": question(registry, path, path.rsplit("/", 1)[1])}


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
@pytest.mark.parametrize("text", [STUB, ""], ids=["template", "empty-file"])
def test_a_blank_filled_in_and_copied_again_leaves_a_new_document(world, text, source):
    # refs: AC-28, ADR-5.2
    names = Names(world, texts={"old": text, "other": document(6)}, extra=TEMPLATE)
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


@pytest.mark.parametrize("text", [document(5), STUB, ""], ids=["document", "template", "empty-file"])
def test_the_old_text_written_over_another_page_that_no_file_holds_leaves_both_numbers_on_their_names(world, text):
    # refs: AC-28
    names = Names(world, texts={"old": text, "other": document(6)}, extra=TEMPLATE)
    names.holds({"other": text, "old": new_text("Filled in")})
    title = text.split("\n")[0].removeprefix("# ")
    answers(names, [], {"DEC-5": (at("old"), "Filled in"), "DEC-6": (at("other"), title)})


@pytest.mark.parametrize("edited", [None, "third"], ids=["neither-edited", "the-copy-edited"])
def test_a_copy_of_a_document_is_a_new_document(world, edited):
    # refs: AC-28
    names = Names(world)
    names.holds({"third": document(5)})
    if edited:
        names.append(edited)
    answers(names, [unregistered(at("third"))], names_as_main())


def names_as_main() -> dict[str, tuple[str, str]]:
    return {f"DEC-{number}": (at(HOMES[number]), SUBJECTS[number]) for number in (5, 6)}


def test_a_document_moved_to_the_folder_of_another_registry_takes_no_number_there(world):
    # refs: AC-28
    names = Names(world, registries=STORES, extra={"docs/notes/first.md": new_text("First note")})
    names.service.adopt(["docs/notes/first.md"], False)
    names.renamed([("old", "docs/notes/first-decision.md")])
    lines = names.lines()
    assert set(lines) == {("E-ENTRY-UNBOUND", at("old")), ("E-ENTRY-UNREGISTERED", "docs/notes/first-decision.md")}
    back = f"git mv docs/notes/first-decision.md {at('old')}"
    assert lines["E-ENTRY-UNREGISTERED", "docs/notes/first-decision.md"] == back
    assert "relink" not in lines["E-ENTRY-UNBOUND", at("old")].replace("tessr relink DEC-5 <its file>", "")
    names.run(back)
    assert (names.errors(), names.ends(5, 6)) == ([], names_as_main())


ALIKE = {number: f"# Untold\n\n{text}" for number, text in UNTITLED.items()}


@pytest.mark.parametrize("texts", [UNTITLED, ALIKE], ids=["no-title", "one-title"])
def test_two_pages_that_no_title_tells_apart_exchanged_and_both_edited_get_no_finding(world, texts):
    # refs: AC-28, ADR-5.2
    """A limit that ADR-5.2 states: neither a recorded text nor a title says that the names changed. Without the edits
    the texts say it."""
    names = Names(world, texts={"old": texts[5], "other": texts[6]})
    names.renamed(EXCHANGE)
    assert len(names.errors()) == 2, "the pair: the same exchange with no edit is told"
    for name in ("old", "other"):
        names.append(name)
    answers(names, [], {"DEC-5": (at("old"), title_of(texts[6])), "DEC-6": (at("other"), title_of(texts[5]))})


# -- one of two pages edited: the other one's recorded text says that the names changed --------------------------------------

PAIRS = {"no-title": (UNTITLED[5], UNTITLED[6]), "one-title": (ALIKE[5], ALIKE[6]),
         "first-with-no-title": (UNTITLED[5], document(6)), "second-with-no-title": (document(5), UNTITLED[6])}


def asked_of(first: str, second: str, number: int) -> dict[tuple[str, str], tuple[str, tuple[str, ...]]]:
    """What `answered` reads of DEC-5 at `first` and `number` at `second`, their names exchanged."""
    both = tuple(sorted((at(first), at(second))))
    return {("E-ENTRY-UNBOUND", at(first)): (relink(5, second), both),
            ("E-ENTRY-UNBOUND", at(second)): (relink(number, first), both)}


def one_edited(world, texts: dict[str, str], taker: str, edited: str, tree: str) -> Names:
    """`old.md` and `taker` exchanged, the file `edited` then edited, on the branch or landed with no check."""
    names = Names(world, texts=texts)
    names.renamed([("old", "between"), (taker, "old"), ("between", taker)])
    names.append(edited)
    names.git("add", "-A")
    if tree == "default":
        names.commit("the exchange, unanswered")
        names.land("squash")
    return names


@pytest.mark.parametrize("tree", ["staged", "default"])
@pytest.mark.parametrize("edited", ["old", "other"])
@pytest.mark.parametrize("pair", PAIRS)
def test_two_pages_exchanged_and_one_of_them_edited_get_the_choice_of_the_exchange(world, pair, edited, tree):
    # refs: AC-28, ADR-5.2
    first, second = PAIRS[pair]
    names = one_edited(world, {"old": first, "other": second}, "other", edited, tree)
    assert answered(names.lines(tree)) == asked_of("old", "other", 6), names.ends(5, 6, tree=tree)


@pytest.mark.parametrize("tree", ["staged", "default"])
def test_a_page_of_a_shared_title_edited_and_exchanged_with_a_third_page_gets_the_choice(world, tree):
    # refs: AC-28, ADR-5.2
    names = one_edited(world, {"old": ALIKE[5], "other": ALIKE[6], "last": document(7)}, "last", "last", tree)
    assert answered(names.lines(tree)) == asked_of("old", "last", 7), names.ends(5, 6, 7, tree=tree)


@pytest.mark.parametrize("pair", PAIRS)
def test_the_lines_of_two_pages_one_of_them_edited_land_and_are_recorded(world, pair):
    # refs: AC-28, ADR-5.2
    first, second = PAIRS[pair]
    names = one_edited(world, {"old": first, "other": second}, "other", "other", "staged")
    names.run(relink(5, "other"))
    names.run(relink(6, "old"))
    ends = {"DEC-5": (at("other"), title_of(first)), "DEC-6": (at("old"), title_of(second))}
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


# -- a text at two paths ------------------------------------------------------------------------------------------------------

def test_a_template_that_main_filled_in_and_a_branch_copied_again_is_a_new_document(world):
    # refs: AC-28, ADR-5.2
    names = Names(world, texts={"old": document(5), "other": document(6), "last": STUB})
    names.on_main(lambda: names.write("last", new_text("Filled in")))
    names.holds({"third": STUB})
    answers(names, [unregistered(at("third"))], names_as_main())


@pytest.mark.parametrize("filled", [("old",), ("other",), ("old", "other")], ids=["one", "the-other", "both"])
def test_a_stub_of_two_equal_ones_filled_in_and_copied_again_leaves_a_new_document(world, filled):
    # refs: AC-28
    names = Names(world, texts={"old": STUB, "other": STUB})
    names.holds({**{name: new_text(f"Filled in at {name}") for name in filled}, "third": STUB})
    title: Callable[[str], str] = lambda name: f"Filled in at {name}" if name in filled else "Title"
    answers(names, [unregistered(at("third"))],
            {"DEC-5": (at("old"), title("old")), "DEC-6": (at("other"), title("other"))})
