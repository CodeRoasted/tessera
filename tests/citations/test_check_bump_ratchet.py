"""AC-593, the bump's clauses: a build reading schema 15 judges the bump of a default branch at schema 14 (AC-119's
bump, the `schema` line alone changed to 15, staged on a default branch that declares its identity baseline at its tip)
by its own configuration, under the ratchet of AC-592.

- With no cap under `enforce = "new"`, the bump passes, and `tessr check --tree default --json` lists the same findings,
  by code and location, before it lands (judged by the build before, the parent of the commit that sets the schema
  constant to 15, the one build that reads the default branch then) and after it lands (judged by this build).
- Over AC-592's history P and B, then C growing `NOTE-1` from 600 to 650 bytes, the bump is refused `E-SHAPE-BYTES` at
  `NOTE-1`, naming 400, 600 and 650, exit 1; once a commit of schema 14 shrinking `NOTE-1` back to 600 bytes lands, the
  same bump passes.

The numbers are the criterion's, written out. Each commit of the default branch at 14 is made by git alone: this build
reads 15 only. Every size is `support.capped.count`, the contract's."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.before import build_before, package_at
from support.capped import TITLE_COLUMN, block, count, entry, lines_of, names
from support.world import configured, local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

OLD, NEW = 14, 15
CONFIG = ".tessera/registries.toml"
REGISTRIES = """\
schema = {schema}

[project]
name = "ratchet"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
"""
CAPS = """
[registries.notes.shape]
enforce = "new"
max_bytes = 400
section_max_bytes = 200
max_sections = 3
max_lines = 20

[[registries.notes.shape.fields]]
name = "Owner"
"""
"""B's shape, AC-592's: five caps and a required field `Owner` that neither Entry holds."""
NO_CAPS = """
[registries.notes.shape]
enforce = "new"

[[registries.notes.shape.sections]]
title = "Context"

[[registries.notes.shape.fields]]
name = "Owner"
"""
"""A shape under `enforce = "new"` that declares no cap: a required section and a required field, which neither old
Entry holds."""

NOTE_1 = "docs/notes/NOTE-1-one.md"
NOTE_2 = "docs/notes/NOTE-2-two.md"
TITLE = "# NOTE-1 — One"
AT_TITLE = f"{NOTE_1}:1:{TITLE_COLUMN}"
CONTEXT = block("## Context", 300, lines=13)
NOTES = block("## Notes", 250, lines=12)
ONE = entry(TITLE, 600, CONTEXT, NOTES).replace("ppp", "p p", 1)
"""NOTE-1 at P, AC-592's: 600 bytes in 30 lines, `## Context` of 300 bytes and `## Notes` of 250."""
TWO = "# NOTE-2 — Two\n\n## A\na\n## B\nb\n## C\nc\n## D\nd\n"
GROWN = ONE.replace("p p", "p p" + "g" * 50, 1)
"""NOTE-1 at C: 50 bytes more in its preamble's one line, no section and no line count changed."""


def written(schema: int, shape: str) -> str:
    """The configuration at `schema` with `shape`, in Local mode, as `local_repo_with` writes it."""
    return configured(REGISTRIES.format(schema=schema) + shape, "")


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in errors_of(result))


def commit(world, repo: Path, files: dict[str, str], message: str) -> str:
    """`files` written and committed by git alone, even when they change nothing; the commit."""
    for rel, text in files.items():
        write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", message)
    return world.git(repo, "rev-parse", "HEAD").strip()


def at_identity(world, repo: Path, shape: str) -> str:
    """The configuration at 14 with `shape`, its identity baseline declared at the default branch's tip, committed
    alone; the commit."""
    tip = world.git(repo, "rev-parse", "HEAD").strip()
    return commit(world, repo, {CONFIG: written(OLD, shape) + f'\n[identity]\nbaseline = "{tip}"\n'},
                  "the identity baseline at the default branch's tip")


def staged_bump(world, repo: Path):
    """The bump staged: the configuration the default branch's tip holds, its `schema` line alone changed to 15."""
    text = world.git(repo, "show", f"HEAD:{CONFIG}")
    assert text.count(f"schema = {OLD}\n") == 1, text
    write_lf(repo / CONFIG, text.replace(f"schema = {OLD}\n", f"schema = {NEW}\n", 1))
    world.git(repo, "add", CONFIG)
    assert world.git(repo, "diff", "--cached", "--name-only").split() == [CONFIG]
    return world.tessr(repo, "check", "--tree", "staged", "--json")


def history(world, name: str, shape: str, files: dict[str, str]) -> Path:
    """P, the notes at schema 14, then B declaring `shape`, each made by git alone. The repository is first converged
    at the schema this build reads, then moved to 14 by P."""
    repo = local_repo_with(world, files, REGISTRIES.format(schema=SCHEMA_VERSION), name=name)
    commit(world, repo, {CONFIG: written(OLD, "")}, f"P: the notes, at schema {OLD}")
    commit(world, repo, {CONFIG: written(OLD, shape)}, "B: the notes shape, on new entries")
    return repo


# -- The bump with no cap under "new" ---------------------------------------------------------------------------------

@pytest.mark.reads_repository
def test_ac593_with_no_cap_under_new_the_bump_passes_and_the_default_tree_lists_the_same_findings(world, tmp_path):
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    repo = history(world, "uncapped", NO_CAPS, {NOTE_1: "# NOTE-1 — One\n\nOld.\n", NOTE_2: TWO})
    at_identity(world, repo, NO_CAPS)
    judged = world.tessr(repo, "check", "--tree", "default", "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert judged.code in (0, 1) and "errors" in judged.json(), f"the build before judges schema 14: {judged.out}"
    old = located(judged)

    bumped = staged_bump(world, repo)
    assert (bumped.code, errors_of(bumped)) == (0, []), f"the bump with no cap under new passes: {bumped.out}"
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert located(landed) == old, f"before the bump {old}, after it {landed.out}"


# -- The bump over an old Entry that grew -----------------------------------------------------------------------------

def grown_history(world, name: str) -> Path:
    """AC-592's P and B at schema 14, then C growing NOTE-1 from 600 to 650 bytes, then the identity baseline at C."""
    assert (count(ONE), len(lines_of(ONE)), count(GROWN), len(lines_of(GROWN))) == (600, 30, 650, 30)
    repo = history(world, name, CAPS, {NOTE_1: ONE, NOTE_2: TWO})
    commit(world, repo, {NOTE_1: GROWN}, "C: NOTE-1 grown from 600 to 650 bytes")
    at_identity(world, repo, CAPS)
    return repo


def test_ac593_the_bump_over_an_old_entry_that_grew_is_refused_at_its_title_naming_400_600_and_650(world):
    repo = grown_history(world, "grown")
    refused = staged_bump(world, repo)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_TITLE)]), refused.out
    error = errors_of(refused)[0]
    assert names(error, "max_bytes", 400, 600, 650), error


def test_ac593_once_a_commit_of_schema_14_shrinks_the_entry_back_to_600_bytes_the_same_bump_passes(world):
    repo = grown_history(world, "shrunk")
    commit(world, repo, {NOTE_1: ONE}, "NOTE-1 shrunk back to 600 bytes, at schema 14")
    at_identity(world, repo, CAPS)
    passed = staged_bump(world, repo)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out
