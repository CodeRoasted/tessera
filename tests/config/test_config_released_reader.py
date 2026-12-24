"""The reader of each released schema gives *the same configuration* (ADR-6.2): a file of that schema, read in the
history, declares what the same file declares at this tool's schema, in every table and at every key. The files hold
every key of the schema (`test_the_files_hold_every_key_of_the_schema`), so a table the schema gains, or one a reader
forgets, fails here, whatever command would have shown it."""

from __future__ import annotations

import json
import tomllib
from dataclasses import fields, replace
from pathlib import Path

import pytest

from support.upgrade import CONFIG, MODES, RELEASED, TOOL, at_schema
from support.world import write_lf
from tessr.config import config
from tessr.foundation.gitio import Git

SHA = "0123456789abcdef0123456789abcdef01234567"
EVERY_KEY = """\
schema = {schema}

[project]
name = "whole"
{default_branch}slugs = "unicode"
scope = "whole"

[scopes.pub]
url = "https://pub.invalid/pub.git"

[allocator]
remote = "{remote}"

[registries.spec]
prefix = "SPEC"
title = "Specifications"
names = ["Specification"]
description = "What a part must do."
counter_start = 3
lifetime = "temporary"
max_age = 30
check_links = false
cite_policy = "strict"
reused = {{ "7" = "{sha}" }}

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{{PREFIX}}-{{n}}.md"
exclude = ["docs/spec/index.md"]
candidates = "named"
include = ["docs/spec/kept.md"]

[registries.spec.document]
kind = "markdown"
unlabelled = "none"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}) "
at = "start"
scope = "entry"
required = true

[registries.spec.shape]
enforce = "new"
headings = "closed"
max_lines = 40
max_entries = 50
max_bytes = 4000
section_max_bytes = 900
max_sections = 6
cited_from = ["spec"]

[[registries.spec.shape.sections]]
title = "Errors"
label = "1"
required = false
max_lines = 12
max_bytes = 700

[[registries.spec.shape.fields]]
name = "Status"
value = "enum"
values = ["open", "closed"]
required = false

[[registries.spec.shape.fields]]
name = "Parent"
value = "addresses"
cites = ["spec"]

[registries.task]
prefix = "TASK"
title = "Tasks"
counter_start = 1

[registries.task.storage]
kind = "file"
path = "docs/tasks.md"

[registries.task.rows]
on = "heading"
level = 3
syntax = "{{id}} — "

[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "file"
path = "docs/notes.md"

[registries.note.rows]
on = "table"
column = "Term"
key = "text"

[registries.risk]
prefix = "RISK"
title = "Risks"
counter_start = 1

[registries.risk.storage]
kind = "file"
path = "docs/risks.md"

[registries.risk.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Meaning"

[global]
key = "words"
prefix = "WORD"
title = "Words"
cite_policy = "strict"
files = ["docs/words.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[citations]
exclude = ["fix/**"]
history = ["CHANGELOG.md"]
debt = ["docs/old.md"]

[links]
untracked = ["build/**"]

[policy]
adopt_on_commit = true
draft = "all"

[identity]
baseline = "{sha}"
vouched = "read by its owner"

[horizon]
start = "{sha}"

[mcp]
clients = ["claude-code"]
max_results = 7
max_bytes = 9000
max_calls_per_minute = 11
"""
BOTH = pytest.mark.parametrize("mode", MODES)
FROM_RELEASED = pytest.mark.parametrize("schema", RELEASED)


def whole(mode: str, schema: int) -> str:
    """The configuration of every key, at `schema`: `project.default_branch` in Local mode, which alone takes it."""
    local = mode == "local"
    return EVERY_KEY.format(schema=schema, sha=SHA, remote="" if local else "origin",
                            default_branch='default_branch = "main"\n' if local else "")


def stated() -> set[tuple[str, ...]]:
    """Every key the schema of this tool admits, as a path, `*` for a name the file chooses and `[]` for an item."""
    document = json.loads((Path(config.__file__).parent / config.SCHEMA_FILE).read_text("utf-8"))
    out: set[tuple[str, ...]] = set()

    def read(node: dict, path: tuple[str, ...]) -> None:
        if "$ref" in node:
            node = document["$defs"][node["$ref"].rsplit("/", 1)[1]]
        for key, below in node.get("properties", {}).items():
            out.add((*path, key))
            read(below, (*path, key))
        if isinstance(node.get("additionalProperties"), dict):
            read(node["additionalProperties"], (*path, "*"))
        if "items" in node:
            read(node["items"], (*path, "[]"))

    read(document["$defs"]["registries"], ())
    return out


def held(value: object, path: tuple[str, ...], admitted: set[tuple[str, ...]]) -> set[tuple[str, ...]]:
    """The keys of `admitted` that `value`, read at `path`, holds."""
    out: set[tuple[str, ...]] = set()
    if isinstance(value, dict):
        for key, below in value.items():
            at = (*path, key) if (*path, key) in admitted else (*path, "*")
            out |= ({at} & admitted) | held(below, at, admitted)
    elif isinstance(value, list):
        for item in value:
            out |= held(item, (*path, "[]"), admitted)
    return out


def committed(world, mode: str) -> tuple[Path, dict[int, str]]:
    """A repository whose history holds the whole configuration at each released schema, then at this tool's; the
    commit of each."""
    repo, at = world.repo("whole"), {}
    world.git(repo, "remote", "add", "origin", "https://whole.invalid/whole.git")
    for schema in (*RELEASED, TOOL):
        (repo / CONFIG).parent.mkdir(exist_ok=True)
        write_lf(repo / CONFIG, whole(mode, schema))
        at[schema] = world.commit_all(repo, f"the configuration at schema {schema}")
    return repo, at


def read_in_history(git: Git, commit: str) -> tuple[dict, config.DesiredState]:
    """The configuration of `commit` as the history reads it: its document, and all it declares."""
    data = git.read_paths([f"{commit}:{CONFIG}"])[f"{commit}:{CONFIG}"]
    documents, defects = config.validate_documents({CONFIG: data}, replace(config.format_context(git), released=True))
    assert defects == [], [(defect.location, defect.message) for defect in defects]
    return documents[CONFIG], config.state_from(documents, commit, data, "main")


def declared(registries: dict[str, config.Registry] | None) -> dict[str, dict[str, object]]:
    """Each Registry's every field by name, its file-name template by what binds it, since two bound templates are
    equal only when they are one object."""
    return {key: {field.name: getattr(registry, field.name) for field in fields(registry)}
            | {"template": (registry.template.template.source, registry.template.prefix, registry.template.former)}
            for key, registry in (registries or {}).items()}


def test_the_files_hold_every_key_of_the_schema():
    # refs: ADR-6.2, AC-draft-3b2d9d-1
    """The comparison below is worth what its files hold: a key the schema gains is missing here until they hold it."""
    admitted = stated()
    assert {("schema",), ("registries", "*", "rows", "level"), ("global", "rows", "aliases")} <= admitted
    found = set().union(*(held(tomllib.loads(whole(mode, TOOL)), (), admitted) for mode in MODES))
    assert admitted - found == set(), "keys of the schema no file here holds"


@BOTH
@FROM_RELEASED
def test_a_configuration_of_a_released_schema_declares_what_the_same_file_declares_at_this_one(world, mode, schema):
    # refs: ADR-6.2, AC-draft-3b2d9d-1
    repo, at = committed(world, mode)
    git = Git(repo)
    old, new = read_in_history(git, at[schema]), read_in_history(git, at[TOOL])
    assert old[0] == new[0], "the document"
    for field in fields(new[1]):
        if field.name not in ("coordinate", "source", "registries"):
            assert getattr(old[1], field.name) == getattr(new[1], field.name), field.name
    assert declared(old[1].registries) == declared(new[1].registries)
    assert config.readable_at(git, [at[schema]]) == {at[schema]: True}
    read = config.registries_at_many(git, [at[schema], at[TOOL]])
    assert read[at[TOOL]] and declared(read[at[schema]]) == declared(read[at[TOOL]]), "the Registries a commit declares"


@BOTH
def test_control_the_whole_configuration_at_a_released_schema_is_this_one_s_but_its_number(mode):
    # refs: ADR-6.2
    for schema in RELEASED:
        assert at_schema(whole(mode, schema), TOOL) == whole(mode, TOOL)
