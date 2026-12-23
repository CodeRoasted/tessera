"""A landed configuration that gives the key of one kind of Registry, whose Ledger holds active numbers, to the other
kind (ADR-1.2): a Registry that still owns an active number is never dropped, so convergence refuses, and nothing is
granted on that Ledger."""

from __future__ import annotations

from support.landed import DEC, HEAD, land, landed_repo, ledger, ran, write

LEXICON = "docs/lexicon.md"
NAMES = f"""
[global]
key = "KEY"
prefix = "NAME"
title = "Names"
files = ["{LEXICON}"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
TABLE = "# Lexicon\n\n| Id | Name | Aliases | Meaning |\n|---|---|---|---|\n"
OTHER = DEC.replace("registries.dec", "registries.other").replace('"DEC"', '"OTHER"').replace("docs/dec", "docs/other")
CONFIG = ".tessera/registries.toml"


def refused(world, repo, key: str, word: str) -> None:
    held = ledger(world, repo, key)
    converged = world.tessr(repo, "setup", "converge", "--json")
    minted = world.tessr(repo, "mint", key, word, "--json")
    assert ledger(world, repo, key) == held, f"the Ledger of {key} was written:\n{converged.out}{minted.out}"
    for answer in (converged, minted):
        assert answer.code == 1 and answer.error()["code"] == "E-CONVERGE-REMOVED", answer.out


def test_the_global_registry_never_takes_the_ledger_of_a_registry_with_active_numbers(world):
    # refs: ADR-1.2, AC-129
    repo = landed_repo(world)
    text = (repo / CONFIG).read_text("utf-8")
    write(repo, {CONFIG: text.replace(DEC, OTHER) + NAMES.replace("KEY", "dec").replace('"NAME"', '"DEC"'),
                 LEXICON: TABLE})
    assert "registries.dec]" not in (repo / CONFIG).read_text("utf-8")
    land(world, repo)
    refused(world, repo, "dec", "Word")


def test_a_registry_never_takes_the_ledger_of_a_global_registry_with_active_names(world):
    # refs: ADR-1.2, AC-129
    names = NAMES.replace("KEY", "names")
    repo = landed_repo(world, HEAD + DEC + names, {"docs/dec/DEC-1.md": "# One\n", LEXICON: TABLE})
    ran(world.tessr(repo, "mint", "names", "Cache"))
    land(world, repo)
    text = (repo / CONFIG).read_text("utf-8")
    taken = DEC.replace("registries.dec", "registries.names").replace('"DEC"', '"NAME"')
    write(repo, {CONFIG: text.replace(names, taken.replace("docs/dec", "docs/names"))})
    assert "[global]" not in (repo / CONFIG).read_text("utf-8")
    land(world, repo)
    refused(world, repo, "names", "Word")
