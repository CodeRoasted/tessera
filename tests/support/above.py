"""A folder above its Tessera clones (ADR-37): the clones the tests of the doors at such a folder build, and how an answer
read there is compared with the same read inside the clone (AC-553)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from support.mcp import declare_mcp
from support.world import COMMAND_SECONDS, World, local_repo_with, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "{name}"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"
"""
GLOBAL = """
[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
"""
DOC_1 = "# DOC-1 — One\n\nThe Ledger holds it.\n\n## 1. Part\n\nText.\n"
DOC_2 = "# DOC-2 — Two\n\nSee DOC-1 and DOC-9.\n"
LEXICON = "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | A record. |\n"


def bare_clone(world: World, path: Path, name: str) -> Path:
    """A Tessera clone no command has read: a git repository whose one commit holds its configuration, project `name`,
    and `DOC-1`. A door that reads it would start its engine, and write its runtime under `.git/tessera`."""
    path.mkdir(parents=True)
    world.git(path, "init", "-q", "-b", "main")
    world.write_config(path, REGISTRIES.format(name=name), remote="")
    (path / "docs/doc").mkdir(parents=True)
    write_lf(path / "docs/doc/DOC-1.md", DOC_1)
    world.commit_all(path, "configuration")
    return path


def unread(*clones: Path) -> list[str]:
    """The clones of `clones` whose engine ran: those holding the runtime an engine writes."""
    return [str(clone) for clone in clones if (clone / ".git/tessera").exists()]


def widget(world: World, rel: str) -> Path:
    """AC-553's `widget` at `world.root / rel`: a repository in local mode, project `widget`, whose Registry `doc` holds
    `DOC-1` and `DOC-2` (which cites `DOC-1` and `DOC-9`, never allocated), whose Global registry `LEX` over
    `docs/lexicon.md` declares `Ledger` (`LEX-1`), bound, and whose Default branch admits `claude-code` to the MCP
    door."""
    repo = local_repo_with(world, {"docs/doc/DOC-1.md": DOC_1, "docs/doc/DOC-2.md": DOC_2, "docs/lexicon.md": LEXICON},
                           registries=REGISTRIES.format(name="widget") + GLOBAL, name=rel, adopt=("docs/doc",))
    declare_mcp(world, repo)
    bound = world.tessr(repo, "brief", "Ledger", "--json")
    assert bound.code == 0 and bound.json()["resolved"]["address"] == "LEX-1", bound
    return repo


def clone_paths(clone: Path) -> list[str]:
    """Every file git tracks in `clone` and every folder holding one, each its path from the clone's root, longest
    first: what an answer names when it names a file or folder of the clone."""
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=clone, capture_output=True, check=True,
                            timeout=COMMAND_SECONDS).stdout
    files = [path.decode("utf-8") for path in listed.split(b"\0") if path]
    folders = {str(Path(path).parent).replace("\\", "/") for path in files} - {"."}
    expanded = set(folders)
    for folder in folders:
        parts = folder.split("/")
        expanded.update("/".join(parts[:end]) for end in range(1, len(parts)))
    return sorted(set(files) | expanded, key=len, reverse=True)


def names_a_path(text: str, paths: list[str]) -> str | None:
    """The path of `paths` that `text` names at its start, whole or followed by `:`, `#` or `/`; None for none."""
    for path in paths:
        if text == path or (text.startswith(path) and text[len(path)] in ":#/"):
            return path
    return None


def strings(value: Any, at: str = "") -> list[tuple[str, str]]:
    """Every string of a JSON value, keys aside, with its dotted place in it."""
    if isinstance(value, str):
        return [(at, value)]
    if isinstance(value, dict):
        return [found for key, item in value.items() for found in strings(item, f"{at}.{key}" if at else key)]
    if isinstance(value, list):
        return [found for index, item in enumerate(value) for found in strings(item, f"{at}[{index}]")]
    return []


def unprefixed(value: Any, clone: str) -> Any:
    """`value`, an answer read at the folder, with its `clone` field removed and `<clone>/` removed from the start of
    every string."""
    head = clone + "/"
    if isinstance(value, str):
        return value[len(head):] if value.startswith(head) else value
    if isinstance(value, dict):
        return {key: unprefixed(item, clone) for key, item in value.items() if key != "clone"}
    if isinstance(value, list):
        return [unprefixed(item, clone) for item in value]
    return value


def same_from_folder(above: Any, inside: Any, clone: str, paths: list[str], what: str) -> None:
    """AC-553's equality: `above`, the answer read at the folder, names the clone, writes every path of the clone from
    the folder, and once `unprefixed` equals `inside`, the same read inside the clone. A miss names each place."""
    assert isinstance(above, dict) and above.get("clone") == clone, f"{what}: no \"clone\": {clone!r} in {above}"
    missed = [f"{place} = {text!r}" for place, text in strings({k: v for k, v in above.items() if k != "clone"})
              if names_a_path(text, paths) is not None]
    assert not missed, f"{what}: paths of the clone not written from the folder:\n  " + "\n  ".join(missed)
    assert unprefixed(above, clone) == inside, (f"{what}: the answer at the folder, unprefixed, differs from the "
                                                f"clone's\nabove: {above}\ninside: {inside}")
