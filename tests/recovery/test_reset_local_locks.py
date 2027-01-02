"""A reset that git refuses in a repository without a remote names git and the repository's own locks, never
a remote, and leaves every ref where it stood."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

DEC = """\
schema = 15

[project]
name = "locks"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
LOCKS = "check the repository's ref locks and permissions"


def refs(world, repo) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


def refused_by_the_lock(world, repo, verb: str, ref: str, said: str, *plan: str) -> None:
    """`tessr ledger <verb> dec` planned, then confirmed while `ref` is locked: refused, saying `said`."""
    planned = world.tessr(repo, "ledger", verb, "dec", *plan, "--plan", "--json")
    assert planned.code == 0, planned.out
    before = refs(world, repo)
    lock = repo / f".git/{ref}.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    write_lf(lock, "")
    refused = world.tessr(repo, "ledger", verb, "dec", *plan, "--confirm", "dec", "--digest", planned.json()["digest"],
                          "--json")
    lock.unlink()
    assert (refused.code, refused.error()["code"], refused.error()["next"]) == (2, "E-GIT", LOCKS), refused.out
    assert refused.error()["message"] == f"{said}; nothing landed", refused.out
    assert refs(world, repo) == before


def test_a_local_reset_met_by_a_locked_ref_names_the_lock(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# One\n"}, DEC)
    refused_by_the_lock(world, repo, "reset", "refs/tessera/reset/dec/1",
                        "the local ledger and reset refs could not be updated", "--floor", "7")
