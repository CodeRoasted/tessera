"""The cases in which `check` says nothing and a line cites the wrong section, each one stated by ADR-6.2: the state is
the same bytes as another one's, or is known to no file. Each is green here so that a change of it is seen."""

from __future__ import annotations

from support.pending import (ALPHA, BETA, GAMMA, NEW, TWO, Scene, at, bare, numbers_of)

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
SENTENCE = "See {} for the cache.\n"


def silent(scene: Scene, tree: str = "worktree") -> None:
    assert scene.found(tree) == []


def test_an_item_taken_back_after_the_fix_leaves_the_line_on_the_next_item(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    scene = Scene(world, {"notes.md": SENTENCE.format(at(1)), "list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.fix()
    scene.items(*START)
    silent(scene)
    assert not scene.fix()
    assert (scene.text("notes.md"), scene.text("list.md")) == (SENTENCE.format(at(2)), bare(2, 3))


def test_a_row_that_takes_the_bytes_of_a_row_taken_out_is_moved(world):
    # refs: ADR-6.2
    """The row of `Alpha.` is out, and a row for `New.` is added: the list reads as in `HEAD`."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 2))
    scene.fix()
    assert numbers_of(scene.text("list.md")) == (2, 3)
    silent(scene)


def test_a_row_out_and_one_added_at_the_last_repaired_address_reads_as_repaired(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    scene = Scene(world, {"list.md": bare(1, 2, 3)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(2, 3, 4))
    silent(scene)
    assert not scene.fix()


def test_the_refused_row_of_an_item_taken_out_passes_where_another_row_is_taken_out_too(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    """`Alpha.` and the row of `Beta.` are out, and `Alpha.`'s row stays: the bytes of `Beta.`'s repair."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(BETA, GAMMA)
    assert [one.line for one in scene.found()] == [3, 4]
    scene.write("list.md", bare(1))
    silent(scene)
    assert not scene.fix()


def test_an_answer_in_part_can_leave_an_added_row_that_reads_as_it_was(world):
    # refs: ADR-6.2
    """The rows mean `New.`, `Alpha.` and `Beta.`; `Alpha.`'s alone is answered."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 1, 2))
    assert len(scene.asked()) == 3
    scene.write("list.md", f"# List\n\n- {at(1)}\n- {at(2)}, answered\n- {at(2)}\n")
    scene.fix()
    assert numbers_of(scene.text("list.md")) == (2, 2, 3)
    silent(scene)


def test_an_answer_in_part_can_leave_an_added_row_that_reads_as_a_repair(world):
    # refs: ADR-6.2
    """A row is added for `Gamma.`, then `New.` is inserted. `Alpha.`'s row alone is answered: the rows 2 and 3 left,
    of `Beta.` and `Gamma.`, read as the two of `HEAD` repaired."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.write("list.md", bare(1, 2, 3))
    scene.items(*INSERTED)
    assert len(scene.asked()) == 3
    scene.write("list.md", f"# List\n\n- {at(2)}, answered\n- {at(2)}\n- {at(3)}\n")
    silent(scene)
    assert not scene.fix()


def test_a_row_written_before_an_item_moves_is_not_followed(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    """A row is added for `Gamma.`, then `New.` is inserted: `tessr fix` moves `Alpha.`'s row alone."""
    scene = Scene(world, {"list.md": bare(1)})
    scene.write("list.md", bare(1, 3))
    scene.items(*INSERTED)
    scene.fix()
    assert numbers_of(scene.text("list.md")) == (2, 3)
    silent(scene)


def test_a_row_written_stands_where_the_repair_would_write(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    """`New.` is inserted, a row is added for `Beta.`, and `tessr fix` is run; then `Two.` is inserted: the row of
    `Beta.` stands at the address of `Alpha.`."""
    scene = Scene(world, {"list.md": bare(1)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 3))
    scene.fix()
    assert numbers_of(scene.text("list.md")) == (2, 3)
    scene.items(TWO, *INSERTED)
    silent(scene)
    assert not scene.fix()


def test_two_items_exchanged_beside_a_row_repaired_by_hand_read_as_each_other_s_repair(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    scene = Scene(world, {"list.md": bare(1, 2, 3)})
    scene.items(BETA, ALPHA, NEW, GAMMA)
    scene.write("list.md", bare(1, 2, 4))
    silent(scene)
    assert not scene.fix()


def test_a_row_added_for_an_item_inserted_after_the_fix_takes_the_bytes_of_a_repaired_row(world):
    # refs: ADR-6.2
    """`tessr fix` has repaired both rows, `Two.` is inserted on top, and a row is added for it: the rows 1 and 2 are
    there as in `HEAD`, held by the rows of `Two.` and `Alpha.`."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.fix()
    scene.items(TWO, *INSERTED)
    scene.write("list.md", bare(1, *numbers_of(scene.text("list.md"))))
    scene.fix()
    assert numbers_of(scene.text("list.md")) == (3, 4, 3)
    silent(scene)


def test_a_line_written_before_the_item_moves_is_not_followed(world):
    # refs: ADR-6.2
    scene = Scene(world, {"notes.md": SENTENCE.format(at(1))})
    scene.write("notes.md", f"See {at(1)} for the whole cache.\n")
    scene.write("new.md", f"Written now: {at(1)}.\n")
    scene.items(*INSERTED)
    silent(scene)
    assert not scene.fix()


def test_a_question_on_a_line_with_no_other_alike_ends_once_committed_past_the_hook(world):
    # refs: ADR-6.2
    scene = Scene(world, {"notes.md": SENTENCE.format(at(1))})
    scene.items(NEW, TWO, *START)
    scene.write("notes.md", SENTENCE.format(at(2)))
    assert len(scene.asked()) == 1
    scene.commit("past the hook")
    silent(scene, "HEAD")
    silent(scene)


def test_a_repaired_row_and_an_added_one_that_git_merges_into_one_leave_one(world):
    # refs: ADR-6.2
    """One branch repairs the row 2 to 3, and the other adds the row 3 below it, for `Gamma.`: what git leaves to
    resolve already holds one row 3 for the two."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("checkout", "-q", "-b", "added")
    scene.write("list.md", bare(1, 2, 3))
    scene.commit("a row for Gamma")
    scene.git("checkout", "-q", "main")
    scene.items(ALPHA, NEW, BETA, GAMMA)
    scene.fix()
    assert scene.text("list.md") == bare(1, 3)
    scene.commit("New, and the repair")
    scene.world.git(scene.repo, "merge", "-q", "--no-edit", "added", check=False)
    assert scene.text("list.md").count(at(3)) == 1, "git kept both rows: the case proves nothing"
    scene.write("list.md", bare(1, 3))
    scene.commit("merged into one row")
    silent(scene, "HEAD")
