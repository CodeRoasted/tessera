"""The drafts fixture's configuration (ADR-2.2): a directory Registry `adr`, a File registry `tasks` of heading rows
and a File registry `notes` of table rows keyed by text. Their prefixes, `DEC`, `CHORE` and `NOTE`, are ones this
repository does not declare, so no line of a test is a Citation of its own registries. The drafts, provisional-mint
and use-case tests share it."""

from __future__ import annotations

DRAFTS_REGISTRIES = """\
schema = 14

[project]
name = "drafts"

[citations]
history = ["CHANGELOG.md"]

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "

[registries.tasks]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "table"
column = "Term"
key = "text"
"""

TASKS = "# Chores\n\nKept preamble.\n"
NOTES = "# Notes\n\n| Term | Meaning |\n|---|---|\n"
TITLED = DRAFTS_REGISTRIES.replace('path = "docs/adr"\n', 'path = "docs/adr"\nfile_name = "{n:03}-{title}.md"\n')
"""The same, `adr` named by a template holding the title: for what only a title in the file name can provoke."""
FILES = {"docs/tasks.md": TASKS, "docs/notes.md": NOTES}
MOVES = ".tessera/moves"
ADR, TASKS_REF, NOTES_REF = "refs/tessera/alloc/adr", "refs/tessera/alloc/tasks", "refs/tessera/alloc/notes"


def after_fetch(output: str) -> list[str]:
    """The lines of `tessr sync` or `tessr sync --plan` after the fetch it runs first (ADR-26.2.7): in remote mode its
    output opens with `tessr system fetch`'s lines (`--plan`'s read of the remote, `read from <remote> (not fetched)`), the default branch's, one per Registry and the configuration line
    it then reads, asserted, and left out here; in local mode it fetches nothing and prints none."""
    lines = output.splitlines()
    if not lines or not lines[0].startswith(("fetched from ", "read from ")):
        return lines
    end = next((index for index, line in enumerate(lines) if line.startswith("configuration: ")), None)
    assert end is not None and all(line.startswith("  ") for line in lines[1:end]), \
        f"the fetch's lines, then the configuration line:\n{output}"
    return lines[end + 1:]
