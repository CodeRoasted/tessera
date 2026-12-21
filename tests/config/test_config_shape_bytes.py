"""AC-591's clause on the keys: `max_bytes` and `section_max_bytes` take an integer from 1 to 16 777 216 and
`max_sections` one from 1 to 1 000, each on the shape; a declared section takes `max_bytes` and no other of the three;
a Registry of table rows takes `max_bytes` alone. Each misuse is one `E-CONFIG-SCHEMA` at its key."""

from __future__ import annotations

import pytest

from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "keys"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
max_bytes = 400
section_max_bytes = 120
max_sections = 3

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_bytes = 200

[registries.tasks]
prefix = "TASK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"

[registries.tasks.shape]
max_bytes = 80
"""

R = ".tessera/registries.toml#registries."


def validated(world, registries: str, name: str):
    repo = world.repo(name)
    world.write_config(repo, registries, remote="")
    return world.tessr(repo, "setup", "validate", "--worktree", "--json")


def errors_of(result) -> list[tuple[str, str]]:
    payload = result.json()
    if "error" not in payload:
        return []
    errors = payload["error"] if isinstance(payload["error"], list) else [payload["error"]]
    return [(error["code"], error["location"]) for error in errors]


def _replace(old: str, new: str) -> str:
    assert REGISTRIES.count(old) == 1, f"{old!r} occurs {REGISTRIES.count(old)} times"
    return REGISTRIES.replace(old, new)


BOUNDS = [
    pytest.param(REGISTRIES, id="as-declared"),
    pytest.param(_replace("max_bytes = 400\nsection_max_bytes = 120\nmax_sections = 3\n",
                          "max_bytes = 1\nsection_max_bytes = 1\nmax_sections = 1\n"), id="the-least"),
    pytest.param(_replace("max_bytes = 400\nsection_max_bytes = 120\nmax_sections = 3\n",
                          "max_bytes = 16777216\nsection_max_bytes = 16777216\nmax_sections = 1000\n"), id="the-most"),
    pytest.param(_replace("max_bytes = 200\n", "max_bytes = 16777216\n"), id="a-section-at-the-most"),
]


@pytest.mark.parametrize("registries", BOUNDS)
def test_ac591_the_three_keys_are_accepted_within_their_bounds(world, registries):
    result = validated(world, registries, "bounds")
    assert (result.code, errors_of(result)) == (0, []), result.out


MISUSES = [
    pytest.param(_replace("max_bytes = 400\n", "max_bytes = 0\n"), "notes.shape.max_bytes", id="max-bytes-0"),
    pytest.param(_replace("max_bytes = 400\n", "max_bytes = 16777217\n"), "notes.shape.max_bytes",
                 id="max-bytes-past-its-bound"),
    pytest.param(_replace("max_bytes = 400\n", 'max_bytes = "400"\n'), "notes.shape.max_bytes", id="max-bytes-string"),
    pytest.param(_replace("section_max_bytes = 120\n", "section_max_bytes = 0\n"), "notes.shape.section_max_bytes",
                 id="section-max-bytes-0"),
    pytest.param(_replace("section_max_bytes = 120\n", "section_max_bytes = 16777217\n"),
                 "notes.shape.section_max_bytes", id="section-max-bytes-past-its-bound"),
    pytest.param(_replace("section_max_bytes = 120\n", 'section_max_bytes = "120"\n'),
                 "notes.shape.section_max_bytes", id="section-max-bytes-string"),
    pytest.param(_replace("max_sections = 3\n", "max_sections = 0\n"), "notes.shape.max_sections",
                 id="max-sections-0"),
    pytest.param(_replace("max_sections = 3\n", "max_sections = 1001\n"), "notes.shape.max_sections",
                 id="max-sections-past-its-bound"),
    pytest.param(_replace("max_sections = 3\n", 'max_sections = "3"\n'), "notes.shape.max_sections",
                 id="max-sections-string"),
    pytest.param(_replace("max_bytes = 200\n", "max_bytes = 0\n"), "notes.shape.sections[0].max_bytes",
                 id="a-sections-max-bytes-0"),
    pytest.param(_replace("max_bytes = 200\n", "max_bytes = 16777217\n"), "notes.shape.sections[0].max_bytes",
                 id="a-sections-max-bytes-past-its-bound"),
    pytest.param(_replace("max_bytes = 200\n", "max_bytes = 200\nmax_sections = 2\n"),
                 "notes.shape.sections[0].max_sections", id="max-sections-on-a-section"),
    pytest.param(_replace("max_bytes = 200\n", "max_bytes = 200\nsection_max_bytes = 100\n"),
                 "notes.shape.sections[0].section_max_bytes", id="section-max-bytes-on-a-section"),
    pytest.param(_replace("max_bytes = 80\n", "max_bytes = 80\nsection_max_bytes = 40\n"),
                 "tasks.shape.section_max_bytes", id="section-max-bytes-on-table-rows"),
    pytest.param(_replace("max_bytes = 80\n", "max_bytes = 80\nmax_sections = 2\n"),
                 "tasks.shape.max_sections", id="max-sections-on-table-rows"),
]


@pytest.mark.parametrize("registries,key", MISUSES)
def test_ac591_each_misuse_of_a_key_is_one_config_schema_error_at_its_key(world, registries, key):
    result = validated(world, registries, "misused")
    assert (result.code, errors_of(result)) == (1, [("E-CONFIG-SCHEMA", R + key)]), result.out
