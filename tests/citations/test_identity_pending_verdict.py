"""The judge's cases of a pending change (ADR-6.2): a citing file renamed since `HEAD`, a row that blame gives to its
neighbour, and a line that cites another Entry for a while. The merges are in `test_identity_pending_merges`."""

from __future__ import annotations

import pytest

from support.pending import ALPHA, BETA, DOCUMENTS, GAMMA, NEW, ROWS, RULES, Scene, at, bare, built, numbers_of
from support.world import FORMS_REGISTRIES, local_repo_with

LONG = "".join(f"\nLine {place} of the text that follows the list.\n" for place in range(12))


@pytest.mark.parametrize("shape", ["list", "table", "data"])
def test_a_repaired_list_renamed_in_its_own_commit_is_left_as_it_is(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UG-8.4
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(1, 2)})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    assert scene.fix() and numbers_of(scene.text(name)) == (2, 3)
    scene.commit("an item inserted, the rows repaired")
    renamed = f"{name.rpartition('.')[0]}-2.{name.rpartition('.')[2]}"
    scene.git("mv", name, renamed)
    assert scene.found() == []
    assert scene.found("staged") == []
    assert not scene.fix()
    assert numbers_of(scene.text(renamed)) == (2, 3)


def test_a_list_never_repaired_can_be_renamed(world):
    # refs: ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("mv", "list.md", "list-2.md")
    assert scene.found() == scene.found("staged") == []
    assert not scene.fix()


def test_fix_run_again_changes_no_file_beside_a_rename(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, ADR-26.2.2
    scene = Scene(world, {"list.md": bare(1, 2) + LONG})
    scene.git("mv", "list.md", "list-2.md")
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.add()
    scene.fix()
    once = scene.text("list-2.md")
    assert not scene.fix()
    assert scene.text("list-2.md") == once


def under_an_accent(*items: str) -> str:
    return "# DEC-1 — Rules 1\n\n## Решение\n\n" + "".join(f"- {item}\n" for item in items)


def test_a_row_that_blame_gives_to_its_neighbour_is_read_by_its_history_under_a_non_ascii_address(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.1.5
    """From rows 1, 2: an item inserted and the rows repaired, 2, 3; the row 3 taken out; the item taken back."""
    def rows(*numbers: int) -> str:
        return "# List\n\n" + "".join(f"- DEC-1.решение.{number}\n" for number in numbers)

    unicode = FORMS_REGISTRIES.replace('[project]\n', '[project]\nslugs = "unicode"\n', 1)
    assert "unicode" in unicode
    repo = local_repo_with(world, {RULES: under_an_accent(ALPHA, BETA, GAMMA)}, registries=unicode, adopt=(DOCUMENTS,))
    scene = Scene(world, {"list.md": rows(1, 2)}, repo=repo)
    scene.write(RULES, under_an_accent(NEW, ALPHA, BETA, GAMMA))
    assert scene.fix() and scene.text("list.md") == rows(2, 3)
    scene.commit("an item inserted, the rows repaired")
    scene.write("list.md", rows(2))
    scene.commit("Beta's row out")
    assert scene.found("HEAD") == []
    scene.write(RULES, under_an_accent(ALPHA, BETA, GAMMA))
    assert scene.fix() and scene.text("list.md") == rows(1)


@pytest.mark.parametrize("written, asked", [(at(2, entry=2), []), (at(4), [True])], ids=["another Entry", "the same one"])
def test_only_another_section_of_the_same_entry_is_asked_about(world, written, asked):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"notes.md": f"See {at(1)} for the cache.\n"})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write("notes.md", f"See {written} for the cache.\n")
    assert [one.asks for one in scene.found()] == asked


@pytest.mark.parametrize("then", [at(1), at(4)], ids=["as in HEAD", "a third section"])
def test_a_check_in_between_changes_no_later_answer(world, then):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-draft-8a5aff-1
    """An item is inserted, and the one line that cites the Entry cites another one for a while. `check` runs there, or
    not; then the line cites the first Entry again."""
    answers = []
    for between in (False, True):
        scene = Scene(world, {"notes.md": f"See {at(1)} for the cache.\n"}, repo=built(world, f"repo-{between}"))
        scene.items(NEW, ALPHA, BETA, GAMMA)
        scene.write("notes.md", f"See {at(2, entry=2)} for the cache.\n")
        if between:
            assert scene.found() == []
        scene.write("notes.md", f"See {then} for the cache.\n")
        answers.append([(one.code, one.message, one.next) for one in scene.found()])
    assert len(answers[0]) == 1
    assert answers[0] == answers[1]
