"""What a revision names is what git gives: a commit named by its message (AC-638)."""

from __future__ import annotations

import json

import pytest

from support.hiding import hiding_fixture
from support.lacking import ask

MESSAGES = ["Release 1", "Prepare\n\nRelease notes come later.\nThe end", "Last"]


@pytest.mark.parametrize("written", ["HEAD^{/^Release}", ":/^Release", "HEAD^{/Release}", "HEAD^{/Prepare.*end}", "HEAD^{/end$}",
                                     "HEAD^{/Release 1$}", "HEAD^{/!-Last}"])
def test_a_commit_named_by_its_message_is_the_one_that_git_gives(world, written):
    # refs: AC-638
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
    # refs: AC-638
    """`:/<text>` starts at each ref, not at `HEAD` alone."""
    repo = hiding_fixture(world)
    world.git(repo, "checkout", "-q", "-b", "beside")
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", "On the side")
    given = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "checkout", "-q", "main")
    argv = ("check", "--tree", ":/On the side")
    assert json.loads(ask(world, repo, (argv,))[argv][1])["coordinate"]["commit"] == given
