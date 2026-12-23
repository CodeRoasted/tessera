"""The pattern dialect of `tessr find` (ADR-36.2.4, AC-503): what it accepts and what it refuses, smart case, the ends
of a line, its expanded size, and the bound on the matcher's steps."""

from __future__ import annotations

import random
import re

import pytest

from support.patterns import MATCHES, REFUSED, SIZES
from tessr.foundation.pattern import SIZE_MAX, PatternError, compiled, ignores_case


@pytest.mark.parametrize("pattern,line,expected", MATCHES)
def test_ac503_each_construct_of_the_dialect_matches_the_lines_of_the_pattern_table(pattern, line, expected):
    assert compiled(pattern).matches(line) is expected, \
        f"the pattern {pattern!r} on the line {line!r}: expected {'a match' if expected else 'no match'}"


@pytest.mark.parametrize("pattern,why", REFUSED)
def test_ac503_a_pattern_outside_the_dialect_is_refused(pattern, why):
    with pytest.raises(PatternError) as refused:
        compiled(pattern)
    assert refused.value.reason and 0 <= refused.value.at <= len(pattern), \
        f"{pattern!r} ({why}) is refused with a reason and a place in the pattern: {refused.value.reason!r}, " \
        f"{refused.value.at}"


@pytest.mark.parametrize("pattern,size", SIZES)
def test_ac503_the_expanded_size_is_counted_on_the_pattern_as_written(pattern, size):
    assert compiled(pattern).size == size, f"the expanded size of {pattern!r}"


def test_ac503_the_size_cap_accepts_4080_and_refuses_4335():
    assert compiled(r"(\w{255}){16}").size == 4080 <= SIZE_MAX
    with pytest.raises(PatternError) as refused:
        compiled(r"(\w{255}){17}")
    assert "4335" in refused.value.reason and str(SIZE_MAX) in refused.value.reason, \
        f"the refusal names the size and the cap: {refused.value.reason!r}"


def test_a_pattern_whose_expanded_size_is_the_cap_is_accepted_and_one_more_is_refused():
    # refs: AC-503
    at_the_cap = r"(\w{255}){16}" + "a" * 16
    assert compiled(at_the_cap).size == SIZE_MAX == 4096
    with pytest.raises(PatternError):
        compiled(at_the_cap + "a")


@pytest.mark.parametrize("pattern,ignores", [
    ("cache", True), ("Cache", False), (r"\Wcache", True), (r"\Bcache\D\S", True), (r"\WCache", False), ("[a-z]", True),
    ("[A-Z]", False), ("cafÉ", True), (r"a\\W", False)])
def test_ac503_a_pattern_with_no_upper_case_ascii_letter_ignores_case_and_an_escape_is_no_letter(pattern, ignores):
    assert ignores_case(pattern) is ignores, f"whether {pattern!r} ignores ASCII case"


@pytest.mark.parametrize("pattern,found,missed", [("a@b", b"A@B", b"a`b"), ("[@]x", b"@X", b"`x")])
def test_ignoring_case_makes_no_punctuation_match_another(pattern, found, missed):
    # refs: AC-503
    assert compiled(pattern).matches_a_line(found) and not compiled(pattern).matches_a_line(missed)


def test_ac503_the_dot_matches_no_line_feed_and_the_ends_match_at_each_line():
    text = b"first line\nthe cache\nlast"
    assert compiled("cache$").matches_a_line(text), "`$` matches at the end of the second line"
    assert compiled("^the").matches_a_line(text), "`^` matches at the start of the second line"
    assert not compiled("line.the").matches_a_line(text), "`.` matches no line feed"
    assert not compiled("^cache").matches_a_line(text), "no line starts with cache"
    assert compiled("he ca").matches_a_line(text), "a pattern is searched, never anchored"


@pytest.mark.parametrize("pattern", ["(a|a)*b", "(a*)*b", "(a+)+b", "(a|aa)+$b", "(a?){200}a{200}b"])
def test_ac503_matching_a_long_line_takes_no_more_steps_than_its_bytes_times_the_expanded_size(pattern):
    """A backtracking matcher takes time exponential in the line on these; this one reads the line once."""
    line = b"a" * 100_000
    matcher = compiled(pattern)
    assert matcher.matches(line) is False, f"{pattern!r} matches no line of a alone"
    assert 0 < matcher.steps <= len(line) * matcher.size, \
        f"{pattern!r}: {matcher.steps} steps on {len(line)} bytes, over the bound {len(line) * matcher.size}"


def test_ac503_the_steps_stay_under_the_bound_on_a_pattern_that_keeps_many_states_alive():
    rng = random.Random(503)
    line = bytes(rng.choice(b"ab") for _ in range(20_000))
    for width in (4, 11, 14, 60):
        matcher = compiled("[ab]*a[ab]{%d}c" % width)
        assert matcher.matches(line) is False
        assert matcher.steps <= len(line) * matcher.size, \
            f"width {width}: {matcher.steps} steps, over the bound {len(line) * matcher.size}"


_ATOMS = ("a", "b", "c", ".", r"\d", r"\w", r"\s", r"\W", "[ab]", "[^a]", "[a-c0-2]", r"\.", "x", " ", "1")
_LINES = (b"", b"a", b"ab", b"abc", b"a b", b"cab 12", b"xxabcabc", b"a.b", b"1a2b", b"__", b"c c", b"ba", b"aaa",
          b"abab", b"b1 ", b" a", b"x1.", b"cc")


def _random_pattern(rng: random.Random, depth: int = 0) -> str:
    """One generated pattern of the dialect. A group is never repeated without a bound, and holds no group that is:
    the reference library backtracks, and takes seconds on a repeat of a repeat."""
    kind = rng.random()
    if depth > 1 or kind < 0.5:
        return rng.choice(_ATOMS) + rng.choice(("", "", "", "?", "*", "+", "{2}", "{1,3}", "{2,}"))
    if kind < 0.7:
        body = "(" + "".join(_random_pattern(rng, depth + 1) for _ in range(rng.randint(1, 3))) + ")"
    elif kind < 0.85:
        body = "(?:" + "|".join(_random_pattern(rng, depth + 1) for _ in range(rng.randint(2, 3))) + ")"
    elif kind < 0.93:
        return rng.choice(("^", "$", r"\b", r"\B")) + rng.choice(_ATOMS)
    else:
        return rng.choice(_ATOMS) + rng.choice(("^", "$", r"\b", r"\B"))
    return body + rng.choice(("", "", "?", "{2}", "{1,2}") if depth else ("", "", "?", "*", "+", "{2}", "{1,3}"))


def test_ac503_two_thousand_generated_patterns_match_as_a_backtracking_library_does():
    """The dialect is a subset of the syntax Python's `re` reads, and on that subset the two must agree on whether
    a line holds a match: 2 000 patterns generated from a fixed seed, each on 18 lines."""
    rng = random.Random(36)
    differing = []
    for _ in range(2_000):
        pattern = "".join(_random_pattern(rng) for _ in range(rng.randint(1, 4)))
        matcher = compiled(pattern)
        reference = re.compile(pattern.encode("ascii"), re.IGNORECASE if ignores_case(pattern) else 0)
        for line in _LINES:
            if not line and "\\B" in pattern:
                continue  # the reference library before 3.14 answers that `\B` does not match the empty line
            if matcher.matches(line) is not (reference.search(line) is not None):
                differing.append((pattern, line))
    assert not differing, f"{len(differing)} answers differ from re's, the first: {differing[:5]}"
