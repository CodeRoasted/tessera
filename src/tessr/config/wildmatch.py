"""Git's wildmatch rules with WM_PATHNAME, as `registries.<key>.storage.exclude` patterns use them: `*` and `?` never
match `/`, `**` as a whole path component matches any number of components,
`[...]` is a bracket expression (`!` or `^` negates, ranges, POSIX classes), `\\` escapes. A pattern is
matched against the whole locator (the path below the storage directory)."""

from __future__ import annotations

import re
from functools import lru_cache

_CLASSES = {
    "alnum": "a-zA-Z0-9", "alpha": "a-zA-Z", "blank": " \\t", "cntrl": "\\x00-\\x1f\\x7f", "digit": "0-9",
    "graph": "!-~", "lower": "a-z", "print": " -~", "punct": "!-/:-@\\[-`{-~", "space": " \\t\\n\\r\\f\\v",
    "upper": "A-Z", "xdigit": "0-9A-Fa-f",
}


def _bracket(pattern: str, index: int) -> tuple[str, int] | None:
    """Translate the bracket expression opening at `index`; returns the regex and the index after it."""
    position = index + 1
    negate = position < len(pattern) and pattern[position] in "!^"
    if negate:
        position += 1
    parts: list[str] = []
    first = True
    while position < len(pattern):
        char = pattern[position]
        if char == "]" and not first:
            body = "".join(parts)
            return (f"[^/{body}]" if negate else f"(?!/)[{body}]"), position + 1
        first = False
        if char == "[" and pattern.startswith("[:", position):
            end = pattern.find(":]", position + 2)
            if end < 0 or pattern[position + 2:end] not in _CLASSES:
                return None
            parts.append(_CLASSES[pattern[position + 2:end]])
            position = end + 2
            continue
        if char == "\\" and position + 1 < len(pattern):
            position += 1
            char = pattern[position]
        if position + 2 < len(pattern) and pattern[position + 1] == "-" and pattern[position + 2] != "]":
            low, high = char, pattern[position + 2]
            if high == "\\" and position + 3 < len(pattern):
                high = pattern[position + 3]
                position += 1
            parts.append(f"{re.escape(low)}-{re.escape(high)}" if low <= high else re.escape(low))
            position += 3
            continue
        parts.append(re.escape(char))
        position += 1
    return None


def translate(pattern: str) -> str | None:
    """The regular expression equivalent to `pattern`, or None when the pattern is malformed. A star is an atomic group,
    which keeps the first match of what stands between it and the next star of its kind, `*` in one component, `**`
    across them: that next star takes whatever a later match would leave out. So only the last star of a component and
    the last `**` are tried at each place, and the time is at most the product of the two lengths, with no backtracking
    (ADR-40.2.2)."""
    out: list[str] = []
    index = 0
    star: int | None = None
    deep: int | None = None
    while index < len(pattern):
        char = pattern[index]
        if char == "*":
            stars = 1
            while index + stars < len(pattern) and pattern[index + stars] == "*":
                stars += 1
            at_start = index == 0 or pattern[index - 1] == "/"
            after = index + stars
            at_end = after == len(pattern) or pattern[after] == "/"
            if stars >= 2 and at_start and at_end:
                if after == len(pattern):
                    out.append(".*")
                    index = after
                else:
                    if deep is not None:
                        out[deep] = "(?>(?:.*?/)??"
                        out.append(")")
                    deep, star = len(out), None
                    out.append("(?:.*/)?")
                    index = after + 1
                continue
            if star is not None:
                out[star] = "(?>[^/]*?"
                out.append(")")
            star = len(out)
            out.append("[^/]*")
            index = after
        elif char == "?":
            out.append("[^/]")
            index += 1
        elif char == "[":
            translated = _bracket(pattern, index)
            if translated is None:
                return None
            out.append(translated[0])
            index = translated[1]
        elif char == "\\":
            if index + 1 >= len(pattern):
                return None
            star = None if pattern[index + 1] == "/" else star
            out.append(re.escape(pattern[index + 1]))
            index += 2
        else:
            star = None if char == "/" else star
            out.append(re.escape(char))
            index += 1
    return "".join(out)


MARKS = "*?[\\"
"""The characters that a pattern reads otherwise than as themselves."""


def literal(locator: str) -> str:
    """The pattern that matches `locator` alone: each character a pattern reads otherwise escaped."""
    return "".join(f"\\{char}" if char in MARKS else char for char in locator)


def check(pattern: str) -> str | None:
    """Why `pattern` is not an acceptable exclude pattern, or None."""
    if pattern == "":
        return "an empty pattern"
    if pattern.startswith("/"):
        return "a leading /, where patterns are relative to the storage path"
    if "\n" in pattern or "\r" in pattern:
        return "a line break"
    if translate(pattern) is None:
        return "an unbalanced bracket expression or a trailing backslash"
    return None


@lru_cache(maxsize=64)
def _compiled(patterns: tuple[str, ...]) -> tuple[dict[str, int], re.Pattern[str], tuple[int, ...]]:
    """A list of patterns, each compiled once however long the list: the first place of each that matches its own text
    alone, by that text; the others as one expression, a group ending each; and the place of each group."""
    alone: dict[str, int] = {}
    places: list[int] = []
    for place, pattern in enumerate(patterns):
        if re.search(r"[*?\[\\]", pattern) is None:
            alone.setdefault(pattern, place)
        else:
            places.append(place)
    written = "|".join(rf"{translate(patterns[place])}\Z()" for place in places) if places else "(?!)"
    return alone, re.compile(written, re.DOTALL), tuple(places)


def first(patterns: tuple[str, ...], locator: str) -> str | None:
    """The first of `patterns`, in their order, that matches `locator`; None when none does."""
    if not patterns:
        return None
    alone, others, places = _compiled(patterns)
    found = others.match(locator)
    place = min(alone.get(locator, len(patterns)), places[found.lastindex - 1] if found is not None else len(patterns))
    return patterns[place] if place < len(patterns) else None


def matches(pattern: str, locator: str) -> bool:
    return first((pattern,), locator) is not None
