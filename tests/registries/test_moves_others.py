"""A conflict of the Moves file names the first five lines that say otherwise, then how many more, whatever the order and
the number of the lines that agree with it."""

from __future__ import annotations

import pytest

from support.linear import ID
from support.readings import drawn
from tessr.registries import moves

HASH = "0" * 64
LINE = {"section": f"section\t{ID}.1\tTitle\t{ID}.@\tOther\t{HASH}",
        "released": f"released\t{ID}\tREC-@"}
ORDERS = {"ten of one, then six of another": "A" * 10 + "B" * 6, "twelve, then one": "A" * 12 + "B",
          "one, then twelve": "A" + "B" * 12, "three in turn": "ABC" * 5, "ten, ten, one": "A" * 10 + "B" * 10 + "C",
          **{f"drawn {number}": "".join(drawn(f"targets {number}", ["A", "A", "A", "B", "B", "C"], 30))
             for number in range(12)}}
"""The target of each line, a letter each."""


def others(order: str, line: int) -> str:
    """The lines of `order` that give another target than `line` does, as the contract words them."""
    found = [number for number, target in enumerate(order, 1) if target != order[line - 1]]
    more = len(found) - 5
    return ", ".join(map(str, found[:5])) + (f" and {more} more" if more > 0 else "")


@pytest.mark.parametrize("order", ORDERS.values(), ids=ORDERS)
@pytest.mark.parametrize("kind", LINE)
def test_each_line_of_a_conflict_names_the_first_five_that_say_otherwise(kind, order):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    text = "".join(LINE[kind].replace("@", str("ABC".index(target) + 2)) + "\n" for target in order)
    found = {int(error.location.split(":")[1]): error.found.split("another at line ")[1]
             for error in moves.parse(text.encode("utf-8")).errors()}
    assert found == ({line: others(order, line) for line in range(1, len(order) + 1)} if len(set(order)) > 1 else {})
