"""AC-499 over every Registry: a row counts entries, and two registries each hold an entry of one number."""

from __future__ import annotations

import pytest

from support.finding import answer, finding_repo
from support.premises import premises


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a stage's row over every registry counts the distinct "
                   "numbers, so the first entries of two registries count as one (find._Run.content_row)")
def test_the_row_of_a_word_over_every_registry_counts_each_registrys_entries(world):
    # refs: AC-499
    with premises():
        found = answer(world, finding_repo(world), "--every-registry", "cache", "--order", "address",
                       "--max-results", "100")
        entries = {(hit["registry"], hit["entry"]) for hit in found["hits"]}
        assert found["bounds"]["truncated"] == [], found["bounds"]
    assert found["total"]["entries"] == len(entries), (found["stages"], sorted(entries))
