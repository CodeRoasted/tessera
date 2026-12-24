"""Work written again that says nothing where one of its lines is wrong (ADR-6.2, ADR-26.2.18): a branch reset twice, rows
alike of a reset or of a dropped merge that no order matches, and a clone or a tool that hides from a hook what it reads."""

from __future__ import annotations

import os

import pytest

from support.rewritten import (CITING, DEC_1, NOTES, ROWS, SHIFTED, UNHOOKED, alike, desk, forked,
                               unchecked)
from support.world import write_lf

POST_REWRITE = ".git/hooks/post-rewrite"


def silent(reason: str):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)


def _again(here, files: dict[str, str], *back: str) -> list[str]:
    """The branch goes back one commit, and what Tessera says as its work is committed again with `files`."""
    here.must("reset", "-q", *back, "HEAD~")
    here.write(files)
    here.must("add", "-A")
    return here.said("commit", "-m", "again")


# -- a branch reset more than once -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("first", [
    pytest.param(None, id="once"),
    pytest.param(CITING, id="twice", marks=silent("two commits left hold the line: neither tells it, and nothing says so")),
    pytest.param(CITING + "\nMore of it.\n", id="twice-and-more-written",
                 marks=silent("two commits left hold the line: neither tells it, and nothing says so"))])
def test_a_line_is_told_however_often_its_branch_was_reset(world, first):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The first reset moves nothing: the same line is committed again, for the same item."""
    here = desk(world)
    here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING})
    if first is not None:
        assert _again(here, {NOTES: first}, "--soft") == [], "nothing has moved yet"
    lines = _again(here, {DEC_1: SHIFTED}, "--soft")
    assert here.read().startswith(CITING) and any(line.startswith("tessr: notice[rewrite]: notes.md") for line in lines), \
        f"Alpha is DEC-1.2 now, and the line says DEC-1.1: {lines}"


def _reset(world, *acts: tuple[str, ...], old: dict[str, str] | None = None):
    """`topic` went back from O, its last commit, which holds the first fixture's line; then git's `acts`. The desk, and O."""
    here = desk(world)
    tip = here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING, **(old or {})})
    here.must("reset", "-q", "--hard", "HEAD~")
    for argv in acts:
        here.must(*argv)
    return here, tip


def _written(here, files: dict[str, str], **options) -> list[str]:
    here.write(files)
    here.must("add", "-A", **options)
    return here.said("commit", "-m", "written", **options)


def test_the_reading_goes_past_an_amend_and_past_a_branch_that_is_packed(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = _reset(world, ("switch", "-q", "-c", "fresh"), ("pack-refs", "--all"))
    assert _written(here, {DEC_1: SHIFTED}) == []
    here.write({"plain.md": "Amended.\n"})
    here.must("commit", "-q", "-a", "--amend", "--no-verify", "--no-edit")
    lines = _written(here, {NOTES: CITING})
    assert any(old[:12] in line and "which you left" in line for line in lines), lines


def test_a_line_told_is_not_told_again_when_its_file_is_written_again(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, _ = _reset(world)
    assert _written(here, {DEC_1: SHIFTED, NOTES: CITING}) != []
    assert _written(here, {NOTES: CITING + "\nMore of it.\n"}) == []


def test_a_step_to_another_history_ends_the_reading_though_a_later_reset_is_read(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """`topic` is put on `other`, two commits that neither hold it nor are held by it; then one more commit is made and left."""
    here = desk(world)
    here.must("switch", "-q", "-c", "other")
    here.commit({"other.md": "One.\n"})
    here.commit({"other.md": "Two.\n"})
    here.must("switch", "-q", "main")
    here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING})
    for argv in (("reset", "-q", "--hard", "HEAD~"), ("reset", "-q", "--hard", "other")):
        here.must(*argv)
    here.commit({"later.md": "Not cited.\n"})
    here.must("reset", "-q", "--hard", "HEAD~")
    assert _written(here, {DEC_1: SHIFTED, NOTES: CITING}) == []


@pytest.mark.parametrize("command", ["cherry-pick", "revert"])
def test_the_commit_that_ends_a_cherry_pick_or_a_revert_is_told_nothing(world, command):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = _reset(world, old={"other.md": "Of the old work.\n"})
    here.commit({DEC_1: SHIFTED, "other.md": "One.\n"})
    if command == "revert":
        here.commit({NOTES: CITING})
        old = here.commit({NOTES: "Nothing.\n", "other.md": "Two.\n"})
        here.commit({"other.md": "Three.\n"})
    assert here.git(command, old).returncode == 1, "other.md conflicts"
    assert (here.repo / ".git" / f"{command.replace('-', '_').upper()}_HEAD").is_file()
    lines = _written(here, {"other.md": "Solved.\n"})
    assert here.read() == CITING and lines == [], lines


def test_a_linked_worktree_is_told_of_its_own_reset_alone(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here = desk(world)
    aside = here.repo.parent / "aside"
    here.must("worktree", "add", "-q", "-b", "topic", str(aside))
    world.clones.append(aside)
    (aside / NOTES).write_bytes(CITING.encode())
    here.must("add", "-A", cwd=aside)
    here.must("commit", "-q", "--no-verify", "-m", "cite", cwd=aside)
    here.must("reset", "-q", "--soft", "HEAD~", cwd=aside)
    here.must("switch", "-q", "-c", "elsewhere")
    here.commit({"plain.md": "Not cited.\n"})
    (aside / DEC_1).write_bytes(SHIFTED.encode())
    here.must("add", "-A", cwd=aside)
    assert any("which you left" in line for line in here.said("commit", "-m", "again", cwd=aside))
    assert _written(here, {DEC_1: SHIFTED, NOTES: CITING}) == []


# -- rows alike that nothing matches ---------------------------------------------------------------------------------------

@silent("after a reset, the lines alike that are not judged are not said")
def test_rows_that_a_reset_leaves_unjudged_are_said(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    here = desk(world)
    old = here.topic({"plain.md": "Not cited.\n"}, {NOTES: ROWS})
    lines = _again(here, {DEC_1: SHIFTED, NOTES: ROWS + "- DEC-1.1\n"}, "--soft")
    assert here.check_lines("--was", old)[:2] == alike(old, 3), "told the commit left, check says it"
    assert lines[:2] == alike(old, 3), lines


LISTED = "# Rules\n\n- DEC-1.1\n\nOne.\n\nTwo.\n\nThree.\n"
"""A row, and text that parts it from the end of the file."""


@pytest.mark.parametrize("more", [
    pytest.param("Beta is DEC-1.3.\n", id="a-sentence"),
    pytest.param("- DEC-1.3\n", id="a-row-alike", marks=silent(
        "no earlier commit holds as many rows as the old tip: the row that is back is neither judged nor said"))])
def test_a_row_that_is_back_is_told_whatever_was_written_after_its_correction(world, more):
    # refs: AC-draft-0b0003-2, ADR-6.2, UG-10.2
    """The branch corrects its row in the merge of `main`, then writes one more line; a flat rebase drops the merge."""
    here, _ = forked(world, LISTED)
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    here.write({NOTES: LISTED.replace("DEC-1.1", "DEC-1.2")})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--no-edit")
    here.commit({NOTES: LISTED.replace("DEC-1.1", "DEC-1.2") + more})
    lines = here.said("rebase", "--force-rebase", "main")
    assert here.read() == LISTED + more, "the correction is gone with the merge"
    assert any(": notes.md:" in line for line in lines), lines


# -- what a hook cannot read ------------------------------------------------------------------------------------------------

@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="a file the user cannot read")
@pytest.mark.parametrize("path", ["logs/HEAD", "logs/refs/heads/topic"])
@silent("the pre-commit hook ends in a traceback, and the commit is stopped")
def test_a_reflog_that_cannot_be_read_stops_no_commit(world, path):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Git needs only to write there, and commits."""
    here = desk(world)
    here.topic({NOTES: CITING})
    log = here.repo / ".git" / path
    log.chmod(0o200)
    try:
        here.must("commit", "-q", "--no-verify", "--allow-empty", "-m", "git alone")
        done = here.git("commit", "--allow-empty", "-m", "with the hook")
    finally:
        log.chmod(0o644)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.skipif(os.name == "nt", reason="a shell closes the standard input")
@pytest.mark.parametrize("given", [
    pytest.param("</dev/null", id="empty"),
    pytest.param("<&-", id="closed", marks=silent("the command ends in a traceback and says nothing of the rebase"))])
def test_a_tool_that_gives_the_command_no_input_is_told_from_gits_record(world, given):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here, old = forked(world)
    write_lf(here.repo / POST_REWRITE, f"#!/bin/sh\ntessr system post-rewrite $1 {given}\n")
    done = here.git("rebase", "main")
    assert done.returncode == 0
    printed = done.stdout + done.stderr
    assert f"your rebase of {old[:12]}" in printed or unchecked(old) in printed, printed
