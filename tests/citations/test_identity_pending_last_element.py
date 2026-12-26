"""A list whose rows end with a mark that its last row lacks, or has another one for (ADR-6.2, "Which line it is"): a
JSON list, a list ending `;` … `.`, a table so written. A row that becomes the last one, or stops being it, is still the
row that it was, so such a list is read as the same list with no mark, and a repair leaves each mark in its place."""

from __future__ import annotations

import itertools

import pytest

from support.pending import (ALPHA, BETA, GAMMA, MARKED, NEW, TWO, Scene, at, bare, json_list, next_of_rows, numbers_of,
                             rules)
from support.pendinghistories import Campaign
from support.world import write_lf

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
EXCHANGED = (BETA, ALPHA, GAMMA)
SHAPES = pytest.mark.parametrize("shape", MARKED)


def said(scene: Scene, tree: str = "worktree") -> list[object]:
    return [one.verdict for one in scene.found(tree)]


def listed(world, shape: str, old: tuple[int, ...], items: tuple[str, ...], now: tuple[int, ...]):
    """A file of `old` rows in `HEAD`; the tree holds `items`, and the rows `now`: the scene, the file and its text."""
    name, text = MARKED[shape]
    scene = Scene(world, {name: text(*old)})
    scene.items(*items)
    scene.write(name, text(*now))
    return scene, name, text


def right_then_and_committed(scene: Scene) -> None:
    assert scene.found() == []
    assert not scene.fix()
    scene.commit("a change")
    assert scene.found("HEAD") == []


@SHAPES
@pytest.mark.parametrize("old, now", [((2, 1), (2,)), ((2, 1, 1), (2,)), ((1, 2), (2,))],
                         ids=["the last row out", "the last two out", "the first out"])
def test_an_item_taken_out_with_its_row_leaves_the_other_row_repaired(world, shape, old, now):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    """`Alpha.` and its rows go in one edit. `Beta.` is the item 1 now, and its row still says 2."""
    scene, name, text = listed(world, shape, old, (BETA, GAMMA), now)
    assert said(scene) == [1]
    assert scene.fix() and scene.text(name) == text(1)
    right_then_and_committed(scene)


@SHAPES
@pytest.mark.parametrize("old, owed", [
    ((2, 1), ["waits for 1", "refused"]), ((1, 2), ["refused", "waits for 1"]),
    ((2, 1, 1), ["waits for 1", "refused", "refused"])], ids=["the last", "the first", "the last two"])
def test_the_row_whose_item_is_gone_comes_first_and_the_other_one_waits(world, shape, old, owed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """`Alpha.` alone goes. `tessr fix` writes nothing beside a refused row; once the rows are out, as the `next:` of
    each says, the row left is repaired."""
    scene, name, text = listed(world, shape, old, (BETA, GAMMA), old)
    assert said(scene) == owed
    assert not scene.fix()
    found = scene.found()
    gone = [one for one in found if one.verdict == "refused"]
    (waits,) = [one for one in found if one.waits]
    assert waits.next in {f"answer line {one.line} first" for one in gone}
    assert all(one.next.endswith("; if it was taken out: take this citation out") for one in gone)
    scene.write(name, text(2))
    assert scene.fix() and scene.text(name) == text(1)
    right_then_and_committed(scene)


@SHAPES
@pytest.mark.parametrize("now", [(1, 3, 1), (1, 1, 3)], ids=["at the end", "on top"])
def test_a_new_item_with_its_row_leaves_no_wrong_row_unasked(world, shape, now):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Rows 1, 3; `New.` comes above `Alpha.`, with a row 1. `Alpha.`, `Gamma.` and `New.` are at 2, 4 and 1."""
    scene, name, text = listed(world, shape, (1, 3), INSERTED, now)
    scene.fix()
    meant = (2, 4, 1) if now[-1] == 1 else (1, 2, 4)
    asked = {one.line for one in scene.found() if one.asks}
    lines = [number for number, line in enumerate(scene.text(name).splitlines(), 1) if "DEC-" in line]
    wrong = [line for line, left, right in zip(lines, numbers_of(scene.text(name)), meant, strict=True)
             if left != right and line not in asked]
    assert not wrong, f"lines {wrong} of {scene.text(name)!r} are on another item, and nothing is asked"


@SHAPES
def test_a_mark_changed_on_a_row_tells_nothing(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Rows 1, 2 whose items are exchanged are both asked about. A row added below gives the last one the mark of the
    others, and answers nothing: the three are asked about."""
    scene, name, text = listed(world, shape, (1, 2), EXCHANGED, (1, 2))
    assert [one.next for one in scene.asked()] == [next_of_rows(2)] * 2
    scene.write(name, text(1, 2, 3))
    assert [one.next for one in scene.asked()] == [next_of_rows(3)] * 3
    assert not scene.fix()


@pytest.mark.parametrize("was, now", [(".", ";"), ("", ","), (";", "")])
def test_a_sentence_whose_last_mark_alone_changed_is_the_line_that_it_was(world, was, now):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The repair writes the number, and keeps the mark that the author gave."""
    scene = Scene(world, {"notes.md": f"See {at(1)} for the cache{was}\n"})
    scene.items(*INSERTED)
    scene.write("notes.md", f"See {at(1)} for the cache{now}\n")
    assert said(scene) == [2]
    assert scene.fix() and scene.text("notes.md") == f"See {at(2)} for the cache{now}\n"
    right_then_and_committed(scene)


def test_a_mark_inside_a_line_is_a_part_of_it(world):
    # refs: ADR-6.2
    """Two sentences that differ by a mark which does not end the line are two lines, each with no other alike."""
    scene = Scene(world, {"notes.md": f"See {at(1)}, for it.\n\nSee {at(2)} for it.\n"})
    scene.items(*EXCHANGED)
    assert said(scene) == [2, 1]
    assert scene.fix() and numbers_of(scene.text("notes.md")) == (2, 1)
    right_then_and_committed(scene)


def test_a_list_of_windows_lines_is_read_the_same(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    def written(scene: Scene, *numbers: int) -> bytes:
        data = json_list(*numbers).replace("\n", "\r\n").encode()
        (scene.repo / "rules.json").write_bytes(data)
        return data

    scene = Scene(world)
    scene.git("config", "core.autocrlf", "false")
    written(scene, 2, 1)
    scene.commit("a list")
    assert scene.found("HEAD") == []
    scene.items(BETA, GAMMA)
    written(scene, 2)
    assert scene.fix()
    left = (scene.repo / "rules.json").read_bytes()
    assert left == written(scene, 1)
    right_then_and_committed(scene)


@SHAPES
def test_a_row_left_unrepaired_is_refused_in_the_commit_that_gives_it_another_mark(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The row 1, alone; `New.` is inserted and a row 4 is added below, the first row left as it was. It has now the mark
    of a row that another one follows, and still cites `Alpha.`: the check of the commit is the one that CI runs."""
    scene, name, text = listed(world, shape, (1,), INSERTED, (1, 4))
    assert said(scene) == [2]
    scene.commit("past the hook")
    assert said(scene, "HEAD") == [2], f"{scene.text(name)!r} is wrong, and the commit is green"
    assert scene.fix() and scene.text(name) == text(2, 4)
    right_then_and_committed(scene)


CHANGES = (INSERTED, (ALPHA, NEW, BETA, GAMMA), EXCHANGED, (BETA, GAMMA), (ALPHA, GAMMA), (NEW, TWO, *START), (GAMMA, ALPHA, BETA))


def every_change():
    """From five lists of `HEAD`, the items after one change, and the rows as they are now."""
    for old in ((1,), (1, 2), (2, 1), (1, 3), (1, 1, 2)):
        for items in CHANGES:
            for size in (1, 2, 3):
                for now in itertools.product(range(1, len(items) + 1), repeat=size):
                    yield old, items, now


@pytest.mark.parametrize("tree", ["worktree", "HEAD"])
def test_a_list_gets_the_same_verdicts_with_its_marks_and_without_them(world, tree):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """One change in nine, each in an Entry of its own, cited by the same rows with each kind of mark and with none; and
    `tessr fix` writes the same numbers in all of them, each mark in its place. So it is once the change is committed past
    the hook, where a row whose mark alone changed is not written anew: git's blame gives it to that commit."""
    scene, changes = Scene(world), list(every_change())[::11]
    texts = {"bare": bare} | {shape: text for shape, (_, text) in MARKED.items()}

    def put(number: int, items: tuple[str, ...], rows: tuple[int, ...]) -> None:
        write_lf(scene.repo / f"docs/dec/DEC-{number}.md", rules(*items, number=number))
        for shape, text in texts.items():
            scene.write(file(shape, number), text(*rows).replace("DEC-1.", f"DEC-{number}."))

    def file(shape: str, number: int) -> str:
        return f"{shape.replace(' ', '-')}/{number}.md"

    for number, (old, _, _) in enumerate(changes, 3):
        put(number, START, old)
    adopted = scene.tessr("adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out
    scene.commit("a list for each change, written four times")
    for number, (_, items, now) in enumerate(changes, 3):
        put(number, items, now)
    if tree == "HEAD":
        scene.commit("each change, past the hook")

    def verdicts() -> dict[str, list]:
        lines = {file(shape, number): [line for line, words in enumerate(text(*now).splitlines(), 1) if "DEC-" in words]
                 for number, (*_, now) in enumerate(changes, 3) for shape, text in texts.items()}
        out: dict[str, list] = {name: [] for name in lines}
        for one in scene.found(tree):
            place = lines[one.file].index(one.line)
            waited = lines[one.file].index(int(one.next.split()[2])) if one.waits else None
            out[one.file].append((place, one.code, one.expected, one.message.replace(f"line {one.next.split()[2]}", "")
                                  if one.waits else one.message, waited if one.waits else one.next))
        return out

    def differing(got: dict[str, object]) -> list[str]:
        return [f"{changes[number - 3]}: {shape}: {got[file(shape, number)]}, with no mark: {got[file('bare', number)]}"
                for number in range(3, 3 + len(changes)) for shape in MARKED
                if got[file(shape, number)] != got[file("bare", number)]]

    before = verdicts()
    wrong = differing(before)
    assert not wrong, f"{len(wrong)} lists of {len(changes) * len(MARKED)}, the first: {wrong[:3]}"
    asked = sum(any(one[2] == "a line that tells" for one in found) for found in before.values())
    assert asked > 50 and sum(not found for found in before.values()) > 50, "the changes prove too little"
    scene.fix()
    left = {file(shape, number): numbers_of(scene.text(file(shape, number)).replace(f"DEC-{number}.", "DEC-1."))
            for number in range(3, 3 + len(changes)) for shape in texts}
    assert not (wrong := differing(left)), wrong[:3]
    moved = [name for name, rows in left.items() if scene.text(name) != texts[name.split("/")[0].replace("-", " ")](
        *rows).replace("DEC-1.", f"DEC-{name.split('/')[1][:-3]}.")]
    assert not moved, f"`tessr fix` changed more than a number in {moved[:3]}"
    assert not scene.fix(), "`tessr fix`, run again, changed a file"


@pytest.mark.parametrize("seed", [21])
def test_an_author_of_one_change_by_commit_never_ends_on_a_wrong_item_unasked_in_such_a_list(world, seed):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    told = Campaign(world, seed, histories=80, steps=4, one=True, shapes=tuple(MARKED)).run()
    assert told.shown == []
    assert told.unread == [] and told.written_twice == []
    assert told.asked_again == [] and told.red_once_committed == []
    assert told.ends["right"] > 60 and told.answered > 5 and told.commits == 4, told
