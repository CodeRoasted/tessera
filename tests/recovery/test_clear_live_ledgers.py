"""What `tessr setup clear` and `tessr ledger purge` must never take from a team: a ledger the default branch declares
again, a ledger that moved since the plan read it, and the numbers granted before the clear (ADR-13.2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.installed import (CONFIGURATION, LEXICON, before_push, configured, decision, drop_row, edit, installed, land,
                               ok, rename_row, with_names)

ALLOC = "refs/tessera/alloc/adr"
JOBS = """
[registries.job]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.job.storage]
kind = "directory"
path = "docs/job"
"""


def plan(world, repo: Path) -> dict:
    return ok(world, repo, "setup", "clear", "--plan", "--json").json()


def confirm(world, repo: Path, planned: dict, **options):
    return world.tessr(repo, "setup", "clear", "--confirm", planned["project"], "--digest", planned["digest"], "--json",
                       **options)


def first_run_landed(world, repo: Path) -> None:
    """The clear's first run, which removes the configuration from the tree, and its commit on the default branch."""
    applied = confirm(world, repo, plan(world, repo))
    assert applied.code == 0, applied.out + applied.err
    land(world, repo, "Clear Tessera")


def put_back(world, remote: Path) -> Path:
    """Another clone, whose person changes the team's mind: the clear's commit reverted and landed."""
    other = world.clone(remote, "colleague")
    world.git(other, "revert", "--no-edit", "HEAD")
    world.git(other, "push", "-q", "origin", "main")
    ok(world, other, "init")
    return other


# -- a registry the default branch declares again ---------------------------------------------------------------------

@pytest.mark.parametrize("planned_before", [False, True], ids=["planned-after-it-landed", "planned-before-it-landed"])
def test_the_clears_second_run_deletes_no_ledger_once_the_configuration_landed_again(world, planned_before):
    # refs: AC-462, ADR-13.2
    a, remote = installed(world)
    decision(world, a, "One")
    land(world, a)
    first_run_landed(world, a)
    early = plan(world, a) if planned_before else None
    put_back(world, remote)
    before = world.remote_refs(remote)
    assert ALLOC in before, before
    confirm(world, a, early or plan(world, a))
    assert world.remote_refs(remote) == before, "the default branch declares adr again, and its ledger is gone"


def test_a_purge_deletes_no_ledger_once_its_registry_is_declared_again(world):
    # refs: AC-130, ADR-13.2
    a, remote = installed(world)
    configured(a, JOBS)
    decision(world, a, "One")
    land(world, a)
    ok(world, a, "init")
    ok(world, a, "retire", "DEC-1", "--now", "--force")
    world.git(a, "rm", "-q", "docs/adr/DEC-1.md")
    text = (a / CONFIGURATION).read_text("utf-8")
    start = text.index("[registries.adr]")
    edit(a / CONFIGURATION, text[start:text.index("[registries.job]")], "")
    land(world, a, "Withdraw the decisions")
    put_back(world, remote)
    before = world.remote_refs(remote)
    planned = world.tessr(a, "ledger", "purge", "adr", "--plan", "--json")
    if planned.code == 0:
        world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", planned.json()["digest"], "--json")
    assert world.remote_refs(remote) == before, "the default branch declares adr again, and its ledger is gone"


# -- a ledger that moved after the last read --------------------------------------------------------------------------

def moves(remote: Path) -> str:
    """The source that grants on the remote's `adr` ledger, as another clone's mint would: a child of its head."""
    return (f'head = git("-C", {str(remote)!r}, "rev-parse", {ALLOC!r})\n'
            f'env = ["-c", "user.name=T", "-c", "user.email=t@example.invalid"]\n'
            f'new = git("-C", {str(remote)!r}, *env, "commit-tree", head + "^{{tree}}", "-p", head, "-m", "a grant")\n'
            f'git("-C", {str(remote)!r}, "update-ref", {ALLOC!r}, new)')


def test_a_ledger_that_moved_after_the_clears_last_read_is_not_deleted(world):
    # refs: AC-462, ADR-13.2
    a, remote = installed(world)
    decision(world, a, "One")
    land(world, a)
    first_run_landed(world, a)
    planned = plan(world, a)
    before = world.remote_refs(remote)
    ok(world, a, "system", "engine", "stop")
    applied = confirm(world, a, planned, env=before_push(world, "racing", moves(remote)))
    after = world.remote_refs(remote)
    assert after.get(ALLOC) not in (None, before[ALLOC]), f"the grant made meanwhile is lost: {after}"
    assert applied.code != 0 and applied.error()["code"] == "E-CLEAR-MOVED", applied.out


def test_a_ledger_that_moved_after_the_purges_last_read_is_not_deleted(world):
    # refs: AC-130, ADR-13.2
    a, remote = installed(world)
    configured(a, JOBS)
    decision(world, a, "One")
    land(world, a)
    ok(world, a, "init")
    text = (a / CONFIGURATION).read_text("utf-8")
    edit(a / CONFIGURATION, text[text.index("[registries.adr]"):text.index("[registries.job]")], "")
    land(world, a, "Withdraw the decisions")
    planned = ok(world, a, "ledger", "purge", "adr", "--plan", "--json").json()
    before = world.remote_refs(remote)
    ok(world, a, "system", "engine", "stop")
    applied = world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", planned["digest"], "--json",
                          env=before_push(world, "racing", moves(remote)))
    after = world.remote_refs(remote)
    assert after.get(ALLOC) not in (None, before[ALLOC]), f"the grant made meanwhile is lost: {after}"
    assert applied.code != 0 and applied.error()["code"] == "E-PURGE-MOVED", applied.out


# -- the numbers a clear keeps taken ----------------------------------------------------------------------------------

def counters(world, remote: Path) -> dict[str, int]:
    """The counters the clear's record on the remote keeps, by prefix."""
    lines = world.git(remote, "show", "refs/tessera/cleared:counters", check=False).splitlines()
    return {prefix: int(counter) for prefix, counter, _ in (line.split("\t") for line in lines)}


def cleared(world, repo: Path) -> None:
    first_run_landed(world, repo)
    applied = confirm(world, repo, plan(world, repo))
    assert applied.code == 0, applied.out + applied.err


def granted_and_dropped(world) -> tuple[Path, Path, list[str]]:
    """A clone that minted three decisions and committed none, its remote, and the ledger's heads: before the first
    grant, then after each."""
    a, remote = installed(world)
    heads = [world.remote_refs(remote)[ALLOC]]
    for title in ("One", "Two", "Three"):
        path = ok(world, a, "mint", "adr", title, "--json").json()["path"]
        (a / path).unlink()
        heads.append(world.remote_refs(remote)[ALLOC])
    return a, remote, heads


def test_a_number_this_clone_saw_granted_is_not_granted_again_after_a_rewound_ledger_is_cleared(world):
    # refs: AC-461, ADR-13.2
    a, remote, heads = granted_and_dropped(world)
    world.git(remote, "update-ref", ALLOC, heads[0])
    assert json.loads((a / ".git/tessera/high-water.json").read_text("utf-8"))["adr"]["counter"] == 3
    cleared(world, a)
    ok(world, a, "init", "--defaults")
    edit(a / CONFIGURATION, 'prefix = "ADR"', 'prefix = "DEC"')
    land(world, a, "Declare Tessera registries")
    ok(world, a, "init")
    minted = ok(world, a, "mint", "adr", "Other", "--json").json()
    assert minted["id"] == "DEC-4", "DEC-1 to DEC-3 were granted before the clear"


def test_a_clear_records_the_counter_this_clone_saw_where_the_ledger_went_back(world):
    # refs: AC-461, ADR-13.2
    a, remote, heads = granted_and_dropped(world)
    world.git(remote, "update-ref", ALLOC, heads[1])
    cleared(world, a)
    assert counters(world, remote) == {"DEC": 3}


def test_a_clear_records_the_counter_of_a_ledger_a_reset_set_aside(world):
    # refs: AC-461, ADR-13.2
    a, remote, heads = granted_and_dropped(world)
    world.git(remote, "update-ref", "refs/tessera/reset/adr/1", heads[3])
    world.git(remote, "update-ref", ALLOC, heads[1])
    cleared(world, world.clone(remote, "fresh"))
    assert counters(world, remote) == {"DEC": 3}


def test_a_clear_records_the_counter_of_a_purged_registrys_floor(world):
    # refs: AC-461, ADR-13.2
    a, remote = installed(world)
    configured(a, JOBS)
    land(world, a)
    ok(world, a, "init")
    ok(world, a, "mint", "job", "A task")
    (a / "docs/job/JOB-1.md").unlink()
    edit(a / CONFIGURATION, JOBS, "\n")
    land(world, a, "Withdraw the jobs")
    planned = ok(world, a, "ledger", "purge", "job", "--plan", "--json").json()
    ok(world, a, "ledger", "purge", "job", "--confirm", "job", "--digest", planned["digest"])
    cleared(world, a)
    assert counters(world, remote) == {"JOB": 1}


# -- what the plan says will be lost ----------------------------------------------------------------------------------

def test_the_clears_plan_names_a_retired_entry_whose_file_is_gone(world):
    # refs: AC-354, ADR-13.2
    a, _ = installed(world)
    for title in ("One", "Two"):
        decision(world, a, title)
    land(world, a)
    ok(world, a, "retire", "DEC-1", "--by", "DEC-2", "--now")
    world.git(a, "rm", "-q", "docs/adr/DEC-1.md")
    land(world, a)
    first_run_landed(world, a)
    lost = plan(world, a)["not_rebuilt"]
    assert "DEC-1" in [row["id"] for row in lost], f"a reinstall cannot rebuild that DEC-2 replaced DEC-1: {lost}"


def test_the_clears_plan_names_a_retired_name(world):
    # refs: AC-354, ADR-13.2
    a, _ = installed(world)
    with_names(world, a, "Gate", "Lamp")
    ok(world, a, "retire", "WORD-1", "--now", "--force")
    drop_row(a, "Gate")
    land(world, a)
    first_run_landed(world, a)
    text = ok(world, a, "setup", "clear", "--plan").out
    assert "WORD-1" in text or "Gate" in text, f"a reinstall can grant the withdrawn name again:\n{text}"


def test_the_clears_plan_says_what_becomes_of_a_retired_name_and_of_one_never_landed(world):
    # refs: AC-461, ADR-13.2
    a, _ = installed(world)
    with_names(world, a, "Gate")
    ok(world, a, "retire", "--name", "Gate", "--by", "Portal", "--now")
    rename_row(a, "Gate", "Portal")
    land(world, a, "Gate is now Portal")
    assert ok(world, a, "mint", "lexicon", "Alcove", "--json").json()["id"] == "WORD-2"
    drop_row(a, "Alcove")
    first_run_landed(world, a)
    text = ok(world, a, "setup", "clear", "--plan").out
    lines = text.splitlines()
    assert ('the name "Gate" of WORD-1 retired, it can be granted again; its successor "Portal" is forgotten'
            in lines), text
    assert not [line for line in lines if line.startswith("WORD-1 retired")], f"WORD-1 stays active as Portal:\n{text}"
    assert ('WORD-2 pending, its name "Alcove" never on main: the number stays taken; once its row lands after a '
            f"reinstall, it takes a new number: tessr adopt {LEXICON}#Alcove --plan") in lines, text
    first = plan(world, a)["not_rebuilt"][0]
    assert (first["id"], first.get("name")) == ("WORD-1", "Gate"), first
