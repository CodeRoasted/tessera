"""What git's log of a view names, once the store and the engine disagree about it, and in a clone of the `reftable`
format, whose log is no file (ADR-2.2, *A Ledger head that git holds is on record too*; ADR-29.2.5)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from support.held import VIEW, Held, claimed, given, mint, number, numbers, passed, three
from support.installed import ok
from support.recording_git import recorded, recording, subcommand_at
from support.stale import cloned
from support.world import write_lf
from tessr.foundation.gitio import Git

GIT = tuple(map(int, re.search(r"(\d+)\.(\d+)", subprocess.run(["git", "--version"], capture_output=True,
                                                               encoding="utf-8").stdout).groups()))
reftables = pytest.mark.skipif(GIT < (2, 45), reason="this git makes no clone of the reftable format")


def lose(held: Held, commit: str) -> None:
    """The file of `commit` alone goes from B's store, and git's log goes on naming it: so stands a clone that borrowed it from
    another whose git threw it away."""
    file = held.b / ".git/objects" / commit[:2] / commit[2:]
    file.chmod(0o644)
    file.unlink()
    assert held.world.git(held.b, "cat-file", "-t", commit, check=False) == "", "the premise: git holds the commit no more"
    assert commit in (held.b / f".git/logs/{VIEW}").read_text("utf-8"), "the premise: git's log still names it"


@pytest.mark.parametrize("known", [True, False], ids=["read before by the engine", "never read"])
def test_a_commit_thrown_away_since_the_engine_read_it_counts_for_nothing_and_hides_no_other(world, known):
    # refs: AC-636, ADR-2.2, ADR-29.2.5
    """Two heads are lost: `DEC-5` in one, `DEC-4` in the other. git loses the commit of the first."""
    held = three(world, granted=True)
    first = held.lost(claimed(5))
    held.a = cloned(world, held.remote, "c")
    second = held.lost(given("DEC-4"))
    if known:
        write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
        plan = ok(world, held.b, "adopt", "docs/adr/loose.md", "--plan", "--json").json()
        assert {one["head"] for one in plan["passed_over"]} == {first, second}, "the premise: the engine read both"
        (held.b / "docs/adr/loose.md").unlink()
    lose(held, first)
    answers = [ok(world, held.b, "mint", "adr", title, "--json").json() for title in ("One", "Two")]
    assert [(one["id"], one.get("passed_over", [])) for one in answers] == [
        ("DEC-5", [passed(second, "DEC-4")]), ("DEC-6", [])]


# -- a clone of the reftable format -----------------------------------------------------------------------------------

def reftable(held: Held, *options: str) -> Path:
    """A clone of the format, held as B, that gave `DEC-4`: from then on git's log of its view names each head."""
    held.b = cloned(held.world, held.remote, "reftable", "--ref-format=reftable", *options)
    assert (held.b / ".git/reftable").is_dir()
    ok(held.world, held.b, "setup", "hooks")
    held.fetched()
    assert number(mint(held, title="Of the reftable clone")) == "DEC-4"
    held.base = held.head()
    return held.b


@reftables
def test_a_head_that_the_log_of_a_reftable_clone_alone_tells_is_passed_over(world):
    # refs: AC-636, ADR-2.2, ADR-29.2.5
    """In a partial clone the search of the objects takes no head whose files the clone lacks: git's log tells it."""
    held = three(world, granted=False)
    world.git(held.remote, "config", "uploadpack.allowFilter", "true")
    reftable(held, "--filter=blob:none")
    s = held.lost(given("DEC-5"))
    answer = ok(world, held.b, "mint", "adr", "Of B", "--json").json()
    assert (answer["id"], answer.get("passed_over")) == ("DEC-6", [passed(s, "DEC-5")]), answer


@reftables
def test_a_grant_in_a_reftable_clone_searches_the_objects_once(world):
    # refs: AC-636, ADR-2.2
    held = three(world, granted=False)
    reftable(held)
    env, log = recording(world)
    world.env["PATH"] = env["PATH"]
    ok(world, held.b, "system", "engine", "stop")
    assert numbers(held, 2) == ["DEC-5", "DEC-6"]
    ok(world, held.b, "system", "engine", "stop")
    ran = [call[subcommand_at(call):] for call in recorded(log) if subcommand_at(call) is not None]
    assert any(call[0] == "update-ref" or call[0] == "push" for call in ran), "the premise: the engine's git is recorded"
    assert [call for call in ran if "--batch-all-objects" in call] == []


@reftables
def test_the_log_of_a_ref_reads_the_same_in_both_formats_the_oldest_entry_first(world):
    # refs: ADR-29.2.5
    """The last entry is the id that the ref last had: the line that writes a broken ref again names it."""
    def moved(name: str, *options: str) -> tuple[list[str], list[tuple[str | None, str]]]:
        repo = world.root / name
        world.git(world.root, "init", "-q", "-b", "main", *options, str(repo))
        tree = world.git(repo, "write-tree")
        commits: list[str] = []
        for at in range(3):
            commits.append(world.git(repo, "commit-tree", tree, *(("-p", commits[-1]) if commits else ()), "-m", f"The {at}th"))
            world.git(repo, "update-ref", "--create-reflog", "-m", f"move {at}", "refs/heads/kept", commits[-1])
        world.git(repo, "update-ref", "-m", "back", "refs/heads/kept", commits[0])
        return commits, Git(repo).reflog("refs/heads/kept")

    for name, *options in (("files", "--ref-format=files"), ("tables", "--ref-format=reftable")):
        (one, two, last), log = moved(name, *options)
        assert log == [(one, "move 0"), (two, "move 1"), (last, "move 2"), (one, "back")], name
