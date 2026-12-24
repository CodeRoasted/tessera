"""What the reading of a pending change costs, in git processes (ADR-6.2): nothing where the tree is its commit and no
Citation is refused, and the history of a file only where one of its lines alike is refused."""

from __future__ import annotations

from collections import Counter

import pytest

from support.pending import ALPHA, BETA, GAMMA, NEW, ROWS, Scene, at
from support.recording_git import recorded, recording, subcommand_at
from support.world import index_root, removed


def counted(scene: Scene, *argv: str) -> Counter:
    """The git processes of `argv`, by subcommand, in an engine of its own that finds no Derived index."""
    scene.tessr("system", "engine", "stop")
    removed(index_root(scene.repo))
    env, log = recording(scene.world, f"recording-{len(list(scene.world.root.glob('recording-*')))}")
    done = scene.tessr(*argv, env=env)
    assert done.code == 0, done.out + done.err
    commands = [argv_[at_] for argv_ in recorded(log) if (at_ := subcommand_at(argv_)) is not None]
    assert commands, "the recording git was never run"
    scene.tessr("system", "engine", "stop")
    return Counter(commands)


def citing(world) -> Scene:
    """Every shape of lines alike, and a sentence, committed; then other commits on the same files."""
    files = {name: text(1, 2, 3) for name, text in ROWS.values()}
    scene = Scene(world, {**files, "one.md": f"See {at(1)} for the cache.\n"})
    for turn in range(3):
        for name, text in files.items():
            scene.write(name, text + f"\n# turn {turn}\n")
        scene.commit(f"turn {turn}")
    return scene


COLD = {("check", "--tree", "HEAD"): 30, ("check",): 39}
"""The git processes of each command before the rule existed, on this scene: counted on acf6caae, on Linux, the same
twice, each engine started for its count. The rule may cost no more."""


@pytest.mark.parametrize("argv", COLD, ids=" ".join)
def test_a_tree_equal_to_its_commit_with_nothing_refused_costs_what_it_did(world, argv):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    count = counted(citing(world), *argv)
    assert sum(count.values()) <= COLD[argv], dict(count)


def test_an_item_added_below_the_cited_ones_costs_no_more_on_its_commit(world):
    # refs: AC-draft-e3d8c0-1
    scene = citing(world)
    scene.items(ALPHA, BETA, GAMMA, NEW)
    scene.commit("an item that moves none")
    argv = ("check", "--tree", "HEAD")
    count = counted(scene, *argv)
    assert sum(count.values()) <= COLD[argv], dict(count)


def test_the_history_of_a_file_is_read_only_where_one_of_its_lines_alike_is_refused(world):
    # refs: ADR-6.2
    """A repaired list, which blame refuses, costs the same whatever other citing files went through meanwhile."""
    argv, counts = ("check", "--tree", "HEAD"), []
    scene = citing(world)
    scene.write("list.md", ROWS["list"][1](1, 2))
    scene.commit("a list of two rows")
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.fix()
    scene.commit("New, and the repair")
    for turns in (0, 8):
        for turn in range(turns):
            scene.write("one.md", f"See {at(2)} for the cache.\n\nTurn {turn}.\n")
            scene.commit(f"another file, {turn}")
        counts.append(sum(counted(scene, *argv).values()))
    assert counts[0] == counts[1]
