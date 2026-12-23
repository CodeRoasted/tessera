"""AC-257: a name is never granted twice, by the Global registry's first Ledger commit either: two registries that list
one name leave it bound to no second Entry."""

from __future__ import annotations

from support.world import write_lf

REGISTRY = """
[registries.{key}]
prefix = "{prefix}"
title = "{key}"
names = [{names}]
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
"""
CONFIGURATION = ('schema = 15\n\n[project]\nname = "two"\n' + REGISTRY.format(key="a", prefix="AA", names='"Alpha"')
                 + REGISTRY.format(key="b", prefix="BB", names='"Alpha"'))
GLOBAL = """
[global]
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"
"""
LEDGER = "refs/tessera/alloc/global"


def test_ac257_the_first_ledger_never_binds_one_name_of_two_registries_twice(world):
    # refs: AC-257
    repo = world.repo("repo")
    world.write_config(repo, CONFIGURATION, remote="")
    world.commit_all(repo, "two registries")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    world.write_config(repo, CONFIGURATION + GLOBAL, remote="")
    (repo / "docs").mkdir(exist_ok=True)
    write_lf(repo / "docs/names.md", "| Name |\n|---|\n")
    world.commit_all(repo, "the global registry")
    world.tessr(repo, "setup", "converge")
    written = world.git(repo, "for-each-ref", "--format=%(refname)", LEDGER)
    op = world.ledger_file(repo, LEDGER, "op") if written else ""
    bound = [line for line in op.splitlines() if line.startswith("bind ") and line.endswith(" Alpha")]
    assert len(bound) <= 1, f"one name granted twice: {op}"
