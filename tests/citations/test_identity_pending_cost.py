"""What the reading of lines alike costs, in git processes (ADR-6.2): a fixed few, however long the history is."""

from __future__ import annotations

from collections import Counter

import pytest

from support.pending import ALPHA, BETA, GAMMA, NEW, ROWS, Scene, at, bare, built
from support.recording_git import recorded, recording, subcommand_at
from support.world import index_root, removed

CHECK = ("check", "--tree", "HEAD")


def counted(scene: Scene) -> Counter:
    """The git processes of `check --tree HEAD`, by subcommand, in an engine of its own."""
    env, log = recording(scene.world, f"recording-{len(list(scene.world.root.glob('recording-*')))}")
    done = scene.tessr(*CHECK, env=env)
    assert done.code == 0, done.out + done.err
    commands = [argv[place] for argv in recorded(log) if (place := subcommand_at(argv)) is not None]
    assert commands, "the recording git was never run"
    scene.tessr("system", "engine", "stop")
    return Counter(commands)


def citing(world, commits: int) -> Scene:
    """Every shape of lines alike, and a sentence, committed; then `commits` commits, each of which changes every citing
    file and the Entry that they cite, and moves no item cited."""
    files = {name: text(1, 2, 3) for name, text in ROWS.values()}
    scene = Scene(world, {**files, "one.md": f"See {at(1)} for the cache.\n"})
    for turn in range(commits):
        for name, text in files.items():
            scene.write(name, text + f"\n# turn {turn}\n")
        scene.items(ALPHA, BETA, GAMMA, f"Turn {turn}.")
        scene.commit(f"turn {turn}")
    return scene


FIRST, AGAIN = 30, 20
"""The git processes before the rule, on this scene: of the first check of a clone, and of the same check again. Counted
on acf6caae, on Linux, the same with 4 commits and with 200."""


@pytest.mark.parametrize("commits", [4, 200])
def test_a_check_of_a_commit_with_no_finding_costs_a_fixed_few_more(world, commits):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = citing(world, commits)
    scene.tessr("system", "engine", "stop")
    removed(index_root(scene.repo))
    first, again = counted(scene), counted(scene)
    assert sum(first.values()) <= FIRST + 3, dict(first)
    assert sum(again.values()) <= AGAIN + 1, dict(again)


def test_a_check_run_again_costs_no_git_process_for_each_list_repaired_once(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """An item inserted above the rows and the repair, in one commit; green since."""
    costs = []
    for lists in (2, 8):
        scene = Scene(world, {f"list-{place}.md": bare(1, 2) for place in range(lists)}, repo=built(world, f"repo-{lists}"))
        scene.items(NEW, ALPHA, BETA, GAMMA)
        assert scene.fix()
        scene.commit("an item inserted, every list repaired")
        counted(scene)
        costs.append(sum(counted(scene).values()))
    assert costs[1] <= costs[0] + 1, costs
