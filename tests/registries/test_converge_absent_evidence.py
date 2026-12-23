"""The evidence that a Ledger this remote no longer holds granted numbers (ADR-2.2): a number a commit after the
declaration added, that the declaring commit's tree does not state. It is read for every kind of Registry and over the
whole history since, and a folder moved with its declaration adds no number."""

from __future__ import annotations

from support.landed import DEC, FILES, HEAD, ONE, TWO, config, land, landed_repo, ledger, ran
from support.world import write_lf

RULES = """
[registries.rule]
prefix = "RULE"
title = "Rules"
counter_start = 1

[registries.rule.storage]
kind = "file"
path = "docs/rules.md"

[registries.rule.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
FIRST = "# Rules\n\n## RULE-1 — One\n\nText.\n"
SECOND = FIRST + "\n## RULE-2 — Two\n\nText.\n"
THREE = "docs/dec/DEC-3.md"


def without_its_ledger(world, repo, key: str) -> None:
    """A clone of a remote that holds the branch and no ref of Tessera, as a fork made by `git clone --bare` is."""
    for ref in world.remote_refs(world.root / "remote.git"):
        world.git(world.root / "remote.git", "update-ref", "-d", ref)
    assert ledger(world, repo, key) is None


def refused(world, key: str, number: str) -> None:
    fork = world.clone(world.root / "remote.git", "fork")
    answered = world.tessr(fork, "setup", "converge", "--json")
    assert answered.code == 1, f"a new Ledger was made, which would grant {number} again:\n{answered.out}"
    error = answered.error()
    assert error["code"] == "E-ALLOC-ABSENT" and number in error["message"], error
    assert ledger(world, fork, key) is None


def test_a_file_registry_whose_history_shows_a_grant_gets_no_second_ledger(world):
    # refs: ADR-2.2, AC-460
    repo = landed_repo(world, HEAD + RULES, {"docs/rules.md": FIRST}, converged=False)
    land(world, repo, {"docs/rules.md": SECOND})
    without_its_ledger(world, repo, "rule")
    refused(world, "rule", "RULE-2")


def test_a_number_landed_then_deleted_is_still_evidence_of_a_ledger(world):
    # refs: ADR-2.2, AC-460
    repo = landed_repo(world, converged=False)
    land(world, repo, {THREE: "# Three\n"})
    (repo / THREE).unlink()
    land(world, repo)
    without_its_ledger(world, repo, "dec")
    refused(world, "dec", "DEC-3")


def test_a_folder_moved_before_the_first_convergence_is_no_evidence(world):
    # refs: ADR-2.2, AC-460
    repo = landed_repo(world, HEAD + DEC, FILES, converged=False)
    world.git(repo, "mv", "docs/dec", "docs/choices")
    write_lf(config(repo), config(repo).read_text("utf-8").replace("docs/dec", "docs/choices"))
    land(world, repo)
    assert not (repo / ONE).exists() and not (repo / TWO).exists()
    converged = ran(world.tessr(repo, "setup", "converge", "--json"))
    assert ledger(world, repo, "dec") is not None, converged.out
