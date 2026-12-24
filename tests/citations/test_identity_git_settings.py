"""A verdict is a function of the repository, never of a user's git settings (ADR-6): the same commit, judged from an
empty index in two clones that differ by one setting."""

from __future__ import annotations

import shutil

import pytest

from support.landed import FILES, ONE, findings, land, landed_repo
from support.world import index_root

CITING = "notes.md"
SETTINGS = ["log.diffMerges=off", "log.showSignature=true", "diff.renames=false", "diff.noprefix=true",
            "log.showRoot=false", "blame.ignoreRevsFile=", "core.quotePath=false", "diff.algorithm=patience"]


@pytest.mark.parametrize("setting", SETTINGS)
def test_a_merge_that_rewrites_a_citation_is_judged_alike_under_any_git_setting(world, setting):
    # refs: ADR-6.3
    repo = landed_repo(world)
    land(world, repo, {CITING: "Cites DEC-1.2.\n"})
    land(world, repo, {ONE: FILES[ONE].replace("## 2. Second", "## 2. Fresh").replace("Text two", "Other text")})
    name, _, value = setting.partition("=")
    world.git(repo, "config", name, value)
    before = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert findings(before) == [("E-CITE-IDENTITY", f"{CITING}:1:7")], before.out
    world.git(repo, "checkout", "-q", "-b", "side")
    (repo / "other.txt").write_bytes(b"other\n")
    world.commit_all(repo, "side")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "side")
    (repo / CITING).write_bytes(b"Cites DEC-1.2, read again.\n")
    world.commit_all(repo, "a merge that writes the citing line again")
    warm = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    world.tessr(repo, "system", "engine", "stop")
    shutil.rmtree(index_root(repo))
    cold = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert findings(cold) == [], cold.out
    assert findings(warm) == [], f"the index built under {setting} keeps a verdict the commit does not give"
