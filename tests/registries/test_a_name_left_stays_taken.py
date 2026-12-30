"""A file name that an Entry has had is never given to another Entry (RUL-13, row 1 of the study v8-simplify-ledger).

DEC-1's document moves away, and the Ledger records its new place. A new document then takes the old name. Every gate is
obeyed. A branch written before the move links the old name, meaning DEC-1: once merged, its link leads to DEC-2, green."""

from __future__ import annotations

import re

from support.world import World, local_repo_with

OLD, NEW = "docs/dec/cache.md", "docs/dec/cache-first.md"
FIRST = "# Cache in memory\n\n## The rule\n\nKeep the pages in memory.\n"
MOVED = "# Pages stay in memory\n\n## Decision\n\nNothing goes to the disk, for speed alone.\n"
OTHER = "# Cache on disk\n\n## The rule\n\nKeep the pages on disk.\n"


def landed(world: World, repo, message: str) -> None:
    assert world.tessr(repo, "check").code == 0, "each commit of the scene is one that the gate lets pass"
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)


def moved_away(world: World):
    repo = local_repo_with(world, {OLD: FIRST, "notes.md": "We follow DEC-1.\n"}, adopt=(OLD,))
    world.git(repo, "switch", "-q", "-c", "late")
    (repo / "late.md").write_bytes(f"We follow [the cache]({OLD}).\n".encode())
    landed(world, repo, "A late branch, with a link")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "mv", OLD, NEW)
    (repo / NEW).write_bytes(MOVED.encode())
    world.git(repo, "add", "-A")
    assert world.tessr(repo, "relink", "DEC-1", NEW).code == 0
    landed(world, repo, "The first cache, renamed and edited, with its line")
    assert world.tessr(repo, "sync").code == 0
    return repo


def test_a_name_an_entry_has_had_is_refused_to_a_new_document(world: World) -> None:
    repo = moved_away(world)
    (repo / OLD).write_bytes(OTHER.encode())
    world.git(repo, "add", "-A")
    told = world.tessr(repo, "check")
    assert told.code == 1 and "tessr adopt" not in told.out + told.err and re.search(
        rf"{re.escape(OLD)}: .*DEC-1.*\n +next: .*git mv {re.escape(OLD)} ", told.out + told.err), told.out + told.err
    assert world.tessr(repo, "adopt", OLD).code == 1


def test_a_link_of_a_late_branch_never_leads_to_another_document_in_silence(world: World) -> None:
    repo = moved_away(world)
    (repo / OLD).write_bytes(OTHER.encode())
    world.git(repo, "add", "-A")
    if world.tessr(repo, "adopt", OLD).code == 0:
        landed(world, repo, "Another cache")
    else:
        world.git(repo, "rm", "-q", "-f", OLD)
        world.git(repo, "reset", "-q", "--hard")
    world.git(repo, "merge", "-q", "--no-edit", "late")
    told = world.tessr(repo, "check")
    assert told.code == 1 and "late.md" in told.out + told.err, told.out + told.err
