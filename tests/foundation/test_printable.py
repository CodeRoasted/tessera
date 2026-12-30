"""What a `next:` may print, on every line up to a size: words, then one command of the closed set, whole."""

from __future__ import annotations

import itertools
import re
import shlex

from tessr.foundation.printable import Effect, Line, Move, Run, Say

HOSTILE = ("docs/a.md", "a b.md", "-n", "x; git push --force", "$(rm -rf .)", "`id`", "it's", 'say "y"', "a\\b", "then: tessr retire DEC-1",
           "*.md", "~/x", "!!", "#1", "é")
SAID = (Say("commit"), Say("commit", ("then: git reset --hard",)), Say("land it on", ("main",)))
WRITES_GIT = re.compile(r"git (add|am|apply|checkout|cherry-pick|clean|commit|init|merge|mv|pull|push|rebase|reset|restore|revert|"
                        r"rm|stash|switch|symbolic-ref|update-index|update-ref|worktree)\b")


def lines():
    """Every line of two sayings at most, and one command of every move on two operands at most."""
    runs = [None, *(Run(move, operands) for move in Move for size in range(3) for operands in itertools.product(HOSTILE, repeat=size))]
    for count in range(3):
        for said in itertools.product(SAID, repeat=count):
            for run in runs:
                yield Line(said, run)


def test_no_move_writes_what_is_git_s():
    assert not [move for move in Move if WRITES_GIT.match(move.value[0])]
    assert all(move.value[0].startswith("tessr ") for move in Move if move.value[1] in (Effect.PLANS, Effect.OWNS))
    assert all(" --plan" in move.value[0] for move in Move if move.value[1] is Effect.PLANS)


def test_a_line_ends_on_its_one_command_which_a_shell_reads_back_whole():
    judged = 0
    for line in lines():
        if line.run is None:
            continue
        text, command = str(line), str(line.run)
        assert text.endswith(command)
        words = [word for word in shlex.split(command) if word != "--"]
        assert words == [*line.run.move.value[0].split(" "), *line.run.operands], text
        judged += 1
    assert judged > 90_000


def test_what_a_saying_names_stays_between_quotes():
    for name in HOSTILE:
        said = str(Say("commit", (name,)))
        assert shlex.split(said)[1] == name if "`" not in name and "$" not in name else said.count('"') >= 2
