"""A reset in a clone that records another default branch than its remote's (ADR-13.2): a team renamed `main` to `trunk` and
kept both, and `old` never fetched `trunk`. A reset judges by the default branch, so on the word of a stale one it releases a
number whose document `trunk` holds. Every remote is a local bare repository."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from support.installed import CONFIGURATION, configured, decision, edit, installed, land, ok, run_line
from support.recording_git import recorded, recording
from support.recovery import diff_state, git_state
from support.world import World, write_lf

ALLOC = "refs/tessera/alloc/adr"
RECORD = "refs/remotes/origin/HEAD"
SET_HEAD = "git fetch origin && git remote set-head origin --auto"
JOBS = """
[registries.job]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.job.storage]
kind = "directory"
path = "docs/job"
"""
LOOSE = "docs/adr/loose.md"
RESET = ("ledger", "reset", "adr")


@dataclass
class Team:
    """The bare remote, the clone that did the work, and `old`, which records `main` and has pulled it since."""
    remote: Path
    author: Path
    old: Path


def unnumbered(repo: Path) -> None:
    write_lf(repo / LOOSE, "# Loose\n\nA document whose name states no number.\n")


def team(world: World, *, head: str = "trunk", single: bool = False) -> Team:
    """`DEC-1` landed, and `DEC-2`, a file whose name states no number, so that there is a number to release; `old` cloned, then
    `trunk` pushed from `main`, and the remote's `HEAD` set to `head`."""
    author, remote = installed(world)
    configured(author, JOBS)
    land(world, author)
    ok(world, author, "init")
    decision(world, author, "One")
    unnumbered(author)
    land(world, author, "The first decision")
    ok(world, author, "adopt", LOOSE)
    old = world.root / "old"
    world.git(world.root, "clone", "-q", *(["--single-branch"] if single else []), remote.as_uri(), str(old))
    world.clones.append(old)
    world.git(author, "branch", "trunk")
    world.git(author, "push", "-q", "origin", "trunk")
    land(world, author, "main is no longer worked on")
    world.git(remote, "symbolic-ref", "HEAD", f"refs/heads/{head}")
    world.git(old, "pull", "-q", "origin", "main")
    assert world.git(old, "symbolic-ref", RECORD) == "refs/remotes/origin/main"
    return Team(remote, author, old)


def state(world: World, repo: Path, remote: Path) -> dict:
    """What a refusal must leave byte-unchanged: the working tree, the index, the clone's refs and the remote's."""
    return {part: held for part, held in git_state(world, repo, remote).items() if part != "runtime"}


def refused(world: World, fixture: Team, *argv: str, code: int = 1) -> dict:
    """The error of `tessr <argv> --json` in `old`, which must refuse with exit `code` and change nothing."""
    before = state(world, fixture.old, fixture.remote)
    result = world.tessr(fixture.old, *argv, "--json")
    changed = diff_state(before, state(world, fixture.old, fixture.remote))
    assert not changed, f"tessr {' '.join(argv)} exited {result.code} and changed {changed}\n{result.out}{result.err}"
    assert result.code == code, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
    error = result.error()
    return error[0] if isinstance(error, list) else error


def confirming(plan: dict) -> tuple[str, ...]:
    return (*RESET, "--confirm", "adr", "--digest", plan["digest"])


def renamed(error: dict, following: str = SET_HEAD) -> None:
    assert (error["code"], error["location"]) == ("E-CONFIG-SOURCE", RECORD), error
    assert "trunk" in error["found"] and "main" in error["expected"], error
    assert error["next"] == following, error


def test_the_plan_is_refused_where_the_remotes_default_branch_was_renamed(world):
    # refs: AC-622, ADR-13.2
    fixture = team(world)
    error = refused(world, fixture, *RESET, "--plan")
    renamed(error)
    ran = run_line(world, fixture.old, error["next"])
    assert ran.returncode == 0, ran.stdout + ran.stderr
    ok(world, fixture.old, *RESET, "--plan")


def test_a_single_branch_clone_is_given_the_line_that_brings_every_branch(world):
    # refs: AC-622, ADR-13.2
    fixture = team(world, single=True)
    error = refused(world, fixture, *RESET, "--plan")
    renamed(error, f"git remote set-branches --add origin '*' && {SET_HEAD}")
    ran = run_line(world, fixture.old, error["next"])
    assert ran.returncode == 0, ran.stdout + ran.stderr
    ok(world, fixture.old, *RESET, "--plan")


def test_the_apply_is_refused_where_the_remotes_head_changed_after_the_plan(world):
    # refs: AC-622, ADR-13.2
    fixture = team(world, head="main")
    plan = ok(world, fixture.old, *RESET, "--plan", "--json").json()
    world.git(fixture.remote, "symbolic-ref", "HEAD", "refs/heads/trunk")
    renamed(refused(world, fixture, *confirming(plan)))


def test_a_head_that_names_a_branch_the_remote_does_not_hold_is_refused(world):
    # refs: AC-622, ADR-13.2
    fixture = team(world, head="none")
    error = refused(world, fixture, *RESET, "--plan")
    assert (error["code"], error["location"]) == ("E-CONFIG-SOURCE", RECORD), error
    assert "no branch it holds" in error["message"] and "main" in error["expected"], error


def test_a_remote_that_does_not_answer_is_refused_with_the_plan_again(world):
    # refs: AC-622, ADR-13.2
    fixture = team(world, head="main")
    plan = ok(world, fixture.old, *RESET, "--plan", "--json").json()
    world.git(fixture.old, "remote", "set-url", "origin", str(world.root / "missing.git"))
    for argv in ((*RESET, "--plan"), confirming(plan)):
        error = refused(world, fixture, *argv, code=2)
        assert error["code"] == "E-ALLOC-REMOTE", error
        assert f"tessr {' '.join(RESET)} --plan" in error["next"], error
        assert "--provisional" not in error["next"], error


# -- the controls: what a reset still does ------------------------------------------------------------------------

def test_once_the_clone_records_the_new_default_branch_a_reset_judges_by_it(world):
    # refs: AC-622, ADR-13.2
    fixture = team(world)
    assert run_line(world, fixture.old, SET_HEAD).returncode == 0
    ok(world, fixture.old, *RESET, "--plan")


def test_a_reset_answers_as_before_where_the_clone_and_the_remote_name_one_branch(world):
    # refs: AC-622, AC-103
    fixture = team(world, head="main")
    old, head = fixture.old, world.remote_refs(fixture.remote)[ALLOC]
    plan = ok(world, old, *RESET, "--plan", "--json").json()
    ok(world, old, *confirming(plan))
    after = world.remote_refs(fixture.remote)
    assert after["refs/tessera/reset/adr/1"] == after[ALLOC] != head, after


def test_in_local_mode_a_reset_works_beside_a_remote_that_does_not_answer(world):
    # refs: AC-622, ADR-13.2
    repo = world.repo("alone")
    write_lf(repo / "README.md", "# The project\n")
    world.commit_all(repo)
    ok(world, repo, "init", "--defaults")
    edit(repo / CONFIGURATION, 'prefix = "ADR"', 'prefix = "DEC"')
    configured(repo, JOBS)

    def landed(message: str) -> None:
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", message)

    landed("Declare Tessera registries")
    ok(world, repo, "init")
    decision(world, repo, "One")
    unnumbered(repo)
    landed("The first decision")
    ok(world, repo, "adopt", LOOSE)
    alone = ok(world, repo, *RESET, "--plan", "--json").json()
    world.git(repo, "remote", "add", "origin", str(world.root / "missing.git"))
    ok(world, repo, "system", "engine", "stop")
    environment, log = recording(world)
    plan = ok(world, repo, *RESET, "--plan", "--json", env=environment).json()
    assert plan == alone, "the plan is the one of the repository with no remote"
    ok(world, repo, *confirming(plan), env=environment)
    asked = [argv for argv in recorded(log) if {"ls-remote", "fetch", "push"} & set(argv)]
    assert recorded(log) and not asked, asked
