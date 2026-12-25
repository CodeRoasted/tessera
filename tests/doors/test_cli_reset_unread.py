"""What the `pre-commit` hook cannot read of the commits a `git reset` left (ADR-6.2, ADR-26.2.18, AC-draft-0b0003-3): one
line says that it is not checked, and why, with the command that asks; the commit is made, or refused, as it would be
without it. Then what the `post-rewrite` hook cannot read of its own input (AC-draft-0b0003-2)."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest

from support.appending import APPEND
from support.recording_git import by_git
from support.rewritten import (CITING, DEC_1, LEFT_COMMITTED, NOTES, SHIFTED, STALE, UNREAD, Desk, desk, left, listing, said)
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
def test_a_branch_whose_reflog_cannot_be_read_is_said_whatever_head_kept(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, _ = went_back(world)
    (here.repo / ".git/logs/HEAD").unlink()
    (here.repo / ".git/logs/refs/heads/topic").chmod(0o200)
    try:
        lines = here.said("commit", "-m", "again")
    finally:
        (here.repo / ".git/logs/refs/heads/topic").chmod(0o644)
    assert_said(lines, "logs/refs/heads/topic", "Permission denied")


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
    assert_said(lines, *(["tree"] if what == "^{tree}" and damage == "missing" else []), old=old)


def test_a_folder_of_documents_that_the_clone_no_longer_holds_is_said(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The commit left changed a document, so its folder of documents is an object of its own."""
    here = desk(world)
    old = here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING, DEC_1: listing("Alpha.", "Beta.", "Gamma.")})
    path = git_objects(here, f"{old}:{DEC_1.rsplit('/', 1)[0]}")
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    path.unlink()
    before = here.at()
    lines = here.said("commit", "-m", "again")
    assert here.at("HEAD~") == before
    assert_said(lines, old=old)


def _document_lost(world, whose: str, damage: str) -> tuple[Desk, str]:
    """O and the commit before it changed the document that the line cites, each in its way, and `whose` wrote the line.
    `topic` went back from both, the line and an item more are staged, and the clone lost the version of `whose`. No engine
    read the work before that: one that did still knows what the document held."""
    here = desk(world)
    works = [{DEC_1: listing("Alpha.", "Beta.", "Gamma.")}, {DEC_1: listing("Alpha.", "Beta.", "Gamma.", "Delta.")}]
    works[1 if whose == "the-last" else 0][NOTES] = CITING
    old = here.topic({"plain.md": "Not cited.\n"}, *works)
    path = git_objects(here, f"{old if whose == 'the-last' else old + '~'}:{DEC_1}")
    here.must("reset", "-q", "--soft", "HEAD~2")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    if damage == "missing":
        path.unlink()
    elif damage == "cut":
        path.write_bytes(path.read_bytes()[:9])
    return here, old


LOST = pytest.mark.parametrize("damage", ["missing", "cut"])
OF = pytest.mark.parametrize("whose", ["the-last", "an-older-one"])


@LOST
@OF
def test_a_document_of_the_work_left_that_the_clone_no_longer_holds_is_said(world, whose, damage):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """What the line cited there is in those documents alone."""
    here, old = _document_lost(world, whose, damage)
    before = here.at()
    lines = here.said("commit", "-m", "again")
    assert here.at("HEAD~") == before, "the commit is made"
    assert_said(lines, DEC_1, old=old)


@OF
def test_of_that_work_read_whole_the_command_finds_the_line(world, whose):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = _document_lost(world, whose, "none")
    assert here.verdict("--was", old) == [STALE]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the reader takes a document that the clone lost for one with no "
                   "section: the object view (#423) refuses it, and the join of the two branches is owed")
@LOST
@OF
def test_the_command_refuses_a_work_left_of_which_the_clone_lost_a_document(world, whose, damage):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = _document_lost(world, whose, damage)
    done = here.tessr("check", "--was", old)
    printed = done.out + done.err
    assert done.code != 0 and "error[E-" in printed and "0 findings" not in printed, printed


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

def _three_lists(here: Desk, bytes_left: int) -> Path:
    """Has the hook run the command on git's list, on its first `bytes_left` bytes and on nothing, git's record standing alike
    for the three, and keep what each prints, then its exit code."""
    out = here.repo.parent / "printed"
    out.mkdir()
    folder = shlex.quote(str(out))
    write_lf(here.repo / ".git/hooks/post-rewrite", "\n".join((
        "#!/bin/sh", f"cat > {folder}/list", f"head -c {bytes_left} {folder}/list > {folder}/list-cut", f": > {folder}/list-none",
        f"cp {folder}/list {folder}/list-whole", "for kind in whole cut none; do",
        f'  tessr system post-rewrite "$1" < {folder}/list-$kind > {folder}/$kind 2>&1; echo "exit $?" >> {folder}/$kind', "done", "")))
    return out


@SHELL
@pytest.mark.parametrize("rewrite", ["rebase", "rebase-apply", "amend"])
@pytest.mark.parametrize("bytes_left", [20, 39, 40, 60, 81, 82, 100])
def test_a_list_cut_short_is_read_as_the_list_or_as_no_input(world, bytes_left, rewrite):
    # refs: AC-draft-0b0003-2, ADR-26.2.18, UGD-7
    """The old commit it still names whole stands for the list. Where it names none, git's record does, and after a rebase
    under `--apply` that did not stop there is no record: the command says that nothing is checked."""
    here = desk(world)
    if rewrite == "amend":
        old = here.topic({NOTES: CITING})
        out = _three_lists(here, bytes_left)
        here.write({DEC_1: SHIFTED})
        here.must("commit", "-q", "--no-verify", "-a", "--amend", "-m", "one commit")
    else:
        old = here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING})
        here.land({DEC_1: SHIFTED})
        out = _three_lists(here, bytes_left)
        here.must("rebase", "-q", *(["--apply"] if rewrite == "rebase-apply" else []), "main")
    whole, cut, none = ((out / kind).read_text(encoding="utf-8") for kind in ("whole", "cut", "none"))
    assert old[:12] in whole and "error[E-CITE-STALE]: notes.md:1:10: " in whole, whole
    assert ("error[E-CLI-USAGE]" in none and "is not checked" in none) == (rewrite == "rebase-apply"), none
    assert cut == (whole if bytes_left >= 40 else none)
