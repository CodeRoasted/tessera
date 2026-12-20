"""`slug._runs`'s ASCII path equals its Unicode path (`_folded_runs`) on every ASCII text, under both policies.

The proof is the table facts below: on ASCII, NFKD and NFC change nothing (no ASCII code point decomposes, has a
non-zero combining class, or composes with another), no ASCII code point is a mark, case folding maps `A`-`Z` to
`a`-`z` and nothing else, and the kept classes hold exactly the ASCII letters and digits. Each step is then the
identity or a per-character map, so the runs are the `[a-z0-9]` runs of the lowered text. The seeded draws check the
conclusion on texts longer than the pairs `test_slug.py` checks exhaustively."""

from __future__ import annotations

import random

import pytest

from tessr.foundation import slug as slug_module
from tessr.foundation import unicode15

ASCII = range(128)


def test_no_ascii_code_point_decomposes_reorders_or_composes():
    assert [code for code in ASCII if code in unicode15.DECOMPOSITION] == []
    assert [code for code in ASCII if unicode15.COMBINING.get(code, 0)] == []
    assert [pair for pair in unicode15.COMPOSITION if pair[0] < 128 and pair[1] < 128] == []


def test_ascii_folds_as_lower_and_its_kept_characters_are_its_letters_and_digits():
    assert {code: unicode15.CASE_FOLDING[code] for code in ASCII if code in unicode15.CASE_FOLDING} == {
        code: (code + 32,) for code in range(ord("A"), ord("Z") + 1)}
    assert [code for code in ASCII if slug_module.category_class(code) in slug_module._MARK_CLASSES] == []
    kept = {chr(code) for code in ASCII if slug_module.category_class(code) in slug_module._KEPT_CLASSES}
    assert kept == set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


@pytest.mark.parametrize("policy", ["ascii", "unicode"])
def test_seeded_ascii_texts_have_the_runs_the_unicode_tables_give(policy):
    rng = random.Random(354)
    for _ in range(20_000):
        text = "".join(chr(rng.randrange(128)) for _ in range(rng.randrange(0, 80)))
        assert slug_module._runs(text, policy) == slug_module._folded_runs(text, policy), (policy, text)
