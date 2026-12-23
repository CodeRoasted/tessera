"""The hook of a commit in an engine that another command started (ADR-3.2.2): one engine answers it, and `check --tree
staged` judges the index that git named, which is no variable of the environment sent (`index_file`, UGD-7.3).

These are green controls where the engine already takes the index from the request: they hold a change that sends the
hook's variables to what git meant by them. Each hook is asked twice, of an index that it must refuse and of one that it
must let through while the clone's own index, or the other way round, says the contrary."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from support.environment import DOCUMENT, base, engine_pid, environment_repo, started
from support.view import ok
from support.world import run_bounded, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="judged where the other environments are")
GOOD, BAD = "# Notes\n\nSee DEC-1.\n", "# Notes\n\nSee DEC-998.\n"


def hooked(world) -> tuple[Path, dict[str, str], int]:
    """The clone with its hooks, the untracked document taken away, and an engine that `status` started in an
    environment with one variable more; its pid."""
    clone, here = environment_repo(world), base(world)
    (clone / DOCUMENT).unlink()
    ok(world.tessr(clone, "setup", "hooks"), "the hooks")
    for name in ("one", "two"):
        write_lf(clone / f"docs/{name}.md", GOOD)
    world.git(clone, "add", "docs")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "notes")
    return clone, here, started(world, clone, {**here, "SESSION_NAME": "another"})


def git(clone: Path, environment: dict[str, str], *argv: str) -> subprocess.CompletedProcess:
    return run_bounded(["git", *argv], cwd=clone, env=environment, capture_output=True, encoding="utf-8")


def refused(done: subprocess.CompletedProcess) -> None:
    assert done.returncode != 0 and "E-CITE-UNKNOWN" in done.stderr and "DEC-998" in done.stderr, done


def passed(done: subprocess.CompletedProcess) -> None:
    assert done.returncode == 0, done


def test_the_hook_of_a_commit_of_one_path_judges_the_index_git_made_for_it(world):
    # refs: AC-draft-6aa761-1
    """`git commit -- <path>` makes an index of its own, which holds the path named and nothing else that is staged."""
    clone, here, pid = hooked(world)
    write_lf(clone / "docs/one.md", GOOD + "\nMore.\n")
    write_lf(clone / "docs/two.md", BAD)
    world.git(clone, "add", "docs")
    passed(git(clone, here, "commit", "-q", "-m", "one", "--", "docs/one.md"))
    refused(git(clone, here, "commit", "-q", "-m", "two", "--", "docs/two.md"))
    assert engine_pid(clone) == pid


def test_the_hook_of_a_commit_under_another_name_judges_the_staged_index(world):
    # refs: AC-draft-6aa761-1
    clone, here, pid = hooked(world)
    named = ("-c", "user.name=Somebody", "commit", "-q", "-m", "one")
    write_lf(clone / "docs/one.md", BAD)
    world.git(clone, "add", "docs")
    refused(git(clone, here, *named))
    write_lf(clone / "docs/one.md", GOOD + "\nMore.\n")
    world.git(clone, "add", "docs")
    write_lf(clone / "docs/one.md", BAD)
    passed(git(clone, here, *named))
    assert world.git(clone, "show", "-s", "--format=%an") == "Somebody"
    assert engine_pid(clone) == pid


def test_the_hook_of_a_merge_judges_the_merge_s_index(world):
    # refs: AC-draft-6aa761-1
    clone, here, pid = hooked(world)
    for branch, text in (("good", GOOD + "\nMore.\n"), ("bad", BAD)):
        world.git(clone, "switch", "-q", "-c", branch, "main")
        write_lf(clone / f"docs/{branch}.md", text)
        world.git(clone, "add", "docs")
        world.git(clone, "commit", "-q", "--no-verify", "-m", branch)
        world.git(clone, "switch", "-q", "main")
    passed(git(clone, here, "merge", "-q", "--no-ff", "-m", "good", "good"))
    refused(git(clone, here, "merge", "-q", "--no-ff", "-m", "bad", "bad"))
    assert engine_pid(clone) == pid


def test_the_hook_of_a_linked_worktree_judges_that_worktree_s_index(world):
    # refs: AC-draft-6aa761-1
    """It has an engine of its own, and the clone's index says the contrary each time."""
    clone, here, pid = hooked(world)
    linked = world.root / "linked"
    world.git(clone, "worktree", "add", "-q", "-b", "linked", str(linked))
    world.clones.append(linked)
    write_lf(clone / "docs/one.md", BAD)
    world.git(clone, "add", "docs")
    write_lf(linked / "docs/one.md", GOOD + "\nMore.\n")
    world.git(linked, "add", "docs")
    passed(git(linked, here, "commit", "-q", "-m", "one"))
    world.git(clone, "reset", "-q", "--hard")
    write_lf(linked / "docs/one.md", BAD)
    world.git(linked, "add", "docs")
    refused(git(linked, here, "commit", "-q", "-m", "two"))
    assert engine_pid(clone) == pid
