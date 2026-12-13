"""The pattern table of `tessr find` (AC-503): every construct of the dialect with lines it matches and lines it does
not, and every refusal. One implementation of the dialect is proved against it; a second, the reader's, is proved
against the same rows, so that the two accept the same patterns and match the same lines."""

from __future__ import annotations

MATCHES: tuple[tuple[str, bytes, bool], ...] = (
    # literals, searched and never anchored
    ("cache", b"the cache key", True), ("cache", b"the cash key", False), ("cache", b"", False),
    ("café", "un café noir".encode("utf-8"), True), ("café", b"un cafe noir", False),
    ("café+", "caféé".encode("utf-8"), True), ("^café?$", b"caf", True),
    # smart case: no upper-case ASCII letter ignores ASCII case, and an escape's letter is none
    ("cache", b"The CACHE key", True), ("Cache", b"the cache key", False), ("Cache", b"the Cache key", True),
    (r"\Wcache", b"a CACHE", True), (r"\Scache", b"aCACHE", True), ("[a-c]x", b"Bx", True), ("[A-C]x", b"bx", False),
    ("[^a-c]x", b"Bx", False), ("[^a-c]x", b"dx", True),
    # the dot matches no line feed; a line holds none
    ("a.c", b"abc", True), ("a.c", b"ac", False), ("a.c", b"a\xffc", True),
    # the ends of a line
    ("^cache", b"cache key", True), ("^cache", b"the cache", False), ("key$", b"cache key", True),
    ("key$", b"key cache", False), ("^$", b"", True), ("^$", b"a", False), ("a^b", b"ab", False), ("a$b", b"ab", False),
    # alternation and groups
    ("cache|ledger", b"a ledger", True), ("cache|ledger", b"a ledge", False), ("^(cache|ledger)$", b"cache", True),
    ("^(cache|ledger)$", b"cacheledger", False), ("a(?:b|c)d", b"acd", True), ("a(?:b|c)d", b"aed", False),
    ("a(|b)c", b"ac", True), ("a(|b)c", b"abc", True), ("()", b"", True), ("a()b", b"ab", True),
    # quantifiers
    ("^ab?c$", b"ac", True), ("^ab?c$", b"abbc", False), ("^ab*c$", b"abbbc", True), ("^ab*c$", b"adc", False),
    ("^ab+c$", b"ac", False), ("^ab+c$", b"abc", True), ("^a{3}$", b"aaa", True), ("^a{3}$", b"aa", False),
    ("^a{3}$", b"aaaa", False), ("^a{2,}$", b"a", False), ("^a{2,}$", b"aaaaa", True), ("^a{2,3}$", b"aa", True),
    ("^a{2,3}$", b"aaaa", False), ("^a{0}b$", b"b", True), ("^a{0}b$", b"ab", False), ("^(ab){2}$", b"abab", True),
    ("^(ab){2}$", b"ab", False), ("^(a|b)*c$", b"abbac", True), ("^(a*)*b$", b"aaab", True), ("^(a*)*b$", b"aaac", False),
    # classes
    ("^[abc]+$", b"cab", True), ("^[abc]+$", b"cabd", False), ("^[a-f0-9]+$", b"c0ffee", True),
    ("^[a-f0-9]+$", b"coffee", False), ("^[^0-9]+$", b"abc", True), ("^[^0-9]+$", b"ab1", False),
    ("^[^0-9]$", b"\xe9", True), (r"^[\d.]+$", b"1.5", True), (r"^[\d.]+$", b"1,5", False), (r"^[\]a]+$", b"]a]", True),
    ("(" * 64 + "a" + ")" * 64, b"cab", True), ("(?:" * 64 + "a" + ")" * 64, b"cb", False),
    ("^[a\\-z]+$", b"a-z", True), ("^[a\\-z]+$", b"b", False), ("^[a-]+$", b"a-", True),
    # escapes
    (r"^\d+$", b"2026", True), (r"^\d+$", b"20x6", False), (r"^\D+$", b"abc", True), (r"^\D+$", b"ab1", False),
    (r"^\w+$", b"a_1", True), (r"^\w+$", b"a-1", False), (r"^\W+$", b" -.", True), (r"^\W+$", b" a", False),
    (r"^\w$", b"\xe9", False), (r"^\W$", b"\xe9", True), (r"a\sb", b"a b", True), (r"a\sb", b"a\tb", True),
    (r"a\sb", b"a_b", False), (r"a\Sb", b"a_b", True), (r"a\Sb", b"a b", False), (r"a\tb", b"a\tb", True),
    (r"a\tb", b"a b", False), (r"a\nb", b"ab", False), (r"a\.b", b"a.b", True), (r"a\.b", b"axb", False),
    (r"\(a\)", b"(a)", True), (r"\(a\)", b"a", False), (r"a\|b", b"a|b", True), (r"a\|b", b"a", False),
    (r"a\\b", b"a\\b", True), (r"a\{2\}", b"a{2}", True), (r"a\{2\}", b"aa", False), (r"a\-b", b"a-b", True),
    # word boundaries, over ASCII
    (r"\bcache\b", b"the cache key", True), (r"\bcache\b", b"the caches", False), (r"\bcache\b", b"cache", True),
    (r"\bcache\b", b"a_cache", False), (r"\Bache\b", b"cache", True), (r"\Bcache", b"cache", False),
    (r"\b", b"", False), (r"\B", b"", True), (r"\b", b"a", True), (r"a\b\.", b"a.", True), (r"a\B\.", b"a.", False),
)
"""A pattern, one line, and whether the line holds a match."""

REFUSED: tuple[tuple[str, str], ...] = (
    (r"(a)\1", "a back-reference"), ("a(?=b)", "a look-ahead"), ("a(?!b)", "a negative look-ahead"),
    ("(?<=a)b", "a look-behind"), ("(?P<name>a)", "a named group"), ("(?<name>a)", "a named group"),
    ("(?i)a", "an inline flag"), ("a+?", "a lazy quantifier"), ("a*?", "a lazy quantifier"),
    ("a??", "a lazy quantifier"), ("a{2}?", "a lazy quantifier"), ("a++", "a possessive quantifier"),
    ("a{256}", "a repeat over 255"), ("a{1,256}", "a repeat over 255"), ("a{3,2}", "a repeat whose bounds are reversed"),
    ("[é]", "a class holding a byte outside ASCII"), ("[a-é]", "a class holding a byte outside ASCII"),
    ("(a", "an unbalanced group"), ("a)", "an unbalanced group"), ("[a", "an unclosed class"), ("[]", "an empty class"),
    ("[]a]", "a class that opens with its closing bracket"),
    ("", "an empty pattern"), ("*a", "a quantifier with nothing to repeat"), ("a|*", "a quantifier with nothing to repeat"),
    ("^*", "a quantifier on an assertion"), (r"\b+", "a quantifier on an assertion"), (r"\q", "an unknown escape"),
    (r"\x41", "an unknown escape"), (r"\pL", "an unknown escape"), ("a\\", "a trailing backslash"),
    ("a{2", "an unescaped brace"), ("a}", "an unescaped brace"), ("a]", "an unescaped bracket"), ("[z-a]", "a reversed range"),
    (r"(\w{255}){17}", "an expanded size of 4 335"),
    ("(" * 65 + "a" + ")" * 65, "groups nested 65 deep"),
)
"""A pattern outside the dialect, and what puts it there."""

SIZES: tuple[tuple[str, int], ...] = (
    ("a", 1), ("abc", 3), ("a|bc", 3), ("(a|bc)d", 4), ("a?", 1), ("a*", 1), ("a+", 1), ("a{3}", 3), ("a{2,5}", 5),
    ("a{2,}", 3), ("(ab){3}", 6), (r"\w{255}", 255), (r"(\w{255}){16}", 4080), ("[a-z]", 1), (".", 1), ("^a$", 3),
    (r"\bab", 3), ("é", 2), ("()", 0),
)
"""A pattern and its expanded size."""
