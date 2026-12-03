"""AC-441's words fixture, which AC-442, AC-443 and AC-444 name too: a clone with a remote declaring a directory
registry `decisions` and a Global registry `names`, and the scripted LSP reads of a completion at a line's end."""

from __future__ import annotations

from pathlib import Path

from support.world import World, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "words"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[global]
key = "names"
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[citations]
exclude = ["docs/old/**"]
history = ["CHANGELOG.md"]
"""
MEANINGS = {"Ledger": "The record of every number granted. It never forgets one.",
            "Ledger head": "The newest commit of a Ledger.", "Lexicon": "The file that declares the names.",
            "Head": "A tip.", "Delta": "A change.", "ubCode": "Another tool.", "Engine": "The process."}
ALIASES = {"Lexicon": "Word list"}
NOTES = "docs/notes.md"


def names_file(extra: str = "") -> str:
    rows = "".join(f"| {name} | {ALIASES.get(name, '')} | {meaning} |\n" for name, meaning in MEANINGS.items())
    return "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n" + rows + extra


def _built(world: World, name: str) -> Path:
    remote = world.seeded_remote(REGISTRIES, {
        "docs/decisions/DEC-1.md": "# DEC-1 — Use Postgres\n\n## Decision\n\nWe use Postgres.\n",
        "docs/decisions/DEC-2.md": "# DEC-2 — Cache reads\n\nReads are cached.\n",
        "docs/decisions/DEC-3.md": "# DEC-3 — Gone\n\nRemoved.\n",
        "docs/names.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n",
        NOTES: "# Notes\n\nPlain notes.\n", "src/x.py": "x = 1\n", "docs/old/notes.md": "# Old\n",
        "CHANGELOG.md": "# Changelog\n"})
    clone = world.clone(remote, name)
    for argv in (("setup", "converge"), ("adopt", "docs/decisions"),
                 *(("mint", "names", primary, *(("--alias", ALIASES[primary]) if primary in ALIASES else ()))
                   for primary in MEANINGS),
                 ("retire", "--now", "DEC-2", "--force"), ("retire", "--now", "DEC-3", "--force"), ("retire", "--now", "NAME-7", "--force")):
        done = world.tessr(clone, *argv, "--json")
        assert done.code == 0, f"{argv}: {done.out}{done.err}"
    (clone / "docs/decisions/DEC-3.md").unlink()
    write_lf(clone / "docs/names.md", names_file("| Spare part |  | Not bound. |\n"))
    world.commit_all(clone, "the words fixture")
    world.git(clone, "push", "-q", "origin", "main")
    return clone


def words_fixture(world: World, name: str = "words") -> Path:
    """AC-441's words fixture at `world.root / name`, its working tree clean."""
    return _built(world, name)


def labels(answer: dict) -> list[str]:
    return [item["label"] for item in answer["items"]]
