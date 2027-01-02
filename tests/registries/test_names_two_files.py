"""Two files that can each be the document of one Entry (ADR-5.2; AC-draft-90a03e-2): what adopts files by itself withholds the
one that is asked about, and a number given on a branch that has not landed is the page's own. The question and its answers
are in `test_names_question.py`."""

from __future__ import annotations

import pytest

from support.exchanged import (ADOPTING, REGISTRIES, UNTITLED, Names, at, document, hooked, new_text,
                               own, plan, relink, unnumbered)

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"


def ids(tree: tuple[str, str, bool]) -> str:
    return "-".join([*tree[:2], "recorded" if tree[2] else "unrecorded"])


def moved_on_main(world, title: str, recorded: bool, **options) -> Names:
    """`main` holds DEC-5's document at `fresh.md`, edited with that move, and the line that says so; or `tessr sync` has
    recorded it."""
    first = UNTITLED[5] if title == "untitled" else document(5)
    names = Names(world, texts={"old": first, "other": document(6)}, **options)
    names.renamed([("old", "fresh")])
    names.append("fresh", "\nA line of the move.\n")
    names.git("add", "-A")
    names.run(relink(5, "fresh"))
    names.commit("the move, with its line")
    names.land("squash")
    assert names.errors("default") == [], "the premise: the move landed whole"
    if recorded:
        names.recorded()
    names.git("checkout", "-q", "-B", "work", "main")
    return names


def edited(names: Names, name: str, title: str) -> None:
    names.append(name)
    if title == "retitled":
        names.retitle(name, "Warm store")


def asking(world, tree: tuple[str, str, bool], page_text: str = new_text("Arrivals"), **options) -> tuple[Names, str, str, str]:
    """The tree, staged; the file that no entry holds, the one DEC-5 is bound at, and the one that is its document. DEC-5 is
    bound at its recorded place, where a file stands: at `old.md` until `tessr sync` has recorded the line."""
    act, title, recorded = tree
    if act == "moves":
        names = Names(world, **options)
        names.renamed([("old", "fresh")])
        own_file, page = "fresh", "old"
    else:
        names = moved_on_main(world, title, recorded, **options)
        own_file, page = ("old", "fresh") if act == "back" else ("fresh", "old")
        if act == "back":
            names.renamed([("fresh", "old")])
    edited(names, own_file, title)
    names.write(page, page_text)
    names.git("add", "-A")
    held, asked = ("fresh", "old") if recorded else ("old", "fresh")
    return names, asked, held, own_file


# -- what adopts files by itself ---------------------------------------------------------------------------------------

REASON = f"withheld\t{at('old')}\t(it may be DEC-5, whose file {at('fresh')} holds another text)"


def test_the_adoption_of_the_folder_withholds_the_file_it_asks_about(world):
    # refs: AC-28, AC-30
    names, *_ = asking(world, ("stays", "untitled", True))
    told = world.tessr(names.repo, "adopt", "docs/adr", "--plan")
    assert [line for line in told.out.splitlines() if line.startswith("withheld")] == [REASON], told.out + told.err
    answer = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert answer["withheld"] == [{"registry": "adr", "path": at("old"), "text": "DEC-5", "file": at("fresh")}]


@pytest.mark.parametrize("tree", [("back", "untitled", True), ("stays", "retitled", True)], ids=ids)
def test_the_commit_hook_withholds_the_file_it_asks_about(world, tmp_path, tree):
    # refs: AC-28, AC-30
    names, *_ = asking(world, tree, registries=REGISTRIES + ADOPTING)
    assert REASON in hooked(world, names, tmp_path)


# -- a number that another branch gave ------------------------------------------------------------------------------------


def test_a_new_page_at_the_old_name_leaves_the_document_that_main_moved_its_number(world):
    # refs: AC-28, ADR-5.2
    """`main` renamed `old.md` to `fresh.md`, unedited. A branch writes a new page at `old.md`."""
    names = Names(world)
    names.on_main(lambda: names.renamed([("old", "fresh")]))
    names.git("checkout", "-q", "-B", "work", "main")
    names.write("old", new_text("Arrivals"))
    names.git("add", "-A")
    assert names.errors() != [], names.ends(5, 6)


# -- that number, for a third author ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("committed", [False, True], ids=["before-its-commit", "committed"])
@pytest.mark.parametrize("act", ["moved", "moved-and-edited", "retitled", "edited"])
def test_a_page_numbered_on_the_branch_and_changed_there_is_never_offered_a_second_number_alone(world, act, committed):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.holds({"page": new_text("Arrivals")})
    names.run(plan("page"))
    if committed:
        names.commit("a page, with its number")
    name = "elsewhere" if act.startswith("moved") else "page"
    if act.startswith("moved"):
        names.renamed([("page", name)])
    if act.endswith("edited"):
        names.append(name)
    if act == "retitled":
        names.retitle(name, "Departures")
    names.git("add", "-A")
    lines = names.lines()
    assert unnumbered(name) not in lines.values(), lines
    if name == "page":
        assert lines == {}
        assert names.ends(7)["DEC-7"][0] == at("page")


def test_a_new_file_at_the_path_of_a_number_that_has_not_landed_reads_as_that_number(world):
    # refs: AC-28, ADR-5.2
    """A limit that ADR-5.2 states: nothing says that the file may be another Entry's. Git's merge conflicts there."""
    names = Names(world)
    names.git("checkout", "-q", "-b", "another")
    names.holds({"page": new_text("Tide table")})
    names.run(plan("page"))
    names.commit("a page, with its number, not landed")
    names.git("checkout", "-q", "work")
    names.holds({"page": new_text("Arrivals")})
    assert (names.errors(), names.ends(5, 6, 7)) == (
        [], {**own(_5="old", _6="other"), "DEC-7": (at("page"), "Arrivals")})
    names.holds({"page": None, "beside": new_text("Arrivals")})
    assert names.lines() == {(UNREGISTERED, at("beside")): unnumbered("beside")}, "the pair: at a path of its own it is new"
    names.holds({"beside": None, "page": new_text("Arrivals")})
    names.commit("another page at that name")
    names.world.git(names.repo, "merge", "-q", "--no-edit", "another", check=False)
    assert names.git("diff", "--name-only", "--diff-filter=U") == at("page")
