"""A commit of the Default branch whose committer date is no day of the calendar: every command answers as if that date
were the first second of 1970, a first grant among them, whose day is then the same in every clone."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.oddfiles import FAR, FILES, LONG, REGISTRIES, commit_of, put
from support.view import ok

FIRST = "0"
"""The first second of 1970-01-01."""
COMMANDS = (("check",), ("check", "--json"), ("status",), ("status", "adr", "--json"), ("system", "graph"),
            ("mint", "adr", "Three"), ("mint", "empty", "First"))
ID = re.compile(r"\b[0-9a-f]{12,64}\b")


def dated(world, name: str, date: str) -> Path:
    """A repository whose `main` has two commits, that of the documents and its tip, both committed on `date`."""
    repo, tip = world.repo(name), None
    world.write_config(repo, REGISTRIES, remote="")
    for files in (FILES, {"notes.md": "See DEC-1.\n"}):
        put(world, repo, files)
        tip = commit_of(world, repo, world.git(repo, "write-tree"), tip, committed=date)
        world.git(repo, "update-ref", "refs/heads/main", tip)
    return repo


def answers(world, name: str, date: str) -> dict[tuple[str, ...], str]:
    """What the first grant and each command answer, each object's id left out."""
    repo = dated(world, name, date)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    said = {argv: ID.sub("<id>", ok(world.tessr(repo, *argv), " ".join(argv)).out) for argv in COMMANDS}
    granted = world.ledger_file(repo, "refs/tessera/alloc/adr", "granted")
    return {**said, ("granted",): "\n".join(granted.splitlines()[:2])}


@pytest.mark.parametrize("date", [FAR, LONG], ids=["the-year-10000", "5000-digits"])
def test_a_commit_dated_on_no_day_is_read_as_dated_on_the_first(world, date):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    first = answers(world, "first", FIRST)
    assert first[("granted",)] == "1\t1970-01-01\n2\t1970-01-01", "the premise: the day that a first grant records"
    assert answers(world, "odd", date) == first
