"""`tessr check` and the commit hook in a clone whose `git pull` left the Ledger of the Global registry behind, where a
bound name, `Vault`, lost its row: the files alone do not show it, so `check` fetches, or says that it could not."""

from __future__ import annotations

import pytest

from support import countednames as names
from support.unfetched import FETCH, Traced, ok
from support.world import write_lf

TREES = pytest.mark.parametrize("tree", ["worktree", "HEAD", "default"])


@TREES
def test_check_fetches_once_and_finds_the_bound_name_that_lost_its_row(world, tree):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-26.2.8
    me = names.clone_of(world, "pulled")
    traced = Traced(world)
    with traced.count() as fetched:
        checked = world.tessr(me, "check", "--tree", tree)
    unbound = [line for line in checked.err.splitlines() if "error[E-NAME-UNBOUND]" in line]
    assert checked.code == 1 and len(unbound) == 1 and '"Vault"' in unbound[0], checked
    assert fetched == [1] and names.holds_the_ledger(world, me) and names.notices(checked) == []


@TREES
def test_offline_check_judges_the_files_alone_and_says_so_once(world, tree):
    # refs: AC-draft-636865-1, ADR-23.2.6, AC-2
    checked = ok(world.tessr(names.offline(world), "check", "--tree", tree))
    assert names.notices(checked) == names.noticed(names.FILES_ALONE, FETCH), checked
    assert names.FILES_ALONE in checked.err.splitlines(), checked.err


@pytest.mark.parametrize("in_reach", [True, False], ids=["online", "offline"])
@pytest.mark.parametrize("argv", [("system", "pre-commit"), ("check", "--tree", "staged")], ids=["hook", "by-hand"])
def test_the_staged_tree_passes_fetches_nothing_and_says_nothing(world, argv, in_reach):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-26.2.8, UGD-7.1.8.1
    me = names.clone_of(world, "pulled") if in_reach else names.offline(world)
    write_lf(me / "NOTES.md", "The tide is out.\n")
    world.git(me, "add", "NOTES.md")
    traced = Traced(world)
    with traced.count() as fetched:
        judged = ok(world.tessr(me, *argv))
        coded = ok(world.tessr(me, *argv, "--json")).json() if argv[0] == "check" else None
    assert fetched == [0] and names.notices(judged) == [], judged
    assert not names.holds_the_ledger(world, me)
    assert coded is None or coded.get("missing") == names.MISSING, coded
