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


def nocaps_repo(world, name: str = "nocaps", retitled: bool = True) -> Path:
    """P (40 notes, three tasks, three items, `README.md` citing NOTE-1), B (`notes`' shape under `enforce = "new"`),
    then NOTE-3, JOB-2 and ITEM-2 edited and staged, NOTE-41 added and staged without `Owner`. ITEM-2 is edited in its
    title, or, with `retitled` false, the prose below its table is."""
    files = {f"docs/notes/NOTE-{n}.md": note(n) for n in range(1, 41)}
    files.update({"docs/tasks.md": TASKS, "docs/items.md": ITEMS, "README.md": "# Readme\n\nSee NOTE-1 and JOB-1.\n"})
    repo = local_repo_with(world, files, registries=REGISTRIES, name=name)
    world.write_config(repo, REGISTRIES + NOTES_SHAPE, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    write_lf(repo / "docs/notes/NOTE-3.md", note(3) + "\nEdited after B.\n")
    write_lf(repo / "docs/tasks.md", TASKS.replace("Do 2.", "Do 2, edited."))
    write_lf(repo / "docs/items.md", ITEMS.replace("| Item 2 |", "| Item 2, edited |") if retitled else
             ITEMS + "\nEdited after B.\n")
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


RETITLED = re.compile(r',"retitled":(\[\{[^\]]*\}\])')


def without_titles(text: str, items: list[dict]) -> str:
    """The `--json` of a `check` without its key `retitled`, a notice that builds before ADR-5.2's did not have: it holds
    exactly `items`, and with none the key is absent. Every other byte is left as printed."""
    held = [json.loads(found) for found in RETITLED.findall(text)]
    assert held == ([items] if items else []) and text.count('"retitled"') == len(held), (held, items)
    return RETITLED.sub("", text)


def item_retitled(number: int, was: str, title: str) -> dict:
    return {"id": f"ITEM-{number}", "path": f"docs/items.md#ITEM-{number}", "was": was, "title": title, "on": "main"}


NOTICED = [item_retitled(2, "Item 2", "Item 2, edited")]
"""What `nocaps_repo` changes in a title."""


def answers(path: Path, root: Path, told: list[dict]) -> str:
    """The census's answers file, canonical, without the title notice: `told`, which each `check` of the staged tree and
    of the working tree holds."""
    found = json.loads(path.read_text(encoding="utf-8"))
    for request, answer in found.items():
        if request.startswith("check-"):
            assert answer.pop("retitled", []) == told, request
    return canonical(json.dumps(found, sort_keys=True, indent=1), root)
