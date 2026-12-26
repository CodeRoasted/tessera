"""The texts of a declared shape, the title of a section, the name of a field and the values it takes, in a finding's `next:`:
each is a value that data gives, which any pull request can write, whatever the schema leaves it (no character that a
line cannot show, no comma in a value), and no word of it is one of ours (ADR-26.2.24.14)."""

from __future__ import annotations

import json

import pytest

from support.rewritten import REGISTRIES
from support.strangers import KINDS, WRITTEN, loose
from support.world import local_repo_with

SHAPE = """
[registries.dec.shape]
enforce = "all"
max_lines = 60

[[registries.dec.shape.sections]]
title = {first}
required = true
max_lines = 2

[[registries.dec.shape.sections]]
title = {second}
required = true

[[registries.dec.shape.sections]]
title = {third}
required = true

[[registries.dec.shape.fields]]
name = "Status"
value = "enum"
values = [{value}, "closed"]
required = true

[[registries.dec.shape.fields]]
name = "Kind"
value = "enum"
values = [{value}, "large"]

[[registries.dec.shape.fields]]
name = "Owner"
value = "text"
required = true
"""


def found(world, text: str, third: str) -> list[tuple[str, str]]:
    """Each finding of a document that breaks every rule of the shape: a value of none, one of another, a field and a section
    that lack, two sections in the other order, one empty and one too long."""
    first, second = f"{text} one", f"{text} two"
    shape = SHAPE.format(first=json.dumps(first), second=json.dumps(second), third=json.dumps(third), value=json.dumps(text.replace(",", "")))
    document = (f"# DEC-1 \u2014 First\n\n**Status:** nope\n**Kind:**\n\n## {second}\n\n## {first}\n\nOne.\n\nTwo.\n\nThree.\n")
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": document}, REGISTRIES + shape)
    answer = world.tessr(repo, "check", "--json").json()
    return [(each["code"], each["next"]) for each in (*answer["errors"], *answer["unfinished"])
            if each["code"].startswith("E-SHAPE-")]


@pytest.mark.parametrize("text", [text for text in WRITTEN if text.isprintable()], ids=[kind for kind in KINDS if kind != "escape"])
def test_no_word_of_a_shape_is_a_word_of_a_next(world, text):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    told = found(world, text, text)
    assert len(told) >= 7 and {code for code, _ in told} >= {"E-SHAPE-SECTION", "E-SHAPE-FIELD", "E-SHAPE-LINES"}, told
    assert not [step for _, step in told if loose(step)], told


def test_the_words_of_an_honest_shape_stay(world):
    # refs: ADR-26.2.24.14
    told = [step for _, step in found(world, "open", "Context")]
    assert "add the section Context to DEC-1, in the declared order (\"open one\", \"open two\", Context)" in told, told
    assert 'move the section "open one" above "open two"' in told, told
    assert "write the value of **Status:** as one of open, closed" in told, told
    assert "write one of open, large after the field's name: **Kind:** open" in told, told


def test_a_value_that_a_field_does_not_take_is_quoted_in_found_with_its_own_quotes_escaped(world):
    # refs: ADR-26.2.24.14
    """Outside a `next:`, a backslash stands before each double quote and each backslash of a text between double quotes."""
    document = '# DEC-1 \u2014 First\n\n**Status:** a "b" \\ c\n**Owner:** me\n'
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": document}, REGISTRIES + SHAPE.format(
        first='"One"', second='"Two"', third='"Three"', value='"open"'))
    answer = world.tessr(repo, "check", "--json").json()
    values = [each["found"] for each in (*answer["errors"], *answer["unfinished"]) if "does not fit its shape" in each["message"]]
    assert values == ['"a \\"b\\" \\\\ c"'], answer
