"""A cited section that shifts in the commit that also moves and edits its document, the Entry relinked afterwards, as
UGD-9.3.4 repairs a squash. The commit of the relink is refused, since the Citation names another section than the one
it was written for, so the check before it must refuse too: that of the staged tree, and the commit hook's.

They pass for two causes, and each has its test. `_unreached` (`citations/identity.py`) finds no break while the relink
is not committed, so the staged check calls the Citation one that never held. `changed_nodes` (`citations/check.py`)
counts an Entry as changed when its document is among the changed files, never when its relink line is, so the hook,
which judges the change alone, does not look at the Citation at all.

A step before the verdicts that fails raises `RuntimeError` (`arranging`), never the failure expected."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.arranging import arranging
from support.world import EXAMPLE_REGISTRIES, Result, run_bounded, write_lf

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
REFUSED = "error[E-CITE-IDENTITY]: notes.md:1:"


def relink_staged(world) -> Path:
    """A clone with the hooks installed, whose HEAD moved SPEC-1's document and shifted its cited section in one step,
    as a host's squash lands it, with no hook; the relink that repairs it is staged, alone."""
    with arranging("the set-up"):
        clone = world.clone(world.seeded_remote(EXAMPLE_REGISTRIES + SPEC), "clone")
        hooked = world.tessr(clone, "setup", "hooks")
        assert hooked.code == 0, hooked.err
        minted = world.tessr(clone, "mint", "spec", "Frames")
        assert minted.code == 0, minted.err
        write_lf(clone / "docs/spec/SPEC-1.md", f"# SPEC-1 — Frames\n\n{PROSE}\n## 1 Header\n\nEight bytes.\n")
        write_lf(clone / "notes.md", "The header is as SPEC-1.1 says.\n")
        world.commit_all(clone, "a citation of the header")
        (clone / "docs/spec/v2").mkdir()
        world.git(clone, "mv", "docs/spec/SPEC-1.md", "docs/spec/v2/SPEC-1.md")
        write_lf(clone / "docs/spec/v2/SPEC-1.md",
                 f"# SPEC-1 — Frames\n\n{PROSE}\n## 1 Purpose\n\nWhy frames.\n\n## 2 Header\n\nEight bytes.\n")
        world.git(clone, "add", "-A")
        world.git(clone, "commit", "-q", "--no-verify", "-m", "moved and edited in one step")
        relinked = world.tessr(clone, "relink", "SPEC-1", "docs/spec/v2/SPEC-1.md")
        assert relinked.code == 0, relinked.err
        world.git(clone, "add", "-A")
        changed = world.git(clone, "diff", "--cached", "--name-only").splitlines()
        assert ".tessera/moves" in changed and all(name.startswith(".tessera/") for name in changed), changed
    return clone


def refused(checked: Result) -> bool:
    return checked.code == 1 and REFUSED in checked.err


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "while a relink made after the moving commit is not committed, a Citation written before the move is judged as if "
    "its section had not stood where it was written, so the staged check passes what the check of its commit refuses"))
def test_a_wrong_section_is_refused_while_the_relink_is_staged_as_it_is_once_committed(world):
    clone = relink_staged(world)
    with arranging("a check or the commit"):
        staged = world.tessr(clone, "check", "--tree", "staged")
        world.git(clone, "commit", "-q", "--no-verify", "-m", "relink")
        committed = world.tessr(clone, "check", "--tree", "HEAD")
        assert refused(committed), f"committed: exit {committed.code}, {committed.err}"
    assert refused(staged), f"staged: exit {staged.code}, {staged.out}{staged.err}"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "the commit hook judges the Citations of an Entry whose document the commit changes, not of an Entry that it "
    "relinks, so it takes a commit of the relink alone whose own check is refused"))
def test_the_commit_hook_refuses_a_commit_of_the_relink_alone_that_leaves_a_wrong_section(world):
    clone = relink_staged(world)
    with arranging("the commit"):
        done = run_bounded(["git", "commit", "-q", "-m", "relink"], cwd=clone, env=world.env, capture_output=True,
                           encoding="utf-8")
        assert done.returncode == 0 or REFUSED in done.stderr, f"refused for another reason: {done.stderr}"
    assert done.returncode == 1 and REFUSED in done.stderr, f"exit {done.returncode}: {done.stdout}{done.stderr}"
