"""A section move recorded in the tree's moves file (ADR-6.2), read by a branch that cites the old Address and merges
the change: the Citation is `E-CITE-STALE` with its exact fix, whether the Entry's file kept its path or moved too."""

from __future__ import annotations

import pytest

from support.landed import DEC, FILES, HEAD, ONE, land, landed_repo, ran

MOVED = "docs/dec/DEC-1-renamed.md"
REWRITTEN = ("# One, rewritten\n\n## 1. First\n\nAll new.\n\n## 2. Fresh\n\nNew.\n\n"
             "## 3. Second, longer\n\nText two, edited.\n")
TEMPLATE = 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n'
OLD, NEW = "DEC-1.2", "DEC-1.3"


@pytest.mark.parametrize("moved", [pytest.param(False, id="file kept"), pytest.param(True, id="file moved")])
def test_a_recorded_section_move_gives_its_exact_fix_on_a_later_branch(world, moved):
    # refs: ADR-6.2
    first = "docs/dec/DEC-1-one.md"
    repo = landed_repo(world, HEAD + DEC.replace('path = "docs/dec"\n', TEMPLATE),
                       {first: FILES[ONE], "main.md": f"Main cites {OLD}.\n"})
    world.git(repo, "checkout", "-q", "-b", "side")
    (repo / "side.md").write_bytes(f"Side cites {OLD}.\n".encode())
    world.commit_all(repo, "side")
    world.git(repo, "checkout", "-q", "main")
    now = MOVED if moved else first
    if moved:
        world.git(repo, "rm", "-q", first)
    (repo / now).parent.mkdir(parents=True, exist_ok=True)
    (repo / now).write_bytes(REWRITTEN.encode())
    if moved:
        ran(world.tessr(repo, "relink", "DEC-1", now))
    world.tessr(repo, "fix", "renumber", f"{OLD}={NEW}")
    assert f"section\t{OLD}\tSecond\t{NEW}\t" in (repo / ".tessera/moves").read_text("utf-8")
    land(world, repo)
    ran(world.tessr(repo, "sync"))
    if world.git(repo, "status", "--porcelain"):
        land(world, repo)
    world.git(repo, "merge", "-q", "--no-verify", "-m", "merge", "side")
    judged = world.tessr(repo, "check", "--json")
    seen = [(error["code"], error["location"], error["expected"]) for error in judged.json()["errors"]]
    assert seen == [("E-CITE-STALE", "side.md:1:12", NEW)], judged.out
