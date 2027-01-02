"""What the rule on file names costs (ADR-5.2, *The cost*; AC-draft-90a03e-1): the git processes of a warm `check`, and no walk of
the history while each file is where the Ledger records its Entry."""

from __future__ import annotations

import pytest

from support.exchanged import MOVES, SHIFT, Names, new_text
from support.filenames import landed
from tessr.foundation import gitio


@pytest.fixture
def ran(monkeypatch) -> list[list[str]]:
    """The arguments of each git process that this one starts, in order."""
    calls: list[list[str]] = []
    run, start = gitio.Git.run, gitio._Reader._start

    def counted(self, *args, **options):
        calls.append([str(arg) for arg in args])
        return run(self, *args, **options)

    def started(self):
        calls.append(["cat-file", "--batch"])
        return start(self)
    monkeypatch.setattr(gitio.Git, "run", counted)
    monkeypatch.setattr(gitio._Reader, "_start", started)
    return calls


def warm(names: Names, ran: list[list[str]], tree: str = "staged") -> list[str]:
    """The git commands of a second `check` of the same tree, the index filled by the first."""
    names.errors(tree)
    ran.clear()
    names.errors(tree)
    return [call[0] for call in ran]


def landings(world, root: str, count: int) -> Names:
    """`count` landed renames of DEC-6's file, each to a name of its own."""
    names = Names(world, at_root=root)
    for turn in range(count):
        landed(names, lambda turn=turn: names.renamed([(f"n{turn - 1}" if turn else "other", f"n{turn}")]))
    return names


def test_while_no_name_changes_the_cost_is_that_of_a_repository_where_none_ever_did(world, ran):
    # refs: AC-draft-90a03e-1
    counts = []
    for root, count in (("cost-none", 1), ("cost-ten", 10)):
        names = landings(world, root, count)
        names.recorded()
        names.append("old")
        names.git("add", "-A")
        counts.append(warm(names, ran))
    assert len(counts[1]) <= len(counts[0]), counts


def test_a_name_that_changed_costs_two_processes_more_at_most_and_none_more_after_ten_landings(world, ran):
    # refs: AC-draft-90a03e-1
    plain = Names(world, at_root="cost-plain")
    plain.renamed([("other", "third"), ("old", "fourth")])
    names = Names(world, at_root="cost-shift")
    names.renamed(SHIFT)
    without, changed = warm(plain, ran), warm(names, ran)
    assert len(changed) <= len(without) + 2, (without, changed)
    later = landings(world, "cost-landings", 10)
    later.renamed([("n9", "third"), ("old", "n9")])
    assert len(warm(later, ran)) <= len(changed), "the cost grows with the landings"


def test_with_each_file_at_its_recorded_place_no_history_is_walked_for_the_names(world, ran):
    # refs: AC-draft-90a03e-1
    names = Names(world)
    names.append("old")
    names.git("add", "-A")
    for tree in ("staged", "default"):
        ran.clear()
        names.errors(tree)
        assert not [call for call in ran if call[0] == "log" and MOVES in call], ran
    ran.clear()
    names.renamed([("old", "fresh")])
    names.holds({"old": new_text("Arrivals")})
    names.errors()
    assert [call for call in ran if call[0] in ("log", "rev-list")], "the premise: a file elsewhere has the history read"
