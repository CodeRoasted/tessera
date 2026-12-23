"""ADR-5.2's rule on names that change hands, over every tree of four names. `main` binds three documents at `old.md`,
`other.md` and `last.md`; a branch leaves at each of these names, and at `third.md`, one of the three documents, a new
text or nothing: 625 trees, and 256 where two of the documents have one text.

The parallel half of the suite judges one tree of each kind, two trees being of one kind when exchanging `main`'s three
documents, each with its name, makes one the other: 130 kinds. The slow half judges the 625, so nothing is left to a
draw. A tree has a Registry of its own, whose three texts no other Registry holds: one `tessr check` judges as many
trees as there are Registries, and each round gives each Registry its next tree."""

from __future__ import annotations

import itertools
import string

import pytest

from support.exchanged import offers, outright, title_of
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service

NAMES = ("old", "other", "last", "third")
A, B, C, NEW, NOTHING = "abcn-"
HOME = {A: "old", B: "other", C: "last"}
NUMBER = {A: 1, B: 2, C: 3}
REGISTRIES = {"kinds": 33, "all": 63}
STEPS = 6
"""How many times a tree's outright lines are run: three documents have at most three lines, a name put back shows at
most one more, and a line that shows itself again is a defect."""

Tree = tuple[str, str, str, str]


def moved(tree: Tree) -> dict[str, str]:
    """Each document that has moved, and the name it has: its home no longer holds it and exactly one name does."""
    held = dict(zip(NAMES, tree))
    return {each: NAMES[tree.index(each)] for each, home in HOME.items() if held[home] != each and tree.count(each) == 1}


def exchanged(tree: Tree) -> set[str]:
    """The documents of a change of names, read from ADR-5.2: a moved document that stands at another's home, each home
    it leaves being absent or holding another moved document in its turn, and the moved document whose home it took."""
    held, away, found = dict(zip(NAMES, tree)), moved(tree), set()
    owner = {home: each for each, home in HOME.items()}
    for each, name in away.items():
        if name not in owner:
            continue
        chain, last = [each], held[HOME[each]]
        while last in away and last not in chain:
            chain.append(last)
            last = held[HOME[last]]
        if last == NOTHING or last in away:
            found |= {*chain, *({owner[name]} & set(away))}
    return found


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

    def plant(self, trees: dict[str, Tree]) -> None:
        """The branch put back at `main`, then each Registry given its tree, in one step and staged."""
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

    def findings(self) -> dict[str, list[dict]]:
        found: dict[str, list[dict]] = {key: [] for key in self.keys}
        for error in self.service.check("staged", False, None)["errors"]:
            place = error["location"].split("/")
            assert place[0] == "docs", f"a finding outside the trees: {error}"
            found[place[1]].append(error)
        return found

    def run(self, lines: list[str]) -> None:
        """Each line run as printed, one after another."""
        service = self.service
        for line in lines:
            words = line.split()
            if words[0] == "git":
                self.world.git(self.repo, *words[1:])
            else:
                service.begin_operation()
                service.relink(words[2], words[3])
        self.world.git(self.repo, "add", "-A")

    def ends(self) -> dict[str, dict[str, str | None]]:
        """For each Registry, the title of the file each number is bound to, None when it is bound to none: every
        number of the tree read at once."""
        nodes = {node["address"]: node for node in self.service.graph("staged")["nodes"]}
        return {key: {each: self.title(nodes[f"T{key.upper()}-{number}"]["path"]) for each, number in NUMBER.items()}
                for key in self.keys}

    def title(self, path: str | None) -> str | None:
        return title_of((self.repo / path).read_text("utf-8")) if path else None


def wrong_offers(forest: Forest, key: str, errors: list[dict]) -> list[str]:
    """Each `next:` of `errors` that offers a number a file holding another Entry's document and not its own."""
    documents = {f"T{key.upper()}-{NUMBER[each]}": forest.text(key, each) for each in (A, B, C)}
    wrong = []
    for error in errors:
        for entry, path in offers(error["next"]):
            text = (forest.repo / path).read_text("utf-8")
            if text in documents.values() and text != documents[entry]:
                wrong.append(f"{error['code']} {error['location']} offers {entry} the file {path}, "
                             f"\"{title_of(text)}\": {error['next']}")
    return wrong


def settled(tree: Tree, equal: bool) -> set[str]:
    """The documents whose numbers must end on them once every outright line is run. Of a tree that holds only `main`'s
    documents, none twice, each one it holds; of any tree, each one of a change of names. Of two documents with one
    text neither is told from the other, so there only `last.md`'s is, where nothing stands in its place."""
    if equal:
        return {C} if tree.count(C) == 1 and tree[2] in (C, NOTHING) and NEW not in tree else set()
    alone = NEW not in tree and all(tree.count(each) <= 1 for each in HOME)
    return exchanged(tree) | ({each for each in HOME if each in tree} if alone else set())


def shown(tree: Tree) -> str:
    return ", ".join(f"{name}={token}" for name, token in zip(NAMES, tree))


def every_tree(equal: bool) -> list[Tree]:
    return list(itertools.product((A, C, NEW, NOTHING) if equal else (A, B, C, NEW, NOTHING), repeat=4))


def one_of_each_kind(equal: bool) -> list[Tree]:
    """The first tree of each kind. Where `old.md` and `other.md` have one text, they alone can be exchanged."""
    orders = [(0, 1, 2), (1, 0, 2)] if equal else list(itertools.permutations(range(3)))
    kinds, seen = [], set()
    for tree in every_tree(equal):
        if tree in seen:
            continue
        kinds.append(tree)
        for order in orders:
            renamed = {"abc"[place]: "abc"[to] for place, to in enumerate(order)} if not equal else {}
            held = [""] * 3
            for place, to in enumerate(order):
                held[to] = renamed.get(tree[place], tree[place])
            seen.add((*held, renamed.get(tree[3], tree[3])))
    return kinds


@pytest.mark.parametrize("equal, which, count", [
    (False, "kinds", 130), (True, "kinds", 160),
    pytest.param(False, "all", 625, marks=pytest.mark.slow), pytest.param(True, "all", 256, marks=pytest.mark.slow)],
    ids=["three-texts-each-kind", "two-equal-texts-each-kind", "three-texts-every-tree", "two-equal-texts-every-tree"])
def test_no_line_puts_a_number_on_another_document_in_any_tree_of_four_names(world, equal, which, count):
    # refs: AC-28, ADR-5.2
    """In every tree, first and after each step: no `next:` offers an Entry a file that holds another Entry's document.
    Then every outright line is run as printed, until none is left, and each settled number is on its own document."""
    trees = every_tree(equal) if which == "all" else one_of_each_kind(equal)
    assert len(trees) == count
    size = REGISTRIES[which]
    forest = Forest(world, equal, size)
    failed: list[str] = []
    for start in range(0, len(trees), size):
        planted = dict(zip(forest.keys, trees[start:start + size]))
        forest.plant(planted)
        open_trees = set(planted)
        for _ in range(STEPS):
            found = forest.findings()
            lines: list[str] = []
            for key in sorted(open_trees):
                failed += [f"{shown(planted[key])}: {wrong}" for wrong in wrong_offers(forest, key, found[key])]
                own = list(dict.fromkeys(filter(None, (outright(error["next"]) for error in found[key]))))
                git = [line for line in own if line.startswith("git ")]
                lines += git[:1] or own
                if not own:
                    open_trees.discard(key)
            if not lines:
                break
            forest.run(lines)
        failed += [f"{shown(planted[key])}: its lines never end" for key in sorted(open_trees)]
        ends = forest.ends()
        for key, tree in planted.items():
            for each in sorted(settled(tree, equal)):
                right = title_of(forest.text(key, each))
                if ends[key][each] != right:
                    failed.append(f"{shown(tree)}: the number of \"{right}\" ends on \"{ends[key][each]}\"")
    count = len({line.split(":")[0] for line in failed})
    assert not failed, f"{count} of {len(trees)} trees:\n" + "\n".join(failed[:12])
