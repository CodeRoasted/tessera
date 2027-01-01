"""A file states an entry's id by its first line only when that line is the heading `tessr mint` writes, `# <id>`."""

from __future__ import annotations

from support.asked import question
from support.world import local_repo_with, write_lf

CONFIG = """\
schema = 15

[project]
name = "lines"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{PREFIX}-{n}-{title}.md"
"""
SHARD = "docs/decisions/shard.md"


def test_only_the_heading_that_mint_writes_states_the_id_of_a_pending_entry(world):
    # refs: AC-30
    """DEC-1 is minted and its file renamed before any commit, so it is pending. A file that cites it on its first line
    is another document: its `next:` asks whether it is a record, and never the relink that would bind it as DEC-1."""
    repo = local_repo_with(world, {}, CONFIG)
    minted = world.tessr(repo, "mint", "decisions", "Shard", "--json").json()
    assert minted["id"] == "DEC-1", minted
    (repo / minted["path"]).rename(repo / SHARD)
    nexts = {}
    lines = ("# DEC-1 — Shard", "- DEC-1", "DEC-1", "> DEC-1", "## DEC-1")
    for first in lines:
        write_lf(repo / SHARD, first + "\n\nThe text.\n")
        world.git(repo, "add", SHARD)
        judged = world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
        [nexts[first]] = [error["next"] for error in judged
                          if (error["code"], error["location"]) == ("E-ENTRY-UNREGISTERED", SHARD)]
    assert nexts == {lines[0]: f"tessr relink DEC-1 {SHARD}", **{line: question("decisions", SHARD, "shard.md") for line in lines[1:]}}
