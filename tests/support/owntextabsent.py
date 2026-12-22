"""A configuration that declares every cap but `section_max_bytes`, judged by the build under test and by the build
before `section_max_bytes` counted a heading's own text, which recorded its output into
`tests/fixtures/own_text_absent/` before the rule was built.

The fixture: a directory Registry `notes`, a heading-row Registry `tasks` and a table-row Registry `items`, whose shapes
declare `max_lines`, `max_bytes` and `max_sections`, and a section `Context` with a `max_lines` and a `max_bytes` of its
own, where each Registry takes them; and a Temporary Registry `scratch` under `max_entries`. P holds entries within and
over each cap, and B declares the shapes under one value of `enforce`; then entries grown, shrunk and added are staged,
and one more is edited in the working tree alone."""

from __future__ import annotations

from pathlib import Path

from support.capped import block, entry
from support.world import FIXTURES, local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

RECORDED = FIXTURES / "own_text_absent"
"""The build before's output, recorded once from ad02aff3, whose code is main's at 58f55596."""
ENFORCE = ("all", "new")
REQUESTS = {
    "worktree": ("check", "--tree", "worktree", "--json"),
    "staged": ("check", "--tree", "staged", "--json"),
    "default": ("check", "--tree", "default", "--json"),
    "commit": ("check", "--tree", "HEAD", "--json"),
}

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "othercaps"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.items]
prefix = "ITEM"
title = "Items"
counter_start = 1

[registries.items.storage]
kind = "file"
path = "docs/items.md"

[registries.items.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"

[registries.scratch]
prefix = "TMP"
title = "Scratch"
counter_start = 1
lifetime = "temporary"

[registries.scratch.storage]
kind = "directory"
path = "docs/scratch"
"""
CAPS = """
[registries.{key}.shape]
enforce = "{enforce}"
max_lines = 12
max_bytes = 400
max_sections = 2

[[registries.{key}.shape.sections]]
title = "Context"
required = false
max_lines = 6
max_bytes = 200
"""
ROW_CAPS = """
[registries.items.shape]
enforce = "{enforce}"
max_bytes = 40

[registries.scratch.shape]
enforce = "{enforce}"
max_entries = 1
"""


def shapes(enforce: str) -> str:
    return "".join(CAPS.format(key=key, enforce=enforce) for key in ("notes", "tasks")) + ROW_CAPS.format(enforce=enforce)


def note(n: int) -> str:
    return f"docs/notes/NOTE-{n}.md"


def context(size: int, lines: int = 3) -> str:
    """`## Context` of `size` bytes, a subsection of its own among them."""
    below = "\n\n### Below\n\nbelow"
    return block("## Context", size - len(below), lines=lines) + below


TITLES = {n: f"# NOTE-{n} — Note {n}" for n in range(1, 9)}
NOTES = {
    1: entry(TITLES[1], 300, context(150)),
    2: entry(TITLES[2], 600, context(300)),
    3: entry(TITLES[3], 300, lines=14),
    4: "\n\n".join([TITLES[4], *(f"## Part {k}\n\ntext" for k in range(1, 4))]) + "\n",
    5: entry(TITLES[5], 380, block("## Undeclared", 330)),
    6: entry(TITLES[6], 399),
}
"""Within every cap; over `max_bytes`, on the Entry and on `Context`; over `max_lines`; over `max_sections`; one long
undeclared section; and one byte within `max_bytes`."""
TASKS = "# Tasks\n\n" + "\n".join([entry("## JOB-1 — One", 300, "### Context\n\nshort"),
                                  entry("## JOB-2 — Two", 500, block("### Context", 260, lines=9))])
ITEMS = "# Items\n\n| ID | Title |\n|---|---|\n| ITEM-1 | One |\n| ITEM-2 | " + "t" * 60 + " |\n"
SCRATCH = {f"docs/scratch/TMP-{n}.md": f"# TMP-{n} — Scratch {n}\n\nText.\n" for n in (1, 2)}


def othercaps_repo(world, enforce: str) -> Path:
    files = {**{note(n): text for n, text in NOTES.items()}, "docs/tasks.md": TASKS, "docs/items.md": ITEMS, **SCRATCH}
    repo = local_repo_with(world, files, registries=REGISTRIES, name=f"othercaps-{enforce}")
    world.write_config(repo, REGISTRIES + shapes(enforce), remote="")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "B: every cap but section_max_bytes")
    write_lf(repo / note(1), entry(TITLES[1], 420, context(201)))
    write_lf(repo / note(2), entry(TITLES[2], 600, context(301)))
    write_lf(repo / note(3), entry(TITLES[3], 301, lines=15))
    write_lf(repo / note(4), NOTES[4] + "\n## Part 4\n\ntext\n")
    write_lf(repo / note(5), entry(TITLES[5], 390, block("## Undeclared", 340)))
    write_lf(repo / "docs/tasks.md", TASKS.replace("### Context\n\nxx", "### Context\n\nxxx", 1))
    write_lf(repo / "docs/items.md", ITEMS.replace("| One |", "| " + "o" * 40 + " |").replace("tt |", "ttt |"))
    minted = world.tessr(repo, "mint", "notes", "Seven", "--json")
    assert minted.code == 0, minted.out + minted.err
    write_lf(repo / minted.json()["path"], entry("# NOTE-7 — Seven", 401, context(201)))
    world.git(repo, "add", "-A")
    write_lf(repo / note(6), entry(TITLES[6], 402))
    return repo
