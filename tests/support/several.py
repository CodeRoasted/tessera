"""The fixture of a write of several ledgers (ADR-2.2, *One push for several ledgers*): a bare remote declaring three
directory registries, `adr`, `notes` and `tasks`, prefixes `DEC`, `NOTE` and `TK`, ones this repository does not
declare, and the git commands of a clone's engine and client traced (`GIT_TRACE2_EVENT`) and read back by name."""

from __future__ import annotations

import json
from pathlib import Path

SEVERAL = """\
schema = 15

[project]
name = "several"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.tasks]
prefix = "TK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "directory"
path = "docs/tasks"
"""
KEEP = {f"docs/{key}/.keep": "" for key in ("adr", "notes", "tasks")}
PREFIXES = {"adr": "DEC", "notes": "NOTE", "tasks": "TK"}

REACHING = {"fetch", "push", "ls-remote", "fetch-pack", "send-pack", "upload-pack", "receive-pack", "remote-ext",
            "remote-fd", "remote-http", "remote-https", "remote-ftp", "remote-ftps"}
"""The git commands that reach a remote, a command's own or a child git starts for it."""


def alloc(key: str) -> str:
    return f"refs/tessera/alloc/{key}"


def gave(world, store: Path, *keys: str) -> None:
    """The Ledger of each of `keys` in `store` was reset once, so it gave a number (AC-129), though it holds no row: a write
    that gives its next number is no first one, which lands with every other of its push or not at all (AC-132)."""
    for key in keys:
        world.git(store, "update-ref", f"refs/tessera/reset/{key}/1", alloc(key))


def git_commands(trace: Path, children: bool = True) -> list[list[str]]:
    """The argv of every git process `trace` records (`GIT_TRACE2_EVENT`), its options before the subcommand dropped,
    in order; with `children` false, only the processes the traced program started itself, never git's own children."""
    found = []
    for line in (trace.read_text("utf-8").splitlines() if trace.exists() else []):
        event = json.loads(line)
        if event.get("event") != "start" or (not children and "/" in event.get("sid", "")):
            continue
        argv = event["argv"][1:]
        while argv and argv[0].startswith("-"):
            if argv.pop(0) in ("-C", "-c"):
                argv.pop(0)
        found.append(argv)
    return found


def network(trace: Path) -> list[str]:
    """The fetches and pushes the traced program started itself, by name, in order."""
    return [argv[0] for argv in git_commands(trace, children=False) if argv and argv[0] in ("fetch", "push")]
