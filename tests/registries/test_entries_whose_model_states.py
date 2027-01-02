"""The bridge from `models/names-left` to the code: in each state that the smallest configuration reaches, the one function
has the findings of the model, and the promises `Number` and `Link` hold of the places that it gives (ADR-5.2; the drafted
criterion's *Every history*). The model proves its promises of its own rule; here the rule is the code's."""

from __future__ import annotations

import os
from collections import Counter

import pytest

from support import namesleftmodel as model
from support import whose
from support.placerule import COPY, HAD, MAY, NAME

NIGHT = pytest.mark.skipif(not os.environ.get("TESSERA_TESTS_EVERY_CASE"),
                           reason="a million states: TESSERA_TESTS_EVERY_CASE=1 runs them, as the nightly run does")


@pytest.mark.reads_repository
def test_the_steps_are_those_of_the_model():
    # refs: AC-draft-495df9-2
    """The model's text changed: port the change to `support/namesleftmodel.py`, compare each count of states with TLC's, then
    write the new digest."""
    assert model.rules() == model.RULES


@pytest.mark.parametrize("bounds, states", [
    pytest.param(model.Bounds(), 86_208, id="pass-small"),
    pytest.param(model.Bounds(hands=2, reds=1), 14_299, id="a-refused-tree-landed"),
    pytest.param(model.Bounds(names=5), 273_596, id="five-names", marks=NIGHT),
    pytest.param(model.Bounds(hands=4), 1_111_820, id="four-acts", marks=NIGHT)])
def test_the_function_says_what_the_model_says_in_every_state(bounds, states):
    # refs: AC-draft-495df9-2, AC-draft-90a03e-1
    """The counts of states are TLC's own, at the same bounds."""
    count, found = 0, Counter()
    for state, rule in model.graph(bounds):
        count += 1
        told, expected = whose.told(model.as_tree(state, rule)), model.said(rule)
        assert told.places == expected.places, state
        files = {name: one[:2] if one[0] == MAY else one for name, one in told.files.items() if one[0] != COPY}
        assert files == expected.files, state
        assert set(told.lines) == set(expected.lines), state
        found.update(one[0] for one in files.values())
    assert count == states
    assert all(found[kind] for kind in (NAME, MAY, HAD)), found
