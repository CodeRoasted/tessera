"""The word a world gives for its own ledgers (`World._worded`), so that no test passes only because the harness spoke: it is
given once for each Ledger, in a repository the world owns, and a Ledger lost afterwards, a copy and a remote made with
`started=False` are refused to the test, as to any user."""

from __future__ import annotations

ADR, NOTES_LEDGER = "refs/tessera/alloc/adr", "refs/tessera/alloc/notes"
ONE = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def waits(result) -> bool:
    return result.code == 1 and "E-ALLOC-ABSENT" in result.out + result.err


def test_the_word_is_given_once_and_a_ledger_lost_afterwards_is_refused(world):
    remote = world.seeded_remote(ONE)
    clone = world.clone(remote, "a")
    minted = world.tessr(clone, "mint", "adr", "One", "--json")
    assert minted.code == 0 and minted.json()["id"] == "DOC-1", minted.out + minted.err
    assert world.git(clone, "status", "--porcelain").split() == ["??", "docs/"], "the word wrote a file of its own"
    world.git(remote, "update-ref", "-d", ADR)
    fresh = world.clone(remote, "fresh")
    for argv in (("mint", "adr", "x"), ("setup", "converge")):
        assert waits(world.tessr(fresh, *argv)), argv
    for argv in (("init",), ("init", "--json")):
        told = world.tessr(fresh, *argv)
        assert told.code == 0 and "holds no ledger of adr, and nothing here shows" in told.out + told.err, (argv, told.out)
    assert world.remote_refs(remote, "refs/tessera/alloc/") == {}


def test_an_init_that_goes_on_is_answered_but_in_a_tree_that_drafts(world):
    remote = world.seeded_remote(ONE)
    clone = world.clone(remote, "a")
    world.git(clone, "switch", "-qc", "work")
    assert world.tessr(clone, "draft", "start").code == 0
    drafted = world.tessr(clone, "init", "--json")
    assert drafted.code == 0 and world.remote_refs(remote) == {}, "the validation starts it, never the harness"
    world.git(clone, "checkout", "-q", "--", ".")
    world.git(clone, "clean", "-qfd")
    world.git(clone, "switch", "-q", "main")
    started = world.tessr(clone, "init", "--json")
    assert started.code == 0 and set(world.remote_refs(remote, "refs/tessera/alloc/")) == {ADR}, started.out + started.err
    assert "notice[ledger]" not in started.out + started.err, started.out


def test_no_word_is_given_for_a_copy_nor_for_a_remote_that_is_not_started(world):
    remote = world.seeded_remote(ONE)
    copy = world.root / "copy.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(copy))
    unowned = world.bare("unowned.git", started=False)
    world.git(remote, "push", "-q", str(unowned), "main")
    for name, asked in (("copy", copy), ("unowned", unowned)):
        clone = world.clone(asked, f"{name}-clone")
        assert waits(world.tessr(clone, "mint", "adr", "x")) and waits(world.tessr(clone, "setup", "converge")), name
        assert world.remote_refs(asked) == {}, name


def test_a_validation_is_answered_and_its_question_taken_off_the_error_stream(world):
    remote = world.seeded_remote(ONE[:ONE.index("[registries.adr]")] + NOTES)
    clone = world.clone(remote, "a")
    assert world.tessr(clone, "mint", "notes", "One").code == 0
    assert set(world.remote_refs(remote, "refs/tessera/alloc/")) == {NOTES_LEDGER}
    with (clone / ".tessera/registries.toml").open("a", encoding="utf-8", newline="\n") as config:
        config.write("\n" + ONE[ONE.index("[registries.adr]"):])
    world.commit_all(clone, "adr is declared")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "switch", "-qc", "work")
    assert world.tessr(clone, "draft", "start").code == 0
    assert world.tessr(clone, "mint", "adr", "Drafted").code == 0
    world.commit_all(clone, "a draft")
    digest = world.tessr(clone, "draft", "stop", "--plan", "--json").json()["sync"]["digest"]
    stopped = world.tessr(clone, "draft", "stop", "--digest", digest)
    assert (stopped.code, stopped.err) == (0, ""), stopped.out + stopped.err
    assert set(world.remote_refs(remote, "refs/tessera/alloc/")) == {ADR, NOTES_LEDGER} and (clone / "docs/adr/DOC-1.md").is_file()
