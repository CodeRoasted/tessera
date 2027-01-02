"""A Ledger head that git alone brought to a partial clone, and that the remote's Ledger lost since: its commit is here, its
files may not be (ADR-2.2, *A Ledger head that git holds is on record too*). The clone gives no number before it is whole;
then a head whose files still lack refuses each act, and is never passed over."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.filtered import IN_CI, clone_of_git, completed, completing, refs_of, refused, unread
from support.held import Held, drafting, four, mint, number, passed, three
from support.installed import ok
from support.world import Result, write_lf

filters = pytest.mark.parametrize("kept", ["blob:none", "tree:0"])
logged = pytest.mark.parametrize("log", [True, False], ids=["git's log names it", "the search alone finds it"])
ACTS = {("draft", "stop", "--plan", "--json"): "work", ("mint", "adr", "Of B", "--json"): "main", ("adopt", "docs/adr/loose.md", "--json"): "main",
        ("adopt", "docs/adr/loose.md", "--plan", "--json"): "main", ("ledger", "reset", "adr", "--plan", "--json"): "main"}
"""Each act that gives a number, or says which one it would give, and the branch where it does: a draft is on `work`."""


def partial(held: Held, kept: str, log: bool) -> Path:
    """B, a partial clone on a branch that holds a draft, whose git has just brought `S`, `DEC-4`, and then the Ledger set
    back to `DEC-3`. Git writes a log of its view of the Ledger where the user's settings say so."""
    world = held.world
    drafting(held, held.a)
    world.git(held.a, "push", "-q", "--no-verify", "origin", "work")
    world.git(held.a, "switch", "-q", "main")
    for name in ("allowFilter", "allowAnySHA1InWant"):
        world.git(held.remote, "config", f"uploadpack.{name}", "true")
    held.b = clone_of_git(world, held.remote, "partial", f"--filter={kept}")
    if log:
        world.git(held.b, "config", "core.logAllRefUpdates", "always")
    world.git(held.b, "switch", "-q", "work")
    held.lost(four)
    named = held.s in world.git(held.b, "log", "-g", "--format=%H", held.view, check=False).split()
    assert named is log, "the premise: whether git's log of the view names S"
    return held.b


def asked(held: Held) -> dict[tuple[str, ...], Result]:
    """What each act answers; none of them may give a number."""
    before = refs_of(held.world, held.remote)
    found = {}
    for argv, branch in ACTS.items():
        held.world.git(held.b, "switch", "-q", branch)
        if argv[0] == "adopt":
            write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
        found[argv] = held.world.tessr(held.b, *argv)
    assert refs_of(held.world, held.remote) == before, "a refused act wrote in a Ledger"
    return found


@filters
@logged
def test_no_number_is_given_before_the_clone_is_whole_and_then_the_lost_one_is_passed_over(world, kept, log):
    # refs: AC-636, AC-638, ADR-2.2
    """The remote still has `S`, under a tag."""
    held = three(world, granted=False)
    repo = partial(held, kept, log)
    world.git(held.remote, "update-ref", "refs/tags/kept", held.s)
    line = completing() + IN_CI
    found = asked(held)
    assert {argv: refused(result) for argv, result in found.items()} == dict.fromkeys(ACTS, line), found
    completed(world, repo, line)
    world.git(repo, "switch", "-q", "main")
    answer = ok(world, repo, "mint", "adr", "Of B", "--json").json()
    assert (answer["id"], answer.get("passed_over")) == ("DEC-5", [passed(held.s, "DEC-4")]), answer


@filters
@logged
def test_a_head_whose_files_no_fetch_brings_any_more_refuses_each_act(world, kept, log):
    # refs: AC-636, AC-638, ADR-2.2
    """No ref of the remote reaches `S` any more, so its files never come: never passed over. In a clone that holds nothing
    of it, the next number is given."""
    held = three(world, granted=False)
    repo = partial(held, kept, log)
    world.git(held.remote, "gc", "-q", "--prune=now")
    completed(world, repo, completing())
    assert world.git(repo, "cat-file", "-t", held.s) == "commit", "the premise: git still holds the commit of S"
    for argv, result in asked(held).items():
        assert unread(result) is not None, (argv, result)
    new = clone_of_git(world, held.remote, "new")
    assert number(mint(held, new)) == "DEC-4"
