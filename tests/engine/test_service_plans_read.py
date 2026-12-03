"""AC-376 (ADR-26.2.24.3, RUL-167.4, RUL-167.8): a `--plan` reads the remote without moving a ref, refuses only what its
command refuses, and `mint --plan` previews every Registry.

`sync --plan`, `retire --plan` and `mint --plan` read the default branch and the ledgers of the remote by one
`git ls-remote` and one `git fetch --no-auto-maintenance --no-write-fetch-head --refmap=`: no ref of the clone moves,
its remote-tracking ref, its fetched Ledger refs and its high-water marks included, and no `FETCH_HEAD` is written,
even with `remote.origin.fetch` mapping `refs/tessera/*`. Each computes against the heads it read."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "plans"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
MIRROR = "+refs/tessera/*:refs/tessera/mirror/*"
"""A fetch refspec mapping every Tessera ref: a plain `git fetch` would move refs under it."""


def landed(world, clone: Path, title: str) -> str:
    """Mint in `clone`, commit and push the entry to `main`; its id."""
    minted = ok(world.tessr(clone, "mint", "adr", title, "--json"), f"mint {title!r}")
    world.commit_all(clone, f"adr: {title}")
    world.git(clone, "push", "-q", "origin", "main")
    return minted.json()["id"]


def stale(world) -> tuple[Path, Path, Path]:
    """AC-376's fixture: a remote whose `main` and `adr` Ledger the minter B moved past the view of A, a clone that
    fetched them at DEC-2 and maps `refs/tessera/*` in `remote.origin.fetch`. Returns the remote, B and A."""
    remote = world.seeded_remote(REGISTRIES)
    minter = world.clone(remote, "B")
    landed(world, minter, "One")
    landed(world, minter, "Two")
    clone = world.clone(remote, "A")
    ok(world.tessr(clone, "setup", "converge"), "converge in A")
    world.git(clone, "config", "--add", "remote.origin.fetch", MIRROR)
    assert landed(world, minter, "Three") == "DEC-3"
    return remote, minter, clone


def held(world, clone: Path) -> tuple[str, bytes | None, bool]:
    """Every ref of `clone`, its high-water marks' bytes, and whether a `FETCH_HEAD` exists."""
    marks = clone / ".git/tessera/high-water.json"
    return (world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)"),
            marks.read_bytes() if marks.exists() else None, (clone / ".git/FETCH_HEAD").exists())


PLANS = (("sync", "--plan"), ("retire", "DEC-1", "--force", "--plan"), ("mint", "adr", "Next", "--plan"))


def test_ac376_each_plan_reads_the_remote_and_moves_no_ref(world):
    remote, _, clone = stale(world)
    (clone / ".git/FETCH_HEAD").unlink(missing_ok=True)
    before = held(world, clone)
    tracked = world.git(clone, "rev-parse", "refs/remotes/origin/main")
    main = world.git(remote, "rev-parse", "main")
    answers = {argv[0]: ok(world.tessr(clone, *argv), " ".join(argv)) for argv in PLANS}
    assert held(world, clone) == before, "a plan moves no ref, no high-water mark, and writes no FETCH_HEAD"
    synced = answers["sync"].out.splitlines()
    assert synced[0] == f"read from origin (not fetched): default branch main {tracked[:12]}..{main[:12]}", synced
    assert not any(line.startswith("fetched from origin") for line in synced), synced
    assert answers["mint"].out.splitlines()[:2] == ["would mint DEC-4\tdocs/adr/DEC-4.md", "# DEC-4 — Next"], \
        answers["mint"].out
    assert answers["retire"].out.startswith('would retire DEC-1 "One"'), answers["retire"].out
    assert held(world, clone) == before


def test_ac376_mint_plan_previews_a_registry_with_no_global_registry_declared(world):
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, REGISTRIES)
    planned = world.tessr(repo, "mint", "adr", "X", "--plan")
    assert planned.code == 0 and "E-MINT-REGISTRY" not in planned.err, planned.out + planned.err
    assert planned.out.splitlines()[0] == "would mint DEC-2\tdocs/adr/DEC-2.md", planned.out
    assert not (repo / "docs/adr/DEC-2.md").exists()
    assert world.git(repo, "status", "--porcelain") == ""


def test_ac376_local_mode_sync_plan_prints_no_fetch_and_no_read_line(world):
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, REGISTRIES)
    out = ok(world.tessr(repo, "sync", "--plan"), "sync --plan").out
    assert "fetched from" not in out and "read from" not in out, out


ITEMS = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "item"
shape = "token"
syntax = "{{#{label}}} "
"""
"""A form labelling list items `{#D4} `; its syntax changed to `D4. ` is a migration that rewrites each entry."""
ENTRY = "# DEC-1 — One\n\n- {#D4} Ledger is per registry.\n"


def dirty_plan(world, repo: Path, argv: tuple[str, ...], then: str, same: bool = True) -> None:
    """`argv`, a plan, on a clean tree, then with `docs/adr/DEC-1.md`, a file it writes, modified and unstaged: the
    same plan (a migration's diff is computed from the bytes it reads, so `same` is False there), then `E-REWRITE-DIRTY`
    naming that file with its `next:`, `then` (ADR-26.2.9), exit 1, nothing written."""
    clean = ok(world.tessr(repo, *argv), " ".join(argv))
    assert clean.out, f"the premise: the plan has something to print:\n{clean.out}"
    write_lf(repo / "docs/adr/DEC-1.md", ENTRY + "\nEdited.\n")
    status = world.git(repo, "status", "--porcelain")
    refused = world.tessr(repo, *argv)
    assert refused.code == 1 and (refused.out == clean.out if same else refused.out.startswith(
        "--- a/docs/adr/DEC-1.md\n")), (refused.out, clean.out)
    assert refused.err.splitlines() == [
        "tessr: error[E-REWRITE-DIRTY]: docs/adr/DEC-1.md: it would write files with uncommitted changes, which git "
        "restore could not give back; expected committed files, found docs/adr/DEC-1.md.",
        f"  next: {then}"], refused.err
    assert world.git(repo, "status", "--porcelain") == status
    world.git(repo, "checkout", "-q", "--", "docs/adr/DEC-1.md")


def test_ac376_a_move_plan_over_a_modified_file_prints_the_plan_then_the_refusal(world):
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": ENTRY}, REGISTRIES, adopt=("docs/adr",))
    dirty_plan(world, repo, ("registry", "move", "adr", "--path", "docs/decisions", "--plan"),
               "commit those changes, then run it again: tessr registry move adr --path docs/decisions")


def test_ac376_a_migrate_plan_over_a_modified_file_prints_the_plan_then_the_refusal(world):
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": ENTRY}, REGISTRIES + ITEMS, adopt=("docs/adr",))
    world.write_config(repo, REGISTRIES + ITEMS.replace('syntax = "{{#{label}}} "', 'syntax = "{label}. "'),
                       remote="")
    dirty_plan(world, repo, ("registry", "migrate", "adr", "--plan"),
               "commit those changes in a commit that leaves out .tessera/registries.toml, then run it again: tessr "
               "registry migrate adr", same=False)


def test_ac376_a_ledger_behind_the_high_water_mark_refuses_each_plan_as_its_command(world):
    remote, minter, clone = stale(world)
    ok(world.tessr(clone, "system", "fetch"), "system fetch in A")
    older = world.git(remote, "rev-parse", "refs/tessera/alloc/adr~1")
    world.git(remote, "update-ref", "refs/tessera/alloc/adr", older)
    (clone / ".git/FETCH_HEAD").unlink(missing_ok=True)
    before = held(world, clone)
    planned = {argv[0]: world.tessr(clone, *argv) for argv in PLANS}
    assert held(world, clone) == before, "a refused plan moves no ref"
    acted = world.tessr(clone, "sync")
    code = acted.err.split("]", 1)[0]
    assert acted.code != 0 and code.startswith("tessr: error["), acted.err
    for name, result in planned.items():
        assert (result.code, result.err.split("]", 1)[0]) == (acted.code, code), (name, result.err, acted.err)
