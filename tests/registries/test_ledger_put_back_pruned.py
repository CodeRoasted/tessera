"""Where git pruned the commit of the mark, a deleted Ledger is put back by nobody and nobody is asked (ADR-2.2, *A Ledger is
put back on the same word*): the view stood on another history, and the refusal names the reset that starts above."""
from __future__ import annotations

import json
import re
import shlex

import pytest

from support.ledgerlanded import ADR, intact, mint
from support.question import at_a_console
from support.view import ok


@pytest.mark.parametrize("plan", [False, True], ids=["run", "plan"])
def test_a_mark_whose_commit_git_pruned_puts_nothing_back_and_asks_nothing(world, plan):
    # refs: AC-627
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
    world.git(a, "reflog", "expire", "--expire=all", "--expire-unreachable=all", "--all")
    world.git(a, "gc", "-q", "--prune=now")
    assert world.git(a, "cat-file", "-t", mark, check=False) == "", "the premise: git pruned the mark's commit"
    world.git(remote, "update-ref", "-d", ADR)
    for _ in range(2):
        said = at_a_console(world, a, "setup", "converge", *(["--plan"] if plan else []), typed="y\n")
        text = said.err + said.out
        assert said.code == 1 and "E-ALLOC-REGRESSION" in text and "[y/N]" not in text, text
        assert "tessr ledger reset adr --plan --floor <a number above the last one given>" in text, text
        assert ADR not in world.remote_refs(remote)
    assert led_out(world, a, text) and ADR in world.remote_refs(remote)
    assert mint(world, a, "Ten") == ["DOC-10"]


def led_out(world, repo, printed: str) -> bool:
    """The reset that `printed` names, and each `next:` printed after it, followed by an owner who knows that 9 is above
    every number given and that the history is lost, until a reset is written."""
    argv: list[str] = []
    said = printed
    for _ in range(6):
        line = [one for one in re.findall(r"^\s*next: (.+)$", said, re.M) if "ledger reset" in one or "--unknown" in one]
        assert line, said
        named = re.findall(r"tessr (ledger reset adr(?: --floor <[^>]+>| --floor \d+| --unknown released| --plan)*)", line[-1])
        assert named or argv, line
        argv = argv or shlex.split(re.sub(r"<[^>]+>", "9", named[-1]))
        if "--floor" not in argv:
            argv += ["--floor", "9"]
        if "--unknown released" in line[-1] and "--unknown" not in argv:
            argv += ["--unknown", "released"]
        argv = [one for one in argv if one != "--plan"]
        planned = world.tessr(repo, *argv, "--plan")
        said = planned.out + planned.err
        digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)
        if planned.code == 0 and digest and "nothing to reset" not in said:
            ok(world.tessr(repo, *argv, "--confirm", "adr", "--digest", digest[1]), "the reset")
            return True
    raise AssertionError(f"six lines followed, and no reset: {said}")
