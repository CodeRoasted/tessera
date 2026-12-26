"""An address typed in a prefix that a Registry gave up, where several ledgers granted numbers under it: each command of the
choice takes what was typed as one operand, and no word of it, nor of the name of a ledger that somebody pushed, stands
elsewhere (ADR-draft-32c1f8-13.2.10, ADR-5.2). The function is asked in this process: the choice needs three ledgers."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from support.strangers import HOSTILE, MARK, loose
from tessr.citations.resolution import former_refusal

DRAFT = "OLD-draft-0a1b2c-1"


def state(undeclared: str = "gone") -> SimpleNamespace:
    """What the reading asks of a Desired state: `OLD`, given up by two declared registries and by a ledger nobody declares."""
    return SimpleNamespace(former_prefixes=lambda: {"OLD": (("one", "AAA"), ("two", "BBB"))}, undeclared_owners={"OLD": (undeclared,)})


@pytest.mark.parametrize("text", HOSTILE, ids=["words", "double", "single", "expansion", "escape", "typographic"])
def test_what_was_typed_is_an_operand_of_each_command_of_the_choice_and_nothing_else(text):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    step = former_refusal(state(), f"{DRAFT}.{text}", "brief").diagnostics[0].next
    assert not loose(step), step


@pytest.mark.parametrize("text", HOSTILE[:4], ids=["words", "double", "single", "expansion"])
def test_the_name_of_a_ledger_that_nothing_declares_is_no_word_of_the_choice(text):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    step = former_refusal(state(text), "OLD-3", "resolve").diagnostics[0].next
    assert MARK not in step, step


def test_the_words_of_an_honest_choice_stay():
    # refs: ADR-5.2, AC-282
    step = former_refusal(state(), "OLD-3", "brief", after=" --short").diagnostics[0].next
    assert step == ("tessr brief AAA-3 --short if it means that of registry one; or tessr brief BBB-3 --short if it means that of "
                    "registry two; or none if it means OLD-3 of registry gone, no longer declared")
