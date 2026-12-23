"""AC-draft-65e3d9-1, *Once is once*: a draft whose document landed under its number, and was then moved on the default
branch, keeps that number when a branch that still holds the draft is validated (ADR-2.2). Every remote is a local bare
repository."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.view import ok

REF = "refs/tessera/alloc/dec"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n}-{title}.md"
"""
GIVEN, MOVED = "docs/dec/DEC-1-cache-reads.md", "docs/dec/DEC-1-cache-every-read.md"


def validate(world, repo: Path) -> None:
    planned = ok(world.tessr(repo, "draft", "stop", "--plan"), "the plan")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1]
    ok(world.tessr(repo, "draft", "stop", "--digest", digest), "the validation")
    world.commit_all(repo, "validated")


def land(world, repo: Path) -> None:
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    ok(world.tessr(repo, "check", "--tree", "default"), "the premise: the default branch is green")


@pytest.mark.parametrize("then", ["unmoved", "moved", "moved-and-recorded", "moved-and-edited"])
def test_a_draft_whose_landed_document_moved_keeps_its_number(world, then):
    # refs: AC-draft-65e3d9-1
    remote = world.seeded_remote(REGISTRIES)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    world.git(a, "switch", "-qc", "work")
    ok(world.tessr(a, "draft", "start"), "draft start")
    draft = ok(world.tessr(a, "mint", "dec", "Cache reads", "--json"), "a draft").json()["id"]
    world.commit_all(a, "a draft")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/work")
    validate(world, a)
    assert (a / GIVEN).is_file(), "the premise: the draft is DEC-1"
    land(world, a)
    if then != "unmoved":
        world.git(a, "mv", GIVEN, MOVED)
        if then == "moved-and-edited":
            (a / MOVED).write_bytes("# DEC-1 — Cache every read\n\nNo line of the draft stands.\n".encode())
            ok(world.tessr(a, "relink", "DEC-1", MOVED), "relink")
            assert "relink" in (a / ".tessera/moves").read_text("utf-8"), "the premise: the relink lands as a line"
        world.commit_all(a, then)
        land(world, a)
    if then == "moved-and-recorded":
        ok(world.tessr(a, "sync"), "sync")
        assert "DEC-1-cache-every-read.md" in world.ledger_file(remote, REF, "entries"), "the premise: the move is recorded"

    late = world.clone(remote, "late")
    world.git(late, "switch", "-qc", "late", "--no-track", "origin/work")
    (late / "note.md").write_bytes(f"See {draft}.\n".encode())
    world.commit_all(late, "a citation of the draft")
    validate(world, late)
    rows = [line.split("\t")[0] for line in world.ledger_file(remote, REF, "entries").splitlines() if line[:1].isdigit()]
    assert rows == ["1"], f"one document, one number: {rows}"
    assert world.ledger_file(remote, REF, "counter").strip() == "1"
    assert (late / "note.md").read_bytes() == b"See DEC-1.\n"
