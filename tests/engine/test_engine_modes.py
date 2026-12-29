"""Two accounts that share a clone by their group each write what it holds: what an ordinary account's `tessr` makes in
`.git/tessera/` has the modes that its umask gives, but for what is one account's alone (ADR-3.2)."""

from __future__ import annotations

import os

import pytest

from support.mcp import Mcp
from support.unfetched import never_fetched, published

pytestmark = pytest.mark.skipif(os.name == "nt", reason="Windows does not enforce the file mode")


@pytest.fixture
def shared():
    """The umask of an account that shares its files with its group."""
    before = os.umask(0o002)
    yield
    os.umask(before)


FOLDER, FILE = "0775", "0644"
OTHERS = {"engine.log": "0664", "engine.json": "0600", "engine.lock": "0600", "clone-id.lock": "0600", "mcp.log.lock": "0600"}
"""The modes of the main branch at 99612810, before root's process was told from another account's."""


def test_an_ordinary_account_s_files_have_the_modes_of_its_umask(world, shared):
    clone = never_fetched(world, published(world))
    for argv in (("check",), ("mint", "doc", "Pier")):
        said = world.tessr(clone, *argv)
        assert said.code == 0, said.out + said.err
    door = Mcp(world, clone)
    door.data("brief", {"address": "DOC-1"})
    kept = clone / ".git/tessera"
    found = {path.relative_to(kept).as_posix(): (path.is_dir(), f"{path.lstat().st_mode & 0o7777:04o}")
             for path in kept.rglob("*")}
    door.close()
    assert {*OTHERS, "mcp.log", "high-water.json", "index", "view"} <= set(found), f"the premise: {sorted(found)}"
    wrong = {name: mode for name, (folder, mode) in found.items() if mode != (FOLDER if folder else OTHERS.get(name, FILE))}
    assert not wrong, wrong
