"""Each route of a refusal that asks the Ledger's owner (AC-11, AC-draft-592518-1), run as printed to the mint that
follows it: a head was lost, or was taken back on purpose."""

from __future__ import annotations

import re

import pytest

from support.held import Held, claimed, four, mint, numbers, three
from support.installed import ok
from support.paste import grammar_defects, paste_defects, printed_nexts
from support.recovery import shell
from support.regressed import rejoined, restored
from support.stale import ALLOC, RESET, applied, cloned


def fresh(held: Held) -> list[str]:
    """The next number a fresh clone is given."""
    return numbers(held, 1, cloned(held.world, held.remote, "fresh"))


def refused(held: Held, expected: str) -> str:
    """A, whose mark is the head that is gone, is refused with the one line `expected`, and nothing moved."""
    before = held.head()
    said = mint(held, held.a, "Again")
    assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err and "--force" not in said.err, said.err
    [line] = printed_nexts(said.err)
    assert line == expected and paste_defects(line) == [] == grammar_defects(line, None), line
    assert held.head() == before
    return line


def command(line: str) -> str:
    """The command of the first route, as printed."""
    return line.split("asks its user: ", 1)[1].split("; if its owner", 1)[0]


@pytest.mark.parametrize("lost", [True, False], ids=["it was lost", "it was taken back"])
def test_the_line_of_a_ledger_set_back_leads_each_owner_to_the_next_mint(world, lost):
    # refs: AC-11, ADR-2.2
    held = three(world, granted=False)
    four(held)
    s = held.head()
    held.set_to(held.base)
    line = refused(held, restored(s, ALLOC))
    if lost:
        shell(world, held.a, command(line))
        assert held.head() == s and numbers(held, 1, held.a) == ["DEC-5"]
    else:
        assert fresh(held) == ["DEC-4"] and world.git(held.remote, "rev-parse", f"{ALLOC}~1") == held.base


@pytest.mark.parametrize("lost", [True, False], ids=["it was lost", "it was taken back"])
def test_the_line_of_a_ledger_on_another_history_leads_each_owner_to_the_next_mint(world, lost):
    # refs: AC-11, ADR-2.2
    held = three(world, granted=False)
    four(held)
    held.set_to(held.base)
    assert numbers(held, 1, cloned(world, held.remote, "c")) == ["DEC-4"]
    head = held.head()
    line = refused(held, rejoined("adr"))
    if lost:
        assert "DEC-4" in shell(world, held.a, command(line)).stdout, "both histories gave it"
        applied(world, held.a)
        assert numbers(held, 1, held.a) == ["DEC-5"] and fresh(held) == ["DEC-6"]
    else:
        assert fresh(held) == ["DEC-5"] and world.git(held.remote, "rev-parse", f"{ALLOC}~1") == head


def test_a_mark_whose_commit_git_pruned_gets_the_line_of_the_reset(world):
    # refs: AC-11, ADR-2.2
    held = three(world, granted=False)
    four(held)
    s = held.head()
    held.set_to(held.base)
    ok(world, held.a, "system", "engine", "stop")
    for argv in (("fetch", "-q", "origin"), ("reflog", "expire", "--expire=all", "--expire-unreachable=all", "--all"),
                 ("gc", "-q", "--prune=now")):
        world.git(held.a, *argv)
    assert world.git(held.a, "cat-file", "-t", s, check=False) == "", "the premise: git pruned the mark's commit"
    refused(held, rejoined("adr"))
    assert fresh(held) == ["DEC-4"]


@pytest.mark.parametrize("lost, floor", [(True, 9001), (False, 6)], ids=["they were lost", "they were taken back"])
def test_the_question_of_a_reset_leads_each_owner_to_the_next_mint(world, lost, floor):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    # Each owner types a floor above the last number given: DEC-9000 where it was lost, DEC-3 where it was taken back.
    held = three(world, granted=True)
    s = held.lost(claimed(9000))
    held.set_to(None)
    held.fetched("--prune")
    said = world.tessr(held.b, *RESET, "--floor", str(floor), "--plan")
    assert said.code == 1 and "error[E-RESET-HISTORY]" in said.err, said.out + said.err
    [line] = printed_nexts(said.err)
    routes = re.fullmatch(r"if the ledger lost them: (tessr .+?); if they were taken back on purpose: (tessr .+)", line)
    assert routes, line
    printed = shell(world, held.b, routes[1 if lost else 2]).stdout
    [digest] = re.findall(r"^digest:? ([0-9a-f]{16})$", printed, re.M)
    word = ("--include", s) if lost else ("--unknown", "released")
    ok(world, held.b, *RESET, *word, "--floor", str(floor), "--confirm", "adr", "--digest", digest)
    assert fresh(held) == [f"DEC-{floor + 1}"]
