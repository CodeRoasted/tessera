"""The check that code cites no section of the User guide (tools/guide_pointers.py): a citation inside a backtick
span cites nothing, and a span opened on one line of a comment or docstring and closed on the next still holds
every word between its backticks, so a citation after it is counted. The check is a script, not a module of the
package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util

import pytest

from support.world import REPO

pytestmark = pytest.mark.reads_repository

CHECK = REPO / "tools" / "guide_pointers.py"


def load_check():
    spec = importlib.util.spec_from_file_location("guide_pointers", CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guide_pointers = load_check()


def cited(text: str) -> list[str]:
    return [match.group() for match in guide_pointers.citations(text)]


def test_a_citation_inside_backticks_cites_nothing():
    assert cited("the reader is `UG-3.1` there") == []


def test_a_citation_after_a_span_closed_on_the_next_line_is_counted():
    text = 'its notice: `::notice title=baseline::<commit> can be the\nbaseline = "<commit>"` (UG-11.2). With `--count`'
    assert cited(text) == ["UG-11.2"]


def test_a_citation_inside_a_span_across_a_line_break_cites_nothing():
    assert cited("the span `opens here\nUG-4.2 closes here` and ends") == []
