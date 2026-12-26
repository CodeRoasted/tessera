"""A value of another type than its key takes, anywhere in the configuration, is a finding at that key: whatever the
rules that then compare the keys with one another do with it, none of them fails."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from typing import Any

import pytest

from support.oddfiles import CONFIG, odd_repo, put
from tessr.config.config import REGISTRIES_FILE, dotted, format_context, load_schema, validate_documents
from tessr.foundation.gitio import Git

SCHEMA = load_schema()
COMMIT = "0" * 40
FULL: dict[str, Any] = {
    "schema": SCHEMA["$defs"]["registries"]["properties"]["schema"]["const"],
    "project": {"name": "typed", "default_branch": "main", "slugs": "ascii", "scope": "here"},
    "scopes": {"lib": {"url": "https://example.invalid/lib.git"}},
    "allocator": {"remote": ""},
    "registries": {
        "records": {
            "prefix": "REC", "title": "Records", "names": ["Records"], "description": "The records.",
            "counter_start": 1, "lifetime": "durable", "max_age": 10, "check_links": True, "cite_policy": "strict",
            "storage": {"kind": "directory", "path": "docs/records", "file_name": "{PREFIX}-{n}.md", "exclude": ["old/**"],
                        "candidates": "named", "include": ["docs/other.md"]},
            "document": {"kind": "markdown", "unlabelled": "none", "labels": [
                {"on": "heading", "shape": "number", "syntax": "{label} ", "at": "start", "scope": "entry",
                 "required": True}]},
            "shape": {"enforce": "all", "headings": "open", "max_lines": 9, "max_entries": 9, "max_bytes": 9000,
                      "section_max_bytes": 900, "max_sections": 9, "cited_from": ["rules"],
                      "sections": [{"title": "Why", "label": "1", "required": True, "max_lines": 9, "max_bytes": 900}],
                      "fields": [{"name": "Status", "value": "enum", "values": ["open"], "cites": ["rules"],
                                  "required": True}]},
            "reused": {"7": COMMIT}},
        "rules": {"prefix": "RULE", "title": "Rules", "counter_start": 1,
                  "storage": {"kind": "file", "path": "docs/rules.md"},
                  "rows": {"on": "heading", "level": 2, "syntax": "{id} — {title}"},
                  "document": {"kind": "markdown", "labels": [
                      {"on": "item", "shape": "code", "syntax": "{label}. ", "scope": "parent"}]}},
        "jobs": {"prefix": "JOB", "title": "Jobs", "counter_start": 1,
                 "storage": {"kind": "file", "path": "docs/jobs.md"},
                 "rows": {"on": "table", "column": "Id", "key": "id", "title_column": "Title"}}},
    "global": {"key": "names", "prefix": "NAME", "title": "Names", "cite_policy": "relaxed", "files": ["docs/names.md"],
               "rows": {"on": "table", "column": "Name", "aliases": "Aliases"}},
    "citations": {"exclude": ["a/**"], "history": ["b/**"], "debt": ["c.md"]},
    "links": {"untracked": ["d/**"]},
    "policy": {"adopt_on_commit": True, "draft": "all"},
    "identity": {"baseline": COMMIT, "vouched": "Somebody"},
    "horizon": {"start": COMMIT},
    "mcp": {"clients": ["one"], "max_results": 9, "max_bytes": 5000, "max_calls_per_minute": 9},
}
"""A configuration that states every key of the schema. Two keys may exclude one another: what it says is of no account."""
VALUES = {"a list": [], "a list of a text": ["REC"], "a list of a table": [{"a": 1}], "a table": {}, "a table of a key": {"a": 1},
          "a number": 7, "a decimal": 7.5, "a boolean": True, "a text": "REC"}
TYPES = {"object": dict, "array": list, "integer": int, "boolean": bool, "string": str}

Path = tuple[str | int, ...]


def walked(value: Any, schema: dict[str, Any], path: Path = ()) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Each key and each item below `value`: its path, and what the schema says of it."""
    while "$ref" in schema:
        schema = SCHEMA["$defs"][schema["$ref"].rsplit("/", 1)[1]]
    children = (enumerate(value) if isinstance(value, list) else value.items() if isinstance(value, dict) else ())
    for key, held in children:
        said = schema["items"] if isinstance(value, list) else schema.get("properties", {}).get(
            key, schema.get("additionalProperties"))
        while "$ref" in said:
            said = SCHEMA["$defs"][said["$ref"].rsplit("/", 1)[1]]
        yield (*path, key), said
        yield from walked(held, said, (*path, key))


PLACES = dict(walked(FULL, SCHEMA["$defs"]["registries"]))


def toml(value: Any) -> str:
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(key)} = {toml(held)}" for key, held in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(map(toml, value)) + "]"
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")  # TOML takes no raw U+007F


def written(path: Path, value: Any) -> bytes:
    """`FULL` with `value` at `path`, each of its tables inline."""
    held = copy.deepcopy(FULL)
    inside: Any = held
    for key in path[:-1]:
        inside = inside[key]
    inside[path[-1]] = value
    return "".join(f"{key} = {toml(table)}\n" for key, table in held.items()).encode("utf-8")


def _keys(schema: dict[str, Any]) -> Iterator[int]:
    """The identity of what the schema says of each key and item, once each."""
    seen: set[int] = set()
    left = [schema]
    while left:
        said = left.pop()
        while "$ref" in said:
            said = SCHEMA["$defs"][said["$ref"].rsplit("/", 1)[1]]
        if id(said) in seen:
            continue
        seen.add(id(said))
        yield id(said)
        left += [*said.get("properties", {}).values(), *([said["items"]] if "items" in said else []),
                 *([said["additionalProperties"]] if isinstance(said.get("additionalProperties"), dict) else [])]


def test_the_configuration_walked_states_every_key_of_the_schema():
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    top = SCHEMA["$defs"]["registries"]
    assert set(_keys(top)) - {id(said) for said in PLACES.values()} == {id(top)}


@pytest.fixture
def context(world):
    return format_context(Git(world.repo("typed")))


@pytest.mark.parametrize("path", PLACES, ids=dotted)
def test_a_value_of_another_type_is_a_finding_at_its_key(context, path):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    takes = TYPES[PLACES[path]["type"]]
    missed = {}
    for name, value in VALUES.items():
        try:
            _, found = validate_documents({REGISTRIES_FILE: written(path, value)}, context)
        except Exception as error:  # any exception is the defect, and each value is tried
            missed[name] = repr(error)
            continue
        at = f"{REGISTRIES_FILE}#{dotted(path)}"
        if type(value) is not takes and ("E-CONFIG-SCHEMA", at) not in [(each.code, each.location) for each in found]:
            missed[name] = [(each.code, each.location) for each in found]
    assert missed == {}


REFUSED = {"a list for a prefix": ('prefix = "DEC"', "prefix = []", "registries.adr.prefix"),
           "a table for a prefix": ('prefix = "DEC"', "prefix = { a = 1 }", "registries.adr.prefix"),
           "a list for the kind of a row": ('on = "heading"', 'on = ["heading"]', "registries.jobs.rows.on")}


@pytest.mark.parametrize("before, after, key", REFUSED.values(), ids=REFUSED)
def test_every_command_refuses_a_value_of_another_type_at_its_key(world, before, after, key):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    repo = odd_repo(world)
    text = (repo / CONFIG).read_text(encoding="utf-8")
    assert text.count(before) == 1
    put(world, repo, {CONFIG: text.replace(before, after)})
    world.git(repo, "commit", "-q", "--no-verify", "-m", "another type")
    said = {}
    for argv in (("check",), ("brief", "DEC-1"), ("status",)):
        result = world.tessr(repo, *argv, "--json")
        errors = result.json().get("errors") or result.json()["error"]
        said[argv[0]] = (result.code, [(error["code"], error["location"].split("#")[-1])
                                       for error in (errors if isinstance(errors, list) else [errors])][:1])
    assert said == dict.fromkeys(("check", "brief", "status"), (1, [("E-CONFIG-SCHEMA", key)]))


CONTROLS = {"NUL": "\0", "an escape": "\x1b", "a delete": "\x7f", "a C1 control": "\x9b"}
SPACING = {"a tab": "\t", "a line feed": "\n", "a carriage return": "\r"}
"""What a description may hold, and no name for git or for the disk, nor what is matched against one."""
TEXTS = [path for path in PLACES if PLACES[path]["type"] == "string"]
NAMING = [path for path in TEXTS if path[-1] in ("default_branch", "url", "remote", "prefix", "path", "file_name")
          or path[-2] in ("exclude", "include", "files", "history", "debt", "untracked")]


def value_at(path: Path) -> Any:
    inside: Any = FULL
    for key in path:
        inside = inside[key]
    return inside


def in_schema_error(found: list, path: Path) -> bool:
    return ("E-CONFIG-SCHEMA", f"{REGISTRIES_FILE}#{dotted(path)}") in [(each.code, each.location) for each in found]


@pytest.mark.parametrize("path", TEXTS, ids=dotted)
def test_a_text_that_holds_a_control_character_is_a_finding_at_its_key(context, path):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    """Whether it stands inside the text or ends it."""
    sound, missed = value_at(path), []
    for name, control in {**CONTROLS, **(SPACING if path in NAMING else {})}.items():
        for value in (f"{sound[:1]}{control}{sound[1:]}", sound + control):
            try:
                _, found = validate_documents({REGISTRIES_FILE: written(path, value)}, context)
            except Exception as error:  # any exception is the defect, and each value is tried
                missed.append((name, repr(error)))
                continue
            if not in_schema_error(found, path):
                missed.append((name, [(each.code, each.location) for each in found]))
    assert missed == []


def test_a_description_written_over_several_lines_is_accepted(context):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    path = ("registries", "records", "description")
    _, found = validate_documents({REGISTRIES_FILE: written(path, "What was decided:\n\n\t- by whom\r\n\t- why.\n")},
                                  context)
    assert not in_schema_error(found, path)


@pytest.mark.parametrize("argv", [("check",), ("brief", "REC-1"), ("init",)], ids=" ".join)
def test_every_command_refuses_a_control_character_at_its_key(world, argv):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    repo = world.repo("controls", started=False)
    missed = {}
    for path in TEXTS:
        put(world, repo, {CONFIG: written(path, f"{value_at(path)[:1]}\0{value_at(path)[1:]}")})
        world.git(repo, "commit", "-q", "--no-verify", "-m", "a control character")
        refused = world.tessr(repo, *argv)
        said = refused.out + refused.err
        if refused.code != 1 or f"error[E-CONFIG-SCHEMA]: {CONFIG}#{dotted(path)}: " not in said:
            missed[dotted(path)] = (refused.code, said[:160])
    assert missed == {}
