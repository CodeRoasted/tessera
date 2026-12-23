"""What a clear prints and records at three of its edges (ADR-13.2): the first run's last two lines, the witness of a
Ledger that granted no number though it holds a second commit, and the Default branch a second run reads in a clone that
also holds a mirror of the remote."""

from __future__ import annotations

from pathlib import Path

from support.recovery import first_run
from support.view import ok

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
DOCUMENT = {"docs/adr/ADR-1.md": "# ADR-1 — One\n\nBody.\n"}


def converged(world, files: dict[str, str]) -> tuple[Path, Path]:
    """A remote declaring `adr` over `files`, and the clone that converged it."""
    remote = world.seeded_remote(CONFIG, files)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    return remote, a


def test_ac462_the_first_run_ends_with_its_way_back_then_its_next_and_offers_no_number_to_free(world):
    # refs: AC-462
    _, a = converged(world, DOCUMENT)
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the first plan").json()
    ran = ok(world.tessr(a, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "the first run")
    assert ran.out.splitlines()[-2:] == [
        "if this clear was a mistake: git restore --staged --worktree . && tessr setup hooks",
        'next: git commit -m "Clear Tessera" && git push origin main && tessr setup clear --plan'], ran.out


def test_ac461_a_ledger_that_only_recorded_a_new_prefix_granted_no_number_and_adds_no_counter(world):
    # refs: AC-461
    remote, a = converged(world, {})
    world.write_config(a, CONFIG.replace('prefix = "ADR"', 'prefix = "DOC"'))
    world.commit_all(a, "a new prefix")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "setup", "converge"), "converge the prefix")
    assert world.git(remote, "rev-list", "--count", "refs/tessera/alloc/adr") == "2", "the prefix is a second commit"
    plan = first_run(world, a, remote)
    assert plan["phase"] == "ledgers" and plan["witness"]["counters"] == [], plan["witness"]


def test_ac462_the_second_run_reads_the_remote_the_configuration_named_never_a_mirror(world):
    # refs: AC-462
    remote, a = converged(world, DOCUMENT)
    first_run(world, a, remote)
    landed = world.git(a, "rev-parse", "origin/main")
    mirror = world.bare("mirror.git")
    world.git(a, "remote", "add", "backup", str(mirror))
    world.git(a, "commit", "-q", "--allow-empty", "--no-verify", "-m", "only on the mirror")
    world.git(a, "push", "-q", "backup", "main")
    world.record_default(a, mirror, name="backup")
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the second plan").json()
    ran = ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "second run")
    assert ran.out.splitlines()[-1] == (
        "to free these numbers when Tessera is installed again, once tessr init has drafted its configuration: "
        f"tessr setup horizon {landed}"), ran.out
