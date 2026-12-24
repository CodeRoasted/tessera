"""AC-434: of two foreign names that fold to one text, the one written in its exact case is cited, and a text that is
neither is refused as naming both."""

from __future__ import annotations

from tessr.citations.citations import markdown_scope
from tessr.citations.naming import ForeignNames, NameScope, foreign_scan

NAMES = {"pub": ForeignNames(("DESIRED", "Desired", "desired"))}


def cited(word: str) -> list[tuple[str | None, tuple[str, ...]]]:
    data = f"See pub::{word} here.\n".encode()
    found = foreign_scan("docs/a.md", data, NameScope.of(markdown_scope(data)), [[1, 4, 9 + len(word), "pub"]], set(),
                         NAMES)
    return [(item.name, item.ties) for item in found]


def test_the_exact_case_wins_among_names_that_fold_alike_and_another_case_is_refused():
    # refs: AC-434
    assert [cited(word) for word in ("DESIRED", "Desired", "desired")] == [[(name, ())] for name in
                                                                          ("DESIRED", "Desired", "desired")]
    assert cited("dESIRED") == [(None, ("DESIRED", "Desired", "desired"))]
