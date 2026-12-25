"""Work that git writes again in a team whose remote lacks a Ledger that nobody started (ADR-22.2.5, ADR-6.2): a number
landed after the declaration of its Registry, and a fetch says that the Ledger does not exist yet. The clone's engine made
that fetch for `tessr check`, which judged the files; the hooks of git judge the same tree by the same rule."""

from __future__ import annotations

import pytest

from support.rewritten import (BEFORE, CITING, CONFIGURATION, DEC_1, DEC_2, NOTES, REGISTRIES, SCOPE, SETTLE, SHIFTED,
                               STAGED, Desk, anchor, choice, desk, either, left, moved)
from support.unfetched import declared
from support.world import World

SPEC = "docs/specs/SPEC-1.md"


def _one_missing(world: World) -> Desk:
    """`desk`, whose `main` declares a second Registry and holds its first number."""
    here = desk(world)
    here.land({CONFIGURATION: here.read(CONFIGURATION) + declared("specs", "SPEC")},
              {SPEC: "# SPEC-1 — Berth\n\nA text.\n"})
    return here


def _none_started(world: World) -> Desk:
    """A team that never ran the convergence: the remote holds the documents and no Ledger."""
    repo = world.repo("team/repo")
    world.write_config(repo, REGISTRIES, remote="origin")
    world.commit_all(repo, "the registries")
    remote = world.bare("team/origin.git")
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.record_default(repo, remote)
    here = Desk(world, repo, remote)
    here.land({DEC_1: BEFORE, DEC_2: SCOPE})
    hooked = here.tessr("setup", "hooks")
    assert hooked.code == 0, hooked.out + hooked.err
    assert here.must("for-each-ref", "refs/tessera/alloc/") == "", "the premise: no Ledger anywhere"
    return here


def _checked(here: Desk) -> None:
    """The user's own check, whose fetch tells the engine what the remote holds."""
    checked = here.tessr("check")
    assert checked.code == 0 and "✓ 0 findings" in checked.out, checked.out + checked.err


UNREPAIRED = pytest.mark.xfail(strict=True, raises=AssertionError, reason="the reads of /v1/rewritten do not take the "
                               "engine's last fetch for an answer: the hook says to fetch a Ledger that does not exist")
TEAMS = [pytest.param(_one_missing, id="one missing"), pytest.param(_none_started, id="none started", marks=UNREPAIRED)]


@pytest.mark.parametrize("team", TEAMS)
def test_a_rebase_is_judged_where_a_fetch_showed_that_the_ledger_does_not_exist(world, team):
    # refs: AC-draft-0b0003-2, ADR-22.2.5, ADR-26.2.18
    here = team(world)
    old = here.topic({NOTES: CITING})
    here.land({DEC_1: SHIFTED})
    _checked(here)
    assert here.said("rebase", "main") == [moved("rebase", old), either(old), anchor(),
                                           f"tessr: the rebase is made, and {SETTLE}"]


@pytest.mark.parametrize("team", TEAMS)
def test_a_squash_is_judged_where_a_fetch_showed_that_the_ledger_does_not_exist(world, team):
    # refs: AC-draft-0b0003-1, ADR-22.2.5, ADR-26.2.18
    here = team(world)
    old = here.topic({NOTES: CITING})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    _checked(here)
    assert here.said("merge", "--squash", "topic") == [moved("squash", old), either(None), anchor(), STAGED]


@pytest.mark.parametrize("team", [_one_missing, _none_started], ids=["one missing", "none started"])
def test_a_commit_after_a_reset_is_told_what_it_moved_there(world, team):
    # refs: AC-draft-0b0003-3, ADR-22.2.5, ADR-6.2
    """The commit hook's own fetch shows it, with no check before."""
    here = team(world)
    old = here.topic({NOTES: CITING})
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    said = here.said("commit", "-m", "again")
    assert [line for line in (left(old), choice()) if line not in said] == [], said
