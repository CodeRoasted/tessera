"""A git that no longer starts is forgotten whole: the file PATH names, and the binary found behind it."""

from __future__ import annotations

import os
import shutil

import pytest

from support.world import run_bounded
from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git


def test_a_git_that_no_longer_starts_is_forgotten_with_the_binary_found_behind_it(tmp_path, monkeypatch):
    """Git for Windows upgraded under a running engine: its launcher keeps its path, and the binary behind it moves. An
    engine that kept the old one would answer `E-GIT` until it is stopped."""
    run_bounded(["git", "init", "-q", str(tmp_path / "repo")], check=True, capture_output=True)
    real = shutil.which("git")
    assert real is not None, "no git on PATH"
    launcher = tmp_path / "bin" / os.path.basename(real)
    launcher.parent.mkdir()
    shutil.copy2(real, launcher)
    monkeypatch.setenv("PATH", str(launcher.parent))
    named = gitio.git_program(str(launcher.parent))
    monkeypatch.setitem(gitio._REAL_BINARIES, named, str(tmp_path / "gone"))
    launcher.unlink()
    with pytest.raises(TesseraError) as refused:
        Git(tmp_path / "repo").run("rev-parse", "--git-dir")
    assert refused.value.diagnostics[0].code == "E-GIT", refused.value.diagnostics[0]
    assert named not in gitio._REAL_BINARIES, gitio._REAL_BINARIES
