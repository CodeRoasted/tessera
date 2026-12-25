"""A citing file renamed beside a pending change is the same file, whether its new name is staged, in the working tree
alone or committed; a file that git does not follow yet, or a copy, is a new one."""

from __future__ import annotations

import pytest

from support.pending import ALPHA, BETA, FIX, GAMMA, NEW, ROWS, TWO, Scene, at, bare, numbers_of

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
SHAPES = pytest.mark.parametrize("shape", ["list", "table", "data"])
WORDS = "write the address you mean and a word that no such line holds"


def staged(scene: Scene, old: str, new: str) -> None:
    scene.git("mv", old, new)


def in_the_working_tree(scene: Scene, old: str, new: str) -> None:
    """The index holds the old name's text, and the new name with no text."""
    (scene.repo / old).rename(scene.repo / new)
    scene.git("add", "-N", new)


WAYS = pytest.mark.parametrize("way", [staged, in_the_working_tree])


def other_name(name: str) -> str:
    stem, _, end = name.rpartition(".")
    return f"{stem}-2.{end}"


@SHAPES
@WAYS
def test_an_insertion_and_a_rename_in_one_change_are_repaired_once(world, shape, way):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    name, text = ROWS[shape]
    scene, new = Scene(world, {name: text(1, 2)}), other_name(name)
    scene.items(*INSERTED)
    way(scene, name, new)
    assert scene.fix() and scene.text(new) == text(2, 3)
    assert not scene.fix()
    assert scene.found() == []
    scene.add()
    assert scene.found("staged") == []
    scene.commit("an item inserted, the file renamed, the rows repaired")
    assert scene.found("HEAD") == []
    assert not scene.fix()
    scene.items(TWO, *INSERTED)
    assert scene.fix() and scene.text(new) == text(3, 4), "the rows are followed on"


@WAYS
def test_a_repaired_list_with_a_new_name_is_left_as_it_is(world, way):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    assert scene.fix()
    scene.commit("an item inserted, the rows repaired")
    way(scene, "list.md", "list-2.md")
    assert scene.found() == []
    assert not scene.fix()
    scene.commit("the file renamed")
    assert scene.found("HEAD") == []
    assert not scene.fix()
    assert numbers_of(scene.text("list-2.md")) == (2, 3)


@WAYS
def test_a_renamed_list_that_reads_two_ways_is_asked_about_before_and_after_its_commit(world, way):
    # refs: ADR-6.2, RUL-draft-8a5aff-1
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    way(scene, "list.md", "list-2.md")
    scene.write("list-2.md", bare(1, 2, 3))
    assert [(one.location, one.next) for one in scene.asked()] == [
        (f"list-2.md:{line}:3", f"on each of these 3 lines, {WORDS}") for line in (3, 4, 5)]
    assert not scene.fix()
    folded = scene.commit("past the hook")[:12]
    scene.git("mv", "list-2.md", "list-3.md")
    scene.commit("renamed once more")
    after = scene.asked("HEAD")
    assert [(one.location, one.next) for one in after] == [
        (f"list-3.md:{line}:3", f"on each of these 3 lines, {WORDS}, in a new commit") for line in (3, 4, 5)]
    assert all(f"commit {folded} " in one.message for one in after), "the commit that left the question is named"


def test_a_sentence_repaired_then_renamed_and_moved_again_is_asked_about(world):
    # refs: ADR-6.2, RUL-draft-8a5aff-1
    """The file holds enough text beside the sentence for git to follow its name."""
    scene = Scene(world, {"notes.md": f"See {at(1)} for the cache.\n\nThe cache is read first, then the disk.\n"})
    scene.items(*INSERTED)
    scene.fix()
    scene.git("mv", "notes.md", "cache.md")
    scene.items(NEW, TWO, *START)
    assert [(one.location, one.expected, one.found) for one in scene.asked()] == [("cache.md:1:5", at(3), at(2))]
    assert not scene.fix()


def test_a_file_moved_by_hand_is_new_until_git_is_told(world):
    # refs: ADR-6.2
    """Its rows mean what their addresses hold while it is untracked; once added, they are the rows of `HEAD`."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    (scene.repo / "list.md").rename(scene.repo / "list-2.md")
    assert scene.found() == []
    assert not scene.fix()
    scene.add()
    assert [(one.location, one.next) for one in scene.found()] == [("list-2.md:3:3", FIX), ("list-2.md:4:3", FIX)]
    assert scene.fix() and numbers_of(scene.text("list-2.md")) == (2, 3)


def test_a_copy_is_a_new_file_beside_the_one_it_was_made_from(world):
    # refs: ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("copy.md", bare(1, 2))
    scene.add()
    assert [one.location for one in scene.found("staged")] == ["list.md:3:3", "list.md:4:3"]
    scene.fix()
    assert (numbers_of(scene.text("list.md")), numbers_of(scene.text("copy.md"))) == ((2, 3), (1, 2))
    assert scene.found() == []


@WAYS
def test_two_files_renamed_together_each_keep_their_own_rows(world, way):
    # refs: ADR-6.2
    """The rows of one were repaired, and those of the other were not."""
    texts = {name: "".join(f"{name} speaks of matter {line}.\n" for line in range(12)) for name in ("one.md", "two.md")}
    scene = Scene(world, {name: bare(1, 2) + text for name, text in texts.items()})
    scene.items(*INSERTED)
    for name, new in (("one.md", "a.md"), ("two.md", "b.md")):
        way(scene, name, new)
    scene.write("b.md", bare(2, 3) + texts["two.md"])
    assert [(one.location, one.expected) for one in scene.found()] == [("a.md:3:3", at(2)), ("a.md:4:3", at(3))]
    scene.fix()
    assert (scene.text("a.md"), scene.text("b.md")) == (bare(2, 3) + texts["one.md"], bare(2, 3) + texts["two.md"])
    assert scene.found() == []
    assert not scene.fix()


@pytest.mark.parametrize("setting", [("diff.renames", "false"), ("diff.renameLimit", "1"), ("status.renames", "false")],
                         ids=" ".join)
def test_no_git_setting_of_the_user_changes_what_a_renamed_file_is(world, setting):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Three files renamed with a repaired row in each, so that a limit of one file would follow none of them."""
    names = ("list.md", "list-b.md", "list-c.md")
    scene = Scene(world, {name: f"The file {name}.\n\n{bare(1, 2)}" for name in names})
    scene.git("config", *setting)
    scene.items(*INSERTED)
    for name in names:
        staged(scene, name, other_name(name))
    assert scene.fix()
    assert {numbers_of(scene.text(other_name(name))) for name in names} == {(2, 3)}
    assert not scene.fix()
    scene.add()
    assert scene.found() == scene.found("staged") == []
    scene.commit("an item inserted, three files renamed, their rows repaired")
    assert scene.found("HEAD") == []
    for name in names:
        staged(scene, other_name(name), name)
    assert scene.found() == scene.found("staged") == []
    assert not scene.fix()
