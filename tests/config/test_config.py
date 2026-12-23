"""AC-1 strict parse, AC-2 no warnings, AC-3 one configuration file."""

from __future__ import annotations

import pytest

from support.world import EXAMPLE_REGISTRIES, configured, local_project


def committed_repo(world, registries: str, remote: str | None = ""):
    """A repository whose default branch holds exactly this configuration, local mode unless `remote` says otherwise
    (None: `registries` declares its own `[allocator]`)."""
    repo = world.repo("repo")
    world.write_config(repo, registries, remote)
    world.commit_all(repo)
    return repo


def errors_of(result):
    payload = result.json()
    assert "error" in payload, f"expected an error, got {payload}"
    errors = payload["error"] if isinstance(payload["error"], list) else [payload["error"]]
    return [(err["code"], err["location"]) for err in errors]


SINGLE_DEFECTS = [
    pytest.param(EXAMPLE_REGISTRIES.replace('prefix = "DEC"', 'prefix = "DEC'),
                 ("E-CONFIG-SYNTAX", ".tessera/registries.toml:17:"), id="syntax"),
    pytest.param(EXAMPLE_REGISTRIES.replace('prefix = "DEC"', 'prefix = "dec"'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.dec.prefix"), id="schema-pattern"),
    pytest.param(EXAMPLE_REGISTRIES.replace("schema = 15", "schema = 9"),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#schema"), id="schema-version"),
    pytest.param(EXAMPLE_REGISTRIES.replace('title = "Rulings"\n', ""),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.rulings.title"), id="schema-missing"),
    pytest.param(EXAMPLE_REGISTRIES.replace('kind = "directory"\npath = "docs/wip"', 'kind = "rows"\npath = "docs/wip"'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.wip.storage.kind"), id="schema-kind"),
    pytest.param(EXAMPLE_REGISTRIES.replace('path = "docs/wip"', 'path = "../wip"'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.wip.storage.path"), id="schema-path"),
    pytest.param(EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{n}{title}.md"\n'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.dec.storage.file_name"), id="schema-file-name"),
    pytest.param(EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\npattern = "^[0-9]+"\n'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.dec.storage.pattern"),
                 id="schema-pattern-removed"),
    pytest.param(EXAMPLE_REGISTRIES.replace('name = "tessera"\n', 'name = "tessera"\nslugs = "latin"\n'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#project.slugs"), id="schema-slugs"),
    pytest.param(EXAMPLE_REGISTRIES.replace('prefix = "RUL"', 'prefix = "DEC"'),
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.rulings.prefix"), id="semantic-S1"),
    pytest.param(EXAMPLE_REGISTRIES.replace('[registries.wip.storage]\nkind = "directory"\npath = "docs/wip"\n\n', ""),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.wip.storage"), id="schema-storage-missing"),
    pytest.param(EXAMPLE_REGISTRIES.replace('path = "docs/wip"', 'path = "docs/dec/wip"'),
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.wip.storage.path"), id="semantic-S3"),
]


@pytest.mark.parametrize("registries,expected", SINGLE_DEFECTS)
def test_ac1_single_planted_defect(world, registries, expected):
    repo = committed_repo(world, registries)
    result = world.tessr(repo, "setup", "validate", "--json")
    assert result.code == 1, f"exit {result.code}, expected 1; output {result.out}"
    found = errors_of(result)
    assert len(found) == 1, f"expected exactly one error, found {found}"
    code, location = found[0]
    assert code == expected[0] and location.startswith(expected[1]), f"expected {expected}, found {found[0]}"
    human = world.tessr(repo, "setup", "validate")
    assert human.err.startswith(f"tessr: error[{expected[0]}]: {location}: "), human.err
    assert "; expected " in human.err and ", found " in human.err and "\n  next: " in human.err
    if expected[0] == "E-CONFIG-SCHEMA":
        assert "`" not in human.err, f"E-CONFIG-SCHEMA writes a key bare, a value in double quotes: {human.err}"


def test_ac1_source_missing(world):
    repo = world.repo("repo")
    world.write_config(repo, EXAMPLE_REGISTRIES, remote="")
    result = world.tessr(repo, "setup", "validate", "--json")
    assert result.code == 1
    assert errors_of(result) == [("E-CONFIG-SOURCE", "refs/heads/main")]


def test_ac1_k_defects_reported_in_fixed_order(world):
    registries = (EXAMPLE_REGISTRIES
                  .replace('name = "tessera"', 'name = "tessera"\nowner = "x"')
                  .replace('prefix = "RUL"', 'prefix = "DEC"')
                  .replace('counter_start = 1\n\n[registries.design-notes.storage]',
                           'counter_start = 0\n\n[registries.design-notes.storage]')
                  .replace('path = "docs/roadmap"', 'path = "/abs"'))
    repo = committed_repo(world, local_project(registries) + '\n[allocator]\nremote = ""\nretries = 3\n', remote=None)
    result = world.tessr(repo, "setup", "validate", "--json")
    assert result.code == 1
    expected = [
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#allocator.retries"),
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#project.owner"),
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.design-notes.counter_start"),
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.roadmap.storage.path"),
        ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.rulings.prefix"),
    ]
    assert errors_of(result) == expected, f"expected {expected}\nfound    {errors_of(result)}"


def test_ac2_no_warnings_on_any_fixture(world):
    """Every CLI call in this suite passes conftest.check_only_errors; this sweep adds valid and invalid runs."""
    repo = committed_repo(world, EXAMPLE_REGISTRIES)
    for argv in (("setup", "validate",), ("setup", "validate", "--worktree"), ("status",), ("setup", "converge", "--plan"), ("setup", "converge",),
                 ("mint", "dec", "First"), ("mint", "nope", "x"), ("mint", "dec", " padded"), ("sync",),
                 ("init",), ("status", "--json"), ("bogus",)):
        result = world.tessr(repo, *argv)
        assert result.code in (0, 1, 2), f"tessr {argv}: exit {result.code}"


@pytest.mark.parametrize("key,value", [("path", '"docs/dec"'), ("kind", '"directory"'), ("file_name", '"{n}.md"'),
                                       ("exclude", '["README.md"]')])
def test_ac3_storage_key_in_declaration_refused(world, key, value):
    registries = EXAMPLE_REGISTRIES.replace('prefix = "DEC"', f'prefix = "DEC"\n{key} = {value}')
    repo = committed_repo(world, registries)
    result = world.tessr(repo, "setup", "validate", "--json")
    assert result.code == 1
    assert errors_of(result) == [("E-CONFIG-SCHEMA", f".tessera/registries.toml#registries.dec.{key}")]
    assert "[registries.dec.storage]" in result.error()[0]["next"], result.error()[0]


AC3_REGISTRIES = """\
schema = 15

[project]
name = "one-file"
default_branch = "main"

[allocator]
remote = ""

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}-{title}.md"
exclude = ["README.md"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "heading"
level = 2

[global]
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"
"""
"""AC-3's fixture: the one configuration file declaring `[allocator]`, a directory registry with every storage key, a
file registry and the global registry's declaring files."""

def ac3_refusal(world, registries: str) -> dict:
    """`validate --worktree` on AC-3's fixture made `registries`: the one error it refuses with."""
    repo = world.repo("repo")
    world.write_config(repo, registries, remote=None)
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, f"exit {result.code}, expected 1; output {result.out}"
    errors = result.error()
    assert len(errors) == 1, f"expected exactly one error, found {errors_of(result)}"
    return errors[0]


def test_ac3_the_one_configuration_file_validates(world):
    repo = world.repo("repo")
    world.write_config(repo, AC3_REGISTRIES, remote=None)
    result = world.tessr(repo, "setup", "validate", "--worktree")
    assert (result.code, result.out, result.err) == (0, "valid (worktree)\n", ""), result.err


def test_ac3_a_top_level_storage_table_is_an_unknown_key(world):
    error = ac3_refusal(world, AC3_REGISTRIES + '\n[storage]\nadr = { kind = "directory", path = "docs/adr" }\n')
    assert (error["code"], error["location"]) == ("E-CONFIG-SCHEMA", ".tessera/registries.toml#storage"), error
    assert error["message"] == "unknown key storage", error


def test_ac3_schema_8_is_refused_at_its_schema_key_as_any_other_schema(world):
    error = ac3_refusal(world, AC3_REGISTRIES.replace("schema = 15\n", "schema = 8\n", 1))
    assert (error["code"], error["location"], error["expected"], error["found"], error["next"]) == (
        "E-CONFIG-SCHEMA", ".tessera/registries.toml#schema", "15", "8", "set schema = 15"), error


def test_another_schema_is_the_one_error_of_a_file_holding_a_key_this_schema_does_not_know(world):
    # refs: AC-292
    error = ac3_refusal(world, AC3_REGISTRIES.replace("schema = 15\n", "schema = 9\n", 1)
                        + '\n[storage]\nadr = { kind = "directory", path = "docs/adr" }\n')
    assert (error["location"], error["next"]) == (".tessera/registries.toml#schema", "set schema = 15"), error


def test_adr26_2_24_11_an_unknown_key_is_written_bare_in_its_message_expected_and_found(world):
    """ADR-26.2.24.11's exact line, for an unknown key `registry`."""
    repo = committed_repo(world, EXAMPLE_REGISTRIES)
    world.write_config(repo, EXAMPLE_REGISTRIES + '\n[registry]\nkey = "x"\n', "")
    human = world.tessr(repo, "setup", "validate", "--worktree")
    assert human.code == 1 and human.err.splitlines()[0] == (
        "tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registry: unknown key registry; expected one of schema, "
        "project, scopes, allocator, registries, global, citations, links, policy, identity, horizon, mcp, found key "
        "registry."), human.err


@pytest.mark.parametrize("edit", [
    pytest.param(lambda text: text.replace('default_branch = "main"\n', ""), id="local-mode-default-branch"),
    pytest.param(lambda text: text.replace('path = "docs/wip"', 'path = "docs/../wip"'), id="dot-dot-component"),
    pytest.param(lambda text: text.replace('prefix = "RUL"', "prefix = 1"), id="wrong-type"),
    pytest.param(lambda text: text.replace("schema = 15", "schema = 9"), id="const"),
    pytest.param(lambda text: text.replace('title = "Rulings"\n', ""), id="missing-key"),
])
def test_adr26_2_24_11_no_schema_refusal_holds_a_backtick(world, edit):
    """Each `E-CONFIG-SCHEMA` the edit plants writes its keys bare and its values in double quotes: no message,
    `expected`, `found` or `next:` holds a backtick."""
    repo = committed_repo(world, EXAMPLE_REGISTRIES)
    world.write_config(repo, edit(configured(EXAMPLE_REGISTRIES, "")), None)
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    errors = result.json()["error"]
    errors = errors if isinstance(errors, list) else [errors]
    schema = [error for error in errors if error["code"] == "E-CONFIG-SCHEMA"]
    assert result.code == 1 and schema, result.out
    for error in schema:
        assert not any("`" in error[field] for field in ("message", "expected", "found", "next")), error


def test_validate_valid_default_and_worktree(world):
    repo = committed_repo(world, EXAMPLE_REGISTRIES)
    assert world.tessr(repo, "setup", "validate").out.strip() == "valid (default)"
    assert world.tessr(repo, "setup", "validate", "--worktree").out.strip() == "valid (worktree)"


AC42_BROKEN = {
    "t1": "{title}.md",
    "t2": "{title}-{n}-{title}.md",
    "t3": "{n}{title}.md",
    "t4": "{n}1.md",
    "t5": "../{n}.md",
    "t6": "{n}.txt",
    "t7": "{date}-{n}.md",
}


def seven_registries(templates: dict[str, str]) -> str:
    registries = 'schema = 15\n\n[project]\nname = "grammar"\n'
    for key, template in templates.items():
        registries += (f'\n[registries.{key}]\nprefix = "{key.upper()}"\ntitle = "{key}"\ncounter_start = 1\n'
                       f'\n[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\nfile_name = \'{template}\'\n')
    return registries


def test_ac42_one_refusal_per_broken_rule(world):
    repo = committed_repo(world, seven_registries(AC42_BROKEN))
    result = world.tessr(repo, "setup", "validate", "--json")
    assert result.code == 1, result.out
    errors = result.error()
    found = [(err["code"], err["location"]) for err in errors]
    expected = [("E-CONFIG-SCHEMA", f".tessera/registries.toml#registries.{key}.storage.file_name")
                for key in sorted(AC42_BROKEN)]
    assert found == expected, f"expected {expected}\nfound    {found}"
    for err, key in zip(errors, sorted(AC42_BROKEN)):
        assert f"({key.upper()}:" in err["message"], f"{key}: the message must name the broken rule: {err['message']}"


def test_ac42_table_templates_validate(world):
    templates = {"plain": "{PREFIX}-{n}.md", "padded": "{n:04}-{title}.md", "nested": "{n}-{title}/README.md"}
    registries = seven_registries(templates)
    repo = committed_repo(world, registries.replace('name = "grammar"\n', 'name = "grammar"\nslugs = "unicode"\n'))
    result = world.tessr(repo, "setup", "validate")
    assert result.code == 0 and result.out.strip() == "valid (default)", result.err


# -- schema 3: document forms and exclude patterns ---------------------------------------

DOCUMENT = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true
"""


@pytest.mark.parametrize("registries, location", [
    (EXAMPLE_REGISTRIES + DOCUMENT.replace('syntax = "{label} "', 'syntax = "{label} {x}"'),
     ".tessera/registries.toml#registries.dec.document.labels[0].syntax"),
    (EXAMPLE_REGISTRIES + DOCUMENT.replace('syntax = "{label} "', 'syntax = "no field"'),
     ".tessera/registries.toml#registries.dec.document.labels[0].syntax"),
    (EXAMPLE_REGISTRIES + DOCUMENT.replace('shape = "number"', 'shape = "roman"'),
     ".tessera/registries.toml#registries.dec.document.labels[0].shape"),
    (EXAMPLE_REGISTRIES + '\n[registries.dec.document]\nkind = "markdown"\nlabels = []\n',
     ".tessera/registries.toml#registries.dec.document.labels"),
    (EXAMPLE_REGISTRIES + DOCUMENT.replace('kind = "markdown"', 'kind = "rst"'),
     ".tessera/registries.toml#registries.dec.document.kind"),
    (EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nexclude = ["/README.md"]\n'),
     ".tessera/registries.toml#registries.dec.storage.exclude[0]"),
    (EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nexclude = ["[a"]\n'),
     ".tessera/registries.toml#registries.dec.storage.exclude[0]"),
    (EXAMPLE_REGISTRIES.replace('kind = "directory"\npath = "docs/dec"\n', 'kind = "rows"\npath = "docs/dec.md"\n'),
     ".tessera/registries.toml#registries.dec.storage.kind"),
    (EXAMPLE_REGISTRIES + '\n[policy]\nadopt_on_commit = "yes"\n',
     ".tessera/registries.toml#policy.adopt_on_commit"),
    (EXAMPLE_REGISTRIES + '\n[policy]\nadopt_on_push = true\n',
     ".tessera/registries.toml#policy.adopt_on_push"),
])
def test_schema_3_document_form_and_exclude_defects(world, registries, location):
    repo = world.repo("repo")
    world.write_config(repo, registries, remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, result.out
    assert errors_of(result) == [("E-CONFIG-SCHEMA", location)]


def test_schema_3_an_item_rule_marked_required_breaks_rule_s22(world):
    repo = world.repo("repo")
    world.write_config(repo, EXAMPLE_REGISTRIES + DOCUMENT.replace('on = "heading"', 'on = "item"'), remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, result.out
    assert errors_of(result) == [("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.dec.document.labels[0].required")]


@pytest.mark.parametrize("shape", ["number", "section", "code", "token"])
def test_schema_3_valid_declaration(world, shape):
    repo = world.repo("repo")
    registries = EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nexclude = ["README.md", "drafts/**"]\n')
    world.write_config(repo, registries + DOCUMENT.replace('shape = "number"', f'shape = "{shape}"'), remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree")
    assert result.code == 0, f"shape {shape}: {result.err}"


# -- schema 5: the [mcp] table (AC-97) ---------------------------------------------------

MCP = '\n[mcp]\nclients = ["claude-code"]\n'


@pytest.mark.parametrize("table, location", [
    (MCP + "max_results = 0\n", "mcp.max_results"),
    (MCP + "max_results = 1001\n", "mcp.max_results"),
    (MCP + "max_bytes = 4095\n", "mcp.max_bytes"),
    (MCP + "max_bytes = 1048577\n", "mcp.max_bytes"),
    (MCP + "max_size = 1\n", "mcp.max_size"),
    (MCP + "max_calls_per_minute = 0\n", "mcp.max_calls_per_minute"),
    (MCP + "max_calls_per_minute = 6001\n", "mcp.max_calls_per_minute"),
    (MCP + "max_calls_per_minute = 1.5\n", "mcp.max_calls_per_minute"),
    (MCP + 'max_calls_per_minute = "130"\n', "mcp.max_calls_per_minute"),
    ('\n[mcp]\nclients = ["claude-code", "cursor", "claude-code"]\n', "mcp.clients[2]"),
    ('\n[mcp]\nclients = ["claude code"]\n', "mcp.clients[0]"),
    ('\n[mcp]\nclients = [""]\n', "mcp.clients[0]"),
    ('\n[mcp]\nclients = ["' + "c" * 65 + '"]\n', "mcp.clients[0]"),
    ("\n[mcp]\nclients = [" + ", ".join(f'"c{index}"' for index in range(33)) + "]\n", "mcp.clients"),
    ("\n[mcp]\nmax_results = 10\n", "mcp.clients"),
    ('\n[mcp]\nclients = "claude-code"\n', "mcp.clients"),
], ids=["results-0", "results-1001", "bytes-4095", "bytes-1048577", "unknown-key", "calls-0", "calls-6001",
        "calls-float", "calls-string", "duplicate", "space", "empty-name",
        "long-name", "33-clients", "no-clients", "clients-not-array"])
def test_ac97_mcp_table_defects(world, table, location):
    repo = committed_repo(world, EXAMPLE_REGISTRIES + table)
    result = world.tessr(repo, "setup", "validate", "--json")
    assert result.code == 1, f"exit {result.code}, expected 1; output {result.out}"
    found = errors_of(result)
    assert found == [("E-CONFIG-SCHEMA", f".tessera/registries.toml#{location}")], \
        f"expected exactly E-CONFIG-SCHEMA at {location}, found {found}"
    if location == "mcp.max_calls_per_minute":
        assert "unknown key" not in result.err, f"the key is declared in the schema (UG-15.3): {result.err}"




@pytest.mark.parametrize("table, expected", [
    ("", None),
    (MCP, (("claude-code",), 100, 48000, 130)),
    ("\n[mcp]\nclients = []\n", ((), 100, 48000, 130)),
    ('\n[mcp]\nclients = ["a.b_c-D9", "cursor"]\nmax_results = 1\nmax_bytes = 4096\nmax_calls_per_minute = 1\n',
     (("a.b_c-D9", "cursor"), 1, 4096, 1)),
    (MCP + "max_results = 1000\nmax_bytes = 1048576\nmax_calls_per_minute = 6000\n", (("claude-code",), 1000, 1048576, 6000)),
], ids=["absent", "defaults", "no-client", "lower-bounds", "upper-bounds"])
def test_ac97_mcp_policy_of_the_desired_state(world, table, expected):
    from tessr.config.config import load_desired
    from tessr.foundation.gitio import Git

    repo = committed_repo(world, EXAMPLE_REGISTRIES + table)
    assert world.tessr(repo, "setup", "validate").code == 0
    policy = load_desired(Git(repo)).mcp
    found = None if policy is None else (policy.clients, policy.max_results, policy.max_bytes,
                                         policy.max_calls_per_minute)
    assert found == expected, f"expected {expected}, found {found}"


def test_ac97_mcp_policy_is_read_from_the_desired_state_only(world):
    from tessr.config.config import load_desired
    from tessr.foundation.gitio import Git

    repo = committed_repo(world, EXAMPLE_REGISTRIES)
    world.write_config(repo, EXAMPLE_REGISTRIES + MCP, remote="")
    assert world.tessr(repo, "setup", "validate", "--worktree").code == 0
    policy = load_desired(Git(repo)).mcp
    assert policy is None, f"a working-tree [mcp] table must not reach the desired state; found {policy}"
