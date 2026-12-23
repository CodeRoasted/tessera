"""AC-draft-9c0c28-1, its first clause (ADR-8.2): every key of the configuration's schema file stands in exactly one
class of one list, which the judgement of a repair and that of a schema bump both read.

What this file asks of the list, whose place the contract leaves open: `tessr.config.classes.KEY_CLASSES`, a mapping
from the five names ADR-8.2 gives the classes, as it writes them, to the dotted keys of each, `*` standing for any
Registry key and any scope, `[]` for the items of an array. A key may be a table: it holds every key below it. A reader
that derives something from the list derives it when it judges, or in another module: the last test rebinds the name at
the foot of a copy of `classes.py` and reads what a repair and a bump then do."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator, Mapping
from importlib import import_module, resources
from pathlib import Path

import pytest

from support.keyclasses import (LANDED, PLANTED, ROWS, TITLE, WITHOUT_A_ROW, base, changed, land,
                                repository, stage)
from support.upgrade import RELEASED
from support.world import package_copy, write_lf
from tessr.config import config

LOOSENS = "loosens judging"
STRUCTURE, ITSELF, LOCATES, NOTHING = ("structure", "verified by itself", "locates the Desired state",
                                       "gives no verdict")
OF_A_REGISTRY = "registries.*."
CONTRACT = {
    STRUCTURE: (*(OF_A_REGISTRY + key for key in ("prefix", "names", "document", "rows", "storage.kind",
                                                  "storage.path", "storage.file_name")),
                *("global." + key for key in ("key", "prefix", "title", "files", "rows"))),
    LOOSENS: (*(OF_A_REGISTRY + key for key in ("check_links", "shape", "cite_policy", "lifetime", "counter_start",
                                                "reused", "storage.exclude", "storage.include",
                                                "storage.candidates")),
              "global.cite_policy", "citations", "links", "policy", "scopes", "project.slugs", "project.scope"),
    ITSELF: ("identity", "horizon"),
    LOCATES: ("allocator.remote", "project.default_branch"),
    NOTHING: (*(OF_A_REGISTRY + key for key in ("title", "description", "max_age")), "project.name", "mcp"),
}
"""ADR-8.2's table of classes, a table of the file named whole where the table says `every key of`."""

Classes = Mapping[str, tuple[str, ...]]


def leaves(schema: dict) -> Iterator[str]:
    """Every key a configuration may hold, down to its leaf, by dotted path: the schema file walked, `$ref` followed. A
    keyword the walk does not know, which could hide a key, fails it."""
    known = {"$ref", "type", "additionalProperties", "required", "properties", "propertyNames", "minProperties",
             "items", "minItems", "maxItems", "uniqueItems", "minimum", "maximum", "minLength", "maxLength", "pattern",
             "format", "const", "description", "title"}

    def walk(node: dict, path: str) -> Iterator[str]:
        assert set(node) <= known, f"the walk does not read {sorted(set(node) - known)} at {path or 'the root'}"
        if "$ref" in node:
            node = schema["$defs"][node["$ref"].removeprefix("#/$defs/")]
        below = [walk(held, f"{path}.{name}" if path else name) for name, held in node.get("properties", {}).items()]
        if isinstance(node.get("additionalProperties"), dict):
            below.append(walk(node["additionalProperties"], path + ".*"))
        if node.get("items", {}).get("$ref") or node.get("items", {}).get("properties"):
            below.append(walk(node["items"], path + "[]"))
        if not below:
            yield path
        for held in below:
            yield from held

    yield from walk(schema["$defs"]["registries"], "")


def shipped() -> dict:
    return json.loads((resources.files("tessr.config") / config.SCHEMA_FILE).read_bytes())


def covers(named: str, key: str) -> bool:
    return key == named or key.startswith((named + ".", named + "["))


def misplaced(schema: dict, classes: Classes) -> list[str]:
    """What keeps `classes` from being the one list of the classes of `schema`'s keys, each fault naming its key."""
    keys = [key for key in leaves(schema) if key != "schema"]
    listed = [(name, held) for name, held_by in classes.items() for held in held_by]
    out = []
    for key in keys:
        found = [name for name, held in listed if covers(held, key)]
        if len(found) != 1:
            out.append(f"{key} stands in {found or 'no class'}")
    out += [f"{held} is no key of the schema file" for _, held in listed
            if not any(covers(held, key) for key in keys)]
    return out


def the_list() -> Classes:
    try:
        return import_module("tessr.config.classes").KEY_CLASSES
    except (ImportError, AttributeError):
        pytest.fail("no one list of the classes: tessr.config.classes.KEY_CLASSES is absent", pytrace=False)


def with_key(*table: str) -> dict:
    """The schema file with one more key, `added`, in the properties `table` names."""
    schema = copy.deepcopy(shipped())
    node = schema
    for name in table:
        node = node[name]
    node["added"] = {"type": "boolean"}
    return schema


ADDED = {
    "added": ("$defs", "registries", "properties"),
    "citations.added": ("$defs", "registries", "properties", "citations", "properties"),
    "registries.*.added": ("$defs", "registries", "properties", "registries", "additionalProperties", "properties"),
    "registries.*.storage.added": ("$defs", "storage", "properties"),
    "global.added": ("$defs", "registries", "properties", "global", "properties"),
    "project.added": ("$defs", "registries", "properties", "project", "properties"),
}
"""A key added at each depth a class is given at, and one in a table (`citations`) ADR-8.2 classes whole."""
CLASSED_WHOLE = ("citations.added",)


# -- The walk ---------------------------------------------------------------------------------------------------------

def test_the_table_of_the_adr_gives_every_key_of_the_schema_file_one_class():
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """The contract against the schema file, the product's list aside: a key added to the file fails here first, and its
    change adds it to ADR-8.2's table and to `CONTRACT`."""
    assert misplaced(shipped(), CONTRACT) == []


@pytest.mark.parametrize("key", [key for key in ADDED if key not in CLASSED_WHOLE])
def test_a_key_added_to_the_schema_file_fails_the_walk(key):
    # refs: AC-draft-9c0c28-1
    assert misplaced(with_key(*ADDED[key]), CONTRACT) == [f"{key} stands in no class"]


def test_the_walk_fails_a_key_of_two_classes_and_one_the_file_lacks():
    # refs: AC-draft-9c0c28-1
    twice = {**CONTRACT, NOTHING: (*CONTRACT[NOTHING], "links.untracked", "links.gone")}
    assert misplaced(shipped(), twice) == [f"links.untracked stands in {[LOOSENS, NOTHING]}",
                                           "links.gone is no key of the schema file"]


def starred(key: str) -> str:
    """The key of a change as the schema file's walk writes it."""
    head, *rest = key.split(".")
    return ".".join([head, "*", *rest[1:]]) if head in ("registries", "scopes") else key


def rowless(schema: dict, classes: Classes) -> list[str]:
    """The keys of `schema` that `classes` says loosen judging and no row of the table changes: a table classed as one
    key has one row for all of it where its row changes a key below it, as `shape` has."""
    rows = [starred(row.change.key) for row in ROWS]
    tables = [held for held in classes[LOOSENS] if held.endswith(".shape") and any(covers(held, row) for row in rows)]
    return [key for key in leaves(schema) if any(covers(held, key) for held in classes[LOOSENS])
            and not any(covers(held, key) for held in (*rows, *tables, *WITHOUT_A_ROW))]


def test_every_key_that_loosens_judging_has_a_row_in_the_table():
    # refs: AC-draft-9c0c28-1
    """The rows the repair and the bump are driven by (`support.keyclasses.ROWS`), against the keys of the class. A key
    added to a table that is classed whole takes the table's class, and its missing row fails here."""
    assert rowless(shipped(), CONTRACT) == []
    assert rowless(with_key(*ADDED["citations.added"]), CONTRACT) == ["citations.added"]


def test_the_builds_one_list_holds_each_key_in_the_class_the_adr_gives_it():
    # refs: AC-draft-9c0c28-1, ADR-8.2
    classes = the_list()
    assert misplaced(shipped(), classes) == []

    def class_of(held: Classes, key: str) -> str:
        return next(name for name, listed in held.items() if any(covers(each, key) for each in listed))

    wrong = {key: (class_of(classes, key), class_of(CONTRACT, key)) for key in leaves(shipped())
             if key != "schema" and class_of(classes, key) != class_of(CONTRACT, key)}
    assert wrong == {}, "each key, the class the build gives it, the one ADR-8.2 does"


@pytest.mark.parametrize("key", ADDED)
def test_the_builds_list_fails_a_copy_of_the_schema_file_with_one_more_key(key):
    # refs: AC-draft-9c0c28-1
    """By its missing class, or by its missing row where the build's list classes its table whole."""
    schema, classes = with_key(*ADDED[key]), the_list()
    assert misplaced(schema, classes) == [f"{key} stands in no class"] or rowless(schema, classes) == [key]


# -- One list, two readers --------------------------------------------------------------------------------------------

MOVED = [held for held in CONTRACT[LOOSENS] if not held.startswith(("global.", "project.", "scopes"))]
"""The keys that loosen judging and that no other rule compares in a bump: the `[global]` table is what a Registry is,
and `[project]` and `[scopes]` are compared as written (RUL-208)."""
REBOUND = f"""

KEY_CLASSES = {{name: tuple(key for key in keys if key not in {MOVED})
               + (tuple({MOVED}) if name == {NOTHING!r} else ())
               for name, keys in KEY_CLASSES.items()}}
"""


def moved_package(root: Path) -> dict[str, str]:
    """The environment of a build whose one list says that every key of `MOVED` gives no verdict."""
    the_list()
    package = package_copy(root)
    source = package / "tessr/config/classes.py"
    write_lf(source, source.read_text("utf-8") + REBOUND)
    return {"PYTHONPATH": str(package)}


def test_the_repair_and_the_bump_both_read_the_one_list(world, tmp_path):
    # refs: AC-draft-9c0c28-1
    """That build takes every one of those changes from a repair, and lets a bump carry them: neither judgement holds a
    list of its own, for one key or for all. `candidates` stays a relocation's, and a debt file with no finding is
    stale, so the bump makes neither change."""
    env = moved_package(tmp_path / "moved")
    rows = [row for row in ROWS if not row.unfinished and any(covers(held, starred(row.change.key)) for held in MOVED)]
    assert len(rows) == 13

    def found(repo) -> list[tuple[str, str]]:
        repo.tessr("system", "engine", "stop")
        errors = world.tessr(repo.path, "check", "--tree", "staged", "--json", env=env).json()["errors"]
        world.tessr(repo.path, "system", "engine", "stop", env=env)
        return [(error["code"], error["location"]) for error in errors]

    repair = repository(world, name="repair", landed=LANDED)
    land(repair, changed(base(), TITLE), "a title that is no string")
    stage(repair, changed(base(), *(row.change for row in rows)), PLANTED)
    assert not {row.finding for row in rows} & set(found(repair)), "a key the repair reads from another list"
    bump = repository(world, RELEASED[-1], name="bump")
    stage(bump, changed(base(), *(row.change for row in rows if row.name not in ("storage.candidates",
                                                                                 "citations.debt"))))
    assert found(bump) == [], "a key the bump compares by another list"
