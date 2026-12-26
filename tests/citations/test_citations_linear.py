"""The time a scan takes on one file, markdown or not: in proportion to the file, whatever construct fills it. Each case
reads texts of one construct in this process (`support.linear`); `test_check_linear.py` measures some of them through
the engine."""

from __future__ import annotations

import pytest

from support.linear import CONSTRUCTS, JUDGED_SHORT, assert_read_linear, judged_at
from tessr.citations.citations import padded_pattern, scan, token_pattern
from tessr.foundation.slug import DEFAULT_POLICY

TOKEN, PADDED = token_pattern(["REC"], []), padded_pattern(["REC"])


@pytest.mark.parametrize("construct", CONSTRUCTS)
@pytest.mark.parametrize("path", ["note.md", "note.py"], ids=["markdown", "code"])
def test_a_scan_of_four_times_the_bytes_takes_about_four_times_as_long(path, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert_read_linear(lambda data: scan(path, data, TOKEN, PADDED, DEFAULT_POLICY), CONSTRUCTS[construct],
                       judged=judged_at(construct) if path.endswith(".md") else JUDGED_SHORT)
