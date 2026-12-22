"""AC-592 across a change of storage kind: under `enforce = "new"`, `max_bytes` judges an old Entry against the larger of
the cap and what it measured in B's tree (ADR-21.2), read from the storage B's configuration declares, whatever the
storage the judged tree declares. The history is AC-592's: P, where NOTE-1 is over the cap and NOTE-2 under it, then B,
the shape with `max_bytes = 400` on new entries. The commit judged moves the Registry to another storage kind.

A move between a file of heading rows and a directory changes the level of every heading, so it changes the bytes of an
Entry no one edited. What such a move alone may do to an Entry at its bound is not asserted here: the growth below
is far larger than that change, and no assertion names the size at the baseline or the size found."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.capped import block, count, entry, names, said
from support.world import local_repo_with, write_lf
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
GROWTH = 200
"""Far more than a change of heading level adds to NOTE-1, and less than NOTE-2 and the file's title hold: a size read from
the whole file in place of the row would let it pass."""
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


def moved(world, before: str, after: str, extra: int = 0):
    """P and B with the Registry under `before`, then a staged commit that moves it to `after`, NOTE-1 grown by
    `extra` bytes; the verdict on that commit."""
    repo: Path = local_repo_with(world, held(before), registries=HEADER + STORAGES[before], name="ratchet-storage")
    world.write_config(repo, HEADER + STORAGES[before] + SHAPE, remote="")
    world.commit_all(repo, "B: the notes shape and its cap, on new entries")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, landed.json()["errors"]) == (0, []), f"both entries are old: {landed.out}"
    for rel in held(before):
        (repo / rel).unlink()
    (repo / "docs/notes").mkdir(parents=True, exist_ok=True)
    for rel, text in held(after, extra).items():
        write_lf(repo / rel, text)
    world.write_config(repo, HEADER + STORAGES[after] + SHAPE, remote="")
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", "--json")


@pytest.mark.parametrize("before, after", [("headings", "directory"), ("directory", "headings"),
                                           ("table", "directory"), ("directory", "table")])
def test_an_old_entry_grown_by_the_commit_that_changes_its_storage_kind_is_refused(world, before, after):
    """NOTE-1, 600 bytes under a cap of 400, moved and grown by 200: refused at its own location, against its size at
    the baseline and not the cap alone, so it was measured there. NOTE-2, under the cap, is not refused."""
    refused = moved(world, before, after, GROWTH)
    errors = refused.json()["errors"]
    assert (refused.code, [error["code"] for error in errors]) == (1, ["E-SHAPE-BYTES"]), refused.out
    where = next(rel for rel, text in held(after).items() if "NOTE-1" in text)
    assert errors[0]["location"].startswith(f"{where}:") and "NOTE-1" in errors[0]["message"], refused.out
    assert names(errors[0], "max_bytes", CAP) and "baseline" in said(errors[0]), refused.out


def test_an_old_entry_over_the_cap_moved_from_a_file_to_a_directory_unedited_passes(world):
    """The control: the move alone, which shortens each heading by one `#`, so no count of it exceeds the baseline's."""
    passed = moved(world, "headings", "directory")
    assert (passed.code, passed.json()["errors"]) == (0, []), passed.out
