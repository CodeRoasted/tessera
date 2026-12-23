"""A ref whose key nothing declares, holding the Ledger of a declared Registry, as a wrong push and a withdrawal leave
it (ADR-34.2.5): whatever the refusal is, it never tells the user to retire the entries of the sound Registry."""

from __future__ import annotations

from support.installed import CONFIGURATION, edit, land
from support.world import World
from test_reset_wrong_ref import NOTES, mint, mistaken


def test_no_command_tells_a_fresh_clone_to_retire_the_entries_of_the_sound_registry(world: World):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    author, remote, _ = mistaken(world, "notes")
    edit(author / CONFIGURATION, NOTES, "\n")
    world.git(author, "rm", "-q", "-r", "docs/notes")
    land(world, author, "Withdraw the notes")
    fresh = world.clone(remote, "fresh")
    minted = mint(world, fresh, "adr", "Six")
    assert "retire DEC-1" not in minted.out, f"DEC-1 is a live entry of adr, whose own ref is sound: {minted.out}"
