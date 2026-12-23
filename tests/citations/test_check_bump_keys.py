"""AC-draft-9c0c28-1, the schema bump (ADR-8.2, AC-119): what a bump changes beside the schema, key by key and in the
two directions, from a schema a release has carried and from one none has (`support.keyclasses.BUMPS`). A bump that
changes a key that loosens judging, or what a Registry is, is refused before C2; one that only tightens, that gives no
verdict, or that writes a default out, is judged."""

from __future__ import annotations

import pytest

from support.keyclasses import (BUMPS, OLDER, OWED, OWING, PLANTED, ROWS, Beside, Change, base, changed, findings, held,
                                judged, land, only, repository,
                                stage)
from support.splitnext import BUMP, split
from support.upgrade import CONFIG, RELEASED, TOOL, repository as upgraded

REVEALED = {
    "citations.exclude, a pattern removed": [("E-CITE-SECTION", "docs/raw/dump.md:3:5")],
    "citations.history, a pattern removed": [("E-CITE-SECTION", "docs/attic/old.md:3:5")],
    "check_links, false removed": [("E-LINK-TARGET", "docs/lax/LAX-001-one.md:5:1")],
}
"""What a tightening gives back: the bump that carries it is judged, and refused for that finding alone."""


NODES = ("citations.exclude, a pattern removed",)
"""The tightening that changes which files are read for their history. From a schema no release has carried, the
identity baseline is carried over no such change (AC-585, AC-draft-3b2d9d-1), and the criterion does not say which rule
holds: judged from a released schema alone."""


def bumped(repo) -> dict:
    """The configuration of `repo`'s tip, its schema alone raised."""
    return {**held(repo), "schema": TOOL}


def refused_by_name(repo, beside: Beside) -> str | None:
    """What the refusal of the staged bump lacks, None when it is the one `beside` gets: one finding, before C2, that
    names the key, its `next:` the bump first and the change after it."""
    answer = repo.check("--tree", "staged")
    if (found := [(error["code"], error["location"]) for error in answer["errors"]]) != [(beside.code, CONFIG)]:
        return f"{found or 'passes'}"
    [error] = answer["errors"]
    if answer["arms_run"] != ["C1"]:
        return f"ran {answer['arms_run']}"
    if not any(word in error["message"] for word in beside.named):
        return f"names none of {beside.named}: {error['message']}"
    openings, parts = split(error["next"])
    return None if not openings and parts[0] == BUMP and len(parts) == 2 else error["next"]


def test_a_bump_that_changes_a_key_is_refused_naming_it_before_c2(world):
    # refs: AC-draft-9c0c28-1, AC-119, RUL-115
    repo = repository(world, RELEASED[-1])
    alone = bumped(repo)
    stage(repo, alone)
    assert judged(repo) == [], "the bump alone"
    wrong = {}
    for beside in BUMPS:
        if beside.code is not None:
            stage(repo, changed(alone, beside.change))
            if lacks := refused_by_name(repo, beside):
                wrong[beside.name] = lacks
    assert wrong == {}, wrong


@pytest.mark.parametrize("schema", OLDER)
def test_a_bump_that_changes_every_key_that_loosens_is_refused_once_naming_each(world, schema):
    # refs: AC-draft-9c0c28-1, AC-119, ADR-8.2
    """The changes of the table together, and those it leaves out, `candidates` aside, a relocation's: from a schema no
    release has carried as from a released one."""
    repo = repository(world, schema)
    alone = bumped(repo)
    stage(repo, alone)
    assert judged(repo) == [], "the bump alone"
    apart = ("counter_start", "reused", "policy.draft", "names")
    every = [Beside(row.name, row.change, "E-CHECK-BUMP") for row in ROWS if row.name != "storage.candidates"] + \
        [beside for beside in BUMPS if beside.name in apart]
    stage(repo, changed(alone, *(beside.change for beside in every)))
    error = only(repo, "E-CHECK-BUMP", CONFIG)
    unnamed = {beside.name for beside in every
               if not any(word in error["message"] and word in error["next"] for word in beside.named)}
    assert unnamed == set(), error


@pytest.mark.parametrize("schema", OLDER)
def test_a_bump_carries_what_tightens_what_gives_no_verdict_and_a_default_written(world, schema):
    # refs: AC-draft-9c0c28-1, AC-119, RUL-78
    """All of them in one bump, whose findings are those the tightenings give back, and no other."""
    repo = repository(world, schema)
    carried = [beside for beside in BUMPS if beside.code is None and (schema in RELEASED or beside.name not in NODES)]
    stage(repo, changed(bumped(repo), *(beside.change for beside in carried)))
    assert judged(repo) == sorted((finding for beside in carried for finding in REVEALED.get(beside.name, [])),
                                  key=lambda finding: finding[1])


def test_a_bump_carries_a_file_taken_out_of_the_debt(world):
    # refs: AC-draft-9c0c28-1, AC-119
    repo = repository(world, RELEASED[-1])
    land(repo, changed(held(repo), Change("citations.debt", [OWED])), "a file whose finding is debt", OWING)
    stage(repo, bumped(repo))
    assert judged(repo) == []
    stage(repo, changed(bumped(repo), Change("citations.debt")))
    assert judged(repo) == [("E-CITE-SECTION", f"{OWED}:3:5")]


def test_the_same_change_alone_passes_an_ordinary_commit(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """Each change of the criterion's table, both loosening and written alone in a commit of the tool's schema on a tree
    that holds no finding it could take away: what refuses it in a bump is the bump. `citations.debt` aside, which may
    list no file without a finding (E-DEBT-STALE)."""
    repo, refused = repository(world), {}
    for row in (row for row in ROWS if row.change.key != "citations.debt"):
        stage(repo, changed(base(), row.change))
        if found := judged(repo):
            refused[row.name] = found
    assert refused == {}, refused


@pytest.mark.parametrize("name", ["cite_policy, strict removed", "lifetime, temporary removed"])
def test_a_bump_that_drops_the_key_that_refuses_its_line_is_refused_for_the_key(world, name):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """The bump alone is refused for the line; the one that drops the key is never let through for it."""
    [row] = [row for row in ROWS if row.name == name]
    repo = repository(world, RELEASED[-1])
    stage(repo, bumped(repo), {"docs/plan.md": PLANTED["docs/plan.md"]})
    assert row.finding in judged(repo)
    stage(repo, changed(bumped(repo), row.change))
    assert judged(repo) == [("E-CHECK-BUMP", CONFIG)]


# -- Compared as written ----------------------------------------------------------------------------------------------

WRITTEN = {"project.scope": "classed", "project.slugs": "ascii", "scopes.pub.url": "https://example.org/pub.git"}


def test_the_tables_a_fetch_reads_are_compared_as_written(world):
    # refs: AC-draft-9c0c28-1, RUL-208
    """`[project]` and `[scopes]` of a Default branch that writes them out: each key removed, a default's included, or
    changed, is a change of its table."""
    repo = repository(world, RELEASED[-1])
    land(repo, changed(held(repo), *(Change(key, value) for key, value in WRITTEN.items())), "the tables written out")
    alone = bumped(repo)
    stage(repo, alone)
    assert judged(repo) == []
    for change in (*(Change(key) for key in WRITTEN), Change("project.scope", "other"), Change("project.name", "other"),
                   Change("scopes.pub.url", "https://example.org/other.git")):
        stage(repo, changed(alone, change))
        assert refused_by_name(repo, Beside(change.key, change, "E-CHECK-BUMP")) is None, change


def test_the_allocator_and_the_default_branch_are_compared_as_written(world):
    # refs: AC-draft-9c0c28-1, RUL-208
    """`allocator.remote` names another remote of the same `main`; in Local mode, `project.default_branch` another
    branch at the same commit. Neither passes with the bump."""
    repo = repository(world, RELEASED[-1])
    repo.git("remote", "add", "upstream", str(repo.bare))
    repo.git("fetch", "-q", "upstream")
    repo.git("remote", "set-head", "upstream", "main")
    stage(repo, changed(bumped(repo), Change("allocator.remote", "upstream")))
    assert [error["code"] for error in findings(repo)] == ["E-CHECK-BUMP"]
    local = upgraded(world, "local", RELEASED[-1], name="local")
    local.git("branch", "other")
    stage(local, changed({**held(local), "schema": TOOL}, Change("project.default_branch", "other")))
    assert [error["code"] for error in findings(local)] == ["E-CHECK-BUMP"]

