"""What the cases promise of a mint interrupted halfway (UC-6.20): it leaves a pending number, whose document is written
and relinked, or which is retired, and which no later mint gives again."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES, write_lf


def converged(world):
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    return clone


def ok(result):
    assert result.code == 0, result.out + result.err
    return result


def states(world, clone) -> dict[str, str]:
    """Each Entry of `dec` with its state, as `tessr status dec` prints it."""
    lines = ok(world.tessr(clone, "status", "dec")).out.splitlines()
    rows = [line.split(" · ") for line in lines if line.startswith("DEC-")]
    return {row[0].split(" ", 1)[0]: row[1] for row in rows}


def test_a_number_whose_file_was_never_written_reads_pending_and_is_relinked_or_retired_never_granted_again(world):
    clone = converged(world)
    for title in ("One", "Two"):
        ok(world.tessr(clone, "mint", "dec", title))
    for n in (1, 2):  # what an interrupted mint leaves: the Ledger's row, and no file
        (clone / f"docs/dec/DEC-{n}.md").unlink()
    assert states(world, clone) == {"DEC-1": "pending", "DEC-2": "pending"}
    write_lf(clone / "docs/dec/one.md", "# DEC-1 — One\n")
    ok(world.tessr(clone, "relink", "DEC-1", "docs/dec/one.md"))
    ok(world.tessr(clone, "retire", "DEC-2", "--now", "--reason", "Interrupted"))
    assert states(world, clone) == {"DEC-1": "relinked", "DEC-2": "retired"}
    assert ok(world.tessr(clone, "mint", "dec", "Three", "--json")).json()["id"] == "DEC-3"
    world.git(clone, "add", ".")
    ok(world.tessr(clone, "check", "--tree", "staged"))
