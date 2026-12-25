"""A branch reset more than once (ADR-6.2, AC-draft-0b0003-3): the last commit left that holds a line says what the line
meant, and no older one is asked about it. Then the rows alike that no commit left matches, and what the documents say
stays silent, each beside the command that asks."""

from __future__ import annotations

import pytest

from support.rewritten import (CITING, DEC_1, JOBS, LEFT_COMMITTED, NOTES, ROWS, SHIFTED, STALE, UNHOOKED, Desk, alike,
                               anchor, choice, desk, left, listing)

RIGHT = "Alpha is DEC-1.2.\n"
TWICE = listing("Newer.", "New.", "Alpha.", "Beta.")


def on_topic(world, notes: str = CITING) -> tuple[Desk, str]:
    here = desk(world)
    return here, here.topic({"plain.md": "Not cited.\n"}, {NOTES: notes})


def again(here: Desk, files: dict[str, str | None], *flags: str) -> list[str]:
    """The last commit is taken back and made again with `files`; what the hook says of it."""
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write(files)
    here.must("add", "-A")
    return here.said("commit", *flags, "-m", "again")


def assert_told(lines: list[str], *due: str) -> None:
    """The lines told, then the Anchor's, whose address the contract leaves open between the two of the choice, and the
    last line, whose words test_cli_reset_told.py holds."""
    assert lines[:-2] == list(due) and "notice[anchor]" in lines[-2] and \
        lines[-1].startswith("tessr: the commit is not stopped, "), lines


# -- the last commit left ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("resets", [3, 10])
def test_however_many_resets_the_last_commit_left_tells_the_line_once(world, resets):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    """Each commit but the last holds the same line for the same item: all the commits left agree."""
    here, first = on_topic(world)
    for number in range(resets - 1):
        assert again(here, {"plain.md": f"Not cited, {number}.\n"}) == [], "nothing has moved yet"
    old = here.at()
    assert old != first
    assert_told(again(here, {DEC_1: SHIFTED}), left(old), choice())
    assert again(here, {"plain.md": "Not cited, at last.\n"}) == [], "told once"


def test_a_line_kept_after_its_notice_is_asked_about_again_only_where_an_item_moves_it_again(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The commits left do not agree: Alpha in the first, New in the last, which its author kept."""
    here, first = on_topic(world)
    assert_told(again(here, {DEC_1: SHIFTED}), left(first), choice())
    for _ in range(2):
        assert again(here, {}) == []
        assert again(here, {"plain.md": "Another word.\n"}) == []
    kept = here.at()
    assert_told(again(here, {DEC_1: TWICE}), left(kept, meaning="New.", now="Newer."), choice("New.", now="Newer."))
    assert again(here, {}) == []


def test_a_line_corrected_then_written_as_before_is_told_from_the_older_commit(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, first = on_topic(world)
    assert again(here, {DEC_1: SHIFTED, NOTES: RIGHT}) == []
    assert_told(again(here, {NOTES: CITING}), left(first), choice())


@pytest.mark.parametrize("beta", ["beta.md", NOTES], ids=["two-files", "one-file"])
def test_two_lines_that_two_commits_left_hold_are_each_told_with_its_own(world, beta):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The older commit left holds Alpha's line, the last one Beta's alone; the two are committed together."""
    here, first = on_topic(world)
    text, place = "Beta is DEC-1.2.\n", ("beta.md:1:9" if beta != NOTES else "notes.md:3:9")
    here.must("reset", "-q", "--hard", "HEAD~")
    last = here.commit({beta: text})
    lines = again(here, {DEC_1: SHIFTED, NOTES: CITING, beta: text} if beta != NOTES else
                  {DEC_1: SHIFTED, NOTES: f"{CITING}\n{text}"})
    assert sorted(zip(lines[:4:2], lines[1:4:2])) == sorted([
        (left(first), choice()),
        (left(last, place, "DEC-1.2", "Beta.", "Alpha."), choice("Beta.", "write DEC-1.3", "Alpha."))]), lines
    assert_told(lines, *lines[:4])


def test_a_reset_of_two_commits_whose_documents_differ_asks_what_each_line_meant_when_it_was_written(world):
    # refs: ADR-6.2, AC-draft-0b0003-3
    """The second commit left inserts the item, past the hook, and has the very documents of the new commit: the line was
    written in the first, for Alpha."""
    here = desk(world)
    here.topic({NOTES: CITING}, {DEC_1: SHIFTED})
    old = here.at()
    here.must("reset", "-q", "--soft", "HEAD~2")
    assert_told(here.said("commit", "-m", "again"), left(old), choice())


@pytest.mark.parametrize("hours", [0, 1, 20])
def test_a_clock_that_went_back_hides_no_reset(world, hours):
    # refs: ADR-6.2
    """The two commits left are dated before the one the branch goes back to."""
    here = desk(world)
    made = int(here.must("log", "-1", "--format=%ct"))
    here.env["GIT_COMMITTER_DATE"] = f"{made - hours * 3600} +0000"
    old = here.topic({"plain.md": "Not cited.\n"}, {NOTES: CITING})
    del here.env["GIT_COMMITTER_DATE"]
    here.must("reset", "-q", "--soft", "HEAD~2")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert_told(here.said("commit", "-m", "again"), left(old), choice())


def test_a_section_that_moved_in_the_documents_of_another_registry_is_told(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """`JOB-1` is a row of `docs/tasks.md`, and the documents of the first registry did not change."""
    tasks = "# Tasks\n\n## JOB-1 — Seed\n\n{}- Alpha.\n- Beta.\n"
    here = desk(world, jobs=True)
    here.land({JOBS: tasks.format("")})
    old = here.topic({NOTES: "Alpha is JOB-1.1.\n"})
    assert_told(again(here, {JOBS: tasks.format("- New.\n")}), left(old, address="JOB-1.1"), choice(repair="write JOB-1.2"))


def test_a_line_whose_address_holds_nothing_now_is_left_to_the_check(world):
    # refs: ADR-6.2
    """The check refuses it, and no notice names a section that is not there."""
    here, _ = on_topic(world, "Beta is DEC-1.2.\n")
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: listing("Alpha.")})
    here.must("add", "-A")
    lines = here.said("commit", "-m", "again", code=1)
    assert "error[E-CITE-SECTION]: notes.md:1:9: " in lines[0] and not any("notice[rewrite]" in line for line in lines), lines


# -- rows alike ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("resets", [1, 2])
def test_rows_that_no_commit_left_matches_are_said_for_the_last_one(world, resets):
    # refs: AC-draft-0b0003-3, ADR-6.2, ADR-26.2.18, UG-10.2
    here, _ = on_topic(world, ROWS)
    for number in range(resets - 1):
        assert again(here, {"plain.md": f"Not cited, {number}.\n"}) == []
    old = here.at()
    before = here.at("HEAD~")
    assert again(here, {DEC_1: SHIFTED, NOTES: ROWS + "- DEC-1.1\n"}) == [*alike(old, 3), anchor("DEC-1.1", 1), LEFT_COMMITTED]
    assert here.at("HEAD~") == before, "the commit is made, in one attempt"


def test_rows_alike_are_not_said_again_by_a_commit_that_writes_none_of_them(world):
    # refs: ADR-6.2
    here, _ = on_topic(world, ROWS)
    assert again(here, {DEC_1: SHIFTED, NOTES: ROWS + "- DEC-1.1\n"}) != []
    here.write({NOTES: ROWS + "- DEC-1.1\n- DEC-2.reach\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "a row that no commit left held") == []


@pytest.mark.parametrize("files", [
    {NOTES: ROWS + "- DEC-1.1\n"},
    {DEC_1: SHIFTED, NOTES: "- DEC-1.3\n- DEC-2.reach\n- DEC-2.reach\n"},
    {DEC_1: listing("Alpha.", "Beta.", "Gamma."), NOTES: ROWS + "- DEC-1.3\n"},
], ids=["no-item-inserted", "no-row-of-the-commit-left", "an-item-added-below"])
def test_rows_alike_that_can_name_no_wrong_item_are_not_said(world, files):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, _ = on_topic(world, ROWS)
    assert again(here, files) == []


def test_the_hook_reads_the_staged_text_and_not_the_working_one(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Below the staged line, and above it in the working tree alone, the author writes on."""
    here, old = on_topic(world)
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED, NOTES: CITING + "The first is DEC-1.1 now.\n"})
    here.must("add", "-A")
    here.write({NOTES: "Not staged.\n\n" + RIGHT})
    assert_told(here.said("commit", "-m", "again"), left(old), choice())


# -- what stays silent, and the command that asks --------------------------------------------------------------------------------

def test_a_reset_to_a_main_that_moved_on_is_silent_and_orig_head_asks(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    here, old = on_topic(world)
    here.land({DEC_1: SHIFTED})
    here.must("reset", "-q", "--hard", "main")
    here.write({NOTES: CITING})
    here.must("add", "-A")
    assert here.verdict("--tree", "staged", "--was", "ORIG_HEAD") == [STALE]
    assert here.said("commit", "-m", "again") == []
    assert here.told(old) == [STALE]


def test_a_line_whose_correction_is_reset_is_silent_and_the_commit_the_notice_named_asks(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    here, first = on_topic(world)
    assert_told(again(here, {DEC_1: SHIFTED}), left(first), choice())
    here.commit({NOTES: RIGHT}, "corrected")
    here.must("reset", "-q", "--hard", "HEAD~")
    here.write({NOTES: CITING + "Other work.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "other work") == []
    assert here.told(first) == [STALE]


def test_so_is_one_whose_correction_is_reset_with_the_commit_that_took_the_item_out(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    """The last commit left holds the line, right there, and gives no finding: the branch holds it as it was told."""
    here, first = on_topic(world)
    assert_told(again(here, {DEC_1: SHIFTED}), left(first), choice())
    here.commit({NOTES: RIGHT}, "corrected")
    last = here.commit({DEC_1: listing("Alpha.", "Beta."), NOTES: CITING}, "the item out")
    here.must("reset", "-q", "HEAD~2")
    here.write({DEC_1: SHIFTED, NOTES: CITING + "Other work.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "other work") == []
    assert here.told(last) == []
    assert here.told(first) == [STALE]


def test_a_commit_by_hand_while_a_git_am_is_stopped_is_silent_and_the_commit_left_asks(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    here = desk(world)
    here.must("switch", "-q", "-c", "theirs", "main")
    here.commit({"plain.md": "Theirs.\n"}, "theirs")
    patch = here.repo.parent / "theirs.patch"
    here.must("format-patch", "-q", "-1", "--output", str(patch))
    here.must("switch", "-q", "main")
    old = here.topic({"plain.md": "Ours.\n"}, {NOTES: CITING})
    here.must("reset", "-q", "--hard", "HEAD~")
    assert here.git("am", str(patch)).returncode != 0 and (here.repo / ".git/rebase-apply").is_dir()
    here.write({DEC_1: SHIFTED, NOTES: CITING})
    here.must("add", "-A")
    assert here.said("commit", "-m", "by hand") == []
    assert here.told(old) == [STALE]


@pytest.mark.parametrize("unasked", ["no-verify", "cherry-pick"])
def test_a_line_whose_last_old_commit_no_hook_questioned_is_silent_and_the_older_commit_asks(world, unasked):
    # refs: ADR-6.2, UG-10.2
    here, first = on_topic(world)
    if unasked == "no-verify":
        assert again(here, {DEC_1: SHIFTED}, "--no-verify") == []
    else:
        here.must("reset", "-q", "--hard", "HEAD~")
        here.commit({DEC_1: SHIFTED})
        assert here.said("cherry-pick", first) == []
    assert here.read() == CITING and here.read(DEC_1) == SHIFTED
    assert again(here, {}) == []
    assert here.told(first) == [STALE]


def test_a_row_dropped_and_another_added_are_read_as_the_authors_writing(world):
    # refs: ADR-6.2, UG-10.2
    """As many rows as before, each with other bytes at its place; a row kept at its place is told."""
    here, old = on_topic(world, ROWS)
    assert again(here, {DEC_1: SHIFTED, NOTES: "- DEC-1.2\n- DEC-1.1\n"}) == []
    here.must("reset", "-q", "--hard", old)
    assert again(here, {DEC_1: SHIFTED, NOTES: "- DEC-1.1\n- DEC-1.1\n"})[:2] == [left(old, "notes.md:1:3"), choice()]


def test_the_address_of_the_notice_is_that_of_its_commit_and_the_command_gives_the_one_of_now(world):
    # refs: ADR-6.2, UGD-8.3
    """Written after one more insertion, it names another item, and `check`, told nothing, passes the author's new line."""
    here, old = on_topic(world)
    assert_told(again(here, {DEC_1: SHIFTED}), left(old), choice())
    here.commit({DEC_1: TWICE})
    assert here.told(old) == [("E-CITE-STALE", "notes.md:1:10", "DEC-1.3", "DEC-1.1")]


def test_the_printed_repair_comes_before_a_plain_fix(world):
    # refs: ADR-6.2, UG-10.2
    """After a rebase and one more insertion, not yet committed, the printed command repairs the line first."""
    here, old = on_topic(world)
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.write({DEC_1: TWICE})
    here.tessr("fix", "--was", old)
    assert here.read() == "Alpha is DEC-1.3.\n"
