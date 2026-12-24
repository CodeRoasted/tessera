"""What convergence says it found when the horizon would move back, and what it does with a ref under Tessera's
namespace that holds no ledger."""

from __future__ import annotations

from support.world import local_repo_with, run_bounded

CONFIG = """\
schema = 15

[project]
name = "starts"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""


def horizon(start: str) -> str:
    return f'\n[horizon]\nstart = "{start}"\n'


def refused(world, repo) -> tuple[str, str, str]:
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 1, converged.out
    error = converged.error()
    return error["code"], error["message"].split(" records ")[0], error["found"]


def landed(world, repo, config: str, message: str) -> str:
    world.write_config(repo, config, remote="")
    world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-am", message)
    return world.git(repo, "rev-parse", "HEAD")


def record(world, repo, files: dict[str, str]) -> str:
    """A commit of `files` alone, made by git's plumbing."""
    lines = []
    for name, text in sorted(files.items()):
        oid = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=world.env, input=text.encode("utf-8"),
                          capture_output=True).stdout.decode("ascii").strip()
        lines.append(f"100644 blob {oid}\t{name}\n")
    tree = run_bounded(["git", "mktree"], cwd=repo, env=world.env, input="".join(lines).encode("utf-8"),
                       capture_output=True).stdout.decode("ascii").strip()
    return world.git(repo, "commit-tree", tree, "-m", "by hand")


def test_a_horizon_that_would_move_back_is_refused_saying_which_start_the_configuration_declares(world):
    # refs: AC-352
    repo = local_repo_with(world, {}, CONFIG)
    first = world.git(repo, "rev-parse", "HEAD")
    second = landed(world, repo, CONFIG + horizon(first), "a first start")
    landed(world, repo, CONFIG + horizon(second), "a later start")
    assert world.tessr(repo, "setup", "converge").code == 0
    none, older = "no [horizon] start in the configuration", f"{first[:12]}, which does not descend from it"
    for holder in ("the Ledger", "the witness of the last clear"):
        landed(world, repo, CONFIG, "no start")
        assert refused(world, repo) == ("E-CONVERGE-START", holder, none)
        landed(world, repo, CONFIG + horizon(first), "the first start again")
        assert refused(world, repo) == ("E-CONVERGE-START", holder, older)
        world.git(repo, "update-ref", "refs/tessera/cleared", record(world, repo, {"cleared": "", "start": second}))


def test_a_ref_that_holds_no_ledger_takes_no_prefix_from_a_registry(world):
    repo = world.repo("stray")
    world.write_config(repo, CONFIG, remote="")
    world.commit_all(repo, "configuration")
    world.git(repo, "update-ref", "refs/tessera/alloc/stray", record(world, repo, {"prefixes": "DEC\n"}))
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    minted = world.tessr(repo, "mint", "dec", "One", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "DEC-1"), minted.out
