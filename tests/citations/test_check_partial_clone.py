"""`check` judges a whole clone alone: a partial one is refused before anything is read, and told to start again in a new
clone (RUL-62, ADR-29.2.5). A command that only reads answers there, or says what it could not read. Nothing is fetched."""

from __future__ import annotations

import json

from support.filtered import RESTART, Traced, checked, clone_of_git, lacking, refused, restart, team, unread
from support.installed import ok, run_line
from support.lacking import stored
from support.mcp import Mcp
from support.world import write_lf

UNSHALLOW = "git fetch --unshallow"


def is_restart(line: str | None) -> bool:
    return line is not None and RESTART.fullmatch(line) is not None


def test_a_partial_clone_is_refused_for_every_tree_at_each_door_and_nothing_is_fetched(world):
    # refs: AC-638, AC-114, RUL-62, ADR-29.2.5
    """The clone lacks an old picture alone, which no command reads. Asked from a linked worktree too."""
    remote, _ = team(world)
    repo, linked = clone_of_git(world, remote, "partial", "--filter=blob:limit=1k"), world.root / "linked"
    world.git(repo, "worktree", "add", "-q", "--detach", str(linked))
    world.clones.append(linked)
    lacked, traced = lacking(world, repo), Traced(world)
    assert lacked, "the premise: the clone lacks an object"
    found = {tree: is_restart(refused(checked(world, repo, tree, traced.env))) for tree in ("default", "worktree", "staged", "HEAD")}
    found["a linked worktree"] = is_restart(refused(checked(world, linked, env=traced.env)))
    found["the commit hook"] = restart(world.tessr(repo, "system", "pre-commit", env=traced.env))
    door = Mcp(world, repo, env=traced.env)
    answer = json.loads(door.tool("check", {})["content"][0]["text"])
    found["the MCP door"] = [is_restart(one["next"]) for one in answer["errors"] if one["code"] == "E-CHECK-SHALLOW"] == [True]
    door.close()
    assert found == dict.fromkeys(found, True)
    assert answer["arms_run"] == [], "an arm was judged"
    assert (traced.fetches(), lacking(world, repo)) == ([], lacked), "a git fetched"


def test_each_mark_of_a_partial_clone_is_enough_alone_and_one_that_says_no_is_none(world):
    # refs: AC-638, ADR-29.2.5
    """The three settings by which git itself asks a remote for what a clone lacks, each alone in a whole clone; the first
    two of a second remote."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "whole")
    world.git(repo, "remote", "add", "hub", remote.as_uri())
    told = {}
    for key, value in (("remote.hub.promisor", "true"), ("remote.hub.partialclonefilter", "blob:none"),
                       ("extensions.partialClone", "origin"), ("remote.hub.promisor", "false")):
        world.git(repo, "config", key, value)
        told[key, value] = refused(checked(world, repo))
        world.git(repo, "config", "--unset", key)
    assert [is_restart(line) for line in told.values()] == [True, True, True, False], told


def test_a_shallow_clone_is_told_to_fetch_its_history_before_it_is_told_that_it_is_partial(world):
    # refs: AC-638, ADR-29.2.5
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:none", "--depth=1")
    first = refused(checked(world, repo))
    assert first is not None and first.startswith(f"{UNSHALLOW};"), first
    done = run_line(world, repo, UNSHALLOW)
    assert done.returncode == 0, done.stderr
    assert is_restart(second := refused(checked(world, repo))), second


def test_a_command_that_reads_gives_the_whole_clone_s_answer_or_says_what_it_could_not_read(world):
    # refs: AC-638, ADR-29.2.5
    """Of the commit that the clone checked out, whose files it holds, and of the one before, which it lacks a file of. The
    clone is as a CI checkout leaves it, and git fetched no Ledger: Tessera's own fetch brings each with its files. Git by
    itself can fetch inside `status`, which is asked last."""
    remote, _ = team(world)
    repo, whole = clone_of_git(world, remote, "partial", "--filter=blob:none", ledgers=False), clone_of_git(world, remote, "whole")
    for command in ("fetch", "identity"):
        ok(world, repo, "system", command)
    store, answered, lacked = stored(repo), [], []
    for argv in (("resolve", "DEC-1", "--tree", "HEAD"), ("find", "adr", "rule", "--tree", "HEAD"), ("brief", "DEC-1", "--tree", "HEAD~1"),
                 ("find", "adr", "rule", "--tree", "HEAD~1"), ("status",)):
        found, wanted = (world.tessr(place, *argv, "--json") for place in (repo, whole))
        assert wanted.code == 0, wanted.out + wanted.err
        if (line := unread(found)) is not None:
            assert is_restart(line), (argv, line)
            lacked.append(argv)
        else:
            assert (found.code, found.out) == (wanted.code, wanted.out), argv
            answered.append(argv)
        assert argv[0] == "status" or stored(repo) == store, f"{argv} fetched an object"
    assert answered and lacked, f"answered: {answered}; E-GIT: {lacked}"


def test_a_read_that_brings_the_ledgers_brings_their_files_too(world):
    # refs: AC-638, ADR-29.2.5
    """Git fetched no Ledger, so the first read fetches them by itself. What it brought is then read by `tessr system fetch`,
    which answers as where it came first."""
    remote, _ = team(world)
    repo, whole = clone_of_git(world, remote, "partial", "--filter=blob:none", ledgers=False), clone_of_git(world, remote, "whole")
    read, wanted = (world.tessr(place, "resolve", "DEC-1", "--json") for place in (repo, whole))
    fetched = world.tessr(repo, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    assert (read.code, read.json().get("path")) == (0, wanted.json()["path"]), read.out


def test_what_git_complains_of_beside_a_lacking_object_does_not_make_the_clone_a_damaged_one(world):
    # refs: AC-638, ADR-29.2.5
    """A stale alternate, of which git says `error:`. What lacks is not damaged, and the way out stays a new clone with no filter."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:none")
    assert is_restart(unread(world.tessr(repo, "status", "--json"))), "the premise: `status` needs an object that the clone lacks"
    write_lf(repo / ".git/objects/info/alternates", "/gone/objects\n")
    assert is_restart(told := unread(world.tessr(repo, "status", "--json"))), told


def test_the_explanation_of_the_code_says_a_partial_clone_too(world):
    # refs: UGD-20.2
    told = ok(world, world.repo("any"), "explain", "E-CHECK-SHALLOW").out
    assert "partial clone" in told and "shallow" in told, told
