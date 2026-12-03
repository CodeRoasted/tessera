"""The identity fixture (a spec, a decision, a plan citing their sections): the identity, check and Action tests
share it."""

from __future__ import annotations

from pathlib import Path

from support.world import FORMS_REGISTRIES, local_repo_with, padded_storage, write_lf


SPEC_DOC = """# Spec 1 — Adoption

Intro.

## 4 Forms

### 4.1 Registry form

The registry form names documents.
It has two lines.

### 4.2 Document form

The document form addresses positions.

- D4. Ledger is per registry.
- D5. Second slot.

## 5 Later

### 5.1 Another

Another body.

### 5.2 Spare

Spare body.
"""


DEC_DOC = """# DEC-3

## Context

Some context.

## Decision

We decide this.
It matters.

## Record {#d4}

Anchored body.
"""


PLAN = "# Plan\n\nSee SPEC-1.4.1 for naming.\nThe slot SPEC-1.4.2.D4 holds.\nAlso DEC-3.decision and DEC-3.d4.\n"


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def commit(world, repo: Path, files: dict[str, str], message: str) -> str:
    write(repo, files)
    return world.commit_all(repo, message)


def dec_path(width: int = 0) -> str:
    """The file of DEC-3 where `dec` names its files `{PREFIX}-{n:0W}.md`, W = `width`, 0 for `{PREFIX}-{n}.md`."""
    return f"docs/dec/DEC-{3:0{width}}.md" if width else "docs/dec/DEC-3.md"


def fixture(world, name: str = "repo", width: int = 0) -> Path:
    """SPEC-1 and DEC-3 adopted at the root commit; docs/plan.md citing four sections, committed after. With `width`,
    `dec` pads its file names to that many digits (`padded_storage`), so a token padded to it is `E-CITE-PADDED`."""
    registries = padded_storage(FORMS_REGISTRIES, "docs/dec", width) if width else FORMS_REGISTRIES
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, dec_path(width): DEC_DOC}, registries, name=name)
    commit(world, repo, {"docs/plan.md": PLAN}, "plan cites four sections")
    return repo


RETITLED = SPEC_DOC.replace("### 4.1 Registry form\n\nThe registry form names documents.\nIt has two lines.",
                            "### 4.1 Naming\n\nNames are chosen.\nBy a template.")
