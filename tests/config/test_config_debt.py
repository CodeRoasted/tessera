"""AC-388, its configuration clauses (ADR-7.2, UG-15.3, UGD-15): `citations.record` is refused with no alias, read as
`citations.history` by no command; `citations.debt` holds one file's repository path per entry, an empty, absolute,
`./`, folder or `..` path refused `E-CONFIG-SCHEMA` at its key and a path listed twice `E-CONFIG-SEMANTIC` (S15) at the
second; a path written like a pattern is a path, accepted as written."""

from __future__ import annotations

import pytest

from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "debt"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
FILE = ".tessera/registries.toml"


def errors_of(payload: dict) -> list[tuple[str, str]]:
    """Each refusal of a `setup validate --json` or `check --json` answer: its code and location."""
    errors = payload.get("errors", payload.get("error", []))
    errors = errors if isinstance(errors, list) else [errors]
    return [(error["code"], error["location"]) for error in errors]


def configured(world, name: str, citations: str):
    """A local-mode repository whose default branch declares `notes` alone, its working tree's configuration adding
    `[citations]` as `citations` writes it."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "notes")
    world.write_config(repo, REGISTRIES + "\n[citations]\n" + citations, remote="")
    return repo


def test_ac388_citations_record_is_refused_by_validate_and_by_checks_c1_and_read_as_history_by_neither(world):
    repo = configured(world, "record", 'record = ["CHANGELOG.md"]\n')
    expected = [("E-CONFIG-SCHEMA", f"{FILE}#citations.record")]
    validated = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert (validated.code, errors_of(validated.json())) == (1, expected), \
        f"setup validate --worktree: expected exit 1 and {expected}, found exit {validated.code}:\n{validated.out}"
    checked = world.tessr(repo, "check", "--json")
    assert (checked.code, errors_of(checked.json())) == (1, expected), \
        f"check's C1: expected exit 1 and {expected}, found exit {checked.code}:\n{checked.out}"
    assert "history" not in checked.json(), f"a refused configuration lists no history: {checked.out}"
    human = world.tessr(repo, "setup", "validate", "--worktree")
    assert human.err.startswith(f"tessr: error[E-CONFIG-SCHEMA]: {FILE}#citations.record: "), human.err
    assert "one of exclude, history, debt," in human.err, f"the refusal names the keys it admits: {human.err}"


@pytest.mark.parametrize("path,why", [
    ("", "an empty path"),
    ("/a.md", "an absolute path"),
    ("./a.md", 'a "." or ".." component'),
    ("docs/", "a folder, which debt never lists: it lists each file"),
    ("docs/../a.md", 'a "." or ".." component'),
], ids=["empty", "absolute", "dot-slash", "folder", "dot-dot"])
def test_ac388_a_debt_entry_naming_no_one_file_exactly_is_refused_at_its_key(world, path, why):
    repo = configured(world, "debt-path", f'debt = ["kept.md", "{path}"]\n')
    expected = [("E-CONFIG-SCHEMA", f"{FILE}#citations.debt[1]")]
    for args in (("setup", "validate", "--worktree", "--json"), ("check", "--json")):
        result = world.tessr(repo, *args)
        assert (result.code, errors_of(result.json())) == (1, expected), \
            f"{' '.join(args)} on debt entry {path!r}: expected exit 1 and {expected}, found exit {result.code}:\n" \
            f"{result.out}"
    human = world.tessr(repo, "setup", "validate", "--worktree")
    assert f"not one file's repository path ({why})" in human.err, f"{path!r}: {human.err}"
    assert '  next: write the path like "docs/notes.md", one entry per file' in human.err, human.err


def test_ac388_a_file_listed_twice_in_debt_is_refused_at_the_second_by_s15(world):
    repo = configured(world, "debt-twice", 'debt = ["a.md", "b.md", "a.md"]\n')
    expected = [("E-CONFIG-SEMANTIC", f"{FILE}#citations.debt[2]")]
    for args in (("setup", "validate", "--worktree", "--json"), ("check", "--json")):
        result = world.tessr(repo, *args)
        assert (result.code, errors_of(result.json())) == (1, expected), \
            f"{' '.join(args)}: expected exit 1 and {expected}, found exit {result.code}:\n{result.out}"
    human = world.tessr(repo, "setup", "validate", "--worktree")
    assert human.err.startswith(f"tessr: error[E-CONFIG-SEMANTIC]: {FILE}#citations.debt[2]: "
                                "a file listed twice in citations.debt"), human.err
    assert "already at `citations.debt[0]`" in human.err and "  next: remove `citations.debt[2]`" in human.err, \
        human.err


@pytest.mark.parametrize("citations", [
    'debt = ["docs/*.md", "docs/a b.md", "README.md"]\nhistory = ["CHANGELOG.md", "docs/history/**"]\n',
    'debt = [\n  "docs/*.md",\n  "docs/a b.md",\n  "README.md",\n]\nhistory = ["CHANGELOG.md", "docs/history/**"]\n',
], ids=["one-line", "one-path-per-line"])
def test_ac388_a_path_written_like_a_pattern_is_one_files_path_and_valid_written_either_way(world, citations):
    repo = configured(world, "debt-valid", citations)
    result = world.tessr(repo, "setup", "validate", "--worktree")
    assert (result.code, result.out.strip(), result.err) == (0, "valid (worktree)", ""), \
        f"expected the debt list accepted, found exit {result.code}:\n{result.out}{result.err}"
