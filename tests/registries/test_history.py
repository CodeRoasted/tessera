"""The move walk's two forms (UG-9.2, ADR-5.2): AC-212's steps made by hand, without `move`. A step that moves an entry
and rewrites only its link destinations follows it (the masked form); one more character outside every destination
ends the chain, as AC-26's move and edit; two copies equal only once destinations are masked end it, as AC-27's two
copies; a byte-identical copy beside a link-rewritten one is followed, the canonical form deciding first."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.move import LINKED_LEDGER, linked_guide_repo

ENTRY = "docs/guide/003-ledger.md"
MOVED = "docs/guide/003-ledger-moved.md"
REWRITTEN = LINKED_LEDGER.replace("(/README.md)", "(../../README.md)")


def one_step(world, repo: Path, variant: str, writes: dict[str, str]) -> str:
    """One step that deletes entry 3's file and writes `writes`: a commit, the index or the working tree; the tree
    label that judges that step."""
    (repo / ENTRY).unlink()
    for rel, text in writes.items():
        (repo / rel).write_bytes(text.encode("utf-8"))
    if variant == "worktree":
        return "worktree"
    world.git(repo, "add", "-A", "docs/guide")
    if variant == "staged":
        return "staged"
    world.git(repo, "commit", "-q", "-m", "move entry 3")
    return "HEAD"


def state(world, repo: Path, tree: str) -> tuple[str, str | None]:
    result = world.tessr(repo, "resolve", "GUIDE-3", "--tree", tree, "--json")
    return (result.json()["state"], result.json().get("path")) if result.code == 0 else (result.error()["code"], None)


def findings(world, repo: Path, tree: str) -> tuple[int, list[tuple[str, str]]]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return result.code, sorted((error["code"], error["location"].split(":", 1)[0]) for error in result.json()["errors"])


VARIANTS = ["committed", "staged", "worktree"]


@pytest.mark.parametrize("variant", VARIANTS)
def test_ac212_a_move_that_rewrites_a_link_destination_is_followed(world, variant):
    repo = linked_guide_repo(world, f"rewrite-{variant}")
    tree = one_step(world, repo, variant, {MOVED: REWRITTEN})
    assert state(world, repo, tree) == ("followed", MOVED), f"--tree {tree}"
    assert findings(world, repo, tree) == (0, []), f"--tree {tree}"


@pytest.mark.parametrize("variant", VARIANTS)
def test_ac212_one_more_character_outside_the_destinations_is_a_move_and_an_edit(world, variant):
    repo = linked_guide_repo(world, f"edit-{variant}")
    tree = one_step(world, repo, variant, {MOVED: REWRITTEN.replace("explains it.", "explains it!.")})
    assert state(world, repo, tree) == ("E-ENTRY-UNBOUND", None), f"--tree {tree}"
    unbound, unregistered = ("E-ENTRY-UNBOUND", ENTRY), ("E-ENTRY-UNREGISTERED", MOVED)
    if variant == "worktree":
        assert findings(world, repo, tree) == (1, [unbound]), "check --tree worktree allows an unregistered file (C3)"
        world.git(repo, "add", "-A", "docs/guide")
        tree = "staged"
    assert findings(world, repo, tree) == (1, [unbound, unregistered]), f"--tree {tree}"


@pytest.mark.parametrize("variant", VARIANTS)
def test_ac212_two_copies_equal_only_once_destinations_are_masked_end_the_chain(world, variant):
    repo = linked_guide_repo(world, f"masked-copies-{variant}")
    tree = one_step(world, repo, variant, {MOVED: REWRITTEN,
                                           "docs/guide/003-ledger-copy.md": LINKED_LEDGER.replace("(/README.md)", "(x.md)")})
    assert state(world, repo, tree) == ("E-ENTRY-UNBOUND", None), \
        f"--tree {tree}: two copies equal under the masked form, none under the canonical form, followed entry 3"


@pytest.mark.parametrize("variant", VARIANTS)
def test_ac212_the_byte_identical_copy_wins_over_a_link_rewritten_one(world, variant):
    repo = linked_guide_repo(world, f"identical-{variant}")
    tree = one_step(world, repo, variant, {MOVED: REWRITTEN, "docs/guide/003-ledger-same.md": LINKED_LEDGER})
    assert state(world, repo, tree) == ("followed", "docs/guide/003-ledger-same.md"), f"--tree {tree}"
