"""The purge that raises a floor (ADR-13.2) lists every reset ref it deletes, and deletes those."""

from __future__ import annotations

import json

from support.world import local_repo_with, write_lf

RESET = "refs/tessera/reset/dec/1"


def config(key: str, prefix: str) -> str:
    return (f'schema = 15\n\n[project]\nname = "raise"\n\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key}"\n'
            f'counter_start = 1\n\n[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


def test_a_purge_that_raises_a_floor_lists_the_reset_ref_it_deletes(world):
    repo = local_repo_with(world, {}, config("dec", "DEC"))
    minted = world.tessr(repo, "mint", "dec", "One", "--json")
    assert minted.code == 0, minted.out
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force").code == 0
    old = world.git(repo, "rev-parse", "refs/tessera/alloc/dec")
    (repo / minted.json()["path"]).unlink()
    world.write_config(repo, config("note", "NOTE"), remote="")
    world.commit_all(repo, "withdraw dec")
    assert world.tessr(repo, "setup", "converge").code == 0

    def purge(*argv: str) -> dict:
        result = world.tessr(repo, "ledger", "purge", "dec", *argv, "--json")
        assert result.code == 0, result.out
        return result.json()

    purge("--confirm", "dec", "--digest", purge("--plan")["digest"])
    mark = repo / ".git/tessera/high-water.json"
    held = json.loads(mark.read_text("utf-8")) if mark.exists() else {}
    write_lf(mark, json.dumps({**held, "dec": {"ledger": old, "counter": 9}}))
    world.git(repo, "update-ref", RESET, old)
    plan = purge("--plan")
    assert ([item["ref"] for item in plan["resets"]], plan["granted"]) == ([RESET], True), plan
    purge("--confirm", "dec", "--digest", plan["digest"])
    assert world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/reset/") == ""
