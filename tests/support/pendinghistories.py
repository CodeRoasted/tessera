"""Drawn histories of a list that cites the items of its rules, and what became of each row, against what its author
meant (ADR-6.2). The author's intent is kept beside the files, never read from the engine: each row is the item it was
written for. He answers what is asked in full, by his intent. Every history has an Entry and a file of its own, so that
one `check`, one `fix` and one commit serve as many histories as are drawn; a history never sees another one.

    PYTHONPATH=src:tests python -m support.pendinghistories <directory> <first seed> <seeds> <histories> <steps> [one]
    PYTHONPATH=src:tests python -m support.pendinghistories model <steps> [one]

The first runs the commands. The second plays every history of that many steps on `read`, the rule itself, and no
command. Both print the counts, and each history that ended wrong with nothing said, with the case it is; `one` is an
author who makes one change, runs `tessr fix`, answers and commits before the next."""

from __future__ import annotations

import copy
import random
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from support.pending import DOCUMENTS, MARKED, ROWS, Reading, Scene, at, numbers_of, read, rules, worded

ITEMS = ("Alpha.", "Beta.", "Gamma.")
SHAPES = ROWS | MARKED
FIRST = 3
"""The number of the first Entry drawn; the scene holds two of its own."""
WEIGHTS = {"insert": 2, "row added": 2, "fix": 2}
"""How often each step is drawn, against once for any other."""
ANSWERS = 2
"""How many times an author reads `check` again after an answer, before he leaves the change as it is."""
COMMANDS = ("fix", "answer", "commit")
ITEM_MOVES = ("insert", "delete", "exchange")
WRITTEN = "a row is written, and an item moves after it"
BESIDE = "an item is taken out or exchanged beside a repair"
ROW_OUT = "a row is taken out"
ANOTHER = "a row holds the address that another one had in `HEAD`"
NAMED = {WRITTEN, BESIDE, ROW_OUT, ANOTHER}
"""The only histories that the criterion lets end wrong and green, each since the last commit."""
OUTSIDE = "outside"
"""Any other: a defect."""


@dataclass
class Row:
    number: int
    means: str
    word: int = 0
    """The word that an answer put on it; 0 for none."""


@dataclass
class History:
    entry: int
    shape: str
    items: list[str]
    rows: list[Row]
    head_items: tuple[str, ...] = ITEMS
    head_rows: tuple[tuple[int, int], ...] = ()
    """The number and the word of each row in `HEAD`."""
    log: list[str] = field(default_factory=list)
    since: list[str] = field(default_factory=list)
    """The steps since the last commit; `repair` for a `tessr fix` or a hand that rewrote a row, and `taken` for a
    `tessr fix` that moved a row off its item."""
    fresh: int = 0
    lost: dict[str, str] = field(default_factory=dict)
    """The case of each row that a commit left on another item than its own, by the item it means."""

    @property
    def file(self) -> str:
        return f"h{self.entry}/{SHAPES[self.shape][0]}"

    @property
    def document(self) -> str:
        return f"{DOCUMENTS}/DEC-{self.entry}.md"

    @property
    def text(self) -> str:
        lines = SHAPES[self.shape][1](*(row.number for row in self.rows)).splitlines()
        rows = [place for place, line in enumerate(lines) if at(0)[:-1] in line]
        for place, row in zip(rows, self.rows, strict=True):
            lines[place] = worded(lines[place], row.word) if row.word else lines[place]
        return "\n".join(lines).replace(at(0)[:-1], f"DEC-{self.entry}.") + "\n"

    @property
    def numbers(self) -> tuple[int, ...]:
        return tuple(row.number for row in self.rows)

    def place(self, item: str) -> int | None:
        return self.items.index(item) + 1 if item in self.items else None

    def cites(self, row: Row) -> str | None:
        return self.items[row.number - 1] if row.number <= len(self.items) else None

    def steps(self, one: bool) -> dict[str, list[tuple]]:
        """Each step the author can take, with the choices it leaves; `one` leaves out the commands and the repair by
        hand, which that author has made."""
        out: dict[str, list[tuple]] = {"insert": [(0,), (1,)]}
        if len(self.items) > 2:
            out["delete"] = [(place,) for place in range(len(self.items))]
            out["exchange"] = [(place,) for place in range(len(self.items) - 1)]
        if self.rows:
            out["row out"] = [(place,) for place in range(len(self.rows))]
        if len(self.rows) > 1:
            out["rows exchanged"] = [(place,) for place in range(len(self.rows) - 1)]
        meant = {row.means for row in self.rows}
        if missing := [item for item in self.items if item not in meant]:
            out["row added"] = [(item, end) for item in missing for end in (0, len(self.rows))]
        if one:
            return out
        if stale := [place for place, row in enumerate(self.rows) if self.place(row.means) not in (None, row.number)]:
            out["by hand"] = [(place,) for place in stale]
        return out | {command: [()] for command in COMMANDS}

    def draw(self, draw: random.Random, one: bool) -> str:
        steps = self.steps(one)
        act = draw.choices(list(steps), [WEIGHTS.get(step, 1) for step in steps])[0]
        self.take(act, *draw.choice(steps[act]))
        return act

    def take(self, act: str, *choice) -> None:
        """One step; what a command does is the caller's."""
        if act == "insert":
            self.fresh += 1
            self.items.insert(choice[0], f"New {self.fresh}.")
        elif act == "delete":
            self.items.pop(choice[0])
        elif act == "exchange":
            self.items[choice[0]:choice[0] + 2] = reversed(self.items[choice[0]:choice[0] + 2])
        elif act == "row out":
            self.rows.pop(choice[0])
        elif act == "rows exchanged":
            self.rows[choice[0]:choice[0] + 2] = reversed(self.rows[choice[0]:choice[0] + 2])
        elif act == "row added":
            self.rows.insert(choice[1], Row(self.place(choice[0]), choice[0]))
        elif act == "by hand":
            self.rows[choice[0]].number = self.place(self.rows[choice[0]].means)
            self.since.append("repair")
        self.log.append(" ".join(map(str, (act, *choice))))
        self.since.append(act)

    def fixed(self, numbers: tuple[int, ...]) -> bool:
        """The rows hold what `tessr fix` wrote; whether it wrote one."""
        if numbers == self.numbers:
            return False
        self.since.append("repair")
        for row, number in zip(self.rows, numbers, strict=True):
            right = self.cites(row) == row.means
            if number != row.number and right:
                self.since.append("taken")
            row.number = number
        return True

    def answer(self, places: set[int]) -> None:
        """One edit that answers every row of `places`: the address of the item it means and a word of its own, or the
        row out where its item is."""
        for row in [self.rows[place] for place in places]:
            if (number := self.place(row.means)) is None:
                self.rows = [other for other in self.rows if other is not row]
            else:
                self.fresh += 1
                row.number, row.word = number, self.fresh
        if places:
            self.since.append("answered")

    def committed(self) -> None:
        self.lost = {row.means: self.case(row) for row in self.rows if self.cites(row) != row.means}
        self.head_items = tuple(self.items)
        self.head_rows = tuple((row.number, row.word) for row in self.rows)
        self.since = []

    def reading(self) -> Reading:
        """`read` for the rows with no word, and for each answered row, which is alike to none."""
        rewrites, asked, refused, waiting = {}, set(), set(), {}
        for word in {row.word for row in self.rows}:
            places = [place for place, row in enumerate(self.rows) if row.word == word]
            one = read(self.head_items, tuple(number for number, other in self.head_rows if other == word),
                       tuple(self.items), tuple(self.rows[place].number for place in places))
            rewrites |= {places[row]: number for row, number in one.rewrites.items()}
            asked |= {places[row] for row in one.asked}
            refused |= {places[row] for row in one.refused}
            waiting |= {places[row]: number for row, number in one.waiting.items()}
        return Reading(rewrites, frozenset(asked), frozenset(refused), waiting)

    def wrong(self, said: set[int]) -> dict[str, str]:
        """The case of each row on another item than its own of which nothing is said, by the item it means."""
        return {row.means: self.case(row) for place, row in enumerate(self.rows)
                if place not in said and self.cites(row) != row.means}

    def case(self, row: Row) -> str:
        """The name of the history in which `row` ends on another item than the one it means."""
        if row.means in self.lost:
            return self.lost[row.means]
        written = [place for place, act in enumerate(self.since) if act in ("row added", "answered")]
        if written and any(act in ITEM_MOVES for act in self.since[written[0]:]):
            return WRITTEN
        if "repair" in self.since and {"delete", "exchange"} & set(self.since):
            return BESIDE
        if "row out" in self.since:
            return ROW_OUT
        if "taken" in self.since:
            return ANOTHER
        return OUTSIDE

    def __str__(self) -> str:
        return (f"{self.shape} {self.log}: HEAD {self.head_items} rows {self.head_rows}; now {tuple(self.items)} rows "
                f"{[(row.number, row.means, row.word) for row in self.rows]}")


@dataclass
class Told:
    """What a campaign found: how many histories ended in each way, and what is to be looked at."""

    ends: Counter = field(default_factory=Counter)
    silent: Counter = field(default_factory=Counter)
    """The lists that ended wrong and green, by the name of their history."""
    unread: list[str] = field(default_factory=list)
    """Each list that `check` reads otherwise than ADR-6.2."""
    written_twice: list[str] = field(default_factory=list)
    """Each history that a second `tessr fix` changed."""
    asked_again: list[str] = field(default_factory=list)
    """Each history asked about once more after every row asked about was answered in one edit."""
    red_once_committed: list[str] = field(default_factory=list)
    """Each history green before its commit and refused after it."""
    shown: list[str] = field(default_factory=list)
    """Each history that ended wrong and green."""
    answered: int = 0
    commits: int = 0

    def add(self, other: "Told") -> None:
        for name, value in vars(other).items():
            setattr(self, name, getattr(self, name) + value)

    def end(self, history: History, said: set[int]) -> None:
        wrong = history.wrong(said)
        self.ends["asked, another row wrong" if wrong and said else "wrong" if wrong else
                  "asked" if said else "right"] += 1
        if wrong and not said:
            self.silent.update(set(wrong.values()))
            self.shown.append(f"{sorted(set(wrong.values()))} {history}")


class Campaign:
    """`histories` drawn by `seed`, run by command."""

    def __init__(self, world, seed: int, histories: int, steps: int, one: bool = False, shapes: tuple[str, ...] = tuple(ROWS)):
        self.random = random.Random(seed)
        self.steps, self.one, self.told = steps, one, Told()
        self.scene = Scene(world)
        self.all = []
        for entry in range(FIRST, FIRST + histories):
            size = self.random.choice([1, 2, 2, 3])
            history = History(entry, shapes[entry % len(shapes)], list(ITEMS),
                              [Row(number, ITEMS[number - 1]) for number in range(1, size + 1)])
            history.head_rows = tuple((number, 0) for number in history.numbers)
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

    def findings(self, tree: str = "worktree") -> dict[int, dict[int, object]]:
        """The findings of each history, by its Entry and the place of the row they are of."""
        lines = {history.file: (history.entry, [number for number, line in enumerate(history.text.splitlines(), 1)
                                                if f"DEC-{history.entry}." in line]) for history in self.all}
        out: dict[int, dict[int, object]] = {history.entry: {} for history in self.all}
        for one in self.scene.found(tree):
            entry, places = lines[one.file]
            out[entry][places.index(one.line)] = one
        return out

    def fix(self, histories: list[History]) -> list[History]:
        """`tessr fix` on the files of `histories`, whose rows then hold what it wrote; those it changed."""
        if not histories:
            return []
        self.scene.fix(*(history.file for history in histories))
        changed = []
        for history in histories:
            text = self.scene.text(history.file)
            if history.fixed(numbers_of(text)):
                changed.append(history)
            assert text == history.text, f"`tessr fix` changed more than a number: {text!r}, for {history.text!r}"
        return changed

    def answer(self, histories: list[History]) -> None:
        """`tessr fix`, then every row still refused in `histories` answered in one edit; once more where
        something is refused after it. A row that waits for another is left to the next `tessr fix`."""
        for turn in range(ANSWERS):
            self.fix(histories)
            said = self.findings() if histories else {}
            histories = [history for history in histories if said[history.entry]]
            self.told.asked_again += [str(history) for history in histories if turn and
                                      any(found.asks for found in said[history.entry].values())]
            for history in histories:
                history.answer({place for place, found in said[history.entry].items() if not found.waits})
            self.told.answered += len(histories)
            self.write(histories)

    def run(self) -> Told:
        for _ in range(self.steps):
            acts = {history.entry: history.draw(self.random, self.one) for history in self.all}
            self.write(self.all)
            took = {name: [history for history in self.all if self.one or acts[history.entry] == name]
                    for name in ("fix", "commit")}
            if not self.one:
                self.fix(took["fix"])
            self.answer([history for history in self.all if self.one or acts[history.entry] in ("answer", "commit")])
            self.commit(took["commit"])
        self.judge()
        return self.told

    def commit(self, wanted: list[History]) -> None:
        """A commit of each history that `check` lets through, as the hook would."""
        found = self.findings() if wanted else {}
        green = [history for history in wanted if not found[history.entry]]
        paths = [path for history in green for path in (history.document, history.file)]
        if not paths or not self.scene.git("status", "--porcelain", "--", *paths):
            return
        self.scene.git("add", "--", *paths)
        self.scene.git("commit", "-q", "-m", "a change", "--", *paths)
        self.told.commits += 1
        refused = self.findings("HEAD")
        for history in green:
            history.committed()
            if refused[history.entry]:
                self.told.red_once_committed.append(str(history))

    def judge(self) -> None:
        said = self.findings()
        for history in self.all:
            reading, got = history.reading(), Counter()
            gone = {history.numbers[place] for place in reading.refused}
            for place, one in said[history.entry].items():
                if one.code == "E-CITE-SECTION" and history.cites(history.rows[place]) is None and \
                        history.numbers[place] not in gone:
                    continue  # the row cites no item: refused by another rule
                got[history.numbers[place], one.verdict] += 1
            if got != (owed := reading.owed(history.numbers)):
                self.told.unread.append(f"owed {dict(owed)}, said {dict(got)}; {history}")
        self.fix(self.all)
        self.told.written_twice += [str(history) for history in self.fix(self.all)]
        said = self.findings()
        for history in self.all:
            self.told.end(history, set(said[history.entry]))


def refused(history: History) -> set[int]:
    """The rows that `check` refuses, by the rule alone."""
    reading = history.reading()
    return set(reading.rewrites) | reading.asked | reading.refused | set(reading.waiting) | {place for place, row in enumerate(history.rows)
                                                    if history.cites(row) is None}


def command(history: History, name: str, told: Told) -> None:
    """What a command does to `history`, by the rule alone."""
    for turn in range(ANSWERS):
        rewrites = history.reading().rewrites
        history.fixed(tuple(rewrites.get(place, number) for place, number in enumerate(history.numbers)))
        if name == "fix":
            return
        if not (places := refused(history)):
            break
        if turn and history.reading().asked:
            told.asked_again.append(str(history))
        history.answer(places - set(history.reading().waiting))
        told.answered += 1
    if name == "commit" and not refused(history):
        history.committed()
        told.commits += 1


def every(start: History, steps: int, one: bool, told: Told) -> Iterator[History]:
    """Every history of `steps` steps from `start`."""
    if not steps:
        yield start
        return
    for act, choices in start.steps(one).items():
        for choice in choices:
            history = copy.deepcopy(start)
            history.take(act, *choice)
            for name in ("commit",) if one else (act,) if act in COMMANDS else ():
                command(history, name, told)
            yield from every(history, steps - 1, one, told)


def model(steps: int, one: bool) -> Told:
    """Every history of `steps` steps of a list of one row, of two and of three, on the rule alone."""
    told = Told()
    for size in (1, 2, 3):
        start = History(FIRST, "list", list(ITEMS), [Row(number, ITEMS[number - 1]) for number in range(1, size + 1)])
        start.head_rows = tuple((number, 0) for number in start.numbers)
        for history in every(start, steps, one, told):
            command(history, "fix", told)
            once = history.numbers
            command(history, "fix", told)
            if history.numbers != once:
                told.written_twice.append(str(history))
            told.end(history, refused(history))
    return told


def main() -> None:
    from support.world import World

    argv, one = [word for word in sys.argv[1:] if word != "one"], "one" in sys.argv
    whole = Told()
    if argv[0] == "model":
        whole = model(int(argv[1]), one)
    else:
        root, (first, seeds, histories, steps) = Path(argv[0]), map(int, argv[1:])
        for seed in range(first, first + seeds):
            (root / str(seed)).mkdir(parents=True)
            world = World(root / str(seed))
            try:
                whole.add(Campaign(world, seed, histories, steps, one).run())
            finally:
                world.stop_all()
    print(f"{sum(whole.ends.values())} histories, {whole.answered} answered, {whole.commits} commits:", dict(whole.ends),
          dict(whole.silent))
    for name in ("unread", "written_twice", "asked_again", "red_once_committed", "shown"):
        found = getattr(whole, name)
        print(f"{name}: {len(found)}")
        for line in found:
            print("   ", line)


if __name__ == "__main__":
    main()
