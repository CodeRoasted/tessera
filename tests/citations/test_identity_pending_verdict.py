"""The judge's cases of a pending change (ADR-6.2): a citing file renamed since `HEAD`, and a merge whose two sides hold
the same bytes and mean two items. Each author here makes one change by commit, with `tessr fix`."""

from __future__ import annotations

import pytest

from support.pending import ALPHA, BETA, DOCUMENTS, GAMMA, NEW, ROWS, RULES, Scene, at, bare, built, numbers_of, sentences
from support.world import FORMS_REGISTRIES, local_repo_with

LONG = "".join(f"\nLine {place} of the text that follows the list.\n" for place in range(12))


def verdicts(scene: Scene, tree: str) -> list[tuple[str, str, bool]]:
    return [(one.code, one.location, one.asks) for one in scene.found(tree)]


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


def sides(world, first: str, text) -> Scene:
    """A merge in progress of `main` and `side`, `first` the branch it is made on. The rows are the same bytes on both: on
    `main` they were never touched, and `side` repaired them after an insertion, then chose the new item for the first."""
    rows = (1,) if text is sentences else (1, 2)
    scene = Scene(world, {"list.md": text(*rows), "other.md": "One.\n"})
    scene.git("switch", "-q", "-c", "side")
    scene.items(NEW, ALPHA, BETA, GAMMA)
    assert scene.fix()
    scene.commit("an item inserted, the rows repaired")
    scene.write("list.md", text(*rows))
    assert scene.found() == []
    scene.commit("the rows now cite the new item and the one below")
    scene.git("switch", "-q", "main")
    scene.write("other.md", "Two.\n")
    scene.commit("another file")
    scene.git("switch", "-q", first)
    scene.git("merge", "-q", "--no-ff", "--no-commit", "side" if first == "main" else "main")
    assert numbers_of(scene.text("list.md")) == rows
    return scene


@pytest.mark.parametrize("first", ["main", "side"])
@pytest.mark.parametrize("text", [sentences, bare], ids=["sentence", "list"])
def test_fix_moves_no_row_whose_bytes_two_sides_of_a_merge_mean_otherwise(world, text, first):
    # refs: ADR-6.2, RUL-draft-8a5aff-1
    scene = sides(world, first, text)
    during = verdicts(scene, "staged")
    assert all(asks for _, _, asks in during)
    assert not scene.fix()
    scene.git("commit", "-q", "-m", "the merge")
    assert verdicts(scene, "HEAD") == during
    assert not scene.fix()


@pytest.mark.parametrize("first", ["main", "side"])
def test_two_rows_of_a_merge_with_the_same_bytes_are_asked_about_together(world, first):
    # refs: ADR-6.2, RUL-draft-8a5aff-1
    """`main` takes `Alpha.` out with its row and repairs Beta's; `side` adds a second row for `Alpha.`. The author keeps
    the added row above Beta's: each is a 1, and nothing tells which is which."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("switch", "-q", "-c", "side")
    scene.write("list.md", bare(1, 1, 2))
    scene.commit("a second row for the first item")
    scene.git("switch", "-q", "main")
    scene.items(BETA, GAMMA)
    scene.write("list.md", bare(1))
    assert scene.found() == []
    scene.commit("the first item out with its row, the other repaired")
    scene.git("switch", "-q", first)
    scene.world.git(scene.repo, "merge", "--no-ff", "--no-commit", "side" if first == "main" else "main", check=False)
    scene.items(BETA, GAMMA)
    scene.write("list.md", bare(1, 1))
    scene.add()
    assert [(one.line, one.asks) for one in scene.found("staged")] == [(3, True), (4, True)]


def merging(world, first: str, main: tuple[int, ...], side: tuple[tuple[str, ...], tuple[int, ...]]) -> Scene:
    """A merge in progress on `first`: `main` inserts `New.` above the items of rows 1, 2 and repairs them to `main`;
    `side` holds the items and the rows of `side`. The caller writes the merged files."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("switch", "-q", "-c", "side")
    scene.items(*side[0])
    scene.write("list.md", bare(*side[1]))
    assert scene.found() == [], "the side's one change, repaired"
    scene.commit("the side's change")
    scene.git("switch", "-q", "main")
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write("list.md", bare(*main))
    assert scene.found() == [], "an item inserted on main, repaired"
    scene.commit("an item inserted")
    scene.git("switch", "-q", first)
    scene.world.git(scene.repo, "merge", "--no-ff", "--no-commit", "side" if first == "main" else "main", check=False)
    return scene


@pytest.mark.parametrize("first", ["main", "side"])
def test_a_row_taken_out_on_one_side_leaves_the_other_repaired_row_where_it_is(world, first):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The author keeps Alpha's row, which `main` repaired to 2, and Beta's is out: right in the merge, as in its commit."""
    scene = merging(world, first, (2, 3), ((ALPHA, BETA, GAMMA), (1,)))
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write("list.md", bare(2))
    scene.add()
    assert scene.found("staged") == []
    assert not scene.fix()
    scene.git("commit", "-q", "-m", "the merge")
    assert scene.found("HEAD") == []


@pytest.mark.parametrize("first", ["main", "side"])
def test_no_repair_of_a_merge_moves_a_row_that_each_side_repaired(world, first):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-draft-8a5aff-1
    """Each side inserts an item on top and repairs the rows; the author writes the right rows, 3 and 4. Whatever is asked,
    before the commit or after it, nothing offers to move a right row."""
    scene = merging(world, first, (2, 3), (("Two.", ALPHA, BETA, GAMMA), (2, 3)))
    scene.items(NEW, "Two.", ALPHA, BETA, GAMMA)
    scene.write("list.md", bare(3, 4))
    scene.add()
    assert all(one.asks for one in scene.found("staged"))
    assert not scene.fix()
    scene.git("commit", "-q", "--no-verify", "-m", "the merge")
    assert all(one.asks for one in scene.found("HEAD"))
    assert not scene.fix()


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
