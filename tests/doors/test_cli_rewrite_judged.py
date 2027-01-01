"""Counterexamples to the rule that no verdict on a Citation depends on the git operation that brought the work (ADR-6.2,
ADR-26.2.18): ordinary histories where a rebase or a squash said less than the merge, or where a printed line harmed, and
the operations that the criteria do not name."""

from __future__ import annotations

import re

import pytest

from support.rewritten import (BEFORE, CITING, DEC_1, NOTES, REGISTRIES, SETTLE, SHIFTED, SOME, STALE, Desk, anchor, desk,
                               either, every, forked, listing, moved, said, unchecked)
from support.world import write_lf

POST_REWRITE = ".git/hooks/post-rewrite"


# -- a branch that holds a merge -------------------------------------------------------------------------------------------

def _repaired_in_the_merge(world, *after: dict[str, str]):
    """`topic` cites Alpha, merges the `main` that inserted an item above it, and repairs its line in the merge commit
    itself; then the commits `after`. The desk, and the commit that wrote the line first."""
    here, first = forked(world)
    here.must("-c", "core.hooksPath=/dev/null", "merge", "-q", "--no-ff", "--no-commit", "main")
    here.write({NOTES: "Alpha is DEC-1.2.\n"})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-edit")
    assert here.verdict("--tree", "HEAD") == [], "the branch is right"
    for files in after:
        here.commit(files)
    return here, first


def test_a_repair_that_a_rebase_drops_with_the_merge_that_held_it_is_told(world):
    # refs: AC-641, ADR-6.2
    here, first = _repaired_in_the_merge(world)
    old = here.at()
    lines = here.said("rebase", "main")
    assert here.read() == CITING, "a flat rebase drops the merge, and the repair with it"
    assert old != first and lines[0] == moved("rebase", old), "the tip the branch had"


def test_the_same_with_one_more_commit_after_the_merge_is_told_too(world):
    # refs: AC-641, ADR-6.2
    here, _ = _repaired_in_the_merge(world, {"other.md": "Not cited.\n"})
    old = here.at()
    lines = here.said("rebase", "--force-rebase", "main")
    assert here.read() == CITING, "a flat rebase drops the merge, and the repair with it"
    assert lines[:2] == [moved("rebase", old), either(old)], lines


def _colleague(world):
    """`topic` cites Alpha, then merges the branch a colleague began from it; `main` inserts an item. The desk, and O."""
    here = desk(world)
    here.topic({NOTES: CITING})
    here.topic({"side.md": "Of a colleague.\n"}, name="side", start="topic")
    here.must("switch", "-q", "topic")
    here.commit({"other.md": "Not cited.\n"})
    here.must("merge", "-q", "--no-ff", "--no-verify", "--no-edit", "side")
    old = here.at()
    here.land({DEC_1: SHIFTED})
    return here, old


def test_a_branch_that_merged_a_colleagues_is_refused_when_it_is_squashed(world):
    # refs: AC-642, ADR-6.2
    here, old = _colleague(world)
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    assert here.said("commit", code=1) == [moved("squash", old), either(None), anchor()]


def test_a_branch_that_merged_a_colleagues_is_judged_when_it_is_rebased(world):
    # refs: AC-640, AC-641, ADR-6.2
    here, old = _colleague(world)
    lines = here.said("rebase", "main")
    assert here.told(old) == [STALE], "told the tip the branch had, check finds it"
    assert lines == [moved("rebase", old), either(old), anchor(), f"tessr: the rebase is made, and {SETTLE}"]


# -- the author who means the new section ----------------------------------------------------------------------------------

def test_the_new_section_at_an_address_whose_old_one_was_dropped_can_be_meant(world):
    # refs: AC-642, ADR-6.2, ADR-26.2.24.7
    here = desk(world)
    here.commit({"use.md": CITING})
    here.topic({NOTES: "- DEC-1.1\n"})
    here.must("switch", "-q", "main")
    here.write({DEC_1: listing("New.", "Beta.")})
    dropped = here.tessr("fix", "renumber", "DEC-1.1=-")
    assert dropped.code == 0, dropped.out + dropped.err
    here.land({"use.md": "Nothing is cited.\n"})
    here.must("merge", "-q", "--squash", "topic")
    assert here.git("commit", "--no-edit").returncode == 1, "the squash is asked about"
    done = here.keep()
    assert done.returncode == 0, done.stdout + done.stderr


# -- a printed line that harms -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("after", [
    pytest.param(listing("Alpha.", "Beta.", "Gamma."), id="nothing-moved"), pytest.param(SHIFTED, id="moved")])
def test_the_line_printed_for_a_projects_own_hook_leaves_that_hook_its_input(world, after):
    # refs: ADR-26.2.18
    here, old = forked(world, after=after)
    write_lf(here.repo / POST_REWRITE, "#!/bin/sh\ncat > .git/theirs\n")
    (here.repo / POST_REWRITE).chmod(0o755)
    printed = here.tessr("setup", "hooks").out
    line = next(line for line in printed.splitlines() if '"tessr system post-rewrite' in line)
    gate = line[line.index('"tessr system') + 1:line.rindex('"')]
    write_lf(here.repo / POST_REWRITE, f"#!/bin/sh\n{gate}\ncat > .git/theirs\n")
    here.must("rebase", "main")
    theirs = here.repo / ".git/theirs"
    assert theirs.is_file() and theirs.read_text("utf-8").split() == [old, here.at()]


# -- what is said ------------------------------------------------------------------------------------------------------------

def test_a_hook_that_cannot_reach_its_engine_names_the_command_that_asks_again(world):
    # refs: AC-641, ADR-26.2.18
    here, old = forked(world)
    assert here.tessr("system", "engine", "stop").code == 0
    folder, aside = here.repo / ".git/tessera", here.repo / ".git/tessera.aside"
    folder.rename(aside)
    write_lf(folder, "A file where the engine's folder goes.\n")
    try:
        lines = here.said("rebase", "main")
    finally:
        folder.unlink()
        aside.rename(folder)
    assert lines and "error[" in lines[0], lines
    assert lines[-1] == unchecked(old), lines


def test_a_cherry_pick_of_a_squash_is_not_called_a_squash_kept_as_written(world):
    # refs: AC-642, ADR-6.2
    here = desk(world)
    here.topic({NOTES: CITING, "other.md": "One.\n"})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    here.must("commit", "-q", "--no-edit")
    squash = here.at()
    here.must("switch", "-q", "-c", "release", "HEAD~1")
    here.commit({DEC_1: SHIFTED, "other.md": "Two.\n"})
    assert here.git("cherry-pick", squash).returncode == 1, "other.md conflicts"
    here.write({"other.md": "Both.\n"})
    here.must("add", "-A")
    assert not any("notice[squash]" in line for line in here.check_lines("--tree", "staged"))


# -- operations the criteria do not name --------------------------------------------------------------------------------------

def test_a_stack_rebased_at_once_and_a_branch_that_merged_main_are_told_whole(world):
    # refs: AC-641
    here = desk(world)
    here.topic({NOTES: CITING}, name="low")
    here.land({"other.md": "Of main.\n"})
    here.must("merge", "-q", "--no-verify", "--no-edit", "main")
    old = here.topic({"high.md": "Also DEC-1.1.\n"}, name="high", start="low")
    here.land({DEC_1: SHIFTED})
    assert here.said("rebase", "--update-refs", "main") == [
        moved("rebase", old, at="high.md:1:6"), every(old, "DEC-1.1", "New."),
        moved("rebase", old), every(old, "DEC-1.1", "New."), SOME, anchor(),
        "tessr: the rebase is made, and no later check repeats this: settle it before you push"]


@pytest.mark.parametrize("script", ["exit 3\n", "kill -9 $$\n"], ids=["fails", "killed"])
def test_a_hook_that_fails_leaves_the_rebase_whole(world, script):
    # refs: ADR-26.2.18
    here, _ = forked(world)
    write_lf(here.repo / POST_REWRITE, f"#!/bin/sh\n{script}")
    done = here.git("rebase", "main")
    assert done.returncode == 0 and said(done.stdout + done.stderr) == []
    assert here.must("branch", "--show-current") == "topic" and here.must("status", "--porcelain") == ""
    assert here.at("HEAD~1") == here.at("main") and not (here.repo / ".git/rebase-merge").exists()


def test_one_line_that_two_branches_wrote_with_two_meanings_is_told_by_neither(world):
    # refs: AC-642, ADR-6.2
    """`early` cites Alpha and `late`, begun once New stood above it, cites New: the two files are the same bytes."""
    here = desk(world)
    early = here.topic({NOTES: CITING}, name="early")
    here.land({DEC_1: SHIFTED})
    late = here.topic({NOTES: CITING}, name="late")
    here.must("switch", "-q", "main")
    here.land({DEC_1: listing("Newer.", "New.", "Alpha.", "Beta.")})
    assert here.git("merge", "--squash", "early", "late").returncode == 0
    lines = here.said("commit", "--no-edit")
    assert lines[0] == ("tessr: notice[rewrite]: notes.md: 1 line alike is not checked: two of the squashed branches hold "
                        "such lines")
    assert lines[2:] == [anchor("DEC-1.1")] and all(f"git diff {tip[:12]} -- " in lines[1] for tip in (early, late)), lines


def test_a_line_written_by_hand_in_a_merge_is_the_authors_whatever_squash_text_is_left(world):
    # refs: AC-642, ADR-6.2
    """During a merge no `SQUASH_MSG` is read: the line `topic` holds, written again in the merge of another branch."""
    here, old = forked(world)
    here.topic({"side.md": "Not cited.\n"}, name="side", start="main~1")
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    path = here.repo / here.must("rev-parse", "--git-path", "SQUASH_MSG")
    text = path.read_text("utf-8")
    assert here.verdict("--tree", "staged") == [STALE], "with no merge in progress"
    here.must("reset", "-q", "--hard")
    here.must("merge", "-q", "--no-ff", "--no-commit", "side")
    here.write({NOTES: CITING})
    here.must("add", "-A")
    write_lf(path, text)
    assert here.verdict("--tree", "staged") == []


def test_a_merge_amended_is_judged_for_the_line_the_merge_itself_wrote(world):
    # refs: AC-641, ADR-6.2
    here = desk(world)
    here.topic({"side.md": "Not cited.\n"}, name="side")
    here.topic({"other.md": "Not cited.\n"})
    here.must("merge", "-q", "--no-ff", "--no-commit", "side")
    here.write({NOTES: CITING})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--no-edit")
    old = here.at()
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-verify", "--no-edit") == [
        moved("amend", old), either(old), anchor(),
        "tessr: the amend is made, and no later check repeats this: settle it before you push"]


def test_a_rebase_that_keeps_its_merges_is_told_of_the_line_a_merged_branch_wrote(world):
    # refs: AC-640, AC-641, ADR-6.2
    here = desk(world)
    here.topic({"other.md": "Not cited.\n"})
    here.topic({"side.md": CITING}, name="side", start="main")
    here.must("switch", "-q", "topic")
    here.must("merge", "-q", "--no-ff", "--no-verify", "--no-edit", "side")
    old = here.at()
    here.land({DEC_1: SHIFTED})
    assert here.said("rebase", "--rebase-merges", "main")[0] == moved("rebase", old, at="side.md:1:10")
    assert here.told(old) == [("E-CITE-STALE", "side.md:1:10", "DEC-1.2", "DEC-1.1")]


def test_a_document_of_a_squash_taken_out_of_the_index_is_judged_as_the_squashs(world):
    # refs: ADR-6.2, UGD-8.3
    """The working tree's scope holds a registry's documents that git does not track yet (UGD-7.1)."""
    here, document = desk(world), "docs/dec/DEC-7.md"
    here.topic({document: f"# DEC-7 — Of the branch\n\n{CITING}"})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    here.must("reset", "-q", "--", ".")
    assert here.must("status", "--porcelain") == f"?? {document}"
    assert ("E-CITE-STALE", f"{document}:3:10", "DEC-1.2", "DEC-1.1") in here.verdict()


def test_a_finding_that_every_check_gives_is_not_repeated_by_the_hook(world):
    # refs: AC-641, ADR-26.2.18
    """The branch itself moves the item and leaves its line, past the hook."""
    here = desk(world)
    here.topic({NOTES: CITING}, {DEC_1: SHIFTED})
    here.land({"other.md": "Not cited.\n"})
    assert here.said("rebase", "main") == []
    assert here.verdict("--tree", "HEAD") == [STALE], "and check gives it"


LETTERS = ("Alpha.", "Beta.", "Gamma.", "Delta.", "Epsilon.", "Zeta.")


@pytest.mark.parametrize("half, right", [(0, "Epsilon is DEC-1.7.\n"), (1, "Epsilon is DEC-1.6.\n")], ids=["old", "new"])
def test_each_half_of_the_choice_is_a_command_where_the_branch_moved_the_items_again(world, half, right):
    # refs: AC-641, ADR-26.2.24.7
    """The line cites the fifth item; `main` puts New there, and the branch, after its line, an item above all of them. So
    the line is wrong for either meaning, and each half, run as printed, writes the address of its own item."""
    here = desk(world)
    here.commit({DEC_1: listing(*LETTERS)})
    old = here.topic({NOTES: "Epsilon is DEC-1.5.\n"}, {DEC_1: listing("Top.", *LETTERS)})
    here.land({DEC_1: listing(*LETTERS[:4], "New.", *LETTERS[4:])})
    lines = here.said("rebase", "main")
    choice = re.fullmatch(r'  next: if you meant "Epsilon\.": (tessr .+); if you meant "New\.": (tessr .+)', lines[1])
    assert "expected DEC-1.7, found DEC-1.5" in lines[0] and choice, lines
    assert here.sh(choice[half + 1]).returncode == 0 and here.read() == right
    here.commit({})
    assert here.verdict("--tree", "HEAD") == [] and here.told(old) == []


def _bare_desk(world, files: dict[str, str]) -> Desk:
    """A clone of a remote whose `main` holds `files` in one commit, no Ledger nor hook yet."""
    repo, remote = world.repo("own/repo"), world.bare("own/origin.git")
    here = Desk(world, repo, remote)
    here.must("remote", "add", "origin", str(remote))
    here.commit(files)
    here.must("push", "-q", "-u", "origin", "main")
    world.record_default(repo, remote)
    return here


def _adopted(here: Desk, registries: str) -> None:
    """`main` declares `registries`, adopts its documents, and holds the hooks."""
    here.world.write_config(here.repo, registries)
    here.commit({})
    here.must("push", "-q", "origin", "main")
    for argv in (("setup", "converge"), ("adopt", "docs/dec"), ("setup", "hooks")):
        done = here.tessr(*argv)
        assert done.code == 0, done.out + done.err
    here.commit({"other.md": "Not cited.\n"})
    here.must("push", "-q", "origin", "main")


def test_beside_a_second_document_of_a_number_the_way_through_is_to_settle_it(world):
    # refs: AC-642, ADR-6.2, ADR-26.2.24.7
    here = _bare_desk(world, {"docs/dec/DEC-1-rules.md": BEFORE})
    _adopted(here, REGISTRIES + 'file_name = "{PREFIX}-{n}-{title}.md"\n')
    old = here.topic({NOTES: CITING, "docs/dec/DEC-1-other.md": listing("Else.", title="Other")})
    here.land({"docs/dec/DEC-1-rules.md": SHIFTED})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    lines = here.said("commit", "--no-edit", code=1)
    assert lines[lines.index(moved("squash", old)) + 1] == (
        '  next: if you meant "Alpha.": tessr fix; if you meant "New.": settle the finding of DEC-1 first, then commit again')
    assert not any("SQUASH_MSG" in line for line in lines), lines


def test_a_line_older_than_the_adoption_gets_the_verdict_of_the_merge(world):
    # refs: AC-640, ADR-6.2
    """The branch began before the repository used Tessera, and `main` inserted an item before it adopted the document."""
    here = _bare_desk(world, {DEC_1: BEFORE})
    old = here.topic({NOTES: CITING})
    here.must("switch", "-q", "main")
    here.commit({DEC_1: SHIFTED})
    _adopted(here, REGISTRIES)
    merge = here.verdict("--tree", here.merged(old))
    here.must("switch", "-q", "topic")
    assert here.said("rebase", "main") == []
    assert here.told(old) == merge == []


def test_an_amend_inside_a_rebase_that_applies_patches_waits_for_its_end(world):
    # refs: AC-641
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING}, {"other.md": "One, of the branch.\n"})
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    assert here.said("rebase", "--apply", "main", code=1) == []
    here.write({"other.md": "One, of both.\n", DEC_1: listing("Newer.", "New.", "Alpha.", "Beta.")})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-verify", "--no-edit") == [], "a step of the rebase"
    assert here.said("rebase", "--skip")[0] == moved("rebase", old, to="DEC-1.3")


def test_an_amend_that_takes_the_insertion_back_is_told_of_the_line_written_beside_it(world):
    # refs: AC-641, ADR-26.2.18
    """The old commit alone changed the document: the amended one holds the line and no change of the list."""
    here = desk(world)
    old = here.topic({DEC_1: SHIFTED, NOTES: "Alpha is DEC-1.2.\n"})
    here.write({DEC_1: BEFORE})
    here.must("add", "-A")
    lines = here.said("commit", "--amend", "--no-verify", "--no-edit")
    assert lines[:2] == [moved("amend", old, address="DEC-1.2", to="DEC-1.1"), either(old, now="Beta.")]


def test_a_flat_rebase_of_two_merged_branches_is_told_of_the_lines_of_both(world):
    # refs: AC-641, ADR-6.2
    """Git lists no merge commit among the rewritten ones, and the old tip is that merge."""
    here = desk(world)
    here.topic({"side.md": CITING}, name="side")
    here.topic({NOTES: CITING})
    here.must("merge", "-q", "--no-ff", "--no-verify", "--no-edit", "side")
    old = here.at()
    here.land({DEC_1: SHIFTED})
    lines = here.said("rebase", "main")
    assert lines == [moved("rebase", old), every(old, "DEC-1.1", "New."), moved("rebase", old, at="side.md:1:10"),
                     every(old, "DEC-1.1", "New."), SOME, anchor(), f"tessr: the rebase is made, and {SETTLE}"], lines


def test_a_line_committed_again_inside_an_interactive_rebase_is_told_once_at_its_end(world):
    # refs: AC-641, ADR-6.2, ADR-26.2.18
    here = desk(world)
    old = here.topic({"other.md": "Not cited.\n"}, {NOTES: CITING})
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR="sed -i.bak -e '2s/^pick/edit/'")
    here.must("rebase", "-q", "-i", here.at("main"))
    here.must("reset", "-q", "HEAD~")
    here.write({NOTES: CITING, DEC_1: SHIFTED})
    here.must("add", "-A")
    here.must("commit", "-q", "-m", "again")
    lines = here.said("rebase", "--continue")
    assert sum("E-CITE-STALE" in line for line in lines) == 1 and f"your rebase of {old[:12]}" in lines[0], lines


# -- two rows alike, of which the amended commit wrote one -------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "told the old tip, the check judges the row that the amended commit wrote, and reads the other in the amended commit, where "
    "the two rows read as each other's repair: the hook names one row, and its repair leaves the other wrong, every check green"))
def test_the_repair_printed_after_an_amend_leaves_no_row_beside_it_wrong_and_unsaid(world):
    # refs: AC-641, ADR-6.2
    """The rows mean Beta and Delta. Gamma goes; Delta's row is corrected in the next commit, and that commit is amended, past the
    hook, with Beta and Delta exchanged: both rows are wrong."""
    here = desk(world)
    rows = "# Rules\n\n- DEC-1.2\n- DEC-1.{}\n".format
    here.topic({DEC_1: listing("Alpha.", "Beta.", "Gamma.", "Delta."), NOTES: rows(4)})
    here.commit({DEC_1: listing("Alpha.", "Beta.", "Delta.")})
    here.commit({NOTES: rows(3)})
    if here.verdict("--tree", "HEAD"):
        raise RuntimeError("the premise: both rows are right, and nothing is asked")
    old = here.at()
    here.write({DEC_1: listing("Alpha.", "Delta.", "Beta.")})
    here.must("add", "-A")
    printed = here.said("commit", "--amend", "--no-verify", "--no-edit")
    here.tessr("fix", "--was", old)
    unsaid = here.read() != "# Rules\n\n- DEC-1.3\n- DEC-1.2\n" and not here.verdict() and not here.verdict("--was", old)
    assert any(f"{NOTES}:3:" in line for line in printed) or not unsaid, f"{here.read()}, after {printed}"
