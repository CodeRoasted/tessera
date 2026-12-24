"""A drafted act that names nothing any ledger of the tree holds is said, never skipped."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES, local_repo_with, write_lf


def test_a_retirement_of_an_id_of_no_declared_registry_is_refused_at_its_line(world):
    repo = local_repo_with(world, {}, FORMS_REGISTRIES)
    write_lf(repo / ".tessera/moves", "retire\tGONE-1\t0\n")
    judged = world.tessr(repo, "check", "--json")
    assert [(error["code"], error["location"], error["message"]) for error in judged.json()["errors"]] == [
        ("E-MOVES-LINE", ".tessera/moves:1:1", "the retire line names no Entry the Ledger holds")], judged.out
    assert judged.code == 1
