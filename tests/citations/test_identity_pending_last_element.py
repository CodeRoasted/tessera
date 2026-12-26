"""The last element of a list whose other rows end with a separator, as in JSON: one author, one change by commit (ADR-6.2, "what
it guarantees"). A row that becomes the last one, or stops being it, is still the row that it was."""

from __future__ import annotations

import pytest

from support.pending import ALPHA, BETA, GAMMA, NEW, Scene, at, numbers_of

NAME = "rules.json"


def listed(*numbers: int) -> str:
    return "[\n" + ",\n".join(f'  "{at(number)}"' for number in numbers) + "\n]\n"


def semicolons(*numbers: int) -> str:
    return "# List\n\n" + ";\n".join(f"- {at(number)}" for number in numbers) + ".\n"


def said(scene: Scene) -> list[object]:
    return [one.verdict for one in scene.found()]


@pytest.mark.parametrize(("name", "text"), [(NAME, listed), ("list.md", semicolons)], ids=["json", "semicolons"])
def test_an_item_taken_out_with_the_last_row_leaves_no_wrong_row_unasked(world, name, text):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    """Rows 2, 1: `Alpha.` and its row go in one edit. `Beta.` is the item 1 now, and its row still says 2."""
    scene = Scene(world, {name: text(2, 1)})
    scene.items(BETA, GAMMA)
    scene.write(name, text(2))
    scene.fix()
    assert numbers_of(scene.text(name)) == (1,) or "asked" in said(scene)


def test_the_rows_of_an_item_taken_out_one_by_one_leave_no_wrong_row_unasked(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Rows 2, 1, 1: `check` refuses the rows 1 and tells the row 2 to wait for them; both are taken out as it says."""
    scene = Scene(world, {NAME: listed(2, 1, 1)})
    scene.items(BETA, GAMMA)
    assert not scene.fix() and said(scene) == ["waits for 1", "refused", "refused"]
    scene.write(NAME, listed(2))
    scene.fix()
    assert numbers_of(scene.text(NAME)) == (1,) or "asked" in said(scene)


def test_a_new_item_with_its_row_at_the_end_leaves_no_wrong_row_unasked(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Rows 1, 3: `New.` comes above `Alpha.` with the row 1 at the end. `Gamma.` is the item 4 now, and its row says 3."""
    scene = Scene(world, {NAME: listed(1, 3)})
    scene.items(NEW, ALPHA, BETA, GAMMA)
    scene.write(NAME, listed(1, 3, 1))
    scene.fix()
    row = scene.text(NAME).splitlines().index(f'  "{at(3)}",') + 1 if at(3) in scene.text(NAME) else None
    assert row is None or row in {one.line for one in scene.found()}


def test_the_last_row_whose_item_is_gone_comes_first_and_the_row_above_it_waits(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Rows 2, 1: `Alpha.` alone goes. `tessr fix` writes nothing beside the refused row; the row taken out as its `next:`
    says, the row left is the last one, and is repaired."""
    scene = Scene(world, {NAME: listed(2, 1)})
    scene.items(BETA, GAMMA)
    assert not scene.fix() and said(scene) == ["waits for 1", "refused"]
    waits, refused = scene.found()
    assert (refused.line, waits.next) == (3, "answer line 3 first")
    assert refused.next.endswith("; if it was taken out: take this citation out")
    scene.write(NAME, listed(2))
    assert scene.fix() and scene.text(NAME) == listed(1)
    assert scene.found() == []
    scene.commit("Alpha out, with its row")
    assert scene.found("HEAD") == []


@pytest.mark.parametrize(("items", "rows", "now", "after"), [
    ((BETA, GAMMA), (2, 1), (2,), (1,)), ((BETA, GAMMA), (2, 1, 1), (2,), (1,))], ids=["one row out", "two rows out"])
def test_the_same_change_of_a_list_with_no_separator_is_repaired(world, items, rows, now, after):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The twin of the cases above, so that their reds are the separator's."""
    def text(*numbers: int) -> str:
        return "rules:\n" + "".join(f"  - {at(number)}\n" for number in numbers)

    scene = Scene(world, {"rules.yaml": text(*rows)})
    scene.items(*items)
    scene.write("rules.yaml", text(*now))
    assert scene.fix() and numbers_of(scene.text("rules.yaml")) == after
    assert scene.found() == []
