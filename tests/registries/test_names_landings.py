"""Short histories of several landings drawn at random (ADR-5.2, *A file name that an Entry has had is never given to another
Entry*), with an oracle that knows whose each document is.

Every document has a mark in its body that nothing Tessera says of it names, so the oracle never reads a title. Each round, an
author acts, then answers each line as it is, or lands with no check; then `main` records it or not. The oracle asks three
things: each line ends in a tree with no finding, each number is then on its own document, and it is still there on `main`,
before `tessr sync` and after it. Each history has a Registry of its own, and one `tessr check` judges a dozen."""

from __future__ import annotations

import random
import re

import pytest

from support.filenames import Author, in_turn
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

NAMES = ("cellar", "harbour", "night")
FREE = ("quay", "attic", "tower")
MARK = re.compile(r"The mark of this document is (\S+),")


def page(mark: str) -> str:
    return f"# The {mark} page\n\nThe mark of this document is {mark}, and no other holds it.\nIt was written for {mark}.\n"


class History:
    """One Registry, and its author: `owner` has the mark of each number's document."""

    def __init__(self, landings: Landings, key: str):
        self.landings, self.key, self.prefix = landings, key, f"T{key.upper()}"
        self.owner = {number + 1: f"{key}-{name}" for number, name in enumerate(NAMES)}
        self.used, self.red, self.log = set(NAMES), False, []
        self.fault: str | None = None
        self.author: Author | None = None

    def path(self, name: str) -> str:
        return f"docs/{self.key}/{name}.md"

    def held(self) -> dict[str, str]:
        """The mark at each name, by the files alone."""
        folder = self.landings.repo / f"docs/{self.key}"
        return {path.stem: MARK.search(path.read_text("utf-8"))[1] for path in sorted(folder.glob("*.md"))}

    def truth(self) -> dict[int, str | None]:
        at = {mark: self.path(name) for name, mark in self.held().items()}
        return {number: at.get(mark) for number, mark in self.owner.items()}

    def moves(self, pairs: dict[str, str]) -> None:
        """The file of each name taken to the other, in one step."""
        folder = self.landings.repo / f"docs/{self.key}"
        texts = {to: (folder / f"{name}.md").read_text("utf-8") for name, to in pairs.items()}
        for name in pairs:
            (folder / f"{name}.md").unlink()
        for to, text in texts.items():
            write_lf(folder / f"{to}.md", text)

    def act(self, draw: random.Random) -> None:
        held = sorted(name for name, mark in self.held().items() if mark in self.owner.values())
        free = [name for name in FREE if name not in self.held()]
        kind = draw.choice(["exchange"] * 2 + ["turn", "shift", "shift", "move", "move", "edit", "page", "page at a name left"])
        left = sorted(self.used - set(self.held()))
        if kind == "exchange" and len(held) >= 2:
            one, other = draw.sample(held, 2)
            self.moves({one: other, other: one})
        elif kind == "turn" and len(held) >= 3:
            one, two, three = draw.sample(held, 3)
            self.moves({one: two, two: three, three: one})
        elif kind == "shift" and free and len(held) >= 2:
            one, other = draw.sample(held, 2)
            self.moves({other: free[0], one: other})
        elif kind == "move" and free and held:
            self.moves({draw.choice(held): free[0]})
        elif kind.startswith("page") and (names := left if "left" in kind else [name for name in free if name not in self.used]):
            write_lf(self.landings.repo / self.path(names[0]), page(f"{self.key}-new{self.landings.draw.randrange(10 ** 6)}"))
        edited = [name for name in sorted(self.held()) if draw.random() < 0.35]
        for name in edited:
            path = self.landings.repo / self.path(name)
            write_lf(path, f"{path.read_text('utf-8')}\nA line more.\n")
        self.used |= set(self.held())
        self.log.append(f"{kind}, edited: {' '.join(edited) or 'none'}: {self.held()}")


class Landings:
    """The repository of the histories, and what `Author` asks of one."""

    def __init__(self, world, seed: int, count: int = 12):
        self.draw = random.Random(seed)
        self.world = world
        self.all = [History(self, f"{chr(97 + index)}{chr(97 + index)}") for index in range(count)]
        registries = 'schema = 15\n\n[project]\nname = "landings"\n' + "".join(
            f'\n[registries.{each.key}]\nprefix = "{each.prefix}"\ntitle = "{each.prefix}"\ncounter_start = 1\n\n'
            f'[registries.{each.key}.storage]\nkind = "directory"\npath = "docs/{each.key}"\n' for each in self.all)
        files = {each.path(name): page(f"{each.key}-{name}") for each in self.all for name in NAMES}
        self.repo = local_repo_with(world, files, registries=registries, name=f"landings-{seed}")
        self.service.adopt(sorted(files), False)  # numbered in the order of their paths, that of `NAMES`
        self.git("checkout", "-q", "-B", "work")

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *arguments: str) -> str:
        return self.world.git(self.repo, *arguments)

    def retitle(self, path: str, title: str) -> None:
        raise AssertionError(f"every document has a title of its own: {path}, {title}")

    def run(self, line: str) -> None:
        words = line.split()
        if words[1] == "relink":
            self.service.relink(words[2], words[3])
            return
        [given] = [row for report in self.service.adopt([words[2]], False)["registries"] for row in report["adopted"]]
        each = next(each for each in self.all if f"/{each.key}/" in words[2])
        number = int(given["id"].rpartition("-")[2])
        assert number not in each.owner, f"a number given twice: {given}"
        each.owner[number] = MARK.search((self.repo / words[2]).read_text("utf-8"))[1]

    def errors(self, tree: str) -> dict[str, list[dict]]:
        """The findings of each history. One of `.tessera/moves` is its Entry's, which it names."""
        found: dict[str, list[dict]] = {each.key: [] for each in self.all}
        for error in self.service.check(tree, False, None)["errors"]:
            key = re.match(r"docs/(\w+)/", error["location"])
            said = key[1] if key else re.search(r"\bT([A-Z]{2})-\d", error["message"] + error["next"])[1].lower()
            found[said].append(error)
        return found

    def judged(self, tree: str, histories: list[History], when: str) -> None:
        """Nothing is found of `histories`, and each number is on its own document."""
        found, service = self.errors(tree), self.service
        for each in histories:
            if each.fault is None and found[each.key]:
                each.fault = f"{when}: {found[each.key][0]['message']} / {found[each.key][0]['next']}"
            if each.fault is None:
                ends = {number: service.resolve(f"{each.prefix}-{number}", tree)["path"] for number in each.owner}
                away = [f"{each.prefix}-{number} is on {path}, and its document is at {each.truth()[number]}"
                        for number, path in ends.items() if path != each.truth()[number]]
                each.fault = f"{when}: {'; '.join(away)}" if away else None

    def followed(self, histories: list[History]) -> None:
        """Every line answered as it is, one of each history a step."""
        for each in histories:
            each.author = Author(self, each.truth(), prefix=each.prefix)
            each.author.fresh = (f"{each.key}-fresh-{self.draw.randrange(10 ** 9)}" for _ in iter(int, 1))
        for _ in range(16):
            self.git("add", "-A")
            found = self.errors("staged")
            waiting = [each for each in histories if each.fault is None and found[each.key]]
            if not waiting:
                break
            for each in waiting:
                try:
                    each.author.answer(min(found[each.key], key=in_turn))
                except (AssertionError, TesseraError) as refused:
                    each.fault = f"after {each.author.ran}: {refused}"
        else:
            for each in waiting:
                each.fault = f"no end: {each.author.ran}"
        for each in histories:
            each.used |= set(each.held())
            each.log.append(f"answered: {each.author.ran}")

    def round(self, last: bool) -> None:
        sound = [each for each in self.all if each.fault is None]
        self.git("checkout", "-q", "-B", "work", "main")
        ignored = [each for each in sound if not last and self.draw.random() < 0.25]
        for each in sound:
            each.act(self.draw)
        followed = [each for each in sound if each not in ignored]
        self.followed(followed)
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
        if last or self.draw.random() < 0.5:
            self.service.sync()
            self.git("add", "-A")
            self.git("commit", "-q", "--allow-empty", "-m", "what sync wrote")
            self.judged("default", followed, "once recorded")
        found = self.errors("default")
        quiet = [each for each in ignored if not found[each.key]]
        self.judged("default", quiet, "landed with no check, and nothing found")
        for each in sound:
            each.log.append(f"-- landed by a {how}{', with no check' if each in ignored else ''}")


def told(histories: list[History]) -> str:
    return "\n\n".join(f"{each.prefix}: {each.fault}\n  " + "\n  ".join(each.log) for each in histories)


@pytest.mark.slow
@pytest.mark.parametrize("seed", (753701, 753712))
def test_over_three_landings_each_number_keeps_its_document_and_every_line_ends(world, seed):
    # refs: AC-draft-495df9-1, AC-draft-90a03e-1
    landings = Landings(world, seed)
    for index in range(3):
        landings.round(last=index == 2)
    faults = [each for each in landings.all if each.fault]
    assert not faults, f"{len(faults)} of {len(landings.all)}\n{told(faults)}"


def test_the_oracle_names_a_number_on_anothers_document(world):
    """Two documents whose marks are told the wrong way round pass no reading of this module."""
    landings = Landings(world, 1, count=2)
    crossed, sound = landings.all
    crossed.owner[1], crossed.owner[2] = crossed.owner[2], crossed.owner[1]
    landings.git("commit", "-q", "--allow-empty", "-m", "nothing")
    landings.judged("HEAD", landings.all, "here")
    assert "TAA-1 is on docs/aa/cellar.md, and its document is at docs/aa/harbour.md" in crossed.fault and sound.fault is None
