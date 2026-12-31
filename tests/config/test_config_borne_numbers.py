"""The number that a document bears is the one its Registry's declaration reads in its name (ADR-4.2, *The number a
document bears*): the reading, on every short name, and on the names that short ones cannot show. The tests of the drafted
criterion on that reading."""

from __future__ import annotations

import ast
import re
from itertools import product
from types import SimpleNamespace

import pytest

from support.deciding import bears
from support.world import SRC
from tessr.config.config import REGISTRIES_FILE, FormatContext, state_from, validate_documents

NUMBERED = 'candidates = "numbered"'


def validated(prefix: str, *storages: str):
    """The configuration of one directory Registry per storage table, and the rule of each refusal."""
    text = 'schema = 15\n[project]\nname = "acme"\n[allocator]\nremote = "origin"\n' + "".join(
        f'[registries.r{at}]\nprefix = "{prefix}{"X" * at}"\ntitle = "Records"\ncounter_start = 1\n'
        f'[registries.r{at}.storage]\nkind = "directory"\n{storage}\n' for at, storage in enumerate(storages))
    documents, defects = validate_documents({REGISTRIES_FILE: text.encode()}, FormatContext(SimpleNamespace(), ("origin",)))
    return documents, [(defect.code, defect.location.rpartition("#")[2]) for defect in defects]


def registry(prefix: str, *lines: str):
    documents, defects = validated(prefix, "\n".join(('path = "docs/adr"', *lines)))
    assert defects == [], defects
    return state_from(documents, None, None, "main").registries["r0"]


def reference(stem: str) -> int | None:
    """What a name bears under the prefix `A`: the first run of digits that follows the prefix, itself at the start of a
    word and at most one separator before the digits; else the first run. A run that reads 0 is no number."""
    runs = [(run.start(), int(run[0])) for run in re.finditer("[01]+", stem)]
    for start, number in runs:
        before = stem[:start - 1] if stem[:start] and stem[start - 1] in "-_. " else stem[:start]
        if before[-1:] in ("A", "a") and not before[-2:-1].isalnum():
            return number or None
    return runs[0][1] or None if runs else None


def test_every_short_name_bears_the_number_it_holds():
    # refs: AC-draft-38e81b-1
    read = registry("A", NUMBERED)
    stems = ["".join(stem) for size in range(1, 7) for stem in product("Ad01-_. ", repeat=size)]
    wrong = [(stem, found, reference(stem)) for stem in stems if (found := bears(read, f"{stem}.md")) != reference(stem)]
    assert (len(stems), wrong[:9]) == (299_592, [])


@pytest.mark.parametrize(("name", "by_template", "by_number"), [
    ("QQR-7.md", 7, 7), ("qqr002-x.md", None, 2), ("QQR002.md", None, 2), ("Qqr 2.md", None, 2), ("0002_x.md", None, 2),
    ("x-2.md", None, 2), ("0002/README.md", None, 2), ("qqr-2-x/index.md", None, 2), ("archive/0002-x.md", None, 2),
    ("2024-01-12-qqr-7.md", None, 7), ("v3-qqr-7.md", None, 7), ("0229a.md", None, 229), ("d9-b-report.md", None, 9),
    ("20250131-x.md", None, 20250131), ("xqqr3-7.md", None, 3), ("2-qqr-7.md", None, 7),
    ("0-2.md", None, None), ("QQR-0-2.md", None, None), ("0000-template.md", None, None), ("2026-08-18-v1.md", None, None),
    ("notes-2026-08.md", None, None), ("notes.md", None, None), ("QQR-draft-3f9a1c-1.md", None, None),
    ("README.md", None, None)])
def test_a_name_bears_what_the_declaration_reads(name, by_template, by_number):
    # refs: AC-draft-38e81b-1
    read = [registry("QQR", 'file_name = "{PREFIX}-{n}.md"', *lines) for lines in ((), (NUMBERED,))]
    assert [bears(each, name) for each in read] == [by_template, by_number]
    assert read[1].is_candidate(f"docs/adr/{name}") == (by_number is not None)


@pytest.mark.parametrize("storages", [['path = "."\n' + NUMBERED], ['path = "docs"\n' + NUMBERED, 'path = "docs/adr"']],
                         ids=["at the root", "around another Registry"])
def test_it_is_refused_where_every_file_would_be_a_candidate(storages):
    # refs: AC-draft-38e81b-1
    refused = validated("ADR", *storages)[1]
    assert {code for code, _ in refused} == {"E-CONFIG-SEMANTIC"}, refused
    assert refused == validated("ADR", *(storage.replace("numbered", "all") for storage in storages))[1]


def test_no_command_reads_a_number_another_way():
    # refs: AC-draft-38e81b-1
    """A call of the declared template's `parse` outside the module of `Registry` is a second reader."""
    calls = [f"{path.name}:{node.lineno}" for path in sorted((SRC / "tessr").rglob("*.py")) if path.name != "config.py"
             for node in ast.walk(ast.parse(path.read_text("utf-8"))) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Attribute) and node.func.attr == "parse"
             and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "template"]
    assert calls == []
