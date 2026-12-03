"""Git's wildmatch rules with WM_PATHNAME, as `registries.<key>.storage.exclude` patterns use them (UG-15.3): `*` and `?` never match `/`, `**` as a whole path component matches any number of components,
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
            parts.append(f"{re.escape(low)}-{re.escape(high)}")
            position += 3
            continue
        parts.append(re.escape(char))
        position += 1
    return None


def translate(pattern: str) -> str | None:
    """The regular expression equivalent to `pattern`, or None when the pattern is malformed."""
    out: list[str] = []
    index = 0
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
                    out.append("(?:.*/)?")
                    index = after + 1
                continue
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
            out.append(re.escape(pattern[index + 1]))
            index += 2
        else:
            out.append(re.escape(char))
            index += 1
    return "".join(out)


def literal(locator: str) -> str:
    """The pattern that matches `locator` alone: each character a pattern reads otherwise escaped."""
    return "".join(f"\\{char}" if char in "*?[\\" else char for char in locator)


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


@lru_cache(maxsize=512)
def _compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(translate(pattern), re.DOTALL)


def matches(pattern: str, locator: str) -> bool:
    return _compiled(pattern).fullmatch(locator) is not None
