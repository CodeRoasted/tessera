"""AC-127: the commit that removed a temporary Entry's file is the one named, not its parent, when later commits touch
the registry's directory."""

from __future__ import annotations

from support.view import ok
from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "temporary"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1
lifetime = "temporary"

[registries.jobs.storage]
kind = "directory"
path = "docs/jobs"
"""


def test_ac127_a_removed_file_names_its_removing_commit_after_a_later_commit_of_its_directory(world):
    # refs: AC-127
    files = {f"docs/jobs/JOB-{n}.md": f"# JOB-{n} — Job {n}\n\nDo it.\n" for n in (1, 2)}
    repo = local_repo_with(world, files, registries=REGISTRIES)
    parent = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "rm", "-q", "docs/jobs/JOB-2.md")
    removing = world.commit_all(repo, "JOB-2 is done")
    write_lf(repo / "docs/jobs/notes.txt", "Kept beside the jobs.\n")
    world.commit_all(repo, "a later commit of the directory")
    printed = ok(world.tessr(repo, "brief", "JOB-2"), "brief of the removed Entry").out
    assert f"== last text, commit {parent[:12]} (removed by {removing[:12]}) ==\n# JOB-2 — Job 2\n" in printed, printed
