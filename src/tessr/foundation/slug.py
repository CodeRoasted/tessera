"""The slug of a text (steps 2-4), computed over the Unicode 15.0.0 tables this
package carries (`unicode15`), never over the running Python's `unicodedata`.

Two policies, chosen once per project by `project.slugs`:
- `ascii`: NFKD, drop every combining mark (Mn), full case folding, keep `[a-z0-9]`.
- `unicode`: NFKD, drop a combining mark (Mn) only when its base is an ASCII letter, full case folding,
  drop such marks again (folding can put one on an ASCII letter), NFC, keep the characters of
  categories L, M and N.
Then each maximal run of other characters becomes one `-`, `-` is trimmed at both ends, an empty slug
becomes `section`, and an all-digit slug (`[0-9]` for ascii, category Nd for unicode) is prefixed `h`.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from functools import cache, lru_cache

from . import unicode15

POLICIES = ("ascii", "unicode")
DEFAULT_POLICY = "ascii"
EMPTY_SLUG = "section"
DIGIT_PREFIX = "h"

_HANGUL_S_BASE = 0xAC00
_HANGUL_L_BASE = 0x1100
_HANGUL_V_BASE = 0x1161
_HANGUL_T_BASE = 0x11A7
_HANGUL_L_COUNT = 19
_HANGUL_V_COUNT = 21
_HANGUL_T_COUNT = 28
_HANGUL_N_COUNT = _HANGUL_V_COUNT * _HANGUL_T_COUNT
_HANGUL_S_COUNT = _HANGUL_L_COUNT * _HANGUL_N_COUNT
_ASCII_LETTERS = frozenset(range(ord("A"), ord("Z") + 1)) | frozenset(range(ord("a"), ord("z") + 1))
_ASCII_KEPT = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")
_MARK_CLASSES = frozenset("nce")
_KEPT_CLASSES = frozenset("ncedNL")
_ASCII_SPACE = re.compile("[\t\n\x0b\x0c\r ]+")
_ASCII_TOKEN = re.compile("[a-z0-9]+")


_CLASSES = unicode15.CATEGORY_CODES.translate(str.maketrans("osf", "Lxx"))
"""The table's codes as a slug, an anchor and the markdown parser tell them apart: a letter with no case is a letter."""


def category_class(code: int) -> str:
    """The class letter of one code point: `unicode15.CATEGORY_CODES`'s, less what `_CLASSES` leaves out."""
    return _CLASSES[bisect_right(unicode15.CATEGORY_STARTS, code) - 1]


def word_character(char: str) -> bool:
    """A word character by the pinned Unicode 15.0 table: `_`, or a letter (L*), a mark (M*) or a number (N*);
    never the interpreter's `\\w`, whose Unicode version follows the Python release."""
    return char == "_" or category_class(ord(char)) in _KEPT_CLASSES


def _decompose(code: int, compatibility: bool, out: list[int]) -> None:
    index = code - _HANGUL_S_BASE
    if 0 <= index < _HANGUL_S_COUNT:
        out.append(_HANGUL_L_BASE + index // _HANGUL_N_COUNT)
        out.append(_HANGUL_V_BASE + (index % _HANGUL_N_COUNT) // _HANGUL_T_COUNT)
        if index % _HANGUL_T_COUNT:
            out.append(_HANGUL_T_BASE + index % _HANGUL_T_COUNT)
        return
    mapping = unicode15.DECOMPOSITION.get(code)
    if mapping is None or (mapping[0] and not compatibility):
        out.append(code)
        return
    for part in mapping[1]:
        _decompose(part, compatibility, out)


def _canonical_order(codes: list[int]) -> list[int]:
    """Stable-sort every run of non-starters by canonical combining class."""
    out: list[int] = []
    run: list[int] = []
    for code in codes:
        if unicode15.COMBINING.get(code, 0):
            run.append(code)
            continue
        out.extend(sorted(run, key=lambda point: unicode15.COMBINING[point]))
        run = []
        out.append(code)
    out.extend(sorted(run, key=lambda point: unicode15.COMBINING[point]))
    return out


def _decomposed(text: str, compatibility: bool) -> list[int]:
    codes: list[int] = []
    for char in text:
        _decompose(ord(char), compatibility, codes)
    return _canonical_order(codes)


def nfkd(text: str) -> str:
    return "".join(map(chr, _decomposed(text, compatibility=True)))


def _compose_pair(first: int, second: int) -> int | None:
    l_index = first - _HANGUL_L_BASE
    v_index = second - _HANGUL_V_BASE
    if 0 <= l_index < _HANGUL_L_COUNT and 0 <= v_index < _HANGUL_V_COUNT:
        return _HANGUL_S_BASE + (l_index * _HANGUL_V_COUNT + v_index) * _HANGUL_T_COUNT
    s_index = first - _HANGUL_S_BASE
    t_index = second - _HANGUL_T_BASE
    if 0 <= s_index < _HANGUL_S_COUNT and s_index % _HANGUL_T_COUNT == 0 and 0 < t_index < _HANGUL_T_COUNT:
        return first + t_index
    return unicode15.COMPOSITION.get((first, second))


def nfc(text: str) -> str:
    """Canonical decomposition, canonical ordering, then the canonical composition algorithm (UAX #15), which leave an
    ASCII text as it is."""
    if text.isascii():
        return text
    codes = _decomposed(text, compatibility=False)
    out: list[int] = []
    starter: int | None = None
    last_class = 0
    for code in codes:
        ccc = unicode15.COMBINING.get(code, 0)
        if starter is not None and (last_class < ccc or last_class == 0):
            composite = _compose_pair(out[starter], code)
            if composite is not None:
                out[starter] = composite
                continue
        if ccc == 0:
            starter = len(out)
        last_class = ccc
        out.append(code)
    return "".join(map(chr, out))


def casefold(text: str) -> str:
    """Full case folding (CaseFolding.txt statuses C and F), code point by code point; of an ASCII text, its
    lower-casing."""
    if text.isascii():
        return text.lower()
    folded: list[str] = []
    for char in text:
        mapping = unicode15.CASE_FOLDING.get(ord(char))
        folded.append(char if mapping is None else "".join(map(chr, mapping)))
    return "".join(folded)


def lowercase(text: str) -> str:
    """The full lower-case mapping of Unicode 15.0.0, code point by code point."""
    lowered: list[str] = []
    for char in text:
        mapping = unicode15.LOWERCASE.get(ord(char))
        lowered.append(char if mapping is None else "".join(map(chr, mapping)))
    return "".join(lowered)


def _drop_marks(text: str, policy: str) -> str:
    kept: list[str] = []
    base: int | None = None
    for char in text:
        code = ord(char)
        cls = category_class(code)
        if cls == "n" and (policy == "ascii" or base in _ASCII_LETTERS):
            continue
        if cls not in _MARK_CLASSES:
            base = code
        kept.append(char)
    return "".join(kept)


def slug_character(char: str, policy: str) -> bool:
    """Whether a slug under `policy` can hold `char` as written: a kept character case folding leaves alone."""
    if policy == "ascii":
        return char in _ASCII_KEPT
    return category_class(ord(char)) in _KEPT_CLASSES and casefold(char) == char


_ASCII_RUN = re.compile(r"[a-z0-9]+")
_UNPARTED = re.compile(r"[A-Za-z0-9\x80-\U0010ffff]+")
"""What no ASCII character that ends a word under either policy parts: one such is any but a letter or a digit."""


def _runs(text: str, policy: str) -> list[str]:
    """The maximal runs of the characters a slug under `policy` keeps, after its normalisation and case folding; of
    an ASCII text, which both normalisations leave alone, holding no mark and folding as `str.lower` folds, under
    either policy the runs of ASCII letters and digits it lowers to (`_ASCII_RUN`)."""
    if text.isascii():
        return _ASCII_RUN.findall(text.lower())
    return _folded_runs(text, policy)


def _folded_runs(text: str, policy: str) -> list[str]:
    """`_runs` of any text, through the Unicode 15.0.0 tables."""
    if policy == "ascii":
        folded = casefold(_drop_marks(nfkd(text), policy))
    else:
        folded = nfc(_drop_marks(casefold(_drop_marks(nfkd(text), policy)), policy))
    if policy == "ascii":
        keep = [char in _ASCII_KEPT for char in folded]
    else:
        keep = [category_class(ord(char)) in _KEPT_CLASSES for char in folded]
    runs: list[str] = []
    pieces: list[str] = []
    for char, kept in zip(folded, keep):
        if kept:
            pieces.append(char)
        elif pieces:
            runs.append("".join(pieces))
            pieces = []
    if pieces:
        runs.append("".join(pieces))
    return runs


def slug(text: str, policy: str = DEFAULT_POLICY) -> str:
    if policy not in POLICIES:
        raise ValueError(f"unknown slug policy {policy!r}")
    result = "-".join(_runs(text, policy))
    if result == "":
        return EMPTY_SLUG
    return DIGIT_PREFIX + result if all_digits(result, policy) else result


SEGMENT_MAX = 255
"""The most characters of a slug, and of a declared label, in an Address (ADR-draft-32c1f8-13.2.2)."""


def segment(text: str, policy: str = DEFAULT_POLICY) -> str:
    """The slug of `text` as an Address holds it: one of more than `SEGMENT_MAX` characters is its first ones, less a
    `-` at their end, digits alone taking `DIGIT_PREFIX` within the same bound."""
    result = slug(text, policy)
    if len(result) <= SEGMENT_MAX:
        return result
    kept = result[:SEGMENT_MAX].rstrip("-")
    return (DIGIT_PREFIX + kept)[:SEGMENT_MAX] if all_digits(kept, policy) else kept


ANCHOR_KEPT = frozenset("LnceNd")
ANCHOR_KEPT_CHARACTERS = frozenset(" -_")
_ANCHOR_CUT = re.compile(r"[^a-z0-9 _-]+")


def heading_anchor(text: str) -> str:
    """GitHub's anchor of a heading whose plain text is `text`, before the suffix a repeated anchor takes."""
    if text.isascii():
        return _ANCHOR_CUT.sub("", text.lower()).replace(" ", "-")
    kept = [char for char in lowercase(text)
            if char in ANCHOR_KEPT_CHARACTERS or category_class(ord(char)) in ANCHOR_KEPT]
    return "".join(kept).replace(" ", "-")


def all_digits(text: str, policy: str = DEFAULT_POLICY) -> bool:
    """Whether every character of `text` is a digit under `policy`, so that a slug of it starts with `DIGIT_PREFIX`:
    an ASCII digit under `ascii`, a decimal digit of any script under `unicode`."""
    return (all(char in "0123456789" for char in text) if policy == "ascii"
            else all(category_class(ord(char)) == "d" for char in text))


def token_set(text: str, policy: str = DEFAULT_POLICY) -> frozenset[str]:
    """The set of the slug's tokens of `text` (ADR-22.2.1): the kept runs of `_runs(text, policy)`, computed by an
    ASCII fast path. No step of the slug joins two characters across ASCII whitespace (it decomposes, folds, drops
    and composes characters in place, and whitespace is kept by neither policy and is a starter), so the text's runs
    are the union of its ASCII-whitespace-separated words' runs; a word made only of ASCII characters is its own
    NFKD and its case folding is its lower-casing, so its runs are its `[a-z0-9]` runs after lower-casing under
    either policy. Every other word goes through `_runs`."""
    if policy not in POLICIES:
        raise ValueError(f"unknown slug policy {policy!r}")
    found: set[str] = set()
    plain: list[str] = []
    for line in text.split("\n"):
        if line.isascii():
            plain.append(line)
            continue
        for word in _ASCII_SPACE.split(line):
            if word.isascii():
                plain.append(word)
            else:
                found.update(_runs(word, policy))
    found.update(_ASCII_TOKEN.findall("\n".join(plain).lower()))
    return frozenset(found)


@lru_cache(maxsize=4096)
def _separates(char: str, policy: str) -> bool:
    """A character that ends a word: not a mark, and no character a slug keeps comes of it."""
    return category_class(ord(char)) not in _MARK_CLASSES and not _runs(char, policy)


def words(text: str, policy: str = DEFAULT_POLICY) -> list[tuple[str, int, int]]:
    """The slug's tokens of `text`, each with the code-point range of the word it comes from: a word is a maximal run
    of characters none of which `_separates`, and its tokens are its own kept runs, so the tokens of a text are its
    slug's hyphen-separated parts, less the empty and all-digit rules, which apply to a whole slug only. An ASCII word
    is its own one token, lowered; any other is read once however often `text` writes it."""
    if policy not in POLICIES:
        raise ValueError(f"unknown slug policy {policy!r}")
    if text.isascii():
        return [(found.group(), *found.span()) for found in _ASCII_RUN.finditer(text.lower())]
    out: list[tuple[str, int, int]] = []
    held: dict[str, list[tuple[str, int, int]]] = {}
    for found in _UNPARTED.finditer(text):
        written, at = found.group(), found.start()
        if written.isascii():
            out.append((written.lower(), at, found.end()))
            continue
        if written not in held:
            held[written] = _words(written, policy)
        out.extend((token, at + start, at + end) for token, start, end in held[written])
    return out


def _words(text: str, policy: str) -> list[tuple[str, int, int]]:
    """`words` of any text, character by character."""
    out: list[tuple[str, int, int]] = []
    start: int | None = None
    for position, char in enumerate(text):
        if not _separates(char, policy):
            if start is None:
                start = position
        elif start is not None:
            out.extend((token, start, position) for token in _runs(text[start:position], policy))
            start = None
    if start is not None:
        out.extend((token, start, len(text)) for token in _runs(text[start:], policy))
    return out


def character_class(codes: str) -> str:
    """The inside of a regular-expression class: every character whose code in the pinned Unicode 15.0 table
    (`unicode15.CATEGORY_CODES`) is one of `codes`."""
    starts = (*unicode15.CATEGORY_STARTS, 0x110000)
    ranges: list[list[int]] = []
    for low, end, code in zip(starts, starts[1:], unicode15.CATEGORY_CODES):
        if code not in codes:
            continue
        if ranges and ranges[-1][1] + 1 == low:
            ranges[-1][1] = end - 1
        else:
            ranges.append([low, end - 1])
    return "".join(re.escape(chr(low)) if low == high else f"{re.escape(chr(low))}-{re.escape(chr(high))}"
                   for low, high in ranges)


@cache
def word_class() -> str:
    """A regular-expression class of the word characters of the pinned Unicode 15.0 table (`word_character`):
    `_`, and every letter, mark and number."""
    return "_" + character_class("ncedNLo")
