"""Work written again that says nothing where one of its lines is wrong (ADR-6.2, ADR-26.2.18): rows alike
of a dropped merge that no order matches, and a clone or a tool that hides from a hook what it reads."""

from __future__ import annotations

import os
import shlex
from pathlib import Path

import pytest

from support.rewritten import (CITING, DEC_1, NOTES, SHIFTED, UNHOOKED, Desk, back, desk, either, forked, moved, said,
                               unchecked)
from support.world import write_lf

POST_REWRITE = ".git/hooks/post-rewrite"


# -- rows alike that nothing matches ---------------------------------------------------------------------------------------

LISTED = "# Rules\n\n- DEC-1.1\n\nOne.\n\nTwo.\n\nThree.\n"
"""A row, and text that parts it from the end of the file."""


@pytest.mark.parametrize("more", [
    pytest.param("Beta is DEC-1.3.\n", id="a-sentence"),
    pytest.param("- DEC-1.3\n", id="a-row-alike")])
def test_a_row_that_is_back_is_told_whatever_was_written_after_its_correction(world, more):
    # refs: AC-641, ADR-6.2, UG-10.2
    """The branch corrects its row in the merge of `main`, then writes one more line; a flat rebase drops the merge."""
    here, _ = forked(world, LISTED)
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    here.write({NOTES: LISTED.replace("DEC-1.1", "DEC-1.2")})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--no-edit")
    here.commit({NOTES: LISTED.replace("DEC-1.1", "DEC-1.2") + more})
    lines = here.said("rebase", "--force-rebase", "main")
    assert here.read() == LISTED + more, "the correction is gone with the merge"
    old = here.at("ORIG_HEAD")
    assert lines[:2] == (back(old, 2) if more.startswith("-") else [moved("rebase", old, "notes.md:3:3"), either(old)]), lines


# -- what a hook cannot read ------------------------------------------------------------------------------------------------

@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="a file the user cannot read")
@pytest.mark.parametrize("path", ["logs/HEAD", "logs/refs/heads/topic"])
def test_a_reflog_that_cannot_be_read_changes_nothing_of_a_commit(world, path):
    # refs: AC-642, ADR-6.2
    """Git needs only to write there, and commits. The branch went back, so there was something to read."""
    here = desk(world)
    here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING})
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    log = here.repo / ".git" / path
    log.chmod(0o200)
    try:
        here.must("commit", "-q", "--no-verify", "--allow-empty", "-m", "git alone")
        here.must("reset", "-q", "--soft", "HEAD~")
        done = here.git("commit", "-m", "with the hook")
    finally:
        log.chmod(0o644)
    assert done.returncode == 0 and not any("notice[rewrite]" in line for line in said(done.stdout + done.stderr)), \
        done.stdout + done.stderr


@pytest.mark.skipif(os.name == "nt", reason="a shell closes the standard input")
@pytest.mark.parametrize("given", [
    pytest.param("</dev/null", id="empty"),
    pytest.param("<&-", id="closed")])
def test_a_tool_that_gives_the_command_no_input_is_told_from_gits_record(world, given):
    # refs: AC-641, ADR-26.2.18
    here, old = forked(world)
    write_lf(here.repo / POST_REWRITE, f"#!/bin/sh\ntessr system post-rewrite $1 {given}\n")
    done = here.git("rebase", "main")
    assert done.returncode == 0
    printed = done.stdout + done.stderr
    assert f"your rebase of {old[:12]}" in printed or unchecked(old) in printed, printed


def _three_lists(here: Desk, bytes_left: int) -> Path:
    """Has the hook run the command on git's list, on its first `bytes_left` bytes and on nothing, git's record standing alike
    for the three, and keep what each prints, then its exit code."""
    out = here.repo.parent / "printed"
    out.mkdir()
    folder = shlex.quote(str(out))
    write_lf(here.repo / POST_REWRITE, "\n".join((
        "#!/bin/sh", f"cat > {folder}/list", f"head -c {bytes_left} {folder}/list > {folder}/list-cut", f": > {folder}/list-none",
        f"cp {folder}/list {folder}/list-whole", "for kind in whole cut none; do",
        f'  tessr system post-rewrite "$1" < {folder}/list-$kind > {folder}/$kind 2>&1; echo "exit $?" >> {folder}/$kind', "done", "")))
    return out


@pytest.mark.skipif(os.name == "nt", reason="a shell cuts the standard input")
@pytest.mark.parametrize("rewrite", ["rebase", "rebase-apply", "amend"])
@pytest.mark.parametrize("bytes_left", [20, 39, 40, 60, 81, 82, 100])
def test_a_list_cut_short_is_read_as_the_list_or_as_no_input(world, bytes_left, rewrite):
    # refs: AC-641, ADR-26.2.18, UGD-7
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
