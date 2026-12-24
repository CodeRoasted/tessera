"""Who is old under `enforce = "new"` (ADR-21.2): what the baseline held passes while it is unchanged, whatever its
number or place today, and an Entry is old when the baseline held its number, or a text or a place recorded for it.

P holds NOTE-1 in `NOTE-1.md`, NOTE-2 in `a.md`, and `loose.md`, which is no Entry: 600 bytes each, no two alike. B
declares the shape. `support.oldnotes` builds the documents and works out each expected verdict."""

from __future__ import annotations

import pytest

from support.capped import count
from support.oldnotes import REGISTRIES, SHAPE, Notes, doc, expected, one_letter_changed, told
from support.view import ok

ONE, TWO, LOOSE = doc("one", 600), doc("two", 600), doc("loose", 600)
FORMS = {"as-it-was": lambda text: text, "crlf": lambda text: text.replace("\n", "\r\n"),
         "two-blank-lines-more": lambda text: text + "\n\n"}


def notes_at_b(world, name: str = "repo") -> Notes:
    notes = Notes(world, {"NOTE-1": ONE, "a": TWO, "loose": LOOSE}, adopt=("a",), name=name)
    assert (notes.number("NOTE-1"), notes.number("a")) == (1, 2)
    p = notes.commit("P")
    notes.declare()
    assert notes.service.check("default", False, None)["baselines"] == {"notes": p}
    return notes


def drafting(notes: Notes) -> None:
    notes.git("checkout", "-q", "-b", "work")
    notes.service.draft_start()
    notes.commit("Draft every act")


# -- What the baseline held passes as it was -------------------------------------------------------------------------

def loose_at_its_place(notes: Notes, form) -> str:
    notes.land("loose", form(LOOSE))
    notes.adopt("loose")
    return "loose"


def note_1_under_9(notes: Notes, form) -> str:
    notes.delete("NOTE-1")
    notes.land("NOTE-9", form(ONE))
    assert notes.adopt("NOTE-9") == 9
    return "NOTE-9"


def a_copy(notes: Notes, form) -> str:
    notes.land("copy", form(ONE))
    notes.adopt("copy")
    return "copy"


def a_draft(notes: Notes, form) -> str:
    drafting(notes)
    notes.land("copy", form(ONE))
    lines = notes.service.adopt([notes.at("copy")], False)["lines"]
    assert len(lines) == 1 and lines[0].startswith("draft\tNOTE-draft-"), lines
    notes.commit("a draft")
    return "copy"


def loose_moved(notes: Notes, form) -> str:
    notes.move("loose", "m")
    notes.land("m", form(LOOSE))
    notes.adopt("m")
    return "m"


PLACES = [loose_at_its_place, note_1_under_9, a_copy, a_draft, loose_moved]


def ledger_begun_again(notes: Notes) -> None:
    notes.without_ledger()
    notes.service.converge(False, ["notes"])
    notes.commit("the Ledger begun again")
    assert notes.git("rev-list", "--count", "refs/tessera/alloc/notes") == "1"


@pytest.mark.parametrize("ledger, form", [*(("kept", form) for form in FORMS), ("begun-again", "as-it-was"),
                                          ("begun-again", "two-blank-lines-more")])
@pytest.mark.parametrize("place", PLACES, ids=lambda place: place.__name__)
def test_what_the_baseline_held_passes_as_it_was(world, place, ledger, form):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    if ledger == "begun-again":
        ledger_begun_again(notes)
    name = place(notes, FORMS[form])
    notes.passes(name)
    if place is not a_draft:
        notes.passes(name, "default")


@pytest.mark.parametrize("ledger", ["kept", "begun-again"])
@pytest.mark.parametrize("place", PLACES, ids=lambda place: place.__name__)
def test_with_one_letter_changed_before_its_adoption_it_is_new_unless_it_stands_at_its_place(world, place, ledger):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    if ledger == "begun-again":
        ledger_begun_again(notes)
    name = place(notes, one_letter_changed)
    assert count(notes.text(name)) == 600
    notes.judged(name, LOOSE if place is loose_at_its_place else None)


# -- Its number alone makes it old -----------------------------------------------------------------------------------

def test_with_no_ledger_the_number_alone_makes_an_entry_old(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.delete("a")
    notes.delete("loose")
    notes.without_ledger()
    for size in (600, 601):
        notes.land("NOTE-1", doc("one", size, take=1))
        notes.judged("NOTE-1", ONE, "default")


@pytest.mark.parametrize("left", ["a", "loose"])
def test_with_no_ledger_a_file_whose_name_states_no_number_stops_the_check(world, left):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.delete("loose" if left == "a" else "a")
    notes.without_ledger()
    result = world.tessr(notes.repo, "check", "--tree", "default")
    assert result.code == 2 and "error[E-CHECK-LEDGER]" in result.err, (result.code, result.out, result.err)


# -- Old by its number -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name, was", [("NOTE-1", ONE), ("a", TWO)], ids=["name-states-it", "name-states-none"])
def test_an_old_entry_is_edited_up_to_its_size_at_the_baseline(world, name, was):
    # refs: AC-draft-26e73e-2
    notes_at_b(world).is_old(name, was, "one" if was is ONE else "two")


@pytest.mark.parametrize("name, was", [("NOTE-1", ONE), ("a", TWO)], ids=["name-states-it", "name-states-none"])
def test_an_old_entry_stays_old_once_its_move_is_recorded(world, name, was):
    # refs: AC-draft-26e73e-2, AC-592
    notes = notes_at_b(world)
    number = notes.number(name)
    notes.move(name, "z")
    notes.sync()
    assert notes.number("z") == number
    notes.passes("z", "default")
    notes.is_old("z", was, "one" if was is ONE else "two")


def test_an_old_entry_deleted_then_put_back_edited_is_still_old(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.delete("NOTE-1")
    notes.land("NOTE-1", doc("one", 600, take=1))
    notes.is_old("NOTE-1", ONE, "one")


# -- Old by a recorded text ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("place, form, was", [
    (loose_moved, "as-it-was", LOOSE), (note_1_under_9, "as-it-was", ONE), (a_copy, "as-it-was", ONE),
    (a_copy, "crlf", ONE)], ids=["moved", "under-9", "copy", "copy-crlf"])
def test_a_document_adopted_as_the_baseline_held_it_is_then_edited_up_to_its_size_there(world, place, form, was):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    name = place(notes, FORMS[form])
    notes.is_old(name, was, "loose" if was is LOOSE else "one")


def test_a_copy_adopted_with_two_blank_lines_more_passes_and_is_new_once_edited(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    name = a_copy(notes, FORMS["two-blank-lines-more"])
    notes.passes(name, "default")
    notes.is_new(name)


def test_status_counts_an_entry_that_passes_only_because_its_text_is_unchanged(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    before = notes.shape_notice()
    assert before["refused"]["entries"] == 2, before
    path = notes.at(a_copy(notes, FORMS["two-blank-lines-more"]))
    notice = notes.shape_notice()
    found = [(error["code"], error["location"]) for error in notice["findings"]
             if error["location"].startswith(f"{path}:")]
    assert (notice["refused"]["entries"], sorted(found)) == (3, expected(path, notes.text("copy"), None)), notice
    text = ok(world.tessr(notes.repo, "status"), "status").out
    assert "notice[shape]: notes: 3 grandfathered entries" in text, text
    notes.land("n", doc("n", 401, kept=False))
    notes.adopt("n")
    assert notes.shape_notice()["refused"]["entries"] == 3, "a new Entry is refused, never counted"


# -- Old by its place ------------------------------------------------------------------------------------------------

def test_a_document_edited_where_it_stood_then_adopted_is_old(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.land("loose", doc("loose", 600, take=1))
    notes.adopt("loose")
    notes.judged("loose", LOOSE, "default")
    notes.is_old("loose", LOOSE, "loose")


# -- Everything else is new ------------------------------------------------------------------------------------------

def test_a_document_moved_and_edited_before_its_adoption_is_new_until_its_text_is_put_back(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.move("loose", "m")
    notes.land("m", doc("loose", 600, take=1))
    notes.adopt("m")
    notes.judged("m", None)
    notes.judged("m", None, "default")
    notes.land("m", LOOSE)
    notes.passes("m", "default")


def test_a_document_put_back_with_its_new_number_in_its_heading_is_new_until_its_text_is_put_back(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.delete("NOTE-1")
    notes.land("NOTE-9", ONE.replace("# Subject one", "# NOTE-9 — Subject one"))
    assert notes.adopt("NOTE-9") == 9
    notes.judged("NOTE-9", None, "default")
    notes.land("NOTE-9", ONE)
    notes.passes("NOTE-9", "default")


@pytest.mark.parametrize("size", [400, 401])
def test_a_new_document_meets_the_whole_shape(world, size):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.land("n", doc("n", size, kept=False, owner=size == 400))
    notes.adopt("n")
    notes.judged("n", None, "default")


# -- In a draft ------------------------------------------------------------------------------------------------------

def without_ids(found: list[dict], own: str) -> list[dict]:
    return [{key: str(value).replace(own, "<id>") for key, value in error.items()} for error in found]


@pytest.mark.parametrize("name", ["loose", "m"])
@pytest.mark.parametrize("size", [600, 601])
def test_a_drafted_adoption_is_judged_as_the_entry_its_grant_makes(world, name, size):
    # refs: AC-draft-26e73e-2, AC-594
    """The same edit is drafted in one clone and granted in another, and the two are refused alike."""
    found = {}
    for act in ("drafted", "granted"):
        notes = notes_at_b(world, act)
        if act == "drafted":
            drafting(notes)
        if name == "m":
            notes.move("loose", "m")
        notes.land(name, doc("loose", size, take=1))
        answer = notes.service.adopt([notes.at(name)], False)
        notes.commit(act)
        own = answer["lines"][0].split("\t")[1] if act == "drafted" else f"NOTE-{notes.number(name)}"
        assert ("-draft-" in own) == (act == "drafted"), own
        notes.judged(name, LOOSE if name == "loose" else None)
        found[act] = without_ids(notes.shaped(name), own)
    assert found["drafted"] == found["granted"]


def test_a_draft_refused_as_new_stops_the_validation_until_its_text_is_put_back_and_is_then_old(world):
    # refs: AC-draft-26e73e-2, AC-594
    notes = notes_at_b(world)
    drafting(notes)
    notes.move("loose", "m")
    notes.land("m", doc("loose", 600, take=1))
    notes.service.adopt([notes.at("m")], False)
    notes.commit("m drafted")
    notes.refuses("E-DRAFT-FINDINGS", lambda: notes.service.draft_stop(True))
    notes.land("m", LOOSE)
    digest = notes.service.draft_stop(True)["sync"]["digest"]
    notes.service.draft_stop(False, digest)
    notes.commit("Validate the draft")
    assert notes.number("m") == 3
    notes.is_old("m", LOOSE, "loose", landed=False)


def test_a_draft_edited_at_its_place_is_old_before_its_validation_and_after_it(world):
    # refs: AC-draft-26e73e-2, AC-594
    notes = notes_at_b(world)
    drafting(notes)
    notes.land("loose", doc("loose", 600, take=1))
    notes.service.adopt([notes.at("loose")], False)
    notes.commit("loose drafted")
    notes.is_old("loose", LOOSE, "loose", landed=False)
    notes.service.draft_stop(False, notes.service.draft_stop(True)["sync"]["digest"])
    notes.commit("Validate the draft")
    assert notes.number("loose") == 3
    notes.is_old("loose", LOOSE, "loose", landed=False)


@pytest.mark.parametrize("size", [400, 401])
def test_a_draft_that_mint_wrote_meets_the_whole_shape(world, size):
    # refs: AC-draft-26e73e-2, AC-594
    notes = notes_at_b(world)
    drafting(notes)
    minted = ok(world.tessr(notes.repo, "mint", "notes", "Three", "--json"), "mint a draft").json()
    assert minted["provisional"] is True, minted
    notes.write(minted["path"], doc("n", size, kept=False, owner=size == 400, title=f"# {minted['id']} — Three"))
    notes.judged(minted["path"], None)


def test_a_drafted_adoption_whose_name_states_a_number_is_old_by_the_document_that_stated_it(world):
    # refs: AC-594
    fifth = doc("fifth", 600)
    titled = REGISTRIES.replace('path = "docs/notes"\n',
                                'path = "docs/notes"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')
    notes = Notes(world, {"NOTE-1-first": doc("first", 390, kept=False, owner=True)}, registries=titled)
    assert notes.number("NOTE-1-first") == 1
    notes.land("NOTE-5-x", fifth)
    notes.commit("P")
    notes.declare()
    drafting(notes)
    notes.move("NOTE-5-x", "NOTE-5-y")
    notes.land("NOTE-5-y", doc("fifth", 600, take=1))
    notes.service.adopt([notes.at("NOTE-5-y")], False)
    notes.commit("drafted")
    notes.is_old("NOTE-5-y", fifth, "fifth", landed=False)
    before = notes.git("status", "--porcelain"), world.remote_refs(notes.repo, "refs/")
    for argv in (("draft", "stop", "--plan"), ("draft", "stop")):
        refused = world.tessr(notes.repo, *argv, "--json")
        assert refused.code == 1 and refused.error()["code"] == "E-ALLOC-LANDED", refused.out + refused.err
        assert (notes.git("status", "--porcelain"), world.remote_refs(notes.repo, "refs/")) == before


# -- The baseline moved ----------------------------------------------------------------------------------------------

def test_removing_the_shape_then_declaring_it_again_makes_every_entry_that_stands_old(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.move("loose", "m")
    now = doc("loose", 650, take=1)
    notes.land("m", now)
    notes.adopt("m")
    notes.judged("m", None, "default")
    for shape in ("", SHAPE):
        notes.declare(shape, "the shape declared again" if shape else "the shape removed")
        for name in ("NOTE-1", "a", "m"):
            notes.passes(name, "default")
    notes.is_old("m", now, "loose")


# -- What it lets pass -----------------------------------------------------------------------------------------------

def test_another_text_written_over_an_old_file_takes_its_room(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    for size in (600, 601):
        notes.land("NOTE-1", doc("other", size, kept=False))
        notes.judged("NOTE-1", ONE, "default")


def test_a_new_document_adopted_at_the_name_of_an_old_one_that_moved_takes_its_room(world):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.move("a", "z")
    notes.sync()
    notes.land("a", doc("other", 600, kept=False))
    assert notes.adopt("a") == 3
    for size in (600, 601):
        notes.land("a", doc("other", size, take=1, kept=False))
        notes.judged("a", TWO, "default")
    notes.is_old("z", TWO, "two")


# -- A branch and what it lands --------------------------------------------------------------------------------------

@pytest.mark.parametrize("landing", ["merge", "squash", "rebase"])
def test_a_branch_gives_the_findings_the_default_branch_gives_once_it_has_landed(world, landing):
    # refs: AC-draft-26e73e-2
    notes = notes_at_b(world)
    notes.git("checkout", "-q", "-b", "work")
    notes.delete("NOTE-1")
    notes.land("NOTE-1", doc("one", 601, take=1))
    notes.move("a", "z")
    notes.judged("NOTE-1", ONE)
    notes.passes("z")

    def shaped(tree: str) -> list[tuple[str, str]]:
        return sorted((error["code"], error["location"]) for error in notes.errors(tree))

    on_the_branch = shaped("staged")
    notes.git("checkout", "-q", "main")
    notes.write("../beside", "# Beside\n")
    notes.commit("a commit of its own on the default branch")
    if landing == "merge":
        notes.git("merge", "-q", "--no-ff", "--no-verify", "-m", "the branch", "work")
    elif landing == "squash":
        notes.git("merge", "-q", "--squash", "work")
        notes.commit("the branch, squashed")
    else:
        notes.git("checkout", "-q", "work")
        notes.git("rebase", "-q", "main")
        notes.git("checkout", "-q", "main")
        notes.git("merge", "-q", "--ff-only", "work")
    assert shaped("default") == on_the_branch, told(notes.errors("default"))
    notes.judged("NOTE-1", ONE, "default")
