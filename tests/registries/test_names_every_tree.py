"""The rule on file names over every tree of four names, by the real commands (ADR-5.2; AC-draft-495df9-2, *On real git*;
`support.nametrees`). `main` binds three documents at `old.md`, `other.md` and `last.md`. A branch leaves at each of these
names, and at `third.md`, one of the three, a new text or nothing: 625 trees, and 256 where two of the documents have one
text. Each is staged or committed, and its author answers each question as it is, until `check` finds nothing: each printed
line then has run, and each number is on its own document.

By day, one kind of tree in four; the slow half has one tree of each of the 130 kinds, then every tree. A tree has a
Registry of its own, whose three texts no other Registry holds: one `tessr check` judges as many trees as there are
Registries, and each round gives each Registry its next tree."""

from __future__ import annotations

import itertools
import string

import pytest

from support.exchanged import title_of
from support.filenames import Author, in_turn
from support.nametrees import A, B, C, HOME, NAMES, NEW, NOTHING, Tree, every_tree, one_of_each_kind, shown, truth
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

NUMBER = {A: 1, B: 2, C: 3}
STEPS = 12
"""How many answers one tree may need: a line that comes back for ever is a defect."""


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
        self.planned: set[str] = set()
        """The new documents whose adoption was accepted. It is planned alone, since a Ledger never goes back to the next tree's."""

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def text(self, key: str, token: str, name: str = "") -> str:
        subject = {A: "Cold store", B: "Cold store" if self.equal else "Night shift", C: "Harbour gate",
                   NEW: f"New page {name}"}[token]
        return f"# {subject} {key}\n\nWhat {key} says of {subject.lower()}, in one line.\n"

    # -- what `Author` asks of a repository --------------------------------------------------------------------------------

    def git(self, *args: str) -> str:
        return self.world.git(self.repo, *args)

    def retitle(self, path: str, title: str) -> None:
        _, _, rest = (self.repo / path).read_text("utf-8").partition("\n")
        write_lf(self.repo / path, f"# {title}\n{rest}")

    def run(self, line: str) -> None:
        words = line.split()
        if words[1] == "relink":
            self.service.relink(words[2], words[3])
        else:
            assert words[1] == "adopt", line
            self.service.adopt([words[2]], True)
            self.planned.add(words[2])

    # -- rounds ------------------------------------------------------------------------------------------------------------

    def plant(self, trees: dict[str, Tree], committed: bool) -> None:
        """The branch put back at `main`, then each Registry given its tree, in one step, staged or committed."""
        self.git("reset", "-q", "--hard", "main")
        self.git("clean", "-q", "-f", "-d")
        self.planned.clear()
        for key, tree in trees.items():
            (self.repo / f"docs/{key}").mkdir(parents=True, exist_ok=True)
            for name, token in zip(NAMES, tree):
                path = self.repo / f"docs/{key}/{name}.md"
                if token == NOTHING:
                    path.unlink(missing_ok=True)
                else:
                    write_lf(path, self.text(key, token, name))
        self.git("add", "-A")
        if committed:
            self.git("commit", "-q", "--allow-empty", "-m", "the act")

    def findings(self) -> dict[str, list[dict]]:
        found: dict[str, list[dict]] = {key: [] for key in self.keys}
        for error in self.service.check("staged", False, None)["errors"]:
            if error["location"] in self.planned:
                continue
            keys = [key for key in self.keys if f"docs/{key}/" in error["location"] or f"T{key.upper()}-" in str(error)]
            assert keys, f"a finding outside the trees: {error}"
            found[keys[0]].append(error)
        return found

    def ends(self) -> dict[str, str | None]:
        return {node["address"]: None if node.get("state") == "retired" else node["path"]
                for node in self.service.graph("staged")["nodes"]}


def followed(forest: Forest, planted: dict[str, Tree]) -> list[str]:
    """Every tree of a round answered to its end, one answer of each a step; every fault met on the way."""
    failed, going = [], set(planted)
    authors = {key: Author(forest, {NUMBER[each]: name and f"docs/{key}/{name}.md" for each, name in
                                    truth(tree, forest.equal).items()}, prefix=f"T{key.upper()}", twins=(1, 2) if forest.equal else ())
               for key, tree in planted.items()}
    for _ in range(STEPS):
        found = forest.findings()
        going = {key for key in going if found[key]}
        for key in sorted(going):
            try:
                authors[key].answer(min(found[key], key=in_turn))
            except (AssertionError, TesseraError) as refused:
                failed.append(f"{shown(planted[key])}: after {authors[key].ran}, {refused}")
                going.discard(key)
        forest.git("add", "-A")
        if not going:
            break
    failed += [f"{shown(planted[key])}: never ends, after {authors[key].ran}" for key in sorted(going)]
    ends, stopped = forest.ends(), {line.split(":")[0] for line in failed}
    for key, tree in planted.items():
        for each, number in NUMBER.items():
            path, document = ends[f"T{key.upper()}-{number}"], title_of(forest.text(key, each))
            here = path and title_of((forest.repo / path).read_text("utf-8"))
            # with no file, its text was written over in its own; of two files with one text, either is its document
            if not authors[key].truth[number] or shown(tree) in stopped or here == document:
                continue
            # a text that `main` holds at two paths says nothing: its entry stays where it was rewritten, or
            # where a copy of a document that stands at its own home was put, which is told
            over = [title_of(forest.text(key, NEW, HOME[each])), *([title_of(forest.text(key, C))] if tree[2] == C else [])]
            if not (forest.equal and each in (A, B) and path == f"docs/{key}/{HOME[each]}.md" and here in over):
                failed.append(f"{shown(tree)}: number {number} ends at {path}, \"{here}\", and its document is \"{document}\"")
    return failed


@pytest.mark.parametrize("equal, kinds, count, committed", [
    pytest.param(False, 4, 33, False, id="one-kind-in-four-staged"),
    pytest.param(False, 4, 33, True, id="one-kind-in-four-committed"),
    pytest.param(False, 1, 130, True, id="each-kind-committed", marks=pytest.mark.slow),
    pytest.param(False, 0, 625, False, id="every-tree-staged", marks=pytest.mark.slow),
    pytest.param(True, 0, 256, True, id="two-equal-texts-committed", marks=pytest.mark.slow)])
def test_answered_as_it_is_every_line_runs_and_each_number_is_on_its_own_document_in_any_tree_of_four_names(
        world, equal, kinds, count, committed):
    # refs: AC-draft-495df9-2, AC-draft-90a03e-1, AC-draft-90a03e-2
    trees = every_tree(equal)
    if kinds:
        trees = one_of_each_kind(equal, int(committed))[int(committed and kinds > 1)::kinds]
    assert len(trees) == count
    forest = Forest(world, equal, 33 if kinds else 63)
    failed: list[str] = []
    for start in range(0, len(trees), len(forest.keys)):
        planted = dict(zip(forest.keys, trees[start:start + len(forest.keys)]))
        forest.plant(planted, committed)
        failed += followed(forest, planted)
    bad = len({line.split(":")[0] for line in failed})
    assert not failed, f"{bad} of {len(trees)} trees:\n" + "\n".join(failed)
