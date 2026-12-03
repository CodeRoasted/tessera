"""Proof of support.world's `clone_under_test`: a clone of the repository holds the commit under test, not the local
`main`. Determinism: every commit is the test's own, in a world of its own."""

from __future__ import annotations

from support.world import clone_under_test, write_lf
from tessr.config.config import source_ref


def test_a_clone_of_the_repository_reads_the_commit_a_linked_worktree_holds_on_its_branch(world):
    """The landing gate's shape: `main` at one commit, a linked worktree on a branch one commit further. The clone's
    checkout, its `HEAD` and its default tree as tessr names it (`source_ref`) are the worktree's commit, never
    `main`'s."""
    repo = world.repo("repository")
    world.write_config(repo)
    write_lf(repo / "state.md", "on main\n")
    on_main = world.commit_all(repo, "main")
    linked = world.root / "linked"
    world.git(repo, "worktree", "add", "-q", "-b", "change", str(linked))
    write_lf(linked / "state.md", "on the branch\n")
    on_branch = world.commit_all(linked, "the change")
    assert world.git(repo, "rev-parse", "main") == on_main != on_branch
    clone = world.root / "clone"
    assert clone_under_test(clone, linked) == on_branch
    assert (clone / "state.md").read_text("utf-8") == "on the branch\n"
    assert world.git(clone, "rev-parse", "HEAD") == on_branch
    assert world.git(clone, "rev-parse", source_ref("main", "origin")) == on_branch
    assert world.git(clone, "status", "--porcelain") == ""
