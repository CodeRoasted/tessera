"""The first configuration of a repository, written by `tessr setup declare`: its `[project]` and `[allocator]` tables are
the ones the draft of `tessr init` writes (ADR-26.2.14), the repository's scope among them."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.view import ok
from support.world import write_lf


def tables(clone: Path) -> tuple[dict, dict]:
    read = tomllib.loads((clone / ".tessera/registries.toml").read_text("utf-8"))
    return read["project"], read["allocator"]


def test_a_first_declaration_writes_the_project_and_allocator_tables_the_draft_writes(world):
    # refs: AC-299, AC-318, ADR-26.2.14
    remote = world.bare("handbook.git")
    seed = world.clone(remote, "seed")
    (seed / "guides").mkdir()
    write_lf(seed / "guides/start.md", "# Start\n")
    world.commit_all(seed, "a guide")
    world.git(seed, "push", "-q", "origin", "main")
    drafted, declared = (world.clone(remote, f"{name}/work") for name in ("drafted", "declared"))
    ok(world.tessr(drafted, "init", "--defaults", "--preset", "decisions"), "the draft")
    ok(world.tessr(declared, "setup", "declare", "guides", "--prefix", "GUIDE"), "the declaration")
    assert tables(drafted)[0]["scope"] == "handbook", tables(drafted)
    assert tables(declared) == tables(drafted)
    ok(world.tessr(world.clone(remote, "global/work"), "setup", "declare", "docs/names.md", "--global"), "the names")
    assert tables(world.root / "global/work") == tables(drafted), "declared by its Global registry first"
