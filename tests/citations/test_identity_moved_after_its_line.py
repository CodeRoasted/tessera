"""A cited section renamed on a branch, its line written, then moved there (ADR-6.2): what `tessr sync` leaves, and what
a Citation of the old Address, added to `main` meanwhile, is told once the branch lands."""

from __future__ import annotations

import pytest

from support.landedrepo import FIRST, document, errors, landed, unhooked, write

TWO = ("Two", "Text two.")
MOVES = {"inserted": [("New", "New."), ("Uno", "Edited."), TWO], "exchanged": [TWO, ("Uno", "Edited.")]}


@pytest.mark.parametrize("moved", MOVES)
@pytest.mark.parametrize("line", ["sync", "fix confirm"])
def test_a_section_moved_after_its_line_lands_and_no_citation_changes_its_meaning_in_silence(world, line, moved):
    # refs: ADR-6.2, AC-57
    repo = landed(world, {"plan.md": "Cites DEC-1.1.\n"})
    world.git(repo, "switch", "-q", "-c", "topic")
    if line == "sync":
        write(repo, {FIRST: document(("Uno", "Text one."), TWO)})
        unhooked(world, repo, "Rename it")
    write(repo, {FIRST: document(("Uno", "Edited."), TWO)})
    unhooked(world, repo, "Edit it")
    assert world.tessr(repo, *(("sync",) if line == "sync" else ("fix", "confirm", "DEC-1.1"))).code == 0
    unhooked(world, repo, "Its line")
    write(repo, {FIRST: document(*MOVES[moved])})
    unhooked(world, repo, "Move it")
    done = world.tessr(repo, "sync")
    assert done.code == 0, done.out + done.err
    assert (repo / "plan.md").read_text("utf-8") == "Cites DEC-1.2.\n"
    unhooked(world, repo, "What sync wrote")
    assert errors(world, repo) == []
    world.git(repo, "switch", "-q", "main")
    write(repo, {"late.md": "Late, DEC-1.1.\n"})
    unhooked(world, repo, "Cite the old Address")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "Land", "topic")
    found = errors(world, repo, "--tree", "HEAD")
    assert found in ([("E-CITE-IDENTITY", "late.md:1:7")], [("E-CITE-STALE", "late.md:1:7")])
