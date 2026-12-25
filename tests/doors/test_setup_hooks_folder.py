"""A folder of hooks that cannot be made, read or written is refused by its path, its cause and what to do, before any
file is written where it can be known before."""

from __future__ import annotations

import os
import sys

import pytest

from support.linked import outcome, stranger
from support.world import write_lf

NEXT = "git config --show-origin core.hooksPath"


def refused(result, folder: str, cause: str) -> bool:
    return (result.code == 1 and f"error[E-CONVERGE-PATH]: {folder}: " in result.err and cause in result.err
            and NEXT in result.err and "Traceback" not in result.err)


@pytest.mark.parametrize("command", [("setup", "hooks"), ("init",)])
def test_a_folder_below_a_file_is_refused_before_anything_is_written(world, command):
    clone = stranger(world)
    write_lf(clone.path / "docs/plain.md", "# Plain\n")
    clone.commit()
    world.git(clone.path, "config", "core.hooksPath", "docs/plain.md/hooks")
    result = clone.run(*command)
    assert refused(result, "docs/plain.md/hooks", "docs/plain.md: "), outcome(result)
    assert world.git(clone.path, "status", "--porcelain") == ""


@pytest.mark.skipif(sys.platform != "win32", reason="drives and shares are Windows's")
@pytest.mark.parametrize("folder", ["Q:/hooks", "//server.invalid/share/hooks"])
def test_a_folder_on_an_absent_drive_or_an_unreachable_share_is_refused(world, folder):
    clone = stranger(world)
    world.git(clone.path, "config", "core.hooksPath", folder)
    result = clone.run("setup", "hooks")
    assert refused(result, folder, "found "), outcome(result)


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account enters every folder")
@pytest.mark.parametrize("mode", [0o000, 0o500])
@pytest.mark.parametrize("made", [False, True], ids=["to make in it", "there"])
def test_a_folder_that_the_account_may_not_read_or_write_is_refused(world, mode, made):
    clone = stranger(world)
    shut = clone.path.parent / "shut"
    shut.mkdir()
    folder = shut if made else shut / "hooks"
    world.git(clone.path, "config", "core.hooksPath", str(folder))
    shut.chmod(mode)
    try:
        result = clone.run("setup", "hooks")
        assert refused(result, folder.as_posix(), "(EACCES)"), outcome(result)
    finally:
        shut.chmod(0o755)
    again = clone.run("setup", "hooks")
    assert again.code == 0 and (folder / "pre-commit").is_file(), outcome(again)
