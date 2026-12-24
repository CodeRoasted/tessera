"""A drafted adoption cited by the number that its file or its row states (ADR-34.2.11.1, ADR-8.2, AC-74): a change that
takes the cited section, or the whole Draft, out is refused at the citing file, which it does not touch."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import (MOVES, README, REGISTRIES, assert_refused_alike, clean, committed, judged, landed, staged,
                            write)

RULES = """
[registries.rules]
prefix = "RUL"
title = "Rules"
counter_start = 1

[registries.rules.storage]
kind = "file"
path = "docs/rules.md"

[registries.rules.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.rules.document]
kind = "markdown"

[[registries.rules.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
RULE_1 = "# Rules\n\n## RUL-1 — One\n\nText.\n"
ROW = RULE_1 + "\n## RUL-7 — Seven\n\n### 1. Kept\n\nText.\n"
FILE = "# REC-9 — Nine\n\n## 1. Kept\n\nText.\n"
DRAFTS = {
    "file": ("docs/adr/REC-9.md", "docs/adr/REC-9.md", FILE, FILE + "\n## 2. Cited\n\nMore.\n", "REC-9"),
    "row": ("docs/rules.md", "docs/rules.md#RUL-7", ROW, ROW + "\n### 2. Cited\n\nMore.\n", "RUL-7"),
}
"""Each drafted adoption: its file, what `tessr adopt` names, the text without the cited section and with it, and the
number it states."""
KINDS = pytest.mark.parametrize("kind", DRAFTS)


def cited_draft(world, kind: str, cites: str) -> Path:
    """A branch that drafts the adoption of `kind`, holding `README.md`, which cites its number followed by `cites`; the
    full check passes it."""
    path, target, _, whole, number = DRAFTS[kind]
    repo = world.from_template("repo", "caused-ruled", lambda builder, name: landed(
        builder, {"docs/rules.md": RULE_1, README: "# Readme\n"}, REGISTRIES + RULES, name))
    world.git(repo, "checkout", "-q", "-b", "topic")
    assert world.tessr(repo, "draft", "start").code == 0
    write(repo, {path: whole, README: f"See {number}{cites}.\n"})
    adopted = world.tessr(repo, "adopt", target)
    assert adopted.code == 0 and "\ndraft\t" in (repo / MOVES).read_text("utf-8"), adopted.out + adopted.err
    committed(world, repo, {}, "an adoption drafted, and its Citation")
    clean(world, repo)
    return repo


@KINDS
def test_ac74_a_section_of_a_drafted_adoption_removed_is_refused_where_its_number_is_cited(world, kind):
    repo = cited_draft(world, kind, ".2")
    path, _, without, _, _ = DRAFTS[kind]
    staged(world, repo, {path: without})
    assert world.git(repo, "diff", "--cached", "--name-only") == path, "nothing under .tessera/ changes"
    assert_refused_alike(world, repo, [("E-CITE-SECTION", README)])


@KINDS
def test_a_drafted_adoption_removed_is_refused_where_its_number_is_cited(world, kind):
    # refs: ADR-8.2, AC-74
    repo = cited_draft(world, kind, "")
    path = DRAFTS[kind][0]
    staged(world, repo, {path: None if kind == "file" else RULE_1})
    assert_refused_alike(world, repo, [("E-CITE-UNKNOWN", README)])


@KINDS
def test_ac74_a_drafted_adoption_whose_other_section_changes_passes(world, kind):
    """The control: the cited section stands."""
    repo = cited_draft(world, kind, ".2")
    path, _, _, whole, _ = DRAFTS[kind]
    staged(world, repo, {path: whole.replace("1. Kept\n\nText.", "1. Kept\n\nOther text.")})
    clean_after = judged(world, repo), judged(world, repo, "--changed")
    assert clean_after == ((0, []), (0, []))
    assert world.tessr(repo, "system", "pre-commit").code == 0
