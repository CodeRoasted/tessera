"""What the reading of lines alike costs, in git processes (ADR-6.2): a fixed few, however long the history is."""

from __future__ import annotations

from collections import Counter

import pytest

from support.pending import ALPHA, BETA, GAMMA, NEW, ROWS, Scene, at, bare, built
from support.recording_git import recorded, recording, subcommand_at
from support.world import index_root, removed

CHECK = ("check", "--tree", "HEAD")


REV_PARSES = 8
"""Every check runs these. On a loaded machine it runs one more now and then, before the rule too, so that they are held
apart and the counts below are without them."""


def counted(scene: Scene) -> Counter:
    """The git processes of `check --tree HEAD`, by subcommand, in an engine of its own, `rev-parse` left out."""
    env, log = recording(scene.world, f"recording-{len(list(scene.world.root.glob('recording-*')))}")
    done = scene.tessr(*CHECK, env=env)
    assert done.code == 0, done.out + done.err
    commands = [argv[place] for argv in recorded(log) if (place := subcommand_at(argv)) is not None]
    assert commands, "the recording git was never run"
    scene.tessr("system", "engine", "stop")
    found = Counter(commands)
    assert found.pop("rev-parse") <= REV_PARSES + 1, "a `rev-parse` more than a slow start runs"
    return found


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


FIRST, AGAIN = 22, 12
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


def once(scene: Scene) -> None:
    """An item inserted above the rows, and the repair, in one commit."""
    scene.items(NEW, ALPHA, BETA, GAMMA)
    assert scene.fix()
    scene.commit("an item inserted, every list repaired")


def then_renamed(scene: Scene) -> None:
    once(scene)
    for path in sorted(scene.repo.glob("list-*.md")):
        scene.git("mv", path.name, f"renamed-{path.name}")
    scene.commit("every list renamed")


def with_rows_out(scene: Scene) -> None:
    """The row left in each list is one that blame gives to its old neighbour."""
    once(scene)
    for path in sorted(scene.repo.glob("list-*.md")):
        scene.write(path.name, bare(2))
    scene.commit("a row out of every list")


HISTORIES = {once: (16, 12), then_renamed: (16, 12), with_rows_out: (16, 12)}
"""How every list was once repaired, and the git processes before the rule: of the first check, beside one `blame` for
each list, and of the same check again. Counted on 3f8fe2c0, on Linux, the same with 2 lists and with 8."""


@pytest.mark.parametrize("history", HISTORIES, ids=lambda history: history.__name__)
def test_a_check_costs_a_fixed_few_more_however_many_lists_were_once_repaired(world, history):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    costs = {}
    for lists in (2, 8):
        scene = Scene(world, {f"list-{place}.md": bare(1, 2) for place in range(lists)}, repo=built(world, f"repo-{lists}"))
        history(scene)
        scene.tessr("system", "engine", "stop")
        removed(index_root(scene.repo))
        costs[lists] = (sum(counted(scene).values()), sum(counted(scene).values()))
    first, again = HISTORIES[history]
    assert all(cost[0] <= first + lists + 3 and cost[1] <= again + 1 for lists, cost in costs.items()), costs


def merged(scene: Scene, merges: int) -> None:
    """`merges` branches, each merged once `main` went on; each inserts an item above the rows and repairs every list."""
    items = [ALPHA, BETA, GAMMA]
    for turn in range(merges):
        scene.git("switch", "-q", "-c", f"work-{turn}")
        items.insert(0, f"New {turn}.")
        scene.items(*items)
        assert scene.fix()
        scene.commit(f"an item inserted, every list repaired: {turn}")
        scene.git("switch", "-q", "main")
        scene.write("other.md", f"A file that cites nothing, {turn}.\n")
        scene.commit("another file")
        scene.git("merge", "-q", "--no-ff", "-m", "merged", f"work-{turn}")


MERGED, MERGED_AGAIN = 18, 14
"""The git processes before the rule on such a history, counted as `HISTORIES` are, on 9fdc7dc7: the same with 1, 4 and
8 merges."""


def test_a_check_costs_a_fixed_few_more_however_many_merges_brought_a_repair(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    costs = {}
    for merges, lists in ((1, 2), (4, 2), (8, 2), (8, 8)):
        scene = Scene(world, {f"list-{place}.md": bare(1, 2) for place in range(lists)},
                      repo=built(world, f"repo-{merges}-{lists}"))
        merged(scene, merges)
        scene.tessr("system", "engine", "stop")
        removed(index_root(scene.repo))
        costs[merges, lists] = (sum(counted(scene).values()), sum(counted(scene).values()))
    assert all(cost[0] <= MERGED + lists + 3 and cost[1] <= MERGED_AGAIN + 1
               for (_, lists), cost in costs.items()), costs


@pytest.mark.parametrize("renamed", [False, True], ids=["the branch alone holds the list", "the branch renamed it"])
def test_a_list_of_a_branch_that_merged_main_forty_times_is_read_at_once(world, renamed):
    # refs: ADR-6.2
    """Each merge has a side without the file, or that knows it by its former name, and is a version of it. Read again from
    each later merge, the versions double with each: 5 s for 20 merges, 24 s for 22, and no answer at all for 40."""
    scene = Scene(world, {"former.md": bare(1, 2)} if renamed else {})
    scene.git("switch", "-q", "-c", "work")
    if renamed:
        scene.git("mv", "former.md", "list.md")
    scene.write("list.md", bare(1, 2))
    scene.commit("the list")
    for turn in range(40):
        scene.git("switch", "-q", "main")
        scene.write("other.md", f"Text {turn}.\n")
        scene.commit("another file")
        scene.git("switch", "-q", "work")
        scene.git("merge", "-q", "--no-ff", "-m", "main", "main")
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write("list.md", bare(1, 2, 3))
    scene.commit("past the hook")
    done = scene.tessr(*CHECK, "--json")
    assert done.code == 1, f"no verdict: {done.out[-400:]}{done.err[-400:]}"
    assert [error["location"] for error in done.json()["errors"]] == [f"list.md:{line}:3" for line in (3, 4, 5)]
