"""A number that a reset released is no draft's (ADR-2.2, ADR-13.2): the Ledger's `map` still gives it to the draft, whose
validation, run again on a branch that holds it, gives a new number above the counter."""
from __future__ import annotations

import re

import pytest

from support.ledgerlanded import ADR, intact, write_lf
from support.racing import raced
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


def test_a_draft_given_another_number_in_the_run_goes_to_that_numbers_path(world):
    # refs: AC-draft-65e3d9-1
    """The run reads the Ledger that gives the draft DOC-5, at `005-cache-reads.md`; the reset that releases DOC-5 lands
    before its push, which grants a second draft, so it reads the Ledger again and gives the first DOC-6."""
    remote, _ = intact(world)
    before = world.git(remote, "rev-parse", ADR)
    clones = {}
    for name, title in (("two", "Shard writes"), ("one", "Cache reads")):
        repo = clones[name] = world.clone(remote, name)
        world.git(repo, "switch", "-qc", name)
        ok(world.tessr(repo, "draft", "start"), "draft start")
        ok(world.tessr(repo, "mint", "adr", title), "a draft")
        world.commit_all(repo, "a draft")
    for repo in clones.values():
        world.git(remote, "update-ref", ADR, before)
        assert "-> DOC-5 " in validated(world, repo), "the premise: both are given DOC-5"
        world.git(repo, "stash", "-qu")
    one, two, held = clones["one"], clones["two"], world.remote_refs(remote)
    world.git(two, "switch", "-q", "main")
    plan = ok(world.tessr(two, "ledger", "reset", "adr", "--plan", "--json"), "the reset's plan").json()
    ok(world.tessr(two, "ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"]), "the reset")
    assert "\n5\treleased\t" in world.ledger_file(remote, ADR, "entries"), "the premise: the reset releases DOC-5"
    steps = [["update-ref", ref, oid] for ref, oid in world.remote_refs(remote).items() if held.get(ref) != oid]
    for _, ref, _ in steps:
        world.git(remote, "update-ref", *([ref, held[ref]] if ref in held else ["-d", ref]))
    ok(world.tessr(one, "mint", "adr", "Batch reads"), "a second draft")
    world.commit_all(one, "a second draft")
    ran = raced(world, one, remote, "draft", "stop", at="push", steps=steps)
    assert ran.acted and ran.count("push") == 2, f"the premise: the first push lost: {ran.network}"
    said = ok(ran.result, "the validation").out
    assert "-> DOC-6 docs/adr/006-cache-reads.md\n" in said and "-> DOC-7 docs/adr/007-batch-reads.md\n" in said, said
    held = {path.name: path.read_text("utf-8").splitlines()[0] for path in (one / "docs/adr").glob("*.md")}
    assert held["006-cache-reads.md"] == "# DOC-6 \u2014 Cache reads" and "005-cache-reads.md" not in held, held
    assert "\n6\tactive\t006-cache-reads.md\t" in world.ledger_file(remote, ADR, "entries")
    world.commit_all(one, "validated")
    ok(world.tessr(one, "check"), "check")
