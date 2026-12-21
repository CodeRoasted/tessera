"""AC-595's fixture, and the reading of two builds' output side by side: a configuration that declares no byte cap and
no line cap, judged by the build under test and by the build before the byte caps, which recorded its output into
`tests/fixtures/caps_absent/` before the caps were built.

The fixture: a directory Registry `notes` of 40 entries whose shape declares a section and a required field under
`enforce = "new"` over a baseline, P then B; a heading-row Registry `tasks` whose shape declares a required field
under `enforce = "all"`; a table-row Registry `items`; then one Entry of each edited and staged. Its configuration's
`schema` is the build's own, so each build reads the fixture it can read; nothing else differs."""

from __future__ import annotations

import json
import re
from pathlib import Path

from support.world import FIXTURES, local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

RECORDED = FIXTURES / "caps_absent"
"""The build before's output, recorded once from main at 183b865, the parent of the first commit that adds
`max_bytes` to the configuration's schema file."""

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "nocaps"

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

[registries.tasks.shape]
enforce = "all"

[[registries.tasks.shape.fields]]
name = "Owner"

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
"""

NOTES_SHAPE = """
[registries.notes.shape]
enforce = "new"

[[registries.notes.shape.sections]]
title = "Context"

[[registries.notes.shape.fields]]
name = "Owner"
"""


def note(n: int) -> str:
    """NOTE-n: the even ones hold `Owner` and `## Context`, the odd ones neither, so B grandfathers half of them."""
    if n % 2:
        return f"# NOTE-{n} — Note {n}\n\nBody {n}, citing NOTE-{n % 40 + 1}.\n"
    return f"# NOTE-{n} — Note {n}\n\n**Owner:** Ana\n\nLead {n}.\n\n## Context\n\nWhy {n}.\n"


TASKS = ("# Tasks\n\n" + "".join(f"## JOB-{n} — Task {n}\n\n**Owner:** Ben\n\nDo {n}.\n\n" for n in (1, 2))
         + "## JOB-3 — Task 3\n\nNo owner, so the shape refuses it.\n")
ITEMS = "# Items\n\n| ID | Title |\n|---|---|\n" + "".join(f"| ITEM-{n} | Item {n} |\n" for n in (1, 2, 3))


def nocaps_repo(world, name: str = "nocaps") -> Path:
    """P (40 notes, three tasks, three items, `README.md` citing NOTE-1), B (`notes`' shape under `enforce = "new"`),
    then NOTE-3, JOB-2 and ITEM-2 edited and staged, NOTE-41 added and staged without `Owner`."""
    files = {f"docs/notes/NOTE-{n}.md": note(n) for n in range(1, 41)}
    files.update({"docs/tasks.md": TASKS, "docs/items.md": ITEMS, "README.md": "# Readme\n\nSee NOTE-1 and JOB-1.\n"})
    repo = local_repo_with(world, files, registries=REGISTRIES, name=name)
    world.write_config(repo, REGISTRIES + NOTES_SHAPE, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    write_lf(repo / "docs/notes/NOTE-3.md", note(3) + "\nEdited after B.\n")
    write_lf(repo / "docs/tasks.md", TASKS.replace("Do 2.", "Do 2, edited."))
    write_lf(repo / "docs/items.md", ITEMS.replace("| Item 2 |", "| Item 2, edited |"))
    minted = world.tessr(repo, "mint", "notes", "New one", "--json")
    assert minted.code == 0, minted.out + minted.err
    write_lf(repo / minted.json()["path"], "# NOTE-41 — New one\n\nNo owner.\n")
    world.git(repo, "add", "-A")
    return repo


HEX = re.compile(r"(?<![0-9a-zA-Z])(?:[0-9a-f]{40}|[0-9a-f]{12})(?![0-9a-zA-Z])")
STAMP = re.compile(r'"engine_version": ?"[^"]*",?')


def canonical(text: str, root: Path) -> str:
    """`text` with the build's stamp aside (`engine_version`), the world's root path written `<root>`, and each commit
    or digest written by the order it first appears, `<1>`, `<2>`, …: each build's fixture commits its own
    configuration, whose `schema` line differs, so their ids differ and nothing else may."""
    text = STAMP.sub("", text).replace(str(root), "<root>")
    seen: dict[str, str] = {}
    return HEX.sub(lambda match: seen.setdefault(match.group(0), f"<{len(seen) + 1}>"), text)


def recorded(name: str) -> str:
    return (RECORDED / name).read_text(encoding="utf-8")


def answers(path: Path, root: Path) -> str:
    """The census's answers file, canonical."""
    return canonical(json.dumps(json.loads(path.read_text(encoding="utf-8")), sort_keys=True, indent=1), root)
