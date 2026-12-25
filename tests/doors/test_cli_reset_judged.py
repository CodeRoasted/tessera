"""Counterexamples to the reading of a `git reset` (ADR-6.2, AC-draft-0b0003-3): lines alike and lines beside a kept one, over
two commits left; a file renamed since; what is told nothing, or is said not to be read."""

from __future__ import annotations

import pytest

from support.rewritten import CITING, DEC_1, NOTES, SHIFTED, STALE, alike, desk, left

TWO = CITING + "\nText between.\n\n" + CITING


def on_topic(world, files: dict[str, str]):
    here = desk(world)
    return here, here.topic({"plain.md": "Not cited.\n"}, files)


def again(here, files: dict[str, str]) -> list[str]:
    """The last commit is taken back and made again with `files`; the notices of the hook."""
    here.must("reset", "-q", "--soft", "HEAD~")
    return written(here, files)


def written(here, files: dict[str, str]) -> list[str]:
    here.write(files)
    here.must("add", "-A")
    return notices(here.said("commit", "-m", "again"))


def notices(lines: list[str]) -> list[str]:
    return [line for line in lines if "notice[rewrite]" in line]


def test_two_lines_alike_are_told_from_the_older_commit_that_holds_both(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The last commit left holds one of them, for the same item: it matches neither, and the older one settles both."""
    here, first = on_topic(world, {NOTES: TWO})
    assert again(here, {NOTES: CITING}) == []
    assert again(here, {NOTES: TWO, DEC_1: SHIFTED}) == [left(first), left(first).replace("notes.md:1:", "notes.md:5:")]


def test_a_second_line_alike_that_the_last_commit_left_did_not_hold_is_silent_and_the_first_commit_asks(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The last commit left holds one line beside the inserted item, where the older one and this one hold two: neither is told, and `--was` with
    the first commit left finds both."""
    here, first = on_topic(world, {NOTES: TWO})
    assert again(here, {NOTES: CITING, DEC_1: SHIFTED}) == alike(first, 1)[:1]
    assert again(here, {NOTES: TWO}) == []
    assert here.told(first) == [STALE, (STALE[0], "notes.md:5:10", *STALE[2:])]


def test_a_kept_line_stays_answered_when_an_older_commit_is_asked_about_another(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, first = on_topic(world, {NOTES: CITING + "Beta is DEC-1.2.\n"})
    assert again(here, {NOTES: CITING, DEC_1: SHIFTED}) == [left(first)]
    told = again(here, {NOTES: CITING + "Beta is DEC-1.2.\n"})
    assert len(told) == 1 and ": notes.md:2:9: DEC-1.2 cited \"Beta.\" in " + first[:12] in told[0], told


def test_a_kept_line_is_not_asked_about_when_only_other_items_change(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, first = on_topic(world, {NOTES: CITING})
    assert again(here, {DEC_1: SHIFTED}) == [left(first)]
    assert again(here, {DEC_1: SHIFTED + "- Last.\n"}) == []


@pytest.mark.parametrize("name", ["other.md", "a folder/é.md"])
def test_a_line_in_a_file_renamed_before_it_is_committed_again_is_told(world, name):
    # refs: AC-draft-0b0003-3, ADR-6.2
    text = CITING + "\nText enough to know the file by.\nAnd more of it.\n"
    here, first = on_topic(world, {NOTES: text})
    (here.repo / name).parent.mkdir(exist_ok=True)
    here.must("mv", NOTES, name)
    assert again(here, {DEC_1: SHIFTED}) == [left(first).replace("notes.md:", f"{name}:")]


def test_a_commit_lost_that_the_branch_only_switched_from_is_no_matter(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """`HEAD` came from a commit the clone lacks, by a `git switch`: no reset is proved, and nothing is said."""
    here, _ = on_topic(world, {NOTES: CITING})
    here.must("switch", "-q", "-c", "aside")
    lost = here.commit({"aside.md": "Not cited.\n"})
    here.must("switch", "-q", "topic")
    here.must("branch", "-q", "-D", "aside")
    (here.repo / ".git" / "objects" / lost[:2] / lost[2:]).unlink()
    assert written(here, {"later.md": "Not cited.\n"}) == []


@pytest.mark.parametrize("folder", ["deep", "deep/er"])
def test_a_folder_of_the_commit_left_that_the_clone_lacks_is_named(world, folder):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, first = on_topic(world, {"deep/er/notes.md": CITING})
    tree = here.must("rev-parse", f"{first}:{folder}")
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED, "deep/er/plain.md": "So this folder is another tree.\n"})
    here.must("add", "-A")
    (here.repo / ".git" / "objects" / tree[:2] / tree[2:]).unlink()
    before = here.at()
    told = notices(here.said("commit", "-m", "again"))
    assert here.at("HEAD~") == before and len(told) == 1 and "is not checked: " in told[0], told
    assert folder in told[0].split("is not checked: ")[1].replace(tree, folder), f"what could not be read is not named: {told}"
