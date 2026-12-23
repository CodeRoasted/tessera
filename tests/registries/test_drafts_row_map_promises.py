"""AC-275: the row a text key names keeps the Provisional id it was drafted under in the Ledger's map once it is
granted, so what cites the draft from another branch still finds the entry."""

from __future__ import annotations

from support.drafts import DRAFTS_REGISTRIES, FILES

NOTES = "refs/tessera/alloc/notes"


def test_a_text_keyed_rows_draft_id_is_in_the_ledgers_map_once_a_sync_grants_the_row(world):
    # refs: AC-275
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    clone = world.clone(remote, "c")
    minted = world.tessr(clone, "mint", "notes", "Quokka", "--provisional", "--json")
    assert minted.code == 0, minted.out
    draft = minted.json()["id"]
    assert world.tessr(clone, "sync").code == 0
    assert world.ledger_file(remote, NOTES, "entries").split("\t")[2].startswith("#quokka")
    assert world.ledger_file(remote, NOTES, "map") == f"draft\t{draft}\tNOTE-1\n"
