"""A commit pushed by hand onto a Ledger, a floor or the witness of a clear, whose file is no text or whose signature is
of no day: at the head it is refused by name, and below a good head it stops no answer."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.oddfiles import FAR, PLAIN, commit_of, judged, odd_repo, tree_with
from support.restore import DECISIONS_REGISTRIES, REMOTE_DECISIONS
from support.view import ok

FLOOR = "refs/tessera/floor/DEC"
NO_TEXT = b"\xff\n"
ODD = {"an op that is no text": "op", "prefixes that are no text": "prefixes",
       "entries that are no text": "entries", "a signature of no day": None}
odd = pytest.mark.parametrize("name", ODD.values(), ids=ODD)


def minted(world) -> tuple[Path, Path]:
    """The remote and a clone that landed DEC-1 and DEC-2."""
    remote = world.seeded_remote(DECISIONS_REGISTRIES)
    clone = world.clone(remote, "clone")
    for title in ("One", "Two"):
        ok(world.tessr(clone, "mint", "decisions", title), title)
    world.commit_all(clone, "two documents")
    world.git(clone, "push", "-q", "origin", "main")
    return remote, clone


def head_of(world, remote: Path) -> str:
    return world.git(remote, "rev-parse", REMOTE_DECISIONS)


def odd_child(world, remote: Path, name: str | None) -> str:
    """A child of the Ledger's head that holds its files, the file `name` with one more line that is no text, or, for
    None, the same files signed on no day."""
    head = head_of(world, remote)
    held = "" if name is None else world.ledger_file(remote, head, name) or ""
    files = {} if name is None else {name: held.encode() + NO_TEXT}
    return commit_of(world, remote, tree_with(world, remote, files, head), head, FAR if name is None else PLAIN)


def refusal(result) -> tuple[int, str, str]:
    error = result.error()
    error = error[0] if isinstance(error, list) else error
    return result.code, error["code"], error["location"]


@odd
def test_a_ledger_head_that_does_not_read_is_refused_by_name(world, name):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3, AC-449
    remote, clone = minted(world)
    world.git(remote, "update-ref", REMOTE_DECISIONS, odd_child(world, remote, name))
    for repo in (clone, world.clone(remote, "fresh")):
        ok(world.tessr(repo, "system", "fetch"), f"fetch in {repo.name}")
        said = {argv: refusal(world.tessr(repo, *argv, "--json"))
                for argv in (("check",), ("brief", "DEC-1"), ("mint", "decisions", "Three"))}
        assert said == dict.fromkeys(said, (1, "E-ALLOC-REGRESSION", REMOTE_DECISIONS)), (repo.name, said)


@odd
def test_below_a_sound_head_it_stops_no_answer(world, name):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3, AC-449
    remote, clone = minted(world)
    good_op = world.ledger_file(remote, head_of(world, remote), "op").encode()
    ok(world.tessr(clone, "retire", "DEC-2", "--force", "--now"), "retire")
    below = odd_child(world, remote, name)
    head = commit_of(world, remote, tree_with(world, remote, {"op": good_op}, head_of(world, remote)), below)
    world.git(remote, "update-ref", REMOTE_DECISIONS, head)
    for repo in (clone, world.clone(remote, "fresh")):
        ok(world.tessr(repo, "system", "fetch"), f"fetch in {repo.name}")
        for argv in (("check",), ("brief", "DEC-1"), ("status", "decisions"), ("resolve", "DEC-2"),
                     ("ledger", "restore", "DEC-2", "--plan"), ("retire", "DEC-1", "--force", "--plan"),
                     ("mint", "decisions", "Three")):
            told = world.tessr(repo, *argv)
            assert told.code == 0, (repo.name, argv, told.err[-400:])


def test_a_floor_whose_prefix_is_no_text_refuses_the_mint_alone(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3, ADR-13.2
    remote, clone = minted(world)
    tree = tree_with(world, remote, {"prefix": NO_TEXT, "counter": b"2\n", "purged": b""})
    world.git(remote, "update-ref", FLOOR, commit_of(world, remote, tree))
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    for argv in (("check",), ("brief", "DEC-1")):
        ok(world.tessr(clone, *argv), argv[0])
    assert refusal(world.tessr(clone, "mint", "decisions", "Three", "--json")) == (1, "E-ALLOC-REGRESSION", FLOOR)


def test_a_witness_whose_start_is_no_text_is_a_start_that_check_refuses(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3, ADR-13.2
    repo = odd_repo(world)
    tree = tree_with(world, repo, {"cleared": b"", "start": NO_TEXT})
    world.git(repo, "update-ref", "refs/tessera/cleared", commit_of(world, repo, tree))
    code, findings = judged(world, repo)
    assert (code, [found for found, _ in findings]) == (1, ["E-CHECK-START"]), str(findings)[-600:]
