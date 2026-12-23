"""A small repository changed at random, and a model that keeps which section each Citation meant when its author wrote
it: a green `check` must never leave a Citation meaning another section, or nothing.

The model reads no answer of Tessera but `check`'s exit code. Each section holds a mark of its own in its body, `mark
7`, which moves with it and which no other section ever holds; a Citation is written on a line that names it, `[c3]`.
What a Citation cites now is read from the files alone: the declared prefixes, the documents by their file names, their
headings by their numbers. A section that is replaced takes a new mark, so its old one is nowhere, and a green tree
that still cites its Address has falsified the Citation.

Each step is one act a user makes: a section replaced, moved or both, a prefix changed or given up, `tessr fix`,
`sync` and `fix renumber` as their author would run them, the configuration put back, a commit, a merge. A commit is
made only of a tree whose `check` is green, as the hook has it, so what the contract says no check can see never arises.
`--meaning SEEDSxSTEPS` runs more of them."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from support.prefixes import CONFIG, NOTED, REGISTRIES, prefix, prefixed
from support.world import World, write_lf

OPTION = "--meaning"
SEEDS, STEPS = 4, 9
PREFIXES = ("DEC", "NOTE", "LAW", "RULE", "MEMO")
TOKEN = re.compile(r"\b([A-Z]+)-(\d+)\.(\d+)\b")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(OPTION, metavar="SEEDSxSTEPS", default=(SEEDS, STEPS), type=parsed,
                     help="how many random repositories the citation model runs, and how many steps each takes")


def parsed(value: str) -> tuple[int, int]:
    found = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", value)
    if not found:
        raise ValueError(f"SEEDSxSTEPS, not {value!r}")
    return int(found[1]), int(found[2])


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "meaning_seed" in metafunc.fixturenames:
        metafunc.parametrize("meaning_seed", range(metafunc.config.getoption(OPTION)[0]))


@dataclass
class Model:
    """The repository of one seed: `meant`, the mark each Citation meant, by its name; `done`, the steps so far, which
    a failure prints; `start`, the commit below which nothing holds the sections."""

    world: World
    repo: Path
    draw: random.Random
    meant: dict[str, int] = field(default_factory=dict)
    done: list[str] = field(default_factory=list)
    marks: int = 0
    names: int = 0
    start: str = ""

    # -- the files, read without Tessera ------------------------------------------------------------------------------

    def fresh(self) -> int:
        self.marks += 1
        return self.marks

    def document(self, number: int) -> dict[int, int]:
        """The mark each section number of `DEC-<number>`'s document holds."""
        text = (self.repo / f"docs/dec/DEC-{number}.md").read_text("utf-8")
        return {int(label): int(mark) for label, mark in re.findall(r"^## (\d+)\. .*\n\nThe mark (\d+)", text, re.M)}

    def write(self, number: int, sections: dict[int, int]) -> None:
        text = f"# Document {number}\n" + "".join(
            f"\n## {label}. Of {mark}\n\nThe mark {mark}, {'and so on ' * (mark % 5)}as section {mark} says.\n"
            for label, mark in sorted(sections.items()))
        write_lf(self.repo / f"docs/dec/DEC-{number}.md", text)

    def declared(self) -> str:
        found = re.search(r'\[registries\.dec\]\nprefix = "([A-Z]+)"', (self.repo / CONFIG).read_text("utf-8"))
        assert found is not None
        return found[1]

    def cited(self) -> dict[str, tuple[str, int | None]]:
        """Each Citation's token as written and the mark it cites now, None for a token that cites no section."""
        out: dict[str, tuple[str, int | None]] = {}
        for path in sorted(self.repo.glob("cites-*.md")):
            for line in path.read_text("utf-8").splitlines():
                for name, token in re.findall(r"\[(c\d+)\] ([^ ,\n]+)", line):
                    found = TOKEN.fullmatch(token)
                    alive = found is not None and found[1] == self.declared()
                    out[name] = token, self.document(int(found[2])).get(int(found[3])) if alive and found else None
        return out

    # -- the steps ----------------------------------------------------------------------------------------------------

    def step(self) -> None:
        acts = [self.replace, self.shift, self.shift, self.change_prefix, self.change_prefix, self.fix, self.fix,
                self.sync, self.renumber, self.put_back, self.commit, self.commit, self.merge]
        act = self.draw.choice(acts)
        self.done.append(act.__name__)
        act()

    def settled(self) -> bool:
        """Whether the sections may be edited again: a Citation a rewriter wrote is its Address's until it is committed
        (ADR-6.2: a line not committed means what its Address holds now), so its author commits it before that."""
        return not self.world.git(self.repo, "status", "--porcelain", "--", "cites-*") or self.commit()

    def replace(self) -> None:
        """A section given up for another one at its number."""
        if not self.settled():
            return
        number = self.draw.choice((1, 2))
        held = self.document(number)
        held[self.draw.choice(sorted(held))] = self.fresh()
        self.write(number, held)

    def shift(self) -> None:
        """A section put first or in the middle: those after it move by one, their bytes kept."""
        if not self.settled():
            return
        number = self.draw.choice((1, 2))
        held = self.document(number)
        at = self.draw.choice(sorted(held))
        self.write(number, {**{label + (label >= at): mark for label, mark in held.items()}, at: self.fresh()})

    def change_prefix(self) -> None:
        new = self.draw.choice(PREFIXES)
        self.done[-1] += f" to {new}"
        if new == "NOTE":
            prefix(self.repo, "note", "MEMO")
        prefix(self.repo, "dec", new)

    def fix(self) -> None:
        self.world.tessr(self.repo, "fix")

    def sync(self) -> None:
        self.world.tessr(self.repo, "sync")

    def renumber(self) -> None:
        """The author's answer for one refused Citation: the Address that holds what it meant, or none."""
        lost = [(name, token) for name, (token, mark) in self.cited().items()
                if mark != self.meant[name] and TOKEN.fullmatch(token)]
        if not lost:
            return
        name, token = self.draw.choice(sorted(lost))
        _, number, label = TOKEN.fullmatch(token).groups()
        held = {mark: found for found, mark in self.document(int(number)).items()}
        entry = f"{self.declared()}-{number}"
        to = held.get(self.meant[name])
        if to is None:
            self.forget(name)
        else:
            self.world.tessr(self.repo, "fix", "renumber", f"{entry}.{label}={entry}.{to}")

    def forget(self, name: str) -> None:
        """The line of the Citation `name` taken out by its author, what it meant being gone."""
        for path in self.repo.glob("cites-*.md"):
            kept = []
            for line in path.read_text("utf-8").splitlines(keepends=True):
                if f"[{name}]" in line:
                    for each in re.findall(r"\[(c\d+)\]", line):
                        del self.meant[each]
                else:
                    kept.append(line)
            write_lf(path, "".join(kept))

    def put_back(self) -> None:
        self.world.git(self.repo, "checkout", "-q", "--", CONFIG)

    def green(self) -> bool:
        answer = self.world.tessr(self.repo, "check", "--json")
        return answer.code == 0

    def commit(self) -> bool:
        """The tree committed where `check` is green, a line of Citations then written against what it holds."""
        if not self.green():
            return False
        self.world.git(self.repo, "add", "-A")
        self.world.git(self.repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", f"step {len(self.done)}")
        self.cite(f"cites-{self.draw.choice('ab')}.md")
        return True

    def cite(self, path: str) -> None:
        """A line of two Citations of sections that stand, committed at once: what each means is what stands now."""
        parts = []
        for _ in range(2):
            number = self.draw.choice((1, 2))
            label, mark = self.draw.choice(sorted(self.document(number).items()))
            self.names += 1
            name = f"c{self.names}"
            self.meant[name] = mark
            parts.append(f"[{name}] {self.declared()}-{number}.{label}")
        full = self.repo / path
        write_lf(full, (full.read_text("utf-8") if full.exists() else "") + ", ".join(parts) + "\n\n")
        self.world.git(self.repo, "add", "-A")
        self.world.git(self.repo, "commit", "-q", "--no-verify", "-m", f"cite in {path}")

    def merge(self) -> None:
        """A branch from an earlier commit cites what stands there; the work, committed, takes it in."""
        if not self.commit():
            return
        work = self.world.git(self.repo, "rev-parse", "HEAD")
        back = self.world.git(self.repo, "rev-list", "--first-parent", f"{self.start}..{work}").splitlines()
        start = back[min(len(back) - 1, self.draw.randrange(1, 6))]
        self.world.git(self.repo, "checkout", "-q", "--detach", start)
        self.cite(f"cites-side{len(self.done)}.md")
        side = self.world.git(self.repo, "rev-parse", "HEAD")
        self.world.git(self.repo, "checkout", "-q", "work")
        self.world.git(self.repo, "merge", "-q", "--no-verify", "--no-ff", "-m", "merge", side)

    # -- the promise --------------------------------------------------------------------------------------------------

    def judge(self) -> None:
        """Every Citation cites the mark it meant, or `check` is not green."""
        now = self.cited()
        wrong = {name: (now[name], f"meant mark {mark}") for name, mark in self.meant.items() if now[name][1] != mark}
        if wrong and self.green():
            raise AssertionError(f"check is green, and these mean another section, or nothing: {wrong}\n"
                                 f"prefix {self.declared()}, steps: {'; '.join(self.done)}")


def model(world: World, seed: int) -> Model:
    """The repository of `seed`, on the branch `work`, its first Citations committed."""
    draw = random.Random(f"meaning-{seed}")
    base = {"docs/dec/DEC-1.md": "", "docs/dec/DEC-2.md": "", NOTED: "# A note\n"}
    base = {path: text or f"# {path}\n" for path, text in base.items()}
    repo = prefixed(world, "Of nothing.\n", registries=REGISTRIES, base=base)
    held = Model(world, repo, draw)
    for number in (1, 2):
        held.write(number, {label: held.fresh() for label in (1, 2, 3)})
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "The sections")
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    world.git(repo, "switch", "-q", "-c", "work")
    held.start = world.git(repo, "rev-parse", "HEAD")
    for path in ("cites-a.md", "cites-b.md"):
        held.cite(path)
    return held
