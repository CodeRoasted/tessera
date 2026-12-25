"""What git drops when it writes a work again (ADR-6.2, AC-draft-0b0003-1): a correction made in a merge commit, or in a
commit that `git rebase -i` leaves out, is undone, and the line is back as an earlier commit wrote it. `check --was <O>`
says so, `fix --was <O>` repairs it once, and where the old commits cited two sections on that line nothing is guessed.
What the hook prints of the same histories: test_cli_rewrite_dropped.py."""

from __future__ import annotations

import pytest

from support.rewritten import (BEFORE, CITING, DEC_1, DEC_2, NOTES, ROWS, ROWS_STALE, SCOPE, SHIFTED, STALE, UNHOOKED, alike,
                               anchor, back, corrected, desk, dropping, either, forked, listing, many, moved, replayed_flat,
                               right_yet_refused, swapping)

RIGHT = "Alpha is DEC-1.2.\n"
RIGHT_ROWS = "- DEC-1.2\n- DEC-1.3\n"
TWICE = listing("Newer.", "New.", "Alpha.", "Beta.")
BODY = "# Notes\n\nOne line.\nAnother line.\nA third line.\nA fourth line.\n\n"


def repaired_once(here, old: str, right: str, path: str = NOTES) -> None:
    """The repair writes `right`; run again, and once more after the commit, it writes nothing."""
    for after in ("the first run", "the second run", "a run after the commit"):
        if after == "a run after the commit":
            here.commit({}, "the repair")
        done = here.tessr("fix", "--was", old)
        assert done.code in (0, 1) and "error[E-CLI" not in done.err, done.out + done.err
        assert here.read(path) == right, after
    assert here.must("status", "--porcelain") == ""


def not_judged(here, old: str, count: int = 1) -> None:
    """No finding, the notice of the works that cite two sections, and a repair that writes nothing."""
    assert here.told(old) == []
    assert here.check_lines("--tree", "HEAD", "--was", old)[:1] == [many(old, count)]
    held = here.read()
    here.tessr("fix", "--was", old)
    assert here.read() == held


# -- a correction that git drops -----------------------------------------------------------------------------------------------

def test_a_correction_made_in_a_merge_that_the_rebase_drops_is_found_and_repaired_once(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = corrected(world)
    assert here.verdict("--tree", "HEAD") == [], "the branch is right"
    replayed_flat(here)
    assert here.read() == CITING and here.verdict("--tree", "HEAD") == [], "the line is back, and every check is green"
    assert here.check_lines("--tree", "HEAD", "--was", old, code=1) == [moved("rewrite", old), either(old)]
    repaired_once(here, old, RIGHT)
    assert here.told(old) == []


@pytest.mark.parametrize("after", [(), ({"other.md": "Not cited.\n"},)], ids=["the-last", "not-the-last"])
def test_a_correction_in_a_commit_of_its_own_that_the_author_drops_is_found(world, after):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, _ = forked(world)
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-edit", "main")
    here.commit({NOTES: RIGHT}, "the correction")
    for files in after:
        here.commit(files, "one more")
    old = here.at()
    assert here.verdict("--tree", "HEAD") == []
    dropping(here, "the correction")
    here.must(*UNHOOKED, "rebase", "-i", "main")
    assert here.read() == CITING
    assert here.told(old) == [STALE]
    repaired_once(here, old, RIGHT)


@pytest.mark.parametrize("merged, beside", [
    ("The first rule, Alpha, is DEC-1.2.\n", {}),
    ("Nothing is cited.\n", {"moved.md": RIGHT}),
    ("Nothing is cited.\n", {}),
    (None, {}),
], ids=["reworded", "in-another-file", "removed", "the-file-removed"])
def test_the_merge_that_also_changed_the_line_hides_nothing(world, merged, beside):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = corrected(world, right=merged, beside=beside)
    replayed_flat(here)
    assert here.read() == CITING and here.told(old) == [STALE]
    repaired_once(here, old, RIGHT)


def test_a_file_that_main_renamed_before_the_merge_is_found_under_its_earlier_name(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here = desk(world)
    here.land({NOTES: BODY})
    here.topic({NOTES: BODY + CITING})
    here.land({DEC_1: SHIFTED, NOTES: None, "renamed.md": BODY})
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    assert here.read("renamed.md") == BODY + CITING, "git follows the rename"
    here.commit({"renamed.md": BODY + RIGHT}, "the merge")
    old = here.commit({"other.md": "Not cited.\n"})
    replayed_flat(here)
    assert here.read("renamed.md") == BODY + CITING
    assert here.told(old) == [("E-CITE-STALE", "renamed.md:8:10", "DEC-1.2", "DEC-1.1")]
    repaired_once(here, old, BODY + RIGHT, "renamed.md")


def test_a_file_the_author_renames_after_the_rebase_is_found_under_the_name_it_had(world):
    # refs: ADR-6.2
    """`topic` made the file, so no commit of `main` knows it by either name."""
    here, old = corrected(world, BODY + CITING, BODY + RIGHT)
    replayed_flat(here)
    here.must("mv", NOTES, "moved.md")
    here.commit({}, "another name")
    assert here.told(old) == [("E-CITE-STALE", "moved.md:8:10", "DEC-1.2", "DEC-1.1")]
    repaired_once(here, old, BODY + RIGHT, "moved.md")


def test_two_rows_corrected_in_the_merge_are_each_found(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = corrected(world, ROWS, RIGHT_ROWS)
    replayed_flat(here)
    assert here.read() == ROWS and here.told(old) == ROWS_STALE
    repaired_once(here, old, RIGHT_ROWS)


def test_rows_of_another_number_in_the_old_tip_are_found_where_one_commit_alone_wrote_them(world):
    # refs: ADR-6.2
    """The merge corrects the two rows and adds a third: no other commit wrote the bytes that are back."""
    here, old = corrected(world, ROWS, RIGHT_ROWS + "- DEC-2.reach\n")
    replayed_flat(here)
    assert here.read() == ROWS and here.told(old) == ROWS_STALE
    repaired_once(here, old, RIGHT_ROWS)


LISTED = "# Rules\n\n- DEC-1.1\n\nOne.\n\nTwo.\n\nThree.\n"
"""One row, and text that parts it from the end of the file."""


def back_beside(world, more: str, after: str = SHIFTED, fixed: str = "DEC-1.2"):
    """The row is corrected in the merge of `main`, whose list is `after`; the next commit adds `more` at the end; a flat
    rebase drops the merge. The desk and O."""
    right = LISTED.replace("DEC-1.1", fixed)
    here = desk(world)
    here.topic({NOTES: LISTED})
    here.land({DEC_1: after})
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    here.commit({NOTES: right}, "the merge")
    old = here.commit({NOTES: right + more})
    replayed_flat(here)
    assert here.read() == LISTED + more, "the correction is gone with the merge"
    return here, old


def test_a_row_that_is_back_beside_a_new_one_is_said_not_checked(world):
    # refs: AC-draft-0b0003-1, ADR-6.2, UG-10.2, UGD-8.3
    """No earlier commit holds two rows, and the only one that wrote `- DEC-1.1` held one: nothing is guessed."""
    here, old = back_beside(world, "- DEC-1.3\n")
    assert here.check_lines("--tree", "HEAD", "--was", old) == [*back(old, 2), anchor("DEC-1.1", 1)]
    assert here.told(old) == [], "it is no finding"
    said = here.tessr("check", "--tree", "HEAD", "--was", old, "--json").json()["rewritten"]["alike"]
    assert [(item["path"], item["lines"], item["was"], item["back"]) for item in said] == [(NOTES, [3, 10], [old], True)], said
    here.tessr("fix", "--was", old)
    assert here.read() == LISTED + "- DEC-1.3\n", "a repair writes nothing"


def test_a_row_that_is_back_alone_is_said_in_the_words_of_one(world):
    # refs: ADR-6.2
    """The first commit held two rows and another drops one: the row that is back stands alone, and so does O's."""
    here = desk(world)
    other = "- DEC-2.reach\n"
    here.topic({NOTES: LISTED + other})
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    right = LISTED.replace("DEC-1.1", "DEC-1.2")
    here.commit({NOTES: right + other}, "the merge")
    old = here.commit({NOTES: right})
    replayed_flat(here)
    assert here.read() == LISTED
    assert here.check_lines("--tree", "HEAD", "--was", old) == [*back(old, 1), anchor("DEC-1.1")]


def test_rows_of_which_only_one_is_an_earlier_commits_are_said_not_checked(world):
    # refs: ADR-6.2
    """O holds three rows. The two of the new work are as many as the first commit's, and one of them is another."""
    here, old = corrected(world, ROWS, RIGHT_ROWS, after=({NOTES: RIGHT_ROWS + "- DEC-2.reach\n"},))
    here.must(*UNHOOKED, "rebase", "-q", "--force-rebase", "-X", "theirs", "main")
    here.commit({NOTES: "- DEC-1.1\n- DEC-2.reach\n"})
    lines = here.check_lines("--tree", "HEAD", "--was", old)
    assert here.told(old) == [] and lines[0].startswith("tessr: notice[rewrite]: notes.md: 2 lines alike are not checked: "), lines


def test_a_sentence_in_the_place_of_the_new_row_leaves_the_finding(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = back_beside(world, "Beta is DEC-1.3.\n")
    assert here.told(old) == [("E-CITE-STALE", "notes.md:3:3", "DEC-1.2", "DEC-1.1")]
    assert here.check_lines("--tree", "HEAD", "--was", old, code=1)[1:] == [either(old)]


@pytest.mark.parametrize("more", ["- DEC-1.2\n", "Beta is DEC-1.2.\n"], ids=["a-row", "a-sentence"])
def test_where_main_moved_nothing_a_row_that_is_back_is_not_said(world, more):
    # refs: AC-draft-0b0003-1, ADR-6.2
    """In the merge the author wrote the row for another item; the first writing is back, and means what it meant."""
    here, old = back_beside(world, more, listing("Alpha.", "Beta.", "Gamma."))
    assert here.check_lines("--tree", "HEAD", "--was", old) == []


def test_a_conflict_solved_back_to_the_old_line_is_asked_about_and_a_new_line_is_not(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    """`main` and `topic` each change the head of the file, so the flat rebase meets the conflict that the merge solved."""
    here = desk(world)
    here.land({NOTES: "Rules.\n"})
    here.topic({NOTES: "Rules, cited.\n" + CITING})
    here.land({DEC_1: SHIFTED, NOTES: "The rules.\n"})
    assert here.git(*UNHOOKED, "merge", "-q", "--no-ff", "main").returncode == 1
    here.commit({NOTES: "The rules, cited.\n" + RIGHT}, "the merge")
    old = here.commit({"other.md": "Not cited.\n"})
    assert here.verdict("--tree", "HEAD") == []
    for solution, due in (("Alpha is DEC-1.1.\n", [("E-CITE-STALE", "notes.md:2:10", "DEC-1.2", "DEC-1.1")]),
                          ("The newest is DEC-1.1.\n", [])):
        here.must("reset", "-q", "--hard", old)
        here.env["GIT_EDITOR"] = "true"
        assert here.git(*UNHOOKED, "rebase", "--force-rebase", "main").returncode == 1
        here.write({NOTES: "The rules, cited.\n" + solution})
        here.must("add", "-A")
        here.must(*UNHOOKED, "rebase", "--continue")
        assert here.told(old) == due, solution


# -- what the rule leaves alone ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("onto", ["main", "main~2"], ids=["removed-since", "the-old-main"])
def test_on_a_base_without_the_insertion_the_line_that_is_back_is_right(world, onto):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = corrected(world)
    here.land({DEC_1: BEFORE})
    here.must(*UNHOOKED, "rebase", "-q", "--force-rebase", "--onto", onto, "main")
    assert here.read() == CITING and here.read(DEC_1) == BEFORE
    assert here.told(old) == [] == here.verdict("--tree", "HEAD")
    assert here.check_lines("--tree", "HEAD", "--was", old) == []
    here.must("reset", "-q", "--hard", old)
    here.must(*UNHOOKED, "rebase", "-q", "--force-rebase", "--onto", "main~1", "main")
    assert here.told(old) == [STALE], "the same work on the base that holds the insertion"


def test_a_row_alike_added_in_the_merge_leaves_the_rows_to_the_notice(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    """The titles are the same in O and in the new tip: it is the commit that wrote the rows that knew others."""
    here, old = corrected(world, ROWS, RIGHT_ROWS + "- DEC-1.1\n")
    replayed_flat(here)
    assert here.read() == ROWS
    assert here.check_lines("--tree", "HEAD", "--was", old) == [*alike(old, 2), anchor("DEC-1.1", 1)]
    here.tessr("fix", "--was", old)
    assert here.read() == ROWS


def test_a_line_not_yet_committed_that_only_an_earlier_commit_held_is_the_authors(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    """He squashes the corrected branch and writes the former address, for the item that has it now. Once a commit holds
    the line, a check told O asks: git leaves the same tree when it brings an old line back."""
    here, old = corrected(world)
    here.must("switch", "-q", "main")
    here.must(*UNHOOKED, "merge", "-q", "--squash", "topic")
    assert here.verdict("--tree", "staged") == []
    here.write({NOTES: CITING})
    here.must("add", "-A")
    assert here.verdict("--tree", "staged") == [], "during the squash"
    here.must("reset", "-q")
    here.must("add", "-A")
    assert here.verdict("--tree", "staged", "--was", "topic") == [], "and once git has forgotten it"
    assert here.verdict("--was", "topic") == []
    here.commit({}, "the squash")
    assert here.told("topic") == [STALE]


# -- an old work that cites two sections on one line ----------------------------------------------------------------------------

def _changed_its_mind(world, *lines: str, after: str = SHIFTED):
    """`topic` writes each of `lines` over the one before, in a commit of its own, and `main` moves: the desk and O."""
    here = desk(world)
    here.must("switch", "-q", "-c", "topic")
    for number, line in enumerate(lines):
        here.commit({NOTES: line}, f"line {number}")
    old = here.at()
    here.land({DEC_1: after})
    return here, old


def test_a_mistake_corrected_before_the_rebase_is_repaired_once_and_then_said(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = _changed_its_mind(world, "See DEC-1.2.\n", "See DEC-1.1.\n")
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.told(old) == [("E-CITE-STALE", "notes.md:1:5", "DEC-1.2", "DEC-1.1")]
    repaired_once(here, old, "See DEC-1.2.\n")
    not_judged(here, old)


@pytest.mark.parametrize("lines, dropped, back, after", [
    (("See DEC-1.2.\n", "See DEC-1.1.\n", "Nothing.\n"), 2, "See DEC-1.1.\n", SHIFTED),
    (("See DEC-1.2.\n", "See DEC-1.1.\n"), 1, "See DEC-1.2.\n", SHIFTED),
    (("See DEC-1.1.\n", "See DEC-2.reach.\n"), 1, "See DEC-1.1.\n", SHIFTED),
    (("See DEC-1.1.\n", "See DEC-1.9.\n"), 1, "See DEC-1.1.\n", SHIFTED),
    (("See DEC-1.1.\n", "See DEC-1.2.\n"), 1, "See DEC-1.1.\n", listing("New.", "Alpha.")),
], ids=["removed", "the-correction-dropped", "two-documents", "one-of-no-section", "one-that-main-removed"])
def test_a_line_that_the_old_work_wrote_for_two_sections_is_said_and_never_judged(world, lines, dropped, back, after):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here, old = _changed_its_mind(world, *lines, after=after)
    dropping(here, f"line {dropped}")
    here.must(*UNHOOKED, "rebase", "-i", "main")
    assert here.read() == back
    not_judged(here, old)


def test_a_line_that_cites_one_section_under_three_addresses_is_judged(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    """Two merges each bring an item above it, and each corrects the line: it cites Alpha all along."""
    here, _ = corrected(world, after=())
    here.land({DEC_1: TWICE})
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    here.commit({NOTES: "Alpha is DEC-1.3.\n"}, "the second merge")
    old = here.commit({"other.md": "Not cited.\n"})
    replayed_flat(here)
    assert here.read() == CITING
    assert here.told(old) == [("E-CITE-STALE", "notes.md:1:10", "DEC-1.3", "DEC-1.1")]
    repaired_once(here, old, "Alpha is DEC-1.3.\n")


def test_a_line_written_back_for_another_section_is_a_version_of_its_own(world):
    # refs: ADR-6.2
    """The author corrects the line in the merge, then writes the former address again, for the new item, then removes the
    line. The file has the same bytes in the first commit and in the third, and they mean two sections."""
    here, _ = corrected(world, after=({NOTES: CITING}, {NOTES: "Nothing.\n"}))
    old = here.at()
    dropping(here, "after 1")
    here.must(*UNHOOKED, "rebase", "-i", "--empty=drop", "main")
    assert here.read() == CITING
    not_judged(here, old)


# -- a right line that every check refuses --------------------------------------------------------------------------------------

@pytest.mark.parametrize("document, code", [(SHIFTED, "E-CITE-STALE"), (listing("New.", "Alpha."), "E-CITE-IDENTITY")],
                         ids=["moved", "gone"])
def test_a_right_line_put_before_the_change_it_follows_is_named_with_its_way_through(world, document, code):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here = desk(world)
    old = here.topic({DEC_1: document}, {NOTES: RIGHT})
    assert here.verdict("--tree", "HEAD") == []
    swapping(here)
    here.must(*UNHOOKED, "rebase", "-i", "main")
    assert here.must("log", "-1", "--format=%s") == "topic 0", "the two commits changed places"
    assert [found[0] for found in here.verdict("--tree", "HEAD")] == [code], "check, told nothing, refuses the right line"
    assert here.told(old) == []
    assert here.check_lines("--tree", "HEAD", "--was", old) == right_yet_refused(old, "rewrite")
    here.commit({NOTES: "Alpha is DEC-1.2 now.\n"}, "one more word")
    assert here.verdict("--tree", "HEAD") == []


def test_a_wrong_line_that_every_check_refuses_is_not_called_right(world):
    # refs: ADR-6.2
    """`topic` leaves its line behind the item it moves: told O or not, `check` refuses it, and no notice defends it."""
    here = desk(world)
    old = here.topic({NOTES: CITING}, {DEC_1: SHIFTED})
    here.land({DEC_2: SCOPE + "\nMore of it.\n"})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.verdict("--tree", "HEAD") == here.told(old) == [STALE]
    assert not any("notice[rewrite]" in line for line in here.check_lines("--tree", "HEAD", "--was", old, code=1))
