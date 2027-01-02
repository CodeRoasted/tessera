"""No sequence of commands gives one number to two documents, or loses a Ledger, over what an earlier build left (AC-130,
ADR-13.2): every sequence of `DEPTH` acts from each of four states of a remote.

`plan` (`PLN`) gave PLN-1, which landed, PLN-2, landed then deleted, and PLN-3, which never landed. Two clones act: `a`, and
`slept`, which saw all of it and fetches nothing of its own. Each act runs the commands that a person runs, and may be refused. What
is asked after each act: an id given was given to nobody, every Ledger stands at its head or after it, and no record changed."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from support import oldrecords
from support.clearing import clear
from support.question import answered, at_a_console
from support.unfetched import declared
from support.world import Result, World, remove_tree, write_lf

HEAD = 'schema = 15\n\n[project]\nname = "histories"\n'
ADR = declared("adr", "ADR")
CONFIG = ".tessera/registries.toml"
ALLOC = "refs/tessera/alloc/"
DEPTH = int(os.environ.get("TESSR_HISTORY_DEPTH", "1"))
"""The suite runs one act, then a mint in each clone. A campaign sets 2 or 3: eight times as many histories for each."""
ID = re.compile(r"\bPLN-\d+\b")


@dataclass
class Node:
    """A remote and its two clones, in the folder `root`, and the ids given so far."""

    root: Path
    given: set[str] = field(default_factory=set)
    done: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.world = World(self.root)
        self.remote, self.a, self.slept = (self.root / name for name in ("remote.git", "a", "slept"))
        self.world.clones += [self.a, self.slept]

    def run(self, *argv: str, at: Path | None = None) -> Result:
        return self.world.tessr(at or self.a, *argv)

    def child(self, root: Path, act: str) -> Node:
        """A copy of this node, whose clones fetch from the copied remote."""
        root.mkdir()
        for name in ("remote.git", "a", "slept"):
            shutil.copytree(self.root / name, root / name, symlinks=True,
                            ignore=shutil.ignore_patterns("engine*", "objects.lock"))
            if name != "remote.git":
                self.world.git(root / name, "remote", "set-url", "origin", str(root / "remote.git"))
        return Node(root, set(self.given), (*self.done, act))

    def key(self) -> str | None:
        """The key that `main` declares with `PLN`."""
        text = self.world.git(self.a, "show", f"HEAD:{CONFIG}", check=False)
        found = re.search(r'^\[registries\.(\w+)\]\nprefix = "PLN"', text, re.M)
        return found[1] if found else None

    def land(self, message: str) -> None:
        self.world.git(self.a, "add", "-A")
        if self.world.git(self.a, "status", "--porcelain"):
            self.world.git(self.a, "commit", "-q", "--no-verify", "-m", message)
        self.world.git(self.a, "push", "-q", "origin", "main")

    def declares(self, key: str | None) -> None:
        """`main` declares `PLN` under `key`, or under none, every active entry of the key it had retired first."""
        before = self.key()
        if before:
            rows = self.world.ledger_file(self.remote, f"{ALLOC}{before}", "entries") or ""
            for number in re.findall(r"^(\d+)\tactive\t", rows, re.M):
                self.run("retire", f"PLN-{number}", "--now", "--force", "--reason", "done")
        shutil.rmtree(self.a / "docs", ignore_errors=True)
        start = re.search(r"\n\[horizon\]\n.*\n", (self.a / CONFIG).read_text("utf-8")) if (self.a / CONFIG).is_file() else None
        self.world.write_config(self.a, HEAD + ADR + (declared(key, "PLN") if key else "") + (start[0] if start else ""))
        self.land("another declaration")
        at_a_console(self.world, self.a, "setup", "converge", typed="y\n")

    def heads(self) -> dict[str, str]:
        return self.world.remote_refs(self.remote)


def taken(node: Node, said: Result, argv: tuple[str, ...]) -> None:
    """The ids that a grant printed were given to nobody."""
    for entry in dict.fromkeys(ID.findall(said.out if said.code == 0 else "")):
        assert entry not in node.given, f"{entry} is given twice by {argv} after {node.done}\n{said.out}{said.err}"
        node.given.add(entry)


def mint(node: Node) -> None:
    """A number that lands."""
    if key := node.key():
        argv = ("mint", key, f"Number {len(node.given)}")
        taken(node, node.run(*argv), argv)
        node.land("a document")


def late_mint(node: Node) -> None:
    """A number that the clone that slept gives, its file lost."""
    argv = ("mint", "plan", "Late")
    taken(node, node.run(*argv, at=node.slept), argv)
    node.world.git(node.slept, "clean", "-qfd", "docs", check=False)


def adopt(node: Node) -> None:
    """A document whose name states no number."""
    if key := node.key():
        path = f"docs/{key}/loose-{len(node.given)}.md"
        (node.a / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(node.a / path, f"# Loose\n\nThe document after {node.done}.\n")
        taken(node, node.run("adopt", path), ("adopt", path))
        node.land("an adopted document")


def other_key(node: Node) -> None:
    """`PLN` under the other key."""
    node.declares("notes" if node.key() == "plan" else "plan")


def withdrawn(node: Node) -> None:
    """`PLN` declared no more, or declared again under its first key."""
    node.declares(None if node.key() else "plan")


def horizon(node: Node) -> None:
    """The Horizon at the tip of `main`."""
    if (node.a / CONFIG).is_file():
        node.run("setup", "horizon", node.world.git(node.a, "rev-parse", "HEAD"))
        node.land("the horizon moves")
        at_a_console(node.world, node.a, "setup", "converge", typed="y\n")


def cleared(node: Node) -> None:
    """A clear, landed, then undone by a revert."""
    if (node.a / CONFIG).is_file():
        clear(node.world, node.a)
        node.land("Clear Tessera")
        if not (node.a / CONFIG).is_file():
            node.world.git(node.a, "revert", "--no-edit", "HEAD")
        node.land("Tessera again")
        answered(node.world, node.a, "setup", "converge")


def reset(node: Node) -> None:
    """A reset of the Registry, one number above its counter."""
    key = node.key()
    held = key and node.world.ledger_file(node.remote, f"{ALLOC}{key}", "counter")
    if held:
        above = ("ledger", "reset", key, "--floor", str(int(held) + 1))
        planned = node.run(*above, "--plan", "--json")
        if planned.code == 0:
            node.run(*above, "--confirm", key, "--digest", planned.json()["digest"])


ACTS = {act.__name__: act for act in (mint, late_mint, adopt, other_key, withdrawn, horizon, cleared, reset)}


def started(root: Path) -> Node:
    """The remote before an earlier build deleted anything."""
    root.mkdir()
    node = Node(root)
    world = node.world
    world.seeded_remote(HEAD + ADR + declared("plan", "PLN"))
    for clone in ("a", "slept"):
        world.clone(node.remote, clone)
    for title in ("One", "Two", "Three"):
        said = node.run("mint", "plan", title)
        taken(node, said, ("mint", "plan", title))
        if title != "Three":
            node.land(title)
    world.git(node.a, "clean", "-qfd", "docs")
    assert node.given == {"PLN-1", "PLN-2", "PLN-3"}, node.given
    world.git(node.slept, "pull", "-q")
    assert node.run("system", "fetch", at=node.slept).code == 0
    next((node.a / "docs/plan").glob("*2*.md")).unlink()
    node.land("PLN-2 is deleted")
    return node


def purged(node: Node) -> None:
    node.declares(None)
    oldrecords.purged(node.world, node.a, "plan")
    node.declares("plan")


def put_back(node: Node) -> None:
    """The head one number before the one deleted, pushed back by hand."""
    head = node.heads()[f"{ALLOC}plan"]
    node.declares(None)
    oldrecords.purged(node.world, node.a, "plan")
    node.world.git(node.a, "push", "-q", "origin", f"{head}^:{ALLOC}plan")
    node.world.git(node.a, "revert", "--no-edit", "HEAD")
    node.land("plan again")


def restarted(node: Node) -> None:
    """dev7 read no floor behind the Horizon: PLN-1 is another document's now."""
    node.declares(None)
    oldrecords.purged(node.world, node.a, "plan")
    floor = node.heads()["refs/tessera/floor/PLN"]
    oldrecords.ref(node.world, node.remote, "refs/tessera/floor/PLN", None)
    node.run("system", "engine", "stop")  # Windows deletes no file that the engine holds open
    remove_tree(node.a / ".git/tessera")
    node.run("setup", "horizon", node.world.git(node.a, "rev-parse", "HEAD"))
    node.declares("plan")
    node.given.clear()
    mint(node)
    assert node.given == {"PLN-1"}, "the premise: the numbers began again"
    node.given |= {"PLN-2", "PLN-3"}
    oldrecords.ref(node.world, node.remote, "refs/tessera/floor/PLN", floor)


def cleared_once(node: Node) -> None:
    oldrecords.cleared(node.world, node.a)
    node.declares("plan")


LEFT = {act.__name__: act for act in (purged, put_back, restarted, cleared_once)}


@pytest.mark.parametrize("left", LEFT)
def test_no_sequence_of_acts_gives_a_number_twice_or_loses_a_ledger(tmp_path, left):
    # refs: AC-130, AC-622, ADR-13.2
    first = started(tmp_path / "first")
    LEFT[left](first)
    first.world.stop_all()
    records = oldrecords.records(first.world, first.remote)
    assert records, "the premise: an earlier build left a record"
    level, count, answered_by = [first], 0, {"mint": 0, "late_mint": 0}
    for depth in range(1, DEPTH + 1):
        below = []
        for node in level:
            for name, act in ACTS.items():
                count += 1
                child = node.child(tmp_path / f"n{count}", name)
                before = child.heads()
                try:
                    act(child)
                    for probe in (mint, late_mint) if depth == DEPTH else ():
                        held = len(child.given)
                        probe(child)
                        answered_by[probe.__name__] += len(child.given) > held
                finally:
                    child.world.stop_all()
                after = child.heads()
                for ref, head in before.items():
                    if ref.startswith(ALLOC):
                        assert ref in after, f"{child.done} lost {ref}"
                        child.world.git(child.remote, "merge-base", "--is-ancestor", head, after[ref])
                assert oldrecords.records(child.world, child.remote) == records, f"{child.done} changed a record"
                below.append(child)
            remove_tree(node.root)
        level = below
    told = f"of {len(level)} histories, those that still give a number: {answered_by}"
    assert answered_by["mint"] >= len(level) // 2 and answered_by["late_mint"] >= len(level) // 8, told
