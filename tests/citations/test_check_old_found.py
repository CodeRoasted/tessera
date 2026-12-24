"""An old Entry whose file states no number is found at the baseline by the texts and the places the Ledger recorded for
it, the oldest record first (ADR-21.2).

NOTE-1 is adopted at `a.md`, then edited to another text of 600 bytes; `loose.md`, of 500 bytes, stands beside it. The
next commit, P, changes no document, and B declares the shape. A test may act between the edit and P. Every document
holds a text of its own over `section_max_bytes` (`support.oldnotes`), so an Entry judged by another document of P is
refused even where both have one size."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.oldnotes import LEDGER, REGISTRIES, SHAPE, Notes, doc
from support.world import write_lf

GRANT, EDITED, LOOSE = doc("grant", 600), doc("edited", 600), doc("loose", 500)
SECOND = doc("second", 500)
TITLED = 'file_name = "{PREFIX}-{n}-{title}.md"\n'


def history(world, before_p: Callable[[Notes], object] = lambda notes: None, edited: bool = True, **options) -> Notes:
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",), **options)
    assert notes.number("a") == 1
    if edited:
        notes.land("a", EDITED)
    before_p(notes)
    p = notes.commit("P")
    notes.declare()
    assert notes.service.check("default", False, None)["baselines"] == {"notes": p}
    return notes


def to_b(notes: Notes) -> None:
    notes.move("a", "b")


def to_b_recorded(notes: Notes) -> None:
    notes.move("a", "b")
    notes.sync()
    assert notes.recorded(1, "b")


# -- By a place, by a text -------------------------------------------------------------------------------------------

def test_an_entry_edited_before_the_baseline_is_found_at_the_place_of_its_grant(world):
    # refs: AC-draft-26e73e-3
    history(world).is_old("a", EDITED, "edited")


def test_it_is_found_there_once_it_has_moved_and_its_move_is_recorded(world):
    # refs: AC-draft-26e73e-3
    notes = history(world)
    notes.move("a", "c")
    notes.sync()
    assert notes.recorded(1, "c")
    notes.is_old("c", EDITED, "edited")


def test_an_entry_never_edited_is_found_by_the_text_of_its_grant(world):
    # refs: AC-draft-26e73e-3
    notes = history(world, to_b, edited=False)
    assert not notes.recorded(1, "b")
    notes.is_old("b", GRANT, "grant")


@pytest.mark.parametrize("when", ["before-p", "after-b", "a-later-move"])
def test_an_entry_edited_then_moved_before_the_baseline_is_found_by_the_text_of_a_recorded_move(world, when):
    # refs: AC-draft-26e73e-3
    notes = history(world, to_b_recorded if when == "before-p" else to_b)
    name = "b"
    if when == "a-later-move":
        notes.move("b", "c")
        name = "c"
    if when != "before-p":
        notes.sync()
    assert (notes.recorded(1, "b"), notes.number(name)) == (when != "a-later-move", 1)
    notes.is_old(name, EDITED, "edited")


def test_before_any_record_of_its_move_it_is_new(world):
    # refs: AC-draft-26e73e-3
    notes = history(world, to_b)
    notes.passes("b", "default")
    assert not notes.recorded(1, "b")
    notes.is_new("b")


AGAIN = doc("again", 600)


def test_an_entry_moved_recorded_then_edited_before_the_baseline_is_found_at_the_place_of_the_move(world):
    # refs: AC-draft-26e73e-3
    def acts(notes: Notes) -> None:
        to_b_recorded(notes)
        notes.land("b", AGAIN)

    history(world, acts).is_old("b", AGAIN, "again")


def test_with_that_move_never_recorded_and_the_file_moved_and_edited_again_it_is_new(world):
    # refs: AC-draft-26e73e-3
    def acts(notes: Notes) -> None:
        to_b(notes)
        notes.land("b", AGAIN)

    notes = history(world, acts)
    notes.git("mv", notes.at("b"), notes.at("c"))
    notes.land("c", doc("again", 600, take=1))
    notes.relink(1, "c")
    notes.sync()
    assert (notes.number("c"), notes.recorded(1, "b")) == (1, False)
    notes.judged("c", None, "default")
    notes.is_new("c", back=AGAIN)


# -- Another document takes the number, another had the name ---------------------------------------------------------

def on_a_branch(notes: Notes) -> None:
    notes.git("checkout", "-q", "-b", "work")


def landed(notes: Notes, how: str = "--no-ff") -> None:
    notes.git("checkout", "-q", "main")
    notes.git("merge", "-q", how, "--no-verify", "-m", "the branch", "work")


@pytest.mark.parametrize("when", ["on-the-branch", "landed", "recorded"])
def test_an_entry_relinked_to_another_document_keeps_its_own_room(world, when):
    # refs: AC-draft-26e73e-3
    notes = history(world)
    on_a_branch(notes)
    notes.delete("a")
    notes.relink(1, "loose")
    if when != "on-the-branch":
        landed(notes)
    if when == "recorded":
        notes.sync()
        assert notes.number("loose") == 1
    notes.is_old("loose", EDITED, "edited", landed=when != "on-the-branch")


def the_line_by_sync(notes: Notes) -> None:
    notes.sync()


def the_line_by_the_validation(notes: Notes) -> None:
    notes.service.draft_stop(False, notes.service.draft_stop(True)["sync"]["digest"])
    notes.commit("Validate the draft")


def squashed(notes: Notes) -> None:
    notes.git("checkout", "-q", "main")
    notes.git("merge", "-q", "--squash", "work")
    notes.commit("the branch, squashed")


LANDINGS = {"fast-forward": lambda notes: landed(notes, "--ff-only"), "merge": landed, "squash": squashed}


@pytest.mark.parametrize("line, how", [
    ("no-line", "fast-forward"), ("sync", "merge"), ("sync", "squash"), ("validation", "merge"),
    ("validation", "squash")])
@pytest.mark.parametrize("when", ["on-the-branch", "landed", "recorded"])
def test_an_entry_moved_to_the_name_of_a_deleted_document_keeps_its_own_room(world, when, line, how):
    # refs: AC-draft-26e73e-3, AC-28
    """A merge commit or a squash holds the deletion and the move in one step, where git shows `loose.md` changed and
    `a.md` deleted, no move: each needs the relink line that `tessr sync`, or the validation of a branch that drafts,
    writes on the branch. A fast-forward needs none."""
    notes = history(world)
    on_a_branch(notes)
    if line == "validation":
        notes.service.draft_start()
        notes.commit("Draft every act")
    notes.delete("loose")
    notes.move("a", "loose")
    if line != "no-line":
        (the_line_by_sync if line == "sync" else the_line_by_the_validation)(notes)
        assert not notes.recorded(1, "loose"), "a move is recorded once it has landed"
    if when != "on-the-branch":
        LANDINGS[how](notes)
        unbound = [error for error in notes.errors("default") if error["code"] == "E-ENTRY-UNBOUND"]
        assert unbound == [], f"landed by a {how}, NOTE-1 is bound at loose.md: {unbound}"
    if when == "recorded":
        notes.sync()
        assert notes.number("loose") == 1
    notes.is_old("loose", EDITED, "edited", landed=when != "on-the-branch")


def test_a_new_entry_moved_to_the_name_of_an_old_document_is_new_until_the_move_is_recorded(world):
    # refs: AC-draft-26e73e-3
    notes = history(world)
    notes.land("n", doc("n", 400, kept=False, owner=True))
    number = notes.adopt("n")
    notes.delete("loose")
    notes.move("n", "loose")
    notes.is_new("loose")
    notes.sync()
    assert notes.number("loose") == number
    notes.is_old("loose", LOOSE, "loose")


# -- A place used twice ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("adopted", ["before-p", "after-b", "never"])
def test_an_entry_whose_place_another_document_took_before_the_baseline_is_held_to_that_document(world, adopted):
    # refs: AC-draft-26e73e-3
    def acts(notes: Notes) -> None:
        to_b_recorded(notes)
        notes.land("a", SECOND)
        if adopted == "before-p":
            notes.adopt("a")

    notes = history(world, acts)
    notes.passes("b", "default")
    if adopted == "after-b":
        notes.is_old("b", SECOND, "second")
        notes.adopt("a")
    notes.is_old("b", SECOND, "second")
    if adopted != "never":
        assert notes.number("a") == 2
        notes.is_old("a", SECOND, "second")


def test_an_entry_never_edited_is_found_by_its_text_and_not_at_the_place_another_document_took(world):
    # refs: AC-draft-26e73e-3
    def acts(notes: Notes) -> None:
        to_b_recorded(notes)
        notes.land("a", SECOND)
        notes.adopt("a")

    notes = history(world, acts, edited=False)
    notes.is_old("b", GRANT, "grant")
    notes.is_old("a", SECOND, "second")


# -- A draft that waits ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("beside", ["alone", "a-copy-adopted-on-the-default-branch"])
def test_a_draft_that_waits_keeps_the_room_of_the_document_at_its_place(world, beside):
    # refs: AC-draft-26e73e-3
    notes = history(world)
    on_a_branch(notes)
    notes.service.draft_start()
    notes.commit("Draft every act")
    notes.land("loose", doc("loose", 500, take=1))
    notes.service.adopt([notes.at("loose")], False)
    notes.commit("loose drafted")
    if beside != "alone":
        notes.git("checkout", "-q", "main")
        notes.land("x", LOOSE)
        assert notes.adopt("x") == 2
        notes.git("checkout", "-q", "work")
    notes.is_old("loose", LOOSE, "loose", landed=False)
    notes.service.draft_stop(False, notes.service.draft_stop(True)["sync"]["digest"])
    notes.commit("Validate the draft")
    assert notes.number("loose") == (2 if beside == "alone" else 3)
    notes.is_old("loose", LOOSE, "loose", landed=False)


# -- File names that state a number ----------------------------------------------------------------------------------

def test_a_number_two_files_state_names_no_document(world):
    # refs: AC-draft-26e73e-3
    def acts(notes: Notes) -> None:
        notes.land("NOTE-1-x", doc("x", 450))
        notes.land("NOTE-1-y", doc("y", 550))

    registries = REGISTRIES.replace('path = "docs/notes"\n', 'path = "docs/notes"\n' + TITLED)
    assert registries != REGISTRIES
    history(world, acts, registries=registries).is_old("a", EDITED, "edited")


@pytest.mark.parametrize("granted", [False, True], ids=["80-free", "80-granted-since"])
def test_a_file_name_that_states_another_number_is_no_document_of_that_entry_alone(world, granted):
    # refs: AC-draft-26e73e-3
    def acts(notes: Notes) -> None:
        notes.move("a", "NOTE-80")
        notes.sync()
        assert notes.number("NOTE-80") == 1

    notes = history(world, acts, edited=False)
    notes.move("NOTE-80", "c")
    notes.sync()
    if granted:
        notes.land("NOTE-80", doc("eighty", 400, kept=False, owner=True))
        assert notes.adopt("NOTE-80") == 80
    assert notes.number("c") == 1
    notes.is_old("c", GRANT, "grant")


def test_a_file_name_in_a_former_prefix_states_its_number(world):
    # refs: AC-draft-26e73e-3
    """The prefix changes before P and the file keeps its name in the former one, which reads as the Registry's where
    the tool numbers (ADR-1.2). Its move and its edit before P are not recorded, so only its name finds NOTE-1."""
    registries = REGISTRIES.replace('path = "docs/notes"\n', 'path = "docs/notes"\n' + TITLED)
    notes = Notes(world, {"NOTE-1-first": GRANT}, registries=registries)
    assert notes.number("NOTE-1-first") == 1
    notes.registries = registries.replace('prefix = "NOTE"', 'prefix = "MEMO"')
    notes.declare("", "the prefix is MEMO")
    notes.service.converge(False, [])
    assert notes.git("show", f"{LEDGER}:prefixes").split() == ["NOTE", "MEMO"]
    notes.move("NOTE-1-first", "NOTE-1-second")
    notes.land("NOTE-1-second", EDITED)
    notes.commit("P")
    notes.declare()
    assert not notes.recorded(1, "NOTE-1-second")
    notes.is_old("NOTE-1-second", EDITED, "edited")


# -- The storage moved, the branch rewritten, the Ledger begun late --------------------------------------------------

def test_an_entry_whose_storage_moved_after_the_baseline_is_found_where_the_baseline_placed_it(world):
    # refs: AC-draft-26e73e-3
    notes = history(world)
    notes.git("mv", "docs/notes", "docs/records")
    notes.registries, notes.folder = notes.registries.replace("docs/notes", "docs/records"), "docs/records"
    notes.declare(message="the storage moved")
    notes.is_old("a", EDITED, "edited")


def test_a_default_branch_rewritten_from_the_baseline_on_gives_the_same_answer_and_no_command_fails(world):
    # refs: AC-draft-26e73e-3
    notes = history(world)
    p = notes.git("rev-parse", "HEAD~1").strip()
    notes.move("a", "c")
    notes.sync()
    parent = notes.git("rev-parse", f"{p}~1").strip()
    for commit in notes.git("rev-list", "--reverse", f"{parent}..HEAD").split():
        parent = notes.git("commit-tree", f"{commit}^{{tree}}", "-p", parent, "-m", "rewritten").strip()
    assert notes.git("diff", "HEAD", parent) == ""
    notes.git("reset", "-q", "--hard", parent)
    assert p not in notes.git("rev-list", "HEAD").split()
    notes.is_old("c", EDITED, "edited")
    for argv in (("check", "--tree", "default"), ("status",), ("sync",), ("brief", "NOTE-1"),
                 ("check", "--tree", "staged")):
        result = world.tessr(notes.repo, *argv)
        findings = [line for line in result.err.splitlines() if "error[" in line and "loose.md" not in line]
        assert findings == [], (argv, result.code, result.out, result.err)


def test_an_entry_whose_ledger_began_after_the_baseline_is_found_by_the_text_of_its_grant(world):
    # refs: AC-draft-26e73e-3
    repo = world.repo("late")
    notes = Notes.__new__(Notes)
    notes.world, notes.repo, notes.folder = world, repo, "docs/notes"
    notes.registries = REGISTRIES
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / notes.at("a"), EDITED)
    write_lf(repo / notes.at("loose"), LOOSE)
    notes.declare("", "P")
    notes.declare(SHAPE)
    assert notes.git("for-each-ref", "refs/tessera/") == ""
    notes.service.converge(False, ["notes"])
    assert notes.adopt("a") == 1
    notes.is_old("a", EDITED, "edited")
