"""AC-275: a sync changes the title line of a draft and no other byte: what an author typed at the end of the file,
blank lines, trailing spaces, a line ending of two bytes and a missing last newline, is in the file the entry gets."""

from __future__ import annotations

REGISTRIES = """\
schema = 15

[project]
name = "bytes"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
BODY = b"\n\nA line kept with its two spaces.  \n\nA line that ends in two bytes.\r\n\n\ttabbed\n\n\nno newline at the end \xe2\x80\x94 "


def test_a_synced_draft_keeps_its_trailing_spaces_line_endings_and_missing_last_newline(world):
    # refs: AC-275
    remote = world.seeded_remote(REGISTRIES)
    clone = world.clone(remote, "c")
    draft = world.tessr(clone, "mint", "adr", "First", "--provisional", "--json").json()["id"]
    path = clone / f"docs/adr/{draft}.md"
    path.write_bytes(f"# {draft} — First".encode() + BODY)
    world.git(clone, "add", "-A")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "a draft")
    synced = world.tessr(clone, "sync", "--json")
    assert synced.code == 0, synced.out
    assert (clone / "docs/adr/DEC-1.md").read_bytes() == "# DEC-1 — First".encode() + BODY
