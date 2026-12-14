"""The sandbox of the knowledge base tests runs the tree under test, whatever `tessr` the interpreter has installed."""

from __future__ import annotations

import sys
from pathlib import Path

from support.kbrepos import SRC, Sandbox


def test_a_process_the_sandbox_starts_imports_tessr_from_this_checkout(tmp_path):
    """Run from a second worktree beside an editable install of the first, a child with no `PYTHONPATH` imports the
    first one's `tessr`, and every test that asks a `tessr` process judges code that is not the commit under test."""
    box = Sandbox(tmp_path / "box")
    child = box.run(tmp_path, [sys.executable, "-c", "import tessr; print(tessr.__file__)"])
    here = Path(__file__).resolve().parents[2] / "src"
    assert SRC == here and Path(child.stdout.strip()).resolve().is_relative_to(here), (
        f"a process the sandbox starts imports {child.stdout.strip()}, which is not under {here}")
