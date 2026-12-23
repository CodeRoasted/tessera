"""The slug function (steps 2-4) over the Unicode 15.0.0 tables the package carries."""

from __future__ import annotations

import random
import unicodedata
from pathlib import Path

import pytest

from tessr.config import template as template_module
from tessr.foundation import slug as slug_module
from tessr.foundation import unicode15
from tessr.foundation.slug import casefold, category_class, nfc, nfkd, slug, token_set, words


# note: the guide's slug table, and the AC-32 fixture's DEC-8 rows with their sibling suffix removed (golden.tsv).
ASCII_CASES = [
    ("Decision", "decision"), ("2. Options considered", "2-options-considered"), ("Pros & Cons", "pros-cons"),
    ("Décision finale", "decision-finale"), ("`tessr adopt` flags", "tessr-adopt-flags"), ("API v2.1", "api-v2-1"),
    ("2026", "h2026"), ("???", "section"), ("Notes", "notes"),
    ("Größe", "grosse"), ("Ελληνικά", "section"), ("日本語", "section"), ("ﬁle ligature", "file-ligature"),
    ("Ⅻ numeral", "xii-numeral"), ("x² squared", "x2-squared"), ("① circled", "1-circled"),
    ("İstanbul", "istanbul"), ("kırmızı", "k-rm-z"), ("ＡＰＩ fullwidth", "api-fullwidth"),
    ("\U0001F680 Launch", "launch"), ("٢٠٢٦", "section"), ("ǅemal", "dzemal"),
    ("Crème brûlée", "creme-brulee"), ("Zero\u200bwidth", "zero-width"), ("½ half", "1-2-half"),
    ("Straße", "strasse"), ("STRASSE", "strasse"), ("a⃝b", "a-b"),
]

# note: inferred from the guide's slug rule; the AC-32 README names these five DEC-8 rows as the ones that differ.
UNICODE_CASES = [
    ("Ελληνικά", "ελληνικά"), ("日本語", "日本語"), ("kırmızı", "kırmızı"), ("٢٠٢٦", "h٢٠٢٦"), ("a⃝b", "a⃝b"),
    ("Größe", "grosse"), ("Décision finale", "decision-finale"), ("İstanbul", "istanbul"), ("ǅemal", "dzemal"),
    ("Crème brûlée", "creme-brulee"), ("\U0001F680 Launch", "launch"), ("2026", "h2026"),
    ("Zero\u200bwidth", "zero-width"), ("???", "section"),
]


@pytest.mark.parametrize("text,expected", ASCII_CASES)
def test_ascii_policy(text, expected):
    assert slug(text, "ascii") == expected, f"slug({text!r}, ascii) = {slug(text, 'ascii')!r}, expected {expected!r}"


@pytest.mark.parametrize("text,expected", UNICODE_CASES)
def test_unicode_policy(text, expected):
    assert slug(text, "unicode") == expected, (
        f"slug({text!r}, unicode) = {slug(text, 'unicode')!r}, expected {expected!r}")


def test_unicode_policy_keeps_marks_on_non_ascii_bases_composed():
    """The unicode order is NFKD, drop marks on ASCII letters, fold, drop again, NFC (ruled
    2026-10-25): a mark on a non-ASCII letter is kept and recomposed after folding."""
    assert slug("Ἀθῆναι", "unicode") == "\u1f00\u03b8\u1fc6\u03bd\u03b1\u03b9"
    assert slug("Ἀθῆναι", "ascii") == "section"


def test_ac43a_unicode_slug_is_nfc_after_folding():
    assert slug("\u1fc6", "unicode") == "\u1fc6", "U+1FC6 folds to U+03B7 U+0342; NFC after folding recomposes it"


def test_ac43a_mark_put_on_an_ascii_letter_by_folding_is_dropped():
    assert slug("Stra\u00df\u0301e", "unicode") == "strasse", "ß + U+0301 folds to ss + U+0301; the second drop removes it"
    assert slug("Stra\u00df\u0301e", "ascii") == "strasse"


@pytest.mark.parametrize("policy", ["ascii", "unicode"])
def test_ac43a_every_fixture_slug_is_nfc_and_a_fixed_point(policy):
    from support.slugs import fixture_heading_texts
    failures = [(title, slug(title, policy)) for title in fixture_heading_texts()
                if nfc(slug(title, policy)) != slug(title, policy) or slug(slug(title, policy), policy) != slug(title, policy)]
    assert failures == [], f"{len(failures)} slugs not NFC or not fixed points under {policy}: {failures[:10]}"


@pytest.mark.parametrize("heading,anchor", [("\uac01", "\uac01"), ("\u1100\u1161\u11a8", "\uac01"), ("\u1100\u11a8", "\u1100\u11a8")],
                         ids=["a syllable", "its three jamo", "two jamo that make no syllable"])
def test_a_hangul_heading_has_the_same_anchor_on_every_python(heading, anchor):
    # refs: AC-168
    assert slug(heading, "unicode") == anchor


def test_slug_never_reads_the_runtime_tables():
    """Rendering must not depend on the Python runtime's Unicode version (3.12 ships 15.0.0, 3.13 15.1.0, 3.14 16.0.0)."""
    for module in (slug_module, template_module, unicode15):
        source = Path(module.__file__).read_text("utf-8")
        assert "import unicodedata" not in source and "from unicodedata" not in source, (
            f"{module.__name__} imports the runtime's unicodedata")
    assert unicode15.UNIDATA_VERSION == "15.0.0"


@pytest.mark.skipif(unicodedata.unidata_version != "15.0.0",
                    reason=f"the runtime ships Unicode {unicodedata.unidata_version}, not 15.0.0: no second producer")
def test_carried_tables_equal_a_15_0_0_runtime_on_every_code_point():
    """Two producers of one fact: the tables generated from the UCD 15.0.0 files, and CPython's own 15.0.0
    tables. Every scalar value, then 50 000 random mark-heavy strings for canonical ordering and composition."""
    classes = {"Mn": "n", "Mc": "c", "Me": "e", "Nd": "d", "Nl": "N", "No": "N", "Zs": "z",
               **{name: "p" for name in ("Pc", "Pd", "Pe", "Pf", "Pi", "Po", "Ps", "Sc", "Sk", "Sm", "So")}}
    mismatches = []
    for code in range(0x110000):
        if 0xD800 <= code <= 0xDFFF:
            continue
        char = chr(code)
        category = unicodedata.category(char)
        expected_class = classes.get(category, "L" if category[0] == "L" else "x")
        if category_class(code) != expected_class:
            mismatches.append(("category", hex(code), category_class(code), expected_class))
        for name, ours in (("NFKD", nfkd), ("NFC", nfc)):
            if ours(char) != unicodedata.normalize(name, char):
                mismatches.append((name, hex(code)))
        if casefold(char) != char.casefold():
            mismatches.append(("casefold", hex(code)))
        if len(mismatches) > 20:
            break
    assert mismatches == [], f"first mismatches: {mismatches}"
    rng = random.Random(15)
    pool = [chr(code) for code in [*range(0x300, 0x370), *range(0x41, 0x7B), *range(0x1100, 0x1200),
                                   *range(0xAC00, 0xAC40), *range(0x1E00, 0x1F00), *range(0x591, 0x5C8),
                                   0xF71, 0xF72, 0xF74, 0xF80, 0xF81, 0xFB2]]
    for _ in range(50_000):
        text = "".join(rng.choice(pool) for _ in range(rng.randint(1, 8)))
        for name, ours in (("NFKD", nfkd), ("NFC", nfc)):
            assert ours(text) == unicodedata.normalize(name, text), f"{name} of {text!r}"


def test_tables_are_exactly_15_0_0():
    """U+1E030 (MODIFIER LETTER CYRILLIC SMALL A) entered Unicode in 15.0 with a <super> mapping to U+0430;
    U+2EBF0 (a CJK Extension I ideograph) entered in 15.1, so 15.0.0 tables leave it unassigned. A runtime of Unicode
    14.0 reads the first as unassigned and 3.13 reads the second as a letter; the carried tables do neither."""
    assert slug("x\U0001E030y", "unicode") == "xаy"
    assert slug("x\U0001E030y", "ascii") == "x-y"
    assert slug("x\U0002EBF0y", "unicode") == "x-y"


TOKEN_ALPHABET = ("abcXYZ09 ", "\t\n\r\x0b\x0c", "-_.'`|#*", "éÉçœæß", "̧́", " ´Ⅳﬁ",
                  "İıﬀẞ", "日本語", "कि", "١٢")


@pytest.mark.parametrize("policy", ["ascii", "unicode"])
def test_token_set_equals_the_slugs_runs_on_ascii_mixed_and_non_ascii_text(policy):
    """ADR-22.2.1's ASCII fast path gives the slug's own runs: 20 000 seeded random texts drawn from ASCII words,
    ASCII whitespace of every kind, punctuation, Latin letters with and without combining marks, a mark after a
    space, compatibility characters that decompose to a space or to several letters, case folding that changes
    length, and non-Latin scripts; then whole ASCII, mixed and non-ASCII documents."""
    rng = random.Random(22)
    for number in range(20000):
        text = "".join(rng.choice(rng.choice(TOKEN_ALPHABET)) for _ in range(rng.randint(0, 40)))
        assert token_set(text, policy) == frozenset(slug_module._runs(text, policy)), \
            f"text {number} {text!r} under {policy}: fast {sorted(token_set(text, policy))}, " \
            f"slug {sorted(set(slug_module._runs(text, policy)))}"
    for text in ("The ledger is read from the default branch.\n" * 50,
                 "Le plan de la prochaine étape, c'est la fin d'un run.\r\n" * 50,
                 "日本語のテキスト　と ﬁn dé ligne\n" * 50):
        assert token_set(text, policy) == frozenset(slug_module._runs(text, policy)), (policy, text[:60])


@pytest.mark.parametrize("policy", ["ascii", "unicode"])
def test_an_ascii_text_has_the_runs_the_unicode_tables_give(policy):
    """`_runs` reads an ASCII text without the Unicode tables: every pair of ASCII characters, and every title and
    heading-shaped line below, has the runs the tables give."""
    characters = [chr(code) for code in range(128)]
    texts = [first + second for first in characters for second in characters]
    texts += ["Export without a key", "ADR-22.2 class 3: the hint's title", "  Rotate_the  SIGNING keys, 2026!\t",
              "", "---", "Ünicode is no ASCII"[1:], "x" * 300]
    for text in texts:
        assert slug_module._runs(text, policy) == slug_module._folded_runs(text, policy), (policy, text)


@pytest.mark.parametrize("policy", ["ascii", "unicode"])
def test_the_words_of_a_text_are_its_slugs_parts_whatever_character_joins_them(policy):
    """`words` reads the ASCII words of a text apart from the others: for every character below U+0250, alone in a word,
    between two letters, and at both ends of the text, its tokens are the slug's parts, in order."""
    texts = [text for code in range(0x250) for char in [chr(code)]
             for text in (f"on {char} off", f"on{char}off Ledger{char}", f"{char}on caf\u00e9 off{char}")]
    wrong = [text for text in texts if "-".join(token for token, _, _ in words(text, policy)) != slug(text, policy)]
    assert wrong == [], wrong[:5]
