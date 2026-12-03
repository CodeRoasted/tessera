"""AC-382 (ADR-8.2, UG-17.4): moving from Local mode to a remote, and back, is one commit, judged by the mode it leaves,
that passes the commit hook in the order the guide gives.

The fixture: a repository in Local mode, `project.default_branch = "main"`, its Registry `adr` holding `ADR-1`, set
up by `tessr init`, whose hooks run this checkout through a `tessr` on `PATH` (`shim`)."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
LOCAL = """\
schema = 14

[project]
name = "moving"
default_branch = "main"

[allocator]
remote = ""

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
REMOTE = LOCAL.replace('default_branch = "main"\n', "").replace('remote = ""', 'remote = "origin"')
FIRST = "ADR-1"
UNDO = "git checkout refs/remotes/origin/main -- .tessera"


def git(world, repo: Path, tmp_path: Path, *argv: str):
    return run_bounded(["git", *argv], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def said(done) -> str:
    return done.stdout + done.stderr


def local(world, tmp_path: Path) -> Path:
    """The Local-mode repository, set up by `tessr init`, then given a bare `origin` holding `main`, its HEAD
    recorded."""
    repo = world.repo("moving")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / f"docs/adr/{FIRST}.md", "# One\n\nThe first decision.\n")
    world.write_config(repo, LOCAL, remote=None)
    world.commit_all(repo, "Declare Tessera registries")
    init = world.tessr(repo, "init", env=shim(tmp_path))
    assert init.code == 0, init.out + init.err
    assert (repo / ".git/hooks/pre-commit").is_file()
    world.git(repo, "add", "-A")
    if world.git(repo, "status", "--porcelain"):
        assert git(world, repo, tmp_path, "commit", "-qm", "Set up").returncode == 0
    bare = world.bare("moving.git")
    world.git(repo, "remote", "add", "origin", str(bare))
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "--auto")
    return repo


def test_ac382_the_move_to_a_remote_passes_the_hook_then_converges_and_mints_on_the_remote(world, tmp_path):
    repo = local(world, tmp_path)
    world.write_config(repo, REMOTE, remote=None)
    moved = git(world, repo, tmp_path, "commit", "-qam", "Move to remote origin")
    assert moved.returncode == 0, said(moved)
    world.git(repo, "push", "-q", "origin", "main")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0 and "published ledger adr refs/tessera/alloc/adr" in converged.out.splitlines(), \
        converged.out + converged.err
    minted = world.tessr(repo, "mint", "adr", "Two", "--json")
    assert minted.code == 0, minted.out + minted.err
    assert world.remote_refs(Path(world.git(repo, "remote", "get-url", "origin")), "refs/tessera/alloc/adr") \
        != {}, "the mint used no remote ledger"


def test_ac382_a_move_made_by_half_is_refused_at_project_default_branch_naming_the_other_half(world, tmp_path):
    repo = local(world, tmp_path)
    world.write_config(repo, LOCAL.replace('remote = ""', 'remote = "origin"'), remote=None)
    kept = git(world, repo, tmp_path, "commit", "-qam", "Set the remote alone")
    assert kept.returncode != 0, said(kept)
    assert f"tessr: error[E-CONFIG-SCHEMA]: {CONFIG}#project.default_branch: " in said(kept), said(kept)
    assert ("  next: remove project.default_branch from [project] in the same commit: in remote mode the default "
            "branch is the branch refs/remotes/origin/HEAD names") in said(kept).splitlines(), said(kept)
    world.write_config(repo, LOCAL.replace('default_branch = "main"\n', ""), remote=None)
    removed = git(world, repo, tmp_path, "commit", "-qam", "Remove the branch alone")
    assert removed.returncode != 0, said(removed)
    assert f"tessr: error[E-CONFIG-SCHEMA]: {CONFIG}#project.default_branch: " in said(removed), said(removed)
    assert ('  next: to move to remote origin, set allocator.remote = "origin" in the same commit; to stay in Local '
            'mode, restore default_branch = "main" under [project]') in said(removed).splitlines(), said(removed)


def test_ac382_the_move_beside_another_change_is_refused_naming_the_move_first(world, tmp_path):
    repo = local(world, tmp_path)
    world.write_config(repo, REMOTE.replace('name = "moving"', 'name = "moved"'), remote=None)
    mixed = git(world, repo, tmp_path, "commit", "-qam", "Move and rename")
    assert mixed.returncode != 0 and f"tessr: error[E-CHECK-DECLARE]: {CONFIG}: " in said(mixed), said(mixed)
    nexts = [line for line in said(mixed).splitlines() if line.startswith("  next: ")]
    assert nexts and nexts[0].startswith("  next: commit the move to remote origin alone"), said(mixed)


def test_ac382_a_remote_head_naming_another_branch_is_refused_naming_set_head(world, tmp_path):
    repo = local(world, tmp_path)
    world.git(repo, "push", "-q", "origin", "main:trunk")
    world.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    world.git(repo, "fetch", "-q", "origin")
    world.write_config(repo, REMOTE, remote=None)
    refused = git(world, repo, tmp_path, "commit", "-qam", "Move to remote origin")
    assert refused.returncode != 0, said(refused)
    assert "  next: git remote set-head origin --auto" in said(refused).splitlines(), said(refused)


def test_ac382_the_move_back_to_local_mode_passes_the_hook(world, tmp_path):
    repo = local(world, tmp_path)
    world.write_config(repo, REMOTE, remote=None)
    assert git(world, repo, tmp_path, "commit", "-qam", "Move to remote origin").returncode == 0
    world.git(repo, "push", "-q", "origin", "main")
    assert world.tessr(repo, "setup", "converge").code == 0
    world.write_config(repo, LOCAL, remote=None)
    back = git(world, repo, tmp_path, "commit", "-qam", "Move back to Local mode")
    assert back.returncode == 0, said(back)


def test_ac382_no_next_starts_with_the_undo(world, tmp_path):
    repo = local(world, tmp_path)
    world.write_config(repo, REMOTE, remote=None)
    for argv in (("check",), ("mint", "adr", "Two"), ("status",)):
        ran = world.tessr(repo, *argv)
        for line in (ran.out + ran.err).splitlines():
            assert not line.removeprefix("  ").removeprefix("next: ").startswith(UNDO), ran.out + ran.err
