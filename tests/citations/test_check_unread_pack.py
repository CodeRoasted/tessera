"""A pack that is half stored, or that the account may not read, is never remembered as one with no object (AC-638)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.damage import one_pack
from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.lacking import CHECKS, ask, egit, ended, forgotten, wrong
from support.world import SRC, path_first, write_sitecustomize


KILLER = """import os, signal, sys
_moves = []

def _killed(event, args):
    if event == "os.rename" and os.path.join("objects", "pack") in os.fsdecode(args[1]) and not os.path.exists({mark!r}):
        _moves.append(args)
        if len(_moves) == {at}:
            with open({mark!r}, "w") as file:
                file.write(" ".join(os.listdir(os.path.dirname(os.fsdecode(args[1])))))
            os.kill(os.getpid(), signal.SIGKILL)

sys.addaudithook(_killed)
"""


@pytest.mark.skipif(os.name == "nt", reason="no signal kills a process of Windows")
@pytest.mark.parametrize("at", [2, 3])
def test_an_engine_killed_as_it_stores_a_fetched_pack_leaves_one_that_the_next_request_reads(world, at):
    # refs: AC-638
    """Killed by SIGKILL, once, before its `at`-th file of the pack is moved; the client then asks a new engine."""
    source = hiding_fixture(world)
    asks = (("check", "--tree", "HEAD~2"),)
    wanted = ask(world, whole_clone(world, source, "healthy"), asks)
    repo = partial_clone(world, source, "partial", "blob:none")
    before = {path.name for path in (repo / ".git/objects/pack").iterdir()}
    folder, mark = world.root / "killer", world.root / "killed"
    write_sitecustomize(folder, KILLER.format(at=at, mark=str(mark)))
    ask(world, repo, asks, {"PYTHONPATH": path_first(folder, str(SRC))})
    ended(world, repo)
    left = {Path(name).suffix for name in set(mark.read_text("utf-8").split()) - before}
    assert left and not {".pack", ".idx"} <= left, f"the engine was not killed between two files: {left}"
    assert ask(world, repo, asks) == wanted
    folder = repo / ".git/objects/pack"
    names = {suffix: {path.stem for path in folder.glob(f"pack-*{suffix}")} for suffix in (".pack", ".idx")}
    assert names[".pack"] == names[".idx"], names


@pytest.mark.skipif(os.name == "nt" or os.name == "posix" and os.geteuid() == 0, reason="this account reads a file whatever its mode")
def test_a_pack_that_the_account_may_not_read_is_refused_and_read_again_once_it_may(world):
    # refs: AC-638
    """Its bytes are whole: once it can be read, the answers are the wanted ones."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo, CHECKS)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    for path in (pack, pack.with_suffix(".idx")):
        path.chmod(0)
        found = ask(world, repo, CHECKS)
        path.chmod(0o444)
        assert any(egit(answer) for answer in found.values()) and wrong(found, wanted) == [], found
        forgotten(world, repo)
        assert ask(world, repo, CHECKS) == wanted
