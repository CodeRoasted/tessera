"""A cited section that shifts in the commit that also moves and edits its document, the Entry relinked afterwards, as
UGD-9.3.4 repairs a squash. The check of the staged relink, which the commit hook makes, is the check its commit
meets."""

from __future__ import annotations

import pytest

from support.world import EXAMPLE_REGISTRIES, write_lf

SPEC = """
[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true
"""
PROSE = "".join(f"Line {number} of the introduction.\n" for number in range(12))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "while a relink made after the moving commit is not committed, a Citation written before the move is judged as if "
    "its section had not stood where it was written, so a wrong section passes the hook and its commit is refused"))
def test_a_relink_staged_after_the_commit_that_moved_the_document_is_judged_as_its_commit_will_be(world):
    clone = world.clone(world.seeded_remote(EXAMPLE_REGISTRIES + SPEC), "clone")
    minted = world.tessr(clone, "mint", "spec", "Frames")
    assert minted.code == 0, minted.err
    write_lf(clone / "docs/spec/SPEC-1.md", f"# SPEC-1 — Frames\n\n{PROSE}\n## 1 Header\n\nEight bytes.\n")
    write_lf(clone / "notes.md", "The header is as SPEC-1.1 says.\n")
    world.commit_all(clone, "a citation of the header")
    (clone / "docs/spec/v2").mkdir()
    world.git(clone, "mv", "docs/spec/SPEC-1.md", "docs/spec/v2/SPEC-1.md")
    write_lf(clone / "docs/spec/v2/SPEC-1.md",
             f"# SPEC-1 — Frames\n\n{PROSE}\n## 1 Purpose\n\nWhy frames.\n\n## 2 Header\n\nEight bytes.\n")
    world.commit_all(clone, "moved and edited in one step")
    relinked = world.tessr(clone, "relink", "SPEC-1", "docs/spec/v2/SPEC-1.md")
    assert relinked.code == 0, relinked.err
    world.git(clone, "add", "-A")
    staged = world.tessr(clone, "check", "--tree", "staged")
    world.commit_all(clone, "relink")
    committed = world.tessr(clone, "check", "--tree", "HEAD")
    assert (staged.code, "E-CITE" in staged.err) == (committed.code, "E-CITE" in committed.err), (
        f"staged: exit {staged.code}, {staged.out}{staged.err}\ncommitted: exit {committed.code}, {committed.err}")
