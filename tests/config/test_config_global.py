"""The `[global]` table (UG-15.3, UGD-15, UG-12.1): its defaults, its schema, rules S1 and S14, and convergence of the
global registry's ledger. The global registry declares no cite-from policy, so a `[global.shape]` table is refused by
its schema (AC-252)."""

from __future__ import annotations

import tomllib

import pytest

from support.world import EXAMPLE_REGISTRIES

GLOBAL = '\n[global]\nfiles = ["docs/names.md"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Aliases"\n'


def validated(world, extra: str):
    repo = world.repo("repo")
    world.write_config(repo, EXAMPLE_REGISTRIES + extra, remote="")
    world.commit_all(repo)
    return repo, world.tessr(repo, "setup", "validate", "--json")


def found(result) -> list[tuple[str, str]]:
    payload = result.json()
    assert "error" in payload, f"expected a refusal, got {payload}"
    errors = payload["error"] if isinstance(payload["error"], list) else [payload["error"]]
    return [(error["code"], error["location"]) for error in errors]


def test_a_global_table_with_its_defaults_validates_and_converges(world):
    repo, result = validated(world, GLOBAL)
    assert result.code == 0, result.out + result.err
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    actions = [(action["action"], action["registry"]) for action in converged.json()["actions"]]
    assert ("init-ledger", "global") in actions, actions
    declared = tomllib.loads(EXAMPLE_REGISTRIES)["registries"]
    named = [declared[key]["names"] for key in sorted(declared) if declared[key].get("names")]
    assert world.ledger_file(repo, "refs/tessera/alloc/global", "counter") == f"{len(named)}\n", \
        "the creation binds every registry that lists names, one number each; a title is no name (ADR-23.2.6)"
    assert world.ledger_file(repo, "refs/tessera/alloc/global", "prefixes") == "GLOBAL\n"
    record = world.ledger_file(repo, "refs/tessera/alloc/global", "names") or ""
    assert sorted(line.split("\t")[:3] for line in record.splitlines()) == sorted(
        [name, str(number), "active"] for number, names in enumerate(named, start=1) for name in names), record
    again = world.tessr(repo, "setup", "converge", "--json")
    assert again.code == 0 and again.json()["actions"] == [], again.out + again.err
    status = world.tessr(repo, "status", "--json").json()
    listed = {item["registry"]: item for item in status["registries"]}
    assert listed["global"]["prefix"] == "GLOBAL" and listed["global"]["path"] == "docs/names.md", listed["global"]
    assert listed["global"]["counter"] == len(named) and status["undeclared"] == [], status


REG = ".tessera/registries.toml"


@pytest.mark.parametrize("extra, expected", [
    (GLOBAL.replace("[global]\n", '[global]\nprefix = "DEC"\n'), ("E-CONFIG-SEMANTIC", f"{REG}#global.prefix")),
    (GLOBAL.replace("[global]\n", '[global]\nkey = "wip"\n'), ("E-CONFIG-SEMANTIC", f"{REG}#global.key")),
    (GLOBAL.replace('"docs/names.md"', '"docs/names.txt"'), ("E-CONFIG-SEMANTIC", f"{REG}#global.files[0]")),
    (GLOBAL.replace('"docs/names.md"', '"docs/wip/names.md"'), ("E-CONFIG-SEMANTIC", f"{REG}#global.files[0]")),
    (GLOBAL.replace('"docs/names.md"', '"docs/names.md", "docs/Names.md"'),
     ("E-CONFIG-SEMANTIC", f"{REG}#global.files[1]")),
    (GLOBAL.replace('aliases = "Aliases"', 'aliases = "Name"'), ("E-CONFIG-SEMANTIC", f"{REG}#global.rows.aliases")),
    (GLOBAL.replace('on = "table"', 'on = "heading"'), ("E-CONFIG-SCHEMA", f"{REG}#global.rows.on")),
    (GLOBAL.replace('["docs/names.md"]', "[]"), ("E-CONFIG-SCHEMA", f"{REG}#global.files")),
    (GLOBAL.replace('column = "Name"\n', ""), ("E-CONFIG-SCHEMA", f"{REG}#global.rows.column")),
    (GLOBAL.replace('files = ["docs/names.md"]\n', ""), ("E-CONFIG-SCHEMA", f"{REG}#global.files")),
    (GLOBAL + '\n[global.shape]\ncited_from = ["dec"]\n', ("E-CONFIG-SCHEMA", f"{REG}#global.shape")),
])
def test_a_global_table_breaking_a_rule_is_refused_once(world, extra, expected):
    _, result = validated(world, extra)
    assert result.code == 1, result.out + result.err
    assert found(result) == [expected], f"expected exactly {expected} (UG-15.3, UGD-15)"
