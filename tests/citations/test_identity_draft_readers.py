"""A line of the moves file, and a title, that names a draft by its Provisional id is read through the Ledger's `map`
once the draft is granted (ADR-6.2, ADR-2.2), by each reader `test_identity_sync_lands.py` does not reach: a Citation the
Entry's chain does not reach, one older than the readable history, and a released id's, in `check` and in what `fix`
and `sync` rewrite."""

from __future__ import annotations

import re

import pytest

from support.landedrepo import CONFIG, FIRST, MOVES, REGISTRIES, document, errors, landed, unhooked, write
from support.released import STATED, ok, released_twice
from support.world import write_lf

TWO = ("Two", "Text two.")
MOVED = "docs/dec/DEC-001-moved.md"


def draft(world, repo, registry: str = "dec") -> str:
    return re.search(r"DEC-draft-\w+-\d+", ok(world.tessr(repo, "mint", registry, "New", "--provisional"), "mint").out)[0]


def moved_and_edited(world, repo, *sections: tuple[str, str]) -> None:
    """DEC-1's file renamed and edited in one step, then relinked: the Entry's chain starts there."""
    world.git(repo, "mv", FIRST, MOVED)
    write(repo, {MOVED: document(*sections)})
    unhooked(world, repo, "Rename the file and edit it")
    ok(world.tessr(repo, "relink", "DEC-1", MOVED), "relink")
    unhooked(world, repo, "Relink it")


def granted(world, repo) -> None:
    ok(world.tessr(repo, "sync"), "sync")
    assert re.search(r"^## 1\. Uno of DEC-3$", (repo / MOVED).read_text("utf-8"), re.M)
    unhooked(world, repo, "What sync wrote")


@pytest.mark.parametrize("confirmed", [False, True], ids=["the same title", "a confirm line"])
def test_a_title_that_names_a_draft_is_read_where_the_chain_does_not_reach(world, confirmed):
    # refs: ADR-6.2, ADR-2.2, AC-57
    """`late.md` cites the section before its file is renamed and edited in one step. Its title names the draft then
    already, or takes the draft's name in that step, a `confirm` line holding it."""
    repo = landed(world)
    world.git(repo, "switch", "-q", "-c", "topic")
    uno = f"Uno of {draft(world, repo)}"
    write(repo, {FIRST: document(("One" if confirmed else uno, "Text one."), TWO)})
    unhooked(world, repo, "The title")
    write(repo, {"late.md": "Cites DEC-1.1.\n"})
    unhooked(world, repo, "Cite it")
    moved_and_edited(world, repo, (uno, "Edited."), ("Two", "Edited too."))
    if confirmed:
        assert ("E-CITE-IDENTITY", "late.md:1:7") in errors(world, repo)
        ok(world.tessr(repo, "fix", "confirm", "DEC-1.1"), "confirm")
        unhooked(world, repo, "Confirm it")
    assert errors(world, repo) == []
    granted(world, repo)
    assert errors(world, repo) == [], (repo / MOVES).read_text("utf-8")


def test_a_title_that_names_a_draft_re_affirms_a_citation_older_than_the_readable_history(world):
    # refs: ADR-6.2, ADR-2.2, AC-57, AC-125
    """`old.md` is written under a schema this build does not read. The file is renamed and edited in one step on
    the branch, where its Citation is re-affirmed by a line that names the draft; the branch lands as a squash, whose one
    step holds the granted number."""
    remote, repo = world.bare(), world.repo("unread")
    old = REGISTRIES.replace("schema = 15\n", "schema = 8\n", 1)
    write(repo, {CONFIG: old, FIRST: document(("One", "Text one."), TWO), "docs/dec/DEC-002-second.md": "# Second\n",
                 "old.md": "Cites DEC-1.1.\n"})
    unhooked(world, repo, "Under a schema this build does not read")
    write(repo, {CONFIG: REGISTRIES})
    unhooked(world, repo, "The bump")
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.record_default(repo, remote)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    world.git(repo, "switch", "-q", "-c", "topic")
    uno = f"Uno of {draft(world, repo)}"
    moved_and_edited(world, repo, (uno, "Edited."), ("Two", "Edited too."))
    assert ("E-CITE-HISTORY", "old.md:1:7") in errors(world, repo)
    ok(world.tessr(repo, "fix", "confirm", "DEC-1.1"), "confirm")
    unhooked(world, repo, "Confirm it")
    granted(world, repo)
    assert errors(world, repo) == [], (repo / MOVES).read_text("utf-8")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--squash", "topic")
    unhooked(world, repo, "Land it")
    assert errors(world, repo, "--tree", "HEAD") == [], (repo / MOVES).read_text("utf-8")


@pytest.mark.parametrize("reader", ["check", "fix", "sync"])
def test_a_released_section_moved_to_a_draft_is_read_under_its_number(world, reader):
    # refs: ADR-6.2, ADR-2.2, AC-273
    """`fix renumber` sends the section of a released id to a draft's; the draft is granted; a line another branch wrote
    still cites the released section."""
    _, repo, _, _, _ = released_twice(world)
    world.git(repo, "mv", STATED, "docs/adr/cache.md")
    ok(world.tessr(repo, "adopt", "docs/adr/cache.md"), "adopt")
    unhooked(world, repo, "Adopt the released document again", push=True)
    world.git(repo, "switch", "-q", "-c", "topic")
    name = draft(world, repo, "adr")
    path = next((repo / "docs/adr").glob(f"*{name}*"))
    write_lf(path, path.read_text("utf-8") + "\n## Decision\n\nWe cache.\n")
    write(repo, {"plan.md": "See DEC-2.decision.\n"})
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "fix", "renumber", f"DEC-2.decision={name}.decision"), "renumber the section")
    assert (repo / "plan.md").read_text("utf-8") == f"See {name}.decision.\n", (repo / MOVES).read_text("utf-8")
    ok(world.tessr(repo, "sync"), "sync")
    assert (repo / "plan.md").read_text("utf-8") == "See DEC-4.decision.\n"
    unhooked(world, repo, "What sync wrote")
    write(repo, {"late.md": "See DEC-2.decision.\n"})
    world.git(repo, "add", "-A")
    if reader == "check":
        answer = world.tessr(repo, "check", "--json").json()
        assert [(error["code"], error["expected"]) for error in answer["errors"]
                if error["location"].startswith("late.md:")] == [
            ("E-CITE-STALE", "DEC-4.decision")], answer["errors"]
        return
    world.tessr(repo, reader)  # `fix` exits 1 for the released id in the adopted document's own title
    assert (repo / "late.md").read_text("utf-8") == "See DEC-4.decision.\n"
