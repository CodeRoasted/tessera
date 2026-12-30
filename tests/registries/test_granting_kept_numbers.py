"""A number that landed and was removed is given to no other document, and its own document keeps it: on real git, where
the history, the default branch and the Ledger say what was removed (ADR-2.2, *A removed number is never given again*).
The rule itself is judged on every case in `test_granting_every_case.py`. The names of the drafted criterion's scenes."""

from __future__ import annotations

import pytest

from support.ledgerlanded import ADR, intact, land, write_lf
from support.view import ok

OLD, OTHER, SEVEN = "docs/adr/005-old.md", "docs/adr/005-other.md", "docs/adr/007-seven.md"
TEXT = "# Old\n\nThe text of the old one.\n"


@pytest.mark.parametrize("brought", [OTHER, OLD], ids=["another document", "the same document"])
@pytest.mark.parametrize("beside", ["alone", "with the greatest", "once the greatest is claimed"])
def test_a_removed_number_goes_to_its_own_document_alone(world, brought, beside):
    """DOC-5 landed by hand and was removed, then DOC-7 landed. Alone, DOC-5 is below a landed number, which no act passes
    (AC-621), its own document's included."""
    remote, a = intact(world)
    write_lf(a / OLD, TEXT)
    land(world, a, "DOC-5 by hand")
    (a / OLD).unlink()
    write_lf(a / SEVEN, "# Seven\n\nThe text of seven.\n")
    removed = land(world, a, "DOC-5 removed, DOC-7 by hand")
    fresh = world.clone(remote, "fresh")
    if beside == "once the greatest is claimed":
        ok(world.tessr(fresh, "adopt", SEVEN), "the claim of DOC-7")
    write_lf(fresh / brought, TEXT if brought == OLD else "# Another\n\nNothing to do with the old one.\n")
    before = world.git(remote, "for-each-ref")
    said = world.tessr(fresh, "adopt", brought, *([SEVEN] if beside == "with the greatest" else []))
    if brought == OLD and beside != "alone":
        ok(said, "the same document")
        assert f"\n5\tactive\t{OLD.rpartition('/')[2]}\t" in "\n" + world.ledger_file(remote, ADR, "entries")
        return
    code = "E-ALLOC-LANDED" if brought == OLD else "E-ADOPT-NUMBER-TAKEN"
    assert said.code == 1 and f"error[{code}]" in said.err, said.out + said.err
    assert world.git(remote, "for-each-ref") == before, "nothing is adopted"
    if brought == OTHER:
        assert f"{OTHER}: DOC-5 is {OLD}, which {removed[:12]} removed; a removed number is never given again" in said.err, said.err
