"""AC-draft-ac9003-1: a deleted Ledger is put back on a person's word, from the clone that saw the most, and no printed
line pushes it (ADR-2.2). Every remote is a local bare repository.

`Gone`: clone A saw the Ledger of `adr` up to DOC-7, the head S, and clone B up to DOC-5; then the remote's ref is
deleted."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.question import at_a_console, meanwhile
from support.view import ok
from support.world import Result
from support.world import write_lf as _write_lf

ADR = "refs/tessera/alloc/adr"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


@dataclass
class Gone:
    world: object
    remote: Path
    a: Path
    b: Path
    seen: str
    behind: str
    day: str

    def question(self, last: int = 7) -> str:
        url = self.world.git(self.a, "remote", "get-url", "origin")
        return (f"origin ({url}) no longer holds the ledger of adr, which this clone saw up to DOC-{last}, given on "
                f"{self.day}. Put it back as this clone saw it? Answer no in a fork or a copy, or where another clone saw "
                "a later number, as tessr setup converge --plan prints it there: put it back from that clone. If the clone "
                "that saw the last number is gone, answer no and start above it, which takes its number from each entry "
                "whose document states none: tessr ledger reset adr --floor <a number above it> --plan. Only the owner of "
                "these numbers answers: an agent stops and asks its user. [y/N]")

    def head(self) -> str | None:
        return self.world.remote_refs(self.remote).get(ADR)


def granted_day(world, remote: Path, head: str, number: int) -> str:
    """The grant day of the row of `number`, as the Ledger at `head` records it (`granted`)."""
    return dict(line.split("\t") for line in world.ledger_file(remote, head, "granted").splitlines())[str(number)]


def gone(world) -> Gone:
    remote = world.seeded_remote(REGISTRIES, {"README.md": "Nothing.\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    for title in ("One", "Two", "Three", "Four", "Five"):
        ok(world.tessr(a, "mint", "adr", title), title)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "B sees DOC-5")
    behind = world.git(remote, "rev-parse", ADR)
    for title in ("Six", "Seven"):
        ok(world.tessr(a, "mint", "adr", title), title)
    world.commit_all(a, "seven documents")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/seven")
    seen = world.git(remote, "rev-parse", ADR)
    days = {granted_day(world, remote, seen, number) for number in (5, 7)}
    assert len(days) == 1, f"midnight passed while the numbers were given: {days}"
    world.git(remote, "update-ref", "-d", ADR)
    return Gone(world, remote, a, b, seen, behind, days.pop())


def pushes_nothing(result: Result) -> bool:
    return not re.search(rf"git (push|update-ref)[^\n]*{ADR}", result.out + result.err)


def test_a_y_in_the_clone_that_saw_the_most_puts_the_ledger_back(world):
    # refs: AC-draft-ac9003-1
    case = gone(world)
    said = at_a_console(world, case.a, "setup", "converge", typed="y\n")
    assert said.code == 0 and said.err.count("[y/N]") == 1 and case.question() in said.err, said.out + said.err
    assert f"put back ledger adr at {case.seen[:12]}" in said.out + said.err and pushes_nothing(said), said.out + said.err
    assert case.head() == case.seen
    assert ok(world.tessr(case.b, "mint", "adr", "x", "--json"), "mint in B").json()["id"] == "DOC-8"


@pytest.mark.parametrize("typed", ["n\n", "yes\n", "\n", "", None], ids=["n", "yes", "empty", "end", "no-terminal"])
def test_any_other_answer_puts_nothing_back(world, typed):
    # refs: AC-draft-ac9003-1
    case = gone(world)
    said = (world.tessr(case.a, "setup", "converge") if typed is None else
            at_a_console(world, case.a, "setup", "converge", typed=typed))
    assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err, said.out + said.err
    assert (case.question() in said.err) == (typed is not None) and pushes_nothing(said), said.err
    assert case.head() is None


@pytest.mark.parametrize("argv", [("setup", "converge", "--new-ledger", "adr"), ("init",), ("mint", "adr", "x")],
                         ids=lambda argv: argv[-1])
def test_no_other_command_puts_it_back_or_starts_another(world, argv):
    # refs: AC-draft-ac9003-1, AC-11
    case = gone(world)
    said = at_a_console(world, case.a, *argv, typed="n\n" if "converge" in argv else "y\n")
    assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err and pushes_nothing(said), said.out + said.err
    assert "converge" in argv or "[y/N]" not in said.err, said.err
    assert case.head() is None


def test_each_clones_plan_names_the_last_number_it_saw_and_writes_nothing(world):
    # refs: AC-draft-ac9003-1
    case = gone(world)
    for clone, last, head in ((case.a, 7, case.seen), (case.b, 5, case.behind)):
        marks = (clone / ".git/tessera/high-water.json").read_bytes()
        said = ok(world.tessr(clone, "setup", "converge", "--plan"), "the plan")
        text = said.out + said.err
        assert f"would ask: {case.question(last)}" in text, text
        assert f"would put back ledger adr at {head[:12]}" in text and pushes_nothing(said), text
        assert (clone / ".git/tessera/high-water.json").read_bytes() == marks
        assert world.git(clone, "status", "--porcelain", "--untracked-files=all") == "" and case.head() is None


def test_a_head_that_gits_own_fetch_brought_is_the_one_put_back(world):
    # refs: AC-draft-ac9003-1
    case = gone(world)
    ok(world.tessr(case.b, "setup", "hooks"), "the values of AC-320")
    world.git(case.remote, "update-ref", ADR, case.seen)
    world.git(case.b, "fetch", "-q", "origin")
    world.git(case.remote, "update-ref", "-d", ADR)
    said = at_a_console(world, case.b, "setup", "converge", typed="y\n")
    assert said.code == 0 and case.question(7) in said.err, said.out + said.err
    assert case.head() == case.seen


@pytest.mark.parametrize("argv", [("system", "fetch"), ("setup", "converge")], ids=" ".join)
def test_a_refused_fetch_leaves_the_mark_at_the_head_that_gits_own_fetch_brought(world, argv):
    # refs: AC-draft-ac9003-1
    """The refused fetch prunes the view, so the mark alone still holds S: the question then names DOC-7."""
    case = gone(world)
    ok(world.tessr(case.b, "setup", "hooks"), "the values of AC-320")
    world.git(case.remote, "update-ref", ADR, case.seen)
    world.git(case.b, "fetch", "-q", "origin")
    world.git(case.remote, "update-ref", "-d", ADR)
    marks = case.b / ".git/tessera/high-water.json"
    assert json.loads(marks.read_text("utf-8"))["adr"] == {"ledger": case.behind, "counter": 5}, "git moves no mark"
    said = world.tessr(case.b, *argv)
    assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err and pushes_nothing(said), said.out + said.err
    assert json.loads(marks.read_text("utf-8"))["adr"] == {"ledger": case.seen, "counter": 7}
    said = at_a_console(world, case.b, "setup", "converge", typed="y\n")
    assert said.code == 0 and case.question(7) in said.err and case.head() == case.seen, said.out + said.err


def test_a_ledger_that_arrives_while_the_question_waits_is_kept(world):
    # refs: AC-draft-ac9003-1
    """B, behind, is asked; A's later head arrives before the `y`: B's older one is not pushed over it."""
    case = gone(world)
    said = meanwhile(world, case.b, "setup", "converge", typed="y\n",
                     act=lambda: world.git(case.remote, "update-ref", ADR, case.seen))
    assert case.head() == case.seen, said.out + said.err
    assert f"put back ledger adr at {case.behind[:12]}" not in said.out + said.err, said.out + said.err


def reset(world, clone: Path, *argv: str) -> Result:
    planned = ok(world.tessr(clone, "ledger", "reset", "adr", *argv, "--plan"), "the reset's plan")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)
    return world.tessr(clone, "ledger", "reset", "adr", *argv, "--confirm", "adr", "--digest", digest[1] if digest else "0" * 16)


def test_with_the_best_clone_gone_a_reset_above_every_number_starts_there(world):
    # refs: AC-draft-ac9003-1
    case = gone(world)
    ok(reset(world, case.b, "--floor", "40"), "the reset")
    assert ok(world.tessr(case.b, "mint", "adr", "x", "--json"), "mint").json()["id"] == "DOC-41"
    back = world.tessr(case.a, "mint", "adr", "y")
    assert back.code == 1 and "error[E-ALLOC-REGRESSION]" in back.err, back.out + back.err
    assert back.err.rstrip().endswith("next: tessr ledger reset adr --plan"), back.err


def test_a_reset_with_no_floor_from_a_clone_that_was_behind_gives_nothing_again(world):
    # refs: AC-draft-ac9003-1
    case = gone(world)
    planned = ok(world.tessr(case.b, "ledger", "reset", "adr", "--plan"), "the plan")
    assert "nothing to reset: applying this plan is refused" in planned.out and pushes_nothing(planned), planned.out
    refused = reset(world, case.b)
    assert refused.code == 1 and "error[E-RESET-CONFIRM]" in refused.err, refused.out + refused.err
    assert case.head() is None
    assert world.tessr(case.b, "mint", "adr", "x").code == 1
