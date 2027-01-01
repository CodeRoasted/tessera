"""Names that change hands over a landing that no `tessr sync` has recorded, and over names that the Ledger records for
two entries (AC-28, ADR-5.2). Each printed line is followed through its landing and `tessr sync` to id, path and title."""

from __future__ import annotations

import re

import pytest

from support.exchanged import (ENDS, SHIFT, Names, actions, at, new_name, new_text, own, plan, relink, relinks,
                               unnumbered, with_its_lines)

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"


# -- a landing that sync has not recorded ----------------------------------------------------------------------------

@pytest.mark.parametrize("edited", [False, True], ids=["moved", "moved-then-edited"])
def test_the_name_that_main_freed_is_taken_and_both_lines_land(world, edited):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.on_main(lambda: names.renamed([("other", "third")]))
    if edited:
        names.on_main(lambda: names.append("third"))
    names.renamed([("old", "other")])
    lines = names.lines()
    assert {key: lines.get(key) for key in ((UNBOUND, at("old")), (UNBOUND, at("other")))} == {
        (UNBOUND, at("old")): relink(5, "other"), (UNBOUND, at("other")): relink(6, "third")}
    assert set(lines.values()) == {*relinks("shift")}
    for line in relinks("shift"):
        names.run(line)
    assert names.errors() == []
    names.commit("the lines")
    names.lands("squash", ENDS["shift"])


def landed_unrecorded(world) -> Names:
    """`main` holds a shift with its two lines, `work` restarted there."""
    names = with_its_lines(world, "shift")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work")
    assert len(names.moves()) == 2, "the premise: no sync has recorded the lines"
    return names


@pytest.mark.parametrize("route", ["edited", "deleted"])
def test_the_displaced_document_moved_again_takes_the_last_name(world, route):
    # refs: AC-28, ADR-5.2
    names = landed_unrecorded(world)
    names.renamed([("third", "fourth")])
    assert names.errors() != []
    rewritten = [line.replace(at("third"), at("fourth")) for line in names.moves()]
    names.write(".tessera/moves", "".join(f"{line}\n" for line in rewritten if route == "edited" or "DEC-6" not in line))
    names.git("add", "-A")
    if route == "deleted":
        assert relink(6, "fourth") in names.lines().values()
        names.run(relink(6, "fourth"))
    ends = own(_5="other", _6="fourth")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("moved again")
    names.lands("squash", ends)


@pytest.mark.parametrize("route", ["renamed", "recorded"])
def test_a_new_page_at_a_name_whose_lines_are_not_recorded_waits_for_the_sync_or_takes_another(world, route):
    # refs: AC-28, ADR-5.2
    names = landed_unrecorded(world)
    names.holds({"old": new_text("Arrivals")})
    line = new_name("old")
    assert names.lines() == dict.fromkeys(((UNBOUND, at("old")), (UNBOUND, at("other")), (UNREGISTERED, at("third"))),
                                          line)
    page = "old"
    if route == "renamed":
        page = "fourth"
        names.run(actions(line, at(page))[0][0])
    else:
        names.service.sync()
        names.git("add", "-A")
    assert names.lines() == {(UNREGISTERED, at(page)): unnumbered(page)}
    names.run(plan(page))
    ends = {**ENDS["shift"], "DEC-7": (at(page), "Arrivals")}
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("adopted")
    names.lands("squash", ends)


# -- a name used again -----------------------------------------------------------------------------------------------

def freed(world, by: str) -> tuple[Names, dict[str, tuple[str, str]]]:
    """`old.md` left by a move or a shift that `main` landed and recorded; where DEC-5 and DEC-6 then are."""
    names = Names(world)
    names.renamed([("old", "fourth")] if by == "move" else SHIFT)
    if by == "shift":
        for line in relinks("shift"):
            names.run(line)
    names.commit("old.md left")
    ends = own(_5="fourth", _6="other") if by == "move" else ENDS["shift"]
    names.lands("squash", ends)
    return names, ends


def puts_at(path: str, line: str) -> bool:
    """Whether a command of `line` puts a document at `path`: a move or a relink to it, or a restore of it."""
    return bool(re.search(rf"(git mv \S+|tessr relink \S+|git checkout [^;]*--(?: \S+)*) {re.escape(path)}(?![^\s;,&])", line))


@pytest.mark.parametrize("by", ["move", "shift"])
def test_a_page_adopted_at_a_freed_name_leaves_every_other_branch_in_peace(world, by):
    # refs: AC-28, ADR-5.2
    names, ends = freed(world, by)
    names.holds({"old": new_text("Arrivals")})
    assert names.lines() == {(UNREGISTERED, at("old")): unnumbered("old")}
    names.run(plan("old"))
    assert names.errors() == []
    names.commit("a page at the freed name")
    names.git("checkout", "-q", "-b", "beside", "main")
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a colleague's commit")
    names.git("rm", "-q", at("other"))
    for tree in ("default", "HEAD", "staged"):
        printed = [error["next"] for error in names.errors(tree)]
        printed += [end[1] for end in names.ends(5, 6, 7, tree=tree).values()]
        assert not [line for line in printed if puts_at(at("old"), line)], tree
        assert tree == "staged" or names.ends(5, 6, tree=tree) == ends
    names.git("checkout", "-q", "HEAD", "--", at("other"))
    names.git("checkout", "-q", "work")
    names.lands("squash", {**ends, "DEC-7": (at("old"), "Arrivals")})


def test_a_page_at_a_freed_name_shifted_with_no_check_gets_its_own_line(world):
    # refs: AC-28, ADR-5.2
    names, _ = freed(world, "move")
    names.holds({"old": new_text("Arrivals")})
    names.run(plan("old"))
    names.commit("a page at the freed name")
    names.lands("squash", {**own(_5="fourth", _6="other"), "DEC-7": (at("old"), "Arrivals")})
    names.on_main(lambda: names.renamed(SHIFT))
    settles(names, {6: "third", 7: "other"},
            {**own(_5="fourth", _6="third"), "DEC-7": (at("other"), "Arrivals")})


def settles(names: Names, moved: dict[int, str], ends: dict[str, tuple[str, str]]) -> None:
    """`main` landed a shift with no check: exactly one line for each number of `moved`, on `main` and on a branch from
    it, and they land each number on its own document."""
    expected = {relink(number, name) for number, name in moved.items()}
    lines = names.lines("default")
    assert {line for (code, _), line in lines.items() if code == UNBOUND} == expected
    assert set(lines.values()) == expected
    assert set(names.lines().values()) == expected
    for line in sorted(expected):
        names.run(line)
    assert (names.errors(), names.ends(*(int(entry[4:]) for entry in ends))) == ([], ends)
    names.commit("the lines")
    names.lands("squash", ends)


SECONDS = {
    "shift-then-on": ("shift", [("third", "fourth"), ("other", "third")], own(_5="third", _6="fourth")),
    "shift-then-back": ("shift", [("other", "old"), ("third", "other")], own(_5="old", _6="other")),
    "exchange-then-shift-on": ("exchange", SHIFT, own(_5="third", _6="other")),
    "exchange-then-shift-of-the-other": ("exchange", [("old", "third"), ("other", "old")], own(_5="old", _6="third")),
    "turn-then-shift": ("turn", [("last", "fifth"), ("other", "last")], own(_5="last", _6="fifth", _7="old"))}


@pytest.mark.parametrize("second, commits, edited", [
    *((second, 1, False) for second in SECONDS), ("shift-then-on", 2, False), ("shift-then-on", 1, True),
    ("shift-then-back", 1, True)])
def test_a_second_shift_over_recorded_names_gets_its_own_lines(world, second, commits, edited):
    # refs: AC-28, ADR-5.2
    first, renames, ends = SECONDS[second]
    names = with_its_lines(world, first)
    names.lands("squash", ENDS[first])
    if edited:
        names.on_main(lambda: [names.append(path) for path, _ in ENDS[first].values()])
    names.on_main(lambda: names.renamed(renames, commits))
    moved = {int(entry[4:]): path for entry, (path, _) in ends.items() if ENDS[first][entry][0] != path}
    settles(names, moved, ends)
