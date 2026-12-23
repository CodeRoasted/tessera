"""What a clone that left Local mode still holds never stands for a word, and what ended its ledgers follows them (ADR-2.2,
*No Ledger starts without a person's word* and *A grant counts from the greatest counter on record*): its own Ledger ref,
published long ago, is no Ledger that waits, and the floors and the clear's witness go to the remote with the ledgers."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.ledgerlanded import ADR, CONFIG, REGISTRIES, configured, mint, write_lf
from support.question import answered, at_a_console
from support.view import ok
from support.world import remove_tree

FLOOR, CLEARED = "refs/tessera/floor/DOC", "refs/tessera/cleared"


def local(world, name: str, *titles: str) -> Path:
    """A repository in Local mode whose first title is committed on `main` and whose others never land."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, "")
    world.commit_all(repo, "configuration")
    ok(answered(world, repo, "setup", "converge"), "the first ledgers")
    first = mint(world, repo, titles[0])
    world.commit_all(repo, "the first document")
    assert first + mint(world, repo, *titles[1:]) == [f"DOC-{n + 1}" for n in range(len(titles))]
    for path in (repo / "docs/adr").glob("*.md"):
        if not path.name.startswith("001-"):
            path.unlink()
    return repo


def given_a_remote(world, repo: Path, remote: Path) -> None:
    """The configuration of `repo` declares every Registry again and names `remote`; landed there."""
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "a remote")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "--auto")


def ended(world, repo: Path, end: str) -> None:
    """The Ledger of `adr` ended in Local mode by `end`, which records its counter; a purge's document is removed too,
    since a file that states a number at or below a floor is refused (`E-ADOPT-FLOOR`)."""
    if end == "a clear":
        for _ in range(2):
            plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(repo, "status", "--porcelain"):
                world.commit_all(repo, "Clear Tessera")
        return
    table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
    write_lf(repo / CONFIG, configured(repo, table, "")[CONFIG])
    (repo / "docs/adr/001-one.md").unlink()
    world.commit_all(repo, "adr is removed")
    plan = ok(world.tessr(repo, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(repo, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")


def published(world, sees: bool) -> tuple[Path, Path]:
    """The remote and the repository that published DOC-1 there from Local mode; DOC-2 was then given by another clone,
    which the first one fetched where it `sees` it, and the remote lost the Ledger."""
    repo = local(world, "first", "One")
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    ok(world.tessr(repo, "setup", "converge"), "the publication")
    assert mint(world, world.clone(remote, "other"), "Two") == ["DOC-2"]
    if sees:
        ok(world.tessr(repo, "system", "fetch"), "DOC-2 is seen")
    world.git(remote, "update-ref", "-d", ADR)
    return remote, repo


def held_back(world, remote: Path, said, code: str) -> None:
    assert ADR not in world.remote_refs(remote), f"put back with no word: {said.out}{said.err}"
    assert said.code == 1 and code in said.err + said.out, said.err + said.out


@pytest.mark.parametrize("sees", [False, True], ids=["behind", "level"])
@pytest.mark.parametrize("older", [False, True], ids=["as this build leaves it", "with the ref an older tessr left"])
def test_a_ledger_published_once_is_not_put_back_without_a_word(world, sees, older):
    # refs: AC-draft-ac9003-1
    remote, repo = published(world, sees)
    if older:
        seen = world.git(repo, "for-each-ref", "--format=%(objectname)", "refs/tessera/fetched/origin/adr")
        first = world.git(repo, "rev-list", seen).splitlines()[1 if sees else 0]
        world.git(repo, "update-ref", ADR, first)
    before = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    for _ in range(2):
        held_back(world, remote, world.tessr(repo, "mint", "adr", "Three"), "E-ALLOC-REGRESSION")
    held_back(world, remote, world.tessr(repo, "setup", "converge"), "E-ALLOC-REGRESSION")
    asked = at_a_console(world, repo, "setup", "converge", typed="n\n")
    held_back(world, remote, asked, "E-ALLOC-REGRESSION")
    assert "Put it back as this clone saw it?" in asked.err + asked.out, asked.err + asked.out
    assert world.git(repo, "status", "--porcelain", "--untracked-files=all") == before, "a file was written"


def test_a_ledger_published_once_is_a_missing_one_where_the_clone_lost_its_runtime_state(world):
    # refs: AC-draft-ac9003-1
    remote, repo = published(world, False)
    world.tessr(repo, "system", "engine", "stop")
    remove_tree(repo / ".git/tessera")
    held_back(world, remote, world.tessr(repo, "mint", "adr", "Three"), "E-ALLOC-ABSENT")


def test_the_ref_of_a_ledger_is_gone_from_the_clone_that_published_it(world):
    # refs: AC-draft-ac9003-1
    repo = local(world, "first", "One")
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    ok(world.tessr(repo, "setup", "converge"), "the publication")
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc/") == "", "a published Ledger still reads as one that waits"
    assert mint(world, repo, "Two") == ["DOC-2"]


@pytest.mark.parametrize("starts", ["the same clone", "a fresh clone"])
@pytest.mark.parametrize("end", ["a purge", "a clear"])
def test_what_ended_a_ledger_in_local_mode_counts_on_the_remote_it_is_given(world, end, starts):
    # refs: AC-draft-32b49e-1
    """DOC-2 was given in Local mode and never landed; the Ledger ended at counter 2, then a remote was declared."""
    repo = local(world, "first", "One", "Two")
    ended(world, repo, end)
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    if starts == "the same clone":
        said = ok(answered(world, repo, "setup", "converge"), "the publication, and the word").out
        assert ("published floor DOC at 2" if end == "a purge" else "published the clear's witness") in said, said
        writer = repo
    else:
        at_a_console(world, repo, "setup", "converge", typed="n\n")
        writer = world.clone(remote, "fresh")
        ok(answered(world, writer, "setup", "converge"), "the word")
    held = world.remote_refs(remote)
    assert mint(world, writer, "Three") == ["DOC-3"], held
    assert (FLOOR if end == "a purge" else CLEARED) in held, held
    assert mint(world, world.clone(remote, "last"), "Four") == ["DOC-4"]
    assert world.git(repo, "for-each-ref", "refs/tessera/floor/", "refs/tessera/cleared") == "", "its own record is gone"
    again = ok(world.tessr(repo, "setup", "converge"), "converge again").out
    assert "published" not in again, again


@pytest.mark.parametrize("end, landed", [("a purge", "notes, floor DOC at 2"), ("a clear", "the clear's witness")],
                         ids=["a purge", "a clear"])
def test_a_convergence_refused_for_a_missing_ledger_names_what_it_published_first(world, end, landed):
    # refs: AC-draft-32b49e-1
    """`adr` ended in Local mode and nobody gives the word for its new Ledger; the Ledger of `notes` waits where a purge
    left it."""
    repo = local(world, "first", "One", "Two")
    ended(world, repo, end)
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    said = world.tessr(repo, "setup", "converge")
    refused = [line for line in said.err.splitlines() if "error[E-ALLOC-ABSENT]" in line]
    assert said.code == 1 and len(refused) == 1, said.out + said.err
    assert f"; already landed: {landed}; expected " in refused[0], refused[0]
    held = world.remote_refs(remote)
    assert ADR not in held and (FLOOR if end == "a purge" else CLEARED) in held, held
    assert ("refs/tessera/alloc/notes" in held) == (end == "a purge"), held
    again = world.tessr(repo, "setup", "converge")
    assert again.code == 1 and "already landed" not in again.err, again.err


@pytest.mark.parametrize("already, stands", [(1, 2), (3, 3)], ids=["below", "above"])
def test_the_greatest_floor_stands_where_the_remote_holds_one(world, already, stands):
    # refs: AC-draft-32b49e-1
    """The remote holds the floor of another repository's purge, at counter `already`; this clone's own stands at 2."""
    elsewhere = local(world, "elsewhere", *["One", "Two", "Three"][:already])
    ended(world, elsewhere, "a purge")
    repo = local(world, "first", "One", "Two")
    ended(world, repo, "a purge")
    remote = world.bare("shared.git", started=False)
    world.git(elsewhere, "push", "-q", str(remote), f"{FLOOR}:{FLOOR}")
    assert world.git(remote, "cat-file", "-p", f"{FLOOR}:counter") == str(already), "the premise"
    theirs = world.git(remote, "rev-parse", FLOOR)
    given_a_remote(world, repo, remote)
    ok(answered(world, repo, "setup", "converge"), "the publication, and the word")
    assert "purged" in world.git(remote, "ls-tree", "--name-only", FLOOR)
    lines = world.git(remote, "cat-file", "-p", f"{FLOOR}:purged").splitlines()
    assert len(lines) == 2 and world.git(remote, "merge-base", theirs, FLOOR) == theirs, f"the lines of both: {lines}"
    assert re.match(r"\d+", world.git(remote, "cat-file", "-p", f"{FLOOR}:counter"))[0] == str(stands)
    assert mint(world, repo, "Next") == [f"DOC-{stands + 1}"]
