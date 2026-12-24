"""The lines `tessr sync` and `tessr fix confirm` write on a branch for its landing: proofs the branch holds, computed
whatever the working tree holds uncommitted."""

from __future__ import annotations

import pytest

from support.landedrepo import FIRST, MOVES, document, errors, landed, unhooked, write


def test_sync_confirms_no_section_the_branch_never_proved(world):
    # refs: ADR-6.2, AC-57
    """`main` replaced the cited section 3 and moved section 2 after it. `sync` rewrites the line that cites both; the
    other file, which nobody touched, keeps its broken Citation."""
    one, two = ("One", "Text one."), ("Two", "Text two.")
    repo = landed(world, {FIRST: document(one, two, ("Three", "Text three."))})
    world.git(repo, "switch", "-q", "-c", "late")
    write(repo, {"both.md": "See DEC-1.2 and DEC-1.3.\n", "other.md": "Elsewhere, DEC-1.3.\n"})
    unhooked(world, repo, "Cite the sections")
    world.git(repo, "switch", "-q", "main")
    write(repo, {FIRST: document(one, ("Fresh", "Fresh body."), ("Different", "Other body."), two)})
    unhooked(world, repo, "Restructure", push=True)
    world.git(repo, "switch", "-q", "late")
    world.git(repo, "merge", "-q", "--no-verify", "-m", "Take main in", "main")
    broken = ("E-CITE-IDENTITY", "other.md:1:12")
    assert broken in errors(world, repo)
    world.tessr(repo, "sync")
    moves = (repo / MOVES).read_text("utf-8") if (repo / MOVES).exists() else ""
    assert broken in errors(world, repo), f"cleared by {MOVES}: {moves!r}"


@pytest.mark.parametrize("command", [("sync",), ("sync", "--plan"), ("fix", "confirm", "DEC-1.2")],
                         ids=["sync", "sync --plan", "fix confirm"])
def test_the_landing_lines_are_computed_with_uncommitted_lines_in_a_citing_file(world, command):
    # refs: ADR-6.2, AC-57
    repo = landed(world, {"plan.md": "Cites DEC-1.1.\n", "other.md": "Cites DEC-1.2.\n"})
    world.git(repo, "switch", "-q", "-c", "topic")
    write(repo, {FIRST: document(("Uno", "Text one."), ("Two", "Text two."))})
    unhooked(world, repo, "Rename section 1")
    if command[0] == "fix":
        write(repo, {FIRST: document(("Uno", "Text one."), ("Zwei", "Edited."))})
    write(repo, {"plan.md": "Cites DEC-1.1.\n\nA new line cites DEC-1.1.\n"})
    done = world.tessr(repo, *command, "--json")
    assert done.code == 0, done.out


def test_an_uncommitted_line_above_a_citation_does_not_lose_its_landing_line(world):
    # refs: ADR-6.2, AC-57
    """The branch renames the cited section in place, then edits its body, so the landing needs a `confirm` line. The
    citing file holds a second line of the branch's, and an uncommitted one above both."""
    repo = landed(world, {"plan.md": "Cites DEC-1.1.\n"})
    world.git(repo, "switch", "-q", "-c", "topic")
    write(repo, {FIRST: document(("Uno", "Text one."), ("Two", "Text two."))})
    unhooked(world, repo, "Rename section 1")
    write(repo, {FIRST: document(("Uno", "Edited."), ("Two", "Text two.")),
                 "plan.md": "Cites DEC-1.1.\nA line of the branch.\n"})
    unhooked(world, repo, "Edit its body")
    write(repo, {"plan.md": "A new line.\nCites DEC-1.1.\nA line of the branch.\n"})
    done = world.tessr(repo, "sync")
    assert done.code == 0, done.out + done.err
    unhooked(world, repo, "What sync wrote")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "Land", "topic")
    assert errors(world, repo, "--tree", "HEAD") == [], done.out
