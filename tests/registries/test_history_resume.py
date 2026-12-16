"""A walk resumes from the record the Derived index holds only when the record's tip is on the judged commit's
first-parent chain (ADR-3.2): a record whose tip is the judged commit is answered as it stands, one whose tip is an
ancestor walks the commits after it, and one whose tip is no ancestor, as after a reset, walks the whole history and
reads nothing of the record."""

from __future__ import annotations

import pytest

from support.world import write_lf
from tessr.foundation.gitio import Git
from tessr.registries import history

STORAGE = ("docs/dec",)
FIRST, MOVED = "docs/dec/DEC-1.md", "docs/dec/DEC-1-moved.md"
STALE = {FIRST: history.Track(True, "docs/dec/never-there.md")}
"""A record's tracks no walk of the fixture gives: read, they would answer a path that never existed."""


def is_candidate(path: str) -> bool:
    return path.startswith("docs/dec/")


@pytest.fixture
def moved(world, monkeypatch) -> tuple[Git, dict[str, str], list[str]]:
    """A repository whose `DEC-1` is added, edited, then moved by a commit, and one commit of a history that does not
    lead to them: the git, those commits by name, and the revision ranges each `log_steps` call walks."""
    repo = world.root / "moved"
    repo.mkdir()
    world.git(repo, "init", "-q", "-b", "main")
    (repo / "docs/dec").mkdir(parents=True)
    write_lf(repo / FIRST, "# DEC-1 — One\n")
    added = world.commit_all(repo, "DEC-1")
    write_lf(repo / FIRST, "# DEC-1 — One\n\nEdited.\n")
    edited = world.commit_all(repo, "DEC-1 edited")
    world.git(repo, "mv", FIRST, MOVED)
    tip = world.commit_all(repo, "DEC-1 moved")
    world.git(repo, "checkout", "-q", "--orphan", "other")
    write_lf(repo / FIRST, "# DEC-1 — Another history\n")
    other = world.commit_all(repo, "another history")
    world.git(repo, "checkout", "-q", "main")
    ranges: list[str] = []
    real = history.log_steps

    def logged(git: Git, revision_range: str, storage_paths: tuple[str, ...]):
        ranges.append(revision_range)
        return real(git, revision_range, storage_paths)

    monkeypatch.setattr(history, "log_steps", logged)
    return Git(repo), {"added": added, "edited": edited, "tip": tip, "other": other}, ranges


def walked(git: Git, tip: str, start: tuple[str, dict[str, history.Track]] | None) -> dict[str, history.Track]:
    return history.walk(git, tip, STORAGE, [FIRST], is_candidate, history.BlobForms(git), start)


def test_a_record_whose_tip_is_no_ancestor_walks_the_whole_history_and_reads_none_of_it(moved):
    git, commits, ranges = moved
    whole = walked(git, commits["tip"], None)
    assert whole == {FIRST: history.Track(True, MOVED)}, whole
    ranges.clear()
    resumed = walked(git, commits["tip"], (commits["other"], STALE))
    assert ranges == [commits["tip"]], f"from a tip that is no ancestor the walk read {ranges}, not the whole history"
    assert resumed == whole, f"the record's tracks {STALE} reached the answer {resumed}"


def test_a_record_whose_tip_is_an_ancestor_walks_the_commits_after_it(moved):
    git, commits, ranges = moved
    at_edit = walked(git, commits["edited"], None)
    ranges.clear()
    resumed = walked(git, commits["tip"], (commits["edited"], at_edit))
    assert ranges == [f"{commits['edited']}..{commits['tip']}"], ranges
    assert resumed == walked(git, commits["tip"], None), resumed


def test_a_record_whose_tip_is_the_judged_commit_is_answered_as_it_stands(moved):
    git, commits, ranges = moved
    held = {FIRST: history.Track(True, MOVED)}
    ranges.clear()
    assert walked(git, commits["tip"], (commits["tip"], held)) == held
    assert ranges == [], f"a record at the judged commit walked {ranges}"
