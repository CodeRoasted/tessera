"""What the cases promise of an Entry and its file: a mint interrupted halfway leaves a pending number, whose document is
written and relinked, or which is retired, and which no later mint gives again (UC-6.20); and a relink to the wrong file
is undone by deleting its line (UC-6.7)."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES, write_lf


def converged(world):
    """A clone whose ledgers are converged, and a second clone of its remote."""
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clone, other = world.clone(remote, "clone"), world.clone(remote, "other")
    assert world.tessr(clone, "setup", "converge").code == 0
    return clone, other


def ok(result):
    assert result.code == 0, result.out + result.err
    return result


def states(world, clone) -> dict[str, str]:
    """Each Entry of `dec` with its state, as `tessr status dec` prints it."""
    lines = ok(world.tessr(clone, "status", "dec")).out.splitlines()
    rows = [line.split(" · ") for line in lines if line.startswith("DEC-")]
    return {row[0].split(" ", 1)[0]: row[1] for row in rows}


def test_a_number_whose_file_was_never_written_reads_pending_and_is_relinked_or_retired_never_granted_again(world):
    """The second clone sees neither file: a number whose document reached no branch of the remote stays taken."""
    clone, other = converged(world)
    for title in ("One", "Two"):
        ok(world.tessr(clone, "mint", "dec", title))
    for n in (1, 2):  # what an interrupted mint leaves: the Ledger's row, and no file
        (clone / f"docs/dec/DEC-{n}.md").unlink()
    assert states(world, clone) == {"DEC-1": "pending", "DEC-2": "pending"}
    assert ok(world.tessr(other, "mint", "dec", "Elsewhere", "--json")).json()["id"] == "DEC-3"
    write_lf(clone / "docs/dec/one.md", "# DEC-1 — One\n")
    ok(world.tessr(clone, "relink", "DEC-1", "docs/dec/one.md"))
    ok(world.tessr(clone, "retire", "DEC-2", "--now", "--reason", "Interrupted"))
    assert states(world, clone) == {"DEC-1": "relinked", "DEC-2": "retired", "DEC-3": "pending"}
    assert ok(world.tessr(clone, "mint", "dec", "Four", "--json")).json()["id"] == "DEC-4"
    world.git(clone, "add", ".")
    ok(world.tessr(clone, "check", "--tree", "staged"))


def test_deleting_the_line_of_a_relink_to_the_wrong_file_unties_it_and_the_right_file_takes_its_place(world):
    """Before the line is recorded (UC-6.7): the Entry reads unbound again, and relinks to the file it should have."""
    clone, _ = converged(world)
    ok(world.tessr(clone, "mint", "dec", "One"))
    world.commit_all(clone, "DEC-1")
    world.git(clone, "push", "-q", "origin", "main")
    (clone / "docs/dec/DEC-1.md").unlink()
    write_lf(clone / "docs/dec/right.md", "# DEC-1 — One\n\nMoved and edited in one step.\n")
    write_lf(clone / "docs/dec/wrong.md", "# Another document\n")
    before = states(world, clone)
    moves = clone / ".tessera/moves"
    held = moves.read_bytes() if moves.is_file() else b""
    ok(world.tessr(clone, "relink", "DEC-1", "docs/dec/wrong.md"))
    assert states(world, clone) != before, "the relink tied nothing"
    moves.write_bytes(held)
    assert states(world, clone) == before == {"DEC-1": "unbound"}
    assert ok(world.tessr(clone, "relink", "DEC-1", "docs/dec/right.md", "--json")).json()["path"] == "docs/dec/right.md"
    assert states(world, clone) == {"DEC-1": "relinked"}, "the right file did not take the wrong one's place"
