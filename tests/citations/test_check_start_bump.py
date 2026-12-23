"""A schema bump never moves the horizon (ADR-8.2, ADR-6.2, AC-352): a start declared beside it is refused before any
Citation is judged, since the reads it would bound are those the bump is judged through, and a section rewritten behind
that start would pass in silence. A tree that keeps the start it has, its own or the one it was forked with, moves none.

The Default branch is `support.upgrade.repository` at the released schema, `## 1. Errors`, which `README.md` cites,
rewritten by one commit, then one more commit."""

from __future__ import annotations

import pytest

from support.upgrade import (CITED_AT, CONFIG, MODES, RELEASED, SPEC, TOOL, Repository, at_schema, clean, located,
                             printed, repository, rewritten)

BOTH = pytest.mark.parametrize("mode", MODES)
FROM_RELEASED = pytest.mark.parametrize("schema", RELEASED)
START_AT = f"{CONFIG}#horizon.start"
BUMP_FIRST = {
    ("remote", "main"): "commit the schema bump alone and push it to origin main, then commit the move of the horizon and "
                        "push it",
    ("local", "main"): "commit the schema bump alone, then the move of the horizon",
    ("remote", "bump"): "land the schema bump alone on main (merge or pull request), then the move of the horizon",
    ("local", "bump"): "land the schema bump alone on main (merge or cherry-pick), then the move of the horizon",
}
"""The `next:` where the user stands (AC-343)."""


def start(commit: str) -> str:
    return f'\n[horizon]\nstart = "{commit}"\n'


def rewriting(world, mode: str, schema: int) -> tuple[Repository, dict[str, str]]:
    """The repository, and its two last commits by name: the one that rewrites the cited section, and the tip."""
    repo = repository(world, mode, schema)
    at = {"rewriting": repo.commit({SPEC: rewritten()}, "## 1. Errors rewritten"),
          "tip": repo.commit({"src/z.py": "z = 1\n"}, "one more commit")}
    return repo, at


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("where", ["rewriting", "tip"])
@pytest.mark.parametrize("branch", ["main", "bump"])
def test_a_bump_that_declares_a_start_is_refused_there_and_hides_no_rewritten_section(
        world, mode, schema, where, branch):
    # refs: AC-draft-3b2d9d-1, AC-352
    repo, at = rewriting(world, mode, schema)
    if branch != "main":
        repo.git("switch", "-q", "-c", branch)
    good = at_schema(repo.read(CONFIG), TOOL)
    repo.stage({CONFIG: good + start(at[where])})
    for argv in ((), ("--tree", "staged"), ("--tree", "staged", "--changed")):
        found = repo.check(*argv)
        assert located(found) == [("E-CHECK-START", START_AT)], (argv, found)
        assert found["errors"][0]["next"] == BUMP_FIRST[mode, branch], found
    hooked = repo.hooked()
    assert hooked.returncode != 0 and [said[:2] for said in printed(hooked)] == [("E-CHECK-START", START_AT)], hooked.stderr
    # Without the start, the same bump shows what the start hid.
    repo.stage({CONFIG: good})
    assert located(repo.check("--tree", "staged")) == [("E-CITE-IDENTITY", CITED_AT)]


def started(world, mode: str, schema: int, begins: str) -> tuple[Repository, dict[str, str]]:
    """The Default branch declaring its start at `begins`, by a build of `schema`, in a commit of its own."""
    repo, at = rewriting(world, mode, schema)
    repo.commit({CONFIG: repo.read(CONFIG) + start(at[begins])}, "the horizon")
    return repo, at


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("change", ["removed", "moved-back"])
def test_a_bump_that_drops_the_start_or_moves_it_back_is_refused_as_any_tree_and_fix_puts_it_back(
        world, mode, schema, change):
    # refs: AC-draft-3b2d9d-1, AC-352
    repo, at = started(world, mode, schema, "tip")
    text = at_schema(repo.read(CONFIG), TOOL)
    back = "" if change == "removed" else start(at["rewriting"])
    repo.stage({CONFIG: text.replace(start(at["tip"]), back)})
    found = repo.check("--tree", "staged")
    assert located(found) == [("E-CHECK-START", START_AT)], found
    assert found["errors"][0]["next"] == "tessr fix", found
    done = repo.tessr("fix")
    assert done.code == 0, done.out + done.err
    repo.git("add", "-A")
    clean(repo.check("--tree", "staged"), "the start put back")
    repo.passes_hook()


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("forked", ["after", "at-an-older-start"])
def test_control_a_bump_that_moves_no_start_is_judged_with_the_default_branch_s(world, mode, schema, forked):
    # refs: AC-draft-3b2d9d-1, AC-352
    """The start the Default branch declares, kept; or the older one that the branch's merge base declares, the Default
    branch's moved since. The Citation, introduced at that start, holds in each."""
    repo, at = rewriting(world, mode, schema)
    plain = repo.read(CONFIG)
    if forked == "at-an-older-start":
        repo.commit({CONFIG: plain + start(at["rewriting"])}, "the horizon")
    repo.git("branch", "bump")
    repo.commit({CONFIG: plain + start(at["tip"])}, "the horizon, moved")
    if forked == "after":
        repo.git("branch", "-f", "bump")
    repo.git("switch", "-q", "bump")
    repo.stage_bump()
    clean(repo.check("--tree", "staged"), "the bump staged")
    repo.passes_hook()


@BOTH
@FROM_RELEASED
def test_control_a_branch_forked_before_any_start_removes_none(world, mode, schema):
    # refs: AC-draft-3b2d9d-1, AC-352
    """It holds no start because its merge base holds none: no move, whatever its Citations are judged through."""
    repo, at = rewriting(world, mode, schema)
    repo.git("branch", "bump")
    repo.commit({CONFIG: repo.read(CONFIG) + start(at["tip"])}, "the horizon")
    repo.git("switch", "-q", "bump")
    repo.stage_bump()
    found = repo.check("--tree", "staged")
    assert "C4" in found["arms_run"] and "E-CHECK-START" not in [code for code, _ in located(found)], found
