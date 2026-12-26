"""Drawn histories of two branches that a merge, a squash or a rebase joins, and what became of each citation, against
what its author meant (ADR-6.2). Nothing here asks the engine for a meaning: each citation keeps the items that it may
mean, from the hand that wrote it to the line that git or an author made of it in a join.

    PYTHONPATH=src:tests python -m support.pendingbranches <directory> <merge|cross|squash|rebase> <histories> <rounds> <seed>…

Each history has an Entry and a file of its own. On each branch its author makes one change by commit, runs `tessr fix`
and answers in full. A join keeps the text that git made with no conflict; elsewhere its author writes the right rows,
or one side whole, or each row as the side that changed it left it, or the address of one side with the words of the
other. The command prints the counts, and each history to look at."""

from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path

from support.pending import DOCUMENTS, Scene, read, rules, unindexed
from support.pendingmerges import kind
from support.world import write_lf

ITEMS = ("Alpha.", "Beta.", "Gamma.")
FIRST = 3
"""The number of the first Entry drawn; the scene holds two of its own."""
MAIN, SIDE = "main", "side"
TURNS = 5
"""How many times an author answers before he is locked in."""
SHAPES = {"list": ("- {}{w}", 1), "table": ("| {} | done{w} |", 1), "apart": ("\n- {}{w}\n\nText {label}.", 1),
          "unlike": ("\nRule {label} is {}{w}.", 1), "pairs": ("- {} beats {}{w}", 2), "data": ("  - {}{w}", 1)}
"""The text of a row, and how many citations it holds; `{label}` is a word that the row alone holds."""
MARKED = {"json": ('    "{}{w}"', 1), "semicolons": ("- {}{w}", 1)}
"""The same for a list whose rows end with a mark, but for the last one."""
ALL = SHAPES | MARKED
MARKS = {"json": (",", ""), "semicolons": (";", ".")}
"""What ends a row of such a list that another one follows, and what ends the last."""
HEADS = {"table": "| rule | state |\n|---|---|\n", "data": "rules:\n"}
ENDS = {"data": "yaml", "json": "json"}

TWICE = "`tessr fix`, run again, changed a file"
MOVED = "`tessr fix` moved a right citation"
SILENT = "a citation is wrong, and nothing is said of its list"
UNTOLD = "a line that two sides mean otherwise, and nothing is said of it"
LOCKED = "a list still red after every answer"
SPLIT = "read otherwise staged than committed, or from the other branch"
REDDENED = "green, then red once committed"
KEPT = "read otherwise once the index was deleted"
JOINED = "one side's address with the other's words, and the bytes of that other side's own line"
BY_BRANCH = "a row written by the numbers of another branch"
BACK = "an item taken out, taken back or exchanged, beside a repair"
OVER = "another row takes the address that a row had in `HEAD`"
OLD = "a conflict answered with the old row of the branch, over the repair of the other"
LEFT = "an item taken out with its row left, and the row out whose repair it reads as"
PAST = "a line with no other alike, committed past the hook while it is asked about"
NAMED = {JOINED, BY_BRANCH, BACK, OVER, PAST, OLD, LEFT}
"""The silent cases of ADR-6.2 that a join of one change by commit can meet: the first in each, for the check told the
branch gives the verdict of the merge (AC-640), the others in a squash or a rebase, which keeps no trace of the branch.
`excuses` gives none of these others to a merge."""


@dataclass(frozen=True)
class Cite:
    number: int
    means: frozenset[str]


@dataclass(frozen=True)
class Row:
    id: int
    cites: tuple[Cite, ...]
    word: int = 0


@dataclass(frozen=True)
class State:
    """One history on one branch."""

    items: tuple[str, ...]
    rows: tuple[Row, ...]
    name: int = 0
    """How many times the file was renamed, as its name says."""

    def place(self, cite: Cite) -> int | None:
        """The number of the item that `cite` means: its own where it holds one of several."""
        held = [self.items.index(item) + 1 for item in sorted(cite.means) if item in self.items]
        return cite.number if cite.number in held else held[0] if held else None

    def right(self, cite: Cite) -> bool:
        return 0 < cite.number <= len(self.items) and self.items[cite.number - 1] in cite.means


@dataclass
class History:
    entry: int
    shape: str
    fresh: int = 0
    log: list[str] = field(default_factory=list)
    alive: bool = True
    twins: dict[int, int] = field(default_factory=dict)
    """The row that a second line of a join stands for too, by its own number."""

    def new(self) -> int:
        self.fresh += 1
        return self.fresh

    def told(self, head: State, now: State) -> set[int]:
        """The rows of `now` of which ADR-6.2 says something, read against `head` alone. A row of two citations is not
        read here."""
        if ALL[self.shape][1] > 1:
            return set()
        out = set()
        for key in {self.alike(row) for row in now.rows}:
            old, new = ([row for row in state.rows if self.alike(row) == key] for state in (head, now))
            one = read(head.items, tuple(row.cites[0].number for row in old), now.items,
                       tuple(row.cites[0].number for row in new))
            out |= {new[place].id for place in {*one.rewrites, *one.asked, *one.refused, *one.waiting}}
        return out

    def alike(self, row: Row) -> tuple[int, int]:
        """What two lines alike have in common."""
        return row.word, row.id if self.shape == "unlike" else 0

    def cited(self, row: Row) -> tuple[object, ...]:
        """The bytes of the line that holds the citations of `row`."""
        return self.alike(row), *(cite.number for cite in row.cites)

    def lines(self, state: State) -> list[str]:
        """The line of each row of `state`, with the mark that ends it."""
        follows, last = MARKS.get(self.shape, ("", ""))
        return [self.line(row) + (follows if place < len(state.rows) else last) for place, row in enumerate(state.rows, 1)]

    def line(self, row: Row) -> str:
        """The line of `row`, without the mark that ends it."""
        words = f"{' #' if self.shape == 'data' else ','} kept {row.word}" if row.word else ""
        text = ALL[self.shape][0].replace("{w}", words).replace("{label}", f"{self.entry}-{row.id}")
        for cite in row.cites:
            text = text.replace("{}", f"DEC-{self.entry}.{cite.number}", 1)
        return text

    def text(self, state: State) -> str:
        rows = "".join(f"{line}\n" for line in self.lines(state))
        if self.shape == "json":
            tail = "".join(f'\n  "text {self.entry}-{place}": "that follows",\n' for place in range(6))
            text = f'{{\n  "file": {self.entry},\n  "rules": [\n{rows}  ],\n{tail}  "end": 0\n}}\n'
            json.loads(text)
            return text
        mark = "#" if self.shape == "data" else "The"
        tail = "".join(f"\n{mark} text {self.entry}-{place} that follows.\n" for place in range(6))
        return f"{mark} file {self.entry}.\n\n{HEADS.get(self.shape, '')}{rows}{tail}"

    def file(self, state: State) -> str:
        return f"h{self.entry}/cites-{state.name}.{ENDS.get(self.shape, 'md')}"

    @property
    def document(self) -> str:
        return f"{DOCUMENTS}/DEC-{self.entry}.md"


# One change of an author

def changes(state: State, history: History, renames: bool) -> dict[str, float]:
    out = {"insert": 3.0, "row added": 2.0, "file renamed": 0.5 if renames else 0.0}
    if len(state.items) > 2:
        out |= {"delete": 2.0, "exchange": 2.0}
    if state.rows:
        out |= {"retarget": 1.5, "word": 1.0, "row out": 1.5}
    if any(row.word for row in state.rows):
        out["word out"] = 1.0
    if len(state.rows) > 1:
        out["rows exchanged"] = 1.0
    return out


def changed(state: State, history: History, draw: random.Random, renames: bool) -> State:
    """`state` after one change, each citation that it writes by the number its item has there."""
    odds = changes(state, history, renames)
    act = draw.choices(list(odds), list(odds.values()))[0]
    items, rows, name = list(state.items), list(state.rows), state.name
    place = 0
    if act == "insert":
        place = draw.choice([0, 0, 1, len(items)])
        items.insert(place, f"New {history.new()}.")
    elif act == "delete":
        place = draw.randrange(len(items))
        items.pop(place)
    elif act == "exchange":
        place = draw.randrange(len(items) - 1)
        items[place:place + 2] = reversed(items[place:place + 2])
    elif act == "row added":
        place = draw.choice([0, len(rows)])
        rows.insert(place, Row(history.new(), tuple(written(items, draw) for _ in range(ALL[history.shape][1]))))
    elif act == "row out":
        place = draw.randrange(len(rows))
        rows.pop(place)
    elif act == "rows exchanged":
        place = draw.randrange(len(rows) - 1)
        rows[place:place + 2] = reversed(rows[place:place + 2])
    elif act == "retarget":
        place = draw.randrange(len(rows))
        which = draw.randrange(len(rows[place].cites))
        cites = list(rows[place].cites)
        cites[which] = written(items, draw)
        rows[place] = replace(rows[place], cites=tuple(cites))
    elif act == "word":
        place = draw.randrange(len(rows))
        rows[place] = replace(rows[place], word=history.new())
    elif act == "word out":
        place = draw.choice([place for place, row in enumerate(rows) if row.word])
        rows[place] = replace(rows[place], word=0)
    elif act == "file renamed":
        name = history.new()
    history.log.append(f"{act} {place}")
    return State(tuple(items), tuple(rows), name)


def written(items: list[str], draw: random.Random) -> Cite:
    number = draw.randrange(len(items)) + 1
    return Cite(number, frozenset({items[number - 1]}))


# The join of two sides, by the identity of each item and of each row

def joined_order(base: list, ours: list, theirs: list) -> list:
    """The three-way join of three orders of distinct things."""
    kept = [one for one in ours if one in theirs or one not in base]
    for place, one in enumerate(theirs):
        if one in ours or one in base:
            continue
        before = [kept.index(other) for other in theirs[:place] if other in kept]
        kept.insert(max(before) + 1 if before else 0, one)
    common = [one for one in base if one in ours and one in theirs]
    if [one for one in ours if one in common] == common:
        order = iter([one for one in theirs if one in common])
        kept = [next(order) if one in common else one for one in kept]
    return kept


def three_ways(base, ours, theirs):
    """What a three-way join keeps of one value, or None where both sides changed it, each its own way."""
    return theirs if ours == base else ours if theirs == base or ours == theirs else None


class Join:
    """One history where `ours` and `theirs` meet, `base` where they parted."""

    def __init__(self, history: History, base: State, ours: State, theirs: State):
        self.history, self.base, self.ours, self.theirs = history, base, ours, theirs
        self.rows = [{row.id: row for row in state.rows} for state in (base, ours, theirs)]
        self.twofold: set[int] = set()
        """Each line with no other alike to which the two sides gave two items, and that git merged."""

    def items(self) -> tuple[str, ...]:
        return tuple(joined_order(list(self.base.items), list(self.ours.items), list(self.theirs.items)))

    def name(self) -> int:
        return self.ours.name if self.ours.name != self.base.name else self.theirs.name

    def means(self, ident: int, which: int) -> frozenset[str]:
        """What the two sides mean by one citation of the row `ident`."""
        base, ours, theirs = (rows[ident].cites[which].means if ident in rows else None for rows in self.rows)
        if ours is None or theirs is None:
            return ours or theirs or base
        kept = three_ways(base, ours, theirs)
        return kept if kept is not None else ours | theirs

    def by_author(self, items: tuple[str, ...], draw: random.Random, ways: tuple[str, ...]) -> tuple[str, tuple[Row, ...]]:
        """The rows that the author of the join writes, and how he made them."""
        way = draw.choice(ways)
        if way in ("ours whole", "theirs whole"):
            return way, (self.ours if way == "ours whole" else self.theirs).rows
        order = joined_order(*([row.id for row in state.rows] for state in (self.base, self.ours, self.theirs)))
        rows = []
        for ident in order:
            base, ours, theirs = (held.get(ident) for held in self.rows)
            if ours is None or theirs is None:
                row = ours or theirs
            else:
                cites, takes = [], draw.random() < 0.5
                for which, (mine, his) in enumerate(zip(ours.cites, theirs.cites)):
                    old = base.cites[which].number if base else None
                    taken = his if mine.number == old else mine if his.number == old else mine if takes else his
                    same = mine.number == his.number or old in (mine.number, his.number)
                    cites.append(Cite(taken.number, self.means(ident, which) if same else taken.means))
                word = three_ways(base.word if base else None, ours.word, theirs.word)
                row = Row(ident, tuple(cites), word if word is not None else draw.choice([ours.word, theirs.word]))
            if way == "right":
                row = self.righted(row, items)
                if row is None:
                    continue
            rows.append(row)
        return way, tuple(rows)

    def righted(self, row: Row, items: tuple[str, ...]) -> Row | None:
        state, cites = State(items, ()), []
        for cite in row.cites:
            if (number := state.place(cite)) is None:
                return None
            cites.append(Cite(number, frozenset({items[number - 1]})))
        return replace(row, cites=tuple(cites))

    def by_git(self, text: str) -> tuple[Row, ...] | None:
        """The rows of the text that git made, each with what the sides it comes from mean by it; None where this reading
        of the join does not give that text."""
        states = (self.base, self.ours, self.theirs)
        rows = []
        for line, sources in diff3(*(list(zip(self.history.lines(state), state.rows)) for state in states)) or ():
            row = sources[0]
            means = [self.lone(source) or tuple(cite.means for cite in source.cites) for source in sources]
            cites = tuple(replace(cite, means=frozenset().union(*meant)) for cite, meant in zip(row.cites, zip(*means)))
            rows.append(replace(row, cites=cites))
        for place, row in enumerate(rows):
            if any(row.id == other.id for other in rows[:place]):
                rows[place] = replace(row, id=self.history.new())
                self.history.twins[rows[place].id] = row.id
        state = State((), tuple(rows))
        return tuple(rows) if self.history.text(state) == text else None

    def lone(self, row: Row) -> tuple[frozenset[str], ...] | None:
        """What the two sides mean by a line with no other alike on any side, the change of either one heard, though git
        kept the bytes of the other; None in a list, where a row that a side turns to another item is another row."""
        for held in self.rows:
            alike = [other.id for other in held.values() if self.history.alike(other) == self.history.alike(row)]
            if len(alike) > 1 or (row.id in held and alike != [row.id]):
                return None
        meant = tuple(self.means(row.id, which) for which in range(len(row.cites)))
        if any(len(means) > 1 for means in meant):
            self.twofold.add(row.id)
        return meant

    def excused(self, row: Row, rows: tuple[Row, ...], items: tuple[str, ...]) -> bool:
        """Whether `row`, as the author of the join wrote it, has the address of one side with the words of the other,
        and the bytes of that other side's own line, as it was or as repaired. The rows of a list have the same words,
        so one that he took from a side beside a row of the other is such a line too."""
        ident = self.history.twins.get(row.id, row.id)
        mine = [state for state, held in zip((self.ours, self.theirs), self.rows[1:]) if ident in held and
                self.history.cited(held[ident]) == self.history.cited(row) and
                all(one.means & two.means for one, two in zip(held[ident].cites, row.cites))]
        if any(self.whole(state, rows) for state in mine):
            return False
        others = [state for state in (self.ours, self.theirs) if len(mine) != 1 or state is not mine[0]]
        return any(self.history.cited(row) in map(self.history.cited, (other, self.righted(other, items) or other))
                   and not all(one.means & two.means for one, two in zip(other.cites, row.cites))
                   for state in others for other in state.rows)

    def whole(self, state: State, rows: tuple[Row, ...]) -> bool:
        return [self.history.line(row) for row in state.rows] == [self.history.line(row) for row in rows]

    def old_rows(self, rows: tuple[Row, ...]) -> bool:
        """Whether `rows` are the whole list of one side, and the other side had repaired one of its rows."""
        for state, other in ((self.ours, self.theirs), (self.theirs, self.ours)):
            held = {row.id: row for row in other.rows}
            if self.whole(state, rows) and not self.whole(other, rows) and any(
                    row.id in held and held[row.id].cites != row.cites and
                    all(one.means == two.means for one, two in zip(held[row.id].cites, row.cites)) for row in state.rows):
                return True
        return False

    def lost_choice(self) -> bool:
        """Whether one side turned a line to another item with the bytes it had where the sides parted, and the other
        side changed it: git keeps the other's line."""
        was, mine, his = self.rows
        return any(side[ident].cites != row.cites and self.history.line(side[ident]) == self.history.line(row) and
                   ident in other and self.history.line(other[ident]) != self.history.line(row)
                   for ident, row in was.items() for side, other in ((mine, his), (his, mine)) if ident in side)


def matches(one: list[str], two: list[str]) -> list[tuple[int, int]]:
    """A longest common subsequence, as places in both."""
    sizes = [[0] * (len(two) + 1) for _ in range(len(one) + 1)]
    for i in reversed(range(len(one))):
        for j in reversed(range(len(two))):
            sizes[i][j] = sizes[i + 1][j + 1] + 1 if one[i] == two[j] else max(sizes[i + 1][j], sizes[i][j + 1])
    out, i, j = [], 0, 0
    while i < len(one) and j < len(two):
        if one[i] == two[j]:
            out.append((i, j))
            i, j = i + 1, j + 1
        elif sizes[i + 1][j] >= sizes[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def diff3(base, ours, theirs) -> list[tuple[str, list[Row]]] | None:
    """The lines of a three-way join with no conflict, each with the rows it stands for; None on a conflict. A line that
    one side alone changed is that side's; one that both changed stands for a row of each."""
    texts = [[line for line, _ in side] for side in (base, ours, theirs)]
    mine, his = dict(matches(texts[0], texts[1])), dict(matches(texts[0], texts[2]))
    out: list[tuple[str, list[Row]]] = []
    at, a, b = 0, 0, 0
    for stop in [*(place for place in range(len(base)) if place in mine and place in his), len(base)]:
        a_stop, b_stop = (mine[stop], his[stop]) if stop < len(base) else (len(ours), len(theirs))
        chunks = base[at:stop], ours[a:a_stop], theirs[b:b_stop]
        old, one, two = ([line for line, _ in chunk] for chunk in chunks)
        if one == two and one != old:
            out += [(line, [row, other]) for (line, row), (_, other) in zip(chunks[1], chunks[2])]
        elif one == old or two == old:
            out += [(line, [row]) for line, row in (chunks[2] if one == old else chunks[1])]
        else:
            return None
        if stop < len(base):
            (line, was), (_, row), (_, other) = base[stop], ours[a_stop], theirs[b_stop]
            kept = three_ways(was, row, other)
            out.append((line, [row, other] if kept is None else [kept]))
        at, a, b = stop + 1, a_stop + 1, b_stop + 1
    return out


# The campaign

@dataclass
class Told:
    counts: Counter = field(default_factory=Counter)
    shown: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    """Each history that breaks a property, by the property."""
    named: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    """Each history that ended wrong and green in a case that ADR-6.2 names, by that case."""

    def add(self, other: "Told") -> None:
        self.counts.update(other.counts)
        for name in ("shown", "named"):
            for key, value in getattr(other, name).items():
                getattr(self, name)[key] += value


class Campaign:
    def __init__(self, world, seed: int, histories: int, how: str, whole: bool = True, shapes: tuple[str, ...] = tuple(SHAPES)):
        """`whole` is False for authors who never answer a conflict with one side whole."""
        self.ways = ("right", "right", "ours whole", "theirs whole", "as they stand", "as they stand") if whole else (
            "right", "as they stand")
        self.random, self.how, self.seed = random.Random(f"{how} {seed}"), how, seed
        self.told, self.scene = Told(), Scene(world)
        self.all = [History(entry, self.random.choice(shapes)) for entry in range(FIRST, FIRST + histories)]
        self.now: dict[int, State] = {}
        for history in self.all:
            size, wide = self.random.choice([1, 2, 2, 3]), ALL[history.shape][1]
            rows = [Row(history.new(), tuple(Cite(number, frozenset({ITEMS[number - 1]}))
                                             for number in [(start + step) % 3 + 1 for step in range(wide)]))
                    for start in range(size)]
            self.now[history.entry] = State(ITEMS, tuple(rows))
        self.write()
        adopted = self.scene.tessr("adopt", DOCUMENTS, "--json")
        if adopted.code != 0:
            raise RuntimeError(adopted.out)
        self.commit("a list for each history")
        self.scene.git("branch", SIDE)
        self.tips = {MAIN: dict(self.now), SIDE: dict(self.now)}
        self.base = dict(self.now)

    @property
    def alive(self) -> list[History]:
        return [history for history in self.all if history.alive]

    def write(self) -> None:
        """Every file of every history as its author leaves it, and no other file of his."""
        wanted = {}
        for history in self.all:
            state = self.now[history.entry]
            wanted[history.document] = rules(*state.items, number=history.entry)
            wanted[history.file(state)] = history.text(state)
        for folder in self.scene.repo.glob("h[0-9]*"):
            for path in folder.iterdir():
                if str(path.relative_to(self.scene.repo)) not in wanted:
                    path.unlink()
        for name, text in wanted.items():
            path = self.scene.repo / name
            if not path.exists() or path.read_bytes() != text.encode():
                self.scene.write(name, text)
        self.scene.add()

    def commit(self, message: str, *options: str) -> None:
        self.scene.add()
        self.scene.git("commit", "-q", "--allow-empty", *options, "-m", message)

    def note(self, what: str, history: History, more: object = "", named: bool = False) -> None:
        state = self.now[history.entry]
        rows = [[*((cite.number, "|".join(sorted(cite.means))) for cite in row.cites), row.word] for row in state.rows]
        (self.told.named if named else self.told.shown)[what].append(
            f"{self.how} seed {self.seed} DEC-{history.entry} {history.shape}: {history.log}; now {state.items} {rows}; {more}")

    def found(self, tree: str = "worktree") -> dict[int, list[tuple[int, int, object]]]:
        """Each finding of each history, with the place of its row and of its citation there."""
        places = {}
        for history in self.all:
            state = self.now[history.entry]
            lines = [number for number, line in enumerate(history.text(state).splitlines(), 1)
                     if f"DEC-{history.entry}." in line]
            places[history.file(state)] = (history, lines, history.text(state).splitlines())
        out: dict[int, list] = {history.entry: [] for history in self.all}
        for one in self.scene.found(tree):
            history, lines, text = places[one.file]
            column = int(one.location.rsplit(":", 1)[1])
            starts = [match.start() + 1 for match in re.finditer("DEC-", text[one.line - 1])]
            out[history.entry].append((lines.index(one.line), starts.index(column), one))
        return out

    def fix(self) -> set[int]:
        """`tessr fix`, whose numbers the rows then hold; the histories it changed."""
        self.scene.fix()
        out = set()
        for history in self.all:
            state = self.now[history.entry]
            text = self.scene.text(history.file(state))
            if text == history.text(state):
                continue
            numbers = iter(int(number) for number in re.findall(rf"DEC-{history.entry}\.(\d+)", text))
            rows = tuple(replace(row, cites=tuple(replace(cite, number=next(numbers)) for cite in row.cites))
                         for row in state.rows)
            self.now[history.entry] = after = replace(state, rows=rows)
            assert history.text(after) == text, f"`tessr fix` changed more than an address: {text}"
            out.add(history.entry)
            taken = [new.id for old, new in zip(state.rows, rows) if any(
                state.right(mine) and not after.right(his) for mine, his in zip(old.cites, new.cites))]
            for ident in taken:
                self.wrong(MOVED, history, ident)
        return out

    def settle(self, where: str) -> None:
        """`tessr fix`, then each answer in full, until nothing is said; what ended wrong with nothing said."""
        todo = self.alive
        for turn in range(TURNS):
            self.fix()
            if turn == 0:
                for entry in self.fix():
                    self.note(TWICE, next(one for one in self.all if one.entry == entry), where)
            said = self.found()
            red = [history for history in todo if said[history.entry]]
            for history in (one for one in todo if one not in red):
                self.judge(history, where, bool(turn))
            for history in red:
                if turn == 0:
                    self.count(history, said[history.entry], where)
                self.answer(history, said[history.entry])
            todo = red
            if not todo:
                break
            self.write()
        for history in todo:
            self.note(LOCKED, history, [one.message for *_, one in said[history.entry]])
            self.end(history)
        self.write()

    def count(self, history: History, said: list, where: str) -> None:
        state = self.now[history.entry]
        asked = [(row, which) for row, which, one in said if one.asks]
        if asked:
            self.told.counts[f"{where}: lists asked about"] += 1
            if all(state.right(state.rows[row].cites[which]) and len(state.rows[row].cites[which].means) == 1
                   for row, which in asked) and not self.wrongs(state):
                self.told.counts[f"{where}: lists asked about for nothing"] += 1

    def wrongs(self, state: State) -> list[int]:
        return [row.id for row in state.rows if any(not state.right(cite) for cite in row.cites)]

    def judge(self, history: History, where: str, answered: bool) -> None:
        """A list of which nothing is said: right, or wrong in silence."""
        state = self.now[history.entry]
        if self.joining and not answered and self.twofold[history.entry] & {row.id for row in state.rows}:
            self.note(UNTOLD, history, where)
        for ident in self.wrongs(state):
            self.wrong(SILENT, history, ident, f"{where}{', after an answer' if answered else ''}")
        if self.wrongs(state):
            self.told.counts[f"{where}: lists wrong and unasked"] += 1
            self.end(history)
        else:
            rows = tuple(replace(row, cites=tuple(replace(cite, means=frozenset({state.items[cite.number - 1]}))
                                                  for cite in row.cites)) for row in state.rows)
            self.now[history.entry] = replace(state, rows=rows)

    def wrong(self, what: str, history: History, ident: int, where: str = "") -> None:
        case = self.case(what, history, ident) if self.joining else None
        self.note(f"{what}: {case}" if case else what, history, f"row {ident} {where}", named=case in NAMED)

    def case(self, what: str, history: History, ident: int) -> str | None:
        """The case of ADR-6.2 in which the row `ident` ends wrong and green, None where nothing excuses it. A list of
        which the rule says something, on the change or on a commit made past the hook, is not excused."""
        named = self.cases.get(history.entry, {}).get(ident)
        if self.how in ("merge", "cross"):
            return named
        state, heads = self.now[history.entry], self.replayed[history.entry]
        row = next(row for row in state.rows if row.id == ident)
        if what == MOVED:
            line = history.line(next(row for row in heads[-1][1].rows if row.id == ident))
            held = [[cite.means for cite in other.cites] for head, _ in heads for other in head.rows
                    if history.line(other) == line]
            if any(means != [cite.means for cite in row.cites] for means in held):
                self.over.add((history.entry, ident))
        if (history.entry, ident) in self.over:
            return OVER
        if self.how == "squash":
            return None if ident in history.told(heads[0][0], state) else named
        for head, then in heads:
            if ident in history.told(head, then):
                same = [other for other in state.rows if history.alike(other) == history.alike(row)]
                return PAST if len(same) == 1 else None
        return named

    joining = False
    twofold: dict[int, set[int]] = {}
    over: set[tuple[int, int]] = set()
    """Each row that `tessr fix` moved since the join, the bytes of a row of `HEAD` that means another item."""
    replayed: dict[int, list[tuple[State, State]]] = {}
    cases: dict[int, dict[int, str]] = {}

    def answer(self, history: History, said: list) -> None:
        """One edit: each line that something is said of, on the items it means and with a word of its own, or out where
        an item is gone. A row that waits for another is left."""
        state = self.now[history.entry]
        places = {row for row, _, one in said if not one.waits}
        rows = []
        for place, row in enumerate(state.rows):
            if place not in places:
                rows.append(row)
            elif all(state.place(cite) is not None for cite in row.cites):
                cites = tuple(Cite(number := state.place(cite), frozenset({state.items[number - 1]})) for cite in row.cites)
                rows.append(replace(row, cites=cites, word=history.new()))
        self.now[history.entry] = replace(state, rows=tuple(rows))
        history.log.append("answered")

    def end(self, history: History) -> None:
        history.alive = False
        self.now[history.entry] = replace(self.now[history.entry], rows=())

    def check_commit(self, where: str) -> None:
        for history in self.alive:
            if said := self.found_at_head[history.entry]:
                self.note(REDDENED, history, f"{where}: {[one.message for *_, one in said]}")
                self.end(history)

    def work(self, branch: str, count: int) -> None:
        """`count` commits on `branch`, one change in each history by commit."""
        self.scene.git("switch", "-q", branch)
        self.now = dict(self.tips[branch])
        for history in self.all:
            history.log.append(f"| {branch}:")
            if not history.alive:
                self.now[history.entry] = replace(self.now[history.entry], rows=())
        for _ in range(count):
            for history in self.alive:
                self.now[history.entry] = changed(self.now[history.entry], history, self.random, renames=True)
            self.write()
            self.settle("alone")
            self.commit("a change")
            self.told.counts["changes on a branch"] += len(self.alive)
        self.found_at_head = self.found("HEAD")
        self.check_commit("alone")
        self.write()
        if self.scene.git("status", "--porcelain"):
            self.commit("ended")
        self.tips[branch] = dict(self.now)

    # A join

    def join(self, base: dict[int, State], ours: dict[int, State], theirs: dict[int, State]) -> None:
        """The files of a join in progress, as git or their author leaves them, and the case that would excuse each row."""
        self.cases, self.twofold = {}, {}
        for history in self.all:
            entry = history.entry
            if not history.alive:
                self.now[entry] = replace(ours[entry], rows=())
                continue
            one = Join(history, base[entry], ours[entry], theirs[entry])
            items = self.git_items(history) or one.items()
            if len(items) < 2:
                items = one.items() if len(one.items()) > 1 else (*items, f"New {history.new()}.")
            state = State(items, (), one.name())
            path = self.scene.repo / history.file(state)
            both = ours[entry].name != theirs[entry].name != base[entry].name != ours[entry].name
            rows = one.by_git(path.read_text("utf-8")) if path.exists() and not both else None
            way = "git"
            if rows is None:
                clean = path.exists() and "<<<<" not in path.read_text("utf-8")
                self.told.counts["joins with no conflict that this reading does not give"] += clean and not both
                way, rows = one.by_author(items, self.random, self.ways)
            self.told.counts[f"joins by {way}"] += 1
            self.told.counts["joins with the old rows of one side"] += one.old_rows(rows)
            self.told.counts["joins with a choice in the bytes of the base"] += one.lost_choice()
            self.now[entry] = replace(state, rows=rows)
            self.twofold[entry] = one.twofold if way == "git" else set()
            self.cases[entry] = self.excuses(history, one, self.now[entry], way)
            self.replayed.setdefault(entry, []).append((ours[entry], self.now[entry]))
            history.log.append(f"| joined, {way}:")
        self.write()

    def git_items(self, history: History) -> tuple[str, ...] | None:
        path = self.scene.repo / history.document
        text = path.read_text("utf-8") if path.exists() else ""
        items = tuple(re.findall(r"^- (.*)$", text, re.M))
        return items if text == rules(*items, number=history.entry) and len(set(items)) == len(items) else None

    def excuses(self, history: History, one: Join, state: State, way: str) -> dict[int, str]:
        """The case of ADR-6.2 that covers each row, if it ends wrong with nothing said."""
        if self.how in ("merge", "cross"):
            return {row.id: JOINED for row in state.rows if way != "git" and one.excused(row, state.rows, state.items)}
        out = {row.id: JOINED for row in state.rows if way != "git" and one.excused(row, state.rows, state.items)}
        before = {row.id: row for row in one.ours.rows}
        branch = {row.id: row for row in one.theirs.rows}
        orders = [[item for item in side.items if item in state.items] for side in (one.base, one.ours, one.theirs, state)]
        back = any(set(side.items) - set(state.items) for side in (one.base, one.ours, one.theirs)) or any(
            [item for item in two if item in first] != [item for item in first if item in two]
            for first in orders for two in orders)
        kept = {history.twins.get(row.id, row.id) for row in state.rows}
        for row in state.rows:
            ident = history.twins.get(row.id, row.id)
            head, his = before.get(ident), branch.get(ident)
            if head is not None and any(not cite.means & set(state.items) for cite in row.cites) and any(
                    gone.id not in kept and history.cited(one.righted(gone, state.items) or gone) == history.cited(row)
                    for gone in one.ours.rows):
                out[row.id] = LEFT
                continue
            if his is None or not any(one.theirs.place(cite) != state.place(cite) for cite in his.cites):
                continue
            if head is None or head.word != row.word or any(mine.means != other.means
                                                            for mine, other in zip(head.cites, his.cites)):
                out[row.id] = BY_BRANCH
            elif back:
                out[row.id] = BACK
            else:
                out[row.id] = OLD
        return out

    def merged(self, onto: str, other: str) -> None:
        self.scene.git("switch", "-q", onto)
        self.scene.world.git(self.scene.repo, "merge", "--no-ff", "--no-commit", other, check=False)
        for history in self.all:
            history.log.append(f"| {other} into {onto}")
        self.join(self.base, self.tips[onto], self.tips[other])
        self.told.counts["merges"] += len(self.alive)
        self.compare(onto, other)
        self.joining = True
        self.settle("merge")
        self.joining = False
        self.commit(f"{other} merged into {onto}")
        self.found_at_head = self.found("HEAD")
        self.check_commit("merge")

    def compare(self, onto: str, other: str) -> None:
        """The verdicts of the merge in progress on either branch, and of the commit it becomes."""
        git, inside = self.scene.git, self.scene.repo / ".git"
        ours, theirs, tree = git("rev-parse", onto), git("rev-parse", other), git("write-tree")
        assert (inside / "MERGE_HEAD").read_text("utf-8").strip() == theirs, "no merge is in progress"

        def keys(tree_read: str) -> dict[int, list]:
            return {entry: sorted((row, which, one.code, kind(one.next)) for row, which, one in said)
                    for entry, said in self.found(tree_read).items()}

        read = {"staged": keys("staged")}
        (inside / "MERGE_HEAD").unlink()
        for name, parents in (("committed", (ours, theirs)), ("committed on the other", (theirs, ours))):
            git("reset", "-q", "--soft", git("commit-tree", tree, "-m", "trial", *(
                word for parent in parents for word in ("-p", parent))))
            read[name] = keys("HEAD")
        for name, head, merging in (("staged on the other", theirs, ours), (None, ours, theirs)):
            (inside / "MERGE_HEAD").unlink(missing_ok=True)
            git("reset", "-q", "--soft", head)
            write_lf(inside / "MERGE_HEAD", merging + "\n")
            if name:
                read[name] = keys("staged")
        for history in self.alive:
            answers = {name: said[history.entry] for name, said in read.items()}
            if any(answer != answers["staged"] for answer in answers.values()):
                self.note(SPLIT, history, answers)

    def squashed(self) -> None:
        self.scene.git("switch", "-q", MAIN)
        self.scene.world.git(self.scene.repo, "merge", "--squash", SIDE, check=False)
        self.replayed, self.over = {}, set()
        self.join(self.base, self.tips[MAIN], self.tips[SIDE])
        self.told.counts["squashes"] += len(self.alive)
        self.joining = True
        self.settle("squash")
        self.joining = False
        self.commit("the branch squashed")

    def rebased(self, steps: list[tuple[str, dict[int, State], dict[int, State]]]) -> None:
        """Each commit of the branch replayed on main, with no hook; then what its author is asked, in a new commit."""
        self.scene.git("switch", "-q", MAIN)
        ours, cases, self.replayed, self.over = dict(self.tips[MAIN]), defaultdict(dict), {}, set()
        for commit, before, after in steps:
            self.scene.world.git(self.scene.repo, "cherry-pick", "--no-commit", commit, check=False)
            self.join(before, ours, after)
            for entry, named in self.cases.items():
                cases[entry] = named | cases[entry]
            self.commit("replayed", "--no-verify")
            ours = dict(self.now)
        self.told.counts["rebases"] += len(self.alive)
        self.cases, self.joining = dict(cases), True
        self.settle("rebase")
        self.joining = False
        self.commit("what the rebase asked")

    def run(self, rounds: int) -> Told:
        for _ in range(rounds):
            if len(self.alive) < 1:
                break
            self.work(MAIN, self.random.choice([1, 2]))
            if self.how == "rebase":
                steps, before = [], dict(self.tips[SIDE])
                for _ in range(self.random.choice([1, 2])):
                    self.work(SIDE, 1)
                    steps.append((self.scene.git("rev-parse", "HEAD"), before, dict(self.tips[SIDE])))
                    before = dict(self.tips[SIDE])
                self.rebased(steps)
            else:
                self.work(SIDE, self.random.choice([1, 2]))
                if self.how == "squash":
                    self.squashed()
            if self.how in ("squash", "rebase"):
                self.tips = {MAIN: dict(self.now), SIDE: dict(self.now)}
                self.base = dict(self.now)
                self.scene.git("branch", "-q", "-f", SIDE, MAIN)
                continue
            onto, other = self.random.choice([(MAIN, SIDE), (SIDE, MAIN)])
            tips, first = {branch: self.scene.git("rev-parse", branch) for branch in (MAIN, SIDE)}, dict(self.tips)
            self.merged(onto, other)
            result = dict(self.now)
            if self.how == "cross":
                self.scene.git("branch", "-q", "-f", "second", tips[other])
                self.tips = {"second": first[other], onto: first[onto]}
                self.scene.git("branch", "-q", "-f", "was", tips[onto])
                self.tips["was"] = first[onto]
                self.merged("second", "was")
                self.scene.git("branch", "-q", "-f", other, "second")
                self.tips, self.base = {onto: result, other: dict(self.now)}, first[other]
            else:
                self.base = first[other]
                self.tips = {**first, onto: result}
                if self.random.random() < 0.5:
                    self.scene.git("branch", "-q", "-f", other, onto)
                    self.tips[other], self.base = dict(result), dict(result)
        self.found_at_head, tree = self.found("HEAD"), "HEAD"
        unindexed(self.scene)
        for entry, said in self.found(tree).items():
            if [(row, which, one) for row, which, one in said] != self.found_at_head[entry]:
                self.note(KEPT, next(one for one in self.all if one.entry == entry))
        return self.told


def main() -> None:
    from support.world import World

    root, how, histories, rounds = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    whole = Told()
    for seed in map(int, sys.argv[5:]):
        (root / f"{how}-{seed}").mkdir(parents=True)
        world = World(root / f"{how}-{seed}")
        campaign = Campaign(world, seed, histories, how, shapes=tuple(ALL))
        try:
            campaign.run(rounds)
        finally:
            world.stop_all()
        whole.add(campaign.told)
        print(f"{how} seed {seed}: {dict(campaign.told.counts)}", flush=True)
        for name in ("named", "shown"):
            for what, found in getattr(campaign.told, name).items():
                print(f"  {name}: {what}: {len(found)}")
                for line in found:
                    print("     ", line, flush=True)
    print("ALL", dict(whole.counts), {what: len(found) for what, found in whole.named.items()},
          {what: len(found) for what, found in whole.shown.items()})


if __name__ == "__main__":
    main()
