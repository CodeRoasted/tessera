"""A merge read against each of its parents (ADR-6.2) where the history has another shape than two whole branches: three
parents, a clone that lacks one side, and a side that adopts the documents."""

from __future__ import annotations

import itertools

import pytest

from support.pending import (ALPHA, BETA, DOCUMENTS, GAMMA, NEW, RULES, TWO, Scene, at, bare, clones, numbers_of,
                             rules)
from support.world import FORMS_REGISTRIES, write_lf
from tessr.registries.ledger import fetch_refspecs

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
BOTH = (NEW, TWO, *START)
CACHE = "See {} for the cache.\n"


def branch(scene: Scene, name: str, *steps: tuple[tuple[str, ...], int]) -> str:
    """A branch of `main` whose commits hold the items and the number of the one line; its last commit."""
    scene.git("switch", "-q", "-c", name, "main")
    for items, number in steps:
        scene.items(*items)
        scene.write("notes.md", CACHE.format(at(number)))
        assert scene.found() == [], f"{name} is red before any merge"
        scene.commit(f"{name}: {number}")
    return scene.git("rev-parse", "HEAD")


SIDES = {
    "two of three mean another item": ((((TWO, *START), 3),), ((INSERTED, 3), (INSERTED, 2)), 3, ["asked"]),
    "one of three moved the item": ((((TWO, *START), 3),), ((INSERTED, 3),), 4, []),
    "no side has repaired the line for both items": ((((TWO, *START), 3),), ((INSERTED, 3),), 3, [4]),
}
"""Two branches beside a third that changes another file, the number that the merge writes, and what is owed to it."""


@pytest.mark.parametrize("why", SIDES)
def test_a_merge_of_three_reads_the_same_whatever_the_order_of_its_parents(world, why):
    # refs: ADR-6.2
    one, two, number, owed = SIDES[why]
    scene = Scene(world, {"notes.md": CACHE.format(at(2))})
    tips = [branch(scene, "one", *one), branch(scene, "two", *two)]
    scene.git("switch", "-q", "main")
    scene.write("other.md", "A file that cites nothing.\n")
    tips.append(scene.commit("another file"))
    scene.items(*BOTH)
    scene.write("notes.md", CACHE.format(at(number)))
    scene.add()
    tree, inside = scene.git("write-tree"), scene.repo / ".git"
    for parents in itertools.permutations(tips):
        scene.git("reset", "-q", "--soft", parents[0])
        write_lf(inside / "MERGE_HEAD", "".join(f"{tip}\n" for tip in parents[1:]))
        assert [found.verdict for found in scene.found("staged")] == owed, f"staged on {parents[0]}"
        (inside / "MERGE_HEAD").unlink()
        merged = scene.git("commit-tree", tree, "-m", "three branches",
                           *(word for parent in parents for word in ("-p", parent)))
        scene.git("reset", "-q", "--soft", merged)
        assert [found.verdict for found in scene.found("HEAD")] == owed, f"committed on {parents[0]}"


def test_a_clone_that_lacks_one_side_of_a_merge_judges_nothing_and_moves_nothing(world):
    # refs: ADR-6.2, UGD-8.3.2.7
    """The line that git merged is right for the side that chose it. A clone that lacks that choice must not follow the
    other side's repair."""
    def history(seed: Scene) -> None:
        branch(seed, "side", ((TWO, *START), 3))
        seed.git("switch", "-q", "main")
        for number in (3, 2):
            seed.items(*INSERTED)
            seed.write("notes.md", CACHE.format(at(number)))
            seed.commit(f"main: {number}")
        seed.world.git(seed.repo, "merge", "--no-ff", "--no-commit", "side", check=False)
        seed.items(*BOTH)
        assert seed.text("notes.md") == CACHE.format(at(3)), "git merged otherwise: the scene proves nothing"
        seed.add()
        seed.git("commit", "-q", "--no-verify", "-m", "merged")

    (whole,) = clones(world, {"notes.md": CACHE.format(at(2))}, "whole", history=history)
    remote = whole.git("remote", "get-url", "origin")
    for depth in (1, 2):
        cut = Scene(world, repo=world.root / f"depth-{depth}")
        world.git(world.root, "clone", "-q", "--depth", str(depth), f"file://{remote}", str(cut.repo))
        cut.git("fetch", "-q", "origin", *fetch_refspecs("origin"))
        for tree in ("HEAD", "worktree"):
            said = cut.tessr("check", "--tree", tree, "--json")
            assert (said.code, [error["code"] for error in said.json()["errors"]]) == (2, ["E-CHECK-SHALLOW"]), tree
        before = cut.contents()
        cut.tessr("fix")
        assert cut.contents() == before, "`tessr fix` moved a line that it cannot judge"
        cut.git("fetch", "-q", "--unshallow", "origin")
        assert [found.verdict for found in cut.found("HEAD")] == [found.verdict for found in whole.found("HEAD")]


def adopting(world, onto: str) -> Scene:
    """`main` declares the registry, inserts an item and repairs the rows; `work` parted before the declaration, and adds
    a row by the old numbers. Their merge is in progress on `onto`, its items in place."""
    start, stop = FORMS_REGISTRIES.index("[registries.dec]"), FORMS_REGISTRIES.index("[registries.spec]")
    repo = world.repo("repo")
    world.write_config(repo, FORMS_REGISTRIES[:start] + FORMS_REGISTRIES[stop:], remote="")
    scene = Scene(world, repo=repo)
    scene.write(RULES, rules(*START))
    scene.write("list.md", bare(1, 2))
    scene.commit("documents that no registry declares")
    scene.git("switch", "-q", "-c", "work")
    scene.write("list.md", bare(1, 2, 3))
    scene.commit("a row, by the old numbers")
    scene.git("switch", "-q", "main")
    world.write_config(repo, FORMS_REGISTRIES, remote="")
    scene.commit("the registry declared")
    for step in (("setup", "converge", "--json"), ("adopt", DOCUMENTS, "--json")):
        done = scene.tessr(*step)
        assert done.code == 0, done.out + done.err
    scene.items(*INSERTED)
    assert scene.fix() and numbers_of(scene.text("list.md")) == (2, 3)
    scene.commit("an item inserted, the rows repaired")
    scene.git("switch", "-q", onto)
    world.git(repo, "merge", "--no-ff", "--no-commit", "work" if onto == "main" else "main", check=False)
    scene.items(*INSERTED)
    return scene


def said(scene: Scene, tree: str) -> list[object]:
    done = scene.tessr("check", "--tree", tree, "--json")
    assert done.code in (0, 1) and "errors" in done.json(), f"`check` broke on {tree}: {done.out}"
    return [found.verdict for found in scene.found(tree)]


@pytest.mark.parametrize("onto", ["main", "work"])
def test_a_side_that_adopts_the_documents_is_judged_from_there(world, onto):
    # refs: ADR-6.2, UGD-8.3.2.6
    """Nothing written before the declaration counts against a row: rows all right are left so, and a row added there by
    the old numbers is never refused nor moved. The merge in progress on the older branch says nothing of it; the commit
    asks about it, whichever branch it was made on."""
    scene = adopting(world, onto)
    scene.write("list.md", bare(2, 3, 3))
    scene.add()
    assert said(scene, "staged") == ([] if onto == "work" else ["asked", "asked"])
    assert not scene.fix()
    in_progress = (scene.repo / ".git" / "MERGE_HEAD").read_bytes()
    scene.git("commit", "-q", "--no-verify", "-m", "merged by the old numbers")
    assert said(scene, "HEAD") == ["asked", "asked"]
    assert not scene.fix()
    scene.git("reset", "-q", "--soft", "HEAD~1")
    (scene.repo / ".git" / "MERGE_HEAD").write_bytes(in_progress)
    scene.write("list.md", bare(2, 3, 4))
    scene.add()
    assert said(scene, "staged") == []
    assert not scene.fix()
    scene.git("commit", "-q", "--no-verify", "-m", "merged")
    assert said(scene, "HEAD") == []
    assert not scene.fix()


@pytest.mark.parametrize("rows", [(2, 3, 3), (1, 2)], ids=["both rows 3", "the old rows whole"])
def test_a_row_by_the_old_numbers_is_asked_about_where_the_adopting_side_merges_it(world, rows):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """`work` wrote 3 for `Gamma.`, which is at 4 now, and `main` holds 3 for `Beta.`: one of the two rows 3 is wrong. The
    rows 1, 2 are the old ones of both items that `main` repaired."""
    scene = adopting(world, "main")
    scene.write("list.md", bare(*rows))
    scene.add()
    assert said(scene, "staged") == ["asked", "asked"]
    scene.git("commit", "-q", "--no-verify", "-m", "merged")
    assert said(scene, "HEAD") == ["asked", "asked"]
