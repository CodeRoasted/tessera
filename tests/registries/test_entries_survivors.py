"""Two answers of `tessr resolve` for a retired Entry: one whose file is deleted, and one retired by a draft in a
repository that declares no Global registry. And what the staged tree's check finds beside a `relink` line already
committed."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import write_lf

CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
DOCUMENTS = {f"docs/adr/ADR-{n}.md": f"# ADR-{n} — Decision {n}\n\nBody.\n" for n in (1, 2)}


def converged(world) -> Path:
    """A clone of a remote that declares `adr` alone, `ADR-1` and `ADR-2` bound."""
    repo = world.clone(world.seeded_remote(CONFIG, DOCUMENTS), "a")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    return repo


def test_ac29_a_retired_entry_whose_file_is_deleted_still_resolves_as_retired(world):
    # refs: AC-29
    repo = converged(world)
    ok(world.tessr(repo, "retire", "ADR-1", "--by", "ADR-2", "--now"), "retire ADR-1")
    (repo / "docs/adr/ADR-1.md").unlink()
    resolved = world.tessr(repo, "resolve", "ADR-1", "--json")
    assert resolved.code == 0 and resolved.json()["state"] == "retired", resolved.out + resolved.err
    checked = world.tessr(repo, "check")
    assert checked.code == 0, checked.out + checked.err


def test_ac29_a_retirement_drafted_where_no_global_registry_is_declared_reads_as_retired(world):
    # refs: AC-29
    repo = converged(world)
    drafted = world.tessr(repo, "retire", "ADR-1", "--force")
    assert drafted.code == 0, drafted.out + drafted.err
    assert (repo / ".tessera/moves").read_text("utf-8").splitlines() == ["retire\tADR-1\t0"]
    resolved = world.tessr(repo, "resolve", "ADR-1", "--json")
    assert resolved.code == 0 and resolved.json()["state"] == "retired", resolved.out + resolved.err


def test_ac30_an_unregistered_file_staged_with_a_storage_change_after_a_committed_relink_is_refused(world):
    # refs: AC-30
    repo = converged(world)
    world.git(repo, "checkout", "-q", "-b", "refactor")
    world.git(repo, "mv", "docs/adr/ADR-1.md", "docs/adr/one.md")
    write_lf(repo / "docs/adr/one.md", "# One\n\nMoved and rewritten.\n")
    ok(world.tessr(repo, "relink", "ADR-1", "docs/adr/one.md"), "relink ADR-1")
    world.commit_all(repo, "ADR-1 moved and relinked")
    table = repo / ".tessera/registries.toml"
    write_lf(table, table.read_text("utf-8").replace('path = "docs/adr"\n',
                                                     'path = "docs/adr"\nexclude = ["old/**"]\n'))
    write_lf(repo / "docs/adr/notes.md", "# Notes\n\nA new document.\n")
    world.git(repo, "add", "-A")
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert checked.code == 1, checked.out + checked.err
    assert [(error["code"], error["location"]) for error in checked.json()["errors"]] == [
        ("E-ENTRY-UNREGISTERED", "docs/adr/notes.md")], checked.out
