"""Where git pruned the commit of the mark, a deleted Ledger is put back by nobody and nobody is asked (ADR-2.2, *A Ledger is
put back on the same word*): the view stood on another history, and the refusal names the reset that starts above."""
from __future__ import annotations

import json

import pytest

from registries.test_ledger_landed import ADR, intact, mint
from support.question import at_a_console
from support.view import ok


@pytest.mark.parametrize("plan", [False, True], ids=["run", "plan"])
def test_a_mark_whose_commit_git_pruned_puts_nothing_back_and_asks_nothing(world, plan):
    # refs: AC-draft-ac9003-1
    remote, a = intact(world)
    before = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five") == ["DOC-5"]
    world.git(remote, "update-ref", ADR, before)
    other = world.clone(remote, "other")
    assert mint(world, other, "Another five", "Six") == ["DOC-5", "DOC-6"]
    refused = world.tessr(a, "system", "fetch")
    assert "E-ALLOC-REGRESSION" in refused.err, "the premise: the view stands on another history"
    world.tessr(a, "system", "engine", "stop")
    mark = json.loads((a / ".git/tessera/high-water.json").read_text("utf-8"))["adr"]["ledger"]
    world.git(a, "gc", "-q", "--prune=now")
    assert world.git(a, "cat-file", "-t", mark, check=False) == "", "the premise: git pruned the mark's commit"
    world.git(remote, "update-ref", "-d", ADR)
    for _ in range(2):
        said = at_a_console(world, a, "setup", "converge", *(["--plan"] if plan else []), typed="y\n")
        text = said.err + said.out
        assert said.code == 1 and "E-ALLOC-REGRESSION" in text and "[y/N]" not in text, text
        assert "tessr ledger reset adr --floor " in text, text
        assert ADR not in world.remote_refs(remote)
    argv = ["ledger", "reset", "adr", "--floor", "9"]
    first = world.tessr(a, *argv, "--plan")
    if first.code:  # the history of the mark is lost: this refusal names the option that says so
        assert "E-RESET-HISTORY" in first.err and "--unknown released" in first.err, first.err
        argv += ["--unknown", "released"]
    planned = ok(world.tessr(a, *argv, "--plan", "--json"), "the way out").json()
    ok(world.tessr(a, *argv, "--confirm", "adr", "--digest", planned["digest"]), "the reset")
    assert mint(world, a, "Ten") == ["DOC-10"]
