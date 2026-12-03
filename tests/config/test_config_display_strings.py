"""A display string (UG-15.3, AC-265): `registries.<key>.title`, each of `registries.<key>.names`, `global.title` and a
shape section's `title` hold 1-80 characters, no control character (U+0000-U+001F, U+007F-U+009F), no U+2028 or
U+2029, and neither start nor end with a space separator (category Zs) or U+FEFF. The schema states it once, as
`$defs.displayString`: a pattern whose code points are listed and, beside it, the rule in words; the loader's
ECMA-to-Python translation reads the pattern as the rule says, code point by code point; and `validate --worktree`
refuses each defect of AC-265 with one `E-CONFIG-SCHEMA` at its key, stating the rule in those words, the character it
breaks it with and where, and what to remove."""

from __future__ import annotations

import sys
import unicodedata

import pytest

from support.world import EXAMPLE_REGISTRIES
from tessr.config.config import _anchored, load_schema

CONTROL = {*range(0x00, 0x20), *range(0x7F, 0xA0), 0x2028, 0x2029}
"""The code points a display string never holds: the C0 and C1 controls, DEL, and the line and paragraph separators."""
SPACE_SEPARATORS = {0x0020, 0x00A0, 0x1680, *range(0x2000, 0x200B), 0x202F, 0x205F, 0x3000}
"""Category Zs of Unicode 15.0, the pinned table (UG-15.3)."""
EDGE = SPACE_SEPARATORS | {0xFEFF}
"""The code points a display string neither starts nor ends with."""


RULE = "a display string: 1 to 80 characters, no control character, no space or U+FEFF at either end"
"""What a refusal of a display string expects, in the words the schema's `$defs.displayString` states."""


def display_string_nodes() -> dict[str, dict]:
    """The four schema nodes UG-15.3 makes display strings, by the key they validate."""
    defs = load_schema()["$defs"]
    registry = defs["registries"]["properties"]["registries"]["additionalProperties"]["properties"]
    return {"registries.<key>.title": registry["title"], "registries.<key>.names[]": registry["names"]["items"],
            "global.title": defs["registries"]["properties"]["global"]["properties"]["title"],
            "shape.sections[].title": defs["shapeSection"]["properties"]["title"]}


def display_string() -> dict:
    return load_schema()["$defs"]["displayString"]


def is_display_string(text: str) -> bool:
    """UG-15.3's rule, written from its words rather than from the schema's pattern."""
    return (1 <= len(text) <= 80 and not any(ord(char) in CONTROL for char in text)
            and ord(text[0]) not in EDGE and ord(text[-1]) not in EDGE)


def test_the_listed_space_separators_are_category_zs():
    """The pattern lists Zs by code point; the list is Python's own table's Zs (unchanged from 15.0 to this one)."""
    zs = {code for code in range(sys.maxunicode + 1) if unicodedata.category(chr(code)) == "Zs"}
    assert zs == SPACE_SEPARATORS, (unicodedata.unidata_version, sorted(map(hex, zs ^ SPACE_SEPARATORS)))


def test_the_four_keys_name_the_one_definition_whose_pattern_lists_its_code_points():
    nodes = display_string_nodes()
    assert all(node == {"$ref": "#/$defs/displayString"} for node in nodes.values()), nodes
    node = display_string()
    assert (node["type"], node["minLength"], node["maxLength"], node["description"]) == ("string", 1, 80, RULE), node
    assert "\\s" not in node["pattern"] and "\\S" not in node["pattern"] and "." not in node["pattern"], node
    assert _anchored(node["pattern"]).match("") is not None, "the length is minLength's and maxLength's alone"


@pytest.mark.parametrize("position", ["alone", "first", "middle", "last"])
def test_the_translated_pattern_reads_every_code_point_as_the_rule_does(position):
    """Every code point of the Basic Multilingual Plane, a surrogate excepted, and every listed one, at each place in
    a string: the pattern as the loader translates it accepts exactly what the rule accepts. Length is the schema's
    `minLength` and `maxLength`, so the pattern bounds none and an ECMA reader counting UTF-16 units reads it alike."""
    pattern = display_string()["pattern"]
    compiled = _anchored(pattern)
    disagreed = []
    for code in [*range(0xD800), *range(0xE000, 0x10000), 0x1F600]:
        char = chr(code)
        text = {"alone": char, "first": char + "ab", "middle": "a" + char + "b", "last": "ab" + char}[position]
        if (compiled.match(text) is not None) != is_display_string(text):
            disagreed.append(hex(code))
    assert disagreed == [], f"{len(disagreed)} code points read otherwise than UG-15.3, the first {disagreed[:20]}"


def test_a_final_newline_is_refused_as_ecma_refuses_it():
    """ECMA-262's `$` never matches before a final newline; the translation's `\\Z` keeps that reading."""
    pattern = display_string()["pattern"]
    assert _anchored(pattern).match("Tasks\n") is None


TASKS = """
[registries.tasks]
prefix = "TASK"
title = "Tasks"
names = ["Task list"]
counter_start = 1

[registries.tasks.storage]
kind = "directory"
path = "docs/tasks"
"""
GLOBAL = '\n[global]\ntitle = "Names"\nfiles = ["docs/names.md"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\n'
REG = ".tessera/registries.toml"


def validated(world, tasks: str, global_table: str = GLOBAL):
    """The repository, and `tessr setup validate --worktree --json` on its configuration declaring `tasks` and a Global
    registry."""
    repo = world.repo("repo")
    world.write_config(repo, EXAMPLE_REGISTRIES + tasks + global_table, remote="")
    return repo, world.tessr(repo, "setup", "validate", "--worktree", "--json")


def test_ac265_a_title_in_any_script_validates(world):
    _, result = validated(world, TASKS.replace('title = "Tasks"', 'title = "Tâches à faire"'))
    assert result.code == 0, result.out + result.err


@pytest.mark.parametrize("tasks, global_table, key, found, removal", [
    pytest.param(TASKS.replace('title = "Tasks"', 'title = "Tasks "'), GLOBAL, "registries.tasks.title",
                 "a space at the end",
                 "remove the space at the end of registries.tasks.title", id="title-trailing-space"),
    pytest.param(TASKS.replace('title = "Tasks"', 'title = " Tasks"'), GLOBAL, "registries.tasks.title",
                 "a space at the start",
                 "remove the space at the start of registries.tasks.title", id="title-leading-space"),
    pytest.param(TASKS.replace('title = "Tasks"', 'title = "Tasks\\tlist"'), GLOBAL, "registries.tasks.title",
                 "a tab at character 6",
                 "remove the tab at character 6 from registries.tasks.title", id="title-holding-a-tab"),
    pytest.param(TASKS.replace('title = "Tasks"', 'title = "Tas\\u001bks"'), GLOBAL, "registries.tasks.title",
                 "U+001B at character 4",
                 "remove U+001B at character 4 from registries.tasks.title", id="title-holding-escape"),
    pytest.param(TASKS, GLOBAL.replace('title = "Names"', 'title = "Names "'), "global.title",
                 "a space at the end",
                 "remove the space at the end of global.title", id="global-title-trailing-space"),
    pytest.param(TASKS.replace('names = ["Task list"]', 'names = ["Task list\\u00a0"]'), GLOBAL,
                 "registries.tasks.names[0]", "U+00A0 NO-BREAK SPACE at the end",
                 "remove U+00A0 NO-BREAK SPACE at the end of registries.tasks.names[0]",
                 id="name-ending-in-no-break-space"),
])
def test_ac265_a_title_or_name_that_is_no_display_string_is_refused_at_its_key(world, tasks, global_table, key,
                                                                               found, removal):
    """One `E-CONFIG-SCHEMA` at the key, expecting the rule in the schema's words, never its pattern; `found` the
    character and where; `next:` its removal."""
    repo, result = validated(world, tasks, global_table)
    assert result.code == 1, result.out + result.err
    errors = result.error() if isinstance(result.error(), list) else [result.error()]
    assert [(error["code"], error["location"], error["expected"], error["found"], error["next"])
            for error in errors] == [("E-CONFIG-SCHEMA", f"{REG}#{key}", RULE, found, removal)], \
        errors
    text = world.tessr(repo, "setup", "validate", "--worktree")
    assert text.code == 1 and "\\u" not in text.err and "[^" not in text.err, text.err
