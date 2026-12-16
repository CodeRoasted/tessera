"""The start instrument of an engine over a knowledge folder (tools/measure/kb_start.py, AC-581's budget), run as a
process over a folder of the view fixture's file, signed: it prints each row with its runs, reads the cache in the
arms that say so and in no other, leaves nothing in its temporary directory, and stops, naming the refusal, when an
answer is one."""

from __future__ import annotations

import re
import sys

import pytest

from support import kbimport
from support.kbrepos import SRC, Sandbox, view_fixture
from support.world import REPO, run_bounded

INSTRUMENT = REPO / "tools" / "measure" / "kb_start.py"
ROWS = ("import, no cache", "import, from the cache", "initialize, no cache", "brief after it, no cache",
        "initialize, from the cache", "brief after it, from the cache")
ADDRESS = "-".join(("ADR", "2"))
"""An Address the view fixture's file shows, built so this file cites nothing."""


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("kb-start")
    box = Sandbox(root / "box")
    try:
        clone = view_fixture(box)
        file = kbimport.exported(box, clone, root / "out")
        key = kbimport.key(root / "keys")
        key.sign(kbimport.manifest_of(file))
        yield box, kbimport.folder(root / "kb", [file], kbimport.trust({"upstream": key.line}))
    finally:
        box.stop()


def measured(box: Sandbox, folder, scratch, *argv: str):
    """The instrument run over `folder`, its temporary directory `scratch`, where its engine's cache stands."""
    env = {name: value for name, value in box.env.items() if name not in ("XDG_CACHE_HOME", "TESSR_KB_DIR")}
    env.update({"PYTHONPATH": str(SRC), "TMPDIR": str(scratch), "TEMP": str(scratch), "TMP": str(scratch)})
    return run_bounded([sys.executable, str(INSTRUMENT), str(folder), *argv], env=env, capture_output=True,
                       encoding="utf-8")


@pytest.mark.reads_repository
def test_the_instrument_prints_every_row_with_its_runs_and_leaves_nothing(folder, tmp_path):
    box, kb = folder
    done = measured(box, kb, tmp_path, "--runs", "2", "--address", ADDRESS)
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    lines = done.stdout.splitlines()
    assert lines[0].startswith(f"folder {kb.resolve()}") and lines[-1].startswith("load "), done.stdout
    for name in ROWS:
        found = [line for line in lines if line.startswith(f"{name} ")]
        assert len(found) == 1 and re.search(r"median [0-9.]+ s, min [0-9.]+ s, max [0-9.]+ s; runs [0-9.]+, [0-9.]+$",
                                             found[0]), (name, done.stdout)
    assert list(tmp_path.iterdir()) == [], list(tmp_path.iterdir())


@pytest.mark.reads_repository
def test_a_refused_brief_stops_the_instrument_naming_it(folder, tmp_path):
    box, kb = folder
    done = measured(box, kb, tmp_path, "--runs", "1", "--address", "-".join(("ADR", "99")))
    assert done.returncode != 0 and "E-KB-ABSENT" in done.stderr, f"{done.stdout}\n{done.stderr}"
    assert list(tmp_path.iterdir()) == [], list(tmp_path.iterdir())
