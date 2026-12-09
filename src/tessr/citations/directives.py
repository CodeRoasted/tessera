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
from dataclasses import dataclass

IGNORE = "tessr:ignore"
"""The directive that takes its own line out of the Citation scope (ADR-7.2)."""
NEXT_LINE = IGNORE + "-next-line"
"""The directive that takes the line after its own out of the Citation scope (ADR-7.2)."""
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


def written(text: str, excluded: list[tuple[int, int]]) -> list[Written]:
    """The directives of one line, left to right, outside the `excluded` character ranges (a markdown file's code
    spans and link destinations). A word inside another directive's reason is part of that reason; after a closing
    `-->`, the line is read for another directive."""
    out: list[Written] = []
    position = 0
    while True:
        match = _WORD.search(text, position)
        if match is None:
            return out
        if any(low <= match.start() < high for low, high in excluded):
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
    out there (`unread`), in line and column order, read as if no other directive named that line. It cites nothing
    (`address`), so a table's restriction keeps it by its path alone."""

    path: str
    line: int
    start: int
    form: str
    reason: str
    target: int | None
    unread: tuple[Unread, ...] = ()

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
        return {"path": self.path, "line": self.line, "column": self.column, "form": self.form,
                "target": self.target, "reason": self.reason, "unread": [item.to_json() for item in self.unread]}

