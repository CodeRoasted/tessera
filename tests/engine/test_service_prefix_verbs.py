"""The verbs a `next:` names under a prefix change (AC-draft-afeeb4-2, ADR-5.2, ADR-6.2): each takes the prefix that
the tree `check` read gives the Registry, and `sync` writes what its plan lists."""

from __future__ import annotations

import re

import pytest

from support.landed import land, ran
from support.prefixes import (EDITED, MOVED, MOVES, ONE, PLAN, REPLACED, REWRITTEN, TWO, commit, drafted, green, judged,
                              prefix, prefixed, read, verdicts)
from support.world import write_lf

CITED = "See DEC-1.2 here.\n"
PLACE = f"{PLAN}:1:5"
FORMER = "DEC is a former prefix of registry dec: tessr "


def changed(world, now: str | None = None, plan: str = CITED):
    """The fixture, `DEC-1` made `now` in a commit of its own, and `dec` then given `LAW`, uncommitted."""
    repo = prefixed(world, plan)
    if now is not None:
        land(world, repo, {ONE: now}, "Restructure")
    prefix(repo, "dec", "LAW")
    return repo


def lines(repo, kind: str) -> list[str]:
    """The lines of `kind` the Moves file holds."""
    held = read(repo, MOVES) if (repo / MOVES).is_file() else ""
    return [line for line in held.splitlines() if line.startswith(kind + "\t")]


def test_renumber_takes_the_declared_prefix_and_leads_out(world):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    repo = changed(world, EDITED)
    ran(world.tessr(repo, "fix", "renumber", "--plan", "LAW-1.2=LAW-1.3"))
    ran(world.tessr(repo, "fix", "renumber", "LAW-1.2=LAW-1.3"))
    assert read(repo) == "See LAW-1.3 here.\n"
    assert [line.split("\t")[1:4:2] for line in lines(repo, "section")] == [["LAW-1.2", "LAW-1.3"]]
    green(world, repo)


def test_confirm_takes_the_declared_prefix_and_leads_out(world):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    repo = changed(world, REPLACED)
    ran(world.tessr(repo, "fix", "confirm", "--plan", "LAW-1.2"))
    ran(world.tessr(repo, "fix", "confirm", "LAW-1.2"))
    assert [line.split("\t")[1] for line in lines(repo, "confirm")] == ["LAW-1.2"]
    assert verdicts(world, repo) == [("E-CITE-STALE", PLACE, ("LAW-1.2",))]
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See LAW-1.2 here.\n"
    green(world, repo)


@pytest.mark.parametrize("verb, typed, whole", [("renumber", "DEC-1.2=LAW-1.3", "LAW-1.2=LAW-1.3"),
                                                ("confirm", "DEC-1.2", "LAW-1.2")])
def test_a_former_prefix_is_refused_with_the_whole_command(world, verb, typed, whole):
    # refs: AC-draft-afeeb4-2, ADR-5.2
    repo = changed(world, EDITED)
    refused = world.tessr(repo, "fix", verb, "--plan", typed, "--json")
    error = refused.error()
    error = error[0] if isinstance(error, list) else error
    assert (refused.code, error["code"], error["next"]) == (
        1, "E-RESOLVE-ADDRESS", f"{FORMER}fix {verb} --plan {whole}")


def test_relink_reads_the_tree_s_prefix(world):
    # refs: AC-draft-afeeb4-2, ADR-5.2
    repo = prefixed(world, CITED)
    world.git(repo, "rm", "-q", ONE)
    land(world, repo, {"docs/dec/one.md": REWRITTEN}, "Move and rewrite")
    prefix(repo, "dec", "LAW")
    old = world.tessr(repo, "relink", "DEC-1", "docs/dec/one.md", "--json")
    assert (old.code, old.error()["next"]) == (1, f"{FORMER}relink LAW-1 docs/dec/one.md")
    assert lines(repo, "relink") == []
    ran(world.tessr(repo, "relink", "LAW-1", "docs/dec/one.md"))
    assert [line.split("\t")[1] for line in lines(repo, "relink")] == ["LAW-1"]
    assert "E-ENTRY-UNBOUND" not in [each.code for each in judged(world, repo)]


@pytest.mark.parametrize("how", [("--force",), ("--by", "LAW-2")], ids=["force", "by"])
def test_retire_reads_the_tree_s_prefix(world, how):
    # refs: AC-draft-afeeb4-2, ADR-5.2
    repo = changed(world, plan="Of nothing.\n")
    old = world.tessr(repo, "retire", "DEC-1", *how, "--json")
    assert (old.code, old.error()["next"]) == (1, f"{FORMER}retire LAW-1 {' '.join(how)}")
    ran(world.tessr(repo, "retire", "LAW-1", *how))
    assert [line.split("\t")[1] for line in lines(repo, "retire")] == ["LAW-1"]


def test_an_act_done_now_reads_the_default_branch_s_prefix(world):
    # refs: AC-draft-afeeb4-2, ADR-5.2
    repo = changed(world, plan="Of nothing.\n")
    refused = world.tessr(repo, "retire", "LAW-2", "--force", "--now", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-RESOLVE-ADDRESS")
    ran(world.tessr(repo, "retire", "DEC-2", "--force", "--now"))


def test_sync_never_hides_a_replaced_section(world):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    repo = changed(world, REPLACED, CITED + "\nSee DEC-1.\n")
    for _ in range(2):
        world.tessr(repo, "sync")
        assert read(repo) == CITED + "\nSee LAW-1.\n"
        assert verdicts(world, repo) == [("E-CITE-IDENTITY", PLACE, ())]


def listed(answer: dict) -> list[tuple[str, int, str, str]]:
    """The rewrites of stale Citations that a `sync` answer holds, in place order, as the plan and the act both list
    them."""
    return sorted((each["path"], each["line"], each["from"], each["to"]) for each in answer["stale"])


@pytest.mark.parametrize("landed", [False, True], ids=["uncommitted", "committed"])
def test_the_plan_lists_what_sync_rewrites(world, landed):
    # refs: AC-draft-afeeb4-2, ADR-2.2
    """A moved section, a standing one, a replaced one and an Entry whole, a draft of the Registry beside them."""
    repo = prefixed(world, "See DEC-1.2.\n\nSee DEC-1.1.\n\nSee DEC-2.\n")
    land(world, repo, {ONE: MOVED})
    world.git(repo, "switch", "-q", "-c", "work")
    drafted(world, repo, "note", "Beside")
    prefix(repo, "dec", "LAW")
    if landed:
        commit(world, repo)
    planned = listed(ran(world.tessr(repo, "sync", "--plan", "--json")).json())
    done = listed(ran(world.tessr(repo, "sync", "--json")).json())
    assert read(repo) == "See LAW-1.3.\n\nSee LAW-1.1.\n\nSee LAW-2.\n"
    assert planned == done == [(PLAN, 1, "DEC-1.2", "LAW-1.3"), (PLAN, 3, "DEC-1.1", "LAW-1.1"),
                               (PLAN, 5, "DEC-2", "LAW-2")]
    green(world, repo)


@pytest.mark.parametrize("draft", [False, True], ids=["alone", "with a draft"])
def test_sync_writes_nothing_in_a_refused_prefix(world, draft):
    # refs: AC-draft-afeeb4-1, ADR-1.2
    """`note` gives up `NOTE` for `MEMO` and `dec` takes it: `sync` writes `MEMO-1`, and leaves each token of `dec`."""
    text = "See DEC-1.\n\nSee NOTE-1.\n"
    repo = prefixed(world, text)
    world.git(repo, "switch", "-q", "-c", "work")
    if draft:
        text += f"\nSee {drafted(world, repo, 'dec', 'Third')}.\n"
        write_lf(repo / PLAN, text)
        commit(world, repo)
    prefix(repo, "note", "MEMO")
    prefix(repo, "dec", "NOTE")
    planned = world.tessr(repo, "sync", "--plan", "--json").json()
    assert listed(planned) == [(PLAN, 3, "NOTE-1", "MEMO-1")]
    for _ in range(2):
        world.tessr(repo, "sync")
        assert read(repo) == text.replace("NOTE-1", "MEMO-1")
    held = "".join(path.read_text("utf-8") for path in (repo / "docs/dec").iterdir())
    assert not re.search(r"\bNOTE-", held + read(repo)), held
    waiting = [each for each in judged(world, repo) if each.code == "E-CITE-STALE"]
    assert waiting and [each.rewrites for each in waiting] == [()] * len(waiting)
    assert (repo / TWO).is_file()
