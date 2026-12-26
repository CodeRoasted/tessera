"""A change not committed yet, read against `HEAD` (ADR-6.2): a repository whose rules are lists of items and whose
files cite them by number, the commands an author runs between two commits, what `check` says of each line, and two
judges that never ask the engine.

`read` is the rule for the rows of a list as ADR-6.2 states it. `Sitting` is an author at work who knows which item each
of his rows means, so that a list can be judged against his intent."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from support.world import FORMS_REGISTRIES, index_root, local_repo_with, removed, write_lf

DOCUMENTS = "docs/dec"
RULES, OTHERS = f"{DOCUMENTS}/DEC-1.md", f"{DOCUMENTS}/DEC-2.md"
ALPHA, BETA, GAMMA, NEW, TWO = "Alpha.", "Beta.", "Gamma.", "New.", "Two."
RED, BLUE = "Red.", "Blue."
FIX = "tessr fix"
TEXT_PREFIX = "DEC"


def rules(*items: str, number: int = 1) -> str:
    return f"# {TEXT_PREFIX}-{number} — Rules {number}\n\n" + "".join(f"- {item}\n" for item in items)


def at(number: int, entry: int = 1) -> str:
    return f"{TEXT_PREFIX}-{entry}.{number}"


def bare(*numbers: int) -> str:
    """A list of bare ids."""
    return "# List\n\n" + "".join(f"- {at(n)}\n" for n in numbers)


def table(*numbers: int) -> str:
    return "# Table\n\n| rule | state |\n|---|---|\n" + "".join(f"| {at(n)} | done |\n" for n in numbers)


def headed(*numbers: int) -> str:
    """One row under a heading of its own for each number."""
    return "# Parts\n" + "".join(f"\n## Part {part}\n\n- {at(n)}\n" for part, n in enumerate(numbers, 1))


def sentences(*numbers: int) -> str:
    return "# Notes\n" + "".join(f"\nSee {at(n)} for it.\n" for n in numbers)


def ended(*numbers: int) -> str:
    """A table with no closing bar, whose rows end with `;` and the last one with `.`."""
    return "rule | state\n---|---\n" + "".join(f"{at(n)} | done{';' if place < len(numbers) else '.'}\n"
                                             for place, n in enumerate(numbers, 1))


def json_list(*numbers: int) -> str:
    """A JSON list, whose last row has no comma."""
    return "[\n" + "".join(f'  "{at(n)}"{"," if place < len(numbers) else ""}\n' for place, n in enumerate(numbers, 1)) + "]\n"


def semicolons(*numbers: int) -> str:
    """A list whose rows end with `;`, and the last one with `.`."""
    return "# List\n\n" + "".join(f"- {at(n)}{';' if place < len(numbers) else '.'}\n" for place, n in enumerate(numbers, 1))


def data(*numbers: int) -> str:
    """A data file: a list whose values are the addresses."""
    return "rules:\n" + "".join(f"  - {at(n)}\n" for n in numbers)


ROWS = {"list": ("list.md", bare), "table": ("table.md", table), "headings": ("parts.md", headed),
        "sentences": ("notes.md", sentences), "data": ("config/rules.yaml", data)}
"""Each shape in which lines are alike: its file, and the text that holds a row for each number."""

MARKED = {"json": ("rules.json", json_list), "semicolons": ("list.md", semicolons),
          "table that ends": ("ended.md", ended)}
"""Each list whose rows end with a mark that its last row lacks, or has another one for."""

LONE = {"sentence": ("notes.md", "See {} for the cache.\n"), "row": ("list.md", "# List\n\n- {}\n"),
        "cell": ("table.md", "| rule | state |\n|---|---|\n| {} | done |\n"),
        "under a heading": ("parts.md", "# Parts\n\n## Cache\n\nSee {}.\n"),
        "in a heading": ("parts.md", "# Parts\n\n## What {} asks\n\nText.\n"),
        "data": ("config/rule.yaml", "rule: {}\n")}
"""Each shape of a line with no other alike: its file, and its text with the address left out."""


def built(world, name: str) -> Path:
    return local_repo_with(world, {RULES: rules(ALPHA, BETA, GAMMA), OTHERS: rules(RED, BLUE, number=2)}, name=name,
                           adopt=(DOCUMENTS,))


def unindexed(scene: "Scene") -> None:
    """The Derived index of the clone deleted, its engine stopped first."""
    scene.tessr("system", "engine", "stop")
    removed(index_root(scene.repo))


def clones(world, files: dict[str, str], *names: str, history=lambda seed: None) -> list["Scene"]:
    """Clones of one remote, on one commit, that hold `files`; `history` makes the commits that follow in the seed."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {
        RULES: rules(ALPHA, BETA, GAMMA), OTHERS: rules(RED, BLUE, number=2)})
    seed = Scene(world, repo=world.root / "seed")
    world.git(seed.repo, "fetch", "-q", "origin")
    world.record_default(seed.repo, remote)
    for step in (("setup", "converge", "--json"), ("adopt", DOCUMENTS, "--json")):
        done = seed.tessr(*step)
        assert done.code == 0, done.out + done.err
    for name, text in files.items():
        seed.write(name, text)
    seed.commit("the files that cite")
    history(seed)
    world.git(seed.repo, "push", "-q", "origin", "main")
    out = [Scene(world, repo=world.clone(remote, name)) for name in names]
    for scene in out:  # its first command fetches the ledgers, and says so
        scene.found()
    return out


@dataclass(frozen=True)
class Found:
    """One finding of `check --json`."""

    code: str
    location: str
    message: str
    next: str
    expected: str
    found: str

    @property
    def file(self) -> str:
        return self.location.rsplit(":", 2)[0]

    @property
    def line(self) -> int:
        return int(self.location.rsplit(":", 2)[1])

    @property
    def asks(self) -> bool:
        """Whether it is a question: stale, and neither `tessr fix` nor another line is what it says to do."""
        return self.code == "E-CITE-STALE" and self.next != FIX and not self.waits

    @property
    def waits(self) -> bool:
        """Whether its repair waits for another line, whose section is gone."""
        return self.code == "E-CITE-STALE" and re.fullmatch(r"answer line \d+ first", self.next) is not None

    @property
    def verdict(self) -> object:
        """What it says of its row, in the words of `Reading.owed`."""
        if self.asks or self.code != "E-CITE-STALE":
            return "asked" if self.asks else "refused"
        number = int(self.expected.rsplit(".", 1)[1])
        return f"waits for {number}" if self.waits else number


class Scene:
    """The repository, and the commands of its author."""

    def __init__(self, world, files: dict[str, str] | None = None, repo: Path | None = None):
        self.world = world
        self.repo = repo or world.from_template("repo", "pending", built)
        if files:
            for name, text in files.items():
                self.write(name, text)
            world.commit_all(self.repo, "the files that cite")
            checked = self.tessr("check", "--tree", "HEAD")
            if checked.code != 0:
                raise RuntimeError(f"the scene is not green before the change: {checked.err}")

    def write(self, name: str, text: str) -> None:
        (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
        write_lf(self.repo / name, text)

    def items(self, *items: str) -> None:
        """The items of the rules, from now on."""
        self.write(RULES, rules(*items))

    def text(self, name: str) -> str:
        return (self.repo / name).read_text("utf-8")

    def tessr(self, *argv: str, **options):
        return self.world.tessr(self.repo, *argv, **options)

    def git(self, *argv: str) -> str:
        return self.world.git(self.repo, *argv)

    def add(self) -> None:
        self.git("add", "-A")

    def commit(self, message: str = "a change") -> str:
        """The whole tree committed; this clone has no hook."""
        return self.world.commit_all(self.repo, message)

    def fix(self, *paths: str) -> bool:
        """`tessr fix`, and whether it changed a file."""
        before = self.contents()
        said = self.tessr("fix", *paths)
        if "fixed: " not in said.out:
            raise RuntimeError(f"`tessr fix` did not run: {said}")
        return self.contents() != before

    def contents(self) -> dict[str, bytes]:
        return {str(path.relative_to(self.repo)): path.read_bytes() for path in sorted(self.repo.rglob("*"))
                if path.is_file() and ".git" not in path.relative_to(self.repo).parts}

    def found(self, tree: str = "worktree") -> list[Found]:
        """Every finding of `check` on `tree`, whose exit agrees."""
        answer = self.tessr("check", "--tree", tree, "--json")
        errors = answer.json()["errors"]
        assert answer.code == (1 if errors else 0), answer.out
        return [Found(*(error.get(key, "") for key in ("code", "location", "message", "next", "expected", "found")))
                for error in errors]

    def asked(self, tree: str = "worktree") -> list[Found]:
        """The findings, each of which must be a question."""
        found = self.found(tree)
        assert all(one.asks for one in found), f"a finding is no question: {found}"
        return found


def next_of_rows(count: int, committed: bool = False) -> str:
    """The `next:` of a question about `count` rows alike, on a pending change or on a commit."""
    where, they, what = (("this line", "it", "address") if count == 1 else
                         (f"each of these {count} lines", "them", "addresses"))
    return (f"on {where}, write the address you mean and a word that no such line holds"
            f"{', in a new commit' if committed else ''}; where the file takes no word: commit without {they}, then write "
            f"{they} again with the {what} you mean")


def next_of_a_line(old: str, address: str, now: str) -> str:
    """The `next:` of a question about a line with no other alike: `old`, the section it cites in `HEAD`, is at
    `address`, and `now` is the one that it names."""
    return (f'if you meant "{old}": write {address}; if you meant "{now}": add to this line a word that no such line '
            "holds; where the file takes no word: commit without this line, then write it again with the address you mean")


def cited_in_head(message: str) -> tuple[list[tuple[str, str]], int]:
    """The sections that a question about rows says the lines alike of `HEAD` cite, each with its address now, in the
    order of the message, and how many more it says there are."""
    _, told, sections = message.partition(" since HEAD, where such lines cite ")
    found = re.findall(r'"([^"]*)", at ([\w.-]*[\w-]) now', sections)
    more = re.search(r"and (\d+) more$", sections)
    assert not told or found, f"no section is named: {message}"
    return found, int(more[1]) if more else 0


def lines_of(text: str, *numbers: int) -> list[int]:
    """The lines of `text` that cite one of `numbers`."""
    wanted = {at(n) for n in numbers}
    return [row for row, line in enumerate(text.splitlines(), 1) if wanted & set(re.findall(r"DEC-\d+\.\d+", line))]


def numbers_of(text: str) -> tuple[int, ...]:
    """The numbers the rows of `text` cite, in order."""
    return tuple(int(number) for number in re.findall(r"DEC-\d+\.(\d+)", text))


def worded(line: str, word: int) -> str:
    """`line` with a word that no other line holds, before the mark that ends it; a comment in a data file that takes
    one, so that it stays the same row."""
    if line.startswith("  - "):
        return f"{line} # kept {word}"
    text, mark = re.fullmatch(r'(.*?)("?[,;.]?)', line).groups()
    return f"{text}, kept {word}{mark}"


@dataclass(frozen=True)
class Reading:
    """What `check` owes each row, by its place: the number `tessr fix` writes, a question, the refusal of a row whose
    item is gone, or the number that `tessr fix` writes once such a row is answered."""

    rewrites: dict[int, int]
    asked: frozenset[int]
    refused: frozenset[int] = frozenset()
    waiting: dict[int, int] = field(default_factory=dict)

    def owed(self, rows: tuple[int, ...]) -> Counter[tuple[int, object]]:
        """How many rows of each number are owed what: of two rows with the same bytes, nothing tells which is which."""
        return Counter([(rows[row], number) for row, number in self.rewrites.items()] +
                       [(rows[row], "asked") for row in self.asked] + [(rows[row], "refused") for row in self.refused] +
                       [(rows[row], f"waits for {number}") for row, number in self.waiting.items()])


def read(before: tuple[str, ...], old_rows: tuple[int, ...], now: tuple[str, ...], rows: tuple[int, ...]) -> Reading:
    """ADR-6.2 for lines alike, and for one with no other alike: `HEAD` holds the items `before` and the rows
    `old_rows`, the tree the items `now` and `rows`."""
    place = {item: number for number, item in enumerate(now, 1)}
    goes = {number: place.get(before[number - 1]) for number in old_rows}
    moved = [number for number in old_rows if goes[number] not in (number, None)]
    if len(old_rows) == len(rows) == 1:
        (old,), (row,) = old_rows, rows
        if row == old:
            return Reading({0: goes[old]} if moved else {}, frozenset(), frozenset({0} if goes[old] is None else ()))
        return Reading({}, frozenset({0} if moved and row != goes[old] else ()))
    was, written = Counter(moved), Counter(goes[number] for number in moved)
    gone = Counter(number for number in old_rows if goes[number] is None)
    beyond = Counter(rows)
    beyond.subtract(written)
    if all(count >= 0 for count in beyond.values()) and not any(beyond[number] > 0 for number in was):
        gone = Counter({number: min(count, beyond[number]) for number, count in gone.items()})
    refused = first_of(rows, range(len(rows)), gone)
    beside = [row for row in range(len(rows)) if row not in refused]
    if not moved:
        return one_answer(rows, Reading({}, frozenset(), frozenset(refused)), len(now))
    held = Counter(rows[row] for row in beside)
    as_it_was = all(held[number] == count for number, count in was.items())
    repaired = all(held[number] >= count for number, count in written.items())
    taken = {rows[row] for row in refused} & set(written)
    same = any(rows[row] in taken for row in beside)
    if as_it_was and not repaired and not same:
        rewrites = {row: goes[rows[row]] for row in beside if rows[row] in was}
        return one_answer(rows, Reading({} if taken else rewrites, frozenset(), frozenset(refused),
                                        rewrites if taken else {}), len(now))
    both = repaired and all(held[number] >= count for number, count in was.items())
    if repaired and not both and not same:
        return one_answer(rows, Reading({}, frozenset(), frozenset(refused)), len(now))
    still = first_of(rows, beside, Counter(number for number in old_rows if goes[number] == number))
    asked = frozenset(range(len(rows)) if same else beside) - set(still)
    return one_answer(rows, Reading({}, asked, frozenset(refused) - asked), len(now))


def one_answer(rows: tuple[int, ...], one: Reading, last: int) -> Reading:
    """Rows of the same bytes get one answer: where one of them is asked about, or is refused beside one that is not,
    each of them is asked about; where one is refused at an address past `last`, which holds no item, each is refused."""
    beyond = {rows[row] for row in one.refused if rows[row] > last}
    refused = one.refused | {row for row, number in enumerate(rows) if number in beyond}
    one = Reading(one.rewrites, one.asked - refused, refused, one.waiting)
    said = [(row in one.asked, row in one.refused) for row in range(len(rows))]
    told: dict[int, set[tuple[bool, bool]]] = {}
    for number, answer in zip(rows, said):
        told.setdefault(number, set()).add(answer)
    asked = one.asked | {row for row, number in enumerate(rows) if len(told[number]) > 1}
    return Reading(one.rewrites, asked, one.refused - asked, one.waiting)


def first_of(rows: tuple[int, ...], places, wanted: Counter[int]) -> list[int]:
    """The first of `places` whose rows are `wanted`, as many of each number."""
    wanted, out = Counter(wanted), []
    for row in places:
        if wanted[rows[row]] > 0:
            wanted[rows[row]] -= 1
            out.append(row)
    return out
