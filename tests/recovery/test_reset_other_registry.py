"""A Ledger ref that holds the Ledger of another Registry, as one mistyped recovery push leaves it (ADR-34.2.1): the
command the refusal names runs as printed."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import shim
from support.paste import printed_nexts
from support.routes import command_lines
from support.scopes import LEXICON, global_declared, initialised
from support.view import ok
from support.world import run_bounded

NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def mistyped(world, key: str) -> Path:
    """A clone that minted in `adr`, `notes` and `lexicon`, the remote's ref of `key` then holding `adr`'s Ledger."""
    remote = world.bare("project.git")
    clone = initialised(world, remote, "clone")
    config = clone / ".tessera/registries.toml"
    config.write_bytes(config.read_bytes() + NOTES.encode())
    global_declared(world, clone, LEXICON, "docs/lexicon.md", "Lexicon")
    for registry in ("adr", "notes", "lexicon"):
        ok(world.tessr(clone, "mint", registry, "First"), f"mint in {registry}")
    world.commit_all(clone, "three entries")
    world.git(clone, "push", "-q", "origin", "main")
    head = world.remote_refs(remote)["refs/tessera/alloc/adr"]
    world.git(clone, "fetch", "-q", "origin", head)
    world.git(clone, "push", "-q", "origin", f":refs/tessera/alloc/{key}")
    world.git(clone, "push", "-q", "origin", f"{head}:refs/tessera/alloc/{key}")
    return clone


@pytest.mark.parametrize("key", ["notes", "lexicon"], ids=["a numbered registry", "the global registry"])
def test_the_command_named_for_a_ref_holding_another_registrys_ledger_runs(world, tmp_path, key):
    # refs: ADR-34.2.1, ADR-26.2.24.2
    clone = mistyped(world, key)
    refused = world.tessr(clone, "mint", key, "Second")
    assert refused.code == 1 and "E-ALLOC-REGRESSION" in refused.err, refused.out + refused.err
    [line] = printed_nexts(refused.err)
    commands = command_lines(line)
    assert commands, f"the next: names no command: {line}"
    ran = run_bounded(["sh", "-c", commands[0]], cwd=clone, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"next: {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}"


@pytest.mark.parametrize("key", ["notes", "lexicon"], ids=["a numbered registry", "the global registry"])
def test_a_clone_that_never_saw_the_ledger_mints_in_every_other_registry(world, key):
    # refs: AC-449, ADR-34.2.5
    mistyped(world, key)
    fresh = world.clone(world.root / "project.git", "fresh")
    minted = world.tessr(fresh, "mint", "adr", "Second")
    assert minted.code == 0, minted.out + minted.err
