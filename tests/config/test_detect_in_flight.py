"""`tessr setup detect` beside a change of the configuration that is no declaration, relocation or form change: a key of
the storage table, or a table of its own, edited and not committed (ADR-26.2.21). The working tree passes `check` before
the command, and the record decides that the command never turns it into a change the gate refuses as mixed."""

from __future__ import annotations

import pytest

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "flight"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
NOTE = "# NOTE-1 — First\n\n## 1. Scope\n\nText.\n\n## 2. Rule\n\nText.\n"
STORAGE = 'path = "docs/notes"\n'
EDITS = {"an exclude of the registry": (STORAGE, STORAGE + 'exclude = ["README.md"]\n'),
         "a policy": ("[registries.notes]\n", "[policy]\nadopt_on_commit = true\n\n[registries.notes]\n")}


@pytest.mark.parametrize("edit", EDITS, ids=lambda name: name.replace(" ", "-"))
def test_detect_writes_no_form_beside_another_key_changed_and_not_landed(world, edit):
    # refs: AC-344, ADR-26.2.21
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": NOTE}, registries=REGISTRIES, adopt=("docs/notes",))
    config = repo / ".tessera/registries.toml"
    old, new = EDITS[edit]
    write_lf(config, config.read_text("utf-8").replace(old, new, 1))
    flight = config.read_bytes()
    before = world.tessr(repo, "check")
    assert before.code == 0, f"the change in flight passes alone: {before.out}{before.err}"
    detected = world.tessr(repo, "setup", "detect", "notes", "--json")
    after = world.tessr(repo, "check", "--json")
    assert after.code == 0, (f"tessr setup detect exited {detected.code} and wrote a change check refuses: "
                             f"{[error['code'] for error in after.json()['errors']]}")
    assert (detected.code, detected.error()["code"]) == (1, "E-DETECT-MIXED"), detected.out
    assert config.read_bytes() == flight, "a refused detect writes nothing"
