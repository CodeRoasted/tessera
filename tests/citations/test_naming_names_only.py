"""AC-292: a configuration declares names through the global registry alone (ADR-1.2, item 8), and `brief` resolves an
argument as an Address or a name. The keys this criterion proves absent are spelled here in two parts, so that no
reader of the removed model remains under `src` or `tests` for a search to find (the build's completion check)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from support.mcp import Mcp, declare_mcp
from support.world import SRC, local_repo_with, write_lf
from tessr.foundation.errors import CATALOG

REMOVED_KEY = "lexicon"
"""The `[project]` key that named a Lexicon, schema 9's and no longer this tool's."""
REMOVED_LIST = "coverage." + "mentions"
REMOVED_CODE = "E-CHECK-" + "CONVERT"
CONFIG = ".tessera/registries.toml"

REGISTRIES = """\
schema = 15

[project]
name = "names-only"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
GLOBAL = """
[global]
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
FILES = {"docs/names.md": "# Names\n\n| Name | Meaning |\n|---|---|\n| Ledger | The allocation history. |\n"}


def names_repo(world) -> Path:
    """AC-292's fixture: `adr` holding its first Entry, titled "Ledger refs", minted, and the global registry `global`
    declaring `Ledger`, every entry bound, in Local mode."""
    repo = local_repo_with(world, FILES, registries=REGISTRIES + GLOBAL)
    done = world.tessr(repo, "mint", "adr", "Ledger refs")
    assert done.code == 0, done.out + done.err
    world.commit_all(repo, "the first decision and the bound name")
    return repo


def edit_config(repo: Path, old: str, new: str) -> None:
    text = (repo / CONFIG).read_text("utf-8")
    assert text.count(old) == 1, (old, text)
    write_lf(repo / CONFIG, text.replace(old, new, 1))


def test_ac292_a_lexicon_key_is_an_unknown_key(world):
    repo = names_repo(world)
    edit_config(repo, 'name = "names-only"\n', f'name = "names-only"\n{REMOVED_KEY} = "adr"\n')
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, result.out
    errors = result.error()
    found = [(error["code"], error["location"]) for error in (errors if isinstance(errors, list) else [errors])]
    assert found == [("E-CONFIG-SCHEMA", f"{CONFIG}#project.{REMOVED_KEY}")], found


def test_ac292_a_schema_9_file_gets_one_error_at_its_schema_key(world):
    repo = names_repo(world)
    edit_config(repo, "schema = 15\n", "schema = 9\n")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, result.out
    errors = result.error()
    [error] = errors if isinstance(errors, list) else [errors]
    assert (error["code"], error["location"]) == ("E-CONFIG-SCHEMA", f"{CONFIG}#schema"), error
    assert "schema = 15" in error["next"], error


def test_ac292_brief_resolves_an_address_or_a_name(world):
    repo = names_repo(world)
    removed_lines = ("resolved: term", "earlier entries of this term", "undeclared mentions of")
    for argument, by in (("ADR-1", "address"), ("Ledger", "name")):
        text = world.tessr(repo, "brief", argument)
        assert text.code == 0, text.out + text.err
        assert not [line for line in text.out.split("\n") if line.startswith(removed_lines)], text.out
        payload = world.tessr(repo, "brief", argument, "--json").json()
        assert payload["resolved"]["by"] == by, payload["resolved"]
        assert "earlier" not in payload["resolved"], payload["resolved"]
        assert "term" not in payload["coverage"] and "mentions" not in payload["coverage"], payload["coverage"]


def test_ac292_the_mcp_door_refuses_the_removed_list(world):
    """The MCP door's `brief` refuses `list` set to the removed list as it refuses any value outside its enum: the same
    refusal as for `citers`, another value outside it, the value aside (`cited_by` is a list since ADR-10.2)."""
    repo = names_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    try:
        answers = {value: session.tool("brief", {"address": "Ledger", "list": value})
                   for value in (REMOVED_LIST, "citers")}
    finally:
        session.close()
    removed, other = answers[REMOVED_LIST], answers["citers"]
    assert removed.get("isError") and other.get("isError"), answers
    assert removed["content"][0]["text"] == other["content"][0]["text"].replace('"citers"', f'"{REMOVED_LIST}"'), \
        answers


@pytest.mark.parametrize("term, next_action", [
    ("Widget", "brief an address, or declare a [global] table in .tessera/registries.toml"),
    ("Ledger", "tessr explain Ledger"),
])
def test_ac81_ac292_with_no_global_registry_a_name_is_refused(world, term, next_action):
    """AC-292 and AC-419: with no global registry, a name is refused `E-BRIEF-TERM`; its `next:` declares a `[global]`
    table, unless the word is one `tessr explain` defines (`Ledger`, a shipped word), which it hands over to."""
    repo = names_repo(world)
    edit_config(repo, GLOBAL, "")
    world.commit_all(repo, "no global registry")
    result = world.tessr(repo, "brief", term, "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert (error["code"], error["message"], error["next"]) == (
        "E-BRIEF-TERM", "the argument is not an address of a declared prefix, and the project declares no global "
                        "registry", next_action), error


def test_ac292_a_text_keyed_file_registry_has_no_migration(world):
    """`registry migrate adr --plan` on a configuration whose only Registry is a text-keyed file registry of table rows
    refuses as it refuses any other file registry, writing nothing; and no code of `registry migrate` writes a
    `[global]` table."""
    keyed = REGISTRIES.replace('kind = "directory"\npath = "docs/adr"\n', 'kind = "file"\npath = "docs/adr.md"\n\n'
                               '[registries.adr.rows]\non = "table"\ncolumn = "Term"\nkey = "text"\n')
    repo = local_repo_with(world, {"docs/adr.md": "# Terms\n\n| Term | Meaning |\n|---|---|\n| Ledger | x |\n"},
                           registries=keyed, name="keyed")
    before = (repo / CONFIG).read_bytes(), world.git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    result = world.tessr(repo, "registry", "migrate", "adr", "--plan", "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert (error["code"], error["location"], error["message"]) == (
        "E-MIGRATE-FORM", f"{CONFIG}#registries.adr.storage.kind", "a file registry's rows have no form migration"), \
        error
    assert ((repo / CONFIG).read_bytes(),
            world.git(repo, "status", "--porcelain=v1", "--untracked-files=all")) == before, "migrate wrote something"
    for module in (SRC / "tessr/migrations").glob("*.py"):
        assert "[global]" not in module.read_text("utf-8"), f"{module} writes a [global] table"


def test_ac292_no_conversion_code_and_no_conversion_configuration_line():
    assert REMOVED_CODE not in CATALOG, f"{REMOVED_CODE} is declared"
    sources = {path: path.read_text("utf-8") for path in (SRC / "tessr").rglob("*.py")}
    assert not [path for path, source in sources.items() if REMOVED_CODE in source], f"{REMOVED_CODE} is raised"
    cli = ast.unparse(ast.parse(sources[SRC / "tessr/doors/cli.py"]))
    for form in ("(converts ", "(reverts the conversion of "):
        assert form not in cli, f"check's configuration line has the form {form!r}"
