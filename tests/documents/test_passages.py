"""Passages, terms and the passage score (ADR-35.2.3, ADR-36.2.2, ADR-36.2.7): what AC-501 and AC-502 read of them."""

from __future__ import annotations

from fractions import Fraction

from tessr.documents.markdown import split_lines
from tessr.documents.passages import RUN_CHARACTERS, Weights, passages, terms, text_of


def _runs(text: str, held=None) -> list[tuple[int, int]]:
    lines = split_lines(text.encode("utf-8"))
    return [(passage.first, passage.last)
            for passage in passages(lines, range(1, len(lines) + 1) if held is None else held)]


def test_ac501_a_passage_is_a_run_of_non_blank_lines():
    assert _runs("one\ntwo\n\nthree\n \t\nfour\nfive\nsix\n") == [(1, 2), (4, 4), (6, 8)]
    assert _runs("\n\n") == [], "blank lines alone hold no passage"
    assert _runs("one") == [(1, 1)], "a last line with no line end is a passage"


def test_ac501_a_passage_lies_inside_one_part_so_a_line_another_part_holds_ends_it():
    assert _runs("one\ntwo\nthree\nfour\n", held=[1, 2, 4]) == [(1, 2), (4, 4)], \
        "line 3 belongs to another part: the run on each side of it is a passage of its own"


def test_ac501_a_run_over_4000_characters_is_split_at_line_ends():
    line = "x" * 99
    text = "\n".join([line] * 100) + "\n"
    runs = _runs(text)
    assert runs == [(1, 40), (41, 80), (81, 100)], \
        f"40 lines of 99 characters and their 39 line ends are 3 999 characters, 41 would be 4 099: {runs}"
    lines = split_lines(text.encode("utf-8"))
    assert all(len(text_of(lines, first, last)) <= RUN_CHARACTERS for first, last in runs)
    assert _runs("y" * 5000 + "\nz\n") == [(1, 1), (2, 2)], "a line over the cap alone is a passage of its own"


def test_ac501_a_passage_names_its_bytes_and_its_text_is_its_lines_without_the_last_line_end():
    data = "a\r\nbc\r\n\r\nd".encode("utf-8")
    lines = split_lines(data)
    found = passages(lines, range(1, len(lines) + 1))
    assert [(passage.first, passage.last, data[passage.start:passage.end]) for passage in found] == \
        [(1, 2, b"a\r\nbc"), (4, 4, b"d")]
    assert text_of(lines, 1, 2) == "a\nbc", "the text joins the lines with one line feed, whatever ends them"


def test_ac502_a_term_is_a_run_of_three_bytes_or_more_of_letters_digits_and_bytes_over_127_lowered():
    assert terms(b"The Cache-key of ADR-12, a2c; x_y") == {b"the", b"cache", b"key", b"adr", b"a2c"}, \
        "of, 12, x and y are under three bytes, and a sign that is no letter or digit ends a term"
    assert terms("café été ÉTÉ".encode("utf-8")) == \
        {"café".encode("utf-8"), "été".encode("utf-8"), "ÉTÉ".encode("utf-8").lower()}, \
        "a byte over 127 is part of a term and is never lowered: only ASCII letters are"
    assert terms(b"") == frozenset()


def test_ac502_the_passage_score_is_an_exact_fraction_of_integers():
    """N = 16 passages; `cache` in 2 of them weighs bit_length(16 // 2) - 1 = 3, `ledger` in 16 weighs 0, `key` in 4
    weighs 2, and a term no passage holds weighs nothing."""
    weights = Weights(16, {b"cache": 2, b"ledger": 16, b"key": 4, b"the": 8})
    assert [weights.weight(term) for term in (b"cache", b"ledger", b"key", b"the", b"absent")] == [3, 0, 2, 1, 0]
    assert weights.mass([b"cache", b"key"]) == 9 + 4
    assert weights.mean_mass == (2 * 9 + 4 * 4 + 8 * 1) // 16
    score = weights.scorer(frozenset({b"cache", b"key", b"absent"}))
    shared = score(frozenset({b"cache", b"key", b"the"}))
    assert weights.mean_mass == 2
    assert shared == Fraction((9 + 4) ** 2, 2 + 9 + 4 + 1) and isinstance(shared, Fraction), \
        f"S is the sum of the squared weights the passage and the query share, 13: {shared}"
    assert score(frozenset({b"the"})) == 0, "a passage that shares no term of the query scores nothing"
    assert score(frozenset({b"cache"})) == Fraction(81, 11), "the division by K and the mass is exact: 81 / (2 + 9)"
    assert score(frozenset({b"cache"})) > score(frozenset({b"cache", b"the"})) == Fraction(81, 12), \
        "a passage that holds one more term the query lacks scores lower"
