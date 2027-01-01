"""Short histories of several landings drawn at random (AC-28, ADR-5.2), with an oracle that knows whose each document is.

Every document has a mark in its body that nothing Tessera says of it names, so the oracle never reads a title. Each round,
an author acts, is answered as he meant it, or lands with no check; then `main` records it or not. The oracle asks four
things: a number is never offered the document of another, each `next:` ends in a tree with no finding, each number is
then on its own document, and it is still there on `main`, before `tessr sync` and after it. Each history has a Registry
of its own, and one `tessr check` judges a dozen."""

from __future__ import annotations

import random
import re
from pathlib import Path

import pytest

from support.exchanged import MOVES, asked, offers
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

NAMES = ("cellar", "harbour", "night")
FREE = ("quay", "attic", "tower")
CLAUSE = re.compile(r"(?:^|; )if ([^:]+): ")


class History:
    """One Registry: `at` holds the mark of the document at each name, `owner` each number's document, and `home` the
    name each number had when `check` last found nothing."""

    def __init__(self, key: str):
        self.key, self.prefix = key, f"T{key.upper()}"
        self.at: dict[str, str] = {name: f"{key}-{name}" for name in NAMES}
        self.titles = {mark: f"The {mark} page" for mark in self.at.values()}
        self.more = {mark: 0 for mark in self.at.values()}
        self.owner = {number + 1: self.at[name] for number, name in enumerate(NAMES)}
        self.home = {number + 1: name for number, name in enumerate(NAMES)}
        self.retitled: set[str] = set()
        self.born: dict[str, bool] = {}
        self.log: list[str] = []
        self.fault: str | None = None
        self.meant, self.red, self.used = "moved", False, set(NAMES)

    def path(self, name: str) -> str:
        return f"docs/{self.key}/{name}.md"

    def name(self, path: str) -> str | None:
        found = re.fullmatch(rf"docs/{self.key}/(\w+)\.md", path)
        return found[1] if found else None

    def text(self, mark: str) -> str:
        return (f"# {self.titles[mark]}\n\nThe mark of this document is {mark}, and no other holds it.\n"
                f"It was written when the {mark} was built.\n" + f"\nA line more of {mark}.\n" * self.more[mark])

    def act(self, draw: random.Random, red: bool) -> None:
        """One act of the author. It moves no document that has a new title since the Ledger recorded it, and
        a new page takes a name that no document ever had, and none on a red `main`: an
        answer to `main`'s own finding comes first there, by the limits of ADR-5.2."""
        held = sorted(name for name, mark in self.at.items() if mark not in self.retitled)
        free = [name for name in FREE if name not in self.at]
        kind = draw.choice(["exchange"] * 4 + ["turn"] * 2 + ["shift"] * 3 + ["move", "edit", "page"])
        if kind == "exchange" and len(held) >= 2:
            one, other = draw.sample(held, 2)
            self.at[one], self.at[other] = self.at[other], self.at[one]
            said = f"exchange {one} {other}"
        elif kind == "turn" and len(held) >= 3:
            one, two, three = draw.sample(held, 3)
            self.at[one], self.at[two], self.at[three] = self.at[three], self.at[one], self.at[two]
            said = f"turn {one} {two} {three}"
        elif kind == "shift" and free and len(held) >= 2:
            one, other = draw.sample(held, 2)
            self.at[free[0]], self.at[other] = self.at[other], self.at.pop(one)
            said = f"shift {one} to {other} to {free[0]}"
        elif kind == "page" and (never := [name for name in free if name not in self.used]) and not red:
            mark = f"{self.key}-new{len(self.titles)}"
            self.titles[mark], self.more[mark], self.at[never[0]] = f"The {mark} page", 0, mark
            self.owner[max(self.owner) + 1], self.home[max(self.home) + 1] = mark, never[0]
            self.born[mark] = False
            said = f"a page at {never[0]}"
        elif kind == "move" and free and held:
            one = draw.choice(held)
            self.at[free[0]] = self.at.pop(one)
            said = f"move {one} to {free[0]}"
        else:
            said = "edit alone"
        self.used |= set(self.at)
        edited = [name for name in sorted(self.at) if draw.random() < 0.35]
        for name in edited:
            self.more[self.at[name]] += 1
        self.log.append(f"{said}, edited: {' '.join(edited) or 'none'}")

    def wrong(self, line: str) -> str | None:
        """The offer of `line` that gives a number a file which is not its document, while that document stands, or
        which is another number's."""
        for entry, path in sorted(offers(line)):
            mark, own = self.at.get(self.name(path) or ""), self.owner.get(int(entry.rsplit("-", 1)[1]))
            if mark != own and (mark in self.owner.values() or own in self.at.values()):
                return f"{entry} offered {path}, which is {mark}: {line}"
        return None


class Landings:
    """The repository of a dozen histories, and their author."""

    def __init__(self, world, seed: int, count: int = 12):
        self.draw = random.Random(seed)
        self.all = [History(f"{chr(97 + index)}{chr(97 + index)}") for index in range(count)]
        registries = 'schema = 15\n\n[project]\nname = "landings"\n' + "".join(
            f'\n[registries.{each.key}]\nprefix = "{each.prefix}"\ntitle = "{each.prefix}"\ncounter_start = 1\n\n'
            f'[registries.{each.key}.storage]\nkind = "directory"\npath = "docs/{each.key}"\n' for each in self.all)
        files = {each.path(name): each.text(mark) for each in self.all for name, mark in each.at.items()}
        self.world, self.fresh = world, 0
        self.repo: Path = local_repo_with(world, files, registries=registries, name=f"landings-{seed}")
        self.service.adopt(sorted(files), False)  # numbered in the order of their paths, that of `NAMES`
        self.git("checkout", "-q", "-B", "work")

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *arguments: str) -> str:
        return self.world.git(self.repo, *arguments)

    def written(self, each: History) -> None:
        folder = self.repo / f"docs/{each.key}"
        for path in folder.glob("*.md"):
            if path.stem not in each.at:
                path.unlink()
        for name, mark in each.at.items():
            write_lf(self.repo / each.path(name), each.text(mark))

    def errors(self, tree: str) -> dict[str, list[dict]]:
        """The findings of each history without a fault. One of `.tessera/moves` is its entry's, which it names."""
        found: dict[str, list[dict]] = {each.key: [] for each in self.all}
        for error in self.service.check(tree, False, None)["errors"]:
            key = re.match(r"docs/(\w+)/", error["location"])
            said = key[1] if key else re.search(r"\bT([A-Z]{2})-\d", error["message"] + error["next"])[1].lower()
            found[said].append(error)
        return found

    def judged(self, tree: str, histories: list[History], when: str) -> None:
        """Nothing is found of `histories`, and each number is on its own document."""
        found, service = self.errors(tree), self.service
        revision = {"HEAD": "HEAD", "default": "main"}[tree]
        for each in histories:
            if each.fault is None and found[each.key]:
                each.fault = f"{when}: {found[each.key][0]['message']} / {found[each.key][0]['next']}"
            if each.fault is None:
                ends = {number: service.resolve(f"{each.prefix}-{number}", tree)["path"] for number in each.owner}
                held = {number: self.git("show", f"{revision}:{path}") for number, path in ends.items()}
                away = [f"{each.prefix}-{number} is on {ends[number]}, and its document is {mark}"
                        for number, mark in each.owner.items() if f"is {mark}, and" not in held[number]]
                each.fault = f"{when}: {'; '.join(away)}" if away else None

    # -- the author's answers

    def answer(self, each: History, error: dict) -> None:
        """One `next:` done as `each` meant its act: its command, or the action whose condition is true."""
        line = error["next"]
        each.log.append(f"{error['location']}: {line}")
        each.fault = each.wrong(line)
        if each.fault:
            return
        if choice := asked(line):
            if each.meant == "moved":
                self.command(each, choice[0])
            else:
                self.right(each, choice[1])
            return
        if "line in .tessera/moves" in line or "line of .tessera/moves" in line or error["location"].startswith(MOVES):
            entry = re.search(rf"{each.prefix}-\d+", error["message"] + line)[0]
            held = (self.repo / MOVES).read_text("utf-8").splitlines(keepends=True)
            kept = [row for row in held if not row.startswith(f"relink\t{entry}\t")]
            each.fault = f"no line of {entry} to delete: {line}" if kept == held else None
            write_lf(self.repo / MOVES, "".join(kept))
            return
        self.command(each, line if not line.startswith("if ") else self.true_action(each, line))

    def true_action(self, each: History, line: str) -> str:
        """The action of a choice between an entry's document and a new one, by the mark of the file it speaks of. A
        document is new while no number is on it, or the number that its adoption is to give."""
        landed = {mark for mark in each.owner.values() if each.born.get(mark, True)}
        parts = CLAUSE.split(line)[1:]
        for condition, action in zip(parts[::2], parts[1::2]):
            offered = offers(action)
            if offered and all(each.owner[int(entry.rsplit("-", 1)[1])] == each.at.get(each.name(path) or "")
                               for entry, path in offered):
                return action.split("then: ")[-1]
            named = [each.name(path) for path in re.findall(rf"docs/{each.key}/\w+\.md", f"{condition} {action}")]
            if not offered and ("new document" in condition or "is a record of" in condition) and each.at.get(named[0]) not in landed:
                return action
        each.fault = f"no action of this line is true: {line}"
        return ""

    def command(self, each: History, line: str) -> None:
        words = line.split()
        if each.fault:
            return
        blank = re.search(rf"to bind it to another file: tessr relink {each.prefix}-(\d+) (?:<its file>|\S+?);", line)
        if words[:2] == ["tessr", "relink"] and len(words) == 4:
            self.asked_of(each, lambda: self.service.relink(words[2], words[3]))
        elif blank:
            mark = each.owner[int(blank[1])]
            path = next(each.path(name) for name, held in each.at.items() if held == mark)
            self.asked_of(each, lambda: self.service.relink(f"{each.prefix}-{blank[1]}", path))
        elif words[:2] == ["tessr", "adopt"]:
            self.asked_of(each, lambda: self.service.adopt([words[2]], False))
            each.born[each.at[each.name(words[2])]] = True
        elif words[:2] == ["git", "mv"] and "&&" not in line:
            self.fresh += 1
            to = f"fresh{self.fresh}" if "<" in line else each.name(words[3])
            each.at[to] = each.at.pop(each.name(words[2]))
            self.written(each)
        else:
            each.fault = f"no command to run as printed: {line}"

    def asked_of(self, each: History, command) -> None:
        try:
            command()
        except TesseraError as refused:
            each.fault = f"a printed line refused: {refused}"

    def right(self, each: History, paths: list[str]) -> None:
        """Each number is right where it stands: a new title in each file, and the number is its document's now."""
        names = [each.name(path) for path in paths]
        moved = {number: each.at[name] for number, name in each.home.items() if name in names}
        for number, mark in moved.items():
            each.owner[number] = mark
        for name in names:
            each.titles[each.at[name]] += ", as numbered"
            each.retitled.add(each.at[name])
        self.written(each)

    def followed(self, histories: list[History]) -> None:
        for _ in range(16):
            self.git("add", "-A")
            found = self.errors("staged")
            waiting = [each for each in histories if each.fault is None and found[each.key]]
            if not waiting:
                return
            for each in waiting:
                self.answer(each, found[each.key][0])
        for each in waiting:
            each.fault = f"no end: {each.log[-3:]}"

    # -- the rounds

    def round(self, last: bool) -> None:
        sound = [each for each in self.all if each.fault is None]
        self.git("checkout", "-q", "-B", "work", "main")
        ignored = [each for each in sound if not last and self.draw.random() < 0.25]
        for each in sound:
            each.act(self.draw, red=each.red or each in ignored)
            each.meant = self.draw.choice(["moved", "right"])
            self.written(each)
        followed = [each for each in sound if each not in ignored]
        self.followed(followed)
        for each in ignored:
            each.log.append("landed with no check")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "a round")
        self.judged("HEAD", followed, "on the branch")
        how = self.draw.choice(["merge", "squash", "rebase"])
        self.git("checkout", "-q", "main")
        if how == "squash":
            self.git("merge", "-q", "--squash", "work")
            self.git("commit", "-q", "--allow-empty", "-m", "a round, squashed")
        else:
            self.git("merge", "-q", *(["--no-ff", "-m", "Merge work"] if how == "merge" else ["--ff-only"]), "work")
        self.judged("default", followed, f"landed by a {how}")
        synced = last or self.draw.random() < 0.5
        if synced:
            self.service.sync()
            self.git("add", "-A")
            self.git("commit", "-q", "--allow-empty", "-m", "what sync wrote")
            self.judged("default", followed, "once recorded")
        found = self.errors("default")
        quiet = [each for each in ignored if not found[each.key]]
        self.judged("default", quiet, "landed with no check, and nothing found")
        for each in sound:
            each.red = each in ignored and each not in quiet
            each.log.append(f"-- landed by a {how}{', recorded' if synced else ''}")
            if not each.red and each.fault is None:
                each.home = {number: name for number, mark in each.owner.items() for name, held in each.at.items()
                             if held == mark}


def told(histories: list[History]) -> str:
    return "\n\n".join(f"{each.prefix}: {each.fault}\n  " + "\n  ".join(each.log) for each in histories)


SEEDS = (753701, 753712)
"""The draws that each catch a fault of the rule that the other does not: 753701, a line of the moves file that binds a number
to a place where its document is not, and a file offered to an entry whose document it is not; 753712, a third name that
joins a landed exchange, and a document that still stands at its recorded name while a line binds its number elsewhere."""


@pytest.mark.slow
@pytest.mark.parametrize("seed", SEEDS)
def test_over_three_landings_each_number_keeps_its_document_and_every_line_ends(world, seed):
    # refs: AC-28, ADR-5.2
    landings = Landings(world, seed)
    for index in range(3):
        landings.round(last=index == 2)
    faults = [each for each in landings.all if each.fault]
    assert not faults, f"{len(faults)} of {len(landings.all)}\n{told(faults)}"


def test_the_oracle_names_a_number_on_anothers_document_and_an_offer_of_it(world):
    """Two lines written the wrong way round pass no reading of this module."""
    landings = Landings(world, 1, count=2)
    crossed, sound = landings.all
    assert crossed.wrong(f"tessr relink TAA-1 {crossed.path('harbour')}") and not crossed.wrong(
        f"tessr relink TAA-1 {crossed.path('cellar')}")
    crossed.owner[1], crossed.owner[2] = crossed.owner[2], crossed.owner[1]
    landings.git("commit", "-q", "--allow-empty", "-m", "nothing")
    landings.judged("HEAD", landings.all, "here")
    assert "TAA-1 is on docs/aa/cellar.md, and its document is aa-harbour" in crossed.fault and sound.fault is None
