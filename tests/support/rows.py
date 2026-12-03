"""File registries' configuration, a repository of them, and the glossary fixture: the rows, check and reset tests
share them."""

from __future__ import annotations

from pathlib import Path

from support.world import FIXTURES, local_repo_with


FILE_REGISTRIES = """\
schema = 14

[project]
name = "files"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "heading"
level = 2

[registries.roadmap]
prefix = "RM"
title = "Roadmap"
counter_start = 1

[registries.roadmap.storage]
kind = "file"
path = "docs/roadmap.md"

[registries.roadmap.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Title"

[registries.lexicon]
prefix = "LEX"
title = "Lexicon"
counter_start = 1

[registries.lexicon.storage]
kind = "file"
path = "docs/lexicon.md"

[registries.lexicon.rows]
on = "table"
column = "Term"
key = "text"
"""


def file_repo(world, files: dict[str, str] | None = None, registries: str = FILE_REGISTRIES,
              name: str = "repo") -> Path:
    """The ledgers created on an empty repository, then `files` committed: adoption is explicit."""
    repo = local_repo_with(world, {}, registries=registries, name=name)
    if files:
        for rel, text in files.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_bytes(text.encode("utf-8"))
        world.commit_all(repo, "documents")
    return repo


GLOSSARY = FIXTURES / "glossary"
