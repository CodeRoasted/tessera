"""A squash that moves a Citation is refused before its commit (ADR-6.2, ADR-26.2.24.7, AC-642): git runs the
hooks `tessr setup hooks` wrote, the author reads one line for each of the two meanings, and pastes it. No editor is set: a
command that opens one fails. His message is git's, his co-authors kept."""

from __future__ import annotations

import re

import pytest

from support.rewritten import (CITING, DEC_1, KEEP, NOTES, ROWS, SHIFTED, SOME_STAGED, STALE, alike, anchor, desk, either, every,
                               forked, kept, listing, moved, squashed)
from support.world import write_lf

MESSAGE = "Cite the first rule\n\nIt is the one that holds.\n\nCo-authored-by: Ada <ada@example.invalid>\n" \
          "Co-authored-by: Bob <bob@example.invalid>"
DANGLING = {"other.md": "See DEC-9.\n"}
MISSING = "f" * 40


def refused(old: str) -> list[str]:
    """What the hook says of the first fixture's squash."""
    return [moved("squash", old), either(None), anchor()]


def waiting(here) -> str:
    """The message git prepared for the squash, as it would commit it."""
    path = here.must("rev-parse", "--git-path", "SQUASH_MSG")
    return here.sh(f'git stripspace < "{path}"').stdout.rstrip("\n")


def message(here, revision: str = "HEAD") -> str:
    return here.must("log", "-1", "--format=%B", revision)


def paste(here, line: str, code: int = 0, cwd=None):
    done = here.sh(line, cwd=cwd)
    assert done.returncode == code, f"{line}: {done.returncode}\n{done.stdout}{done.stderr}"
    return done.stdout + "\n" + done.stderr


def keeps(here, line: str = KEEP, code: int = 0, cwd=None, message: tuple[str, ...] = ("--no-edit",)) -> str:
    """What the commit says once the choice `line` is followed."""
    done = here.keep(line, message, cwd)
    assert done.returncode == code, f"{line}: {done.returncode}\n{done.stdout}{done.stderr}"
    return done.stdout + "\n" + done.stderr


# -- refused, with the choice ------------------------------------------------------------------------------------------------

def test_the_squash_is_refused_with_one_line_for_each_meaning_and_check_says_the_same(world):
    # refs: AC-642, ADR-6.2, ADR-26.2.24.7, UG-10.2
    here, old = squashed(world)
    before = here.at()
    assert here.said("commit", code=1) == refused(old)
    assert here.at() == before, "no commit is made"
    for tree in (("--tree", "staged"), ()):
        assert here.check_lines(*tree, code=1)[:2] == refused(old)[:2], tree
    assert here.verdict("--tree", "staged") == [STALE]


def test_the_old_section_meant_the_repair_and_the_commit_end_it(world):
    # refs: AC-642
    here, _ = squashed(world, ROWS)
    text = waiting(here)
    here.said("commit", code=1)
    for _ in range(2):
        paste(here, "tessr fix")
        assert here.read() == "- DEC-1.2\n- DEC-1.3\n"
    here.must("add", NOTES)
    assert here.said("commit", "--no-edit") == []
    assert here.must("show", f"HEAD:{NOTES}") == "- DEC-1.2\n- DEC-1.3" and message(here) == text
    paste(here, "tessr fix")
    assert here.must("status", "--porcelain") == "", "a run after the commit writes nothing"


@pytest.mark.parametrize("where", ["root", *(pytest.param(where, marks=pytest.mark.slow) for where in ("subfolder", "worktree"))])
def test_the_new_section_meant_the_commit_after_the_line_pasted_passes_in_one_attempt(world, where):
    # refs: AC-642, ADR-6.2, UG-10.2
    here, _ = forked(world)
    here.write({"own.md": "Beside it.\n"})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "-m", MESSAGE)
    old = here.at()
    if where == "worktree":
        beside = here.repo.parent / "beside"
        here.must("worktree", "add", "-q", "-b", "landing", str(beside), "main")
        here.repo = beside
        world.clones.append(beside)
    else:
        here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    text, staged = waiting(here), here.must("write-tree")
    assert "Co-authored-by: Ada <ada@example.invalid>" in text and "Co-authored-by: Bob <bob@example.invalid>" in text
    below = here.repo / "docs" if where == "subfolder" else None
    printed = here.said("commit", code=1, cwd=below)
    opening = f"cd {here.repo.as_posix()} && " if below else ""
    assert printed == [line.replace("tessr fix;", f"{opening}tessr fix;").replace(KEEP, opening + KEEP) for line in refused(old)]
    said = keeps(here, printed[1].split('if you meant "New.": ')[1], cwd=below)
    assert [line for line in said.split("\n") if line.startswith(("tessr: ", "  next: "))] == \
        [line.replace(": tessr check", f": {opening}tessr check") for line in kept(old)]
    assert here.must("rev-parse", "HEAD^{tree}") == staged and here.must("show", f"HEAD:{NOTES}") == CITING.strip()
    assert message(here) == text, "git's message, whole"
    assert here.verdict("--tree", "HEAD") == []


def test_a_file_staged_for_something_else_is_left_to_its_author(world):
    # refs: AC-642, ADR-6.2, ADR-26.2.24.2, UG-10.2
    """The line pasted takes nothing (`Desk.keep`). The author takes the file out of the index, then commits the squash."""
    here, old = squashed(world)
    text = waiting(here)
    here.write({"mine.txt": "Not of the squash.\n"})
    here.must("add", "mine.txt")
    assert here.said("commit", code=1)[:2] == refused(old)[:2]
    before = here.at(), here.must("write-tree")
    paste(here, KEEP.split("; ")[0])
    assert (here.at(), here.must("write-tree")) == before, "the line has committed, or staged"
    paste(here, "git restore --staged -- mine.txt")
    assert here.said("commit", "--no-edit") == kept(old)
    assert here.must("show", "--format=", "--name-only", "HEAD") == NOTES and message(here) == text
    assert here.must("status", "--porcelain") == "?? mine.txt" and here.read("mine.txt") == "Not of the squash.\n"


def test_a_message_of_the_authors_own_takes_the_place_of_gits(world):
    # refs: AC-642, UG-10.2
    here, old = squashed(world)
    said = keeps(here, message=("-m", "The first rule, cited"))
    assert message(here) == "The first rule, cited" and kept(old)[0] in said


def test_a_squash_committed_past_the_hook_is_green_after_a_stated_limit(world):
    # refs: ADR-6.2, UG-10.2
    here, old = squashed(world)
    here.must("commit", "-q", "--no-verify", "--no-edit")
    assert here.verdict("--tree", "HEAD") == [] and here.told(old) == [STALE]


# -- kept, and still judged ----------------------------------------------------------------------------------------------------

def test_the_lines_kept_silence_no_other_finding_and_the_author_can_change_his_mind(world):
    # refs: AC-642, ADR-11.2, ADR-6.2
    here, old = squashed(world)
    text = waiting(here)
    here.write(DANGLING)
    here.must("add", "-A")
    said = keeps(here, code=1)
    assert "error[E-CITE-UNKNOWN]: other.md:1:5: " in said and kept(old)[0] in said and "E-CITE-STALE" not in said, said
    again = kept(old)[1].split("asked again: ")[1]
    assert f'DEC-1.1 cites "Alpha.", which your rewrite of {old[:12]} ' in paste(here, again, code=1)
    here.write({"other.md": "See DEC-2.\n"})
    paste(here, f"tessr fix --was {old[:12]}")
    assert here.read() == "Alpha is DEC-1.2.\n"
    here.must("add", "-A")
    assert here.said("commit", "--no-edit") == [], "nothing is kept any more"
    assert message(here) == text, "git's message still"


def test_an_address_that_holds_nothing_after_the_squash_is_kept_by_no_reading(world):
    # refs: AC-642, ADR-6.2
    """`topic` cites the last item, and `main` drops the first: the repair is the `next:` alone, and git's message moved
    by hand, as the other lines are kept, does not silence it."""
    here = desk(world)
    here.topic({NOTES: "Beta is DEC-1.2.\n"})
    here.land({DEC_1: listing("Beta.")})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    refused = here.verdict("--tree", "staged")
    assert [code for code, *_ in refused] == ["E-CITE-STALE"], refused
    assert "  next: tessr fix" in here.said("commit", code=1)
    keeps(here, code=1)
    assert here.verdict("--tree", "staged") == refused


def test_the_other_finding_is_printed_beside_the_refusal_too(world):
    # refs: AC-642
    here, _ = squashed(world)
    here.write(DANGLING)
    here.must("add", "-A")
    assert [code for code, *_ in here.verdict("--tree", "staged")] == ["E-CITE-STALE", "E-CITE-UNKNOWN"]


@pytest.mark.xfail(strict=True, reason="the finding of a number's document is contract/number-names-document-2's: this "
                                       "test turns once both are built")
def test_beside_a_numbers_finding_the_way_through_is_not_offered(world):
    # refs: AC-642, ADR-5.2, ADR-6.2
    here = desk(world)
    old = here.topic({NOTES: CITING, "docs/dec/DEC-3.md": "# DEC-3 — Delta\n\nThe fourth letter, on its own.\n"})
    here.must("switch", "-q", "main")
    minted = here.tessr("mint", "dec", "Gamma")
    assert minted.code == 0 and minted.out.startswith("DEC-3\t"), minted.out + minted.err
    here.land({DEC_1: SHIFTED})
    assert here.git("merge", "--squash", "topic").returncode != 0, "both sides write DEC-3"
    here.must("checkout", "--theirs", "--", "docs/dec/DEC-3.md")
    here.must("add", "-A")
    lines = here.said("commit", code=1)
    assert any("DEC-3" in line and "error[" in line for line in lines), lines
    assert not any("SQUASH_MSG" in line for line in lines), lines
    at = lines.index(moved("squash", old))
    assert lines[at + 1] == ('  next: if you meant "Alpha.": tessr fix; if you meant "New.": settle the finding of DEC-3 '
                             "first, then commit again")
    keeps(here, code=1)


# -- several ---------------------------------------------------------------------------------------------------------------

def test_with_two_lines_the_choice_takes_both_and_one_corrected_by_hand_is_settled(world):
    # refs: AC-642, ADR-26.2.24.7, ADR-6.2
    here, old = squashed(world, ROWS)
    lines = here.said("commit", code=1)
    assert lines[:4] == [moved("squash", old, "notes.md:1:3"), every(None, "DEC-1.1", "New."),
                         moved("squash", old, "notes.md:2:3", "DEC-1.2", "Beta.", "DEC-1.3"),
                         every(None, "DEC-1.2", "Alpha.")]
    assert lines[4:] == [SOME_STAGED, anchor(more=1)]
    here.write({NOTES: "- DEC-1.2\n- DEC-1.2\n"})
    here.must("add", NOTES)
    lines = here.said("commit", code=1)
    assert lines == [moved("squash", old, "notes.md:2:3", "DEC-1.2", "Beta.", "DEC-1.3"), either(None, "Beta.", "Alpha."),
                     anchor("DEC-1.3")]
    assert kept(old)[0] in keeps(here, lines[1].split('if you meant "Alpha.": ')[1])
    assert here.must("show", f"HEAD:{NOTES}") == "- DEC-1.2\n- DEC-1.2"


def test_two_lines_kept_are_counted(world):
    # refs: AC-642, ADR-6.2
    here, old = squashed(world, ROWS)
    assert "\n".join(kept(old, 2)) in keeps(here)
    assert here.must("show", f"HEAD:{NOTES}") == ROWS.strip()


def test_a_squash_of_two_branches_names_in_each_finding_the_head_it_came_from(world):
    # refs: AC-642, ADR-6.2
    here = desk(world)
    first = here.topic({"a.md": CITING}, name="a")
    second = here.topic({"b.md": "x\n"}, {"b.md": "Beta is DEC-1.2.\n"}, name="b")
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "a", "b")
    lines = here.said("commit", code=1)
    assert lines[0] == moved("squash", first, "a.md:1:10") and \
        lines[2] == moved("squash", second, "b.md:1:9", "DEC-1.2", "Beta.", "DEC-1.3"), lines


@pytest.mark.parametrize("order", [("a", "b"), pytest.param(("b", "a"), marks=pytest.mark.slow)], ids=["a-b", "b-a"])
def test_rows_alike_of_two_branches_in_one_file_are_told_by_neither(world, order):
    # refs: AC-642, ADR-6.2, UGD-8
    parts = "# One\n\nThe first part.\n\n{}\n# Two\n\nThe second part.\n\n{}"
    here = desk(world)
    here.land({NOTES: parts.format("", "")})
    heads = {"a": here.topic({NOTES: parts.format("- DEC-1.1\n", "")}, name="a"),
             "b": here.topic({NOTES: parts.format("", "- DEC-1.1\n")}, name="b")}
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", *order)
    lines = here.said("commit", "--no-edit")
    assert len(lines) == 3, f"the notice, its command and the Anchor: {lines}"
    said, step, offered = lines
    assert offered == anchor("DEC-1.1")
    assert said == ("tessr: notice[rewrite]: notes.md: 2 lines alike are not checked: two of the squashed branches hold such "
                    "lines")
    command = step.removeprefix("  next: compare them by hand: ")
    assert sorted(command.split(" && ")) == sorted(f"git diff {head[:12]} -- {NOTES} {DEC_1}" for head in heads.values())
    assert here.sh(command).stdout.count("+- New.\n") == 2, "each half shows the item inserted"


# -- when it says nothing, and when it cannot -------------------------------------------------------------------------------------

def test_a_squash_stopped_on_a_conflict_in_another_file_gives_the_same_finding(world):
    # refs: AC-642
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING, "other.md": "One, of the branch.\n"})
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    here.must("switch", "-q", "main")
    assert here.git("merge", "--squash", "topic").returncode != 0
    here.write({"other.md": "One, of both.\n"})
    here.must("add", "-A")
    text = waiting(here)
    assert here.said("commit", code=1) == refused(old)
    keeps(here)
    assert message(here) == text and "onflict" not in text, "git's text of the squash, without its list of files in conflict"


@pytest.mark.parametrize("after", [listing("Alpha.", "Beta.", "Gamma."), SHIFTED], ids=["same-address", "none-cited"])
def test_a_squash_that_moves_no_citation_commits_in_one_attempt_and_prints_nothing(world, after):
    # refs: AC-642
    here, _ = squashed(world, "Nothing cited.\n" if after == SHIFTED else CITING, after)
    text = waiting(here)
    assert here.said("commit", "--no-edit") == [] and message(here) == text


def test_the_rows_of_a_branch_squashed_twice_are_all_counted_beside_a_repaired_row(world):
    # refs: AC-642, ADR-6.2, UGD-8
    """`main` repaired the row of the first squash to `- DEC-1.2`, the bytes of the row that the branch adds next: blame
    gives that one to `main`'s commit, and it is the branch's, for Beta."""
    here, _ = squashed(world, "- DEC-1.1\n")
    here.write({NOTES: "- DEC-1.2\n"})
    here.must("add", "-A")
    assert here.said("commit", "--no-edit") == []
    here.must("switch", "-q", "topic")
    old = here.commit({NOTES: ROWS}, "the second row")
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "-X", "theirs", "topic")
    assert here.read() == ROWS
    before = here.at()
    assert here.said("commit", "--no-edit") == [*alike(old, 2), anchor("DEC-1.1", 1)]
    assert here.at("HEAD~1") == before and here.read() == ROWS, "made in one attempt, and nothing is written"


def test_a_row_alike_added_before_the_commit_leaves_the_rows_to_the_notice(world):
    # refs: AC-642, AC-640
    here, old = squashed(world, ROWS)
    here.write({NOTES: ROWS + "- DEC-1.1\n"})
    here.must("add", NOTES)
    assert here.said("commit", "--no-edit") == [*alike(old, 3), anchor("DEC-1.1", 1)]


def test_a_listed_commit_the_clone_does_not_hold_is_said_and_the_others_are_judged(world):
    # refs: AC-642, ADR-6.2
    said = (f"tessr: notice[squash]: this squash lists {MISSING[:12]}, which this clone does not hold: what it moved in the "
            "citations of that work is not checked")
    here, old = squashed(world)
    path = here.repo / here.must("rev-parse", "--git-path", "SQUASH_MSG")
    write_lf(path, path.read_text("utf-8") + f"\ncommit {MISSING}\nAuthor: Someone\n\n    lost\n")
    assert here.verdict("--tree", "staged") == [STALE], "the head that is held is judged"
    assert said in here.said("commit", code=1)
    here.write({NOTES: "Nothing cited.\n"})
    here.must("add", NOTES)
    assert said in here.check_lines(), "and `tessr check` says it, its exit 0"
    assert said in here.said("commit", "--no-edit")


def test_a_text_of_git_rebase_under_that_name_changes_no_verdict(world):
    # refs: AC-642, ADR-6.2
    here, _ = squashed(world)
    path = here.repo / here.must("rev-parse", "--git-path", "SQUASH_MSG")
    text = path.read_text("utf-8")
    assert re.match(r"Squashed commit of the following:\n\ncommit [0-9a-f]{40}\n", text), text
    write_lf(path, "# This is a combination of 2 commits.\n" + text)
    assert here.verdict("--tree", "staged") == []
    write_lf(path, text)
    assert here.verdict("--tree", "staged") == [STALE]


def test_a_merge_in_progress_is_judged_as_the_merge(world):
    # refs: AC-642, ADR-6.2, AC-243
    here, old = squashed(world)
    path = here.repo / here.must("rev-parse", "--git-path", "SQUASH_MSG")
    text = path.read_text("utf-8")
    here.must("reset", "-q", "--hard")
    here.must("merge", "-q", "--no-ff", "--no-commit", "topic")
    write_lf(path, text)
    finding = here.check_lines("--tree", "staged", code=1)[0]
    assert f"which your merge of {old[:12]} moves unchanged to DEC-1.2" in finding, finding


@pytest.mark.parametrize("left", [("reset", "-q", "--hard"), pytest.param(("switch", "-q", "elsewhere"), marks=pytest.mark.slow)],
                         ids=["reset", "switch"])
def test_a_squash_that_was_left_is_read_by_no_verdict(world, left):
    # refs: AC-642, ADR-6.2
    here, old = squashed(world)
    here.must("branch", "elsewhere")
    assert here.verdict("--tree", "staged") == [STALE]
    here.must(*left)
    here.must("checkout", old, "--", NOTES)
    assert here.verdict("--tree", "staged") == []


def test_a_squash_abandoned_by_restoring_the_files_still_tells_its_commits(world):
    # refs: ADR-6.2, UGD-8
    here, old = squashed(world)
    here.must("reset", "-q", "--", ".")
    (here.repo / NOTES).unlink()
    assert here.verdict("--tree", "staged") == []
    here.write({NOTES: CITING})
    here.must("add", "-N", NOTES)
    assert here.verdict() == [STALE], "a line that is O's is read so"
    here.write({NOTES: "The first is DEC-1.1.\n"})
    assert here.verdict() == [], "and no other"


def test_a_row_alike_that_main_held_before_the_branch_is_not_counted(world):
    # refs: AC-642, ADR-6.2
    """`main` holds a row of its own, `topic` adds two below, one with the same bytes, and the author a third in the squash."""
    here = desk(world)
    rows = "- DEC-1.1\n- DEC-2.reach\n"
    here.land({NOTES: "# Rules\n\n- DEC-2.reach\n\nText.\n"})
    old = here.topic({NOTES: f"{here.read()}\n{rows}"})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    here.write({NOTES: f"{here.read()}- DEC-1.1\n"})
    here.must("add", "-A")
    lines = here.said("commit", "--no-edit")
    assert lines[:1] == alike(old, 3)[:1], lines


def test_a_fast_forward_after_a_squash_repeats_nothing_and_the_commit_still_asks(world):
    # refs: ADR-26.2.18, ADR-6.2
    """`git merge --squash topic`, then `git merge --ff-only ahead`: git runs `post-merge` again, for the second."""
    here, old = forked(world)
    here.must("switch", "-q", "-c", "ahead", "main")
    here.commit({"plain.md": "Not cited.\n"})
    here.must("switch", "-q", "main")
    assert any("error[E-CITE-STALE]" in line for line in here.said("merge", "--squash", "topic"))
    assert here.said("merge", "--ff-only", "ahead") == []
    lines = here.said("commit", "--no-edit", code=1)
    assert "error[E-CITE-STALE]: notes.md:1:10: " in lines[0] and old[:12] in lines[0], lines
