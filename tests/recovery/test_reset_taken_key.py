"""A reset of a key the other kind of registry took (ADR-1.2): the epoch it would write replaces the rows of the
Registry that still owns active numbers, so the reset refuses as convergence does."""

from __future__ import annotations

from support.landed import DEC, land, landed_repo, ledger, write

CONFIG = ".tessera/registries.toml"
LEXICON = "docs/lexicon.md"
OTHER = DEC.replace("registries.dec", "registries.other").replace('"DEC"', '"OTHER"').replace("docs/dec", "docs/other")
TAKER = f"""
[global]
key = "dec"
prefix = "DEC"
title = "Names"
files = ["{LEXICON}"]

[global.rows]
on = "table"
column = "Name"
"""


def test_a_reset_never_writes_over_the_ledger_whose_key_a_global_registry_took(world):
    # refs: ADR-1.2, ADR-13.2
    repo = landed_repo(world)
    text = (repo / CONFIG).read_text("utf-8")
    write(repo, {CONFIG: text.replace(DEC, OTHER) + TAKER, LEXICON: "# Lexicon\n\n| Name | Meaning |\n|---|---|\n"})
    land(world, repo)
    held = ledger(world, repo, "dec")
    refused = world.tessr(repo, "ledger", "reset", "dec", "--plan", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-CONVERGE-REMOVED", refused.out
    assert ledger(world, repo, "dec") == held
