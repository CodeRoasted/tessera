"""AC-275: a sync or a validation killed after it wrote a final file and before it deleted the draft file goes on at the
next run, and gives no other number (ADR-2.2). The remote is a local bare repository.

The engine kills itself, once, at the first removal or rename of the draft file: the final file, written before it, then
stands beside the draft."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.view import ok
from support.world import SRC, Result, path_first, write_sitecustomize
from support.world import write_lf as _write_lf

DEC = "refs/tessera/alloc/dec"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
KILLED = '''
import os as _os, sys as _sys
if "tessr.engine.engine" in _sys.orig_argv:
    _guard = {guard!r}

    def _killed(name):
        real = getattr(_os, name)

        def call(path, *args, **kwargs):
            if _os.path.basename(_os.fspath(path)) == {draft!r} and not _os.path.exists(_guard):
                with open(_guard, "w") as told:
                    told.write(" ".join(sorted(_os.listdir({folder!r}))))
                _os._exit(9)
            return real(path, *args, **kwargs)
        return call

    for _name in ("unlink", "remove", "rename", "replace"):
        setattr(_os, _name, _killed(_name))
'''


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def digest(world, repo: Path) -> str:
    return re.search(r"^digest:? ([0-9a-f]{16})$", ok(world.tessr(repo, "draft", "stop", "--plan"), "plan").out, re.M)[1]


def act(world, repo: Path, how: str, env: dict[str, str] | None = None) -> Result:
    argv = ("sync",) if how == "sync" else ("draft", "stop", "--digest", digest(world, repo))
    world.tessr(repo, "system", "engine", "stop")
    return world.tessr(repo, *argv, env=env)


def killed(world, how: str) -> tuple[Path, Path, str]:
    """The remote, the clone and the draft's id, once `how` was killed with both files on the disk."""
    remote = world.seeded_remote(REGISTRIES, {"README.md": "Nothing.\n"})
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    world.git(clone, "switch", "-qc", "work")
    if how == "validation":
        ok(world.tessr(clone, "draft", "start"), "draft start")
    draft = ok(world.tessr(clone, "mint", "dec", "Cache reads", "--provisional", "--json"), "a draft").json()["id"]
    write_lf(clone / "notes/a.md", f"See {draft}.\n")
    world.commit_all(clone, "a draft")
    shim, guard = world.root / "killing", world.root / "killed"
    write_sitecustomize(shim, KILLED.format(guard=str(guard), draft=f"{draft}.md", folder=str(clone / "docs/dec")))
    act(world, clone, how, env={"PYTHONPATH": path_first(shim, str(SRC))})
    assert guard.is_file(), "the premise: the run reached the removal of the draft file"
    assert guard.read_text("utf-8").split() == ["DEC-1.md", f"{draft}.md"], "the premise: the final file was written first"
    world.tessr(clone, "system", "engine", "stop")
    return remote, clone, draft


@pytest.mark.parametrize("how", ["sync", "validation"])
def test_a_run_killed_between_its_two_files_goes_on_at_the_next_run(world, how):
    # refs: AC-275
    remote, clone, draft = killed(world, how)
    head = world.git(remote, "rev-parse", DEC)
    ok(act(world, clone, how), "the next run")
    assert [path.name for path in (clone / "docs/dec").iterdir()] == ["DEC-1.md"]
    assert (clone / "docs/dec/DEC-1.md").read_text("utf-8").startswith("# DEC-1 — Cache reads\n")
    assert (clone / "notes/a.md").read_text("utf-8") == "See DEC-1.\n"
    assert world.git(remote, "rev-parse", DEC) == head, "the next run gave another number"


def test_a_final_file_that_differs_by_one_line_is_another_file(world):
    # refs: AC-275
    remote, clone, draft = killed(world, "sync")
    final = clone / "docs/dec/DEC-1.md"
    write_lf(final, final.read_text("utf-8") + "One more line.\n")
    before, head = final.read_bytes(), world.git(remote, "rev-parse", DEC)
    said = world.tessr(clone, "sync", "--json")
    assert said.code == 1 and "E-SYNC-CONFLICT" in json.dumps(said.error()), said.out + said.err
    assert final.read_bytes() == before and (clone / f"docs/dec/{draft}.md").is_file()
    assert world.git(remote, "rev-parse", DEC) == head
