"""One state, one answer (ADR-6.2): what Tessera prints of a change is a function of `HEAD`, the index and the working
tree, and never of the steps that led there. A drawn author works in one clone, by edits, `tessr fix`, `git add` and
repairs by hand; another clone is given his bytes at once; a third has his bytes and no Derived index."""

from __future__ import annotations

import random

import pytest

from support.pending import (ALPHA, BETA, GAMMA, DOCUMENTS, OTHERS, RULES, Scene, at, bare, numbers_of, rules, table)
from support.world import FORMS_REGISTRIES, index_root, removed

FILES = {"notes.md": f"See {at(1)} and {at(1, 2)}.\n\nThen {at(3)}.\n", "list.md": bare(1, 2), "table.md": table(1, 2, 3)}
READS = (("check",), ("check", "--tree", "staged", "--json"), ("fix", "--plan", "--json"))


def clones(world, *names: str) -> list[Scene]:
    """Clones of one remote, on one commit."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {
        RULES: rules(ALPHA, BETA, GAMMA), OTHERS: rules("Red.", "Blue.", number=2)})
    seed = Scene(world, repo=world.root / "seed")
    world.git(seed.repo, "fetch", "-q", "origin")
    world.record_default(seed.repo, remote)
    for step in (("setup", "converge", "--json"), ("adopt", DOCUMENTS, "--json")):
        done = seed.tessr(*step)
        assert done.code == 0, done.out + done.err
    for name, text in FILES.items():
        seed.write(name, text)
    seed.commit("the files that cite")
    world.git(seed.repo, "push", "-q", "origin", "main")
    out = [Scene(world, repo=world.clone(remote, name)) for name in names]
    for scene in out:  # its first command fetches the ledgers, and says so
        assert scene.found() == []
    return out


class Author:
    """Drawn steps of one change, in `scene`."""

    def __init__(self, scene: Scene, seed: int):
        self.scene, self.draw = scene, random.Random(seed)
        self.now = [ALPHA, BETA, GAMMA]
        self.log: list[str] = []

    def step(self) -> None:
        act = self.draw.choice([self.insert, self.insert, self.fix, self.fix, self.stage, self.by_hand, self.exchange,
                                self.take_back, self.add_row, self.reword_other])
        act()
        self.log.append(act.__name__)

    def insert(self) -> None:
        self.now.insert(self.draw.randrange(2), f"Item {len(self.log)}.")
        self.scene.items(*self.now)

    def take_back(self) -> None:
        added = [item for item in self.now if item.startswith("Item")]
        if added:
            self.now.remove(self.draw.choice(added))
            self.scene.items(*self.now)

    def exchange(self) -> None:
        self.now[0], self.now[1] = self.now[1], self.now[0]
        self.scene.items(*self.now)

    def reword_other(self) -> None:
        self.scene.write(OTHERS, rules(f"Red {len(self.log)}.", "Blue.", number=2))

    def by_hand(self) -> None:
        """One row of the list written at another number."""
        rows = list(numbers_of(self.scene.text("list.md")))
        rows[self.draw.randrange(len(rows))] = self.draw.randint(1, len(self.now))
        self.scene.write("list.md", bare(*rows))

    def add_row(self) -> None:
        rows = [*numbers_of(self.scene.text("list.md")), self.draw.randint(1, len(self.now))]
        self.scene.write("list.md", bare(*rows))

    def fix(self) -> None:
        self.scene.fix()

    def stage(self) -> None:
        self.scene.add()


def give(state: tuple[dict[str, str], dict[str, bytes]], to: Scene) -> None:
    """`to` holds the staged and the working bytes of a state, each written once."""
    staged, working = state
    for name, text in staged.items():
        to.write(name, text)
    to.add()
    for name, content in working.items():
        path = to.repo / name
        if path.read_bytes() != content:
            path.write_bytes(content)


def taken(scene: Scene) -> tuple[dict[str, str], dict[str, bytes]]:
    names = scene.git("diff", "--cached", "--name-only").split()
    return {name: scene.git("show", f":{name}") + "\n" for name in names}, scene.contents()


def answers(scene: Scene, indexed: bool = True) -> dict[tuple[str, ...], tuple[int, str, str]]:
    """What each reading command prints, then `tessr fix` and what it writes; without `indexed`, the Derived index is
    deleted before each command, its engine stopped first."""
    out = {}
    for argv in (*READS, ("fix",)):
        if not indexed:
            scene.tessr("system", "engine", "stop")
            removed(index_root(scene.repo))
        said = scene.tessr(*argv)
        out[(*argv, str(len(out)))] = (said.code, said.out, said.err)
    return out | {("the files",): (0, str(sorted(scene.contents().items())), "")}


@pytest.mark.parametrize("seeds", [range(0, 3), range(3, 6)], ids=lambda seeds: f"{seeds.start}-{seeds.stop - 1}")
def test_one_state_gives_one_answer_whatever_the_steps(world, seeds):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    worked, given, unindexed = clones(world, "worked", "given", "unindexed")
    said = []
    for seed in seeds:
        author = Author(worked, seed)
        for _ in range(8):
            author.step()
        state = taken(worked)
        give(state, given)
        give(state, unindexed)
        assert given.git("status", "--porcelain") == worked.git("status", "--porcelain"), author.log
        by_steps = answers(worked)
        assert answers(given) == by_steps, author.log
        assert answers(unindexed, indexed=False) == by_steps, author.log
        said.append(by_steps[("check", "0")][0])
        for scene in (worked, given, unindexed):
            scene.git("reset", "-q", "--hard")
            scene.git("clean", "-qfd")
    assert 1 in said, "every state was green: the case proves nothing"


def test_two_ways_to_one_state_print_the_same_question(world):
    # refs: AC-draft-e3d8c0-1
    """Two insertions with a `tessr fix` between them, against the last bytes written at once, and staged there."""
    worked, given = clones(world, "worked", "given")
    worked.items("New.", ALPHA, BETA, GAMMA)
    worked.fix()
    worked.items("New.", "Two.", ALPHA, BETA, GAMMA)
    give(({}, worked.contents()), given)
    by_steps = answers(worked)
    assert "nothing tells" in by_steps[("check", "0")][2]
    assert answers(given) == by_steps


