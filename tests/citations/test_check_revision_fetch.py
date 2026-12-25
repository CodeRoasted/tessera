"""A revision that the user writes, `HEAD~2` for one, has git fetch nothing that lies in a damaged pack (AC-draft-5017b5-1)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from support.damage import alone, asked, object_damaged, of_git, one_pack, spoilt_end, spoilt_start
from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.lacking import ask, egit, forgotten, repaired
from support.world import World, write_lf

MOST = 25


def fetches_bounded(world: World) -> None:
    """The git that a git starts of its own accord refuses the fetches past `MOST`. Git 2.34.1 starts one below another
    without end, each a process that outlives the engine: 1,600 stood after two minutes."""
    real = shutil.which("git")
    assert real is not None
    own = Path(world.git(world.root, "--exec-path"))
    folder, count = world.root / "exec-path", world.root / "fetches"
    folder.mkdir()
    for program in own.iterdir():
        if program.name != "git":
            (folder / program.name).symlink_to(program)
    write_lf(folder / "git", f"""#!/bin/sh
case " $* " in *" fetch "*)
  echo x >> '{count}'
  [ "$(wc -l < '{count}')" -gt {MOST} ] && exit 128;;
esac
exec '{real}' "$@"
""")
    (folder / "git").chmod(0o755)
    world.env["GIT_EXEC_PATH"] = str(folder)


@pytest.mark.skipif(os.name == "nt", reason="the bound is a script of sh, first where git finds its own programs")
@pytest.mark.parametrize("asks", [("check", "--tree", "HEAD~2"), ("brief", "SPEC-1", "--tree", "HEAD~2")],
                         ids=lambda argv: argv[0])
@pytest.mark.parametrize("spoil", [spoilt_end, spoilt_start])
@pytest.mark.parametrize("lost", ["HEAD", "HEAD~1"])
def test_a_revision_past_a_commit_in_a_damaged_pack_has_git_fetch_nothing(world, lost, spoil, asks):
    # refs: AC-draft-5017b5-1
    """To find the commit, git reads each one on the way to it."""
    repo = partial_clone(world, hiding_fixture(world), "partial", "blob:none")
    packs = alone(world, repo)
    assert ask(world, repo, (asks,))[asks][0] == 0, "the revision is not answered in the whole clone"
    commit = world.git(repo, "rev-parse", lost)
    forgotten(world, repo)
    spoil(packs[commit])
    fetches_bounded(world)
    (code, out), fetched = asked(world, repo, *asks)
    assert of_git(world.root / "trace.txt") == [], f"{fetched} fetches, exit {code}: {out[:300]}"
    assert code in (1, 2), f"exit {code}: {out[:300]}"


@pytest.mark.parametrize("clone", ["whole", "partial"])
@pytest.mark.parametrize("lost", ["HEAD", "HEAD~1"])
def test_a_revision_past_a_damaged_commit_gets_the_line_that_repairs_it(world, lost, clone):
    # refs: AC-draft-5017b5-1
    """The commit asked for is whole: to say that `HEAD~2` names none would be false."""
    source, asks = hiding_fixture(world), (("check", "--tree", "HEAD~2"),)
    if clone == "whole":
        repo = whole_clone(world, source, "lossy")
        commit = world.git(repo, "rev-parse", lost)
        pack = one_pack(world, repo)
    else:
        repo = partial_clone(world, source, "lossy", "blob:none")
        commit = world.git(repo, "rev-parse", lost)
        pack = alone(world, repo)[commit]
    wanted = ask(world, repo, asks)
    forgotten(world, repo)
    object_damaged(world, repo, pack, commit) if clone == "whole" else spoilt_end(pack)
    refused = ask(world, repo, asks)
    error = egit(refused[asks[0]])
    assert error is not None, refused
    repaired(world, repo, error["next"])
    assert ask(world, repo, asks) == wanted
