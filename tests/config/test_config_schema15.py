"""AC-593, the configuration's clauses: with a build reading schema 15, a configuration of schema 14 is refused at its
`schema` key alone, by `tessr setup validate --worktree` and by `tessr check`'s C1, expecting 15 with the `next:` `set
schema = 15`; the same configuration at 15 validates, and every key schema 14 accepts is accepted. The build before
it, the parent of the commit that sets the schema constant to 15, refuses a configuration of 15 at its `schema` key.
The numbers are the criterion's, written out: this file proves schema 15, never the build's constant."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from support.before import build_before, package_at, schema_file_at
from support.world import local_repo_with
from tessr.config.config import SCHEMA_VERSION

OLD, NEW = 14, 15
"""The schema the criterion refuses, and the one it reads."""

REGISTRIES = """\
schema = {schema}

[project]
name = "fifteen"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
exclude = ["README.md"]

[registries.notes.shape]
enforce = "new"
max_bytes = 400
section_max_bytes = 200
max_sections = 3
max_lines = 20

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_bytes = 200

[[registries.notes.shape.fields]]
name = "Owner"

[registries.tasks]
prefix = "TASK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.tasks.shape]
enforce = "all"
max_bytes = 300
section_max_bytes = 100
max_sections = 2

[registries.log]
prefix = "LOG"
title = "Log"
counter_start = 1

[registries.log.storage]
kind = "file"
path = "docs/log.md"

[registries.log.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"

[registries.log.shape]
max_bytes = 80

[global]
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"

[citations]
history = ["CHANGELOG.md"]
"""
"""Schema 14's keys across the three forms of a Registry, the byte caps of each among them, and `[global]` and
`[citations]`: the configuration both clauses read, at either number."""
SCHEMA_AT = ".tessera/registries.toml#schema"
FILES = {"docs/notes/NOTE-1-one.md": "# NOTE-1 — One\n\nOwner: Ada\n", "docs/tasks.md": "# Tasks\n",
         "docs/log.md": "# Log\n\n| ID | Title |\n|---|---|\n", "docs/names.md": "# Names\n\n| Name |\n|---|\n"}


def refusals(result) -> list[tuple[str, str, str, str]]:
    payload = result.json()
    found = payload.get("errors", payload.get("error")) or []
    found = found if isinstance(found, list) else [found]
    return [(error["code"], error["location"], str(error.get("expected")), error.get("next")) for error in found]


def at(world, schema: int, name: str) -> Path:
    """A repository whose default branch holds `REGISTRIES` at the schema this build reads, so that it converges, its
    working tree at `schema`."""
    repo = local_repo_with(world, FILES, REGISTRIES.format(schema=SCHEMA_VERSION), name=name)
    path = repo / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    path.write_bytes(text.replace(f"schema = {SCHEMA_VERSION}\n", f"schema = {schema}\n", 1).encode("utf-8"))
    return repo


def test_ac593_a_configuration_of_schema_14_is_refused_at_its_schema_key_alone_expecting_15(world):
    repo = at(world, OLD, "fourteen")
    expected = [("E-CONFIG-SCHEMA", SCHEMA_AT, str(NEW), f"set schema = {NEW}")]
    validated = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert (validated.code, refusals(validated)) == (1, expected), validated.out
    checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (checked.code, refusals(checked), checked.json()["arms_run"]) == (1, expected, ["C1"]), checked.out


def test_ac593_the_same_configuration_at_schema_15_validates(world):
    repo = at(world, NEW, "fifteen")
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert (validated.code, validated.out, validated.err) == (0, "valid (worktree)\n", ""), validated.err


def declared(node, path: tuple[str, ...] = ()) -> set[tuple[str, ...]]:
    """Every key a configuration schema file declares, by the path of definitions and properties that leads to it."""
    found: set[tuple[str, ...]] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                for name, child in value.items():
                    found.add((*path, name))
                    found |= declared(child, (*path, name))
            else:
                found |= declared(value, (*path, key) if key == "$defs" or path[-1:] == ("$defs",) else path)
    elif isinstance(node, list):
        for child in node:
            found |= declared(child, path)
    return found


@pytest.mark.reads_repository
def test_ac593_every_key_schema_14_accepts_is_accepted_at_15(world):
    """Schema 15 is schema 14 with the ratchet: each key the schema file of 14, as the build before shipped it,
    declares, the schema file this build reads declares at the same place, and `enforce` takes the same two values."""
    from tessr.config.config import load_schema

    old = schema_file_at(build_before(NEW), OLD)
    new = load_schema()
    missing = sorted(declared(old) - declared(new))
    assert missing == [], f"keys schema {OLD} accepts that schema {NEW} does not: {missing}"
    assert declared(old), "the reading of schema 14's file found no key"
    assert '"^(all|new)$"' in json.dumps(new), "enforce takes all and new at schema 15"


@pytest.mark.reads_repository
def test_ac593_the_build_before_refuses_a_configuration_of_schema_15_at_its_schema_key(world, tmp_path):
    before = package_at(build_before(NEW), tmp_path / "before")
    repo = at(world, NEW, "read-by-the-build-before")
    env = {"PYTHONPATH": os.pathsep.join([str(before)])}
    validated = world.tessr(repo, "setup", "validate", "--worktree", "--json", env=env)
    try:
        assert validated.code == 1 and [(code, location) for code, location, _, _ in refusals(validated)] == [
            ("E-CONFIG-SCHEMA", SCHEMA_AT)], validated.out + validated.err
        assert refusals(validated)[0][2] == str(OLD), validated.out
    finally:
        world.tessr(repo, "system", "engine", "stop", env=env)
