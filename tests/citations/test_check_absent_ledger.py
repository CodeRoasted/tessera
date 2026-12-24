"""What `check` says of a Registry whose Ledger another remote holds."""

from __future__ import annotations

from support.view import ok
from support.world import FORMS_REGISTRIES, write_lf


def test_a_file_with_no_number_in_a_fork_still_leads_to_the_remote_that_holds_the_ledgers(world):
    # refs: AC-460
    """The history shows that a Ledger granted `DEC-2` elsewhere: the finding's `next:` brings that Ledger, whatever
    files wait in the folder, and names no convergence, which the same history refuses."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"})
    author = world.clone(remote, "author")
    ok(world.tessr(author, "mint", "dec", "Two"), "mint")
    world.commit_all(author, "the second decision")
    world.git(author, "push", "-q", "origin", "main")
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(fork))
    clone = world.clone(fork, "clone")
    write_lf(clone / "docs/dec/notes.md", "# Notes\n\nText.\n")
    judged = world.tessr(clone, "check", "--json")
    assert judged.code == 2, judged.out + judged.err
    [error] = [error for error in judged.json()["errors"] if "DEC-2" in error["message"] + error["found"]] or [None]
    assert error is not None and error["code"] == "E-CHECK-LEDGER", judged.out
    assert error["next"].startswith("git remote rename origin fork && ") and "converge" not in error["next"], error
