"""The removals of a temporary registry's files, read commit after commit: each read goes on from the one before."""

from __future__ import annotations

from support.world import local_repo_with

CONFIG = """\
schema = 15

[project]
name = "removals"

[registries.task]
prefix = "ITEM"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.task.storage]
kind = "directory"
path = "docs/task"
"""


def test_ac127_each_file_removed_after_a_first_read_is_named_with_the_commit_that_removed_it(world):
    # refs: AC-127
    repo = local_repo_with(world, {f"docs/task/ITEM-{n}.md": f"# Task {n}\n" for n in (1, 2, 3)}, CONFIG)
    removed = {}
    for number in (2, 1):
        world.git(repo, "rm", "-q", f"docs/task/ITEM-{number}.md")
        removed[number] = world.commit_all(repo, f"task {number} is done")
        for gone, commit in removed.items():
            error = world.tessr(repo, "resolve", f"ITEM-{gone}", "--json").error()
            assert (error["code"], f"by commit {commit[:12]}" in error["message"]) == ("E-RESOLVE-REMOVED", True), error
