"""ADR-29.2.1: the staged tree is read by the blob ids of the index listing the judged tree already read, so one request
lists the index of a judged tree once: the index beneath a working tree or a staged tree (`trees.index_beneath`) asks
git for no listing of its own, and reads the staged bytes, never the disk's."""

from __future__ import annotations

import pytest

from support.world import write_lf
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries import trees


@pytest.fixture
def staged_repo(world, monkeypatch):
    """A repository whose `notes.md` is committed, then edited and staged, then edited again on the disk only."""
    world.sandbox_this_process(monkeypatch)
    repo = world.repo("staged")
    write_lf(repo / "notes.md", "committed\n")
    world.commit_all(repo, "notes")
    write_lf(repo / "notes.md", "staged\n")
    world.git(repo, "add", "notes.md")
    write_lf(repo / "notes.md", "on the disk\n")
    return repo


@pytest.mark.parametrize("kind", ["worktree", "staged"])
def test_the_index_beneath_a_judged_tree_reuses_its_listing(staged_repo, monkeypatch, kind):
    git = Git(staged_repo)
    listings: list[str] = []
    read_index = trees.read_index

    def counted(view: Git) -> trees.IndexListing:
        listings.append(str(view.worktree))
        return read_index(view)

    monkeypatch.setattr(trees, "read_index", counted)

    def request() -> bytes | None:
        judged = trees.open_tree(git, kind, "")
        judged.list_under(["notes.md"])
        first = trees.index_beneath(git, judged).read_many(["notes.md", "absent.md"])
        second = trees.index_beneath(git.history(), judged).read("notes.md")
        assert first == {"notes.md": b"staged\n", "absent.md": None} and second == b"staged\n", (first, second)
        return second

    gitio.serve(request)
    assert len(listings) == 1, f"the index of one judged tree was listed {len(listings)} times"
