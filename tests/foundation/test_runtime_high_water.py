"""AC-451: a High-water file that does not read is refused by name and rebuilt from the clone's view by one command
(ADR-34.2.7, UG-17.6).

The world (`fixture`): a remote whose `main` declares the directory Registries `decisions` (DEC) and `notes` (NOTE),
and a clone that minted in both, pushed, and stopped its engine; its High-water file then holds one mark per Ledger."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from support.view import ok
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "marks"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
MARKS = ".git/tessera/high-water.json"
UNREADABLE = {
    "no JSON": (b"not json", "a file that is no JSON"),
    "a JSON array": (b"[]\n", "a JSON array, no object"),
    "a mark with no ledger": (b'{"decisions": {"counter": 2}}\n',
                              "the mark of decisions, which holds no ledger commit and counter"),
    "a mark whose counter is text": (b'{"decisions": {"ledger": "' + b"a" * 40 + b'", "counter": "2"}}\n',
                                     "the mark of decisions, which holds no ledger commit and counter"),
}
WRITERS = (("mint", "decisions", "Three"), ("adopt", "docs/notes"), ("retire", "--now", "DEC-1", "--force"), ("sync",),
           ("setup", "converge"), ("sync", "--plan"), ("retire", "DEC-1", "--force", "--plan"),
           ("ledger", "reset", "decisions", "--plan"))
"""The commands that write, and three plans that read the remote: each refuses before it reads anything of it."""


def fixture(world) -> tuple[Path, Path]:
    remote = world.seeded_remote(REGISTRIES, {"docs/decisions/.keep": "", "docs/notes/.keep": ""})
    repo = world.clone(remote, "clone")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    for registry, title in (("decisions", "One"), ("decisions", "Two"), ("notes", "A note")):
        ok(world.tessr(repo, "mint", registry, title), f"mint {title}")
    world.commit_all(repo, "three documents")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "system", "engine", "stop"), "stop the engine")
    return remote, repo


def below_stamp(result) -> tuple[int, list[str]]:
    return result.code, [line for line in result.out.splitlines() if not line.startswith("stamp: ")]


@pytest.mark.parametrize("kind", sorted(UNREADABLE))
def test_ac451_every_command_that_writes_refuses_an_unreadable_file_by_name_before_any_fetch(world, kind):
    remote, repo = fixture(world)
    read = {argv: below_stamp(world.tessr(repo, *argv)) for argv in (("check",), ("status",))}
    data, found = UNREADABLE[kind]
    (repo / MARKS).write_bytes(data)
    world.git(repo, "remote", "set-url", "origin", str(remote.parent / "unreachable.git"))
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
    for argv in WRITERS:
        refused = world.tessr(repo, *argv, "--json")
        assert "E-ENGINE-INTERNAL" not in refused.out + refused.err, (argv, refused.out, refused.err)
        assert refused.code == 1, (argv, refused.out, refused.err)
        error = refused.error()
        assert (error["code"], error["location"], error["found"], error["next"]) == (
            "E-ALLOC-MARK", MARKS, found, "rebuild it from this clone's ledger view: tessr system fetch --rebuild-marks"
        ), f"{argv}, refused before any fetch: the remote is unreachable, so a fetch would be E-ALLOC-REMOTE: {error}"
    assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)") == refs
    assert (repo / MARKS).read_bytes() == data, "a refusal wrote the file"
    world.git(repo, "remote", "set-url", "origin", str(remote))
    assert {argv: below_stamp(world.tessr(repo, *argv)) for argv in read} == read, "check and status answer as before"


def test_ac451_rebuild_marks_writes_one_mark_per_ledger_at_the_views_head_says_what_is_lost_and_the_mint_passes(world):
    remote, repo = fixture(world)
    before = json.loads((repo / MARKS).read_text("utf-8"))
    (repo / MARKS).write_bytes(b"not json")
    rebuilt = world.tessr(repo, "system", "fetch", "--rebuild-marks")
    assert rebuilt.code == 0, rebuilt.out + rebuilt.err
    view = {key: world.git(repo, "rev-parse", f"refs/tessera/fetched/origin/{key}") for key in ("decisions", "notes")}
    assert json.loads((repo / MARKS).read_text("utf-8")) == before == {
        "decisions": {"ledger": view["decisions"], "counter": 2}, "notes": {"ledger": view["notes"], "counter": 1}}
    lines = rebuilt.out.splitlines()
    assert lines[:3] == [f"mark decisions at {view['decisions']} (counter 2)",
                         f"mark notes at {view['notes']} (counter 1)",
                         "a head this clone saw after its last fetch is no longer protected"], lines
    assert lines[3].startswith("fetched from origin: default branch main "), lines
    assert ok(world.tessr(repo, "mint", "decisions", "Three", "--json"), "mint").json()["id"] == "DEC-3"


def test_ac451_a_remote_rewound_below_the_view_is_refused_after_the_marks_are_written_and_so_is_the_next_mint(world):
    remote, repo = fixture(world)
    head = world.git(remote, "rev-parse", "refs/tessera/alloc/decisions")
    world.git(remote, "update-ref", "refs/tessera/alloc/decisions", f"{head}~1", head)
    (repo / MARKS).write_bytes(b"[]")
    rebuilt = world.tessr(repo, "system", "fetch", "--rebuild-marks", "--json")
    assert (rebuilt.code, rebuilt.error()["code"]) == (1, "E-ALLOC-REGRESSION"), rebuilt.out + rebuilt.err
    assert json.loads((repo / MARKS).read_text("utf-8"))["decisions"] == {"ledger": head, "counter": 2}, \
        "the marks were written before the fetch refused"
    minted = world.tessr(repo, "mint", "decisions", "Three", "--json")
    assert (minted.code, minted.error()["code"]) == (1, "E-ALLOC-REGRESSION"), minted.out + minted.err


@pytest.mark.parametrize("present", [True, False], ids=["a file that reads", "no file"])
def test_ac451_rebuild_marks_refuses_a_file_that_reads_and_leaves_it_byte_identical(world, present):
    remote, repo = fixture(world)
    if not present:
        (repo / MARKS).unlink()
    data = (repo / MARKS).read_bytes() if present else None
    refused = world.tessr(repo, "system", "fetch", "--rebuild-marks", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-CLI-USAGE"), refused.out + refused.err
    assert ((repo / MARKS).read_bytes() if present else (repo / MARKS).exists()) == (data if present else False)
    both = world.tessr(repo, "system", "fetch", "--rebuild-marks", "--plan", "--json")
    assert (both.code, both.error()["code"]) == (1, "E-CLI-USAGE"), both.out + both.err


def test_ac451_a_deleted_derived_index_is_rebuilt_by_the_next_check_with_the_same_verdict(world):
    remote, repo = fixture(world)
    write_lf(repo / "docs/plan.md", "See DEC-1 and DEC-9.\n")
    world.git(repo, "add", "docs/plan.md")
    before = below_stamp(world.tessr(repo, "check", "--tree", "staged"))
    ok(world.tessr(repo, "system", "engine", "stop"), "stop the engine")
    shutil.rmtree(repo / ".git/tessera/index")
    assert below_stamp(world.tessr(repo, "check", "--tree", "staged")) == before
    assert (repo / ".git/tessera/index").is_dir(), "rebuilt at the next read"


def test_ac451_a_purges_plan_refuses_an_unreadable_file_before_it_reads_the_remote(world):
    remote, repo = fixture(world)
    config = (repo / ".tessera/registries.toml").read_text("utf-8")
    write_lf(repo / ".tessera/registries.toml", re.sub(r"\[registries\.notes(\.storage)?\]\n(?:[^\[\n][^\n]*\n|\n)*", "",
                                                         config))
    world.commit_all(repo, "notes no longer declared")
    world.git(repo, "push", "-q", "origin", "main")
    (repo / MARKS).write_bytes(b"[]")
    world.git(repo, "remote", "set-url", "origin", str(remote.parent / "unreachable.git"))
    refused = world.tessr(repo, "ledger", "purge", "notes", "--plan", "--json")
    assert refused.code == 1, refused.out + refused.err
    errors = refused.error() if isinstance(refused.error(), list) else [refused.error()]
    assert [error["code"] for error in errors] == ["E-ALLOC-MARK"], refused.out
