"""Every small history of a cited section, all in one repository (ADR-6.2; AC-draft-bcc7b7-7): each history has two documents and a
citing line of its own, so one command serves them all. What each line was written for is kept here, never read from the product:
a line is right where its Address holds that title, and each title is given to one section alone."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path

from support.landedrepo import DECISIONS, MOVES, write
from support.rewritten import UNHOOKED
from support.world import local_repo_with

REGISTRIES = 'schema = 15\n\n[project]\nname = "kept"\n\n' + DECISIONS.replace(
    "{PREFIX}-{n:03}-{title}.md", "{PREFIX}-{n}.md").replace("required = true\n", "")
TITLES = (("Alpha", "Beta"), ("Gamma", "Delta"))
Edit = tuple[str, int, int]
"""`put` a section above a page, `replace` its section, or `move` it to the end of the other page with its `section` line: the
page, 0 or 1, and the place of the section, from 1."""


def page(number: int, titles: list[str]) -> str:
    """The document `number`; each section has the text of its title."""
    return f"# DEC-{number} — Page {number}\n" + "".join(
        f"\n## {place}. {title}\n\nThe text of {title}.\n" for place, title in enumerate(titles, 1))


@dataclass
class History:
    at: int
    means: str
    """The title that its line was written for."""
    edits: tuple[Edit, Edit]
    pages: tuple[list[str], list[str]] = field(default_factory=lambda: tuple(map(list, TITLES)))
    moves: list[str] = field(default_factory=list)

    def document(self, which: int) -> int:
        return 2 * self.at + which + 1

    def address(self, which: int, place: int) -> str:
        return f"DEC-{self.document(which)}.{place}"

    @property
    def file(self) -> str:
        return f"plans/{self.at}.md"

    @property
    def line(self) -> str:
        """The line as its author writes it, before any change."""
        return f"We follow {self.address(0, TITLES[0].index(self.means) + 1)} here.\n"

    @property
    def files(self) -> dict[str, str]:
        return {f"docs/dec/DEC-{self.document(which)}.md": page(self.document(which), titles)
                for which, titles in enumerate(self.pages)}

    def edit(self, n: int) -> None:
        act, which, place = self.edits[n]
        if act == "put":
            self.pages[which].insert(0, f"New {n}")
        elif act == "replace":
            self.pages[which][place - 1] = f"Other {n}"
        else:
            title = self.pages[which].pop(place - 1)
            self.pages[1 - which].append(title)
            self.moves.append("\t".join(("section", self.address(which, place), title,
                                         self.address(1 - which, len(self.pages[1 - which])), title)))

    def reads(self, line: str) -> str | None:
        """The title that the Address of `line` holds now."""
        number, place = line.split("DEC-")[1].split()[0].split(".")
        held = self.pages[(int(number) - 1) % 2]
        return held[int(place) - 1] if int(place) <= len(held) else None


def edits(pages: tuple[int, int]) -> Iterator[tuple[Edit, tuple[int, int]]]:
    """Each edit of two pages that hold so many sections, and how many they hold after it."""
    for which, held in enumerate(pages):
        yield ("put", which, 1), (pages[0] + (which == 0), pages[1] + (which == 1))
        for place in range(1, held + 1):
            yield ("replace", which, place), pages
            yield ("move", which, place), (pages[0] + (1 if which else -1), pages[1] + (-1 if which else 1))


def every() -> list[History]:
    """Each title cited, with each two edits one after the other."""
    number = count()
    return [History(next(number), means, (first, second)) for means in TITLES[0]
            for first, after in edits((2, 2)) for second, _ in edits(after)]


def built(world, name: str) -> Path:
    files = {file: text for history in every() for file, text in history.files.items()}
    return local_repo_with(world, {**files, ".tessera/.gitattributes": "moves merge=union\n"}, REGISTRIES, name=name, adopt=("docs/dec",))


class Histories:
    """The repository of every history, on `main`, which holds no citing line yet."""

    def __init__(self, world):
        self.world, self.repo, self.all = world, world.from_template("kept", "kept", built), every()

    def write_lines(self) -> None:
        write(self.repo, {history.file: history.line for history in self.all})

    def edit(self, n: int) -> None:
        for history in self.all:
            history.edit(n)
        moves = [line for history in self.all for line in history.moves]
        write(self.repo, {file: text for history in self.all for file, text in history.files.items()})
        write(self.repo, {MOVES: "".join(f"{line}\n" for line in moves)} if moves else {})

    def commit(self, message: str) -> None:
        self.world.commit_all(self.repo, message)

    def fix(self) -> None:
        done = self.world.tessr(self.repo, "fix")
        assert "fixed: " in done.out, done.out + done.err

    def judged(self, tree: str = "worktree", put_back: set | None = None) -> tuple[list[str], list[str]]:
        """Each history whose line names another section than the one it was written for, with no finding, and each whose line is
        right, with one. A section put back where the line of `HEAD` cites it is `put_back`: the line reads as a correction."""
        found: dict[str, list[str]] = {}
        for error in self.world.tessr(self.repo, "check", "--tree", tree, "--json").json()["errors"]:
            assert error["code"].startswith("E-CITE-"), error
            found.setdefault(error["location"].split(":")[0], []).append(error["code"])
        silent, asked = [], []
        for history in self.all:
            line = (self.repo / history.file).read_text("utf-8")
            right, said = history.reads(line) == history.means, found.pop(history.file, None)
            if not right and not said and put_back and history.reads(history.line) == history.means:
                put_back.discard(history.edits)
            elif right == bool(said):
                (asked if right else silent).append(f"{history.means}, {history.edits}: {line.strip()} {said or ''}")
        assert not found, found
        return silent, asked

    def answered(self) -> None:
        """Each line that is still refused is taken out, which every question offers."""
        said = self.world.tessr(self.repo, "check", "--json").json()["errors"]
        for file in {error["location"].split(":")[0] for error in said}:
            (self.repo / file).unlink()
        self.all = [history for history in self.all if (self.repo / history.file).exists()]


def land(world, repo: Path, how: str) -> None:
    """`work`, which holds `main`, landed on it past the hooks: merged, squashed, or rebased and moved forward to it."""
    def git(*argv: str) -> None:
        world.git(repo, *UNHOOKED, *argv)
    if how == "rebase":
        git("rebase", "-q", "main", "work")
    git("switch", "-q", "main")
    git("merge", "-q", *{"merge": ["--no-ff", "-m", "land work"], "squash": ["--squash"], "rebase": ["--ff-only"]}[how], "work")
    if how == "squash":
        git("commit", "-q", "-m", "land work, squashed")
