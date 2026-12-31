"""A mint into a File registry whose appended row would not be read back as an Entry (ADR-9.2): the file ends inside a
construct that holds the row, or the title leaves the row with no key. A number is never spent on a row that is none:
the mint either writes a row its Registry reads, or refuses before it grants."""

from __future__ import annotations

import pytest

from support.landed import HEAD, findings, landed_repo, ledger, ran

HEADINGS = """
[registries.road]
prefix = "ROAD"
title = "Roadmap"
counter_start = 1

[registries.road.storage]
kind = "file"
path = "docs/road.md"

[registries.road.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
TERMS = """
[registries.gloss]
prefix = "GLOSS"
title = "Glossary"
counter_start = 1

[registries.gloss.storage]
kind = "file"
path = "docs/gloss.md"

[registries.gloss.rows]
on = "table"
column = "Term"
key = "text"
"""
ROAD = "# Roadmap\n\n## ROAD-1 — Start\n\nBegun.\n"
GLOSS = "| Term | Meaning |\n|---|---|\n| Cache | A copy. |\n"
UNCLOSED = [pytest.param("```sh\nmake\n", id="code fence"), pytest.param("<!-- a note\n", id="HTML comment"),
            pytest.param("<pre>\nmake\n", id="pre block")]
KEYLESS = [pytest.param("<T></T>", id="tag"), pytest.param("<!-- a --><!-- b -->", id="comment")]


def read_or_refused(world, repo, key: str, minted, before: str | None) -> None:
    """The mint refused and granted nothing, or the number it printed is an Entry `check` finds no fault in."""
    if minted.code != 0:
        assert ledger(world, repo, key) == before, f"a refused mint granted a number:\n{minted.err}"
        return
    granted = minted.json()["id"]
    checked = world.tessr(repo, "check", "--json")
    assert findings(checked) == [], f"{granted}, just minted, is refused:\n{checked.out}"
    world.commit_all(repo, "the minted row")
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    resolved = world.tessr(repo, "resolve", granted)
    assert resolved.code == 0, f"the mint printed {granted}, and no row of the file is it:\n{resolved.err}"


@pytest.mark.parametrize("tail", UNCLOSED)
def test_a_row_minted_after_an_unclosed_block_is_an_entry_or_no_number_is_spent(world, tail):
    # refs: ADR-9.2, AC-63
    repo = landed_repo(world, HEAD + HEADINGS, {"docs/road.md": f"{ROAD}\n{tail}"})
    before = ledger(world, repo, "road")
    read_or_refused(world, repo, "road", world.tessr(repo, "mint", "road", "Second", "--json"), before)


def test_a_draft_minted_after_an_unclosed_block_is_granted_by_sync_or_refused(world):
    # refs: ADR-9.2, ADR-2.2
    repo = landed_repo(world, HEAD + HEADINGS, {"docs/road.md": f"{ROAD}\n```sh\nmake\n"})
    drafted = world.tessr(repo, "mint", "road", "Second", "--provisional", "--json")
    if drafted.code != 0:
        return
    synced = ran(world.tessr(repo, "sync"))
    assert "granted ROAD-draft-" in synced.out, f"the draft {drafted.json()['id']} is lost:\n{synced.out}"


@pytest.mark.parametrize("title", KEYLESS)
def test_a_term_whose_key_reads_empty_is_refused_before_its_number_is_granted(world, title):
    # refs: ADR-9.2, AC-66
    repo = landed_repo(world, HEAD + TERMS, {"docs/gloss.md": GLOSS})
    before = ledger(world, repo, "gloss")
    minted = world.tessr(repo, "mint", "gloss", title, "--json")
    read_or_refused(world, repo, "gloss", minted, before)


def test_a_heading_row_whose_title_reads_empty_is_an_entry_or_no_number_is_spent(world):
    # refs: ADR-9.2, AC-63
    repo = landed_repo(world, HEAD + HEADINGS, {"docs/road.md": ROAD})
    before = ledger(world, repo, "road")
    read_or_refused(world, repo, "road", world.tessr(repo, "mint", "road", "<T></T>", "--json"), before)
