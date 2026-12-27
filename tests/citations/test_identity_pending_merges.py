"""A merge is read against each of its parents (ADR-6.2): what `check` says of its rows and what `tessr fix` writes, made
on either of the two branches, staged and once committed. A row that is right is never moved, and a row that two sides
mean otherwise is asked about."""

from __future__ import annotations

from dataclasses import replace

import pytest

from support.pending import (ALPHA, BETA, FIX, GAMMA, NEW, TWO, Scene, at, bare, cited_in_head, json_list, next_of_rows,
                             numbers_of, semicolons, sentences)
from support.pendingmerges import MAIN, SIDE, START, Merge, Merges, differing

INSERTED = (NEW, *START)
OVER = (TWO, *START)
BOTH = (NEW, TWO, *START)
ASKED = "asked"


def cache(number: int, more: str = "") -> str:
    return f"See {at(number)} for the cache{more}.\n"


def noted(*numbers: int) -> str:
    """A sentence for each number, no two alike."""
    return "# Notes\n" + "".join(f"\nRule {'ABC'[place]} is {at(number)}.\n" for place, number in enumerate(numbers))


def apart(*numbers: int) -> str:
    """A list whose rows stand apart, so that git merges each one by itself."""
    return "# List\n" + "".join(f"\n- {at(number)}\n\nText {place}.\n" for place, number in enumerate(numbers))


def read_as_owed(world, scenes: dict[str, Merge]) -> None:
    wrong = differing(scenes, Merges(world, scenes).everywhere())
    assert not wrong, "\n".join(wrong)


REPAIRED = ((INSERTED, bare(2, 3)),)
"""One commit: an item inserted above the rows 1 and 2, which are repaired."""

TOLD = {
    "a row out on the other side": Merge(
        bare(1, 2), REPAIRED, ((START, bare(1)),), INSERTED, bare(2), (None,)),
    "an item inserted on each side, each repaired": Merge(
        bare(1, 2), REPAIRED, ((OVER, bare(2, 3)),), BOTH, bare(3, 4), (None, None)),
    "the rows chosen anew after their repair": Merge(
        bare(1, 2), (), (*REPAIRED, (INSERTED, bare(1, 2))), INSERTED, bare(1, 2), (None, None), by_git=True),
    "a sentence chosen anew after its repair": Merge(
        cache(1), (), ((INSERTED, cache(2)), (INSERTED, cache(1))), INSERTED, cache(1), (None,), by_git=True),
    "a row added on the other side, repaired": Merge(
        bare(1, 2), REPAIRED, ((START, bare(1, 2, 3)),), INSERTED, bare(2, 3, 4), (None, None, None)),
}
"""Each row is right, by what the sides say of it."""


def test_a_row_that_the_sides_tell_is_left_where_it_is(world):
    # refs: AC-646, ADR-6.2, RUL-217
    read_as_owed(world, TOLD)


TWO_MEANINGS = {
    "an item out with its row, a second row for it on the other side": Merge(
        bare(1, 2), (((BETA, GAMMA), bare(1)),), ((START, bare(1, 1, 2)),), (BETA, GAMMA), bare(1, 1), (ASKED, ASKED)),
    "a repaired row and an added one, which git merges into one": Merge(
        bare(1, 2), REPAIRED, ((START, bare(1, 2, 3)),), INSERTED, bare(2, 3), (None, ASKED), by_git=True),
    "the same, the row above not moved": Merge(
        bare(1, 2), (((ALPHA, NEW, BETA, GAMMA), bare(1, 3)),), ((START, bare(1, 2, 3)),), (ALPHA, NEW, BETA, GAMMA),
        bare(1, 3), (None, ASKED)),
    "a repaired row and an added one, both kept": Merge(
        bare(1, 2), REPAIRED, ((START, bare(1, 2, 3)),), INSERTED, bare(2, 3, 3), (None, ASKED, ASKED)),
    "a sentence that means two items": Merge(
        cache(2), ((INSERTED, cache(3)), (INSERTED, cache(2))), ((OVER, cache(3)),), BOTH, cache(3), (ASKED,),
        by_git=True),
    "a list whose first row means two items": Merge(
        bare(1, 3), ((INSERTED, bare(2, 4)),), ((START, bare(2, 3)),), INSERTED, bare(2, 4), (ASKED, None)),
    "the same, merged by git": Merge(
        apart(1, 3), ((INSERTED, apart(2, 4)),), ((START, apart(2, 3)),), INSERTED, apart(2, 4), (ASKED, None),
        by_git=True),
}


def test_a_row_that_two_sides_mean_otherwise_is_asked_about(world):
    # refs: AC-646, ADR-6.2, RUL-217
    read_as_owed(world, TWO_MEANINGS)


KEPT = ", kept"
CHOSEN = ((START, cache(3)),)
"""One side cites the third item."""
WORDED = ((INSERTED, cache(2, KEPT)),)
"""The other inserts an item, repairs the line and adds a word."""

BY_THE_AUTHOR = {
    "an address that held another item on one side": Merge(
        cache(1), CHOSEN, WORDED, INSERTED, cache(3, KEPT), (ASKED,)),
    "that address, repaired": Merge(cache(1), CHOSEN, WORDED, INSERTED, cache(4, KEPT), (None,)),
    "that address, and no item inserted": Merge(
        cache(1), CHOSEN, ((START, cache(1, KEPT)),), START, cache(3, KEPT), (None,)),
    "the whole line of the side that chose": Merge(cache(1), CHOSEN, WORDED, INSERTED, cache(3), (4,)),
    "the whole line of the side that inserted": Merge(cache(1), CHOSEN, WORDED, INSERTED, cache(2, KEPT), (None,)),
}
"""The line of the merge's author: the address of one side with the words of the other, or one side's own."""


def test_a_line_joined_from_two_sides_is_asked_about_where_its_address_held_another_item(world):
    # refs: AC-646, ADR-6.2
    read_as_owed(world, BY_THE_AUTHOR)


ONE_PARENT_ALONE = {
    "a sentence that one side adds, the item moved on the other": Merge(
        noted(1), ((INSERTED, noted(2)),), ((START, noted(1, 2)),), INSERTED, noted(2, 2), (None, 3)),
    "rows that one side adds": Merge(
        "# List\n", ((INSERTED, "# List\n"),), ((START, bare(1, 2)),), INSERTED, bare(1, 2), (2, 3), by_git=True),
    "a sentence that one side writes for another item": Merge(
        cache(1), ((INSERTED, cache(2)),), ((START, cache(3)),), INSERTED, cache(3), (4,)),
    "a row whose item the other side took out": Merge(
        noted(1), (((ALPHA, BETA), noted(1)),), ((START, noted(1, 3)),), (ALPHA, BETA), noted(1, 3),
        (None, "refused")),
    "rows that a side committed with a question on them": Merge(
        bare(1, 2), (), ((INSERTED, bare(1, 2, 3)),), INSERTED, bare(1, 2, 3), (ASKED, ASKED, ASKED), by_git=True,
        past_the_hook=True),
    "the same rows, that the other side tells": Merge(
        bare(1, 2), ((START, bare(1, 2, 3)),), ((INSERTED, bare(1, 2, 3)),), INSERTED, bare(1, 2, 3),
        (ASKED, ASKED, ASKED), by_git=True, past_the_hook=True),
}
"""One parent alone holds what tells the last row, and it is the second one in one of the two merges."""


def test_what_one_parent_alone_says_of_a_row_is_heard_from_either_branch(world):
    # refs: AC-646, ADR-6.2
    read_as_owed(world, ONE_PARENT_ALONE)


BETWEEN = (ALPHA, NEW, BETA, GAMMA)


def worded(first: int, second: int) -> str:
    return f"# List\n\n- {at(first)}, kept\n- {at(second)}\n"


OLD_ROWS = {
    "both rows": (Merge(bare(1, 2), REPAIRED, ((START, bare(1, 2) + "\nA line more.\n"),), INSERTED, bare(1, 2), ()), (2, 3)),
    "two rows exchanged": (Merge(bare(1, 2), REPAIRED, ((START, bare(2, 1)),), INSERTED, bare(2, 1), ()), (3, 2)),
    "a row out": (Merge(bare(1, 2), REPAIRED, ((START, bare(2)),), INSERTED, bare(2), ()), (3,)),
    "a word on one row, the other out beside the repair": (
        Merge(bare(1, 2), ((START, bare(1)), (INSERTED, bare(2))), ((START, worded(1, 2)),), INSERTED, worded(1, 2), ()),
        (2, 3)),
    "a row added": (Merge(bare(1, 2), REPAIRED, ((START, bare(1, 2, 3)),), INSERTED, bare(1, 2, 3), ()), (2, 3, 4)),
    "a second row for the first item": (
        Merge(bare(1, 2), REPAIRED, ((START, bare(1, 2, 1)),), INSERTED, bare(1, 2, 1), ()), (2, 3, 2)),
    "a row out below an item inserted": (
        Merge(bare(1, 2, 3), ((BETWEEN, bare(1, 3, 4)),), ((START, bare(1, 3)),), BETWEEN, bare(1, 3), ()), (1, 4)),
    "a row out, the new item's row added on the other side": (
        Merge(bare(1, 2), (*REPAIRED, (INSERTED, bare(1, 2, 3))), ((START, bare(1)),), INSERTED, bare(1), ()), (2,)),
}
"""The list of the side that did not hold the insertion, which the merge's author takes whole over the repaired one; and
the numbers of the items that its rows mean."""


def right_or_asked_about(world, taken: dict[str, tuple[Merge, tuple[int, ...]]]) -> Merges:
    """Every row of each list is on the item that it means, or asked about, whichever branch the merge is made on, staged
    and committed, and nothing that `tessr fix` leaves is wrong in silence."""
    scenes = {name: scene for name, (scene, _) in taken.items()}
    merges = Merges(world, scenes)
    read = merges.everywhere()
    wrong = [f"{name}: {where}: row {row + 1} of {numbers_of(scenes[name].merged)} is left on {left}, not {right}"
             for where, told in read.items() for name, (_, meant) in taken.items()
             for row, (left, right) in enumerate(zip(told[name].rows, meant, strict=True))
             if left != right and told[name].said[row] != ASKED]
    assert not wrong, "\n".join(wrong)
    two = [f"{name}: {[(where, told[name].kinds) for where, told in read.items()]}" for name in taken
           if len({told[name].kinds for told in read.values()}) > 1]
    assert not two, "\n".join(two)
    return merges


def test_the_old_rows_of_one_side_taken_whole_end_right_or_asked_about(world):
    # refs: AC-646, ADR-6.2, RUL-217
    """The other side's repair gave one of these rows the bytes of its neighbour, and neither side told the author."""
    merges = right_or_asked_about(world, OLD_ROWS)
    merges.begin(MAIN)
    merges.repo.fix()
    merges.repo.add()
    asked = {(name, row) for name, found in merges.read("staged").items() for row, one in found if one.asks}
    lost = [f"{name}: once `tessr fix` has run, row {row + 1} stands on {left}, not {right}, and nothing is asked"
            for name, (_, meant) in OLD_ROWS.items()
            for row, (left, right) in enumerate(zip(numbers_of(merges.repo.text(merges.file(name))), meant, strict=True))
            if left != right and (name, row) not in asked]
    assert not lost, "\n".join(lost)


TAKEN_OUT_THERE = Merge(bare(1, 2), (*REPAIRED, (INSERTED, bare(1, 2, 3))), ((START, bare(1)),), INSERTED, bare(1), (ASKED,))
"""One side inserts an item and repairs, then adds the new item's row; the other takes the row 2 out, and its list is
taken whole. Its row 1 is `Alpha.`'s, and the first side holds the same bytes for `New.`."""


def marked(merge: Merge, text) -> Merge:
    """`merge`, whose files hold a list and nothing else, its rows ended by the marks of `text`. Git joins such lists
    otherwise, so its author writes the rows."""
    def written(old: str) -> str:
        assert old == bare(*numbers_of(old)), "this scene is more than a list"
        return text(*numbers_of(old))

    return replace(merge, text=written(merge.text), merged=written(merge.merged), by_git=False,
                   main=tuple((items, written(old)) for items, old in merge.main),
                   side=tuple((items, written(old)) for items, old in merge.side))


def test_the_row_that_two_sides_hold_for_two_items_is_asked_about_when_one_list_is_taken_whole(world):
    # refs: AC-646, ADR-6.2
    read_as_owed(world, {"a list": TAKEN_OUT_THERE, "json": marked(TAKEN_OUT_THERE, json_list),
                         "semicolons": marked(TAKEN_OUT_THERE, semicolons)})


def every_list_taken_whole() -> dict[str, tuple[Merge, tuple[int, ...]]]:
    """One side inserts an item and repairs the rows 1, 2, then does one more thing or none; the other changes the list
    once, by the old numbers or beside an insertion of its own. The merge holds one of the two lists whole, every
    combination, with the number of the item that each of its rows means there."""
    alone = {(1,): "out", (2,): "out", (2, 1): "exchanged", (1, 2, 3): "added", (1, 1, 2): "copied", (3, 1, 2): "on top",
             (3, 2): "another item"}
    then = {None: "", (1, 2, 3): "New added", (2, 3, 1): "New added below", (2, 3, 4): "Gamma added", (2,): "out", (3,): "out",
            (3, 2): "exchanged", (2, 3, 3): "copied"}
    out = {}
    for more in then:
        ours = (*REPAIRED, *(((INSERTED, bare(*more)),) if more else ()))
        mine = more or (2, 3)
        for his in alone:
            out[f"main {mine} over the side {his}: the side whole"] = (
                Merge(bare(1, 2), ours, ((START, bare(*his)),), INSERTED, bare(*his), ()), tuple(row + 1 for row in his))
            out[f"main {mine} over the side {his}: main whole"] = (
                Merge(bare(1, 2), ours, ((START, bare(*his)),), INSERTED, bare(*mine), ()), mine)
        above = [row if row == 1 else row + 1 for row in mine]
        out[f"main {mine} over an insertion: main whole"] = (
            Merge(bare(1, 2), ours, ((OVER, bare(2, 3)),), BOTH, bare(*mine), ()), tuple(above))
        out[f"main {mine} over an insertion: the side whole"] = (
            Merge(bare(1, 2), ours, ((OVER, bare(2, 3)),), BOTH, bare(2, 3), ()), (3, 4))
    return out


@pytest.mark.parametrize("step", [pytest.param(5, id="quick"), pytest.param(1, id="all", marks=pytest.mark.slow)])
def test_no_list_of_one_side_taken_whole_is_wrong_in_silence(world, step):
    # refs: AC-646, ADR-6.2
    """A pull request reads one in five, the slow part all of them."""
    right_or_asked_about(world, dict(list(every_list_taken_whole().items())[::step]))


@pytest.mark.parametrize("text", [json_list, semicolons], ids=["json", "semicolons"])
def test_a_list_whose_rows_end_with_a_mark_is_read_in_a_merge_as_one_with_none(world, text):
    # refs: AC-646, ADR-6.2
    """Every scene above that is a list alone, its rows written by the merge's author."""
    lists = {name: scene for scenes in (TOLD, TWO_MEANINGS) for name, scene in scenes.items() if scene.merged.startswith(
        "# List\n\n- ") and "Text" not in scene.merged}
    assert len(lists) > 7, sorted(lists)
    read_as_owed(world, {name: marked(scene, text) for name, scene in lists.items()})


@pytest.mark.parametrize("text", [bare, json_list], ids=["a list", "json"])
def test_the_question_of_a_merge_names_no_row_of_a_side_and_gives_a_way_out_to_a_file_that_takes_no_word(world, text):
    # refs: AC-646, ADR-6.2, UGD-8.3.2.8
    scenes = {"both kept": marked(TWO_MEANINGS["a repaired row and an added one, both kept"], text)}
    merges = Merges(world, scenes)
    merges.begin(MAIN)
    asked = [one for _, one in merges.read("staged")["both kept"]]
    assert [one.next for one in asked] == [next_of_rows(2)] * 2
    assert [cited_in_head(one.message) for one in asked] == [([], 0)] * 2
    scene, file = merges.repo, merges.file("both kept")

    def written(*rows: int) -> None:
        merges.put("both kept", INSERTED, text(*rows))
        scene.add()

    written(2)
    assert scene.found("staged") == []
    scene.git("commit", "-q", "-m", "merged, without the rows asked about")
    written(2, 3, 4)
    assert scene.found("staged") == [] and not scene.fix()
    scene.git("commit", "-q", "-m", "the rows again")
    assert scene.found("HEAD") == []
    merges.put("both kept", (TWO, *INSERTED), text(2, 3, 4))
    assert scene.fix() and numbers_of(scene.text(file)) == (3, 4, 5)
    assert scene.found() == []


def written_again(line: str) -> dict[str, Merge]:
    """One side takes `line` out with its item, and writes the same bytes again for the item that took its number."""
    again = (((BETA, GAMMA), "Nothing.\n"), ((BETA, GAMMA), line))
    return {
        "by main, the side did nothing": Merge(line, again, (), (BETA, GAMMA), line, (None,)),
        "by the side, main did nothing": Merge(line, (), again, (BETA, GAMMA), line, (None,)),
        "by main, the side added an item": Merge(
            line, again, (((ALPHA, BETA, GAMMA, TWO), line),), (BETA, GAMMA, TWO), line, (None,)),
        "by main, the side changed a line beside": Merge(
            line, again, ((START, line + "\nA line more.\n"),), (BETA, GAMMA), line + "\nA line more.\n", (None,)),
        "chosen anew by main, away and back": Merge(
            line, ((START, line.replace("DEC-1.1", "DEC-1.2")), ((BETA, ALPHA, GAMMA), line)), (), (BETA, ALPHA, GAMMA),
            line, (None,)),
    }


@pytest.mark.parametrize("line", [bare(1), sentences(1)], ids=["a list", "a sentence"])
def test_a_line_that_one_side_writes_again_means_what_that_side_says(world, line):
    # refs: AC-646, ADR-6.2
    """The bytes are those of the old line, which the other side still holds: that side did not go on."""
    scenes = written_again(line)
    assert differing(scenes, Merges(world, scenes).everywhere()) == []


def test_a_repair_that_would_ask_about_more_rows_of_a_merge_is_not_written(world):
    # refs: AC-646, ADR-6.2
    """The list is asked about at once: what `tessr fix` writes gives no other row a question."""
    merges = Merges(world, {name: scene for name, (scene, _) in OLD_ROWS.items()})
    merges.begin(MAIN)

    def asked() -> dict[str, set[int]]:
        return {name: {row for row, one in found if one.asks} for name, found in merges.read("staged").items()}

    before = asked()
    merges.repo.fix()
    merges.repo.add()
    more = [f"{name}: rows {sorted(before[name])} asked about, then {sorted(after)} once `tessr fix` has run"
            for name, after in asked().items() if after - before[name]]
    assert not more, "\n".join(more)


def renamed(merge: Merge, branch: str) -> Merge:
    return Merge(merge.text, merge.main, merge.side, merge.items, merge.merged, merge.owed, merge.by_git, branch,
                 merge.past_the_hook)


@pytest.mark.parametrize("branch", [MAIN, SIDE])
def test_a_file_that_one_side_renames_is_read_in_a_merge_as_under_its_old_name(world, branch):
    # refs: AC-646, ADR-6.2
    chosen = {name: scene for scenes in (TOLD, TWO_MEANINGS, BY_THE_AUTHOR) for name, scene in scenes.items()}
    read_as_owed(world, {name: renamed(scene, branch) for name, scene in chosen.items()})


@pytest.mark.parametrize("onto", [MAIN, SIDE])
def test_two_sides_that_hold_each_other_s_commit_both_speak(world, onto):
    # refs: AC-646, ADR-6.2
    """One side means the third item and the other the second. Each merges the other's commit and keeps its own line;
    an item is inserted in the merge of the two. The line 3 is then the second item, and nothing tells which is meant."""
    scene = Scene(world, {"notes.md": cache(1)})
    scene.git("branch", SIDE)
    for branch, number in ((MAIN, 3), (SIDE, 2)):
        scene.git("switch", "-q", branch)
        scene.write("notes.md", cache(number))
        scene.commit(f"the item {number}")
        scene.git("tag", f"first-{branch}")
    for branch, other, number in ((MAIN, SIDE, 3), (SIDE, MAIN, 2)):
        scene.git("switch", "-q", branch)
        scene.world.git(scene.repo, "merge", "--no-ff", "--no-commit", f"first-{other}", check=False)
        scene.write("notes.md", cache(number))
        scene.add()
        assert scene.found("staged") == [], "an author who keeps his own line is not asked about it"
        scene.git("commit", "-q", "-m", "the other's commit merged, the line kept")
        assert scene.found("HEAD") == []
    scene.git("switch", "-q", onto)
    scene.world.git(scene.repo, "merge", "--no-ff", "--no-commit", SIDE if onto == MAIN else MAIN, check=False)
    assert len(scene.git("merge-base", "--all", MAIN, SIDE).split()) == 2, "the two sides did not cross"
    scene.items(*INSERTED)
    scene.write("notes.md", cache(3))
    scene.add()
    assert len(scene.asked("staged")) == 1
    assert not scene.fix()
    scene.git("commit", "-q", "--no-verify", "-m", "merged")
    assert len(scene.asked("HEAD")) == 1
    assert not scene.fix()


def test_a_merge_of_three_branches_hears_each_of_them(world):
    # refs: ADR-6.2
    """The first parent changes another file, the second inserts an item and repairs the rows, and the third adds a
    sentence for the second item, by its old number."""
    texts = {"list.md": bare(1, 2), "notes.md": noted(1)}
    scene = Scene(world, texts)
    for branch in ("inserts", "adds"):
        scene.git("branch", branch)
    scene.write("other.md", "A file that cites nothing.\n")
    scene.commit("another file")
    scene.git("switch", "-q", "inserts")
    scene.items(*INSERTED)
    assert scene.fix()
    scene.commit("an item inserted, the lines repaired")
    scene.git("switch", "-q", "adds")
    scene.write("more.md", f"Written here: {at(2)}.\n")
    scene.commit("a file that cites the second item")
    scene.git("switch", "-q", "main")
    scene.git("merge", "-q", "--no-commit", "inserts", "adds")
    scene.git("commit", "-q", "--no-verify", "-m", "three branches")
    assert len(scene.git("rev-parse", "HEAD^@").split()) == 3, "the merge has not three parents"
    assert [(one.file, one.next, one.expected) for one in scene.found("HEAD")] == [("more.md", FIX, at(3))]
    assert scene.fix()
    assert (scene.text("more.md"), numbers_of(scene.text("list.md"))) == (f"Written here: {at(3)}.\n", (2, 3))
    assert scene.found() == []


@pytest.mark.parametrize("onto, other", [("side", "main"), ("main", "side")])
def test_a_row_of_two_addresses_gets_one_answer_staged_and_committed(world, onto, other):
    # refs: AC-646, ADR-6.2
    """`main` takes Beta out with the list; the branch adds the row of Beta and Beta, and the merge keeps that row alone.
    `DEC-1.2` is Gamma now."""
    def pairs(*rows: tuple[int, int]) -> str:
        return "# List\n\n" + "".join(f"- DEC-1.{one} beats DEC-1.{two}\n" for one, two in rows)

    scene = Scene(world, {"list.md": pairs((1, 2), (2, 3))})
    scene.git("switch", "-q", "-c", "side")
    scene.write("list.md", pairs((1, 2), (2, 3), (2, 2)))
    scene.commit("a row for Beta")
    scene.git("switch", "-q", "main")
    scene.items(ALPHA, GAMMA)
    scene.write("list.md", pairs())
    scene.commit("without Beta")
    scene.git("switch", "-q", onto)
    world.git(scene.repo, "merge", "--no-ff", "--no-commit", other, check=False)
    scene.items(ALPHA, GAMMA)
    scene.write("list.md", pairs((2, 2)))
    scene.git("add", "-A")
    staged = [(one.code, one.location) for one in scene.found("staged")]
    assert ("E-CITE-IDENTITY", "list.md:3:3") in staged
    scene.commit("the merge")
    assert [(one.code, one.location) for one in scene.found("HEAD")] == staged


@pytest.mark.parametrize("onto", [MAIN, SIDE])
def test_each_address_of_a_row_alike_to_one_added_means_what_its_own_place_says(world, onto):
    # refs: AC-646, ADR-6.2
    """The other branch added a row that the one here holds already, and the merge takes the rows of the branch that repaired
    them, or that row alone: each is right in both its places."""
    def pairs(*rows: tuple[int, int]) -> str:
        return "# List\n\n" + "".join(f"- {at(one)} beats {at(two)}\n" for one, two in rows)

    first, last = ((1, 2), (2, 3)), ((1, 3), (2, 1))
    scenes = {
        "the rows repaired": Merge(pairs(*first), ((INSERTED, pairs((2, 3), (3, 4))),), ((START, pairs(*first, (1, 2))),),
                                   INSERTED, pairs((2, 3), (3, 4)), ()),
        "the added row alone": Merge(pairs(*last), ((INSERTED, pairs((2, 4), (3, 2))),), ((START, pairs(*last, (2, 1))),),
                                     INSERTED, pairs((3, 2)), ())}
    merges = Merges(world, scenes)
    merges.begin(onto)
    said = {name: [(place, one.code, one.next) for place, one in found] for name, found in merges.read("staged").items()}
    assert said == dict.fromkeys(scenes, [])
