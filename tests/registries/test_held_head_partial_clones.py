"""A Ledger head that git alone brought to a clone, that the remote's Ledger lost since, and whose files the clone lacks
(ADR-2.2, *A Ledger head that git holds is on record too*): it refuses each act that gives a number, and is never passed
over. A clone that its configuration says to be partial is refused before, in `test_cli_partial_clone.py`."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.filtered import errors, refs_of, unread
from support.held import Held, drafting, four, three
from support.lacking import WAY_OUT, ended, loose
from support.world import deletable, write_lf

ACTS = {("draft", "stop", "--plan", "--json"): "work", ("mint", "adr", "Of B", "--json"): "main", ("adopt", "docs/adr/loose.md", "--json"): "main",
        ("ledger", "reset", "adr", "--plan", "--json"): "main"}
"""Each act that gives a number, or says which one it would give, and the branch where it does: a draft is on `work`."""
STATE_FIRST = r"(?:\w+ is not idempotent, so read the state before sending it again: tessr status && git status; then )"


def without_its_files(held: Held) -> set[str]:
    """B, on a branch that holds a draft, once its git has brought `S`, `DEC-4`, then the Ledger set back to `DEC-3`, and
    each tree and file that `S` alone names is gone: their ids."""
    world, repo = held.world, held.b
    its = {line.split()[0] for line in world.git(repo, "rev-list", "--objects", held.s, f"^{held.base}").splitlines()}
    lost = {oid for oid in its if world.git(repo, "cat-file", "-t", oid) != "commit"}
    ended(world, repo)
    files = loose(world, repo / ".git")
    for oid in lost:
        deletable(files[oid]).unlink()
    return lost


@pytest.mark.parametrize("log", [True, False], ids=["git's log names it", "the search alone finds it"])
def test_a_head_whose_files_the_clone_lacks_refuses_each_act(world, log):
    # refs: AC-636, AC-638, ADR-2.2, ADR-29.2.2
    """Its commit is here, and no mark says that the clone is partial. Git writes a log of its view of the Ledger where the
    user's settings say so."""
    held = three(world, granted=False)
    repo: Path = held.b
    drafting(held, held.a)
    world.git(held.a, "push", "-q", "--no-verify", "origin", "work")
    world.git(held.a, "switch", "-q", "main")
    if log:
        world.git(repo, "config", "core.logAllRefUpdates", "always")
    held.lost(four)
    assert log is (held.s in world.git(repo, "log", "-g", "--format=%H", held.view, check=False).split()), "the premise: its log"
    lost, before, wrong = without_its_files(held), refs_of(world, held.remote), []
    assert lost, "the premise: S names a file of its own"
    for argv, branch in ACTS.items():
        world.git(repo, "switch", "-q", branch)
        if argv[0] == "adopt":
            write_lf(repo / "docs/adr/loose.md", "# Loose\n")
        result = world.tessr(repo, *argv)
        line = unread(result)
        if line is None or not any(oid in errors(result)[0]["found"] for oid in lost):
            wrong.append(f"{argv[0]}: exit {result.code}: {result.out[:300]}")
        elif not re.fullmatch(f"{STATE_FIRST}{'' if argv[0] == 'mint' else '?'}{WAY_OUT.pattern}", line):
            wrong.append(f"{argv[0]}: next: {line}")
    assert wrong == [], "\n".join(wrong)
    assert refs_of(world, held.remote) == before, "a refused act wrote in a Ledger"
