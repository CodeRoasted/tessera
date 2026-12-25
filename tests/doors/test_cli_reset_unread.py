"""What the `pre-commit` hook cannot read of the commits a `git reset` left (ADR-6.2, ADR-26.2.18, AC-draft-0b0003-3): one
line says that it is not checked, and why, with the command that asks; the commit is made, or refused, as it would be
without it. Then what the `post-rewrite` hook cannot read of its own input (AC-draft-0b0003-2)."""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

import pytest

from support.appending import APPEND
from support.recording_git import by_git
from support.rewritten import (CITING, DEC_1, LEFT_COMMITTED, NOTES, SHIFTED, UNREAD, Desk, desk, left, said,
                               unchecked)
from support.world import run_bounded, write_lf

WHICH = "<the commit you left>"
ASK = "  next: if you reset this branch: tessr check --was "
UNREADABLE = pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="a file the user cannot read")
SHELL = pytest.mark.skipif(os.name == "nt", reason="a shell cuts or closes the standard input")
FAILING = "#!{python}\n" + APPEND + """
import os, sys
if any({old!r} in argument for argument in sys.argv[1:]):
    _append({log!r}, " ".join(sys.argv[1:]) + "\\n")
    sys.exit("fatal: this git fails")
os.execv({real!r}, [{real!r}, *sys.argv[1:]])
"""


def went_back(world, *before: dict[str, str | None]) -> tuple[Desk, str]:
    """`topic` went back from O, whose line is staged again with an item inserted above the one it cites."""
    here = desk(world)
    old = here.topic({"plain.md": "Not cited.\n"}, *before, {NOTES: CITING})
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    return here, old


def assert_said(lines: list[str], *of: str, old: str | None = None) -> None:
    """One line, which names what could not be read, and its command: with O where the reflog gave it."""
    assert len(lines) == 2 and lines[0].startswith(UNREAD), lines
    cause = lines[0].removeprefix(UNREAD)
    assert cause.strip() and all(word in cause for word in of), f"{of}: {lines[0]}"
    asked = lines[1].removeprefix(ASK)
    assert lines[1].startswith(ASK) and (asked == WHICH if old is None else len(asked) >= 12 and old.startswith(asked)), lines


def git_objects(here: Desk, revision: str) -> Path:
    """The file of the loose object that `revision` names."""
    oid = here.must("rev-parse", revision)
    path = here.repo / ".git/objects" / oid[:2] / oid[2:]
    assert path.is_file(), f"{revision} is no loose object"
    path.chmod(0o644)
    return path


# -- the reflog and the refs ---------------------------------------------------------------------------------------------------

@UNREADABLE
@pytest.mark.parametrize("reset", [True, False], ids=["after-a-reset", "with-none"])
@pytest.mark.parametrize("log", ["logs/HEAD", "logs/refs/heads/topic"])
def test_a_reflog_that_cannot_be_read_is_named_and_the_commit_is_made(world, log, reset):
    # refs: AC-draft-0b0003-3, ADR-6.2, ADR-26.2.18
    if reset:
        here, _ = went_back(world)
    else:
        here = desk(world)
        here.topic({NOTES: CITING})
        here.write({"plain.md": "Not cited.\n"})
        here.must("add", "-A")
    before = here.at()
    (here.repo / ".git" / log).chmod(0o200)
    try:
        lines = here.said("commit", "-m", "again")
    finally:
        (here.repo / ".git" / log).chmod(0o644)
    assert here.at("HEAD~") == before
    assert_said(lines, log, "Permission denied")


@UNREADABLE
def test_a_commit_that_the_check_refuses_is_refused_beside_an_unreadable_reflog(world):
    # refs: ADR-26.2.18, AC-draft-0b0003-3
    here, _ = went_back(world)
    here.write({"other.md": "See DEC-9.\n"})
    here.must("add", "-A")
    before = here.at()
    (here.repo / ".git/logs/HEAD").chmod(0o200)
    try:
        lines = here.said("commit", "-m", "again", code=1)
    finally:
        (here.repo / ".git/logs/HEAD").chmod(0o644)
    assert here.at() == before and "error[E-CITE-UNKNOWN]: other.md:1:5: " in lines[0], lines
    assert_said(lines[-2:], "logs/HEAD")
    assert LEFT_COMMITTED not in lines, lines


@UNREADABLE
def test_a_branch_whose_file_cannot_be_read_stops_no_commit_and_hides_nothing(world):
    # refs: ADR-6.2, AC-draft-0b0003-3
    """The line is written on a new branch, and the one that went back is in a file closed to the user."""
    here, old = went_back(world)
    here.must("switch", "-q", "-c", "fresh")
    path = here.repo / ".git/refs/heads/topic"
    path.chmod(0)
    try:
        lines = here.said("commit", "-m", "again")
    finally:
        path.chmod(0o644)
    if lines[:1] != [left(old)]:
        assert_said(lines, "refs/heads/topic")


@pytest.mark.parametrize("damage", [lambda data: data[:-30], lambda data: b"\xff\xfe\n" + data, lambda data: b""],
                         ids=["its-end-cut", "bytes-of-no-text", "emptied"])
def test_a_damaged_reflog_stops_no_commit(world, damage):
    # refs: ADR-6.2, ADR-26.2.18
    """What it no longer shows is unknown: the line is told, or said not checked, or the file holds no step at all."""
    here, old = went_back(world)
    path = here.repo / ".git/logs/HEAD"
    path.write_bytes(damage(path.read_bytes()))
    before, emptied = here.at(), not path.read_bytes()
    lines = here.said("commit", "-m", "again")
    assert here.at("HEAD~") == before
    if lines[:1] != [left(old)] and not emptied:
        assert_said(lines)


# -- the commits left -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("damage", ["missing", "cut", pytest.param("closed", marks=UNREADABLE)])
@pytest.mark.parametrize("what", ["", "^{tree}", f":{NOTES}"], ids=["the-commit", "its-tree", "its-file"])
def test_a_commit_left_that_the_clone_no_longer_holds_whole_is_said(world, what, damage):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = went_back(world)
    if what:  # the new commit is to write no object that the old one holds
        here.write({NOTES: CITING + "\nMore of it.\n"})
        here.must("add", "-A")
    before, path = here.at(), git_objects(here, f"{old}{what}")
    if damage == "missing":
        path.unlink()
    elif damage == "cut":
        path.write_bytes(path.read_bytes()[:9])
    else:
        path.chmod(0)
    try:
        lines = here.said("commit", "-m", "again")
    finally:
        if damage == "closed":
            path.chmod(0o644)
    assert here.at("HEAD~") == before
    assert_said(lines, old=old)


@pytest.mark.parametrize("gone", ["the-last", "the-first"])
def test_of_two_commits_left_one_that_is_missing_hides_no_line(world, gone):
    # refs: ADR-6.2, AC-draft-0b0003-3
    """The last one tells the line where it is there; where it is missing, nobody knows what it held."""
    here, first = went_back(world)
    here.must("restore", "-q", "--staged", "--worktree", "--source", first, ".")
    here.write({"plain.md": "Again.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "again, nothing moved") == []
    last = here.at()
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    git_objects(here, last if gone == "the-last" else first).unlink()
    lines = here.said("commit", "-m", "again")
    if gone == "the-first" and lines[:1] == [left(last)]:
        return
    assert [line for line in lines if line.startswith(UNREAD)], f"a line that moved, and nothing says so: {lines}"
    assert left(first) not in lines, "the older commit is not asked while the last one cannot be"


@pytest.mark.skipif(os.name == "nt", reason="a folder of links stands for git's folder of programs")
def test_a_git_that_fails_while_the_commits_left_are_read_stops_nothing(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, ADR-26.2.18
    """Every git process that names the commit left fails, in the hook and in the engine."""
    here, old = went_back(world)
    before, log = here.at(), here.world.root / "failed.log"
    real = Path(run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout.strip()) / "git"
    by_git(here, "failing")
    for program in (here.world.root / "failing/git", here.world.root / "failing-programs/git"):
        write_lf(program, FAILING.format(python=sys.executable, old=old, log=str(log), real=str(real)))
    done = here.git("commit", "-m", "again")
    assert done.returncode == 0 and here.at("HEAD~") == before, done.stdout + done.stderr
    lines = said(done.stdout + "\n" + done.stderr)
    assert log.is_file(), "no git process named the commit left: this test proves nothing, make it fail another way"
    assert_said(lines, old=old)
    assert "\n".join(lines) in done.stdout + done.stderr, "one line, whatever git said, and its command below it"


@UNREADABLE
def test_where_the_engine_can_judge_nothing_its_refusal_stands_alone(world):
    # refs: ADR-26.2.18, AC-draft-0b0003-3
    """A file stands where the engine's folder goes: the same commit, after a reset or after none, ends in the same way."""
    ended = []
    for reset in (True, False):
        here = went_back(world)[0] if reset else desk(world)
        if not reset:
            here.topic({"plain.md": "Not cited.\n"})
            here.write({NOTES: CITING, DEC_1: SHIFTED})
            here.must("add", "-A")
        assert here.tessr("system", "engine", "stop").code == 0
        folder = here.repo / ".git/tessera"
        folder.rename(here.repo / ".git/aside")
        write_lf(folder, "A file where the engine's folder goes.\n")
        done = here.git("commit", "-m", "again")
        ended.append((done.returncode, re.sub(re.escape(str(here.repo)), "", "\n".join(said(done.stdout + "\n" + done.stderr)))))
        folder.unlink()
        (here.repo / ".git/aside").rename(folder)
        shutil.rmtree(here.repo.parent)
    assert ended[0] == ended[1] and "error[" in ended[0][1], ended


# -- the input of `post-rewrite` -------------------------------------------------------------------------------------------------

@SHELL
@pytest.mark.parametrize("bytes_left", [20, 60, 82, 100, 160])
def test_a_list_cut_on_its_way_to_the_command_never_reads_as_a_clean_rebase(world, bytes_left):
    # refs: ADR-26.2.18, ADR-6.2
    """Two commits are written again, 82 bytes each in git's list. What is left of it names the old work, or git's record
    does; where neither does, the hook says that nothing is checked."""
    here = desk(world)
    old = here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING})
    here.land({DEC_1: SHIFTED})
    write_lf(here.repo / ".git/hooks/post-rewrite",
             f"#!/bin/sh\nhead -c {bytes_left} | tessr system post-rewrite $1\n")
    done = here.git("rebase", "main")
    assert done.returncode == 0
    lines = said(done.stdout + "\n" + done.stderr)
    assert any(f"your rebase of {old[:12]}" in line or line == unchecked(old) or "is not checked" in line for line in lines), lines
