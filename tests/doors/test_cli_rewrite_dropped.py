"""What git's `post-rewrite` hook says of a line that a rebase brings back (ADR-6.2, ADR-26.2.18, AC-draft-0b0003-2): a
correction lost with the merge or the commit that held it, a colleague's branch merged into the work, and the old tip that
git kept, named whatever the list of rewritten commits leaves out. The rule itself: test_check_was_dropped.py."""

from __future__ import annotations

import pytest

from support.rewritten import (CITING, DEC_1, NOTES, SETTLE, SHIFTED, UNHOOKED, Desk, anchor, back, corrected, desk, dropping, either,
                               forked, many, moved, right_yet_refused, said, swapping)
from support.world import run_bounded, write_lf

RIGHT = "Alpha is DEC-1.2.\n"


def told(old: str) -> list[str]:
    return [moved("rebase", old), either(old), anchor(), f"tessr: the rebase is made, and {SETTLE}"]


@pytest.mark.parametrize("after", [(), ({"other.md": "Not cited.\n"},), ({"other.md": "Not cited.\n"}, {"last.md": "Last.\n"})],
                         ids=["the-merge-last", "one-commit-after", "two-commits-after"])
def test_a_correction_lost_with_its_merge_is_told_with_the_tip_the_branch_had(world, after):
    # refs: AC-draft-0b0003-2, ADR-6.2, ADR-26.2.18, UG-10.2
    here, old = corrected(world, after=after)
    lines = here.said("rebase", "--force-rebase", "main")
    assert here.read() == CITING
    assert lines == told(old)


def test_a_row_that_is_back_beside_a_new_one_is_said_by_the_hook_which_then_ends(world):
    # refs: ADR-6.2, ADR-26.2.18, UG-10.2
    """The notice alone: a rebase that gives no finding has no last line, and the next commit repeats nothing."""
    listed = "# Rules\n\n- DEC-1.1\n\nOne.\n\nTwo.\n\nThree.\n"
    right = listed.replace("DEC-1.1", "DEC-1.2")
    here, old = corrected(world, listed, right, after=({NOTES: right + "- DEC-1.3\n"},))
    lines = here.said("rebase", "--force-rebase", "main")
    assert here.read() == listed + "- DEC-1.3\n"
    assert lines == [*back(old, 2), anchor("DEC-1.1", 1)]
    here.write({"more.md": "More.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "more") == []


@pytest.mark.parametrize("last", [True, False], ids=["the-last", "not-the-last"])
def test_a_correction_whose_commit_the_author_drops_is_told_with_the_tip_the_branch_had(world, last):
    # refs: AC-draft-0b0003-2, ADR-6.2, ADR-26.2.18
    here, _ = forked(world)
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-edit", "main")
    old = here.commit({NOTES: RIGHT}, "the correction")
    if not last:
        old = here.commit({"other.md": "Not cited.\n"})
    dropping(here, "the correction")
    assert here.said("rebase", "-i", "main") == told(old)
    assert here.read() == CITING


def test_the_command_that_the_hook_prints_repairs_the_line_for_good(world):
    # refs: AC-draft-0b0003-1, AC-draft-0b0003-2
    here, _ = corrected(world)
    lines = here.said("rebase", "--force-rebase", "main")
    assert len(lines) == 4, f"the rebase says nothing of the line that is back: {lines}"
    command = lines[1].split('if you meant "Alpha.": ')[1].split("; ")[0]
    for _ in range(2):
        done = here.sh(command)
        assert done.returncode == 0 and here.read() == RIGHT, done.stdout + done.stderr
    here.must("add", "-A")
    assert here.said("commit", "-m", "the correction, again") == []
    assert here.said("rebase", "--force-rebase", "main") == [], "and the next rebase keeps it"


def test_an_old_work_that_cites_two_sections_on_the_line_is_said_and_the_hook_exits_0(world):
    # refs: AC-draft-0b0003-1, AC-draft-0b0003-2, ADR-6.2
    here = desk(world)
    old = here.topic({NOTES: "See DEC-1.2.\n"}, {NOTES: "See DEC-1.1.\n"}, {NOTES: "Nothing.\n"})
    here.land({DEC_1: SHIFTED})
    dropping(here, "topic 2")
    lines = here.said("rebase", "-i", "main")
    assert here.read() == "See DEC-1.1.\n"
    assert lines[0] == many(old) and not any("error[" in line or "is made" in line for line in lines), lines


def test_commits_put_in_another_order_are_told_of_the_right_line_that_check_refuses(world):
    # refs: AC-draft-0b0003-2, ADR-6.2
    here = desk(world)
    old = here.topic({DEC_1: SHIFTED}, {NOTES: RIGHT})
    before = here.at("HEAD~2")
    swapping(here)
    assert here.said("rebase", "-i", before) == right_yet_refused(old, "rebase")
    assert len(here.verdict("--tree", "HEAD")) == 1, "check refuses it"
    assert _run(here, "rebase", f"{old} {here.at()}\n").returncode == 0


# -- the old tip ---------------------------------------------------------------------------------------------------------------

def _run(here: Desk, word: str, listed: str):
    return run_bounded(["tessr", "system", "post-rewrite", word], cwd=here.repo, env=here.world.env,
                       input=listed.encode("utf-8"), capture_output=True)


def test_a_later_tip_in_orig_head_does_not_take_the_place_of_the_one_the_rebase_kept(world):
    # refs: ADR-26.2.18
    """While the rebase waits for the author, `ORIG_HEAD` is moved to a commit that holds the whole list too."""
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING}, {"other.md": "One, of the branch.\n"})
    later = here.commit({"later.md": "Later.\n"})
    here.must("reset", "-q", "--hard", old)
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    assert here.said("rebase", "main", code=1) == []
    here.must("update-ref", "ORIG_HEAD", later)
    here.write({"other.md": "One, of both.\n"})
    here.must("add", "-A")
    here.env["GIT_EDITOR"] = "true"
    assert here.said("rebase", "--continue") == told(old)


def test_a_kept_tip_that_does_not_hold_the_whole_list_is_not_used(world):
    # refs: ADR-26.2.18
    """Both of git's records name `main`, which holds none of the commits listed: the list alone tells the old tip."""
    here, old = forked(world)
    here.must(*UNHOOKED, "rebase", "-q", "main")
    other = here.at("main")
    here.must("update-ref", "ORIG_HEAD", other)
    (here.repo / ".git/rebase-merge").mkdir()
    write_lf(here.repo / ".git/rebase-merge/orig-head", other + "\n")
    done = _run(here, "rebase", f"{old} {here.at()}\n")
    assert said((done.stderr + b"\n" + done.stdout).decode("utf-8")) == told(old)


def test_a_branch_that_merged_a_colleagues_is_told_once_with_the_merge_as_its_tip(world):
    # refs: AC-draft-0b0003-2, ADR-6.2, ADR-26.2.18
    """The colleague's branch cites sections too: one finding for each line, however many branches hold it."""
    here = desk(world)
    here.topic({NOTES: CITING})
    here.topic({"side.md": "Beta is DEC-1.2.\n"}, name="side", start="topic")
    here.must("switch", "-q", "topic")
    here.commit({"other.md": "Not cited.\n"})
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-edit", "side")
    old = here.at()
    here.land({DEC_1: SHIFTED})
    lines = here.said("rebase", "main")
    assert [line for line in lines if "error[" in line] == [
        moved("rebase", old), moved("rebase", old, "side.md:1:9", "DEC-1.2", "Beta.", "DEC-1.3")]
    assert not any("notice[rewrite]: notes.md" in line for line in lines), lines
