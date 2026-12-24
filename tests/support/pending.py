"""A change not committed yet, read against `HEAD` (ADR-6.2): a repository whose rules are lists of items and whose
files cite them by number, the commands an author runs between two commits, what `check` says of each line, and two
judges that never ask the engine.

`read` is the rule for the rows of a list as ADR-6.2 states it. `Sitting` is an author at work who knows which item each
of his rows means, so that a list can be judged against his intent."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from support.world import local_repo_with, write_lf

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


def data(*numbers: int) -> str:
    """A data file: a list whose values are the addresses."""
    return "rules:\n" + "".join(f"  - {at(n)}\n" for n in numbers)


ROWS = {"list": ("list.md", bare), "table": ("table.md", table), "headings": ("parts.md", headed),
        "sentences": ("notes.md", sentences), "data": ("config/rules.yaml", data)}
"""Each shape in which lines are alike: its file, and the text that holds a row for each number."""

LONE = {"sentence": ("notes.md", "See {} for the cache.\n"), "row": ("list.md", "# List\n\n- {}\n"),
        "cell": ("table.md", "| rule | state |\n|---|---|\n| {} | done |\n"),
        "under a heading": ("parts.md", "# Parts\n\n## Cache\n\nSee {}.\n"),
        "in a heading": ("parts.md", "# Parts\n\n## What {} asks\n\nText.\n"),
        "data": ("config/rule.yaml", "rule: {}\n")}
"""Each shape of a line with no other alike: its file, and its text with the address left out."""


def built(world, name: str) -> Path:
    return local_repo_with(world, {RULES: rules(ALPHA, BETA, GAMMA), OTHERS: rules(RED, BLUE, number=2)}, name=name,
                           adopt=(DOCUMENTS,))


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
        """Whether it is a question: stale, and `tessr fix` is not what it says to do."""
        return self.code == "E-CITE-STALE" and self.next != FIX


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


def lines_of(text: str, *numbers: int) -> list[int]:
    """The lines of `text` that cite one of `numbers`."""
    wanted = {at(n) for n in numbers}
    return [row for row, line in enumerate(text.splitlines(), 1) if wanted & set(re.findall(r"DEC-\d+\.\d+", line))]


def numbers_of(text: str) -> tuple[int, ...]:
    """The numbers the rows of `text` cite, in order."""
    return tuple(int(number) for number in re.findall(r"DEC-\d+\.(\d+)", text))


def worded(line: str, word: int) -> str:
    """`line` with a word that no other line holds; a comment, so that it stays the same row in a data file too."""
    return f"{line} # kept {word}" if line.startswith("  - ") else f"{line}, kept {word}"


@dataclass(frozen=True)
class Reading:
    """What `check` owes each row, by its place: the number `tessr fix` writes, or a question."""

    rewrites: dict[int, int]
    asked: frozenset[int]

    def owed(self, rows: tuple[int, ...]) -> Counter[tuple[int, object]]:
        """How many rows of each number are owed what: of two rows with the same bytes, nothing tells which is which."""
        return Counter([(rows[row], number) for row, number in self.rewrites.items()] +
                       [(rows[row], "asked") for row in self.asked])


def read(before: tuple[str, ...], old_rows: tuple[int, ...], now: tuple[str, ...], rows: tuple[int, ...]) -> Reading:
    """ADR-6.2 for lines alike, and for one with no other alike: `HEAD` holds the items `before` and the rows
    `old_rows`, the tree the items `now` and `rows`. A row whose item is out of the tree has moved and has no
    repair, so that no list which held it reads as repaired: ADR-6.2 does not say it in words, and `Campaign` compares
    no such list with `check`."""
    place = {item: number for number, item in enumerate(now, 1)}
    goes = {number: place.get(before[number - 1]) for number in old_rows}
    moved = [number for number in old_rows if goes[number] != number]
    if not moved:
        return Reading({}, frozenset())
    if len(old_rows) == len(rows) == 1:
        (old,), (row,) = old_rows, rows
        if row == old and goes[old] is not None:
            return Reading({0: goes[old]}, frozenset())
        return Reading({}, frozenset({0} if row == old or goes[old] not in (row, None) else ()))
    held, was, written = Counter(rows), Counter(moved), Counter(goes[number] for number in moved)
    as_it_was = all(held[number] == count for number, count in was.items())
    repaired = all(held[number] >= count for number, count in written.items())
    if as_it_was and set(written) == {None}:
        return Reading({}, frozenset(row for row, number in enumerate(rows) if number in was))
    if as_it_was and not repaired and None not in written:
        return Reading({row: goes[number] for row, number in enumerate(rows) if number in was}, frozenset())
    if repaired and not as_it_was:
        return Reading({}, frozenset())
    still, left = Counter(number for number in old_rows if goes[number] == number), []
    for row, number in enumerate(rows):
        if still[number]:
            still[number] -= 1
        else:
            left.append(row)
    return Reading({}, frozenset(left))
