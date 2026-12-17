"""The first-answer instrument (tools/measure/first_answer.py, ADR-3.2): its spans merge overlaps once, and one run on a
local remote whose ledgers the clone never fetched gives every column: the session's fetch and the cold scan it traced
in the engine, the scan pool's size, and a first answer no shorter than the `initialize` before it. The instrument is a
measurement script, not a module of the package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util

import pytest

from support.brief import REPO_FILES, adopt, text
from support.world import REPO, SRC

INSTRUMENT = REPO / "tools" / "measure" / "first_answer.py"


def load_instrument():
    spec = importlib.util.spec_from_file_location("first_answer", INSTRUMENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


first_answer = load_instrument()


@pytest.mark.reads_repository
def test_spans_are_merged_overlaps_counted_once_and_cut_at_the_answer():
    assert first_answer.merged([(0.0, 2.0), (1.0, 3.0), (5.0, 6.0)], 10.0) == 4.0
    assert first_answer.merged([(0.0, 2.0), (1.0, 3.0), (5.0, 6.0)], 5.5) == 3.5
    assert first_answer.merged([(4.0, 6.0)], 3.0) == 0.0


@pytest.mark.reads_repository
def test_one_run_on_a_remote_never_fetched_gives_every_column(world, tmp_path):
    registries = text(".tessera/registries.toml").rstrip("\n") + '\n\n[mcp]\nclients = ["claude-code"]\n'
    bare = world.seeded_remote(registries, {rel: text(rel) for rel in REPO_FILES})
    first = world.clone(bare, "first")
    adopt(world, first, rows=False)
    assert world.tessr(first, "system", "engine", "stop").code == 0
    commit = world.git(bare, "rev-parse", "main").strip()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    row = first_answer.run(SRC, str(bare), commit, "LEX-3", scratch)
    assert sorted(row) == sorted(first_answer.COLUMNS), row
    assert row["workers"] >= 1, f"the engine traced no scan pool: {row}"
    assert row["fetch"] > 0, f"the engine traced no session fetch: {row}"
    assert row["scan"] > 0, f"the engine traced no citation table before the first answer: {row}"
    assert row["first"] >= row["initialize"] > 0, row
    assert row["rest"] >= 0 and row["warm"] > 0, row
