"""Where two histories lead to one state, `check` asks and `fix` writes nothing (ADR-6.2): which lines are asked about
and which are not, what each question says, and what each answer leaves, whole, in part or in any order."""

from __future__ import annotations

import itertools
import random
import re
from collections import Counter

import pytest

from support.pending import (ALPHA, BETA, FIX, GAMMA, NEW, ROWS, TWO, Scene, at, bare, lines_of, cited_in_head, json_list,
                             next_of_a_line, next_of_rows, numbers_of, read, rules)

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
BETWEEN = (ALPHA, NEW, BETA, GAMMA)
EXCHANGED = (BETA, ALPHA, GAMMA)
WORD = ", kept"
"""What an author adds to a line that no other line of the file holds, with the row's place after it."""


def rows_of(scene: Scene, file: str = "list.md") -> tuple[int, ...]:
    return numbers_of(scene.text(file))


def listed(world, old: tuple[int, ...], items: tuple[str, ...], now: tuple[int, ...], shape: str = "list") -> Scene:
    """A file of `old` rows in `HEAD`; the tree holds `items`, and the rows `now`."""
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(*old)})
    scene.items(*items)
    scene.write(name, text(*now))
    return scene


TOLD = [
    ((1, 2), INSERTED, (1, 2), (2, 3)),
    ((1, 2), INSERTED, (2, 3), (2, 3)),
    ((1, 2), INSERTED, (2, 3, 4), (2, 3, 4)),
    ((1, 2), INSERTED, (1, 2, 4), (2, 3, 4)),
    ((1, 2, 3), INSERTED, (2, 1, 3), (3, 2, 4)),
    ((1, 2, 3), INSERTED, (3, 2, 4), (3, 2, 4)),
    ((1, 2), INSERTED, (2, 3, 3), (2, 3, 3)),
    ((1, 2, 3), BETWEEN, (1, 2, 3), (1, 3, 4)),
    ((1, 2, 3), BETWEEN, (3, 4), (3, 4)),
    ((1, 2), START, (1, 1, 2), (1, 1, 2)),
    ((1, 2), BETWEEN, (1, 1, 3), (1, 1, 3)),
]
"""Rows of `HEAD`, the items now, the rows now, and the rows once `tessr fix` has run: nothing is asked."""


@pytest.mark.parametrize("old, items, now, fixed", TOLD, ids=lambda value: "".join(map(str, value))[:18])
def test_a_list_that_reads_one_way_is_repaired_or_left(world, old, items, now, fixed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = listed(world, old, items, now)
    scene.fix()
    assert rows_of(scene) == fixed
    assert scene.found() == []
    assert not scene.fix()


ASKED = [
    ((1, 2), INSERTED, (1, 2, 3), (1, 2, 3)),
    ((1, 2), INSERTED, (3, 1, 2), (1, 2, 3)),
    ((1, 2), INSERTED, (2,), (2,)),
    ((1, 2), INSERTED, (3,), (3,)),
    ((1, 2), INSERTED, (3, 3), (3,)),
    ((1, 2), INSERTED, (2, 2), (2,)),
    ((1, 2), INSERTED, (1, 1, 2), (1, 2)),
    ((1, 2), EXCHANGED, (1, 2), (1, 2)),
    ((1, 2), EXCHANGED, (2, 1), (1, 2)),
    ((1, 2), EXCHANGED, (1, 2, 2), (1, 2)),
    ((1, 2), EXCHANGED, (1, 1, 2), (1, 2)),
    ((1, 2), (NEW, TWO, *START), (2, 3), (2, 3)),
    ((1, 2, 3), INSERTED, (1, 2, 4), (1, 2, 4)),
    ((1, 2, 3), INSERTED, (3, 4), (3, 4)),
    ((1, 2), BETWEEN, (1, 2, 3), (2, 3)),
    ((1, 2), BETWEEN, (1, 1), (1,)),
    ((1, 2), (ALPHA, GAMMA), (2, 2), (2,)),
    ((1,), (NEW, BETA, GAMMA), (1, 1), (1,)),
    ((1, 2), (BETA, GAMMA, NEW), (1, 1, 3), (1, 3)),
]
"""Rows of `HEAD`, the items now, the rows now, and the numbers whose rows are asked about."""


def asked_together(scene: Scene, name: str, numbers: tuple[int, ...]) -> None:
    """The rows of `numbers`, and no other, are asked about, `tessr fix` writing nothing."""
    lines = lines_of(scene.text(name), *numbers)
    before = scene.asked()
    assert [one.line for one in before] == lines, before
    assert {one.next for one in before} == {next_of_rows(len(lines))}
    assert not scene.fix() and scene.tessr("fix").code == 1
    assert scene.asked() == before


@pytest.mark.parametrize("old, items, now, asked", ASKED, ids=lambda value: "".join(map(str, value))[:18])
def test_a_list_that_reads_two_ways_or_none_is_asked_about_together(world, old, items, now, asked):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    asked_together(listed(world, old, items, now), "list.md", asked)


@pytest.mark.parametrize("shape", ROWS)
def test_every_shape_of_lines_alike_is_asked_about(world, shape):
    # refs: ADR-6.2
    asked_together(listed(world, (1, 2), INSERTED, (1, 2, 3), shape), ROWS[shape][0], (1, 2, 3))


def test_after_two_insertions_and_two_fixes_a_list_is_asked_about(world):
    # refs: AC-draft-e3d8c0-1
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.fix()
    scene.items(NEW, TWO, *START)
    scene.fix()
    asked_together(scene, "list.md", (2, 3))


def sentence(address: str) -> str:
    return f"See {address} for the cache.\n"


def lone(world, items: tuple[str, ...], line: str, more: dict[str, str] | None = None) -> Scene:
    """One sentence that cites the first item in `HEAD`; the tree holds `items` and `line`."""
    scene = Scene(world, {"notes.md": sentence(at(1)), **(more or {})})
    scene.items(*items)
    scene.write("notes.md", line)
    return scene


NOT_OWED = {
    "the section has not moved": (START, sentence(at(2))),
    "an item added below it": (BETWEEN, sentence(at(2))),
    "another entry": (INSERTED, sentence(at(1, 2))),
    "one more word": (INSERTED, "See DEC-1.4 for the whole cache.\n"),
    "repaired": (INSERTED, sentence(at(2))),
}


@pytest.mark.parametrize("why", NOT_OWED)
def test_a_line_whose_meaning_is_told_is_not_asked_about(world, why):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    items, line = NOT_OWED[why]
    scene = lone(world, items, line)
    assert scene.found() == []
    assert not scene.fix()


@pytest.mark.parametrize("number", [3, 4])
def test_another_item_of_the_entry_is_asked_about_while_its_own_has_moved(world, number):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    (question,) = lone(world, INSERTED, sentence(at(number))).asked()
    assert (question.expected, question.found) == (at(2), at(number))


def test_the_question_of_a_line_says_both_meanings_and_what_to_do_for_each(world):
    # refs: ADR-6.2, ADR-26
    scene = lone(world, (NEW, TWO, *START), sentence(at(2)))
    (question,) = scene.asked()
    assert question.message == (f'{at(2)} is "{TWO}" now, and in HEAD this line cites "{ALPHA}", which is at {at(3)} '
                                "now: nothing tells which one it means")
    assert question.next == next_of_a_line(ALPHA, at(3), TWO)
    printed = scene.tessr("check").err
    assert f"notes.md:1:5: {question.message}; expected {at(3)}, found {at(2)}." in printed, printed


def test_the_question_of_a_row_says_what_it_cites_now_and_what_such_rows_cited(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, ADR-26
    scene = listed(world, (1, 2), INSERTED, (1, 2, 3))
    for question, number, item in zip(scene.asked(), (1, 2, 3), INSERTED):
        assert question.message == (f'{at(number)} is "{item}" now, and nothing tells whether these 3 lines were '
                                    f'repaired since HEAD, where such lines cite "{ALPHA}", at {at(2)} now, and '
                                    f'"{BETA}", at {at(3)} now')
        assert (question.expected, question.found) == ("a line that tells", at(number))
    printed = scene.tessr("check").err
    assert f"at {at(3)} now; expected a line that tells, found DEC-1.1.\n  next: {next_of_rows(3)}\n" in printed


NAMED = {
    "each once, though two rows cite it": ((1, 1, 2), INSERTED, (1, 1, 2, 2, 3), [(ALPHA, at(2)), (BETA, at(3))], 0),
    "in the order of the rows": ((2, 1), INSERTED, (3, 2, 1), [(BETA, at(3)), (ALPHA, at(2))], 0),
    "not one that has not moved": ((1, 2), BETWEEN, (1, 2, 3), [(BETA, at(3))], 0),
    "three of them": ((1, 2, 3), INSERTED, (1, 2, 3, 4), [(ALPHA, at(2)), (BETA, at(3)), (GAMMA, at(4))], 0),
}
"""Rows of `HEAD`, the items now, the rows now, the sections that the question names, and how many more."""


@pytest.mark.parametrize("why", NAMED)
def test_the_question_of_rows_names_the_moved_sections_that_they_cited(world, why):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    old, items, now, *named = NAMED[why]
    asked = listed(world, old, items, now).asked()
    assert asked and [cited_in_head(one.message) for one in asked] == [tuple(named)] * len(asked)


def test_the_question_of_rows_names_three_of_the_five_sections_that_moved(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    five = ("One.", "Two.", "Three.", "Four.", "Five.")
    scene = Scene(world)
    scene.items(*five)
    scene.write("list.md", bare(1, 2, 3, 4, 5))
    scene.commit("five items and their rows")
    assert scene.found("HEAD") == []
    scene.items(NEW, *five)
    scene.write("list.md", bare(1, 2, 3, 4, 5, 6))
    asked = scene.asked()
    assert len(asked) == 6
    assert {str(cited_in_head(one.message)) for one in asked} == {
        str(([("One.", at(2)), ("Two.", at(3)), ("Three.", at(4))], 2))}


def test_the_question_of_one_row_alone_speaks_of_one_line(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, ADR-26
    (question,) = listed(world, (1, 2), INSERTED, (2,)).asked()
    assert question.message.startswith(
        f'{at(2)} is "{ALPHA}" now, and nothing tells whether this line was repaired'), question.message
    assert cited_in_head(question.message) == ([(ALPHA, at(2)), (BETA, at(3))], 0)
    assert question.next == next_of_rows(1)


@pytest.mark.parametrize("answer", [sentence(at(3)), "See DEC-1.2 for the cache, now.\n"], ids=["address", "word"])
def test_each_answer_to_the_question_of_a_line_settles_it(world, answer):
    # refs: AC-draft-e3d8c0-1
    scene = lone(world, (NEW, TWO, *START), sentence(at(2)))
    assert len(scene.asked()) == 1
    scene.write("notes.md", answer)
    assert scene.found() == []
    assert not scene.fix()
    scene.commit("answered")
    assert scene.found("HEAD") == []


def answered(text: str, line: int, number: int) -> str:
    """`text` whose line `line` cites `number`, with a word no other line holds."""
    lines = text.splitlines()
    lines[line - 1] = re.sub(r"DEC-1\.\d+", at(number), lines[line - 1]) + f"{WORD} {line}"
    return "\n".join(lines) + "\n"


MEANT = {
    "a row added on top of a repaired list": ((1, 2), INSERTED, (1, 2, 3), (NEW, ALPHA, BETA)),
    "a repaired list sorted, a row added": ((1, 2), INSERTED, (3, 1, 2), (BETA, NEW, ALPHA)),
    "one row of two repaired": ((1, 2), INSERTED, (2, 2), (ALPHA, BETA)),
    "a row added on top of a list as it was": ((1, 2), INSERTED, (1, 1, 2), (NEW, ALPHA, BETA)),
    "two items exchanged, no row repaired": ((1, 2), EXCHANGED, (1, 2), (ALPHA, BETA)),
    "two items exchanged, both rows repaired": ((1, 2), EXCHANGED, (2, 1), (ALPHA, BETA)),
    "repaired once, then moved again": ((1, 2), (NEW, TWO, *START), (2, 3), (ALPHA, BETA)),
    "one row out, the other repaired": ((1, 2), INSERTED, (2,), (ALPHA,)),
    "one row out, the other as it was": ((1, 2), INSERTED, (2,), (BETA,)),
    "the first row out, the other repaired": ((1, 2), INSERTED, (3,), (BETA,)),
}
"""Rows of `HEAD`, the items now, the rows now, and the item that the author means by each row."""


def cited(scene: Scene, items: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(items[number - 1] for number in rows_of(scene))


@pytest.mark.parametrize("why", MEANT)
def test_the_rows_answered_in_one_edit_leave_every_row_on_its_item(world, why):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    old, items, now, meant = MEANT[why]
    scene = listed(world, old, items, now)
    text = scene.text("list.md")
    for question in scene.asked():
        row = question.line - 3
        text = answered(text, question.line, items.index(meant[row]) + 1)
    scene.write("list.md", text)
    assert scene.found() == []
    assert not scene.fix()
    assert cited(scene, items) == meant


@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["the first first", "the last first"])
@pytest.mark.parametrize("why", ["repaired once, then moved again", "two items exchanged, no row repaired",
                                 "two items exchanged, both rows repaired", "one row of two repaired"])
def test_of_two_rows_with_none_added_the_first_answered_alone_leaves_the_other_asked_about(world, why, order):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """After each answer the author runs `tessr fix`, as he would between two edits."""
    old, items, now, meant = MEANT[why]
    scene = listed(world, old, items, now)
    lines = [question.line for question in scene.asked()]
    assert len(lines) == 2
    for place in order:
        line = lines[place]
        assert line in [question.line for question in scene.asked()]
        scene.write("list.md", answered(scene.text("list.md"), line, items.index(meant[line - 3]) + 1))
        assert not scene.fix()
    assert scene.found() == []
    assert cited(scene, items) == meant


def test_a_word_on_the_second_row_leaves_the_two_others_asked_about(world):
    # refs: AC-draft-e3d8c0-1
    scene = listed(world, (1, 2), INSERTED, (1, 2, 3))
    scene.write("list.md", answered(scene.text("list.md"), 4, 2))
    assert [one.location for one in scene.asked()] == ["list.md:3:3", "list.md:5:3"]
    assert not scene.fix()


def test_a_word_on_the_first_row_leaves_two_repaired_rows(world):
    # refs: ADR-6.2
    scene = listed(world, (1, 2), INSERTED, (1, 2, 3))
    scene.write("list.md", answered(scene.text("list.md"), 3, 1))
    assert scene.found() == []
    assert not scene.fix()


def first_action(scene: Scene, question) -> None:
    """What a reader who judges nothing does with a question: the first thing its `next:` says."""
    offered = re.match(r'if you meant "[^"]*": write (DEC-\d+\.\d+);', question.next)
    lines = scene.text(question.file).splitlines()
    line = lines[question.line - 1]
    lines[question.line - 1] = line.replace(question.found, offered[1]) if offered else f"{line}{WORD} {question.line}"
    scene.write(question.file, "\n".join(lines) + "\n")


@pytest.mark.parametrize("state", list(range(len(ASKED))) + ["a line"])
def test_an_agent_that_follows_the_printed_lines_blindly_reaches_green(world, state):
    # refs: ADR-6.2, ADR-26
    """Each round does all that one `check` prints: no question comes back, and none hands a row to `tessr fix`."""
    if state == "a line":
        scene = lone(world, (NEW, TWO, *START), sentence(at(2)))
    else:
        old, items, now, _ = ASKED[state]
        scene = listed(world, old, items, now)
    questions = scene.asked()
    assert questions
    for question in questions:
        first_action(scene, question)
    assert scene.found() == []
    assert not scene.fix()


def test_an_agent_that_only_runs_fix_changes_nothing_and_stays_red(world):
    # refs: ADR-6.2, ADR-26
    scene = listed(world, (1, 2), INSERTED, (1, 2, 3))
    before = scene.contents()
    plan = scene.tessr("fix", "--plan", "--json").json()["fix_plan"]
    assert (plan["planned"], plan["diff"]) == (0, ""), plan
    for _ in range(3):
        assert scene.tessr("fix").code == 1
    assert scene.contents() == before
    assert len(scene.asked()) == 3


def test_sync_leaves_the_rows_that_are_asked_about(world):
    # refs: ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2), "notes.md": sentence(at(1))})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 2, 3))
    scene.tessr("sync")
    assert scene.text("list.md") == bare(1, 2, 3)
    assert scene.text("notes.md") == sentence(at(2)), "`sync` repaired nothing: the case proves nothing"


def every_state():
    """Every list of one to three rows over every change of the items, from two rows of `HEAD`."""
    for items in (INSERTED, EXCHANGED, BETWEEN, (BETA, GAMMA), (ALPHA, GAMMA), (NEW, TWO, *START), (GAMMA, ALPHA, BETA)):
        for size in (1, 2, 3):
            for now in itertools.product(range(1, 6), repeat=size):
                if max(now) <= len(items):
                    yield items, now


def test_every_small_list_is_read_as_the_decision_says_and_one_edit_answers_it(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Each state in an Entry and a file of its own, so that one `check` reads them all."""
    states = list(every_state())[::2]
    scene, owed, text = Scene(world), Counter(), {}
    numbers = range(3, 3 + len(states))
    for number in numbers:
        scene.write(f"docs/dec/DEC-{number}.md", rules(*START, number=number))
        scene.write(f"lists/{number}.md", bare(1, 2).replace("DEC-1.", f"DEC-{number}."))
    adopted = scene.tessr("adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out
    scene.commit("a list for each state")
    for number, (items, now) in zip(numbers, states):
        file = f"lists/{number}.md"
        text[file] = bare(*now).replace("DEC-1.", f"DEC-{number}.")
        scene.write(f"docs/dec/DEC-{number}.md", rules(*items, number=number))
        scene.write(file, text[file])
        for (row, verdict), times in read(START, (1, 2), items, now).owed(now).items():
            owed[file, row, f"DEC-{number}.{verdict}" if isinstance(verdict, int) else verdict] = times
    found = scene.found()
    said = Counter((one.file, int(text[one.file].splitlines()[one.line - 1].rsplit(".", 1)[1]),
                    f"DEC-{one.file[6:-3]}.{one.verdict}" if one.next == FIX else one.verdict) for one in found)
    by_state = {f"lists/{number}.md": state for number, state in zip(numbers, states)}
    wrong = [(by_state[key[0]], *key[1:], owed[key], said[key]) for key in sorted(owed.keys() | said.keys())
             if owed[key] != said[key]]
    assert not wrong, f"{len(wrong)} of {len(states)} lists, the first (state, row, verdict, owed, said): {wrong[:5]}"
    asked = [one for one in found if one.asks]
    assert len(asked) > 5 and len(found) - len(asked) > 5
    for question in asked:
        first_action(scene, question)
    assert not any(one.asks for one in scene.found()), "a list is asked about after every row of it was answered"
    scene.fix()
    assert all(one.waits or one.verdict == "refused" for one in scene.found())


def test_the_rows_of_a_json_list_are_answered_by_a_commit_without_them(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    """No word can be added there. The last row, whose item has not moved, is not asked about."""
    rows = json_list
    scene = Scene(world, {"rules.json": rows(1, 2, 3)})
    scene.items(*EXCHANGED)
    assert [one.line for one in scene.asked()] == [2, 3]
    assert not scene.fix()
    scene.write("rules.json", rows(3))
    assert scene.found() == []
    scene.commit("two items exchanged, their rows out")
    scene.write("rules.json", rows(2, 1, 3))
    assert scene.found() == []
    scene.commit("the two rows again")
    assert scene.found("HEAD") == []
    scene.items(NEW, *EXCHANGED)
    assert scene.fix() and numbers_of(scene.text("rules.json")) == (3, 2, 4)
    assert scene.found() == []


def test_two_rows_of_a_json_list_whose_items_are_exchanged_are_both_asked_about(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    """The last one has no comma, and is alike to the other all the same: the way out is a commit without them."""
    scene = Scene(world, {"rules.json": json_list(1, 2)})
    scene.items(*EXCHANGED)
    asked = scene.asked()
    assert [(one.line, one.next) for one in asked] == [(2, next_of_rows(2)), (3, next_of_rows(2))]
    assert [cited_in_head(one.message)[0] for one in asked] == [[(ALPHA, at(2)), (BETA, at(1))]] * 2
    assert not scene.fix()
    scene.write("rules.json", json_list())
    assert scene.found() == []
    scene.commit("two items exchanged, their rows out")
    scene.write("rules.json", json_list(2, 1))
    assert scene.found() == []
    scene.commit("the two rows again")
    assert scene.found("HEAD") == []
    scene.items(NEW, *EXCHANGED)
    assert scene.fix() and scene.text("rules.json") == json_list(3, 2)
    assert scene.found() == []


def test_a_line_alone_in_a_json_list_is_answered_by_a_commit_without_it(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    scene = Scene(world, {"rules.json": json_list(1)})
    scene.items(*INSERTED)
    scene.write("rules.json", json_list(3))
    (question,) = scene.asked()
    assert question.next == next_of_a_line(ALPHA, at(2), BETA)
    scene.write("rules.json", json_list())
    assert scene.found() == []
    scene.commit("an item inserted, without the line")
    scene.write("rules.json", json_list(3))
    assert scene.found() == [] and not scene.fix()
    scene.commit("the line again")
    assert scene.found("HEAD") == []
    scene.items(TWO, *INSERTED)
    assert scene.fix() and scene.text("rules.json") == json_list(4)
    assert scene.found() == []


def test_the_way_out_of_a_file_that_takes_no_word_ends_green_from_every_list_asked_about(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    """As the `next:` says, to its end: the rows asked about are out, and it is committed; they are written again with
    the addresses that their author means, whichever they are, and it is committed. Nothing more is asked, and the next
    insertion is repaired. Each list is in a file and an Entry of its own."""
    scene, draw = Scene(world), random.Random(5)
    numbers = range(3, 3 + len(ASKED))

    def put(number: int, items: tuple[str, ...], rows: tuple[int, ...]) -> None:
        scene.write(f"docs/dec/DEC-{number}.md", rules(*items, number=number))
        scene.write(f"lists/{number}.json", json_list(*rows).replace("DEC-1.", f"DEC-{number}."))

    for number, (old, *_) in zip(numbers, ASKED):
        put(number, START, old)
    adopted = scene.tessr("adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out
    scene.commit("a list for each question")
    for number, (_, items, now, _) in zip(numbers, ASKED):
        put(number, items, now)
    asked = {number: [] for number in numbers}
    for one in scene.asked():
        asked[int(one.file[6:-5])].append(one.line - 2)
    assert all(asked.values()), asked
    left, again = {}, {}
    for number, (_, items, now, _) in zip(numbers, ASKED):
        left[number] = tuple(row for place, row in enumerate(now) if place not in asked[number])
        again[number] = tuple(draw.randint(1, len(items)) if place in asked[number] else row for place, row in enumerate(now))
        put(number, items, left[number])
    assert scene.found() == []
    scene.commit("the changes, without the rows asked about")
    assert scene.found("HEAD") == []
    for number, (_, items, _, _) in zip(numbers, ASKED):
        put(number, items, again[number])
    assert scene.found() == [] and not scene.fix()
    scene.commit("the rows again")
    assert scene.found("HEAD") == []
    for number, (_, items, _, _) in zip(numbers, ASKED):
        put(number, ("Later.", *items), again[number])
    scene.fix()
    wrong = [(ASKED[number - 3], again[number], got) for number in numbers if (
        got := numbers_of(scene.text(f"lists/{number}.json").replace(f"DEC-{number}.", "DEC-1."))) != tuple(
        row + 1 for row in again[number])]
    assert not wrong, wrong
    assert scene.found() == []


def test_a_row_and_its_copy_whose_item_is_gone_are_both_refused(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-draft-8a5aff-1
    """Nothing is at their address, so a question would have no address to offer."""
    scene = listed(world, (1, 2), (ALPHA,), (1, 2, 2))
    refused = [(one.line, one.code) for one in scene.found()]
    assert refused == [(4, "E-CITE-IDENTITY"), (5, "E-CITE-IDENTITY")]
    assert not scene.fix()
    scene.write("list.md", bare(1))
    assert scene.found() == []


def test_no_two_rows_of_the_same_bytes_get_two_answers(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-draft-8a5aff-1
    """From rows 1, 2, 3, every list with one row written twice, over changes of the items: no reference is asked."""
    changes = (INSERTED, BETWEEN, EXCHANGED, (BETA, GAMMA), (ALPHA, GAMMA), (ALPHA, BETA, NEW), (NEW, BETA, GAMMA))
    states = [(items, rows) for items in changes for twice in range(1, len(items) + 1)
              for rows in ((twice, twice), (twice, twice, 1), (1, twice, 3, twice)) if max(rows) <= len(items)]
    scene = Scene(world)
    for number in range(3, 3 + len(states)):
        scene.write(f"docs/dec/DEC-{number}.md", rules(*START, number=number))
        scene.write(f"lists/{number}.md", bare(1, 2, 3).replace("DEC-1.", f"DEC-{number}."))
    adopted = scene.tessr("adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out
    scene.commit("a list for each state")
    for number, (items, rows) in enumerate(states, 3):
        scene.write(f"docs/dec/DEC-{number}.md", rules(*items, number=number))
        scene.write(f"lists/{number}.md", bare(*rows).replace("DEC-1.", f"DEC-{number}."))
    told = {(int(one.file[6:-3]), one.line - 3): (one.code, one.expected, one.next) for one in scene.found()}
    two = [(states[number - 3], row, answers) for number, (_, rows) in enumerate(states, 3) for row in set(rows)
           if len(answers := {told.get((number, place)) for place, other in enumerate(rows) if other == row}) > 1]
    assert not two, f"{len(two)} of {len(states)} lists: {two[:5]}"
    assert len({number for number, _ in told}) > 10, "nothing is said of most lists: the case proves nothing"


@pytest.mark.parametrize("held", [True, False], ids=["another item holds the address", "none does"])
def test_a_citation_whose_item_was_taken_out_is_taken_out_as_the_refusal_says(world, held):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, ADR-26
    gone, left, items = (1, 2, (BETA, GAMMA)) if held else (3, 1, (ALPHA, BETA))
    scene = Scene(world, {"list.md": bare(1, 2) if held else bare(1, 3)})
    scene.items(*items)
    (refused,) = [one for one in scene.found() if one.code == "E-CITE-IDENTITY"]
    assert refused.found and refused.line == lines_of(scene.text("list.md"), gone)[0]
    clauses = refused.next.split("; ")
    assert clauses[-1] == "if it was taken out: take this citation out"
    assert len(clauses) == (3 if held else 2), refused.next
    scene.write("list.md", bare(left))
    scene.fix()
    assert numbers_of(scene.text("list.md")) == (1,)
    assert scene.found() == []
    assert not scene.fix()
