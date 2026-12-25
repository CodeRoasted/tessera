"""What a revision or a branch names is what git gives: a commit named by its message, and a file of zeros (AC-draft-5017b5-1)."""

from __future__ import annotations

import json

import pytest

from support.hiding import hiding_fixture, whole_clone
from support.lacking import CHECKS, ask, egit, forgotten, repaired
from support.world import write_lf

MESSAGES = ["Release 1", "Prepare\n\nRelease notes come later.\nThe end", "Last"]


@pytest.mark.parametrize("written", ["HEAD^{/^Release}", ":/^Release", "HEAD^{/Release}", "HEAD^{/Prepare.*end}", "HEAD^{/end$}",
                                     "HEAD^{/Release 1$}", "HEAD^{/!-Last}"])
def test_a_commit_named_by_its_message_is_the_one_that_git_gives(world, written):
    # refs: AC-draft-5017b5-1
    """Git reads the message as one text: `^` is its start, `$` its end, and `.` can be the end of a line."""
    repo = hiding_fixture(world)
    for text in MESSAGES:
        world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", text)
    given = world.git(repo, "rev-parse", "--verify", "-q", written, check=False)
    argv = ("check", "--tree", written)
    code, out = ask(world, repo, (argv,))[argv]
    if given:
        judged = json.loads(out)["coordinate"]
        assert isinstance(judged, dict) and judged["commit"] == given, f"exit {code}, judged {judged}: {out[:300]}"
    else:
        assert "E-CLI-USAGE" in out, f"exit {code}: {out[:300]}"


def test_a_text_is_searched_on_every_branch(world):
    # refs: AC-draft-5017b5-1
    """`:/<text>` starts at each ref, not at `HEAD` alone."""
    repo = hiding_fixture(world)
    world.git(repo, "checkout", "-q", "-b", "beside")
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", "On the side")
    given = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "checkout", "-q", "main")
    argv = ("check", "--tree", ":/On the side")
    assert json.loads(ask(world, repo, (argv,))[argv][1])["coordinate"]["commit"] == given


def test_a_branch_whose_file_holds_zeros_is_a_broken_one_that_its_line_repairs(world):
    # refs: AC-draft-5017b5-1
    """Git reads the zeros as an id, which no remote can give."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    world.git(repo, "checkout", "-q", "-b", "topic")
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", "never pushed")
    wanted, tip = ask(world, repo, CHECKS), world.git(repo, "rev-parse", "HEAD")
    forgotten(world, repo)
    write_lf(repo / ".git/refs/heads/topic", "0" * 40 + "\n")
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    assert "0" * 40 not in line, line
    repaired(world, repo, line)
    assert world.git(repo, "rev-parse", "HEAD") == tip
    assert ask(world, repo, CHECKS) == wanted
