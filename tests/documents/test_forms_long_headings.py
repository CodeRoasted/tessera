"""An Address is bounded: a slug gives it 255 characters at most, a declared label that is longer is none, and the anchor
that a link names keeps the whole heading. So what an Entry of one long heading and many below it takes grows as its
bytes."""

from __future__ import annotations

import tracemalloc

import pytest

from tessr.documents.anchors import markdown_anchors
from tessr.documents.forms import DocumentForm, LabelRule, node_table

MOST = 255
ID = "REC-" + "1"
TITLE = f"# {ID} — One\n\n"


def addresses(text: str, form: DocumentForm | None = None) -> list[str]:
    table = node_table((TITLE + text).encode("utf-8"), ID, form)
    assert table.errors == [], table.errors
    return [node.address.removeprefix(f"{ID}.") for node in table.nodes]


CUT = {
    "254": ("a" * 254, "a" * 254),
    "255": ("a" * MOST, "a" * MOST),
    "256": ("a" * 256, "a" * MOST),
    "1,000": ("a" * 1_000, "a" * MOST),
    "a mark at the cut": ("a" * 254 + " " + "b" * 10, "a" * 254),
    "254 digits": ("1" * 254, "h" + "1" * 254),
    "255 digits": ("1" * MOST, "h" + "1" * 254),
    "1,000 digits": ("1" * 1_000, "h" + "1" * 254),
    "digits, then a letter past the cut": ("1" * 300 + "a", "h" + "1" * 254),
}


@pytest.mark.parametrize("heading, slug", CUT.values(), ids=CUT)
def test_a_slug_gives_an_address_255_characters_at_most(heading, slug):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert addresses(f"## {heading}\n\n### b\n") == [slug, f"{slug}.b"]


def test_headings_that_differ_past_the_cut_are_told_apart_by_a_suffix_after_it():
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    long = "a" * MOST
    assert addresses(f"## {long}b\n\n### b\n\n## {long}c\n\n### b\n\n## {long}\n") == [
        long, f"{long}.b", f"{long}-2", f"{long}-2.b", f"{long}-3"]


def test_the_anchor_of_a_long_heading_is_whole():
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert markdown_anchors(("## " + "a" * 1_000 + "\n").encode()) == ["a" * 1_000]


LABELS = {"number": "1", "section": "1", "code": "A1"}


@pytest.mark.parametrize("shape", LABELS)
def test_a_declared_label_of_256_characters_is_none(shape):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    form = DocumentForm((LabelRule("heading", shape, "{label} "),), "none")
    label = LABELS[shape] + "1" * (MOST - len(LABELS[shape]))
    assert addresses(f"## {label} b\n", form) == [label]
    assert addresses(f"## {label}1 b\n", form) == []


def sections(size: int, heading: str) -> str:
    """One heading that holds half of `size` bytes, and as many short ones below it as fill the rest."""
    long = heading + "1" * (size // 2)
    return f"## {long} a\n\n" + "".join(f"### b{number}\n" for number in range(1, size // 20))


@pytest.mark.parametrize("form", [None, DocumentForm((LabelRule("heading", "code", "{label} "),), "default")],
                         ids=["a-slug", "a-label"])
def test_the_parts_below_one_long_heading_take_memory_in_proportion_to_the_file(form):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    def peak(size: int) -> int:
        data = (TITLE + sections(size, "a")).encode("utf-8")
        tracemalloc.start()
        try:
            node_table(data, ID, form)
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    few, many = peak(10_000), peak(40_000)
    assert many <= 6 * few, f"{few} bytes, then {many}"
