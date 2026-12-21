"""The byte caps of the Entry shape (ADR-21, AC-591 to AC-595): the count as AC-591 states it, text built to an exact
count, and the reading of a finding's numbers. The tests of the byte caps, of their ratchet and of a draft under them
share these; the count here is the contract's, never the build's."""

from __future__ import annotations

import re

TITLE_COLUMN = 3
"""The column of a directory Entry's title, `# NOTE-1 — …`, as every shape finding locates it."""
HEADING_COLUMN = 4
"""The column of a `## ` heading's text."""


def lines_of(text: str) -> list[str]:
    """The lines of `text` without their line endings, `\\r\\n` and `\\n` alike, from its first line to its last
    non-blank line: the range `max_lines` reads (AC-164, AC-591)."""
    lines = text.replace("\r\n", "\n").split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def count(text: str) -> int:
    """AC-591's count of a range: the UTF-8 bytes of each line without its line ending, plus one byte for each line
    break between two of its lines."""
    lines = lines_of(text)
    return sum(len(line.encode("utf-8")) for line in lines) + max(len(lines) - 1, 0)


def block(heading: str, size: int, lines: int = 3, fill: str = "x") -> str:
    """A section of exactly `size` bytes in `lines` lines, no line ending after its last: `heading`, a blank line, then
    `lines - 2` lines of `fill`, spread as evenly as the bytes allow."""
    body = lines - 2
    rest = size - len(heading.encode("utf-8")) - (lines - 1)
    assert body >= 1 and rest >= body, f"{size} bytes cannot hold {heading!r} and {body} lines"
    width, extra = divmod(rest, body)
    text = "\n".join([heading, ""] + [fill * (width + (1 if n < extra else 0)) for n in range(body)])
    assert count(text) == size, (count(text), size)
    return text


def entry(title: str, size: int, *parts: str, lines: int = 1) -> str:
    """A directory Entry of exactly `size` bytes: `title`, a preamble paragraph of `lines` lines sized to the rest,
    then each of `parts`, a blank line between two, one line ending after the last."""
    fixed = count("\n\n".join([title, *parts])) + 2
    rest = size - fixed - (lines - 1)
    assert rest >= lines, f"{size} bytes cannot hold {title!r} and its parts"
    width, extra = divmod(rest, lines)
    preamble = "\n".join("p" * (width + (1 if n < extra else 0)) for n in range(lines))
    text = "\n\n".join([title, preamble, *parts]) + "\n"
    assert count(text) == size, (count(text), size)
    return text


def said(error: dict) -> str:
    """What a finding says, its location aside: its message, expected, found and next."""
    return " ".join(str(error.get(key, "")) for key in ("message", "expected", "found", "next"))


def names(error: dict, *words: object) -> bool:
    """Whether the finding names each of `words` as a word of its own: `max_bytes` is not named by
    `section_max_bytes`, and 40 is not named by 400."""
    text = said(error)
    return all(re.search(rf"(?<![\w.]){re.escape(str(word))}(?![\w])", text) for word in words)


def names_no_baseline(error: dict, *sizes: int) -> bool:
    """The finding names no size at the baseline: it never says `baseline`, and names none of `sizes`."""
    return "baseline" not in said(error).lower() and not any(names(error, size) for size in sizes)
