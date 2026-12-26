"""A number of the Global registry written where its Ledger is not in the clone: the rows only count, so nothing names a name
for it, in any tree, by `check`, the commit hook or `fix`. `WORD-1` is the count of `Keel`, whose number is another's."""

from __future__ import annotations

import pytest

from support import countednames as names
from support.unfetched import FETCH, Traced, ok
from support.world import write_lf

WORDS = "write the words you mean: a name is never cited by a number"
TREES = {"worktree": "staged", "staged": "staged", "HEAD": "committed", "default": "landed"}
"""How far the text went, by the tree that is judged."""
HOOK = ("system", "pre-commit")
NEXTS = {"offline": FETCH, "fork": names.EXPLAIN, "local": names.EXPLAIN, "unlanded": names.UNLANDED}
"""The `next:` of the notice beside a count, by the clone that counts."""
PLACES = list(NEXTS)


def refusals(result) -> list[tuple[str, str]]:
    """The error line and the `next:` of each finding of `n.md`."""
    lines = (result.out + result.err).splitlines()
    return [(line, lines[at + 1]) for at, line in enumerate(lines) if "error[E-CITE-NAME-NUMBER]: n.md:" in line]


JUDGED = [(place, argv) for place in PLACES for argv in (*(("check", "--tree", tree) for tree in TREES), HOOK)
          if (place, argv[-1]) != ("unlanded", "default")]
"""Every tree in every place, but the Default branch's where it declares no name."""


@pytest.mark.parametrize("place, argv", JUDGED, ids=lambda value: value if isinstance(value, str) else value[-1])
def test_the_finding_names_no_name_for_a_number_that_only_counts(world, place, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-23.2.10
    me = names.numbered(world, place, TREES.get(argv[-1], "staged"))
    traced = Traced(world)
    with traced.count() as fetched:
        judged = world.tessr(me, *argv)
    found = refusals(judged)
    assert judged.code == 1 and [line.split(": ")[2] for line, _ in found] == ["n.md:1:5", "n.md:3:5"], judged
    assert [following for _, following in found] == [f"  next: {WORDS}"] * 2, found
    assert all("expected the words you mean, found WORD-" in line and "Keel" not in line for line, _ in found), found
    if argv in (HOOK, ("check", "--tree", "staged")):
        assert fetched == [0], fetched


@pytest.mark.parametrize("place, fetched, following", [
    ("offline", False, FETCH), ("fork", False, FETCH), ("fork", True, names.EXPLAIN), ("local", False, names.EXPLAIN),
    ("unlanded", False, names.UNLANDED)], ids=["offline", "fork", "fork-fetched", "local", "unlanded"])
def test_fix_writes_no_name_in_its_place(world, place, fetched, following):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-23.2.10
    """The plan prints the full stamp, which holds a count; the act prints no number. `fix` fetches nothing, so only a
    fetch made before it tells a fork from a clone that is offline."""
    me = names.numbered(world, place)
    if fetched:
        ok(world.tessr(me, "system", "fetch"))
    plan, act = world.tessr(me, "fix", "--plan"), world.tessr(me, "fix")
    assert "adopted WORD-1" in plan.out and "Keel" not in plan.out + act.out, (plan, act)
    assert names.notices(plan) == names.noticed(names.COUNTED, following), plan
    assert names.numbers(act.out + act.err) == set() and names.notices(act) == [], act
    assert (me / "n.md").read_text("utf-8") == names.NUMBERED


@pytest.mark.parametrize("place", PLACES)
def test_the_full_stamp_of_check_says_that_its_number_is_a_count(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    judged = world.tessr(names.numbered(world, place), "check", "--verbose")
    assert "adopted WORD-1" in judged.out, judged
    assert names.notices(judged).count(*names.noticed(names.COUNTED, NEXTS[place])) == 1, judged


def test_with_the_ledger_the_finding_names_the_name(world):
    # refs: AC-draft-636865-1, ADR-23.2.10
    """The control, at the number of `Keel`; `WORD-1`, whose row left, stands for none."""
    me = names.clone_of(world, "pulled")
    ok(world.tessr(me, "system", "fetch"))
    write_lf(me / "n.md", "See WORD-1 there.\n\nSee WORD-2 too.\n")
    world.git(me, "add", "n.md")
    judged = world.tessr(me, "check")
    assert [following for _, following in refusals(judged)] == [f"  next: {WORDS}", "  next: write the name Keel in its place"]
