"""A Citation that `tessr fix` repaired, or left, in a change that is not committed yet: a second repair before the
commit follows it, sends no other line astray, and hides no question."""

from __future__ import annotations

import pytest

from support.pending import (ALPHA, BETA, BLUE, FIX, GAMMA, LONE, NEW, OTHERS, ROWS, TWO, Scene, at, bare, lines_of,
                             rules)

SHAPES = pytest.mark.parametrize("shape", ROWS)
ALONE = pytest.mark.parametrize("shape", LONE)


def moved_twice(world, shape: str, between=lambda scene: scene.fix()) -> tuple[Scene, str, str]:
    """A line of the shape, its item moved by an insertion, `between`, then moved by another one: the scene, the line's
    file, and the file's text with the address left out."""
    name, text = LONE[shape]
    scene = Scene(world, {name: text.format(at(1))})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    between(scene)
    assert scene.text(name) == text.format(at(2)), "the first repair"
    scene.items(NEW, TWO, ALPHA, BETA, GAMMA)
    return scene, name, text


@ALONE
def test_a_line_repaired_then_moved_again_is_asked_about_and_never_left_on_the_wrong_item(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene, name, text = moved_twice(world, shape)
    line = lines_of(scene.text(name), 2)
    for command in ("before the second fix", "after it"):
        found = scene.asked()
        assert [(one.file, one.line) for one in found] == [(name, *line)], command
        assert (found[0].expected, found[0].found) == (at(3), at(2)), command
        assert f'"{ALPHA}"' in found[0].message and f'"{TWO}"' in found[0].message, command
        assert not scene.fix(), "`tessr fix` wrote a line that it cannot place"
    assert scene.tessr("fix").code == 1
    assert scene.text(name) == text.format(at(2))


def by_hand(scene: Scene) -> None:
    scene.write("notes.md", LONE["sentence"][1].format(at(2)))


def staged(scene: Scene) -> None:
    scene.fix()
    scene.add()


@pytest.mark.parametrize("between", [by_hand, staged])
def test_a_first_repair_by_hand_or_staged_leads_to_the_same_question(world, between):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene, _, _ = moved_twice(world, "sentence", between)
    scene.add()
    for tree in ("staged", "worktree"):
        assert [one.location for one in scene.asked(tree)] == ["notes.md:1:5"], tree


def test_the_commit_hook_refuses_the_line_that_is_asked_about(world):
    # refs: AC-draft-e3d8c0-1
    scene, _, _ = moved_twice(world, "sentence")
    scene.add()
    hook = scene.tessr("system", "pre-commit")
    assert hook.code == 1 and "error[E-CITE-STALE]: notes.md:1:5" in hook.out, hook.out + hook.err


def test_a_commit_between_the_two_insertions_leaves_nothing_to_ask(world):
    # refs: AC-draft-e3d8c0-1
    scene, name, text = moved_twice(world, "sentence", lambda scene: (scene.fix(), scene.commit()))
    assert [(one.expected, one.next) for one in scene.found()] == [(at(3), FIX)]
    assert scene.fix()
    assert scene.text(name) == text.format(at(3))
    assert scene.found() == []


@SHAPES
@pytest.mark.parametrize("rows", [(1, 2), (1, 2, 3)], ids=["two rows", "three rows"])
def test_lines_alike_are_repaired_once_and_stay_repaired(world, shape, rows):
    # refs: AC-draft-e3d8c0-1, AC-55
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(*rows)})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    repaired = text(*(row + 1 for row in rows))
    for run in range(len(rows) + 1):
        scene.fix()
        assert scene.text(name) == repaired, f"run {run + 1} of `tessr fix`"
    assert scene.found() == []


@SHAPES
def test_lines_alike_stay_repaired_once_the_repair_is_committed(world, shape):
    # refs: AC-draft-e3d8c0-1, AC-55
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(1, 2)})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.fix()
    scene.commit("the insertion and its repair")
    assert scene.found("HEAD") == []
    assert not scene.fix()
    assert scene.text(name) == text(2, 3)


PAIR = "# List\n\n- {} with {}\n- {} with {}\n"


def test_rows_of_two_citations_each_are_repaired_once_and_stay_repaired(world):
    # refs: ADR-6.2, AC-55
    scene = Scene(world, {"list.md": PAIR.format(at(1), at(1, 2), at(2), at(2, 2))})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    for run in range(3):
        scene.fix()
        assert scene.text("list.md") == PAIR.format(at(2), at(1, 2), at(3), at(2, 2)), f"run {run + 1} of `tessr fix`"
    assert scene.found() == []


BOTH = {"sentence": ("notes.md", "See {} and {}.\n"), "row": ("list.md", "# List\n\n- {}, {}\n"),
        "cell": ("table.md", "| rule | other |\n|---|---|\n| {} | {} |\n"),
        "in a heading": ("parts.md", "# Parts\n\n## From {} to {}\n\nText.\n"),
        "data": ("config/rule.yaml", "rules: [{}, {}]\n")}


@pytest.mark.parametrize("shape", BOTH)
def test_the_question_beside_a_repaired_citation_is_still_asked(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    name, text = BOTH[shape]
    scene = Scene(world, {name: text.format(at(1), at(1, 2))})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write(OTHERS, rules("Another text.", BLUE, number=2))
    before = scene.found()
    assert [one.code for one in before] == ["E-CITE-STALE", "E-CITE-IDENTITY"]
    assert scene.fix()
    assert scene.text(name) == text.format(at(2), at(1, 2))
    after = scene.found()
    assert [(one.code, one.message, one.next) for one in after] == [
        ("E-CITE-IDENTITY", before[1].message, before[1].next)]
    assert not scene.fix()


def test_two_citations_of_one_line_are_each_asked_about(world):
    # refs: ADR-6.2
    text = "See {} and {}.\n"
    scene = Scene(world, {"notes.md": text.format(at(1), at(2))})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.fix()
    scene.items(NEW, TWO, ALPHA, BETA, GAMMA)
    assert not scene.fix()
    assert [(one.expected, one.found) for one in scene.asked()] == [(at(3), at(2)), (at(4), at(3))]


def test_two_lists_of_two_files_never_answer_for_each_other(world):
    # refs: ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2), "other.md": bare(1, 2, 3)})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write("other.md", bare(2, 3, 4))
    scene.fix()
    assert (scene.text("list.md"), scene.text("other.md")) == (bare(2, 3), bare(2, 3, 4))
    assert scene.found() == []
