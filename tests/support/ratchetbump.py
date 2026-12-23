"""The schema bump over old entries (AC-593): a default branch at schema 14 whose history is AC-592's P and B, each commit
of it made by git alone, since this build reads 15 only, and the bump staged on it."""

from __future__ import annotations

from pathlib import Path

from support.capped import block, entry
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
max_sections = 3
max_lines = 20

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_bytes = 200

[[registries.notes.shape.sections]]
title = "Notes"
required = false
max_bytes = 200

[[registries.notes.shape.fields]]
name = "Owner"
"""
"""B's shape, AC-592's: its caps, on the Entry and on two declared sections, and a required field `Owner` that neither Entry holds."""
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
CONTEXT = block("## Context", 300, lines=13)
NOTES = block("## Notes", 250, lines=12)
ONE = entry(TITLE, 600, CONTEXT, NOTES).replace("ppp", "p p", 1)
"""NOTE-1 at P, AC-592's: 600 bytes in 30 lines, `## Context` of 300 bytes and `## Notes` of 250."""
TWO = "# NOTE-2 — Two\n\n## A\na\n## B\nb\n## C\nc\n## D\nd\n"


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
