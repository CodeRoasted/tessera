"""A branch that is behind a move of `main` and moved files itself (AC-28, ADR-5.2): never locked in. Each history is
followed by its printed lines to a tree with no finding, landed and recorded, and no line offers a number the document
of another."""

from __future__ import annotations

import pytest

from support.exchanged import EXCHANGE, SHIFT, Names, answered, at, beside, new_text, offers, own, refused, relink

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"


def forked(world, numbers: tuple[int, ...] = (5, 6)) -> Names:
    """`side` forked from the first commit, and `work` still checked out."""
    names = Names(world, numbers=numbers)
    names.git("branch", "-q", "side")
    return names


def on_side(names: Names) -> None:
    """`side` taken as the branch at hand; `work` is its name from here on."""
    names.git("checkout", "-q", "side")
    names.git("checkout", "-q", "-B", "work")


@pytest.mark.parametrize("beside_it", [False, True], ids=["alone", "beside-a-retirement"])
def test_a_document_moved_on_both_sides_waits_for_the_merge_then_takes_the_name_kept(world, beside_it):
    # refs: AC-28, AC-30, ADR-5.2
    """The branch may also have retired DEC-6 and given its name to DEC-7's document."""
    names = forked(world, (5, 6, 7) if beside_it else (5, 6))
    names.on_main(lambda: [names.renamed([("old", "fourth")]), names.run(relink(5, "fourth"))])
    names.recorded()
    on_side(names)
    names.renamed([("old", "third")])
    if beside_it:
        names.service.retire("DEC-6", "", force=True)
        names.git("mv", "-f", at("last"), at("other"))
        names.git("add", "-A")
    assert names.lines()[UNREGISTERED, at("third")] == "git merge main"
    told = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert at("third") in [row["path"] for row in told["withheld"]], told
    names.commit("moved here")
    names.world.git(names.repo, "merge", "-q", "--no-commit", "--no-ff", "main", check=False)
    names.git("rm", "-q", "-f", "--ignore-unmatch", at("old"), at("fourth"))
    names.git("add", "-A")
    assert names.lines()[UNREGISTERED, at("third")] == relink(5, "third")
    names.run(relink(5, "third"))
    if beside_it:
        for line in [line for line in names.lines().values() if line == f"git mv {at('other')} {at('last')}"]:
            names.run(line)
        ends = own(_5="third", _7="last")
    else:
        ends = own(_5="third", _6="other")
    found = names.errors()
    assert (found, names.ends(*(int(entry[4:]) for entry in ends))) == ([], ends)
    names.commit("merged")
    names.lands("squash", ends)


@pytest.mark.parametrize("beside_it", [False, True], ids=["alone", "beside-a-retirement"])
@pytest.mark.parametrize("answer", ["in-the-merge", "once-committed"])
def test_a_document_moved_on_both_sides_and_edited_gets_a_choice_that_resolve_repeats(world, answer, beside_it):
    # refs: AC-28, AC-30, ADR-5.2
    """Its title alone says whose it is, so the merge is followed by a choice and by no line outright."""
    names = forked(world, (5, 6, 7) if beside_it else (5, 6))
    names.on_main(lambda: [names.renamed([("old", "fourth")]), names.run(relink(5, "fourth"))])
    names.recorded()
    on_side(names)
    names.renamed([("old", "third")])
    names.append("third")
    if beside_it:
        names.service.retire("DEC-6", "", force=True)
        names.git("mv", "-f", at("last"), at("other"))
    names.git("add", "-A")
    assert names.lines()[UNREGISTERED, at("third")] == "git merge main"
    names.commit("moved here, and edited")
    names.world.git(names.repo, "merge", "-q", "--no-commit", "--no-ff", "main", check=False)
    names.git("rm", "-q", "-f", "--ignore-unmatch", at("old"), at("fourth"))
    names.git("add", "-A")
    if answer == "once-committed":
        names.commit("merged")
    tree = "staged" if answer == "in-the-merge" else "HEAD"
    assert names.lines(tree)[UNREGISTERED, at("third")] == beside(5, None, "third")
    assert names.ends(5, tree=tree)["DEC-5"][1] == (
        f"if this tree holds the document under another name: {relink(5, 'third')}")
    names.run(relink(5, "third"))
    if beside_it:
        assert f"git mv {at('other')} {at('last')}" in names.lines().values()
        names.run(f"git mv {at('other')} {at('last')}")
    ends = own(_5="third", _7="last") if beside_it else own(_5="third", _6="other")
    assert (names.errors(), names.ends(*(int(entry[4:]) for entry in ends))) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


def test_a_document_put_back_where_main_moved_it_is_relinked_and_the_other_file_restored(world):
    # refs: AC-28, ADR-5.2
    names = forked(world, (5, 6, 7))
    names.on_main(lambda: names.renamed([("last", "fourth")]))
    on_side(names)
    names.git("mv", "-f", at("last"), at("other"))
    names.commit("one page put over another")
    names.run(f"git mv {at('other')} {at('fourth')}")
    assert relink(7, "fourth") in names.lines().values()
    names.run(relink(7, "fourth"))
    assert {error["location"] for error in names.errors()} == {at("other")}
    assert names.wrong_offers() == []
    names.run(f"git checkout main -- {at('other')}")
    ends = own(_5="old", _6="other", _7="fourth")
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("restored")
    names.lands("merge", ends)


def test_a_whole_shift_on_a_branch_that_lacks_the_move_of_main_merges_it(world):
    # refs: AC-28, ADR-5.2
    names = forked(world)
    names.on_main(lambda: [names.renamed([("other", "third")]), names.run(relink(6, "third"))])
    names.recorded()
    on_side(names)
    names.renamed(SHIFT)
    lines = names.lines()
    assert (lines[UNREGISTERED, at("other")], lines[UNBOUND, at("old")]) == ("git merge main",) * 2
    refusal = names.refusal(lambda: names.service.relink("DEC-5", at("other")))
    assert (refusal["code"], refusal["next"]) == ("E-RELINK-TARGET", "git merge main")
    names.commit("the shift")
    names.git("merge", "-q", "--no-edit", "main")
    for error in names.errors("HEAD"):
        assert (error["code"], error["location"]) == (UNBOUND, at("old")), error
        assert not offers(error["next"]) - {("DEC-5", "<its file>")}, error
        names.run(f"git checkout main -- {at('old')}")
    ends = own(_5="old" if (names.repo / at("old")).exists() else "other", _6="third")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("settled")
    names.lands("squash", ends)


def test_an_exchange_on_a_branch_that_lacks_a_new_page_of_main_gets_its_own_choices(world):
    # refs: AC-28, ADR-5.2
    names = forked(world)
    names.on_main(lambda: [names.renamed([("other", "fourth")]), names.holds({"other": new_text("Arrivals")})])
    on_side(names)
    names.renamed(EXCHANGE)
    assert answered(names.lines()) == refused("exchange")
    assert names.wrong_offers() == []
