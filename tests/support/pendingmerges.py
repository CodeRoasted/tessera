"""Merges of two branches that each make their own changes to a list of rules and to a file that cites it (ADR-6.2),
judged from both sides: the merge made on one branch and on the other, staged and once committed.

Each scene has an Entry and a file of its own, so that one repository, two merges and four `check` serve all of a clause,
and a scene never sees another one. The rows of a scene are written as those of `DEC-1`."""

from __future__ import annotations

import re
from dataclasses import dataclass

from support.pending import ALPHA, BETA, DOCUMENTS, GAMMA, Scene, numbers_of, rules

START = (ALPHA, BETA, GAMMA)
FIRST = 3
"""The number of the first scene's Entry; the repository holds two of its own."""
TAIL = "".join(f"\nLine {place} of the text that follows.\n" for place in range(8))
"""What keeps a file half the same when its rows change with its name."""
MAIN, SIDE = "main", "side"

Step = tuple[tuple[str, ...], str]
"""One commit of a branch: the items of the rules, and the text of the citing file."""


@dataclass(frozen=True)
class Merge:
    """What the two branches did since `text`, and the merge its author stages."""

    text: str
    main: tuple[Step, ...]
    side: tuple[Step, ...]
    items: tuple[str, ...]
    merged: str
    owed: tuple[object, ...]
    """The verdict of each row, in the words of `Found.verdict`; None where nothing is said."""
    by_git: bool = False
    """Whether git writes `merged` by itself, with no conflict."""
    renamed: str = ""
    """The branch whose first commit gives the file another name."""
    past_the_hook: bool = False
    """Whether a branch may commit a question."""


@dataclass(frozen=True)
class Verdicts:
    """What `check` says of one merge, and what `tessr fix` leaves."""

    said: tuple[object, ...]
    kinds: tuple[tuple[int, str, str], ...]
    """Each finding: its row, its code and the kind of its `next:`."""
    rows: tuple[int, ...]


def kind(next_line: str) -> str:
    """What a `next:` tells the author to do, whatever the address, the count and the commit it names."""
    for name, form in (("fix", r"tessr fix"), ("answer another line first", r"answer line \d+ first"),
                       ("write the rows", r"on (?:this line|each of these \d+ lines), write the address you mean .*"),
                       ("choose", r"if you meant .*")):
        if re.fullmatch(form, next_line):
            return name
    return "another"


class Merges:
    """`scenes` in one repository: the commits of each branch, then the merge on either one."""

    def __init__(self, world, scenes: dict[str, Merge]):
        self.scenes, self.repo = scenes, Scene(world)
        self.entries = {name: number for number, name in enumerate(scenes, FIRST)}
        for name, merge in scenes.items():
            self.put(name, START, merge.text)
        adopted = self.repo.tessr("adopt", DOCUMENTS, "--json")
        if adopted.code != 0:
            raise RuntimeError(adopted.out)
        self.repo.commit("the files that cite")
        self.repo.git("branch", SIDE)
        for branch in (SIDE, MAIN):
            self.repo.git("switch", "-q", branch)
            self.play(branch)

    def file(self, name: str, new: bool = False) -> str:
        return f"scene-{self.entries[name]}/{'renamed' if new else 'cites'}.md"

    def own(self, name: str, text: str) -> str:
        """`text` for the Entry of the scene, under a line and above a text that no other scene holds."""
        entry = self.entries[name]
        return f"Scene {entry}.\n\n" + (text + TAIL).replace("DEC-1.", f"DEC-{entry}.").replace("Line", f"Line {entry}")

    def put(self, name: str, items: tuple[str, ...], text: str, new: bool = False) -> None:
        entry = self.entries[name]
        self.repo.write(f"{DOCUMENTS}/DEC-{entry}.md", rules(*items, number=entry))
        self.repo.write(self.file(name, new), self.own(name, text))

    def play(self, branch: str) -> None:
        """The commits of `branch`, the renames first. Each is green, as its author leaves it."""
        self.repo.write(f"{branch}.md", "A file of this branch alone.\n")
        for name, merge in self.scenes.items():
            if merge.renamed == branch:
                self.repo.git("mv", self.file(name), self.file(name, new=True))
        self.repo.commit(f"{branch}: the first commit")
        for turn in range(max(len(getattr(merge, branch)) for merge in self.scenes.values())):
            for name, merge in self.scenes.items():
                if turn < len(steps := getattr(merge, branch)):
                    self.put(name, *steps[turn], new=merge.renamed == branch)
            asked = {one.file for one in self.repo.found()}
            allowed = {self.file(name, merge.renamed == branch) for name, merge in self.scenes.items()
                       if merge.past_the_hook}
            assert asked <= allowed, f"{branch}, commit {turn + 1}: a branch is red before any merge: {asked - allowed}"
            self.repo.commit(f"{branch}: change {turn + 1}")

    def begin(self, onto: str) -> None:
        """The merge of the other branch into a copy of `onto`, in progress, its files as their author leaves them."""
        self.repo.git("switch", "-q", "-C", f"merge-on-{onto}", onto)
        other = SIDE if onto == MAIN else MAIN
        self.repo.world.git(self.repo.repo, "merge", "--no-ff", "--no-commit", other, check=False)
        assert (self.repo.repo / ".git" / "MERGE_HEAD").exists(), "no merge is in progress: the scenes prove nothing"
        for name, merge in self.scenes.items():
            if merge.by_git:
                got = self.repo.text(self.file(name, bool(merge.renamed)))
                assert got == self.own(name, merge.merged), f"{name}: git merged otherwise: the scene proves nothing"
            if merge.renamed:
                (self.repo.repo / self.file(name)).unlink(missing_ok=True)
            self.put(name, merge.items, merge.merged, bool(merge.renamed))
        self.repo.add()

    def read(self, tree: str) -> dict[str, list]:
        """Each finding of `check` on `tree`, by its scene, with the place of its row."""
        rows = {}
        for name, merge in self.scenes.items():
            file = self.file(name, bool(merge.renamed))
            lines = [line for line, text in enumerate(self.repo.text(file).splitlines(), 1) if "DEC-" in text]
            rows[file] = (name, lines)
        out: dict[str, list] = {name: [] for name in self.scenes}
        for one in self.repo.found(tree):
            name, lines = rows[one.file]
            out[name].append((lines.index(one.line), one))
        return out

    def verdicts(self, tree: str) -> dict[str, Verdicts]:
        """What `check` says on `tree`; the rows are those that `tessr fix`, run twice, would leave there."""
        found = self.read(tree)
        before = self.repo.contents()
        self.repo.fix()
        fixed = {name: numbers_of(self.repo.text(self.file(name, bool(merge.renamed))))
                 for name, merge in self.scenes.items()}
        assert not self.repo.fix(), "`tessr fix`, run again, changed a file"
        for path, data in before.items():
            (self.repo.repo / path).write_bytes(data)
        out = {}
        for name, merge in self.scenes.items():
            said: list[object] = [None] * len(numbers_of(merge.merged))
            for row, one in found[name]:
                said[row] = one.verdict
            out[name] = Verdicts(tuple(said), tuple(sorted((row, one.code, kind(one.next)) for row, one in found[name])),
                                 fixed[name])
        return out

    def everywhere(self) -> dict[str, dict[str, Verdicts]]:
        """The verdicts of the merge on each branch, staged and then committed past the hook."""
        out = {}
        for onto in (MAIN, SIDE):
            self.begin(onto)
            out[f"on {onto}, staged"] = self.verdicts("staged")
            self.repo.add()
            self.repo.git("commit", "-q", "--no-verify", "-m", f"merged on {onto}")
            out[f"on {onto}, committed"] = self.verdicts("HEAD")
        return out


def left_by_fix(merge: Merge) -> tuple[int, ...]:
    """The rows `tessr fix` leaves: each moved where it owes a repair, and there as it was where it asks or is silent."""
    return tuple(owed if isinstance(owed, int) else row for row, owed in zip(numbers_of(merge.merged), merge.owed,
                                                                             strict=True))


def differing(scenes: dict[str, Merge], got: dict[str, dict[str, Verdicts]]) -> list[str]:
    """Each scene that is read otherwise than it is owed, or in two ways."""
    out = []
    for name, merge in scenes.items():
        for where, told in got.items():
            if told[name].said != merge.owed:
                out.append(f"{name}: {where}: owed {merge.owed}, said {told[name].said}")
            if told[name].rows != left_by_fix(merge):
                out.append(f"{name}: {where}: `tessr fix` owed {left_by_fix(merge)}, left {told[name].rows}")
        kinds = {told[name].kinds for told in got.values()}
        if len(kinds) > 1:
            out.append(f"{name}: read in {len(kinds)} ways: {[(where, told[name].kinds) for where, told in got.items()]}")
    return out
