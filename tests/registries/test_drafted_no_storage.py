"""A drafted mint whose storage folder cannot be made is refused as convergence refuses it, and is no defect."""

from __future__ import annotations

from support.linked import outcome, stranger


def test_a_drafted_mint_below_a_file_is_refused_by_its_storage(world):
    clone = stranger(world)
    world.git(clone.path, "switch", "-qc", "work")
    started = clone.run("draft", "start")
    assert started.code == 0, outcome(started)
    world.git(clone.path, "mv", "docs", "elsewhere")
    (clone.path / "docs").write_bytes(b"A file.\n")
    minted = clone.run("mint", "dec", "A title")
    assert minted.code == 1 and "error[E-CONVERGE-PATH]: dec: " in minted.err, outcome(minted)
    assert "docs/dec" in minted.err and "Traceback" not in minted.err, outcome(minted)
