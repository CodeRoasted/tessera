"""What an earlier command left in the clone changes no answer on a pending change: a check made in between, on another
text or at another commit, with the Derived index kept or deleted, and a check made while git lacked a file's object."""

from __future__ import annotations

import pytest

from support.pending import ALPHA, BETA, FIX, GAMMA, NEW, RULES, Scene, at, bare, clones, unindexed

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
SENTENCE = "See {} for the cache.\n"
READS = (("check",), ("check", "--tree", "staged", "--json"), ("check", "--tree", "HEAD", "--json"),
         ("fix", "--plan", "--json"))


def said(scene: Scene) -> list[tuple[int, str, str]]:
    return [(done.code, done.out, done.err) for done in (scene.tessr(*argv) for argv in READS)]


def another_entry_for_a_while(scene: Scene) -> None:
    """The one line that cites the Entry cites another one while `check` runs, so that no line cites the Entry."""
    scene.items(*INSERTED)
    scene.write("notes.md", SENTENCE.format(at(2, entry=2)))
    assert scene.found() == []
    scene.write("notes.md", SENTENCE.format(at(1)))


def a_third_item_at_last(scene: Scene) -> None:
    another_entry_for_a_while(scene)
    scene.write("notes.md", SENTENCE.format(at(4)))


def the_file_away_for_a_while(scene: Scene) -> None:
    scene.items(*INSERTED)
    (scene.repo / "notes.md").unlink()
    assert scene.found() == []
    scene.write("notes.md", SENTENCE.format(at(1)))


def rows_out_for_a_while(scene: Scene) -> None:
    scene.items(*INSERTED)
    scene.write("notes.md", "# List\n")
    assert scene.found() == []
    scene.write("notes.md", bare(1, 2, 3))


def the_neighbour_s_bytes(scene: Scene) -> None:
    """One change by commit, each checked: `New.` and the repair, Beta's row out, `New.` taken back. The row 2 left is
    `Alpha.`'s, and blame gives it to the first commit, where it was `Beta.`'s."""
    scene.items(*INSERTED)
    scene.write("notes.md", bare(2, 3))
    scene.commit("New, and the repair")
    assert scene.found("HEAD") == []
    scene.write("notes.md", bare(2))
    scene.commit("the row of Beta out")
    assert scene.found("HEAD") == []
    scene.items(*START)
    scene.commit("New taken back")


def checked_where_nothing_cites(scene: Scene) -> None:
    """The same history, made while `check` runs only on another branch: that one holds each version of the items, and
    no file of it cites them."""
    scene.git("switch", "-q", "-c", "quiet")
    (scene.repo / "notes.md").unlink()
    for items in (INSERTED, START):
        scene.items(*items)
        scene.commit("no file cites the items")
        assert scene.found("HEAD") == scene.found() == []
    scene.git("switch", "-q", "main")
    scene.items(*INSERTED)
    scene.write("notes.md", bare(2, 3))
    scene.commit("New, and the repair")
    scene.write("notes.md", bare(2))
    scene.commit("the row of Beta out")
    scene.items(*START)
    scene.commit("New taken back")


STEPS = {
    "a line cites another Entry for a while": (SENTENCE.format(at(1)), another_entry_for_a_while, [(1, at(2), True)]),
    "then a third item": (SENTENCE.format(at(1)), a_third_item_at_last, [(1, at(2), False)]),
    "the file is away for a while": (SENTENCE.format(at(1)), the_file_away_for_a_while, [(1, at(2), True)]),
    "the rows are out for a while": (bare(1, 2), rows_out_for_a_while,
                                     [(line, "a line that tells", False) for line in (3, 4, 5)]),
    "each commit checked": (bare(1, 2), the_neighbour_s_bytes, [(3, at(1), True)]),
    "checked at another commit": (bare(1, 2), checked_where_nothing_cites, [(3, at(1), True)]),
}
"""The file in `HEAD`, the steps with a check in between, and what is said at the end: the line, what is expected there,
and whether `tessr fix` repairs it."""


@pytest.mark.parametrize("steps", STEPS)
def test_a_check_made_before_and_the_index_it_left_change_no_answer(world, steps):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-draft-8a5aff-1
    text, walk, owed = STEPS[steps]
    scene = Scene(world, {"notes.md": text})
    walk(scene)
    kept = said(scene)
    assert [(one.line, one.expected, one.next == FIX) for one in scene.found()] == owed, "with the index kept"
    unindexed(scene)
    assert said(scene) == kept, "with the index deleted"


LACKED = {"a version of the list": "notes.md", "a version of the items": RULES}


@pytest.mark.parametrize("lacked", LACKED)
def test_a_check_made_while_git_lacks_an_object_says_nothing_false_and_leaves_nothing_behind(world, lacked):
    # refs: ADR-6.2, RUL-draft-8a5aff-1
    """An older version that the row's history needs is gone from the clone, then is there again. While it is gone,
    `check` gives the same answer or none: never a green tree."""
    scene = Scene(world, {"notes.md": bare(1, 2)})
    the_neighbour_s_bytes(scene)
    truth = scene.found("HEAD")
    assert [(one.line, one.expected, one.next) for one in truth] == [(3, at(1), FIX)]
    blob = scene.git("rev-parse", f"HEAD~2:{LACKED[lacked]}")
    stored = scene.repo / ".git/objects" / blob[:2] / blob[2:]
    away = world.root / "away"
    unindexed(scene)
    stored.rename(away)
    while_gone = scene.tessr("check", "--tree", "HEAD", "--json")
    assert while_gone.code == 2 or (while_gone.code == 1 and [
        (error["location"], error["expected"]) for error in while_gone.json()["errors"]] == [
        (one.location, one.expected) for one in truth]), while_gone.out + while_gone.err
    scene.tessr("system", "engine", "stop")
    away.rename(stored)
    assert scene.found("HEAD") == truth


def test_a_partial_clone_gives_the_answer_of_a_whole_one(world):
    # refs: ADR-6.2, RUL-draft-8a5aff-1
    """A clone made with `--filter=blob:none` holds no older version of a file until git asks for it."""
    (whole,) = clones(world, {"notes.md": bare(1, 2)}, "whole", history=the_neighbour_s_bytes)
    truth = whole.found("HEAD")
    assert [(one.line, one.expected, one.next) for one in truth] == [(3, at(1), FIX)]
    remote = whole.git("remote", "get-url", "origin")
    world.git(world.root, "-C", remote, "config", "uploadpack.allowFilter", "true")
    part = world.root / "part"
    world.git(world.root, "clone", "-q", "--no-local", "--filter=blob:none", f"file://{remote}", str(part))
    lacks = world.git(part, "rev-list", "--objects", "--missing=print", "HEAD")
    assert "\n?" in lacks, "the clone holds every object: the case proves nothing"
    scene = Scene(world, repo=part)
    assert scene.found("HEAD") == truth
    unindexed(scene)
    assert scene.found("HEAD") == truth
