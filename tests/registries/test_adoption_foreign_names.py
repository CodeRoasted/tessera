"""ADR-5.2 as amended on 2026-12-07: what a candidate's name states of another numbering (`states_foreign`), read from
the name alone. The shape matches `eip-1.md` and `RFC_7231-notes.md`, and also `part-2.md` and `utf-8.md`: the
amendment accepts those false matches, since a withheld file costs one command naming its path."""

from __future__ import annotations

import pytest

from tessr.config.config import CANDIDATES_NAMED, make_registry, states_foreign

ERCS = make_registry("ercs", "ERC", "ERCs", 1, "ERCS", "erc-{n}.md")
"""A directory Registry under `candidates = "all"` whose template is `erc-{n}.md`."""


@pytest.mark.parametrize(("name", "states"), [
    ("eip-1.md", "EIP-1"), ("RFC_7231-notes.md", "RFC-7231"), ("EIP 3.md", "EIP-3"), ("eip-007.md", "EIP-7"),
    ("abcdefgh-2-title.md", "ABCDEFGH-2"), ("x9-4.md", "X9-4"),
    ("part-2.md", "PART-2"), ("utf-8.md", "UTF-8"),
    ("v2-plan.md", None), ("rfc7231.md", None), ("notes.md", None), ("Eip-1.md", None), ("eip-0.md", None),
    ("abcdefghi-1.md", None), ("1eip-2.md", None), ("eip-1.txt", None), ("eip-1.2.md", None), ("eip--1.md", None),
    ("erc-20.md", None), ("ERC-5.md", None), ("erc_5-notes.md", None),
])
def test_adr5_a_name_states_an_id_of_another_numbering_by_its_shape_alone(name, states):
    assert states_foreign(ERCS, f"ERCS/{name}") == states, \
        f"{name}:\n  actual:   {states_foreign(ERCS, f'ERCS/{name}')!r}\n  expected: {states!r}"


def test_adr5_a_former_prefix_is_no_other_numbering():
    reading = ERCS.reading(("EIP",))
    assert states_foreign(reading, "ERCS/eip-1.md") is None, "EIP is a former prefix of the Registry"


def test_adr5_under_named_and_for_a_file_registry_nothing_is_stated():
    named = make_registry("ercs", "ERC", "ERCs", 1, "ERCS", "erc-{n}.md", candidates=CANDIDATES_NAMED)
    rows = make_registry("chores", "CHORE", "Chores", 1, "docs/chores.md", None, kind="file")
    assert (states_foreign(named, "ERCS/eip-1.md"), states_foreign(rows, "docs/chores.md")) == (None, None)
