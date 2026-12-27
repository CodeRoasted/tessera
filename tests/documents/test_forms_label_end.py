"""A label written at the end of a heading: what it reads, and the time it takes, in proportion to the heading."""

from __future__ import annotations

import pytest

from support.linear import assert_read_linear, repeated
from tessr.documents.forms import LabelRule, compile_rule, match_rule

ENDS = {"number": "Title 1.2", "section": "Title 1a.2b", "code": "Title AB12", "token": "Title a-1"}
"""Each shape, and a heading that ends in a label of it."""


def rule(shape: str) -> LabelRule:
    return LabelRule("heading", shape, " {label}", "end")


@pytest.mark.parametrize(("shape", "text"), ENDS.items(), ids=ENDS)
def test_a_label_at_the_end_of_a_heading_is_read(shape, text):
    # refs: ADR-draft-32c1f8-13.2.2, ADR-4.2
    found = match_rule(compile_rule(rule(shape)), text)
    assert found is not None and (found.label, found.start, found.end) == (text.split()[1], len("Title"), len(text))


@pytest.mark.parametrize("text", ["Title 1.2 more", "Title", "Title 1.02", "Title1.2"])
def test_a_heading_that_ends_in_no_label_has_none(text):
    # refs: ADR-draft-32c1f8-13.2.2, ADR-4.2
    assert match_rule(compile_rule(rule("number")), text) is None


@pytest.mark.parametrize("shape", ENDS)
@pytest.mark.parametrize("unit", ["1", "1.", " 1"], ids=["digits", "numbers", "words"])
def test_a_heading_of_four_times_the_digits_takes_about_four_times_as_long(shape, unit):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    """The heading ends in no label, so nothing found early ends the read."""
    compiled = compile_rule(LabelRule("heading", shape, "{label}", "end"))
    assert_read_linear(lambda data: match_rule(compiled, data.decode()), repeated(unit, "!"))
