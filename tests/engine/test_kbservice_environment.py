"""A knowledge folder is answered alike whichever command started its engine (ADR-3.2.2): it runs no git, so of a
command's variables only the cache folder counts, which names the engine."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from support import kbimport
from support.kbrepos import Sandbox, scoped_fixture
from support.world import CACHE_ENV

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the changes are POSIX's")
CALLS = (("find", "adr", "engine"), ("brief", "ADR-1"))


@pytest.fixture
def sandbox(tmp_path):
    box = Sandbox(tmp_path / "box")
    clone = scoped_fixture(box)
    file = kbimport.exported(box, clone, tmp_path / "out")
    folder = kbimport.folder(tmp_path / "reader" / "kb", [file], kbimport.trust(trusted=(file.name,)))
    yield box, folder
    kbimport.stop(box, folder)
    box.stop()


def said(box: Sandbox, folder: Path, change: dict[str, str]) -> list[tuple[int, str, str]]:
    out = []
    for argv in CALLS:
        done = kbimport.cli(box, folder.parent, *argv, env={**change, "TESSR_KB_DIR": str(folder)})
        out.append((done.returncode, done.stdout, done.stderr))
    return out


def engines(cache: Path) -> set[int]:
    return {json.loads(path.read_text("utf-8"))["pid"] for path in cache.rglob("engine.json")}


def test_a_knowledge_folder_answers_alike_under_a_foreign_engine(sandbox, tmp_path):
    # refs: AC-draft-6aa761-1
    """`LC_ALL`, `TMPDIR` and `HOME` change under one engine. Another cache folder is another engine, and the same
    bytes."""
    box, folder = sandbox
    cache = Path(box.env[CACHE_ENV])
    (tmp_path / "home").mkdir()
    owned = said(box, folder, {})
    assert [code for code, _, _ in owned] == [0, 0], owned
    running = engines(cache)
    assert len(running) == 1, running
    changes = {"LC_ALL": {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"},
               "TMPDIR": {"TMPDIR": str(tmp_path / "never-made")}, "HOME": {"HOME": str(tmp_path / "home")}}
    for name, change in changes.items():
        assert said(box, folder, change) == owned, f"asked with another {name}, of an engine started without"
        assert engines(cache) == running, f"another engine for another {name}"
    for name, change in changes.items():
        kbimport.stop(box, folder)
        assert said(box, folder, change) == owned, f"alone with another {name}"
        assert said(box, folder, {}) == owned, f"asked without, of an engine started with another {name}"
    elsewhere = tmp_path / "cache"
    assert said(box, folder, {CACHE_ENV: str(elsewhere)}) == owned, "another cache folder, the same bytes"
    try:
        second = engines(elsewhere)
        assert len(second) == 1 and not second & engines(cache), "a second engine serves it"
    finally:
        box.env[CACHE_ENV] = str(elsewhere)
        kbimport.stop(box, folder)
        box.env[CACHE_ENV] = str(cache)
