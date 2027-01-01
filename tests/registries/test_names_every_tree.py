"""ADR-5.2's rule on names that change hands, over every tree of four names (`support.nametrees`). `main` binds three
documents at `old.md`, `other.md` and `last.md`; a branch leaves at each of these names, and at `third.md`, one of the
three documents, a new text or nothing: 625 trees, and 256 where two of the documents have one text. Each is read staged
and committed, and two authors follow what `check` prints, one taking the first action of every choice, one the second.

The parallel half judges one tree of each kind, 130 kinds of three texts, another one for each author. The slow half
judges the 256 trees of two equal texts, whole: they alone ever held a fault that the kinds did not show, and a tree
staged and the same tree committed never gave two answers, so each author has one of the two. A tree has a Registry of
its own, whose three texts no other Registry holds: one `tessr check` judges as many trees as there are Registries, and
each round gives each Registry its next tree."""

from __future__ import annotations

import functools
import itertools
import re
import string
from collections.abc import Callable

import pytest

from support.exchanged import actions, offers, outright, title_of
from support.nametrees import (A, AUTHORS, B, C, HOME, NAMES, NEW, NOTHING, Tree, every_tree, one_of_each_kind, settled,
                               shown)
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

NUMBER = {A: 1, B: 2, C: 3}
REGISTRIES = {"kinds": 33, "all": 63}
STEPS = 9
"""How many lines one tree may need: a line that shows itself again is a defect."""


class Forest:
    """One Registry per tree of a round, `t<key>` at `docs/<key>`, in one repository in Local mode."""

    def __init__(self, world, equal: bool, registries: int):
        self.world, self.equal = world, equal
        self.keys = ["".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2)][:registries]
        declared = "".join(f'\n[registries.t{key}]\nprefix = "T{key.upper()}"\ntitle = "Trees {key}"\ncounter_start = 1\n'
                           f'\n[registries.t{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n' for key in self.keys)
        files = {f"docs/{key}/{home}.md": self.text(key, each) for key in self.keys for each, home in HOME.items()}
        self.repo = local_repo_with(world, files, registries=f'schema = 15\n\n[project]\nname = "trees"\n{declared}')
        for each in (A, B, C):
            self.service.adopt([f"docs/{key}/{HOME[each]}.md" for key in self.keys], False)
        assert world.git(self.repo, "status", "--porcelain") == "", "the numbers are in the Ledgers alone"
        world.git(self.repo, "checkout", "-q", "-b", "work")

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def text(self, key: str, token: str, name: str = "") -> str:
        subject = {A: "Cold store", B: "Cold store" if self.equal else "Night shift", C: "Harbour gate",
                   NEW: f"New page {name}"}[token]
        return f"# {subject} {key}\n\nWhat {key} says of {subject.lower()}, in one line.\n"

    def documents(self, key: str) -> dict[str, str]:
        """The text `main` holds for each document of the Registry `key`."""
        return {each: self.text(key, each) for each in (A, B, C)}

    def plant(self, trees: dict[str, Tree], committed: bool) -> None:
        """The branch put back at `main`, then each Registry given its tree, in one step, staged or committed."""
        self.world.git(self.repo, "reset", "-q", "--hard", "main")
        self.world.git(self.repo, "clean", "-q", "-f", "-d")
        for key, tree in trees.items():
            (self.repo / f"docs/{key}").mkdir(parents=True, exist_ok=True)
            for name, token in zip(NAMES, tree):
                path = self.repo / f"docs/{key}/{name}.md"
                if token == NOTHING:
                    path.unlink(missing_ok=True)
                else:
                    write_lf(path, self.text(key, token, name))
        self.world.git(self.repo, "add", "-A")
        if committed:
            self.world.git(self.repo, "commit", "-q", "--allow-empty", "-m", "the act")

    def findings(self) -> dict[str, list[dict]]:
        found: dict[str, list[dict]] = {key: [] for key in self.keys}
        for error in self.service.check("staged", False, None)["errors"]:
            place = error["location"].split("/")
            assert place[0] == "docs", f"a finding outside the trees: {error}"
            found[place[1]].append(error)
        return found

    def run(self, lines: list[str]) -> str | None:
        """Each line run as printed, one after another; the refusal of the first refused."""
        service = self.service
        for line in lines:
            words = line.split()
            if words[0] == "retitle":
                first, _, rest = (self.repo / words[1]).read_text("utf-8").partition("\n")
                write_lf(self.repo / words[1], f"{first}, as numbered\n{rest}")
                continue
            if words[0] == "git":
                self.world.git(self.repo, *words[1:])
                continue
            service.begin_operation()
            try:
                if words[1] == "relink":
                    service.relink(words[2], words[3])
                else:
                    assert words[1] == "retire" and words[3] == "--by", line
                    service.retire(words[2], "", by=words[4])
            except TesseraError as refused:
                return f"`{line}`, printed, is refused: {refused}"
        return None

    def bound(self) -> dict[str, str | None]:
        """The path each number of every Registry is bound to, None when it is retired or bound to none: read at once."""
        return {node["address"]: None if node.get("state") == "retired" else node["path"]
                for node in self.service.graph("staged")["nodes"]}

    def ends(self) -> dict[str, dict[str, str | None]]:
        """For each Registry, the title of the file each number is bound to, None when it is bound to none."""
        bound = self.bound()
        return {key: {each: self.title(bound[f"T{key.upper()}-{number}"]) for each, number in NUMBER.items()}
                for key in self.keys}

    def title(self, path: str | None) -> str | None:
        return title_of((self.repo / path).read_text("utf-8")) if path else None


def wrong_offers(forest: Forest, key: str, errors: list[dict]) -> list[str]:
    """Each `next:` of `errors` that offers a number a file that is not its document: one that holds another Entry's, or
    any file while another one, alone, holds its own. A file at another Entry's home that holds that Entry's document is
    never its own, though the two have one text."""
    documents = forest.documents(key)
    entries = {f"T{key.upper()}-{NUMBER[each]}": each for each in documents}
    files = {path.stem: path.read_text("utf-8") for path in (forest.repo / f"docs/{key}").glob("*.md")}
    wrong = []
    for error in errors:
        for entry, path in offers(error["next"]):
            each, text = entries[entry], files[path.split("/")[-1].removesuffix(".md")]
            homes = {home for other, home in HOME.items() if other != each and files.get(home) == documents[other]}
            standing = [name for name, held in files.items() if held == documents[each] and name not in homes]
            if text != documents[each] and (text in documents.values() or len(standing) == 1):
                wrong.append(f"{error['code']} {error['location']} offers {entry} the file {path}, "
                             f"\"{title_of(text)}\": {error['next']}")
    return wrong


def adopted_twice(forest: Forest, key: str, errors: list[dict], bound: Callable[[], dict[str, str | None]]) -> list[str]:
    """Each `next:` of `errors` that offers an adoption and no relink, for a document that has a number: the text `main` holds at an
    active Entry's home, while the file that `bound()` gives the Entry holds another. A text two entries have on `main`
    is a blank."""
    documents = forest.documents(key)
    numbers = {text: number for number, text in zip(NUMBER.values(), documents.values())
               if [*documents.values()].count(text) == 1}
    wrong = []
    for error in errors:
        if "tessr adopt " not in error["next"] or "tessr relink " in error["next"]:
            continue
        text = (forest.repo / error["location"]).read_text("utf-8")
        if text in numbers:
            path = bound()[f"T{key.upper()}-{numbers[text]}"]
            if path and (forest.repo / path).read_text("utf-8") != text:
                wrong.append(f"{error['location']}, \"{title_of(text)}\", which has the number {numbers[text]}: "
                             f"{error['next']}")
    return wrong


def chosen(forest: Forest, key: str, line: str, author: str, fresh: str) -> list[str]:
    """The commands `author` runs for `line`; none where a new document is left to adopt, or a lost one to restore."""
    if choice := actions(line, fresh):
        return [run for run in choice[AUTHORS.index(author)] if not run.startswith("tessr adopt ")]
    if beside := re.match(r"if it is (?:that entry|one of the unbound entries [^:]+): tessr relink (\S+) ([^\s;]+);", line):
        named, path = beside.groups()
        text = (forest.repo / path).read_text("utf-8")
        own = [f"T{key.upper()}-{NUMBER[each]}" for each, document in forest.documents(key).items() if document == text]
        listed = [entry for entry in own if entry == named or (named == "<its id>" and re.search(rf"{entry}[,:]", line))]
        return [f"tessr relink {listed[0]} {path}"] if listed else []
    alone = outright(line)
    return [alone] if alone else []


def followed(forest: Forest, planted: dict[str, Tree], author: str) -> list[str]:
    """Every tree of a round followed by `author` to its end, one line of each tree a step, each step judged; every
    fault met on the way, once each. A line that is refused ends its tree."""
    failed, going = [], set(planted)
    for step in range(STEPS):
        found, bound = forest.findings(), functools.cache(forest.bound)
        for key in sorted(going):
            failed += [f"{shown(planted[key])}: {wrong}" for wrong in
                       (*wrong_offers(forest, key, found[key]), *adopted_twice(forest, key, found[key], bound))]
        for key in sorted(going):
            runs = next(filter(None, (chosen(forest, key, error["next"], author, f"docs/{key}/fresh{step}.md")
                                      for error in found[key])), [])
            refused = forest.run(runs)
            if refused:
                failed.append(f"{shown(planted[key])}: {refused}")
            if refused or not runs:
                going.discard(key)
        forest.world.git(forest.repo, "add", "-A")
        if not going:
            break
    return [*dict.fromkeys(failed), *(f"{shown(planted[key])}: its lines never end" for key in sorted(going))]


def misplaced(forest: Forest, planted: dict[str, Tree], author: str, equal: bool) -> list[str]:
    """Each settled number that is not on its document, and, whatever the model says, each number that is on another
    document of a tree with no copy while its own stands there."""
    failed, ends = [], forest.ends()
    for key, tree in planted.items():
        titles = {each: title_of(text) for each, text in forest.documents(key).items()}
        for each, right in titles.items():
            end = ends[key][each]
            swapped = not equal and each in tree and end != right and end in titles.values() \
                and all(tree.count(other) <= 1 for other in HOME)
            if swapped or (each in settled(tree, author, equal) and end != right):
                failed.append(f"{shown(tree)}: the number of \"{right}\" ends on \"{end}\"")
    return failed


FAST = [(False, "kinds", 130, "first", False), (False, "kinds", 130, "second", True)]
SLOW = [(True, "all", 256, "first", False), (True, "all", 256, "second", True)]


@pytest.mark.parametrize("equal, which, count, author, committed", [
    pytest.param(*case, marks=[pytest.mark.slow] if case in SLOW else [],
                 id="-".join(["two-equal-texts" if case[0] else "three-texts", case[1], case[3],
                              "committed" if case[4] else "staged"])) for case in FAST + SLOW])
def test_every_printed_line_leads_each_number_to_its_own_document_in_any_tree_of_four_names(
        world, equal, which, count, author, committed):
    # refs: AC-28, ADR-5.2
    """First and after each step, no `next:` offers an Entry a file that is not its document, nor a document that has a
    number a second one. Followed to the end, each printed line runs, and each settled number is on its own document."""
    trees = every_tree(equal) if which == "all" else one_of_each_kind(equal, AUTHORS.index(author))
    assert len(trees) == count
    size = REGISTRIES[which]
    forest = Forest(world, equal, size)
    failed: list[str] = []
    for start in range(0, len(trees), size):
        planted = dict(zip(forest.keys, trees[start:start + size]))
        forest.plant(planted, committed)
        failed += [*followed(forest, planted, author), *misplaced(forest, planted, author, equal)]
    bad = len({line.split(":")[0] for line in failed})
    assert not failed, f"{bad} of {len(trees)} trees:\n" + "\n".join(failed)
