"""The repair a finding of rewritten work prints (ADR-6.2, AC-640): run as printed it writes the right address
and no other byte, and no second run moves the Citation again. A line of O is known by its place among the lines alike:
the repair of the row `- DEC-1.1` writes the bytes of the row `- DEC-1.2`. And the lines alike that have no match, which a
notice names where one of them can be wrong. Random histories: test_check_was_property.py."""

from __future__ import annotations

import pytest

from support.rewritten import (BEFORE, CITING, DEC_1, DEC_2, NOTES, ROWS, ROWS_STALE, SCOPE, SHIFTED, SOME, STALE, alike, anchor, desk,
                               either, forked, listing, rebased)

UNHOOKED = ("-c", "core.hooksPath=/dev/null")
RIGHT = "- DEC-1.2\n- DEC-1.3\n"
"""The second fixture's rows once repaired."""


def printed(step: str) -> str:
    """The first command of a `next:` that offers a choice."""
    return step.split(": ", 2)[2].split("; ")[0]


def run(here, command: str) -> None:
    done = here.sh(command)
    assert done.returncode == 0, f"{command}: {done.returncode}\n{done.stdout}{done.stderr}"


# -- followed ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("notes, right", [(CITING, "Alpha is DEC-1.2.\n"), (ROWS, RIGHT)], ids=["sentence", "rows"])
def test_the_printed_repair_is_run_twice_and_once_after_the_commit(world, notes, right):
    # refs: AC-640, ADR-6.2
    here, old = rebased(world, notes)
    command = printed(here.check_lines("--was", old, code=1)[1])
    assert command == f"tessr fix --was {old[:12]}"
    run(here, command)
    assert here.read() == right
    assert here.must("diff", "--name-only") == NOTES, "it changes nothing else"
    assert here.told(old, "worktree") == []
    run(here, command)
    assert here.read() == right, "the second run changes nothing"
    here.commit({}, "the repair")
    run(here, command)
    assert here.read() == right and here.must("status", "--porcelain") == "", "nor does one after the commit"
    assert here.told(old) == []


def test_the_plan_prints_the_rewrite_and_writes_nothing(world):
    # refs: AC-640
    here, old = rebased(world)
    planned = here.tessr("fix", "--plan", "--was", old)
    assert "-Alpha is DEC-1.1.\n+Alpha is DEC-1.2.\n" in planned.out, planned.out + planned.err
    assert here.read() == CITING and here.must("status", "--porcelain") == ""


def test_two_citations_side_by_side_are_repaired_each_to_its_own(world):
    # refs: AC-640, ADR-6.2
    here, old = rebased(world, "- DEC-1.1, DEC-1.2\n- DEC-1.2, DEC-1.1\n")
    assert [(place, expected) for _, place, expected, _ in here.told(old)] == [
        ("notes.md:1:12", "DEC-1.3"), ("notes.md:1:3", "DEC-1.2"), ("notes.md:2:12", "DEC-1.2"), ("notes.md:2:3", "DEC-1.3")]
    for _ in range(2):
        run(here, f"tessr fix --was {old[:12]}")
        assert here.read() == "- DEC-1.2, DEC-1.3\n- DEC-1.3, DEC-1.2\n"


def test_the_repair_of_a_renumbered_citation_run_as_printed(world):
    # refs: AC-640, ADR-6.2, ADR-26.2.24.7
    """No section is proven to be the one that was cited: the author gives the address, and the command does the rest."""
    here, old = rebased(world, after=listing("New.", "Alpha, at last."))
    [_, step] = here.check_lines("--was", old, code=1)
    command = printed(step)
    assert command == f"tessr fix renumber --was {old[:12]} --plan DEC-1.1=<its new address>"
    run(here, command.replace(" --plan", "").replace("<its new address>", "DEC-1.2"))
    assert here.read() == "Alpha is DEC-1.2.\n"
    assert here.told(old, "worktree") == []


def test_a_row_corrected_by_hand_is_the_authors_and_the_other_alone_is_asked_about(world):
    # refs: AC-640, ADR-6.2
    here, old = rebased(world, ROWS)
    here.write({NOTES: "- DEC-1.2\n- DEC-1.2\n"})
    assert here.told(old, "worktree") == ROWS_STALE[1:]
    run(here, f"tessr fix --was {old[:12]}")
    assert here.read() == RIGHT


# -- the lines alike ---------------------------------------------------------------------------------------------------------

def test_a_row_alike_added_after_the_rebase_leaves_the_rows_to_the_notice(world):
    # refs: AC-640, ADR-6.2, UG-10.2
    here, old = rebased(world, ROWS + "\nAlpha is DEC-1.1.\n")
    here.commit({NOTES: ROWS + "- DEC-1.1\n\nAlpha is DEC-1.1.\n"}, "a third row")
    lines = here.check_lines("--tree", "HEAD", "--was", old, code=1)
    assert here.told(old) == [("E-CITE-STALE", "notes.md:5:10", "DEC-1.2", "DEC-1.1")], "the sentence is alone in its shape"
    assert lines[2:] == [*alike(old, 3), anchor("DEC-1.1", 1)], lines
    run(here, f"tessr fix --was {old[:12]}")
    assert here.read() == ROWS + "- DEC-1.1\n\nAlpha is DEC-1.2.\n", "no row was moved"


def test_the_notice_of_three_rows_accuses_none_and_its_command_shows_both_sides(world):
    # refs: AC-640, ADR-6.2, UG-10.2
    here, old = rebased(world, ROWS)
    here.commit({NOTES: ROWS + "- DEC-1.1\n"}, "a third row")
    lines = here.check_lines("--tree", "HEAD", "--was", old)
    assert lines == [*alike(old, 3), anchor("DEC-1.1", 1)], "the exit is 0, and the notice is all that is said"
    shown = here.sh(lines[1].split("by hand: ")[1])
    assert shown.returncode == 0 and "+- DEC-1.1\n" in shown.stdout and "+- New.\n" in shown.stdout, shown.stdout


def test_one_row_left_of_two_is_named_in_the_words_for_one(world):
    # refs: AC-640
    here, old = rebased(world, ROWS)
    here.commit({NOTES: "- DEC-1.2\n"}, "a row dropped")
    assert here.check_lines("--tree", "HEAD", "--was", old) == [*alike(old, 1), anchor("DEC-1.2")]


@pytest.mark.parametrize("after, notes", [
    ({"own.md": "Nothing of the list.\n"}, ROWS + "- DEC-1.1\n"),
    ({DEC_2: SCOPE.replace("Reach", "Extent")}, ROWS + "- DEC-1.1\n"),
    ({DEC_1: listing("Alpha.", "Beta.", "Gamma.")}, ROWS + "- DEC-1.3\n"),
], ids=["main-unchanged", "another-document", "an-address-new-to-the-old-tip"])
def test_no_notice_where_no_title_of_the_rows_changed(world, after, notes):
    # refs: AC-640, ADR-6.2
    """Beside the same history with the item inserted, whose notice is due."""
    here = desk(world)
    old = here.topic({NOTES: ROWS})
    here.land(after)
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.commit({NOTES: notes}, "a third row")
    assert here.check_lines("--tree", "HEAD", "--was", old) == []
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.check_lines("--tree", "HEAD", "--was", old)[0] == alike(old, 3)[0]


BODY = "# Notes\n\nOne line.\nAnother line.\nA third line.\nA fourth line.\n\n"


@pytest.mark.parametrize("path, shown", [pytest.param("renamed.md", "renamed.md", marks=pytest.mark.slow), ("two words.md", "'two words.md'")],
                         ids=["plain", "a-space"])
def test_the_command_names_a_file_that_main_renamed_by_both_its_names(world, path, shown):
    # refs: AC-640, ADR-6.2
    here = desk(world)
    here.land({NOTES: BODY})
    old = here.topic({NOTES: BODY + ROWS})
    here.land({DEC_1: SHIFTED, NOTES: None, path: BODY})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.commit({path: BODY + ROWS + "- DEC-1.1\n"}, "a third row")
    lines = here.check_lines("--tree", "HEAD", "--was", old)
    assert len(lines) == 3, f"the notice, its command and the Anchor: {lines}"
    said, step, offered = lines
    assert said == alike(old, 3, path=path)[0]
    assert offered == anchor("DEC-1.1", 1)
    command = step.split("by hand: ")[1]
    assert command.startswith(f"git diff {old[:12]} -- ") and command.endswith(f" {DEC_1}"), command
    assert NOTES in command and shown in command.replace('"', "'"), command
    diff = here.sh(command)
    assert diff.returncode == 0 and "+- DEC-1.1\n" in diff.stdout and "+- New.\n" in diff.stdout, diff.stdout


def test_a_row_dropped_and_another_added_at_once_is_asked_about_the_stated_limit(world):
    # refs: ADR-6.2, UGD-8
    """The two are as many: the match is wrong, and the question comes for a line just written. It refuses, it never
    writes: `check` asks, and the author's word is a changed line."""
    here, old = rebased(world, ROWS)
    here.commit({NOTES: "- DEC-1.2\n- DEC-1.2\n"}, "the first row dropped, a new one added below")
    assert here.told(old) == ROWS_STALE[1:]


def test_nothing_is_said_of_a_file_whose_rows_the_old_tip_did_not_hold(world):
    # refs: ADR-6.2, UG-10.2
    here, old = rebased(world)
    here.commit({"new.md": "- DEC-1.1\n- DEC-1.2\n"}, "a file written since")
    assert here.check_lines("--tree", "HEAD", "--was", old, code=1)[1:] == [either(old)], "the sentence's finding alone"
    assert here.told(old) == [STALE]


def test_the_rows_of_main_beside_the_authors_are_neither_matched_nor_moved(world):
    # refs: AC-640, ADR-6.2
    """`main` holds rows alike above the author's, right in its own tree: they count for nothing in the match."""
    parts = "# Theirs\n\n{}\n# Mine\n\n{}"
    here = desk(world)
    here.land({NOTES: parts.format("", "")})
    old = here.topic({NOTES: parts.format("", ROWS)})
    here.land({DEC_1: SHIFTED, NOTES: parts.format("- DEC-1.1\n- DEC-1.3\n", "")})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert [place for _, place, *_ in here.told(old)] == ["notes.md:8:3", "notes.md:9:3"]
    for _ in range(2):
        run(here, f"tessr fix --was {old[:12]}")
        assert here.read() == parts.format("- DEC-1.1\n- DEC-1.3\n", RIGHT)


def test_an_unchanged_main_asks_nothing(world):
    # refs: AC-640, AC-641
    here, old = forked(world, ROWS, after=BEFORE.replace("Rules", "The rules"))
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.check_lines("--tree", "HEAD", "--was", old) == []


def test_with_several_lines_each_half_of_the_choice_says_what_it_takes(world):
    # refs: ADR-26.2.24.7, ADR-6.2
    """One line has a rewrite and the other none: neither command takes both, and each says so."""
    here, old = rebased(world, ROWS, after=listing("New.", "Alpha.", "Beta, at last."))
    lines = here.check_lines("--tree", "HEAD", "--was", old, code=1)
    told = f"--was {old[:12]}"
    assert [line for line in lines if line.startswith("  next: to repair")] == [
        f'  next: to repair each line that has a rewrite: tessr fix {told}; to keep all 2 as written, DEC-1.1 being "New." '
        "now: nothing to do",
        f"  next: to repair the citations of DEC-1.2: tessr fix renumber {told} --plan DEC-1.2=<its new address>; to keep "
        'all 2 as written, DEC-1.2 being "Alpha." now: nothing to do'], lines
    assert SOME in lines, lines


def test_the_printed_repair_comes_before_a_plain_fix(world):
    # refs: ADR-6.2, UG-10.2
    """After a rebase and one more insertion, not yet committed, the printed command repairs the line first."""
    here, old = rebased(world)
    here.write({DEC_1: listing("Newer.", "New.", "Alpha.", "Beta.")})
    here.tessr("fix", "--was", old)
    assert here.read() == "Alpha is DEC-1.3.\n"
