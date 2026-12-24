"""A history that is cut by `shallow` or by `info/grafts`, and what `tessr` answers of it (ADR-29.2.5): a repository whose
reading fills every kind of record made from texts, its Horizon declared, and what an engine answers of it, over the
index that is there or an empty one."""

from __future__ import annotations

from pathlib import Path

from support.hiding import BAD
from support.identity import PLAN, RETITLED, SPEC_DOC, write
from support.names import GLOBAL_REGISTRIES, NAMES_HEADER
from support.view import ok
from support.world import FORMS_REGISTRIES, World, local_repo_with, removed

REGISTRIES = FORMS_REGISTRIES + GLOBAL_REGISTRIES + """
[registries.note]
prefix = "NOTE"
title = "Notes"
names = ["Notes"]
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "docs/note"

[registries.item]
prefix = "ITEM"
title = "Items"
counter_start = 1

[registries.item.storage]
kind = "file"
path = "docs/items.md"

[registries.item.rows]
on = "heading"
level = 2
"""
CAP = '\n[registries.note.shape]\nenforce = "new"\nmax_bytes = 40\n'
ITEMS = "# Items\n\n## ITEM-1 — One\n\nBody.\n\n### 1. First\n\nText.\n\n## ITEM-2 — Two\n\nBody.\n"
LINKS = "# Links\n\nSee [one](spec/SPEC-1.md#4-decision), [two](items.md#1-first), SPEC-1.4.1 and ITEM-1.1-first.\n"
LONG = "# NOTE-2\n\n" + "".join(f"w{number} said\n" for number in range(40000))
"""An Entry longer than the hint tokenises on a prompt's path, so its background build records every document's words."""
ENTRIES = 5
CONFIGURATION = ".tessera/registries.toml"
CUTS = ("shallow", "info/grafts")


def varied(world: World) -> tuple[Path, str]:
    """A repository whose reading fills every kind made from texts, its Horizon declared; and the Horizon's commit, whose
    parents a cut can take away with every read of Tessera still whole. A name was declared behind it and its row
    deleted. NOTE-1 has grown past its cap since the commit that declared it, so its sizes there are read (ADR-21.2)."""
    repo = local_repo_with(world, {
        "docs/spec/SPEC-1.md": SPEC_DOC, "docs/names.md": NAMES_HEADER, "docs/items.md": ITEMS, "docs/links.md": LINKS,
        "docs/note/NOTE-1.md": "# NOTE-1\n\n" + "word " * 30 + "\n", "docs/note/NOTE-2.md": LONG,
        "docs/loose/RFC-1-one.md": "# RFC-1 One\n\nBody.\n", "docs/loose/RFC-2-two.md": "# RFC-2 Two\n\nSee RFC-1.\n"},
        REGISTRIES, name="varied")
    ok(world.tessr(repo, "mint", "global", "Ledger"), "mint")
    world.commit_all(repo, "a name")
    write(repo, {"docs/names.md": NAMES_HEADER, "docs/plan.md": PLAN,
                 CONFIGURATION: (repo / CONFIGURATION).read_text("utf-8") + CAP})
    start = world.commit_all(repo, "the name gone, a cap")
    write(repo, {"docs/items.md": ITEMS + "\nMore, by SPEC-1.4.2.\n", "docs/bad.md": BAD, "docs/spec/SPEC-1.md": RETITLED,
                 "docs/note/NOTE-1.md": "# NOTE-1\n\n" + "word " * 60 + "\n",
                 CONFIGURATION: (repo / CONFIGURATION).read_text("utf-8") + f'\n[horizon]\nstart = "{start}"\n'})
    world.commit_all(repo, "the horizon")
    return repo, start


def judged(world: World, repo: Path) -> dict[tuple[str, ...], tuple[int, str]]:
    found = {}
    for command in (("check", "--tree", "default", "--json"), ("check", "--tree", "worktree", "--json"),
                    ("find", "spec", "body", "--json"), ("brief", "SPEC-1", "--json"), ("status", "global", "--json")):
        result = world.tessr(repo, *command)
        found[command] = (result.code, result.out)
    return found


def cold(world: World, repo: Path) -> dict[tuple[str, ...], tuple[int, str]]:
    """What an engine with an empty index answers, the index that was there put back."""
    world.tessr(repo, "system", "engine", "stop")
    index, aside = repo / ".git/tessera/index", world.root / "index-aside"
    if index.exists():
        index.rename(aside)
    found = judged(world, repo)
    world.tessr(repo, "system", "engine", "stop")
    removed(index)
    if aside.exists():
        aside.rename(index)
    return found
