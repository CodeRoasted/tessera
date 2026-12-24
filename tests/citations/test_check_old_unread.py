"""A document that stood in the Registry's storage at the baseline and that its configuration left out there: under an
`exclude` pattern, or no candidate of a `"named"` storage. Nobody edited it, so once it is adopted no rule of the shape
refuses it (ADR-21.2: the shape compares it with each document the storage held, "an Entry's or not").

P holds `OLD`, 600 bytes, at one path, and NOTE-1, an Entry. B declares the shape. Then the file is moved with `git mv`,
or the configuration changes, or both, and the file is adopted."""

from __future__ import annotations

import pytest

from support.oldnotes import REGISTRIES, Notes, doc, one_letter_changed

OLD, ONE = doc("old", 600), doc("one", 600)
ARCHIVED, ARCHIVED_NAMED = "docs/notes/archive/old.md", "docs/notes/archive/NOTE-50.md"
TARGET = "docs/notes/NOTE-50.md"
PLAIN = "docs/notes/old.txt"
EXCLUDE = 'exclude = ["archive/**"]'
NAMED, ALL = 'candidates = "named"', 'candidates = "all"'


def configured(*lines: str) -> str:
    """The configuration whose storage also holds `lines`."""
    path = 'path = "docs/notes"\n'
    assert REGISTRIES.count(path) == 1
    return REGISTRIES.replace(path, path + "".join(f"{line}\n" for line in lines))


def adopted(world, at: str, before: tuple[str, ...], after: tuple[str, ...] | None = None, to: str | None = None,
            edit=lambda text: text) -> tuple[Notes, str]:
    """`OLD` at `at` in P and B, whose storage holds the lines `before`; then the lines `after`, the move to `to`, the
    edit and the adoption. The path it ends at."""
    notes = Notes(world, {"NOTE-1": ONE, at: OLD}, registries=configured(*before))
    assert notes.number("NOTE-1") == 1
    p = notes.commit("P")
    notes.declare()
    assert notes.service.check("default", False, None)["baselines"] == {"notes": p}
    if after is not None:
        notes.registries = configured(*after)
        notes.declare(message="the storage reads other files")
    if to is not None:
        notes.move(at, to)
    end = to or at
    notes.land(end, edit(OLD))
    notes.service.adopt([end], False)
    notes.commit("adopted")
    return notes, end


UNREAD = {
    "named-exclude, moved": (ARCHIVED, (NAMED, EXCLUDE), None, TARGET),
    "named-exclude, its name a template's, moved": (ARCHIVED_NAMED, (NAMED, EXCLUDE), None, TARGET),
    "named-exclude, exclude removed, moved": (ARCHIVED, (NAMED, EXCLUDE), (NAMED,), TARGET),
    "named-exclude, all now, in place": (ARCHIVED, (NAMED, EXCLUDE), (ALL,), None),
    "named-exclude, included now, in place": (ARCHIVED, (NAMED, EXCLUDE), (NAMED, 'include = ["archive/old.md"]'), None),
}
READ = {
    "all-exclude, moved": (ARCHIVED, (ALL, EXCLUDE), None, TARGET),
    "all-exclude, exclude removed, in place": (ARCHIVED, (ALL, EXCLUDE), (ALL,), None),
    "named, moved": (ARCHIVED, (NAMED,), None, TARGET),
    "named, all now, in place": (ARCHIVED, (NAMED,), (ALL,), None),
}


@pytest.mark.parametrize("case", [*UNREAD, *READ])
def test_a_document_the_storage_held_passes_unedited_whatever_the_configuration_read_there(world, case):
    # refs: AC-draft-26e73e-2
    notes, end = adopted(world, *{**UNREAD, **READ}[case])
    notes.passes(end)
    notes.passes(end, "default")


@pytest.mark.parametrize("case", ["named-exclude, moved", "named-exclude, exclude removed, moved", "all-exclude, moved"])
def test_the_same_document_moved_and_edited_before_its_adoption_is_new(world, case):
    # refs: AC-draft-26e73e-2
    notes, end = adopted(world, *{**UNREAD, **READ}[case], edit=one_letter_changed)
    notes.judged(end, None, "default")


@pytest.mark.parametrize("case", ["named-exclude, moved", "named-exclude, all now, in place"], ids=["text", "place"])
def test_an_entry_is_not_old_by_the_text_or_the_place_of_a_document_an_exclude_left_out(world, case):
    # refs: AC-draft-26e73e-2
    """What the Ledger records of the Entry is, at B, the text of the document left out, or its place alone: adopted as
    it was where it moved, then edited; or edited where it stands, then adopted."""
    by_place = UNREAD[case][3] is None
    notes, end = adopted(world, *UNREAD[case], edit=one_letter_changed if by_place else lambda text: text)
    if not by_place:
        notes.passes(end, "default")
        notes.land(end, one_letter_changed(OLD))
    notes.judged(end, None, "default")


def test_a_file_that_is_not_markdown_was_no_document_of_the_storage(world):
    # refs: AC-draft-26e73e-2
    """Every `.md` file under the storage path is a candidate (ADR-5.2), and no other is."""
    notes, end = adopted(world, PLAIN, (ALL,), to=TARGET)
    notes.judged(end, None, "default")


@pytest.mark.parametrize("lines", [(NAMED, EXCLUDE), (ALL,)], ids=["named-exclude", "all"])
def test_a_document_that_stood_outside_the_storage_is_new_though_nobody_edited_it(world, lines):
    # refs: AC-draft-26e73e-2
    notes, end = adopted(world, "docs/other/old.md", lines, to=TARGET)
    notes.judged(end, None, "default")
