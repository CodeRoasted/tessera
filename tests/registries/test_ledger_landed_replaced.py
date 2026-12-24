"""ADR-2.2 and ADR-5.2: a replace ref that hides from plain git a number that landed hides nothing from a grant, which is
refused `E-ALLOC-LANDED` as it is without one. Every remote is a local bare repository."""
from __future__ import annotations

import pytest

from support.ledgerlanded import ADR, intact, land, mint
from support.world import write_lf


@pytest.mark.parametrize("what", ["the tip", "the tip's tree"])
@pytest.mark.parametrize("act", ["mint", "adoption"])
def test_a_landed_number_is_not_given_again_where_a_replace_ref_hides_it(world, act, what):
    # refs: AC-draft-32b49e-1
    """DOC-5 landed at the tip and the Ledger lost its grant; in a clone, the tip reads as the commit before it."""
    remote, a = intact(world)
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five") == ["DOC-5"]
    tip = land(world, a, "DOC-5")
    world.git(remote, "update-ref", ADR, kept)
    fresh = world.clone(remote, "fresh")
    peeled = "^{tree}" if what == "the tip's tree" else ""
    world.git(fresh, "replace", f"{tip}{peeled}", f"{tip}^{peeled}")
    assert "005-five.md" not in world.git(fresh, "ls-tree", "-r", "--name-only", tip), "the premise: plain git hides it"
    write_lf(fresh / "docs/adr/loose.md", "# Loose\n")
    argv = ("mint", "adr", "Again") if act == "mint" else ("adopt", "docs/adr/loose.md")
    said = world.tessr(fresh, *argv)
    text = said.out + said.err
    assert said.code == 1 and f"DOC-5 landed on origin/main at {tip[:12]}" in text, f"DOC-5 is given twice: {text}"
    assert world.git(remote, "rev-parse", ADR) == kept, "a number was given"


def test_a_removed_number_is_not_given_again_where_a_grafts_file_cuts_the_history(world):
    # refs: AC-draft-32b49e-1
    """DOC-5 landed, then its file was removed, and the Ledger lost its grant; in a clone, `info/grafts` says that the tip
    has no parent."""
    remote, a = intact(world)
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five") == ["DOC-5"]
    land(world, a, "DOC-5")
    (a / "docs/adr/005-five.md").unlink()
    tip = land(world, a, "DOC-5 is removed")
    world.git(remote, "update-ref", ADR, kept)
    fresh = world.clone(remote, "fresh")
    write_lf(fresh / ".git/info/grafts", f"{tip}\n")
    said = world.tessr(fresh, "mint", "adr", "Again")
    assert said.code and "DOC-5\t" not in said.out, f"DOC-5 is given twice: {said.out}"
    assert world.git(remote, "rev-parse", ADR) == kept, "a number was given"
