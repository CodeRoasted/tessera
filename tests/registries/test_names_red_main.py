"""A default branch that holds a change of names nobody answered (AC-28, ADR-5.2): it is judged as a branch is, its
message says that it holds the change, and somebody who did not make it clears it, by either answer, from a branch,
through the landing and `tessr sync`. The histories where a landing was half answered, or answered wrong, follow."""

from __future__ import annotations

import re

import pytest

from support.asked import no_record, told
from support.exchanged import (ACTS, ENDS, EXCHANGE, HOMES, MOVES, SHIFT, SUBJECTS, Names, actions, answered, at,
                               exchanged, files, new_name, new_text, numbers, outright, own, refused, relink, relinks)

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"
KEEP = "keep the one line that says where DEC-{} is: edit or delete the line in .tessera/moves"
SAID = "; main holds this change, and no relink line says it"
LINE = "edit or delete the line of .tessera/moves that says where it is"


def red(world, act: str, form: str = "plain", **options) -> Names:
    """`main` holds `act` with no line, landed as `form` says; `work` starts there."""
    names = Names(world, numbers=numbers(act), **options)
    if form == "edited-before":
        names.on_main(lambda: [names.append(HOMES[number]) for number in numbers(act)])

    def made() -> None:
        names.renamed(ACTS[act], 2 if form == "two-commits" else 1)
        if form == "edited-with-it":
            for name in files(act):
                names.append(name)

    names.on_main(made)
    return names


def edited_again(names: Names, ends: dict[str, tuple[str, str]]) -> None:
    names.git("checkout", "-q", "-B", "work", "main")
    for path, _ in ends.values():
        names.append(path)
    names.git("add", "-A")
    assert (names.errors(), names.ends(*(int(entry[4:]) for entry in ends))) == ([], ends), "edited again"


FORMS = [("exchange", "plain"), ("exchange", "edited-before"), ("exchange", "edited-with-it"), ("exchange", "two-commits"),
         ("turn", "plain"), ("turn", "edited-with-it"), ("shift", "plain"), ("shift", "edited-before"),
         ("shift", "edited-with-it"), ("shift", "two-commits")]


@pytest.mark.parametrize("act, form", FORMS)
def test_a_landing_nobody_checked_gets_the_answer_of_a_branch_and_its_message_says_main_holds_it(world, act, form):
    # refs: AC-28, ADR-5.2
    names = red(world, act, form)
    names.on_main(lambda: names.write("docs/apart.md", "# Apart\n"))
    assert answered(names.lines("default")) == refused(act), "whatever landed after it"
    said = [error["message"] for error in names.errors("default") if error["code"] == UNBOUND]
    assert [SAID in message for message in said] == [True] * len(numbers(act)), said
    for line in relinks(act):
        names.run(line)
    assert (names.errors(), names.ends(*numbers(act))) == ([], ENDS[act])
    names.commit("the lines")
    names.lands("squash", ENDS[act])
    edited_again(names, ENDS[act])


@pytest.mark.parametrize("act, form", [each for each in FORMS if each[0] != "shift"])
def test_new_titles_clear_a_landing_nobody_checked(world, act, form):
    # refs: AC-28, ADR-5.2
    names = red(world, act, form)
    assert answered(names.lines()) == refused(act)
    choice = names.lines()[UNBOUND, at("old")]
    held = {path: title for path, title in ENDS[act].values()}
    for line in actions(choice, "")[1]:
        names.run(line)
    ends = {f"DEC-{number}": (at(HOMES[number]), f"{held[at(HOMES[number])]}, as numbered") for number in numbers(act)}
    assert (names.errors(), names.ends(*numbers(act)), names.moves()) == ([], ends, [])
    names.commit("new titles")
    names.lands("squash", ends)
    edited_again(names, ends)


@pytest.mark.parametrize("way", [0, 1], ids=["changed-names", "right-where-they-stand"])
def test_a_colleague_clears_a_red_main_from_a_clone_of_his_own(world, way):
    # refs: AC-28, ADR-5.2
    """His clone never saw the exchange made: he has what `origin` holds, and what `check` prints."""
    author = red(world, "exchange", remote=True)
    names = author.colleague("colleague")
    assert answered(names.lines("default")) == refused("exchange")
    assert all(SAID.replace("main", "origin/main") in error["message"] for error in names.errors("default"))
    for _ in range(2):
        for error in names.errors()[:1]:
            for line in actions(error["next"], "")[way] if "; if " in error["next"] else [outright(error["next"])]:
                names.run(line)
    ends = ENDS["exchange"] if way == 0 else {"DEC-5": (at("old"), f"{SUBJECTS[6]}, as numbered"),
                                              "DEC-6": (at("other"), f"{SUBJECTS[5]}, as numbered")}
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)
    author.fetch()
    assert author.ends(5, 6, tree="default") == ends


# -- half answered ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("landed, left", [(5, 6), (6, 5)])
def test_one_line_landed_with_its_exchange_leaves_the_other_entry_its_own_line_alone(world, landed, left):
    # refs: AC-28, ADR-5.2
    names = Names(world)

    def half() -> None:
        names.renamed(EXCHANGE)
        names.run(relinks("exchange")[landed - 5])

    names.on_main(half)
    assert names.lines("default") == {(UNBOUND, at(HOMES[left])): relinks("exchange")[left - 5]}
    names.run(relinks("exchange")[left - 5])
    assert (names.errors(), names.ends(5, 6)) == ([], ENDS["exchange"])
    names.commit("the other line")
    names.lands("squash", ENDS["exchange"])


@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_a_landing_put_back_with_no_line_offers_nobody_anothers_document(world, act):
    # refs: AC-28, ADR-5.2
    names = red(world, act)
    names.on_main(lambda: names.renamed([(to, name) for name, to in reversed(ACTS[act])]))
    assert names.wrong_offers("default") == []
    assert (names.errors("default"), names.ends(5, 6, tree="default")) == ([], own(_5="old", _6="other"))


# -- a line that landed, then a change of names ----------------------------------------------------------------------

def one_line_landed(world, numbers: tuple[int, ...] = (5, 6)) -> Names:
    """`main` moved `other.md` to `third.md` and edited it, with its line, which no `tessr sync` recorded."""
    names = Names(world, numbers=numbers)
    names.renamed([("other", "third")])
    names.append("third")
    names.run(relink(6, "third"))
    names.commit("moved, edited and relinked")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    assert names.moves(), "the premise: the line is not recorded"
    return names


@pytest.mark.parametrize("where", ["branch", "main"])
def test_beside_a_landed_line_an_exchange_gives_one_relink_and_the_line_to_edit(world, where):
    # refs: AC-28, ADR-5.2
    names = one_line_landed(world)
    renames = [("old", "between"), ("third", "old"), ("between", "third")]
    if where == "main":
        names.on_main(lambda: names.renamed(renames))
        names.git("checkout", "-q", "main")
        names.service.sync()
        assert any("DEC-6" in line for line in names.moves()), "sync records nothing of DEC-6 while its finding stands"
        names.git("checkout", "-q", "-f", "-B", "work", "main")
    else:
        names.renamed(renames)
    lines = names.lines()
    assert set(lines.values()) == {relink(5, "third"), KEEP.format(6)}
    names.run(relink(5, "third"))
    names.untyped(6)
    names.run(relink(6, "old"))
    ends = own(_5="third", _6="old")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("each line")
    names.lands("squash", ends)


def test_an_entry_that_moves_on_from_its_landed_line_is_told_to_edit_that_line(world):
    # refs: AC-28, AC-30, ADR-5.2
    names = one_line_landed(world)
    names.renamed([("third", "fourth")])
    names.write("fourth", names.text("fourth").split("\n")[0] + "\n\nEvery line of it written again.\n")
    names.git("add", "-A")
    choice = names.lines()[UNREGISTERED, at("fourth")]
    assert choice == f"if it is that entry: {LINE}; if it is a new document: tessr adopt {at('fourth')} --plan" + no_record("adr", "fourth.md")
    names.untyped(6)
    names.run(relink(6, "fourth"))
    ends = own(_5="old", _6="fourth")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("the line edited")
    names.lands("squash", ends)


def test_a_document_renamed_under_a_new_text_beside_a_line_is_told_to_edit_the_line_first(world):
    # refs: AC-28, ADR-5.2
    """The choice of a text left beside its home, where the tree holds a line of that Entry to another path."""
    names = one_line_landed(world)
    text = names.text("third")
    names.holds({"third": new_text("Arrivals"), "fourth": text})
    choice = names.lines()[UNREGISTERED, at("fourth")]
    assert choice == f"if it is DEC-6, moved: {LINE}; if it is a new document: tessr adopt {at('fourth')} --plan"


# -- exchanged back --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lines", ["held", "gone"])
def test_an_exchange_undone_after_its_lines_were_recorded_is_asked_again(world, lines):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, "exchange")
    for line in relinks("exchange"):
        names.run(line)
    names.commit("the exchange")
    if lines == "held":
        names.git("branch", "-q", "holds", "work")
    names.lands("squash", ENDS["exchange"])
    if lines == "held":
        names.git("checkout", "-q", "holds")
        names.git("merge", "-q", "-s", "ours", "--no-edit", "main")
        assert names.moves() and names.errors() == [], "the premise: the branch holds the first two lines"
        names.git("checkout", "-q", "-B", "work")
    names.renamed(EXCHANGE)
    assert answered(names.lines()) == {(UNBOUND, at("other")): (relink(5, "old"), (at("old"), at("other"))),
                                       (UNBOUND, at("old")): (relink(6, "other"), (at("old"), at("other")))}


# -- entries that no line can relink ---------------------------------------------------------------------------------

def test_a_shift_landed_after_a_retirement_puts_the_name_back_then_offers_the_document(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.retired_on_main(5, True)
    names.on_main(lambda: names.renamed(SHIFT))
    back = f"git mv {at('other')} {at('old')}"
    assert names.lines("default").get((UNBOUND, at("other"))) == back
    names.run(back)
    assert relink(6, "third") in dict(told(names.answer()))[at("third")]
    assert names.wrong_offers() == []
    names.run(relink(6, "third"))
    assert (names.errors(), names.ends(6)) == ([], own(_6="third"))
    names.commit("answered")
    names.lands("squash", own(_6="third"))


# -- one page put over another that had moved ------------------------------------------------------------------------

@pytest.mark.parametrize("way", ["relinked", "put-back"])
@pytest.mark.parametrize("synced", [False, True], ids=["before-sync", "after-sync"])
def test_a_page_put_over_one_that_had_moved_gets_its_own_line_and_no_move_is_recorded(world, synced, way):
    # refs: AC-28, ADR-5.2
    names = Names(world, numbers=(5, 6, 7))
    before = names.git("rev-parse", "main")
    names.on_main(lambda: names.renamed([("old", "fourth")]))
    names.on_main(lambda: names.git("mv", "-f", at("last"), at("fourth")))
    if synced:
        names.git("checkout", "-q", "main")
        answer = names.service.sync()
        assert not [move for move in answer.get("moves", []) if move["id"] == "DEC-5"], answer
        names.commit("what sync wrote")
        names.git("checkout", "-q", "-B", "work")
    assert relink(7, "fourth") in names.lines("default").values()
    assert names.wrong_offers("default") == []
    names.run(relink(7, "fourth") if way == "relinked" else f"git mv {at('fourth')} {at('last')}")
    assert {error["message"].split()[0] for error in names.errors()} == {"DEC-5"}
    names.run(f"git checkout {before} -- {at('old')}")
    ends = own(_5="old", _6="other", _7="fourth" if way == "relinked" else "last")
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


def test_a_shift_of_unrecorded_lines_whose_last_file_is_deleted_runs_each_line_once(world):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, "shift")
    for line in relinks("shift"):
        names.run(line)
    names.commit("the shift")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    before = names.git("rev-parse", "main~2")
    names.git("rm", "-q", at("third"))
    done = []
    for _ in range(8):
        errors = names.errors()
        assert names.wrong_offers() == []
        if not errors or "tessr retire DEC-6" in errors[0]["next"]:
            break
        error = errors[0]
        if error["location"].startswith(MOVES):
            line = names.moves()[int(error["location"].split(":")[1]) - 1]
            done.append(f"deleted {line.split(chr(9))[1]}")
            names.untyped(int(line.split("\t")[1][4:]))
        else:
            done.append(error["next"])
            for each in actions(error["next"], at("fresh"))[0] if "<a new name>" in error["next"] else [error["next"]]:
                names.run(each)
    assert done == ["deleted DEC-6", new_name("other"), "deleted DEC-5", relink(5, "fresh")]
    names.run(f"git checkout {before} -- {at('other')}")
    ends = own(_5="fresh", _6="other")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


def test_a_landed_line_whose_file_holds_another_document_since_is_neither_recorded_nor_deleted(world):
    # refs: AC-28, ADR-5.2
    names = Names(world, numbers=(5, 6, 7))
    before = names.git("rev-parse", "main")
    names.renamed([("other", "fourth")])
    names.append("fourth")
    names.run(relink(6, "fourth"))
    names.commit("moved, edited and relinked")
    names.land("squash")
    names.on_main(lambda: names.git("mv", "-f", at("last"), at("fourth")))
    held = names.moves()
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert names.moves() == held != []
    names.git("checkout", "-q", "-B", "work")
    assert names.wrong_offers() == []
    back = f"git mv {at('fourth')} {at('last')}"
    assert any(back in error["next"] for error in names.errors()), names.errors()
    names.run(back)
    [stale] = [error for error in names.errors() if error["location"].startswith(MOVES)]
    assert re.search("delete the line", stale["next"]), stale
    names.untyped(6)
    [error] = names.errors()
    assert (error["code"], error["location"]) == (UNBOUND, at("other"))
    names.run(f"git checkout {before} -- {at('other')}")
    ends = own(_5="old", _6="other", _7="last")
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


# -- a landed exchange, one of whose documents moves on --------------------------------------------------------------

EXCHANGE_ON = [("other", "between"), ("last", "other"), ("between", "last")]


@pytest.mark.parametrize("edited", [(), ("old",), ("last",), ("other",), ("old", "last", "other")],
                         ids=lambda names: "-".join(names) or "none")
def test_a_document_of_a_landed_exchange_that_changes_names_with_a_third_leaves_each_number_on_its_own(world, edited):
    # refs: AC-28, ADR-5.2
    """`main` holds an exchange of `old.md` and `other.md` with its two lines, which no `tessr sync` recorded. DEC-5's
    document then exchanges with DEC-7's: DEC-5's line is the one to change, and DEC-6's, which is true, stays."""
    names = Names(world, numbers=(5, 6, 7))
    names.renamed(EXCHANGE)
    for line in relinks("exchange"):
        names.run(line)
    names.commit("an exchange, with its lines")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed(EXCHANGE_ON)
    for name in edited:
        names.append(name)
    names.git("add", "-A")
    ends = own(_5="last", _6="old", _7="other")
    done = []
    for _ in range(6):
        errors = names.errors()
        if not errors:
            break
        assert names.wrong_offers() == []
        line = errors[0]["next"]
        done.append(f"{errors[0]['location']}: {line}")
        if line == KEEP.format(5):
            names.untyped(5)
            continue
        assert "line in .tessera/moves" not in line, f"DEC-6's line is true: {done}"
        choice = actions(line, at("fresh"))
        for command in choice[0] if choice else [line]:
            names.run(command)
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends), done
    names.commit("each line")
    names.lands("squash", ends)
