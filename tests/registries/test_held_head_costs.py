"""What it costs to look for the Ledger heads that git holds (ADR-2.2, *A Ledger head that git holds is on record too*): only a
command that gives a number looks, the search of the clone's objects is made once, and git's log of the view is read
once by each grant. Every git a command and its engine start is recorded (`support.recording_git`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.held import DIGEST, VIEW, Held, three
from support.installed import installed, ok
from support.recording_git import recorded, recording, subcommand_at
from support.stale import cloned
from support.world import local_repo_with

class Counted:
    """The git processes a command starts, its engine's included, sorted by what they read."""

    def __init__(self, world):
        self.world, (env, self.log) = world, recording(world)
        world.env["PATH"] = env["PATH"]

    def __call__(self, repo: Path, *argv: str) -> tuple[int, int]:
        """How many of the processes of `tessr <argv>` list the clone's objects, and how many read a log of a view."""
        ok(self.world, repo, "system", "engine", "stop")
        before = len(recorded(self.log))
        ok(self.world, repo, *argv)
        ok(self.world, repo, "system", "engine", "stop")
        ran = [call[subcommand_at(call):] for call in recorded(self.log)[before:] if subcommand_at(call) is not None]
        assert ran, f"no git recorded for {argv}"
        return sum(map(lists_objects, ran)), sum(map(reads_log, ran))


def lists_objects(call: list[str]) -> bool:
    """Every way git has of naming the objects no ref reaches: a batch of all objects, a check of the clone, the packs."""
    return "--batch-all-objects" in call or call[0] in ("fsck", "show-index", "verify-pack") or "--unreachable" in call


def reads_log(call: list[str]) -> bool:
    return call[0] == "reflog" or call[0] in ("log", "rev-list", "show") and bool({"-g", "--walk-reflogs"} & set(call))


def test_the_two_judges_of_a_process_tell_the_ways_git_has():
    assert lists_objects(["cat-file", "--batch-check", "--batch-all-objects"]) and lists_objects(["fsck", "--unreachable"])
    assert not lists_objects(["cat-file", "--batch"]) and not lists_objects(["rev-list", "--objects", "HEAD"])
    assert reads_log(["log", "-g", "--format=%H", VIEW]) and not reads_log(["log", "--format=%H", VIEW])


def two(world) -> Held:
    """The remote, A and B with a second Registry, `notes`, and a head of `adr` that git alone brought to B and lost."""
    held = three(world, granted=False, notes=True)
    held.lost()
    return held


def test_no_command_that_gives_no_number_looks(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = two(world)
    count = Counted(world)
    for argv in (("check",), ("status",), ("system", "fetch"), ("sync", "--plan"), ("sync",), ("setup", "converge"),
                 ("retire", "DEC-1", "--now", "--force")):
        assert count(held.b, *argv) == (0, 0), argv
    digest = ok(world, held.b, "ledger", "restore", "DEC-1", "--plan", "--json").json()["digest"]
    assert count(held.b, "ledger", "restore", "DEC-1", "--now", "--confirm", "adr", "--digest", digest) == (0, 0)


def test_the_first_grant_lists_the_objects_once_and_each_later_one_reads_the_log_once(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = two(world)
    count, config = Counted(world), (held.b / ".git/config").read_bytes()
    assert count(held.b, "mint", "adr", "First")[0] == 1
    for title in ("Second", "Third"):
        assert count(held.b, "mint", "adr", title) == (0, 1), title
    assert (held.b / ".git/config").read_bytes() == config, "no setting of the user's git changes"
    assert world.git(held.b, "rev-parse", VIEW) == held.head(), "the view is where the remote is"


def test_on_a_ledger_with_no_grant_the_second_mint_lists_them_too(world):
    # refs: AC-draft-592518-1, ADR-2.2
    a, remote = installed(world, "a")
    b = cloned(world, remote, "b")
    ok(world, b, "setup", "hooks")
    count = Counted(world)
    listed = [count(b, "mint", "adr", title)[0] for title in ("One", "Two", "Three", "Four")]
    assert listed == [1, 1, 0, 0]


@pytest.mark.parametrize("why", ["a line under another remote", "Local mode"])
def test_where_no_view_can_be_trusted_nothing_is_looked_for(world, why):
    # refs: AC-draft-592518-1, ADR-2.2
    if why == "Local mode":
        repo = local_repo_with(world, {})
        ok(world, repo, "mint", "dec", "One")
        first = world.git(repo, "rev-parse", "refs/tessera/alloc/dec")
        ok(world, repo, "mint", "dec", "Two")
        world.git(repo, "update-ref", "refs/tessera/alloc/dec", first)
        ok(world, repo, "system", "engine", "stop")
        (repo / ".git/tessera/high-water.json").unlink()
        (repo / "docs/dec/DEC-2.md").unlink()
        minted = ("mint", "dec", "Again", "--json")
        count = Counted(world)
        assert count(repo, *minted) == (0, 0)
        return
    held = two(world)
    world.git(held.b, "config", "--add", "remote.fork.fetch", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    count = Counted(world)
    assert count(held.b, "mint", "adr", "Again") == (0, 0)
    assert (held.b / "docs/adr/DEC-4.md").exists()


@pytest.mark.parametrize("keys", [("adr",), ("adr", "notes")], ids=["one Ledger", "two"])
def test_a_validation_reads_the_log_once_for_each_ledger_and_lists_no_object(world, keys):
    # refs: AC-draft-592518-1, ADR-2.2
    """Its plan too, once each Ledger was searched. The one process more that a validation starts for each Ledger is held by
    `test_ledger_costs`, in its total."""
    held = three(world, granted=False, notes=True)
    for key in keys:
        for title in ("Warm", "Warmer"):
            ok(world, held.b, "mint", key, f"{title} {key}")
    world.git(held.b, "add", "-A")
    world.git(held.b, "commit", "-q", "--no-verify", "-m", "The warm ones")
    world.git(held.b, "switch", "-qc", "work")
    ok(world, held.b, "draft", "start")
    for key in keys:
        ok(world, held.b, "mint", key, f"Drafted {key}")
    world.git(held.b, "add", "-A")
    world.git(held.b, "commit", "-q", "--no-verify", "-m", "Drafts")
    count = Counted(world)
    assert count(held.b, "draft", "stop", "--plan") == (0, len(keys))
    digest = DIGEST.search(ok(world, held.b, "draft", "stop", "--plan").out)[1]
    assert count(held.b, "draft", "stop", "--digest", digest) == (0, len(keys))
