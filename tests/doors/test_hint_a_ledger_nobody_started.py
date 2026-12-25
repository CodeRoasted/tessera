"""One team and one remote, no fork: a Registry is declared and landed, nobody runs the convergence, and a colleague then
lands a document that states its number, which the commit hook and `tessr check` pass. The remote holds the Ledgers of the
other registries and none of that one, so no fetch can bring it. The clone holds a declared Registry's Ledger: its
prompts are answered, not told that its ledgers were never fetched (the table of ADR-22.2.4)."""

from __future__ import annotations

from pathlib import Path

from support.unfetched import CONFIG, declared, land, never_fetched, ok, published
from support.world import write_lf


def a_team(world) -> Path:
    clone = never_fetched(world, published(world))
    ok(world.tessr(clone, "system", "fetch"))
    colleague = world.root / "first"
    write_lf(colleague / CONFIG, (colleague / CONFIG).read_text("utf-8") + declared("specs", "SPEC"))
    land(world, colleague, "a registry more")
    (colleague / "docs/specs").mkdir(parents=True, exist_ok=True)
    write_lf(colleague / f"docs/specs/SPEC-{1}.md", f"# SPEC-{1} — Berth\n\nA text.\n")
    land(world, colleague, "its first document")
    world.git(clone, "pull", "-q", "origin", "main")
    fetched = ok(world.tessr(clone, "system", "fetch"))
    assert "specs  ledger absent" in fetched.out, f"the premise: the remote holds no such Ledger: {fetched.out}"
    assert ok(world.tessr(clone, "check")).out.startswith("✓ 0 findings")
    return clone


def test_a_prompt_that_names_an_address_whose_ledger_is_here_is_answered(world):
    # refs: ADR-22.2.4, ADR-22.2.5, AC-560
    hinted = ok(world.tessr(a_team(world), "system", "hint", "see DOC-1", "--json")).json()
    assert [item["address"] for item in hinted["items"]] == ["DOC-1"], hinted
