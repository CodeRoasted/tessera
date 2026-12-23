"""Two pull requests that state one number for two rows (AC-draft-4b6ca5-5): both pass until one lands, the other is
then refused, git stops their merge, and what is left when a person settles that conflict for the second."""

from __future__ import annotations

import pytest

from support.rowrepo import FILE, coins, has, key_cell, ran, refused, told
from support.stated import (DELTA, FORM_ROWS, FREE, GAMMA, HEADER, SOUND, TAKEN, file, passes, put, row_notices,
                            stated)
from support.world import run_bounded

A_ROWS, B_ROWS = (*SOUND, GAMMA), (*SOUND, DELTA)
CITING = {"docs/note.md": "# Note\n\nDelta is COIN-1505.\n"}
FORMER = ("# tessera:begin (registry files whose rows git merges by union)\n/docs/coins.md merge=union\n"
          "# tessera:end\n")
"""What `tessr setup converge` wrote in `.gitattributes` while the registry had another `key`."""


def merging(fixture, clone, name: str = "main") -> int:
    """`git merge` of the remote's `name` into what `clone` stands on; its exit."""
    done = run_bounded(["git", "merge", "--no-edit", f"origin/{name}"], cwd=clone, env=fixture.world.env,
                       capture_output=True, encoding="utf-8")
    return done.returncode


def two_branches(fixture, first=A_ROWS, second=B_ROWS, more: dict[str, str] | None = None) -> None:
    fixture.branch("fa", file(*first))
    fixture.branch("fb", {**file(*second), **(more or {})})


def test_the_second_is_refused_once_the_first_lands_and_takes_another_number(world):
    # refs: AC-draft-4b6ca5-5
    fixture = stated(world)
    two_branches(fixture, more=CITING)
    passes(fixture.check_branch("fa"), given=1)
    clone = fixture.of_branch("fb")
    passes(fixture.check(clone), given=1)
    fixture.merge("fa")
    world.git(clone, "fetch", "-q", "origin", "main")  # the Default branch alone, before the recording
    for moment in ("landed", "recorded"):
        answer = fixture.check(clone)
        finding = has(answer, TAKEN, key_cell(B_ROWS, DELTA))
        assert "Gamma" in finding.message and "docs/note.md:3" in finding.message, f"{moment}: {finding}"
        assert "number" in finding.next and "cell" in finding.next, f"{moment}: {finding}"
        assert "tessr relink" not in told(answer), told(answer)
        fixture.record()
        fixture.refresh(clone)
    fixture.commit(clone, {**file(*SOUND, ("1506", *DELTA[1:])), "docs/note.md": CITING["docs/note.md"].replace("1505", "1506")})
    passes(fixture.check(clone), given=1)


def test_a_cell_alone_corrected_passes_where_nothing_cites_it(world):
    # refs: AC-draft-4b6ca5-5
    fixture = stated(world)
    two_branches(fixture)
    fixture.merge("fa")
    clone = fixture.of_branch("fb")
    refused(fixture.check(clone), (TAKEN, key_cell(B_ROWS, DELTA)))
    fixture.commit(clone, file(*SOUND, ("1506", *DELTA[1:])))
    passes(fixture.check(clone), given=1)


def test_converge_removes_the_union_line_and_git_stops_the_merge(world):
    # refs: AC-draft-4b6ca5-5
    fixture = stated(world, more={".gitattributes": "*.md text\n" + FORMER})
    clone = fixture.on_main(fixture.a)
    ran(fixture.tessr(clone, "setup", "converge"), "setup converge")
    attributes = (clone / ".gitattributes").read_text("utf-8")
    assert "merge=union" not in attributes and "*.md text" in attributes, attributes
    fixture.land({".gitattributes": attributes})
    two_branches(fixture)
    fixture.merge("fa")
    clone = fixture.of_branch("fb")
    stopped = merging(fixture, clone)
    assert stopped != 0
    assert world.git(clone, "status", "--porcelain", FILE) == f"UU {FILE}"


def test_converge_writes_no_union_line(world):
    # refs: AC-draft-4b6ca5-5
    fixture = stated(world)
    clone = fixture.on_main(fixture.a)
    ran(fixture.tessr(clone, "setup", "converge"), "setup converge")
    written = clone / ".gitattributes"
    assert not written.exists() or FILE not in written.read_text("utf-8")


def test_rows_at_two_places_merge_into_two_rows_with_one_key(world):
    # refs: AC-draft-4b6ca5-5
    first = put(SOUND, SOUND[0], SOUND[0], GAMMA)
    fixture = stated(world)
    two_branches(fixture, first=first)
    fixture.merge("fa")
    clone = fixture.of_branch("fb")
    stopped = merging(fixture, clone)
    assert stopped == 0, "the two rows stand far enough apart for git to merge them"
    both = (*first, DELTA)
    assert (clone / FILE).read_text("utf-8") == coins(both, HEADER)
    has(fixture.check(clone), FORM_ROWS, key_cell(both, DELTA))


def test_a_conflict_resolved_for_the_second_passes_with_a_notice(world):
    # refs: AC-draft-4b6ca5-5
    """The stated limit: the row is replaced in place, and only a notice says so."""
    fixture = stated(world)
    two_branches(fixture)
    fixture.merge("fa")
    fixture.record()
    clone = fixture.of_branch("fb")
    stopped = merging(fixture, clone)
    assert stopped != 0
    fixture.commit(clone, file(*B_ROWS), "resolved for Delta")
    answer = fixture.check(clone)
    passes(answer, row=1)
    [notice] = row_notices(answer)
    assert all(word in notice for word in ("COIN-1505", "Gamma", "Delta")), notice


PADDED = coins(A_ROWS, HEADER).replace("| 1505 | GAM | Gamma |", "|  1505   |GAM|   Gamma |")


def test_the_same_row_on_two_branches_passes_and_one_cell_more_does_not(world):
    # refs: AC-draft-4b6ca5-5
    """`fa` after its squash merge; a branch that pads the same cells another way; one whose Symbol differs."""
    other = ("1505", "GMA", "Gamma")
    fixture = stated(world)
    fixture.branch("fa", file(*A_ROWS))
    fixture.branch("padded", {FILE: PADDED})
    fixture.branch("symbol", file(*SOUND, other))
    fixture.merge("fa", squash=True)
    for recorded in (False, True):
        passes(fixture.check_branch("fa"), row=0)
        passes(fixture.check_branch("padded"), row=0)
        refused(fixture.check_branch("symbol"), (TAKEN, key_cell((*SOUND, other), other)))
        if not recorded:
            fixture.record()


def test_two_branches_that_fill_one_empty_row_are_judged_alike(world):
    # refs: AC-draft-4b6ca5-5
    vault, zinc = ("70", "VLT", "Vault"), ("70", "ZNC", "Zinc")
    second = put(SOUND, FREE, zinc)
    fixture = stated(world)
    two_branches(fixture, put(SOUND, FREE, vault), second)
    passes(fixture.check_branch("fa"), given=1)
    passes(fixture.check_branch("fb"), given=1)
    fixture.merge("fa")
    for recorded in (False, True):
        clone = fixture.of_branch("fb")
        [finding] = refused(fixture.check(clone), (TAKEN, key_cell(second, zinc)))
        assert "Vault" in finding.message, finding
        if not recorded:
            fixture.record()
    stopped = merging(fixture, clone)
    assert stopped != 0


@pytest.mark.parametrize("cell", ["**1505**", "01505"])
def test_another_spelling_of_the_number_takes_it_too(world, cell):
    # refs: AC-draft-4b6ca5-5
    """Two spellings state one number: emphasis and a leading zero aside, as the fixture's own rows 28 and 61 do."""
    spelt = (cell, *DELTA[1:])
    fixture = stated(world)
    two_branches(fixture, second=(*SOUND, spelt))
    fixture.merge("fa")
    refused(fixture.check_branch("fb"), (TAKEN, key_cell((*SOUND, spelt), spelt)))
