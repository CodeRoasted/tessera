"""The notices from which a person decides, where nothing is proved (ADR-6.2, ADR-26.2.18): what each says, in which order,
and what following it gives. Each is read as the hook prints it, and as `tessr check` does."""

from __future__ import annotations

import pytest

from support.rewritten import (CITING, DEC_1, DEC_2, NOTES, ROWS, SCOPE, SETTLE, SHIFTED, UNHOOKED, alike, anchor, desk, dropping,
                               either, listing, many, moved, rebased, right_yet_refused, swapping)

ANCHORED = "# DEC-1 — Rules\n\n- New.\n- {#alpha} Alpha.\n- {#beta} Beta.\n"


def test_lines_of_two_sections_are_counted_and_shown_beside_the_old_tip_with_an_anchor(world):
    # refs: ADR-6.2, AC-draft-0b0003-1, UG-10.2
    """Two sentences, each written for one item and then for another; the commit that rewrote them is dropped."""
    here = desk(world)
    old = here.topic({NOTES: "One is DEC-1.1.\n\nTwo is DEC-1.2.\n"}, {NOTES: "One is DEC-1.2.\n\nTwo is DEC-1.1.\n"})
    here.land({DEC_1: SHIFTED})
    dropping(here, "topic 1")
    due = [many(old, 2), f"  next: compare them by hand: git diff {old[:12]} -- {NOTES} {DEC_1}", anchor("DEC-1.1", 1)]
    assert here.said("rebase", "-i", "main") == due
    assert here.check_lines("--tree", "HEAD", "--was", old) == due
    shown = here.sh(due[1].split("by hand: ")[1])
    assert shown.returncode == 0 and "+- New.\n" in shown.stdout and "-One is DEC-1.2.\n" in shown.stdout, shown.stdout


def test_rows_that_cite_headings_are_offered_no_anchor(world):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here = desk(world)
    rows = "- DEC-2.reach\n- DEC-2.reach\n"
    old = here.topic({NOTES: rows})
    here.land({DEC_2: SCOPE.replace("Reach", "Extent")})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.commit({NOTES: rows + "- DEC-2.reach\n"}, "a third row")
    lines = here.check_lines("--tree", "HEAD", "--was", old, code=1)
    assert alike(old, 3, NOTES, DEC_2)[0] in lines, lines
    assert not any("notice[anchor]" in line for line in lines), lines


def test_the_anchor_that_is_offered_ends_the_question(world):
    # refs: ADR-6.2, ADR-26.2.18, UG-10.2
    """`main` gives each item an Anchor, and the author cites them: the next insertion moves no line of his."""
    here, old = rebased(world, ROWS)
    here.commit({NOTES: "- DEC-1.2\n"}, "a row dropped")
    assert here.check_lines("--tree", "HEAD", "--was", old) == [*alike(old, 1), anchor("DEC-1.2")]
    here.land({DEC_1: ANCHORED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    tip = here.commit({NOTES: "- DEC-1.beta\n"}, "the anchor cited")
    here.land({DEC_1: ANCHORED.replace("- New.", "- Newer.\n- New.")})
    assert here.said("rebase", "main") == []
    assert here.verdict("--tree", "HEAD") == [] == here.told(tip)


def test_a_finding_then_the_notice_then_one_anchor_then_the_last_line(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    """A sentence that moved, and rows alike of which the solution of a conflict dropped one, in one rebase."""
    here = desk(world)
    here.land({"rows.md": "Rows.\n"})
    old = here.topic({NOTES: CITING, "rows.md": "Rows.\n" + ROWS})
    here.land({DEC_1: SHIFTED, "rows.md": "The rows.\n"})
    assert here.said("rebase", "main", code=1) == []
    here.write({"rows.md": "The rows.\n- DEC-1.2\n"})
    here.must("add", "-A")
    here.env["GIT_EDITOR"] = "true"
    lines = here.said("rebase", "--continue")
    assert lines[:4] == [moved("rebase", old), either(old), *alike(old, 1, "rows.md", DEC_1, path="rows.md")], lines
    assert len(lines) == 6 and "notice[anchor]" in lines[4] and lines[5] == f"tessr: the rebase is made, and {SETTLE}", lines


def test_two_right_lines_put_before_the_change_are_each_named_and_one_more_word_settles_each(world):
    # refs: ADR-6.2, AC-draft-0b0003-2
    here = desk(world)
    here.land({DEC_1: listing("Alpha.", "Beta.", "Gamma.")})
    old = here.topic({DEC_1: listing("New.", "Alpha.", "Beta.", "Gamma.")}, {NOTES: "Alpha is DEC-1.2.\n\nAnd Beta, DEC-1.3.\n"})
    before = here.at("HEAD~2")
    swapping(here)
    assert here.said("rebase", "-i", before) == [
        *right_yet_refused(old, "rebase"), *right_yet_refused(old, "rebase", "notes.md:3:11", "DEC-1.3", "Beta.")]
    here.write({NOTES: "Alpha is DEC-1.2 now.\n\nAnd Beta, DEC-1.3.\n"})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "-m", "one more word on the first")
    assert [place for _, place, *_ in here.verdict("--tree", "HEAD")] == ["notes.md:3:11"], "the first is settled"
    here.write({NOTES: "Alpha is DEC-1.2 now.\n\nAnd Beta, DEC-1.3 now.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "and on the second") == []
    assert here.verdict("--tree", "HEAD") == [] == here.told(old)


@pytest.mark.parametrize("notes, after, address, choice", [
    (CITING, listing("New.", "Alpha, at last.", "Beta."), "DEC-1.1",
     'if you meant "Alpha.": {command}; if you meant "New.": nothing to do'),
    ("Beta is DEC-1.2.\n", listing("Beta, at last."), "DEC-1.2", "if the section moved: {command}"),
], ids=["another-there", "nothing-there"])
def test_the_words_of_an_address_whose_section_no_rewrite_is_proven_for(world, notes, after, address, choice):
    # refs: ADR-6.2, ADR-26.2.24.7, AC-draft-0b0003-1
    """Where another section holds the address, two meanings; where none does, the repair alone."""
    here, old = rebased(world, notes, after)
    command = f"tessr fix renumber --was {old[:12]} --plan {address}=<its new address>"
    steps = [line for line in here.check_lines("--tree", "HEAD", "--was", old, code=1) if line.startswith("  next: ")]
    assert steps == [f"  next: {choice.format(command=command)}"]
