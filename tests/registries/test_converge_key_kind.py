"""A key whose Ledger holds a number keeps its kind (ADR-1.2): given to the other kind of Registry once every Entry is
retired, it would make a retired decision read as a name, or a retired name as a decision. `check` refuses the
configuration before it lands, convergence and every mint after, and the ways out are another key, another prefix or a
purge."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.landed import DEC, HEAD, land, landed_repo, ledger, ran, write
from support.restore import hand_commit
from support.world import World

CONFIG = ".tessera/registries.toml"
LEXICON = "docs/lexicon.md"
TABLE = "# Lexicon\n\n| Id | Name | Aliases | Meaning |\n|---|---|---|---|\n"
FILES = {"docs/dec/DEC-1.md": "# One\n\nText.\n", "docs/dec/DEC-2.md": "# Two\n\nText.\n", LEXICON: TABLE}
OTHER = """
[registries.job]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.job.storage]
kind = "directory"
path = "docs/job"
"""
"""A Registry that stays declared throughout: a refusal at the key `dec` stops its mints too."""


def names(key: str, prefix: str = "NAME") -> str:
    return f"""
[global]
key = "{key}"
prefix = "{prefix}"
title = "Names"
files = ["{LEXICON}"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""


FILE_DEC = """
[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "file"
path = "docs/decisions.md"

[registries.dec.rows]
on = "heading"
level = 2
"""


def retired(world: World) -> Path:
    """`dec` granted DEC-1 and DEC-2, both retired and recorded, and `job` is declared beside it."""
    repo = landed_repo(world, HEAD + OTHER + DEC, FILES)
    for entry in ("DEC-1", "DEC-2"):
        ran(world.tessr(repo, "retire", entry, "--now", "--force"))
    return repo


def redeclared(world: World, repo: Path, old: str, new: str) -> None:
    """The table `old` of the working tree's configuration replaced by `new`, and staged."""
    text = (repo / CONFIG).read_text("utf-8")
    assert text.count(old) == 1, text
    write(repo, {CONFIG: text.replace(old, new)})
    world.git(repo, "add", "-A")


def landed(world: World, repo: Path) -> None:
    world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", "a declaration, past the hook")
    world.git(repo, "push", "-q", "origin", "HEAD:main")


def staged(world: World, repo: Path) -> list[dict]:
    return world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]


def removal(found: list[dict]) -> dict:
    """The one `E-CONVERGE-REMOVED` of the findings `found`."""
    refusals = [error for error in found if error["code"] == "E-CONVERGE-REMOVED"]
    assert len(refusals) == 1, f"the key was given to the other kind of Registry, and check says {found}"
    return refusals[0]


def refused_before_and_after_it_lands(world: World, repo: Path, held: str, following: str) -> None:
    """The staged configuration refused at its file, then, landed past the hook, by convergence and every mint at the
    Ledger's ref, no Ledger ref moved."""
    error = removal(staged(world, repo))
    assert error["location"].startswith(CONFIG), error
    assert "dec" in error["message"] and held in error["message"], error
    assert error["next"] == following, error
    assert world.tessr(repo, "check", "--tree", "staged").code == 1
    landed(world, repo)
    before = world.remote_refs(world.root / "remote.git")
    for argv in (("setup", "converge"), ("mint", "dec", "Gate"), ("mint", "job", "Sweep")):
        answer = world.tessr(repo, *argv, "--json")
        assert answer.code == 1, f"tessr {' '.join(argv)}: exit {answer.code}\n{answer.out}"
        error = answer.error()
        assert (error["code"], error["location"]) == ("E-CONVERGE-REMOVED", "refs/tessera/alloc/dec"), error
        assert error["next"] == following, error
    assert world.remote_refs(world.root / "remote.git") == before, "a refused command moved a Ledger ref"


def test_the_global_registry_never_takes_the_key_of_a_registry_that_granted_a_number(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = retired(world)
    redeclared(world, repo, DEC, names("dec"))
    refused_before_and_after_it_lands(world, repo, "[registries.dec]", "give [global] another key")


def bound_name(world: World) -> Path:
    """The Global registry of the key `dec`, whose one Entry is retired and whose removal has landed."""
    repo = landed_repo(world, HEAD + OTHER + names("dec"), {LEXICON: TABLE})
    ran(world.tessr(repo, "mint", "dec", "Gate"))
    land(world, repo)
    ran(world.tessr(repo, "retire", "NAME-1", "--now", "--force"))
    write(repo, {LEXICON: TABLE})
    redeclared(world, repo, names("dec"), "\n")
    landed(world, repo)
    ran(world.tessr(repo, "setup", "converge"))
    return repo


def test_a_registry_never_takes_the_key_of_a_global_registry_that_bound_a_name(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = bound_name(world)
    redeclared(world, repo, OTHER, OTHER + DEC)
    refused_before_and_after_it_lands(world, repo, "[global]", "give [registries.dec] another key")


def test_while_a_row_is_active_the_next_first_restores_the_declaration(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = landed_repo(world, HEAD + OTHER + DEC, FILES)
    ran(world.tessr(repo, "retire", "DEC-1", "--now", "--force"))
    redeclared(world, repo, DEC, names("dec"))
    error = removal(staged(world, repo))
    assert error["next"].startswith("restore [registries.dec] in .tessera/registries.toml"), error
    landed(world, repo)
    error = world.tessr(repo, "setup", "converge", "--json").error()
    assert error["code"] == "E-CONVERGE-REMOVED", error
    assert error["next"].startswith("restore [registries.dec] in .tessera/registries.toml"), error


# -- the ways out -------------------------------------------------------------------------------------------------------

def first_name(world: World, repo: Path, key: str) -> str:
    """The id of the first name minted once the declaration staged in `repo` passes, lands and starts its Ledger."""
    assert staged(world, repo) == []
    landed(world, repo)
    ran(world.tessr(repo, "setup", "converge"))
    return ran(world.tessr(repo, "mint", key, "Gate", "--json")).json()["id"]


def test_another_key_starts_the_names_from_one(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = retired(world)
    redeclared(world, repo, DEC, names("names"))
    held = ledger(world, repo, "dec")
    assert first_name(world, repo, "names") == "NAME-1"
    assert ledger(world, repo, "dec") == held


def test_a_purge_frees_the_key_and_keeps_the_numbers_taken(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2, ADR-13.2
    repo = retired(world)
    redeclared(world, repo, DEC, "\n")
    landed(world, repo)
    digest = ran(world.tessr(repo, "ledger", "purge", "dec", "--plan", "--json")).json()["digest"]
    ran(world.tessr(repo, "ledger", "purge", "dec", "--confirm", "dec", "--digest", digest))
    redeclared(world, repo, OTHER, OTHER + names("dec"))
    assert first_name(world, repo, "dec") == "NAME-1"
    assert world.ledger_file(world.root / "remote.git", "refs/tessera/floor/DEC", "counter") == "2\n"


def taken_before(world: World, *, bound: bool) -> Path:
    """A repository where `[global]` had taken the key `dec` before the rule, `dec`'s own entries retired: its prefix
    NAME is recorded in the Ledger of `dec`, and with `bound` NAME-3 binds "Gate" there."""
    repo = retired(world)
    head = ledger(world, repo, "dec")
    remote = world.root / "remote.git"
    held = {name: world.ledger_file(remote, head, name) or "" for name in ("entries", "granted", "prefixes")}
    recorded = {"prefixes": held["prefixes"] + "NAME\n", "op": "prefix NAME\n"}
    taker = hand_commit(world, remote, head, recorded, "Record prefix NAME of dec")
    if bound:
        line = world.git(repo, "hash-object", LEXICON)
        recorded = {"entries": held["entries"] + f"3\tactive\t{LEXICON}#gate\t{line}\n", "counter": "3\n",
                    "granted": held["granted"] + "3\t2026-01-01\n", "names": "Gate\t3\tactive\t\n",
                    "op": "mint 3 Gate\nbind 3 Gate\n"}
        taker = hand_commit(world, remote, taker, recorded, "Grant NAME-3")
        write(repo, {LEXICON: TABLE + "| NAME-3 | Gate |  | A door. |\n"})
    world.git(remote, "update-ref", "refs/tessera/alloc/dec", taker)
    redeclared(world, repo, DEC, names("dec"))
    landed(world, repo)
    ran(world.tessr(repo, "system", "fetch"))
    return repo


def test_a_key_taken_before_the_rule_is_given_up_with_its_prefix(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = taken_before(world, bound=False)
    redeclared(world, repo, names("dec"), names("names"))
    assert [error["code"] for error in staged(world, repo)] == ["E-CONVERGE-PREFIX"]
    landed(world, repo)
    before = world.remote_refs(world.root / "remote.git")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 1 and converged.error()["code"] == "E-CONVERGE-PREFIX", converged.out
    assert world.remote_refs(world.root / "remote.git") == before
    redeclared(world, repo, names("names"), names("names", "WORD"))
    assert first_name(world, repo, "names") == "WORD-1"


def test_a_ledger_that_binds_a_name_is_the_global_registrys_whatever_it_held_before(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = taken_before(world, bound=True)
    ran(world.tessr(repo, "setup", "converge"))
    assert ran(world.tessr(repo, "mint", "dec", "Lamp", "--json")).json()["id"] == "NAME-4"
    land(world, repo)
    redeclared(world, repo, names("dec"), DEC)
    landed(world, repo)
    error = world.tessr(repo, "setup", "converge", "--json").error()
    assert (error["code"], error["location"]) == ("E-CONVERGE-REMOVED", "refs/tessera/alloc/dec"), error
    assert error["next"].startswith('restore [global] with key = "dec" in .tessera/registries.toml'), error


def test_that_registry_is_refused_too_once_the_removal_of_the_names_has_landed(world):
    # refs: AC-draft-63bdd2-3, ADR-1.2
    repo = taken_before(world, bound=True)
    ran(world.tessr(repo, "setup", "converge"))
    ran(world.tessr(repo, "retire", "NAME-3", "--now", "--force"))
    write(repo, {LEXICON: TABLE})
    redeclared(world, repo, names("dec"), "\n")
    landed(world, repo)
    ran(world.tessr(repo, "setup", "converge"))
    redeclared(world, repo, OTHER, OTHER + DEC)
    refused_before_and_after_it_lands(world, repo, "[global]", "give [registries.dec] another key")


@pytest.mark.parametrize("again", [DEC, FILE_DEC], ids=["as a directory", "as a file"])
def test_a_registry_declared_again_resumes_its_ledger(world, again):
    # refs: AC-draft-63bdd2-3, AC-129
    repo = retired(world)
    redeclared(world, repo, DEC, "\n")
    world.git(repo, "rm", "-q", "docs/dec/DEC-1.md", "docs/dec/DEC-2.md")
    landed(world, repo)
    ran(world.tessr(repo, "setup", "converge"))
    if again == FILE_DEC:
        write(repo, {"docs/decisions.md": "# Decisions\n"})
    redeclared(world, repo, OTHER, OTHER + again)
    assert staged(world, repo) == []
    landed(world, repo)
    ran(world.tessr(repo, "setup", "converge"))
    assert ran(world.tessr(repo, "mint", "dec", "Three", "--json")).json()["id"] == "DEC-3"
    assert ran(world.tessr(repo, "resolve", "DEC-2", "--json")).json()["state"] == "retired"
