"""The first-answer instrument (tools/measure/first_answer.py, ADR-3.2): its spans merge overlaps once, and one run on a
local remote whose ledgers the clone never fetched gives every column: the session's fetch and the cold scan it traced
in the engine, the scan pool's size, and a first answer no shorter than the `initialize` before it. A first `brief`
refused because the session's fetch passed its own deadline (ADR-22.2.5) is told apart from every other refusal. The
instrument is a measurement script, not a module of the package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util
import sys
import warnings
from pathlib import Path

import pytest

from support.brief import REPO_FILES, adopt, text
from support.world import REPO, SRC, write_lf

INSTRUMENT = REPO / "tools" / "measure" / "first_answer.py"


def load_instrument():
    spec = importlib.util.spec_from_file_location("first_answer", INSTRUMENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


first_answer = load_instrument()
HELD_SECONDS = 8.0
"""How long the held remote keeps the session's fetch: past that fetch's 5 s deadline (ADR-22.2.5)."""
UPLOAD_PACK = """import os, subprocess, sys, time
if os.environ.get("GCM_INTERACTIVE") == "never":
    time.sleep({seconds})
sys.exit(subprocess.call(["git", "upload-pack", *sys.argv[1:]]))
"""
"""An `upload-pack` that holds the session's fetch alone, the one that runs with `GCM_INTERACTIVE=never` (AC-560), and
serves the instrument's `git clone` at once."""


def measured(world, tmp_path, hold: float = 0.0) -> dict:
    """One run of the instrument on a remote whose ledgers its clone never fetched, which holds the session's fetch
    `hold` seconds."""
    registries = text(".tessera/registries.toml").rstrip("\n") + '\n\n[mcp]\nclients = ["claude-code"]\n'
    bare = world.seeded_remote(registries, {rel: text(rel) for rel in REPO_FILES})
    first = world.clone(bare, "first")
    adopt(world, first, rows=False)
    assert world.tessr(first, "system", "engine", "stop").code == 0
    commit = world.git(bare, "rev-parse", "main").strip()
    if hold:
        script = tmp_path / "upload-pack.py"
        write_lf(script, UPLOAD_PACK.format(seconds=hold))
        world.git(first, "config", "--global", "remote.origin.uploadpack",
                  f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"')
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    return first_answer.run(SRC, str(bare), commit, "LEX-3", scratch)


@pytest.mark.reads_repository
def test_spans_are_merged_overlaps_counted_once_and_cut_at_the_answer():
    assert first_answer.merged([(0.0, 2.0), (1.0, 3.0), (5.0, 6.0)], 10.0) == 4.0
    assert first_answer.merged([(0.0, 2.0), (1.0, 3.0), (5.0, 6.0)], 5.5) == 3.5
    assert first_answer.merged([(4.0, 6.0)], 3.0) == 0.0


@pytest.mark.reads_repository
def test_one_run_on_a_remote_never_fetched_gives_every_column(world, tmp_path):
    """A machine that takes the session's fetch past its deadline measures nothing: the read is then refused by contract
    (ADR-22.2.5), which the run says in a warning; any other refusal fails here."""
    try:
        row = measured(world, tmp_path)
    except first_answer.FetchSpent as spent:
        warnings.warn(f"no column was read: {spent}", stacklevel=1)
        return
    assert sorted(row) == sorted(first_answer.COLUMNS), row
    assert row["workers"] >= 1, f"the engine traced no scan pool: {row}"
    assert row["fetch"] > 0, f"the engine traced no session fetch: {row}"
    assert row["scan"] > 0, f"the engine traced no citation table before the first answer: {row}"
    assert row["first"] >= row["initialize"] > 0, row
    assert row["rest"] >= 0 and row["warm"] > 0, row


@pytest.mark.reads_repository
def test_a_fetch_the_remote_holds_past_its_deadline_is_told_as_that(world, tmp_path):
    with pytest.raises(first_answer.FetchSpent, match="E-CHECK-LEDGER"):
        measured(world, tmp_path, HELD_SECONDS)


@pytest.mark.reads_repository
@pytest.mark.parametrize(("rows", "refused", "spent"), [
    ([["deadline", 5.0, 0.0], ["fetch", 0.1, 5.1]], 5.2, True),
    ([["deadline", 5.0, 0.0]], 5.2, True),
    ([["deadline", 5.0, 0.0], ["fetch", 0.1, 5.1]], 4.0, False),
    ([["deadline", 5.0, 0.0], ["fetch", 0.1, 2.0]], 5.2, False),
    ([["fetch", 0.1, 5.1]], 5.2, False),
    ([], 5.2, False),
], ids=["the fetch passed its deadline", "the fetch still runs", "the wait ended early", "the fetch ended in time",
        "no deadline recorded", "nothing recorded"])
def test_only_a_refusal_past_the_fetchs_deadline_is_the_contracts(rows, refused, spent):
    assert first_answer.fetch_spent(rows, refused) is spent
