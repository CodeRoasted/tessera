"""AC-346 (ADR-26.2.21): a field name read from bold text drops its trailing white space, U+00A0 and U+202F included,
for `setup detect` and for the shape judge alike, and a declared name is read so too.

Placement: `setup detect` and `check --tree staged` on a local-mode repository, beside the other shape tests.
Determinism: every file and every byte is fixed."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "fields"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
SPACES = {"ascii": " ", "no-break": " ", "narrow no-break": " "}
FILES = {f"docs/notes/NOTE-{number}.md": f"# Note {number}\n\n**En clair{space}:** plain {number}.\n\n"
                                          f"**Domain:** d{number}\n\nBody.\n"
         for number, space in enumerate(SPACES.values(), start=1)}


def shape(name: str) -> str:
    return f'\n[registries.notes.shape]\n\n[[registries.notes.shape.fields]]\nname = "{name}"\n'


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def repo_with(world, declared: str = "") -> Path:
    return local_repo_with(world, FILES, registries=REGISTRIES + declared, adopt=("docs/notes",))


def test_ac346_detect_proposes_each_field_name_without_its_trailing_white_space(world):
    repo = repo_with(world)
    result = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json")
    assert result.code == 0, shown(result)
    proposed = next(item for item in result.json()["registries"] if item["registry"] == "notes")["shape"]["proposed"]
    names = [field["name"] for field in proposed["fields"]]
    assert names == ["En clair", "Domain"], proposed
    assert not [name for name in names if name != name.rstrip()], names


@pytest.mark.parametrize("declared", ["En clair", "En clair "], ids=["trimmed", "trailing-space"])
def test_ac346_the_shape_judge_reads_every_spelling_as_the_declared_field(world, declared):
    repo = repo_with(world)
    write_lf(repo / ".tessera/registries.toml",
             (repo / ".tessera/registries.toml").read_text("utf-8") + shape(declared))
    world.git(repo, "add", "-A")
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [error["code"] for error in checked.json().get("errors", []) if error["code"].startswith("E-SHAPE")] == [], \
        f"each of the 3 spellings is the field {declared.rstrip()!r}: {checked.out}"
    write_lf(repo / "docs/notes/NOTE-1.md", "# Note 1\n\n**En clair2 :** other.\n\n**Domain:** d1\n\nBody.\n")
    world.git(repo, "add", "-A")
    refused = world.tessr(repo, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"].split(":")[0]) for error in refused.json().get("errors", [])]
    assert found == [("E-SHAPE-FIELD", "docs/notes/NOTE-1.md")], refused.out


def test_ac346_a_declared_name_with_a_trailing_space_is_read_trimmed(world):
    from tessr.documents.shapes import shape_of

    table = tomllib.loads(shape("En clair "))["registries"]["notes"]["shape"]
    assert [rule.name for rule in shape_of(table).fields] == ["En clair"]
