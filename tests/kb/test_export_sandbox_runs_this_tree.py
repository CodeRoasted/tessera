"""The sandbox of the knowledge base tests runs the tree under test, whatever `tessr` the interpreter has installed."""

from __future__ import annotations

import shutil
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


def test_the_tessr_a_hook_of_the_sandbox_runs_is_a_shim_of_this_checkout(tmp_path):
    """The hooks `tessr init` installs run `tessr` from the PATH git gives them: the sandbox's leads with a shim of the
    tree under test, so a commit is checked by this tree on an interpreter with no `tessr` console script, as on CI."""
    box = Sandbox(tmp_path / "box")
    found = shutil.which("tessr", path=box.env["PATH"])
    assert found is not None and Path(found).resolve().is_relative_to(box.root.resolve()), (
        f"the sandbox's PATH finds tessr at {found}, which is no shim in {box.root}: {box.env['PATH']}")
    child = box.run(tmp_path, [found, "--version"])
    assert child.stdout.strip(), child
