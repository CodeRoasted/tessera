"""The session's fetch of a ledger that went back in time fetches nothing: the clone's view is as it was, and the hint
goes on saying that this clone never fetched (ADR-22.2.5)."""

from __future__ import annotations

import shutil
import time

from support.installed import CONFIGURATION, decision, edit, installed, land, ok
from support.world import WAIT_SECONDS

VIEW = "refs/tessera/fetched/older"


def test_a_ledger_older_than_the_one_this_clone_saw_is_not_what_the_hint_answers_from(world):
    # refs: ADR-22.2.5
    repo, remote = installed(world)
    decision(world, repo, "One")
    land(world, repo)
    older = world.root / "older.git"
    shutil.copytree(remote, older)
    decision(world, repo, "Two")
    land(world, repo)
    world.git(repo, "remote", "add", "older", str(older))
    edit(repo / CONFIGURATION, 'remote = "origin"', 'remote = "older"')
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "Another remote")
    world.git(repo, "push", "-q", "older", "main")
    world.git(repo, "fetch", "-q", "older")
    world.git(repo, "remote", "set-head", "older", "main")
    assert not world.git(repo, "for-each-ref", VIEW), "the clone never fetched the ledgers of this remote"
    ok(world, repo, "system", "hint", "--hook", "claude-code", "--session")
    log = repo / ".git/tessera/engine.log"
    deadline = time.monotonic() + WAIT_SECONDS
    while "E-ALLOC-REGRESSION" not in log.read_text("utf-8"):
        assert time.monotonic() < deadline, "the session's fetch met no regressed ledger"
        time.sleep(0.05)
    assert not world.git(repo, "for-each-ref", VIEW), "the refused ledger is the clone's view all the same"
    answer = ok(world, repo, "system", "hint", "see DEC-1", "--json").json()
    assert answer["partial_reason"] == "unfetched" and answer["items"] == [], answer
