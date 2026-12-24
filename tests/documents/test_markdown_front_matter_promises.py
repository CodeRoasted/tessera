"""Front matter closed by `...` is no markdown: a YAML comment in it is no heading."""

from __future__ import annotations

import pytest

from tessr.documents.forms import default_table

BODY = "\n# DEC-1 — One\n\n## Decision\n\nKeep it.\n"


@pytest.mark.parametrize("closing", ["---", "...", "... \t"])
def test_a_comment_in_the_front_matter_is_never_the_title(closing):
    # refs: AC-221
    found = default_table(f"---\n# A comment\nstatus: accepted\n{closing}\n{BODY}".encode(), "DEC-1")
    assert (found.root.title, [node.address for node in found.nodes]) == ("DEC-1 — One", ["DEC-1.decision"])
