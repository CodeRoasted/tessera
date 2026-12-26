"""The inline directive (ADR-7.2, ADR-8.2, RUL-202): a word that takes one line out of the Citation scope.

- **Two words, and no block.** `IGNORE` names the line it is written on, `NEXT_LINE` the next line of the file, whatever
  it holds. Each is read as a word of its own, case-sensitive, with whitespace or an edge of the line on each side,
  anywhere on its line, outside a markdown file's code spans, its fenced and indented code blocks and its link
  destinations; in a raw HTML block it is read, though nothing else is.
- **Its reason** is the text after the word, to the end of its line or to the first `-->` after it, less the whitespace
  around it; it is empty when it holds no letter and no digit. A reason is read by nothing: from the word to the end of
  its reason, no Citation, name or link is read, whatever line the directive names.
- **No word of a directive is written bare in Tessera's own source**: Tessera's tests and modules are read whole by
  its own Citation scope, so each text that names a directive is built from `IGNORE` and `NEXT_LINE`, which are only
  ever written inside quotes."""

from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import accumulate

from ..foundation.errors import IGNORE, NEXT_LINE

LINE = "line"
"""The `form` of an `IGNORE` directive (ADR-8.2)."""
NEXT = "next-line"
"""The `form` of a `NEXT_LINE` directive (ADR-8.2)."""
COMMENT_END = "-->"
"""The one end of a comment Tessera reads: a reason stops at the first one after its word (ADR-7.2)."""

CITATION, NAME, LINK = "citation", "name", "link"
"""The kinds of what a directive takes out (ADR-8.2, `Unread.kind`)."""

UNUSED_NEXT = "remove the directive and its reason"
"""The `next:` of `E-IGNORE-UNUSED` (ADR-8.2)."""
REASON_NEXT = "write the reason after the directive, on its line"
"""The `next:` of `E-IGNORE-REASON` (ADR-8.2)."""
FIXTURE_CLAUSE = f"if it is a fixture, write {IGNORE} <reason> on its line, or list its file in citations.exclude"
"""What a padded id's `next:` adds in text read whole (ADR-7.2, AC-369): a script, a YAML file or a markdown file's
front matter holds no markup that exempts a token, so a deliberate fixture there takes a directive on its line, or the
exclusion of its file."""
NUMBERING_CLAUSE = (f"if it cites another numbering, write {IGNORE} <reason> on its line, or list its file in "
                    "citations.exclude")
"""What `E-CITE-WIDTH`'s `next:` offers in text read whole (ADR-7.2, AC-78): a directive on its line, or the exclusion
of its file, with nothing after it."""

_WORD = re.compile(rf"(?<!\S){re.escape(IGNORE)}(?:{re.escape(NEXT_LINE[len(IGNORE):])})?(?!\S)")


@dataclass(frozen=True)
class Written:
    """One directive as its line writes it: the 0-based column of its word, its form (`LINE` or `NEXT`), its reason
    (empty for none) and the end of the span nothing reads, the reason and a closing `-->` included."""

    start: int
    form: str
    reason: str
    end: int


class Ranges:
    """Character ranges of one line, sorted once, so that each token of a long line is not compared with every one."""

    def __init__(self, ranges: Iterable[tuple[int, int]]):
        ordered = sorted(ranges)
        self.starts = [low for low, _ in ordered]
        self.ends = list(accumulate((high for _, high in ordered), max))

    def overlap(self, start: int, end: int) -> bool:
        """Whether one of them starts before `end` and ends after `start`."""
        before = bisect_left(self.starts, end)
        return before > 0 and self.ends[before - 1] > start


def written(text: str, excluded: list[tuple[int, int]]) -> list[Written]:
    """The directives of one line, left to right, outside the `excluded` character ranges (a markdown file's code
    spans and link destinations). A word inside another directive's reason is part of that reason; after a closing
    `-->`, the line is read for another directive."""
    out: list[Written] = []
    outside = Ranges(excluded)
    position = 0
    while True:
        match = _WORD.search(text, position)
        if match is None:
            return out
        if outside.overlap(match.start(), match.start() + 1):
            position = match.end()
            continue
        close = text.find(COMMENT_END, match.end())
        stop = close if close >= 0 else len(text)
        reason = text[match.end():stop].strip()
        end = stop + len(COMMENT_END) if close >= 0 else len(text)
        out.append(Written(match.start(), NEXT if match.group(0) == NEXT_LINE else LINE,
                           reason if any(char.isalnum() for char in reason) else "", end))
        position = end


@dataclass(frozen=True)
class Unread:
    """One thing a directive takes out (ADR-8.2): its kind (`CITATION`, `NAME` or `LINK`), its line and 0-based start,
    and its text as written."""

    kind: str
    line: int
    start: int
    written: str

    def to_json(self) -> dict[str, object]:
        return {"kind": self.kind, "line": self.line, "column": self.start + 1, "written": self.written}


@dataclass(frozen=True)
class Directive:
    """A directive of a file of the Citation scope (ADR-7.2): its file, line and 0-based column, its form, its reason
    (empty for none), the line it names (`target`, None for a `NEXT_LINE` on its file's last line) and what it takes
    out there (`unread`), in line and column order, read as if no other directive named that line. Where an earlier
    directive of the file names the same line, that one alone lists it, and `same_as` is its line and 0-based column.
    It cites nothing (`address`), so a table's restriction keeps it by its path alone."""

    path: str
    line: int
    start: int
    form: str
    reason: str
    target: int | None
    unread: tuple[Unread, ...] = ()
    same_as: tuple[int, int] | None = None

    address = None

    @property
    def column(self) -> int:
        return self.start + 1

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"

    @property
    def word(self) -> str:
        return NEXT_LINE if self.form == NEXT else IGNORE

    def to_json(self) -> dict[str, object]:
        out = {"path": self.path, "line": self.line, "column": self.column, "form": self.form,
               "target": self.target, "reason": self.reason, "unread": [item.to_json() for item in self.unread]}
        return out if self.same_as is None else {**out, "same_as": f"{self.same_as[0]}:{self.same_as[1] + 1}"}


def taking(directives: list[Directive], taken: dict[tuple[str, int], list[Unread]]) -> list[Directive]:
    """`directives` with what they take out (ADR-8.2), `taken` by path and line: each thing listed by the directive
    that lists its line, beside what that one lists already."""
    return [directive if directive.same_as is not None or (directive.path, directive.target) not in taken
            else replace(directive, unread=tuple(sorted([*directive.unread, *taken[directive.path, directive.target]],
                                                        key=lambda item: (item.line, item.start))))
            for directive in directives]

