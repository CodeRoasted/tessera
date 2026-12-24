"""A record of the Derived index that stops a read is made again, and nothing else is run twice (ADR-29.2.5): a whole and
wrong record, a defect in the read itself, and one in a mint after its grant."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.appending import APPEND
from support.hiding import hiding_fixture
from support.lacking import CHECKS, ask, ended, forgotten
from support.world import SRC, World, index_root, path_first, write_lf, write_sitecustomize

SAID = "the Derived index was deleted"
CHECK = CHECKS[2]
PLANTED = APPEND + """
from tessr.engine import service as _service
_real = _service.Service.{method}

def _planted(self, *args, **kwargs):
    _append({ran!r}, "ran\\n")
    if {after}:
        _real(self, *args, **kwargs)
    raise KeyError("planted")

_service.Service.{method} = _planted
"""
"""Each run of the engine's `method` is counted, and ends in a defect, the method run first where `after`."""


def said(repo: Path) -> int:
    """How many times the engine's log says that the index was deleted."""
    return (repo / ".git/tessera/engine.log").read_text("utf-8", "replace").count(SAID)


def runs(ran: Path) -> int:
    return len(ran.read_text("utf-8").splitlines()) if ran.exists() else 0


def planted(world: World, method: str, after: bool) -> tuple[dict[str, str], Path]:
    """The environment of an engine with the defect, and the file that counts the runs."""
    folder, ran = world.root / "planted", world.root / "ran"
    write_sitecustomize(folder, PLANTED.format(method=method, after=after, ran=str(ran)))
    return {"PYTHONPATH": path_first(folder, str(SRC))}, ran


def histories(repo: Path) -> list[Path]:
    """The records of a tip's first-parent history."""
    return sorted((index_root(repo) / "first-parents").glob("*.json"))


@pytest.mark.parametrize("at", [0, 1, 2, -1], ids=["the tip", "its parent", "the third", "the first commit"])
def test_a_wrong_id_in_a_kept_history_changes_no_answer(world, at):
    # refs: AC-draft-81b0f7-1
    """The record is whole, under its own key, and names a commit that no store holds."""
    repo = hiding_fixture(world)
    wanted = ask(world, repo, (CHECK,))
    ended(world, repo)
    kept = histories(repo)
    assert kept, "the check keeps no first-parent history: nothing to change"
    for path in kept:
        record = json.loads(path.read_text("utf-8"))
        record["value"][at] = "0123456789" * 4
        write_lf(path, json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    for path in index_root(repo).glob("*/*.json"):  # what an earlier check concluded from the history is not there
        if path.parent.name in ("attributions", "attribution-last", "timelines", "path-logs", "path-log-last"):
            path.unlink()
    before = said(repo)
    assert ask(world, repo, (CHECK,)) == wanted
    assert said(repo) - before == 1, "the wrong record stopped no read: the case proves nothing"
    assert ask(world, repo, (CHECK,)) == wanted
    assert said(repo) - before == 1


def test_a_read_whose_defect_is_its_own_runs_twice_then_once(world):
    # refs: AC-draft-81b0f7-1
    """The index did not cause it, so the next read of that engine leaves the index as it is."""
    repo = hiding_fixture(world)
    ask(world, repo, (CHECK,))
    ended(world, repo)
    env, ran = planted(world, "check", after=True)
    before = said(repo)
    first = world.tessr(repo, *CHECK, env=env)
    assert "E-ENGINE-INTERNAL" in first.out + first.err and first.code == 2, first
    assert (runs(ran), said(repo) - before) == (2, 1)
    kept = sorted(index_root(repo).glob("*/*.json"))
    assert kept, "the read wrote no record before its defect"
    second = world.tessr(repo, *CHECK, env=env)
    assert "E-ENGINE-INTERNAL" in second.out + second.err, second
    assert (runs(ran), said(repo) - before) == (3, 1)
    assert sorted(index_root(repo).glob("*/*.json")) == kept, "the index was deleted again"


@pytest.mark.parametrize("after", [False, True], ids=["before its grant", "after its grant"])
def test_a_mint_that_ends_in_a_defect_is_never_run_again(world, after):
    # refs: AC-draft-81b0f7-1
    """The index is deleted, for the reads that follow; the number is granted once, or not at all."""
    repo = hiding_fixture(world)
    ask(world, repo, (CHECK,))
    ended(world, repo)
    ledger = "refs/tessera/alloc/spec"
    granted = int(world.git(repo, "rev-list", "--count", ledger))
    env, ran = planted(world, "mint", after)
    before = said(repo)
    minted = world.tessr(repo, "mint", "spec", "Once", env=env)
    assert "E-ENGINE-INTERNAL" in minted.out + minted.err and minted.code == 2, minted
    assert (runs(ran), said(repo) - before) == (1, 1)
    assert int(world.git(repo, "rev-list", "--count", ledger)) - granted == int(after)
    ended(world, repo)
    forgotten(world, repo)
    status = world.tessr(repo, "status", "spec", "--json")
    assert status.code == 0, status


FAILING = """
import os as _os
from tessr.engine import service as _service
from tessr.foundation import environment as _environment
_real = _service.Service.check

def _failing(self, *args, **kwargs):
    if _os.path.exists({mark!r}):
        _os.unlink({mark!r})
        raise KeyError(_environment.caller().variables["API_TOKEN"])
    return _real(self, *args, **kwargs)

_service.Service.check = _failing
"""
"""A `check` that ends in a defect once, where the file `mark` stands; its exception holds a value of the caller's."""


def failing(world: World) -> tuple[dict[str, str], Path, str]:
    """The environment of a caller whose engine has that defect, `mark`, and the value."""
    folder, mark, value = world.root / "failing", world.root / "mark", "zqxvalue0of0a0caller"
    write_sitecustomize(folder, FAILING.format(mark=str(mark)))
    return {"PYTHONPATH": path_first(folder, str(SRC)), "API_TOKEN": value}, mark, value


def test_the_line_that_says_an_index_was_deleted_quotes_no_text_of_the_defect(world):
    # refs: AC-draft-6aa761-1
    """An exception's text can hold a value of the caller's environment, which no log may hold (ADR-3.2.2, "Secrets")."""
    repo = hiding_fixture(world)
    env, mark, value = failing(world)
    wanted = ask(world, repo, (CHECK,), env)
    before = said(repo)
    write_lf(mark, "")
    assert ask(world, repo, (CHECK,), env) == wanted
    assert not mark.exists() and said(repo) - before == 1, "the premise: the defect was met, and the log says so"
    assert value not in (repo / ".git/tessera/engine.log").read_text("utf-8", "replace")
