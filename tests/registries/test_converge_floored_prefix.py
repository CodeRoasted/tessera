"""A ledger whose registry takes a prefix that a purge left a floor on, and the global registry's new prefix before its first number."""

from __future__ import annotations

from support.world import local_repo_with
from tessr.foundation.gitio import Git
from tessr.registries.ledger import build_floor

HEAD = """\
schema = 15

[project]
name = "floors"
"""
FLOOR = "refs/tessera/floor/OLD"


def registry(key: str, prefix: str, start: int) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key}"\ncounter_start = {start}\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


def names(prefix: str) -> str:
    return (f'\n[global]\nfiles = ["docs/names.md"]\nprefix = "{prefix}"\ntitle = "Names"\n\n[global.rows]\n'
            'on = "table"\ncolumn = "Name"\naliases = "Aliases"\n')


def floored(world, repo, counter: int) -> str:
    """The floor that the purge of a registry `old` leaves on `OLD` at `counter`; the commit that the purge read."""
    read = world.git(repo, "rev-parse", "HEAD")
    floor = build_floor(Git(repo), "OLD", counter, (("old", read, counter, read),), None)
    floor.write(Git(repo))
    world.git(repo, "update-ref", FLOOR, floor.commit)
    return read


def switched(world, repo, config: str):
    world.write_config(repo, config, remote="")
    world.git(repo, "commit", "-q", "--no-verify", "-am", "another prefix")
    return world.tessr(repo, "setup", "converge", "--json")


def recorded(world, repo, key: str) -> tuple[str | None, str | None]:
    ref = f"refs/tessera/alloc/{key}"
    return world.ledger_file(repo, ref, "prefixes"), world.ledger_file(repo, ref, "counter")


def test_ac132_a_ledger_that_granted_nothing_takes_a_floored_prefix_from_its_own_first_number_on(world):
    # refs: AC-132
    """`late` starts at 5, so its counter, 4, is the floor's own."""
    repo = local_repo_with(world, {}, HEAD + registry("late", "LATE", 5) + names("WORD"))
    floored(world, repo, 4)
    converged = switched(world, repo, HEAD + registry("late", "OLD", 5) + names("WORD"))
    assert converged.code == 0, converged.out
    assert recorded(world, repo, "late") == ("OLD\n", "4\n")


def test_ac132_a_ledger_whose_counter_a_reset_raised_is_refused_a_floored_prefix(world):
    # refs: AC-132
    """It holds no row, yet the numbers up to 6 may have been granted: a reset says so."""
    repo = local_repo_with(world, {}, HEAD + registry("dec", "DEC", 1))
    argv = ("ledger", "reset", "dec", "--floor", "6")
    digest = world.tessr(repo, *argv, "--plan", "--json").json()["digest"]
    assert world.tessr(repo, *argv, "--confirm", "dec", "--digest", digest).code == 0
    before = recorded(world, repo, "dec")
    floored(world, repo, 9)
    refused = switched(world, repo, HEAD + registry("dec", "OLD", 1))
    assert (refused.code, refused.error()["code"], refused.error()["next"]) == (
        1, "E-CONVERGE-PREFIX", 'write prefix = "DEC" under registries.dec; for ids under OLD: declare a new registry, and '
                                "move the documents to it"), refused.out
    assert recorded(world, repo, "dec") == before


def test_the_names_take_a_new_prefix_and_start_above_its_floor(world):
    config = HEAD + registry("dec", "DEC", 1)
    repo = local_repo_with(world, {"docs/names.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"},
                           config + names("WORD"))
    assert switched(world, repo, config + names("TERMS")).code == 0
    assert recorded(world, repo, "global") == ("TERMS\n", "0\n")
    floored(world, repo, 9)
    assert switched(world, repo, config + names("OLD")).code == 0
    assert recorded(world, repo, "global") == ("OLD\n", "9\n")
    minted = world.tessr(repo, "mint", "global", "Gate", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "OLD-10"), minted.out
