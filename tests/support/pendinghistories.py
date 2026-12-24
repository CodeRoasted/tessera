"""Drawn histories of a list that cites the items of its rules, and what became of each row, against what its author
meant (ADR-6.2). The author's intent is kept beside the files, never read from the engine: each row is the item it was
written for. Every history has an Entry and a file of its own, so that one `check`, one `fix` and one commit serve as
many histories as are drawn; a history never sees another one.

    PYTHONPATH=src:tests python -m support.pendinghistories <directory> <first seed> <seeds> <histories> <steps> [plain]

prints the counts, and each history that ended wrong with nothing said, with the case it is."""

from __future__ import annotations

import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from support.pending import DOCUMENTS, FIX, ROWS, Scene, at, doubled, numbers_of, read, rules

ITEMS = ("Alpha.", "Beta.", "Gamma.")
FIRST = 3
"""The number of the first Entry drawn; the scene holds two of its own."""
NAMED = {
    "item out or exchanged": "an item is taken out or exchanged after a repair",
    "row out": "a row is taken out",
    "address of another": "a row holds the address that another one had in `HEAD`",
}
"""The only histories that the criterion lets end wrong and green."""
UNNAMED = {
    "written, then moved": "a row is added, and its item moves before the commit",
    "beside a written row": "an added row, its item moved since, stands where the repair would write a row of `HEAD`",
    "item out or exchanged, then a repair by hand": "the rows left as they were read as the repair of one another",
}
"""Three more that the rule of ADR-6.2 leaves silent: it states the first, and nothing states the others."""
OUTSIDE = "outside"
"""Any other: a defect."""


@dataclass
class Row:
    number: int
    means: str
    origin: int | None
    """Its place in `HEAD`'s list; None for a row added since."""


@dataclass
class History:
    entry: int
    shape: str
    items: list[str]
    rows: list[Row]
    head_items: tuple[str, ...] = ITEMS
    head_rows: tuple[int, ...] = ()
    log: list[str] = field(default_factory=list)
    fresh: int = 0
    lost: dict[str, str] = field(default_factory=dict)
    """The case of each row that a commit left on another item than its own, by the item it means."""
    plain: bool = False
    """Whether its author only inserts items, exchanges rows, runs `tessr fix` and commits."""

    @property
    def file(self) -> str:
        return f"h{self.entry}/{ROWS[self.shape][0]}"

    @property
    def document(self) -> str:
        return f"{DOCUMENTS}/DEC-{self.entry}.md"

    @property
    def text(self) -> str:
        return ROWS[self.shape][1](*self.numbers).replace(at(0)[:-1], f"DEC-{self.entry}.")

    @property
    def numbers(self) -> tuple[int, ...]:
        return tuple(row.number for row in self.rows)

    def place(self, item: str) -> int | None:
        return self.items.index(item) + 1 if item in self.items else None

    def cites(self, row: Row) -> str | None:
        return self.items[row.number - 1] if row.number <= len(self.items) else None

    def step(self, draw: random.Random) -> str:
        """One step of the author, or `fix` or `commit`, which the campaign runs."""
        acts = ["insert", "insert", "fix", "fix", "commit"]
        if len(self.items) > 2:
            acts += ["delete", "exchange"]
        if self.rows:
            acts += ["row out"]
        if len(self.rows) > 1:
            acts += ["rows exchanged"]
        if missing := [item for item in self.items if item not in [row.means for row in self.rows]]:
            acts += ["row added", "row added"]
        if stale := [row for row in self.rows if self.place(row.means) not in (None, row.number)]:
            acts += ["by hand"]
        if self.plain:
            acts = ["insert", "insert", "fix", "fix", "commit"] + ["rows exchanged"] * (len(self.rows) > 1)
        act = draw.choice(acts)
        if act == "insert":
            self.fresh += 1
            self.items.insert(draw.randrange(2), f"New {self.fresh}.")
        elif act == "delete":
            self.items.pop(draw.randrange(len(self.items)))
        elif act == "exchange":
            one = draw.randrange(len(self.items) - 1)
            self.items[one], self.items[one + 1] = self.items[one + 1], self.items[one]
        elif act == "row out":
            self.rows.pop(draw.randrange(len(self.rows)))
        elif act == "rows exchanged":
            one = draw.randrange(len(self.rows) - 1)
            self.rows[one], self.rows[one + 1] = self.rows[one + 1], self.rows[one]
        elif act == "row added":
            item = draw.choice(missing)
            self.rows.insert(draw.choice([0, len(self.rows)]), Row(self.place(item), item, None))
        elif act == "by hand":
            row = draw.choice(stale)
            row.number = self.place(row.means)
        self.log.append(act)
        return act

    def committed(self) -> None:
        self.lost |= {row.means: self.case(row) for row in self.rows if self.cites(row) != row.means}
        self.head_items, self.head_rows = tuple(self.items), self.numbers
        for place, row in enumerate(self.rows):
            row.origin = place

    @property
    def whole(self) -> bool:
        """Whether every item that `HEAD`'s rows cite is still there, and no row of an unmoved item is doubled: the
        states of which ADR-6.2 says what each row owes."""
        return all(self.head_items[number - 1] in self.items for number in self.head_rows) and bool(self.rows) and \
            not doubled(self.head_items, self.head_rows, tuple(self.items), self.numbers)

    def case(self, row: Row) -> str:
        """The name of the history in which `row` ends on another item than the one it means."""
        if row.means in self.lost:
            return self.lost[row.means]
        repaired = [place for place, act in enumerate(self.log) if act in ("fix", "by hand")]
        if repaired and any(act in ("delete", "exchange") for act in self.log[repaired[0]:]):
            return "item out or exchanged"
        if "row out" in self.log:
            return "row out"
        if row.origin is None:
            return "written, then moved"
        if any(number == other.number and place != other.origin
               for other in self.rows for place, number in enumerate(self.head_rows)):
            return "address of another"
        if any(other.origin is None and self.cites(other) != other.means for other in self.rows):
            return "beside a written row"
        moves = [place for place, act in enumerate(self.log) if act in ("delete", "exchange")]
        if moves and "by hand" in self.log[moves[0]:]:
            return "item out or exchanged, then a repair by hand"
        return OUTSIDE


@dataclass
class Told:
    """What a campaign found: how many histories ended in each way, and what is to be looked at."""

    ends: Counter = field(default_factory=Counter)
    silent: Counter = field(default_factory=Counter)
    """The lists that ended wrong and green, by the name of their history."""
    unread: list[str] = field(default_factory=list)
    """Each row that `check` reads otherwise than ADR-6.2."""
    written_twice: list[str] = field(default_factory=list)
    """Each history that a second `tessr fix` changed."""
    red_once_committed: list[str] = field(default_factory=list)
    """Each history green before its commit and refused after it."""
    shown: list[str] = field(default_factory=list)

    def add(self, other: "Told") -> None:
        self.ends.update(other.ends)
        self.silent.update(other.silent)
        for name in ("unread", "written_twice", "red_once_committed", "shown"):
            getattr(self, name).extend(getattr(other, name))


class Campaign:
    def __init__(self, world, seed: int, histories: int, steps: int, plain: bool = False):
        self.draw = random.Random(seed)
        self.steps, self.told = steps, Told()
        self.scene = Scene(world)
        shapes = list(ROWS)
        self.all = []
        for entry in range(FIRST, FIRST + histories):
            size = self.draw.choice([1, 2, 2, 3])
            history = History(entry, shapes[entry % len(shapes)], list(ITEMS),
                              [Row(number, ITEMS[number - 1], number - 1) for number in range(1, size + 1)], plain=plain)
            history.head_rows = history.numbers
            self.all.append(history)
        self.write(self.all)
        adopted = self.scene.tessr("adopt", DOCUMENTS, "--json")
        if adopted.code != 0:
            raise RuntimeError(adopted.out)
        self.scene.commit("a list for each history")

    def write(self, histories: list[History]) -> None:
        for history in histories:
            self.scene.write(history.document, rules(*history.items, number=history.entry))
            self.scene.write(history.file, history.text)

    def findings(self, tree: str = "worktree") -> dict[str, dict[int, object]]:
        """Each file's findings, by the place of the row they are of."""
        lines = {history.file: [number for number, line in enumerate(history.text.splitlines(), 1)
                                if f"DEC-{history.entry}." in line] for history in self.all}
        out: dict[str, dict[int, object]] = {}
        for one in self.scene.found(tree):
            out.setdefault(one.file, {})[lines[one.file].index(one.line)] = one
        return out

    def fix(self, histories: list[History]) -> list[History]:
        """`tessr fix` on the files of `histories`, whose rows then hold what it wrote; those it changed."""
        if not histories:
            return []
        self.scene.fix(*(history.file for history in histories))
        changed = []
        for history in histories:
            numbers = numbers_of(self.scene.text(history.file))
            if numbers != history.numbers:
                changed.append(history)
                for row, number in zip(history.rows, numbers, strict=True):
                    row.number = number
        return changed

    def run(self) -> Told:
        for _ in range(self.steps):
            acts = {history.entry: history.step(self.draw) for history in self.all}
            self.write(self.all)
            self.commit([history for history in self.all if acts[history.entry] == "commit"])
            self.fix([history for history in self.all if acts[history.entry] == "fix"])
        self.judge()
        return self.told

    def commit(self, wanted: list[History]) -> None:
        """A commit of each history that `check` lets through, as the hook would."""
        found = self.findings() if wanted else {}
        green = [history for history in wanted if history.file not in found]
        paths = [path for history in green for path in (history.document, history.file)]
        if not paths or not self.scene.git("status", "--porcelain", "--", *paths):
            return
        self.scene.git("add", "--", *paths)
        self.scene.git("commit", "-q", "-m", "a change", "--", *paths)
        refused = self.findings("HEAD")
        for history in green:
            history.committed()
            if history.file in refused:
                self.told.red_once_committed.append(self.shown(history))

    def judge(self) -> None:
        said = self.findings()
        for history in self.all:
            if not history.whole:
                continue
            reading = read(history.head_items, history.head_rows, tuple(history.items), history.numbers)
            for place in range(len(history.rows)):
                one = said.get(history.file, {}).get(place)
                got = None if one is None else one.expected if one.next == FIX else "asked" if one.asks else one.code
                if got == "E-CITE-SECTION" and history.cites(history.rows[place]) is None:
                    got = None  # the row cites no item: refused by another rule
                owed = "asked" if place in reading.asked else \
                    f"DEC-{history.entry}.{reading.rewrites[place]}" if place in reading.rewrites else None
                if got != owed:
                    self.told.unread.append(f"row {place}: owed {owed}, said {got}; {self.shown(history)}")
        states = {history.entry: self.shown(history) for history in self.all}
        self.fix(self.all)
        self.told.written_twice += [states[history.entry] for history in self.fix(self.all)]
        said = self.findings()
        for history in self.all:
            found, wrong = said.get(history.file, {}), set()
            for place, row in enumerate(history.rows):
                if place not in found and history.cites(row) != row.means:
                    wrong.add(history.case(row))
            self.told.ends["asked, another row wrong" if wrong and found else "wrong" if wrong else
                           "asked" if found else "right"] += 1
            if not found:
                self.told.silent.update(wrong)
            if wrong:
                self.told.shown.append(f"{sorted(wrong)} {states[history.entry]} -> {history.numbers}")

    @staticmethod
    def shown(history: History) -> str:
        return (f"{history.shape} {history.log}: HEAD {history.head_items} rows {history.head_rows}; now "
                f"{tuple(history.items)} rows {[(row.number, row.means) for row in history.rows]}")


def main() -> None:
    from support.world import World

    argv, plain = [word for word in sys.argv[1:] if word != "plain"], "plain" in sys.argv
    root, first, seeds = Path(argv[0]), int(argv[1]), int(argv[2])
    histories, steps = int(argv[3]), int(argv[4])
    whole = Told()
    for seed in range(first, first + seeds):
        (root / str(seed)).mkdir(parents=True)
        world = World(root / str(seed))
        try:
            whole.add(Campaign(world, seed, histories, steps, plain).run())
        finally:
            world.stop_all()
    print(dict(whole.ends), dict(whole.silent))
    for name in ("unread", "written_twice", "red_once_committed", "shown"):
        found = getattr(whole, name)
        print(f"{name}: {len(found)}")
        for line in found:
            print("   ", line)


if __name__ == "__main__":
    main()
