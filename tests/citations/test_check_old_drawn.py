"""No record takes room away (ADR-21.2): over drawn sequences of acts, what a `tessr sync`, an adoption, a retirement or
a validation writes in the Ledger leaves each old Entry and each old draft the limit it had.

The limit is read from the verdict itself: a document over every size of the sequence is refused naming the size it may
hold. Every text drawn is longer than the longest one of the start, so a draft shows its limit as it stands. Left out,
as the criterion leaves them out: a draft whose file another clone grants, and a file name that states a number."""

from __future__ import annotations

import random
import re

import pytest

from support.oldnotes import CAP, Notes, doc
from tessr.foundation.errors import TesseraError

NAMES = ("a", "b", "c", "d", "e", "f", "g")
SIZES = {"a": 600, "b": 500, "c": 550}
OVER = 900
ACTS = ("adopt", "move", "move", "edit", "delete", "copy", "relink", "retire", "draft", "sync", "sync", "validate",
        "validate")
RECORDING = ("adopt", "retire", "sync", "validate")
SEEDS = ((0, 9, 11), (12, 13, 20), (21, 23, 25), (26, 32, 19))
"""The sequences of a wider draw that compare the most limits, dealt to one test each."""
OF_ROOM = re.compile(r"at most (\d+) bytes")


class Drawn(Notes):
    """A clone whose acts are drawn, `drafts` its drafted adoptions by file."""

    def __init__(self, world, seed: int):
        self.draw = random.Random(seed)
        self.takes = 0
        self.told: list[str] = []
        self.had: dict[str, set[int]] = {name: set() for name in NAMES}
        """The Entries that have had each name: none is given to another (ADR-5.2)."""
        super().__init__(world, {name: doc(f"start{name}", size) for name, size in SIZES.items()})
        for name in self.draw.sample(tuple(SIZES), self.draw.randint(1, 2)):
            self.adopt(name)

    def present(self) -> list[str]:
        return [name for name in NAMES if (self.repo / self.at(name)).exists()]

    def bound(self) -> dict[int, str]:
        """Each Entry of the working tree, by number, with the document it resolves to."""
        listed = self.service.list_entries("notes", "worktree", 0)["entries"]
        return {int(item["address"].split("-")[1]): item["path"] for item in listed
                if item.get("path") and (self.repo / item["path"]).exists() and item["state"] in ("bound", "followed")}

    def drafts(self) -> dict[str, str]:
        moves = self.repo / ".tessera/moves"
        lines = moves.read_text("utf-8").splitlines() if moves.exists() else []
        return {line.split("\t")[2]: line.split("\t")[1] for line in lines if line.startswith("draft\t")}

    def drawn_text(self) -> str:
        self.takes += 1
        return doc(f"take{self.takes}", 700 + self.takes, kept=False)

    def act(self, kind: str) -> bool:
        """The act done and committed, or False where the draw names none that can be done here."""
        here = self.present()
        free = [name for name in NAMES if name not in here]
        drafted, numbered = set(self.drafts()), set(self.bound().values())
        loose = [name for name in here if self.at(name) not in drafted | numbered]
        name = self.draw.choice(here) if here else None
        for number, path in self.bound().items():
            self.had[path.rpartition("/")[2].removesuffix(".md")].add(number)
        given = {path: number for number, path in self.bound().items()}
        new = [each for each in loose if not self.had[each]]
        if kind in ("adopt", "draft") and new:
            name = self.draw.choice(new)
            if kind == "adopt":
                self.service.adopt([self.at(name)], False)
            else:
                self.service.adopt_provisional([self.at(name)], False)
        elif kind in ("move", "copy") and name and self.at(name) not in drafted and (
                free := [each for each in free if self.had[each] <= {given.get(self.at(name))}]):
            to = self.draw.choice(free)
            if kind == "move":
                self.git("mv", self.at(name), self.at(to))
            else:
                self.write(to, self.text(name))
            name = f"{name}->{to}"
        elif kind == "edit" and name:
            self.write(name, self.drawn_text())
        elif kind == "delete" and len(here) > 1 and self.at(name) not in drafted:
            (self.repo / self.at(name)).unlink()
        elif kind == "relink" and loose:
            unbound = sorted(self.numbers() - set(self.bound()))
            loose = [each for each in loose if self.had[each] <= {*unbound[:1]}]
            if not unbound or not loose:
                return False
            self.service.relink(f"NOTE-{unbound[0]}", self.at(name := self.draw.choice(loose)))
        elif kind == "retire" and self.bound():
            number = self.draw.choice(sorted(self.bound()))
            self.service.retire(f"NOTE-{number}", "gone", force=True, now=True)
            name = str(number)
        elif kind == "sync" and not drafted or kind == "validate" and drafted:
            self.service.sync()
        else:
            return False
        self.told.append(f"{kind} {name}")
        self.commit(self.told[-1])
        return True

    def numbers(self) -> set[int]:
        rows = [line.split("\t") for line in self.git("show", "refs/tessera/alloc/notes:entries").splitlines()]
        return {int(row[0]) for row in rows if row[1] == "active"}

    def limits(self) -> dict[str, int]:
        """The limit of each old Entry, by its id, and of each old draft, by its file."""
        entries, drafts = self.bound(), self.drafts()
        over = {path: doc(f"over{number}", OVER, kept=False) for number, path in entries.items()}
        service = self.service
        found = {f"NOTE-{number}": self.limit(service, path, over) for number, path in entries.items()}
        found |= {path: self.limit(service, path, None) for path in drafts}
        return {who: limit for who, limit in found.items() if limit is not None}

    def limit(self, service, path: str, overlay: dict[str, str] | None) -> int | None:
        """The size the document at `path` may reach when it is old; None when it is new, or passes."""
        answer = service.check("worktree", False, None, overlay)
        errors = answer["errors"] + answer.get("unfinished", [])
        here = [error for error in errors if error["location"] == f"{path}:1:3"]
        if any(error["code"] == "E-SHAPE-FIELD" for error in here):
            return None
        for error in here:
            if error["code"] == "E-SHAPE-BYTES":
                return int(OF_ROOM.search(error["expected"].replace("\u202f", ""))[1])
        return None


def run(world, seed: int) -> tuple[int, int]:
    """One sequence of eight acts, the baseline after a drawn one: how many limits were compared, and how many
    were over the cap."""
    notes = Drawn(world, seed)
    acts, at = 8, notes.draw.randint(0, 4)
    compared = roomy = 0
    for n in range(acts):
        if n == at:
            notes.commit("P")
            notes.declare()
            notes.told.append("B")
        named, before, done = notes.drafts(), {}, False
        try:
            while not done:
                kind = notes.draw.choice(ACTS)
                before = before or (notes.limits() if n >= at and kind in RECORDING else {})
                done = notes.act(kind)
        except TesseraError as refused:
            notes.told.append(f"{kind} refused")
            assert "E-INTERNAL" not in str(refused), refused
            notes.git("reset", "-q", "--hard")
            notes.git("clean", "-qfd", "docs")
            continue
        if kind not in RECORDING or not before:
            continue
        after = notes.limits()
        paths = {path: f"NOTE-{number}" for number, path in notes.bound().items()}
        standing = {f"NOTE-{number}" for number in notes.bound()} | set(notes.drafts())
        for who, limit in before.items():
            now = paths.get(who, who) if who in named and who not in notes.drafts() else who
            if now not in standing:
                continue
            assert after.get(now) == limit, f"seed {seed}, {'; '.join(notes.told)}: {who} was held to {limit}, and " \
                                            f"{now} is held to {after.get(now, 'the shape of a new Entry')}"
            compared += 1
            roomy += limit > CAP
    return compared, roomy


@pytest.mark.parametrize("seeds", SEEDS, ids=lambda seeds: "-".join(map(str, seeds)))
def test_no_record_takes_room_away(world, seeds):
    # refs: AC-613
    compared = roomy = 0
    for seed in seeds:
        world.root.joinpath(f"seed-{seed}").mkdir()
        one, over = run(Seeded(world, seed), seed)
        compared, roomy = compared + one, roomy + over
    assert roomy >= 3, f"{compared} limits compared, {roomy} over the cap: the draw shows too little"


class Seeded:
    """`world`, whose new repositories are named after a seed."""

    def __init__(self, world, seed: int):
        self._world, self._seed = world, seed

    def __getattr__(self, name: str):
        return getattr(self._world, name)

    def repo(self, name: str):
        return self._world.repo(f"seed-{self._seed}/{name}")
