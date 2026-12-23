"""A number that a reset released is no draft's (ADR-2.2, ADR-13.2): the Ledger's `map` still gives it to the draft, whose
validation, run again on a branch that holds it, gives a new number above the counter."""
from __future__ import annotations

import re

import pytest

from registries.test_ledger_landed import ADR, intact, write_lf
from support.view import ok


def validated(world, repo) -> str:
    """What the validation of `repo`'s branch prints once it is applied."""
    planned = ok(world.tessr(repo, "draft", "stop", "--plan"), "the plan")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1]
    return ok(world.tessr(repo, "draft", "stop", "--digest", digest), "the validation").out


@pytest.mark.parametrize("cites", [False, True], ids=["drafts alone", "with a Citation of each"])
def test_a_draft_whose_number_a_reset_released_is_given_a_new_one(world, cites):
    # refs: AC-draft-65e3d9-1
    """DOC-5 is given to two drafts on two histories of one Ledger, and the reset that joins them releases it."""
    remote, a = intact(world)
    before = world.git(remote, "rev-parse", ADR)
    clones = {}
    for name, title in (("one", "Cache reads"), ("two", "Shard writes")):
        repo = clones[name] = world.clone(remote, name)
        world.git(repo, "switch", "-qc", name)
        ok(world.tessr(repo, "draft", "start"), "draft start")
        drafted = ok(world.tessr(repo, "mint", "adr", title, "--json"), "a draft").json()["id"]
        if cites:
            write_lf(repo / "docs/note.md", f"# Note\n\nSee {drafted}.\n")
        world.commit_all(repo, "a draft")
    for repo in clones.values():
        world.git(remote, "update-ref", ADR, before)
        assert "-> DOC-5 " in validated(world, repo), "the premise: both are given DOC-5"
        world.git(repo, "stash", "-qu")
    first = clones["one"]
    world.git(first, "switch", "-q", "main")
    plan = ok(world.tessr(first, "ledger", "reset", "adr", "--plan", "--json"), "the reset's plan").json()
    ok(world.tessr(first, "ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"]), "the reset")
    assert "\n5\treleased\t" in world.ledger_file(remote, ADR, "entries"), "the premise: the reset releases DOC-5"
    world.git(first, "switch", "-q", "one")
    for repo, given, name in ((first, "DOC-6", "006-cache-reads.md"), (clones["two"], "DOC-7", "007-shard-writes.md")):
        said = validated(world, repo)
        assert f"-> {given} " in said and "DOC-5" not in said, said
        assert (repo / "docs/adr" / name).is_file()
        if cites:
            assert f"See {given}." in (repo / "docs/note.md").read_text("utf-8")
        world.commit_all(repo, "validated")
        ok(world.tessr(repo, "check"), "check")
