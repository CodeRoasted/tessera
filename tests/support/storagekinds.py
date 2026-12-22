"""One Registry under each storage a Registry may declare, a directory, a file of heading rows and a table, holding the
same two entries: NOTE-1 of 600 bytes, over the cap of 400, and NOTE-2 of 300, under it."""

from __future__ import annotations

from support.capped import block, count, entry
from tessr.config.config import SCHEMA_VERSION

HEADER = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "ratchet-storage"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
"""
STORAGES = {
    "directory": 'kind = "directory"\npath = "docs/notes"\nfile_name = "{PREFIX}-{n}-{title}.md"\n',
    "headings": 'kind = "file"\npath = "docs/notes.md"\n\n[registries.notes.rows]\non = "heading"\nlevel = 2\n'
                'syntax = "{id} — {title}"\n',
    "table": 'kind = "file"\npath = "docs/notes.md"\n\n[registries.notes.rows]\non = "table"\ncolumn = "ID"\n'
             'key = "id"\ntitle_column = "Title"\n'}
"""The storages a Registry may declare, by the kind of Entry each holds: a document, a heading's row, a table's row."""
CAP = 400
SHAPE = f"""
[registries.notes.shape]
enforce = "new"
max_bytes = {CAP}
"""
FILE = "docs/notes.md"
ONE = entry("# NOTE-1 — One", 600, block("## Context", 250), block("## Notes", 200))
TWO = entry("# NOTE-2 — Two", 300)


def held(storage: str, extra: int = 0) -> dict[str, str]:
    """The files that hold NOTE-1, `extra` bytes added to it, and NOTE-2 under `storage`."""
    one = ONE.removesuffix("\n") + "z" * extra + "\n"
    assert count(one) == 600 + extra
    if storage == "directory":
        return {"docs/notes/NOTE-1-one.md": one, "docs/notes/NOTE-2-two.md": TWO}
    if storage == "headings":
        rows = ["\n".join("#" + line if line.startswith("#") else line for line in text.split("\n"))
                for text in (one, TWO)]
        return {FILE: "# Notes\n\n" + "\n".join(rows)}
    return {FILE: "# Notes\n\n| ID | Title |\n|---|---|\n"
                  f"| NOTE-1 | {'o' * (600 + extra - 13)} |\n| NOTE-2 | {'t' * 287} |\n"}
