"""A reset and a purge that git refuses in a repository without a remote name git and the repository's own locks, never
a remote, and leave every ref where it stood."""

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
NOTES = DEC.replace("dec", "notes").replace("DEC", "NOTE")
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


def test_a_local_reset_and_a_local_purge_met_by_a_locked_ref_name_the_lock(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# One\n"}, DEC)
    refused_by_the_lock(world, repo, "reset", "refs/tessera/reset/dec/1",
                        "the local ledger and reset refs could not be updated", "--floor", "7")
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force").code == 0
    world.write_config(repo, NOTES, remote="")
    world.git(repo, "rm", "-q", "docs/dec/DEC-1.md")
    world.commit_all(repo, "withdraw dec")
    assert world.tessr(repo, "setup", "converge").code == 0
    refused_by_the_lock(world, repo, "purge", "refs/tessera/floor/DEC", "the local refs could not be updated")
