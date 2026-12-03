"""ADR-8.2's comparison of two Entry shapes, read as plain TOML: `tightens(before, after, durable)` holds when at least
one key differs and every key is kept or tightened; any other difference makes the shape no tightening, decided whole.
The CLI's view of the same rule is AC-160's (tests/citations/test_check_shape_tightening.py)."""

from __future__ import annotations

import copy

import pytest

from tessr.documents.shapes import tightens

BASE = {"enforce": "new", "headings": "open", "max_lines": 40, "max_entries": 9, "cited_from": ["notes", "adr"],
        "sections": [{"title": "Context", "required": False, "max_lines": 20}, {"label": "2", "title": "Decision"}],
        "fields": [{"name": "Owner", "required": False},
                   {"name": "Size", "value": "enum", "values": ["S", "M"], "required": False},
                   {"name": "After", "value": "addresses", "cites": ["notes", "adr"]},
                   {"name": "Words"}]}


def edited(change) -> dict:
    shape = copy.deepcopy(BASE)
    change(shape)
    return shape


TIGHTENING = [
    pytest.param(lambda s: s.update(enforce="all"), id="enforce-raised"),
    pytest.param(lambda s: s.pop("enforce") and None, id="enforce-absent-reads-all"),
    pytest.param(lambda s: s.update(headings="closed"), id="headings-closed"),
    pytest.param(lambda s: s.update(max_lines=39), id="max-lines-lowered"),
    pytest.param(lambda s: s.update(max_entries=1), id="max-entries-lowered"),
    pytest.param(lambda s: s["sections"][0].update(max_lines=5), id="a-sections-cap-lowered"),
    pytest.param(lambda s: s["sections"][1].update(max_lines=5), id="a-sections-cap-added"),
    pytest.param(lambda s: s.update(cited_from=["adr"]), id="cited-from-a-subset"),
    pytest.param(lambda s: s["sections"][0].update(required=True), id="a-sections-required-raised"),
    pytest.param(lambda s: s["sections"].insert(1, {"title": "Notes"}), id="a-section-added-under-open"),
    pytest.param(lambda s: s["fields"][0].pop("required"), id="a-fields-required-raised-by-its-default"),
    pytest.param(lambda s: s["fields"][1].update(values=["S"]), id="enum-values-a-subset"),
    pytest.param(lambda s: s["fields"][2].update(cites=["adr"]), id="cites-a-subset"),
    pytest.param(lambda s: s["fields"][3].update(cites=["adr"]), id="cites-added-where-none-was"),
    pytest.param(lambda s: s["fields"].append({"name": "Due", "value": "date", "required": False}), id="a-field-added"),
    pytest.param(lambda s: s["fields"].reverse() or s.update(max_lines=1), id="fields-reordered-and-a-cap-lowered"),
]

NOT_TIGHTENING = [
    pytest.param(lambda s: None, id="identical"),
    pytest.param(lambda s: s["sections"][1].update(required=True), id="defaults-written-out-only"),
    pytest.param(lambda s: s.update(enforce="new", max_lines=41), id="max-lines-raised"),
    pytest.param(lambda s: s.pop("max_entries") and None, id="max-entries-removed"),
    pytest.param(lambda s: s["sections"][0].pop("max_lines") and None, id="a-sections-cap-removed"),
    pytest.param(lambda s: s.update(cited_from=["adr", "notes", "tasks"]), id="cited-from-widened"),
    pytest.param(lambda s: s.pop("cited_from") and None, id="cited-from-removed"),
    pytest.param(lambda s: s["sections"].reverse(), id="sections-reordered"),
    pytest.param(lambda s: s["sections"].pop(0) and None, id="a-section-removed"),
    pytest.param(lambda s: s["sections"][0].update(title="Background"), id="a-sections-title-reworded"),
    pytest.param(lambda s: s["sections"][1].update(required=False), id="a-sections-required-lowered"),
    pytest.param(lambda s: s["fields"].pop(0) and None, id="a-field-removed"),
    pytest.param(lambda s: s["fields"][3].update(value="date"), id="a-fields-value-changed"),
    pytest.param(lambda s: s["fields"][2].update(required=False), id="a-fields-required-lowered"),
    pytest.param(lambda s: s["fields"][1].update(values=["S", "M", "L"]), id="an-enum-widened"),
    pytest.param(lambda s: s["fields"][2].pop("cites") and None, id="cites-removed"),
    pytest.param(lambda s: s.update(enforce="all", headings="closed") or s["fields"].pop(0) and None,
                 id="a-tightening-beside-a-removal"),
    pytest.param(lambda s: s.update(unknown=1), id="a-key-this-build-does-not-read"),
]


@pytest.mark.parametrize("change", TIGHTENING)
def test_a_shape_tightening_every_key_is_a_tightening(change):
    after = edited(change)
    assert tightens(BASE, after, durable=True), f"{after} should tighten {BASE}"


@pytest.mark.parametrize("change", NOT_TIGHTENING)
def test_any_other_difference_makes_the_whole_shape_no_tightening(change):
    after = edited(change)
    assert not tightens(BASE, after, durable=True), f"{after} should not tighten {BASE}"


def test_a_section_added_under_closed_headings_admits_a_heading_that_was_refused():
    before = edited(lambda s: s.update(headings="closed"))
    after = edited(lambda s: s.update(headings="closed") or s["sections"].append({"title": "Notes"}))
    assert not tightens(before, after, durable=True), after


def test_cited_from_added_where_none_was_tightens_only_a_durable_registry():
    before = edited(lambda s: s.pop("cited_from") and None)
    after = edited(lambda s: s.update(cited_from=["notes"]))
    assert tightens(before, after, durable=True), "absent, a durable registry is cited from anywhere"
    assert not tightens(before, after, durable=False), "a temporary registry's default is no list to compare"
