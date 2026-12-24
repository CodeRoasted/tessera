"""A commit after a `git reset` is told what it moved, and is never stopped (ADR-6.2, ADR-26.2.18, AC-draft-0b0003-3): the
`pre-commit` hook reads in the reflog, by its ids alone, that the branch went back from a commit, and names each line of
that commit that is written again beside another section. Where nothing went back, not a word."""

from __future__ import annotations

import re
import shutil

import pytest

from support.rewritten import (BEFORE, CITING, DEC_1, NOTES, SHIFTED, STALE, UNHOOKED, Desk, desk, listing)

NOT_STOPPED = "tessr: the commit is not stopped, and no later check repeats this: settle it before you push"
LEFT = "which you left"
BETA = "Beta is DEC-1.2.\n"


def left(old: str, at: str = "notes.md:1:10", address: str = "DEC-1.1", meaning: str = "Alpha.", now: str = "New.") -> str:
    return (f'tessr: notice[rewrite]: {at}: {address} cited "{meaning}" in {old[:12]}, {LEFT}, and cites "{now}" in this '
            "commit")


def choice(meaning: str = "Alpha.", repair: str = "write DEC-1.2", now: str = "New.") -> str:
    """The `next:` of one line: what to write in it, never a command, which would take the lines of the other parts too."""
    return f'  next: if you meant "{meaning}": {repair}; if you meant "{now}": nothing to do'


def assert_told(lines: list[str], old: str) -> None:
    """The hook says the first fixture's line, its choice, one Anchor's line, and that the commit is made."""
    assert lines[:2] == [left(old), choice()], lines
    assert len(lines) == 4 and re.match(r"tessr: notice\[anchor\]: DEC-1\.[12] is a position in a list, ", lines[2]) \
        and lines[3] == NOT_STOPPED, lines


def on_topic(world, *commits: dict[str, str | None]) -> tuple[Desk, str]:
    """`topic`, checked out over the unchanged `main`; O holds the first fixture's `notes.md`, the last of `commits`."""
    here = desk(world)
    return here, here.topic(*commits, {NOTES: CITING})


def written_again(here: Desk, files: dict[str, str | None] | None = None, code: int = 0) -> list[str]:
    """What the hook says of the commit of the line beside the item inserted above."""
    here.write(files if files is not None else {NOTES: CITING, DEC_1: SHIFTED})
    here.must("add", "-A")
    return here.said("commit", "-m", "again", code=code)


# -- told, and never stopped ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("then", [{NOTES: "Alpha is DEC-1.2.\n"}, {"more.md": "More.\n"}], ids=["repaired", "kept"])
def test_the_commit_after_a_reset_is_made_and_told_once_with_its_repair(world, then):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    here, old = on_topic(world)
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    staged = here.must("write-tree")
    assert here.check_lines("--tree", "staged") == [], "`check` answers for the tree, never for what the clone did"
    lines = here.said("commit", "-m", "again")
    assert here.must("rev-parse", "HEAD^{tree}") == staged and here.at("HEAD~1") == here.at("main"), "made in one attempt"
    assert_told(lines, old)
    assert here.verdict("--tree", "HEAD") == [] and here.told(old) == [STALE]
    assert written_again(here, then) == []
    assert here.told(old) == ([] if NOTES in then else [STALE])


def test_work_cut_into_two_commits_is_told_by_the_commit_that_writes_each_line(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here = desk(world)
    old = here.topic({NOTES: CITING}, {"beta.md": BETA})
    here.must("reset", "-q", "HEAD~2")
    here.write({DEC_1: SHIFTED})
    here.must("add", NOTES, DEC_1)
    assert_told(here.said("commit", "-m", "the first part"), old)
    here.must("add", "beta.md")
    lines = here.said("commit", "-m", "the second part")
    assert lines == [left(old, "beta.md:1:9", "DEC-1.2", "Beta.", "Alpha."), choice("Beta.", "write DEC-1.3", "Alpha."),
                     lines[2], NOT_STOPPED] and "notice[anchor]" in lines[2], "the line of this part, and it alone"
    assert written_again(here, {"more.md": "More.\n"}) == []


def test_two_lines_of_one_commit_are_each_told_with_a_choice_of_their_own(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Each is written or kept by itself: no word says that a choice takes both."""
    here = desk(world)
    old = here.topic({NOTES: CITING, "beta.md": BETA})
    here.must("reset", "-q", "HEAD~")
    lines = written_again(here, {DEC_1: SHIFTED})
    assert sorted(zip(lines[:4:2], lines[1:4:2])) == [
        (left(old, "beta.md:1:9", "DEC-1.2", "Beta.", "Alpha."), choice("Beta.", "write DEC-1.3", "Alpha.")),
        (left(old), choice())], lines
    assert lines[4:] == [lines[4], NOT_STOPPED] and "notice[anchor]" in lines[4], lines


def test_a_line_whose_section_was_dropped_is_told_to_be_corrected_or_removed(world):
    # refs: ADR-6.2, ADR-26.2.24.7
    here, old = on_topic(world, {"use.md": CITING})
    here.must("reset", "-q", "--hard", "HEAD~")
    here.write({DEC_1: listing("New.", "Beta.")})
    ended = here.tessr("fix", "renumber", "DEC-1.1=-")
    assert ended.code == 0, ended.out + ended.err
    lines = written_again(here, {NOTES: CITING, "use.md": "Nothing is cited.\n"})
    assert lines[:2] == [left(old), choice(repair="correct or remove the citation")] and lines[-1] == NOT_STOPPED, lines


@pytest.mark.parametrize("acts", [
    [("reset", "-q", "HEAD~"), ("reset", "-q", "HEAD~")],
    [("reset", "-q", "--soft", "HEAD~2"), ("reset", "-q")],
    [("reset", "-q", "--hard", "HEAD~2")],
    [("reset", "-q", "HEAD~2"), ("switch", "-q", "-c", "new")],
    [("reset", "-q", "HEAD~2"), ("gc", "-q")],
    [("reset", "-q", "HEAD~2"), ("update-ref", "ORIG_HEAD", "main")],
], ids=["twice", "then-unstaged", "hard", "then-a-new-branch", "then-gc", "orig-head-elsewhere"])
def test_however_the_branch_went_back_the_line_is_told(world, acts):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = on_topic(world, {"other.md": "Not cited.\n"})
    for act in acts:
        assert here.said(*act) == []
    assert_told(written_again(here), old)


def test_a_reset_whose_entry_says_something_else_is_told(world):
    # refs: ADR-6.2, ADR-26.2.18
    here, old = on_topic(world)
    here.env["GIT_REFLOG_ACTION"] = "moving along"
    here.must("reset", "-q", "HEAD~")
    del here.env["GIT_REFLOG_ACTION"]
    assert "moving along" in here.must("reflog", "-1") and "reset" not in here.must("reflog", "-1")
    assert_told(written_again(here), old)


def test_a_switch_whose_entry_says_that_it_is_a_reset_is_not_told(world):
    # refs: ADR-6.2, ADR-26.2.18
    """Beside the test above: neither reads the words."""
    here, _ = on_topic(world)
    here.env["GIT_REFLOG_ACTION"] = "reset: moving to HEAD~"
    here.must("checkout", "-q", "main")
    del here.env["GIT_REFLOG_ACTION"]
    assert "reset" in here.must("reflog", "-1")
    assert written_again(here) == []


def test_a_reset_in_a_linked_worktree_is_read_in_its_own_reflog(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = on_topic(world)
    here.must("switch", "-q", "main")
    main = here.repo
    here.repo = main.parent / "beside"
    here.must("worktree", "add", "-q", str(here.repo), "topic", cwd=main)
    world.clones.append(here.repo)
    here.must("reset", "-q", "HEAD~")
    assert_told(written_again(here), old)


def test_a_commit_refused_for_something_else_does_not_say_that_it_is_not_stopped(world):
    # refs: ADR-6.2, ADR-26.2.18
    here, old = on_topic(world)
    here.must("reset", "-q", "HEAD~")
    before = here.at()
    lines = written_again(here, {NOTES: CITING, DEC_1: SHIFTED, "other.md": "See DEC-9.\n"}, code=1)
    assert here.at() == before and "error[E-CITE-UNKNOWN]: other.md:1:5: " in lines[0], lines
    assert left(old) in lines and lines.index(left(old)) > 1, f"the notice stands after the findings: {lines}"
    assert NOT_STOPPED not in lines, lines
    here.write({"other.md": "See DEC-2.\n"})
    here.must("add", "-A")
    assert_told(here.said("commit", "-m", "again"), old)


# -- nothing was moved ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("files", [
    {NOTES: CITING, DEC_1: BEFORE},
    {NOTES: "Alpha is DEC-1.2.\n", DEC_1: SHIFTED},
    {NOTES: "The first is DEC-1.1.\n", DEC_1: SHIFTED},
], ids=["nothing-inserted", "corrected", "reworded"])
def test_a_line_that_moved_nothing_or_is_new_writing_is_not_told(world, files):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Then the line itself, written over it, is told: the reset is still known."""
    here, old = on_topic(world)
    here.must("reset", "-q", "HEAD~")
    assert written_again(here, files) == []
    here.must("reset", "-q", "--hard", old)
    here.must("reset", "-q", "HEAD~")
    assert_told(written_again(here), old)


# -- nothing went back ---------------------------------------------------------------------------------------------------------------

def _switched(here: Desk) -> None:
    here.must("switch", "-q", "main")


def _switched_and_unstaged(here: Desk) -> None:
    here.must("switch", "-q", "main")
    here.write({NOTES: CITING, DEC_1: SHIFTED})
    here.must("add", "-A")
    here.must("reset", "-q")


def _pulled(here: Desk) -> None:
    """`main` in the clone is one commit, then two, behind the remote's."""
    here.must("switch", "-q", "main")
    here.land({"a.md": "One.\n"}, {"a.md": "Two.\n"})
    here.must("switch", "-q", "-c", "work", "main~2")
    here.must("branch", "-q", "--set-upstream-to=origin/main")
    here.must("pull", "-q", "--ff-only")


def _fast_forwarded(here: Desk) -> None:
    here.must("switch", "-q", "main")
    here.topic({"a.md": "One.\n"}, name="ahead")
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--ff-only", "ahead")


def _undone(here: Desk) -> None:
    """The reset is taken back, and the line written again on a branch of its own, begun from `main` by a switch."""
    old = here.at()
    here.must("reset", "-q", "--soft", "HEAD~")
    here.must("reset", "-q", "--soft", old)
    here.must("switch", "-q", "-c", "own", "main")


def _reset_then_main(here: Desk) -> None:
    """The branch goes back by one commit of two, then `main`, an older ancestor, is checked out."""
    here.must("reset", "-q", "--hard", "HEAD~")
    assert here.at() != here.at("main")
    here.must("switch", "-q", "main")


def _reset_then_rebased(here: Desk) -> None:
    here.must("reset", "-q", "--hard", "HEAD~")
    here.land({"a.md": "One.\n"}, {"a.md": "Two.\n"})
    here.must(*UNHOOKED, "rebase", "-q", "main")


def _detached(here: Desk) -> None:
    here.must("switch", "-q", "--detach")
    here.must("reset", "-q", "--hard", "HEAD~")


@pytest.mark.parametrize("act", [_switched, _switched_and_unstaged, _pulled, _fast_forwarded, _undone, _reset_then_main,
                                 _reset_then_rebased, _detached], ids=lambda act: act.__name__.strip("_"))
def test_where_the_branch_did_not_go_back_from_the_line_nothing_is_told(world, act):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Then the same line after a reset of the branch it is written on, which is told."""
    here, _ = on_topic(world, {"other.md": "Not cited.\n"})
    act(here)
    assert written_again(here) == []
    assert here.must("log", "-1", "--format=%s") == "again"
    here.must("switch", "-q", "-c", "control", "main")
    here.write({DEC_1: BEFORE})
    if here.must("status", "--porcelain"):
        here.commit({}, "the list as it was")
    if (here.repo / NOTES).exists():
        here.commit({NOTES: "Nothing.\n"}, "no line yet")
    old = here.commit({NOTES: CITING}, "the line")
    here.must("reset", "-q", "HEAD~")
    assert written_again(here)[:1] == [left(old)]


def test_a_clone_that_keeps_no_reflog_is_told_nothing_and_the_command_asks(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, UGD-8.3
    here = desk(world)
    here.must("config", "core.logAllRefUpdates", "false")
    shutil.rmtree(here.repo / ".git/logs")
    old = here.topic({NOTES: CITING})
    here.must("reset", "-q", "HEAD~")
    assert written_again(here) == []
    assert here.told(old) == [STALE]


@pytest.mark.parametrize("command", [("merge", "--no-ff", "--no-commit", "side"), ("merge", "--squash", "side")],
                         ids=["merge", "squash"])
def test_while_a_merge_or_a_squash_is_in_progress_the_reset_is_not_told(world, command):
    # refs: ADR-6.2
    here, old = on_topic(world)
    here.topic({"side.md": "Not cited.\n"}, name="side")
    here.must("switch", "-q", "topic")
    here.must("reset", "-q", "--hard", "HEAD~")
    here.must(*command)
    assert not any(LEFT in line for line in written_again(here))
    assert here.told(old) == [STALE]


def test_a_branch_moved_by_hand_never_stops_the_commit_and_what_is_said_is_true(world):
    # refs: ADR-6.2, AC-draft-0b0003-3
    here, old = on_topic(world)
    here.must("switch", "-q", "main")
    here.must("branch", "-f", "topic", "main")
    lines = written_again(here)
    assert here.must("log", "-1", "--format=%s") == "again"
    assert [line for line in lines if "notice[rewrite]" in line] in ([], [left(old)]), lines


def test_a_switch_to_main_after_a_reset_to_its_very_commit_is_told_and_stops_nothing(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Git's ids are those of a commit after the reset; where `main` is older, nothing is told (above)."""
    here, old = on_topic(world)
    here.must("reset", "-q", "--hard", "HEAD~")
    assert here.at() == here.at("main")
    here.must("switch", "-q", "main")
    assert_told(written_again(here), old)
    assert here.must("log", "-1", "--format=%s") == "again"


def test_an_amend_that_writes_the_line_after_a_reset_is_told_and_a_later_one_is_not(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = on_topic(world, {"other.md": "Not cited.\n"})
    here.must("reset", "-q", "HEAD~")
    for files, told in (({NOTES: CITING, DEC_1: SHIFTED}, True), ({"more.md": "More.\n"}, False)):
        here.write(files)
        here.must("add", "-A")
        before = here.at()
        lines = here.said("commit", "--amend", "--no-edit")
        assert here.at() != before and here.at("HEAD~1") == here.at("main"), "amended in one attempt"
        if told:
            assert_told(lines, old)
        else:
            assert lines == []


def test_a_reset_inside_an_interactive_rebase_is_told_by_no_commit_of_it(world):
    # refs: ADR-6.2, ADR-26.2.18
    """The rebase itself tells the line at its end, once."""
    here, old = on_topic(world, {"other.md": "Not cited.\n"})
    before = here.at("main")
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR="sed -i.bak -e '2s/^pick/edit/'")
    here.must("rebase", "-q", "-i", before)
    here.must("reset", "-q", "HEAD~")
    assert not any(LEFT in line for line in written_again(here))
    lines = here.said("rebase", "--continue")
    assert sum("E-CITE-STALE" in line for line in lines) == 1 and f"your rebase of {old[:12]}" in lines[0], lines


def test_an_item_reworded_beside_the_line_is_told_to_be_given_its_new_address(world):
    # refs: ADR-6.2, ADR-26.2.24.7
    here, old = on_topic(world)
    here.must("reset", "-q", "HEAD~")
    lines = written_again(here, {NOTES: CITING, DEC_1: listing("Alpha, at last.", "Beta.")})
    assert lines[:2] == [left(old, now="Alpha, at last."),
                         choice(repair="write its new address", now="Alpha, at last.")], lines
