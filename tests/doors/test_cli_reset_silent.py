"""After a `git reset`, no hook says a word (ADR-6.2, AC-642): the guide gives the command that finds a line whose meaning the
reset changed, before the commit and after it."""

from __future__ import annotations

import os

import pytest

from support.recording_git import by_git, subcommands
from support.rewritten import CITING, DEC_1, NOTES, SHIFTED, STALE, desk
from support.world import write_lf


@pytest.mark.skipif(os.name == "nt", reason="a folder of links stands for git's folder of programs")
def test_a_commit_after_a_reset_is_made_in_silence_and_check_was_finds_the_line(world):
    # refs: AC-642, ADR-6.2
    here = desk(world)
    log, work = by_git(here), {NOTES: CITING, DEC_1: SHIFTED}

    def commit() -> tuple[list[str], int]:
        here.write(work)
        here.must("add", "-A")
        write_lf(log, "")
        return here.said("commit", "-m", "again"), sum(subcommands(log).values())
    here.must("switch", "-q", "-c", "warm")
    commit()
    here.must("switch", "-q", "-c", "never-reset", "main")
    ordinary, usual = commit()
    old = here.topic({NOTES: CITING})
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert here.verdict("--tree", "staged", "--was", "ORIG_HEAD") == [STALE]
    said, processes = commit()
    assert here.at("HEAD~1") == here.at("main"), "made in one attempt"
    assert said == ordinary and not any("notice[rewrite]" in line for line in said), said
    assert processes <= usual
    assert here.told(old) == [STALE]
    assert here.tessr("fix", "--was", old).code == 0
    assert here.read() == "Alpha is DEC-1.2.\n"
