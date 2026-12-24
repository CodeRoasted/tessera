"""Two branches with two best common ancestors: `tessr check` names the same one, the newest, then the smallest id,
whether or not git has written a commit-graph. One ancestor declares a name that the judged branch dropped, so the
`next:` of `E-NAME-UNBOUND` tells which was read: it names the merge of `main` only when the ancestor held no name."""

from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

import pytest

from support.identity import SPEC_DOC
from support.names import GLOBAL_REGISTRIES, NAMES_HEADER
from support.world import FORMS_REGISTRIES, World, local_repo_with, run_bounded, write_lf

NAMES = "docs/names.md"
DATE = 1_900_000_000
MERGE_FIRST = 'merge main, whose tree declares "Ledger"'
RESTORE = "restore its row in a declaring file"


ONE_DATE = (("A", (), 0), ("B", (), 0), ("M", ("A", "B"), 0), ("C", ("B",), 0), ("P", ("A", "C"), 0), ("Q", ("M",), 0))
"""Each commit, its parents (none: the fixture's own commit) and its committer date, seconds after `DATE`: `P` and `Q`
have two bases, `A` and `B`."""
OLDER_THAN_ITS_PARENT = (("late", (), 48), ("B", ("late",), 0), ("A", (), 28), ("P", ("B", "A"), 60), ("Q", ("B", "A"), 33))
"""The bases of `P` and `Q` are `A`, the newest, and `B`, older than its own parent `late`."""
TIED_BEHIND_A_LATER_PARENT = (("late", (), 20), ("B", ("late",), 0), ("A", (), 0), ("P", ("A", "B"), 33), ("Q", ("B", "A"), 0))
"""Both bases have one date, and `B` is older than its own parent `late`."""
MOVES_SINCE = {ONE_DATE: (2, 43), TIED_BEHIND_A_LATER_PARENT: (2, 43), OLDER_THAN_ITS_PARENT: (2, 44)}
"""The git from which the base that `git merge-base` names alone must move as a commit-graph is written: 2.34.1 names
one base of each shape before and after, and 2.43.0 the newest where the two dates differ."""
UNDATED = {"A": (("A", (), None), ("B", (), 0), ("P", ("A", "B"), 60), ("Q", ("B", "A"), 33)),
           "B": (("A", (), 0), ("B", (), None), ("P", ("A", "B"), 60), ("Q", ("B", "A"), 33))}
"""The committer line of one base, by its name here, ends with the address: it holds no date."""


class Crossed(NamedTuple):
    """`P`, checked out, declares the name no more, and `Q`, `main`'s tip, declares it."""

    repo: Path
    ids: dict[str, str]

    def plain_pick(self, world: World) -> str:
        """The base git names alone, asked in the order the engine asks: the judged commit, then the default branch's."""
        oid = world.git(self.repo, "merge-base", self.ids["P"], self.ids["Q"])
        return next(name for name, held in self.ids.items() if held == oid)


def crossed(world: World, name: str, shape: tuple, declaring: str, smaller: str) -> Crossed:
    """A repository of the history `shape`, whose base `declaring`, `A` or `B`, declares the name and the other does
    not, and whose base `smaller` has the smaller id."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, NAMES: NAMES_HEADER},
                           FORMS_REGISTRIES + GLOBAL_REGISTRIES, name=name)
    minted = world.tessr(repo, "mint", "global", "Ledger", "--json")
    assert minted.code == 0, minted.out + minted.err
    declared = (repo / NAMES).read_text("utf-8")
    assert "Ledger" in declared, declared
    ids = {"root": world.git(repo, "rev-parse", "HEAD")}

    def tree(of: str) -> str:
        write_lf(repo / NAMES, declared if of in (declaring, "Q") else NAMES_HEADER)
        write_lf(repo / "docs/other.md", f"{of}\n")
        world.git(repo, "add", "-A")
        return world.git(repo, "write-tree")

    def commit(of: str, held: str, parents: tuple[str, ...], at: int | None, turn: int = 0) -> str:
        stamp = f"{DATE + (at or 0)} +0000"
        above = [word for parent in parents or ("root",) for word in ("-p", ids[parent])]
        done = run_bounded(["git", "commit-tree", held, *above, "-m", f"{of} {turn}"], cwd=repo,
                           env={**world.env, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp},
                           capture_output=True, encoding="utf-8")
        assert done.returncode == 0, done.stderr
        return done.stdout.strip() if at is not None else undated(done.stdout.strip())

    def undated(dated: str) -> str:
        """The same commit, its committer line cut after the address."""
        raw = run_bounded(["git", "cat-file", "commit", dated], cwd=repo, env=world.env, capture_output=True).stdout
        cut = re.sub(rb"(?m)^(committer .*>) \d+ [+-]\d+$", rb"\1", raw, count=1)
        assert cut != raw, raw
        done = run_bounded(["git", "hash-object", "-t", "commit", "-w", "--stdin", "--literally"], cwd=repo, input=cut,
                           env=world.env, capture_output=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.decode().strip()

    def fits(of: str, oid: str) -> bool:
        """Of the two bases, the first written has an id in the middle, so one id in four fits the second."""
        other = {"A": "B", "B": "A"}.get(of)
        if other is None:
            return True
        return (oid < ids[other]) is (smaller == of) if other in ids else oid[0] in "456789ab"

    for of, parents, at in shape:
        held = tree(of)
        ids[of] = next(oid for turn in range(1000) if fits(of, oid := commit(of, held, parents, at, turn)))
    world.git(repo, "update-ref", "refs/heads/main", ids["Q"])
    world.git(repo, "update-ref", "refs/heads/work", ids["P"])
    world.git(repo, "symbolic-ref", "HEAD", "refs/heads/work")
    world.git(repo, "reset", "-q", "--hard")
    assert set(world.git(repo, "merge-base", "--all", ids["P"], ids["Q"]).split()) == {ids["A"], ids["B"]}
    return Crossed(repo, ids)


def advice(world: World, repo: Path) -> str:
    """The `next:` of the dropped name, as `tessr check` gives it with nothing remembered, its engine ended after."""
    answer = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    (unbound,) = [error for error in answer.json()["errors"] if error["code"] == "E-NAME-UNBOUND"]
    world.tessr(repo, "system", "engine", "stop")
    return unbound["next"]


@pytest.mark.parametrize("smaller", ["A", "B"])
@pytest.mark.parametrize("declaring", ["A", "B"])
@pytest.mark.parametrize("shape", [pytest.param(ONE_DATE, id="one date"),
                                   pytest.param(TIED_BEHIND_A_LATER_PARENT, id="one date, a base older than its parent"),
                                   pytest.param(OLDER_THAN_ITS_PARENT, id="a base older than its parent")])
def test_a_commit_graph_does_not_move_the_base_a_verdict_reads(world, shape, declaring, smaller):
    # refs: AC-draft-81b0f7-1
    """The base read is the newest, then the one of the smallest id, before `git commit-graph write` and after, where
    the one git names alone moves."""
    read = "A" if shape is OLDER_THAN_ITS_PARENT else smaller
    wanted = RESTORE if declaring == read else MERGE_FIRST
    picks, told = [], []
    for name, graph in (("before", False), ("after", True)):
        made = crossed(world, name, shape, declaring, smaller)
        if graph:
            world.git(made.repo, "commit-graph", "write", "--reachable")
        picks.append(made.plain_pick(world))
        told.append(advice(world, made.repo))
    git = tuple(int(part) for part in world.git(world.root, "--version").split()[2].split(".")[:2])
    assert picks[0] != picks[1] or git < MOVES_SINCE[shape], f"git alone names {picks[0]} before and after: the fixture proves nothing"
    assert [found[:len(wanted)] for found in told] == [wanted, wanted], f"not base {read}'s; git alone names {picks}"


@pytest.mark.parametrize("declaring", ["A", "B"])
@pytest.mark.parametrize("without", ["A", "B"])
def test_a_base_whose_committer_line_holds_no_date_is_the_oldest(world, without, declaring):
    # refs: AC-draft-81b0f7-1
    """It has the smaller id, so it would be read were it taken for as new as the other, or for the newest."""
    made = crossed(world, "undated", UNDATED[without], declaring, without)
    wanted = MERGE_FIRST if declaring == without else RESTORE
    assert advice(world, made.repo)[:len(wanted)] == wanted
