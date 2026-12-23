"""Nothing but the engine's reads decides an answer (AC-601, *Nothing else decides an answer*): an engine given the kept
answers of another's reads, and neither the disk nor git, gives the same answers at another hour, under another
`PYTHONHASHSEED`, from an empty Derived index. An input that no test names is so found: the second engine asks for it.

The kept reads are the process's own, taken below the engine (`support.kept_replay`), so the test holds whatever module of
the engine makes them."""

from __future__ import annotations

import sys

import pytest

from support.kept import DEC_1, DEC_3, THREE, UNTRACKED_DEC_3, kept_clone
from support.kept_replay import kept_and_replayed
from support.scopes import names_fixture, spelled
from support.view import ok

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the git put first on PATH is a script that names its "
                                "interpreter")


def changed_and_untracked(world):
    """A clone with a changed document, an untracked one and both converted by a clean filter."""
    clone = kept_clone(world)
    clone.fetch_ledgers()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    clone.edit(DEC_1, "alpha", "omega")
    clone.git("config", "filter.spell.clean", "sed s/bravo/brave/")
    clone.write(".git/info/attributes", "*.md filter=spell\n")
    return clone.path, {**THREE, "refused": ("/v1/brief", {"term": "DEC-99", "tree": "worktree"}, None)}


def a_scope(world):
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    ask = lambda path, **body: (path, {"tree": "worktree", **body}, None)
    return scopes.priv, {"find": ask("/v1/find", words=["engine"]),
                         "hint": ask("/v1/hint", text=spelled("pub::@-1, @-1, State")),
                         "brief": ask("/v1/brief", term=spelled("@-1")),
                         "brief of a Scope's entry": ask("/v1/brief", term=spelled("pub::@-1"))}


@pytest.mark.parametrize("built", [changed_and_untracked, a_scope])
def test_the_kept_reads_alone_give_the_same_answers(world, built):
    # refs: AC-601
    clone, questions = built(world)
    world.stop_all()
    first, second, missing = kept_and_replayed(world, clone, questions)
    assert missing == [], "read to answer from the kept reads alone, and not read to answer from the disk"
    assert second == first
    proof, answers = first
    assert proof == "reread", "no state was kept, so none was made again"
    assert {status for name, (status, _) in answers.items() if name != "refused"} == {200}, answers
