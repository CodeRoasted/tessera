"""Citations: the one definition every consumer reads — `check`, the exact-token
rewriter (`migrate`, `renumber`, sync's rewrite of provisional citations), the identity judge.

- **The token**: a maximal `PREFIX-n(.segment)*` of a declared prefix, preceded by no
  `[A-Za-z0-9_-]`; it extends segment by segment only while the next `.` is followed by a character a
  segment can start with, so a final `.` is punctuation (`see DEC-3.` cites `DEC-3`); the character after
  it is not `[A-Za-z0-9_]` (`DEC-1x` and `DEC-1_` cite nothing). A provisional id (`PREFIX-draft-<clone6>-<k>`) is a
  token too, so `check` can refuse it. A segment that does not
  resolve is still part of the token (`DEC-12.md` cites section `md`, Q9).
- **A zero-padded lookalike** (RUL-101): a token that would be a citation but for leading zeros in its
  number (`DEC-001.2`) cites nothing and is listed apart, for `check` to report; it is silent only after `/` (a
  path component) or when its number is followed by `-` and a character the project's slugs hold (a `{n:03}`
  file name's title). No exemption reads a file extension.
- **The scope**: every tracked text file of the judged tree (git's rule: no NUL in the first 8 000
  bytes), in the working tree also its unmerged paths and the untracked candidates of the declared Registries
  (ADR-26.2.17), except `.tessera/`, the files `citations.exclude` matches, and, inside a markdown file, code
  (code spans, fenced and indented code blocks and raw HTML blocks, Q2) and the destination of every inline link,
  image and link reference definition: a path is not an address, and the link is judged by `check`'s links arm
  (`links`). Markdown is read with the GitHub table extension, so a code span inside a table cell is code, and a
  cell boundary ends a span as GFM does.
- **The links** (UGD-7.1): each markdown file's inline links, images and reference definitions outside code, with
  the line and column of the link's first character and its destination as it reads, kept beside the citations for
  `check`'s arm C5.
- **The table** (UGD-8.2): every citation sorted by path (UTF-8 bytes), line, column, each with its git line
  (git counts LF only, the reader also a bare CR), each citing file's blob id, and the reverse map from an
  address to its citers; each file's scan is cached in the derived index per content."""

from __future__ import annotations

import codecs
import hashlib
import re
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from os.path import commonprefix
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Collection, Iterable, Mapping

from ..config import declare as declaring
from ..documents.address import parse as parse_address, provisional_prefix
from ..documents.destinations import resolve as resolve_destination
from ..documents.forms import form_key, node_table
from ..documents.markdown import (REPLACEMENT, Block, Document, SourceLine, WrittenLink, front_matter_end, inline,
                                  line_texts, parse, split_lines, split_row, written_links)
from ..documents.rows import ID_KEY, LOCATOR_MARK, TABLE as ROW_TABLE
from ..foundation import clonefiles, leftout
from ..foundation.errors import Rewrite, fail
from ..foundation.gitio import Git
from ..foundation.numbers import number_of
from ..foundation.scope import SCOPE
from ..foundation.slug import DEFAULT_POLICY, slug_character
from ..foundation.wire import canonical_json
from ..registries.index import IN_FLIGHT, UNREAD_NODES
from . import directives as directing, scanpool
from .directives import CITATION, LINK, Directive, Unread

if TYPE_CHECKING:
    from ..config.config import DesiredState

BINARY_PROBE = 8000
TESSERA_DIR = ".tessera/"
_REGULAR = ("100644", "100755")


@dataclass(frozen=True)
class Citation:
    """A Citation: its file, line and character span, and the Address it reads; `zeros`, the leading zeros
    its number is written with, which a token of a prefix read under the cite policy `relaxed` may hold (ADR-7.2),
    none otherwise."""

    path: str
    line: int
    start: int
    end: int
    address: str
    zeros: int = 0

    kind = "address"

    @property
    def column(self) -> int:
        return self.start + 1

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"

    @property
    def written(self) -> str:
        return padded_as(self.address, self.zeros)

    def replacement(self, new: str) -> str:
        """The text a rewriter writes in place of this citation for the Address `new`: its digits kept as written when
        `new` names the same number (ADR-7.2), so a padded token's new prefix or segments keep its zeros."""
        return padded_as(new, self.zeros) if _number_of(new) == _number_of(self.address) else new

    def rewritten(self, new: str, follows: tuple[str, ...] = ()) -> Rewrite:
        """The rewrite of this citation's text to the Address `new` (`replacement`), following the change of the paths
        `follows` (`Rewrite.follows`)."""
        return Rewrite(self.path, self.line, self.start, self.end, self.written, self.replacement(new), follows)


_HEAD = re.compile(r"\A([A-Z][A-Z0-9]{0,7})-(0*)([1-9][0-9]*)")
"""An id's head as a token writes it: its prefix, the leading zeros of its number, and the number."""


def _number_of(text: str) -> str | None:
    match = _HEAD.match(text)
    return match.group(3) if match is not None else None


def padded_as(address: str, zeros: int) -> str:
    if not zeros:
        return address
    match = _HEAD.match(address)
    return f"{match.group(1)}-{'0' * zeros}{address[len(match.group(1)) + 1:]}"


def cited(path: str, line: int, start: int, end: int, token: str) -> Citation:
    """The Citation of a token as `token_pattern` matches it: the Address its number reads, whatever its leading
    zeros (ADR-7.2), and the zeros it is written with."""
    match = _HEAD.match(token)
    if match is None or not match.group(2):
        return Citation(path, line, start, end, token)
    return Citation(path, line, start, end, f"{match.group(1)}-{token[match.end(2):]}", len(match.group(2)))


@dataclass(frozen=True)
class Link:
    """A markdown link, image or reference definition of the scope (UGD-7.1): its file, the line and character offset
    of its first character, its destination as it reads, the line and character offset just after its last character
    (`WrittenLink`), and where its destination is written, a line and a character range, angle brackets included."""

    path: str
    line: int
    start: int
    destination: str
    end_line: int
    end: int
    destination_line: int
    destination_start: int
    destination_end: int

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.start + 1}"


def _segment_char(char: str) -> bool:
    return char == "-" or char.isalnum()


def _segment_start(char: str) -> bool:
    return char.isalnum()


def _alternatives(prefixes: Collection[str]) -> str:
    return "|".join(re.escape(prefix) for prefix in sorted(prefixes, key=lambda p: (-len(p), p)))


def _after(own: str | None) -> str:
    """What stands before a local token: never `::`, but after `own`, the repository's own scope, given (ADR-33.2.2)."""
    if own is None:
        return "(?<!::)"
    return rf"(?:(?<!::)|(?<=[^A-Za-z0-9_-]{own}::)|(?<=^{own}::))"


def token_pattern(prefixes: Collection[str], relaxed: Collection[str], own: str | None = None) -> re.Pattern[str]:
    """A local Citation's token: a prefix of `prefixes`, a dash and a number, never right after `::`, where it
    is the Address of a foreign Citation, unless its scope is `own` (`_after`). The number has no leading zero, but in a prefix of `relaxed`,
    read under the cite policy `relaxed` (ADR-7.2), where it is any run of digits holding one other than `0`."""
    relaxed = frozenset(relaxed)
    strict = [prefix for prefix in prefixes if prefix not in relaxed]
    loose = [prefix for prefix in prefixes if prefix in relaxed]
    numbers = [rf"(?:{_alternatives(strict)})-(?:draft-[0-9a-f]{{6}}-)?[1-9][0-9]*"] if strict else []
    if loose:
        numbers.append(rf"(?:{_alternatives(loose)})-(?:draft-[0-9a-f]{{6}}-[1-9][0-9]*|0*[1-9][0-9]*)")
    return re.compile(rf"(?<![A-Za-z0-9_-]){_after(own)}(?:{'|'.join(numbers) or '(?!)'})")


def padded_pattern(prefixes: Collection[str], own: str | None = None) -> re.Pattern[str]:
    """A zero-padded lookalike of a prefix of `prefixes`: read under the cite policy `strict` alone."""
    return re.compile(rf"(?<![A-Za-z0-9_-]){_after(own)}(?:{_alternatives(prefixes) or '(?!)'})-0+[1-9][0-9]*")


FOREIGN = re.compile(rf"(?<![A-Za-z0-9_-])({SCOPE})::([A-Z][A-Z0-9]{{0,7}}-0*[1-9][0-9]*)")
"""A foreign Citation's head (ADR-33.2.2): a scope, `::`, any prefix of the configuration's grammar and a number, its
leading zeros read under the foreign Registry's cite policy (ADR-7.2, `scopes.verdict`); its segments follow as a local
Citation's do (`scan_line`)."""


HEAD = re.compile(rf"(?<![A-Za-z0-9_-])({SCOPE})::(\w+(?:[-.]\w+)*)")
"""A foreign head (ADR-33.2.2, RUL-173): a scope, `::`, then the first word, a single `-` or `.` between word characters
continuing it. In markdown prose after a declared scope it is one span, so no local name is matched inside it."""


def foreign_line(text: str, excluded: list[tuple[int, int]]) -> list[tuple[int, int, str, str]]:
    """(start, end, scope, address) of every foreign token of one line outside the excluded character ranges
    (ADR-33.2.2): one span, the scope, `::` and the Address."""
    return [(start, end, token.split("::", 1)[0], token.split("::", 1)[1])
            for start, end, token in scan_line(text, FOREIGN, excluded)]


def scan_line(text: str, pattern: re.Pattern[str], excluded: list[tuple[int, int]]) -> list[tuple[int, int, str]]:
    """(start, end, token) of every citation in one line, outside the excluded character ranges. Tokens are found left
    to right, so each range is read once: `high` is the furthest end of the ranges starting before the token's end."""
    out = []
    position = 0
    ranges = sorted(excluded)
    index = high = 0
    while True:
        match = pattern.search(text, position)
        if match is None:
            return out
        end = match.end()
        while end + 1 < len(text) and text[end] == "." and _segment_start(text[end + 1]):
            end += 1
            while end < len(text) and _segment_char(text[end]):
                end += 1
        position = end
        if end < len(text) and (text[end].isascii() and (text[end].isalnum() or text[end] == "_")):
            continue
        while index < len(ranges) and ranges[index][0] < end:
            high = max(high, ranges[index][1])
            index += 1
        if match.start() < high:
            continue
        out.append((match.start(), end, text[match.start():end]))


def _spans_of(block: Block, refmap: dict[str, tuple[str, str]], spans: dict[int, list[tuple[int, int]]]) -> None:
    """The code spans of a paragraph or a heading, as character ranges of their source lines."""
    subject = "\n".join(line.text for line in block.lines)
    starts = []
    offset = 0
    for content in block.lines:
        starts.append(offset)
        offset += len(content.text) + 1
    for low, high in inline(subject, refmap).code_spans:
        for index in range(bisect_right(starts, low) - 1, bisect_left(starts, high)):
            content, first = block.lines[index], starts[index]
            last = first + len(content.text)
            spans.setdefault(content.line, []).append(
                (content.column + max(low, first) - first, content.column + min(high, last) - first))


def markdown_code(document: Document) -> tuple[set[int], dict[int, list[tuple[int, int]]]]:
    """A document's markdown code (Q2): the lines of its code blocks, fenced or indented, and the code spans of its
    paragraphs, headings and table cells, by line, as character ranges of their source lines; what the Prompt hint's
    misspellings read outside (ADR-22.2.2)."""
    lines: set[int] = set()
    spans: dict[int, list[tuple[int, int]]] = {}

    def visit(block: Block) -> None:
        if block.kind == "code_block":
            lines.update(range(block.start_line, max(block.end_line, block.start_line) + 1))
            return
        if block.kind in ("paragraph", "heading") and block.lines:
            _spans_of(block, document.refmap, spans)
        if block.kind == "table":
            _cell_spans(block, document.refmap, spans)
        for child in block.children:
            visit(child)

    visit(document.root)
    return lines, spans


def _cell_spans(block: Block, refmap: dict[str, tuple[str, str]], spans: dict[int, list[tuple[int, int]]]) -> None:
    """The code spans of every cell of a table, each cell parsed on its own (GFM splits cells first)."""
    for content in block.lines:
        for cell in split_row(content.text):
            for low, high in inline(cell.text, refmap).code_spans:
                if high > low:
                    spans.setdefault(content.line, []).append(
                        (content.column + cell.offsets[low], content.column + cell.offsets[high - 1] + 1))


def _runs(lines: set[int]) -> list[list[int]]:
    """A set of line numbers as its runs of consecutive lines, `[first, last]` each, ascending."""
    out: list[list[int]] = []
    for number in sorted(lines):
        if out and out[-1][1] + 1 == number:
            out[-1][1] = number
        else:
            out.append([number, number])
    return out


def _parsed(data: bytes) -> "ParseReading":
    """A markdown file's one parse (ADR-23.2.8): the lines of code and HTML blocks; per line the character ranges of
    its code spans and of its link destinations, which leave the scope as code does; its links (`written_links`);
    and its scope record (`scope_key`), the name scope that parse yields: the first body line, after the front
    matter (`body`); the runs of lines of code blocks, HTML blocks and block quotes (`out`); per line the excluded
    character ranges, `[line, start, end]` each (`excluded`); the runs of lines whose line ending a multi-word name
    may cross, every line of a paragraph or heading but its last (`joined`); the runs of heading lines
    (`headings`); and the runs of lines of code blocks and HTML blocks alone (`code`), where no Citation of any kind
    is read, as the editor's completion reads them (`navigation.Citable`); and the lines of code blocks alone, fenced
    and indented, where no directive is read either (`directives`), as it is in an HTML block; its unresolved
    merge conflicts (`Document.conflicts`); and the first of its lines nested too deep (`Document.too_deep`,
    `written_links`), None for none."""
    return read_parse(parse(data, tables=True))


ParseReading = tuple[set[int], dict[int, list[tuple[int, int]]], list[WrittenLink], dict[str, Any], set[int],
                     list[tuple[int, int, int, bool]], int | None]
"""A markdown file's one parse as a scan reads it (`_parsed`): its code lines, its excluded spans by line, its links,
its scope record, its fenced lines, its unresolved conflicts and its first line nested too deep. No reader mutates
one, so a draft's evidence and its citation table share it."""


@dataclass(frozen=True)
class Parsed:
    """The parse a draft read a markdown file's evidence from (`evidence_of`), with the digest of the bytes it parsed:
    the citation table that judges the same bytes scans from it rather than parsing them again (`citation_table`)."""

    digest: str
    reading: ParseReading


def read_parse(document: Document) -> ParseReading:
    """`_parsed`'s reading of a document already parsed with tables (`parse(data, tables=True)`): the one parse a
    draft shares between a file's evidence and its root title (`evidence_of`)."""
    lines: set[int] = set()
    fenced: set[int] = set()
    spans: dict[int, list[tuple[int, int]]] = {}
    out: set[int] = set()
    joined: set[int] = set()
    headings: set[int] = set()

    def visit(block: Block, quoted: bool) -> None:
        if block.kind in ("code_block", "html_block"):
            covered = range(block.start_line, max(block.end_line, block.start_line) + 1)
            lines.update(covered)
            out.update(covered)
            if block.kind == "code_block":
                fenced.update(covered)
            return
        if block.kind == "block_quote":
            out.update(range(block.start_line, max(block.end_line, block.start_line) + 1))
            quoted = True
        if block.kind in ("paragraph", "heading") and block.lines:
            _spans_of(block, document.refmap, spans)
            if not quoted:
                joined.update(content.line for content in block.lines[:-1])
                if block.kind == "heading":
                    headings.update(content.line for content in block.lines)
        if block.kind == "table":
            _cell_spans(block, document.refmap, spans)
        for child in block.children:
            visit(child, quoted)

    visit(document.root, False)
    deep = [*document.too_deep]
    links = written_links(document, deep)
    for link in links:
        spans.setdefault(link.destination_line, []).append((link.destination_start, link.destination_end))
    scope = {"body": front_matter_end(document.source) + 1, "out": _runs(out), "code": _runs(lines),
             "excluded": [[line, start, end] for line in sorted(spans) for start, end in spans[line]],
             "joined": _runs(joined), "headings": _runs(headings)}
    return lines, spans, links, scope, fenced, document.conflicts, min(deep, default=None)


_WORD_BYTES = directing.IGNORE.encode("ascii")
BOM = "\ufeff"
"""A byte order mark, which a file may open with: before a directive that opens the file, it is the line's edge."""


def _directives(data: bytes, lines: list[SourceLine], fenced: set[int], spans: dict[int, list[tuple[int, int]]]
                ) -> list[tuple[int, directing.Written, int | None]]:
    """Every directive of a file (`directives.written`), `(line, directive, the line it names)` each, in line and
    column order: none in a markdown file's code block (`fenced`), code span or link destination (`spans`). A
    `NEXT_LINE` on the file's last line names none, and a byte order mark opening the file is the edge of its first
    line. A file whose bytes never hold the word, nearly every one, is
    not read line by line."""
    if _WORD_BYTES not in data:
        return []
    last = lines[-1].number if lines else 0
    out = []
    for source in lines:
        if source.number in fenced:
            continue
        text = source.text
        if source.number == 1 and text.startswith(BOM):
            text = " " + text[len(BOM):]
        for found in directing.written(text, spans.get(source.number, [])):
            target = source.number if found.form == directing.LINE else source.number + 1
            out.append((source.number, found, target if target <= last else None))
    return out


def lines_unread(path: str, data: bytes) -> list[str]:
    """The text of each line that a directive of the file at `path` names (ADR-7.2), in line order."""
    if _WORD_BYTES not in data:
        return []
    fenced: set[int] = set()
    spans: dict[int, list[tuple[int, int]]] = {}
    if path.endswith(".md"):
        _, spans, _, _, fenced, _, _ = _parsed(data)
    lines = split_lines(data)
    named = {target for _, _, target in _directives(data, lines, fenced, spans) if target is not None}
    return [lines[number - 1].text for number in sorted(named)]


def _reasons(found: list[tuple[int, directing.Written, int | None]]) -> dict[int, list[tuple[int, int]]]:
    """The character ranges nothing reads, by line: each directive's word and reason (ADR-7.2)."""
    out: dict[int, list[tuple[int, int]]] = {}
    for line, written, _ in found:
        out.setdefault(line, []).append((written.start, written.end))
    return out


def _read_links(written: list[WrittenLink], reasons: dict[int, list[tuple[int, int]]]) -> list[WrittenLink]:
    """The links a markdown file's scope reads: each but those whose first character stands in a directive's word or
    reason, which nothing reads (ADR-7.2)."""
    unread = {line: directing.Ranges(ranges) for line, ranges in reasons.items()}
    return [link for link in written
            if link.line not in unread or not unread[link.line].overlap(link.column, link.column + 1)]


def _scoped(scope: dict[str, Any], found: list[tuple[int, directing.Written, int | None]]) -> dict[str, Any]:
    """A markdown file's scope record with its directives read (ADR-7.2): the runs of lines they name (`unread`), where
    no name is read, and each directive's word and reason among the excluded ranges."""
    reasons = [[line, start, end] for line, spans in sorted(_reasons(found).items()) for start, end in spans]
    excluded = sorted([*scope["excluded"], *reasons])
    return {**scope, "excluded": excluded,
            "unread": _runs({target for _, _, target in found if target is not None})}


def padded_tokens(text: str, pattern: re.Pattern[str], excluded: list[tuple[int, int]],
                  slugs: str) -> tuple[list[tuple[int, int, str]], list[tuple[int, int, str]]]:
    """(start, end, token) of every zero-padded lookalike in one line outside the excluded ranges (the code spans
    and the line's citations): those reported, and those exempt, after `/` or with a number followed by `-` and a
    slug character."""
    reported, exempt = [], []
    for start, end, token in scan_line(text, pattern, excluded):
        number_end = start + len(token.split(".", 1)[0])
        after_path = start > 0 and text[start - 1] == "/"
        titled = (number_end + 1 < len(text) and text[number_end] == "-"
                  and slug_character(text[number_end + 1], slugs))
        (exempt if after_path or titled else reported).append((start, end, token))
    return reported, exempt


def padded_line(text: str, pattern: re.Pattern[str], excluded: list[tuple[int, int]],
                 slugs: str) -> list[tuple[int, int, str]]:
    """The reported zero-padded lookalikes of one line (`padded_tokens`). A file's scan reads them, and so do a
    text's links (`navigation.text_links`)."""
    return padded_tokens(text, pattern, excluded, slugs)[0]


@dataclass(frozen=True)
class Conflict:
    """An unresolved git conflict of a markdown file (ADR-26.2.18): the lines of its `<<<<<<<`, `=======` and
    `>>>>>>>` markers, and whether one of them stands in a code block of the file as written (`coded`). It cites
    nothing (`address` None), so a table's restriction keeps it by its path alone."""

    path: str
    line: int
    middle: int
    closed: int
    coded: bool

    address = None


@dataclass(frozen=True)
class Refused:
    """A markdown file the scan cannot read as a page shows it, whatever it holds: the code of its finding,
    `E-CHECK-DEPTH` (ADR-40.2.1) or `E-CHECK-BINARY` (ADR-40.2.8), and its line. It cites
    nothing (`address` None), so a table's restriction keeps it by its path alone."""

    path: str
    code: str
    line: int

    address = None


@dataclass(frozen=True)
class ForeignCitation:
    """A Citation of another repository's Address (ADR-33.2.2): its file, line and character span, the scope and `::`
    included, the scope it names, the Address in that scope its number reads, and the leading zeros that number is
    written with (`Citation.zeros`), which the foreign Registry's cite policy judges (ADR-7.2)."""

    path: str
    line: int
    start: int
    end: int
    scope: str
    address: str
    zeros: int = 0

    @property
    def column(self) -> int:
        return self.start + 1

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"

    @property
    def written(self) -> str:
        return f"{self.scope}::{padded_as(self.address, self.zeros)}"


def foreign_cited(path: str, line: int, start: int, end: int, scope: str, token: str) -> ForeignCitation:
    """The foreign Citation of a token as `FOREIGN` matches it, its Address as written after `::` (`cited`)."""
    read = cited(path, line, start, end, token)
    return ForeignCitation(path, line, start, end, scope, read.address, read.zeros)


@dataclass(frozen=True)
class ForeignName:
    """A Citation of another repository's declared name (ADR-33.2.11, RUL-173): its file, the line and 0-based character
    offset of its scope's first code point, the span as written from the scope to the end of the name (a span crossing
    a line ending holds it, N6), the scope, the name of that scope it cites, and its kind: `matched`, the longest name
    of the fetched scope matching there; `head`, the scope never fetched, so the head alone is claimed; `unknown`, the
    scope fetched and no name of it matching at the head, or two only after folding (`ties`)."""

    path: str
    line: int
    start: int
    span: str
    scope: str
    name: str | None
    kind: str
    ties: tuple[str, ...] = ()

    address = None
    """No local Address: a filter over a table's citations by the Address they cite keeps none for it."""

    @property
    def column(self) -> int:
        return self.start + 1

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"

    @property
    def written(self) -> str:
        """The token as a finding names it: `<scope>::<name>` for a match, the head as written otherwise."""
        return f"{self.scope}::{self.name}" if self.kind == MATCHED else self.span

    @property
    def pieces(self) -> list[tuple[int, int, int]]:
        """The span's code points line by line (`NameCitation.pieces`)."""
        return NameCitation(self.path, self.line, self.start, "", self.span, False).pieces


MATCHED = "matched"
HEAD_ONLY = "head"
UNMATCHED = "unknown"


@dataclass
class Scan:
    """One file's scan: its citations, its zero-padded lookalikes reported and exempt (as `Citation`s whose address is
    the token as written), its links, for a markdown file the scope record its one parse yields (`_parsed`), its
    unresolved conflicts (`Document.conflicts`), and its foreign tokens (`foreign`, ADR-33.2.2), each one span no
    local Citation and no lookalike starts inside."""

    citations: list[Citation]
    lookalikes: list[Citation]
    exempt: list[Citation]
    links: list[Link]
    scope: dict[str, Any] | None
    conflicts: list[tuple[int, int, int, bool]] = field(default_factory=list)
    foreign: list[ForeignCitation] = field(default_factory=list)
    heads: list[tuple[int, int, int, str]] = field(default_factory=list)
    """In a markdown file's prose of the name scope, each foreign head, `(line, start, end, scope)`: the span from a
    scope to the end of the first word after its `::` (`HEAD`), whatever the scope; the name scan claims those of a
    declared scope. A name after a scope is read where a local name is (ADR-33.2.11), so a block quote's line or the
    front matter's, which the name scope blanks, holds no head."""
    directives: list[tuple[int, directing.Written, int | None]] = field(default_factory=list)
    """Its directives (ADR-7.2), `(line, directive, the line it names)` each, in line and column order."""
    link_texts: dict[tuple[int, int], str] = field(default_factory=dict)
    """The text as written of each link whose first character stands on a line a directive names, by its line and
    0-based start: what the directive lists it taken out as (ADR-8.2)."""
    refused: tuple[str, int] | None = None
    """For a markdown file that `check` refuses as a whole (`Refused`), the code and the line."""

    def unread(self) -> set[int]:
        return {target for _, _, target in self.directives if target is not None}


def scan(path: str, data: bytes, pattern: re.Pattern[str], padded: re.Pattern[str] | None, slugs: str,
         reading: ParseReading | None = None) -> Scan:
    """The scan of one file: given `padded` (`padded_pattern`) and the slug policy, its lookalikes too; a markdown
    file is parsed once, for its code, its links and its scope record, or read from `reading`, the parse of these
    bytes a caller already holds."""
    nul = data.find(b"\0", 0, BINARY_PROBE)
    if nul >= 0:
        return Scan([], [], [], [], None, refused=("E-CHECK-BINARY", len(line_texts(data[:nul + 1])))
                    if path.endswith(".md") else None)
    code_lines: set[int] = set()
    fenced: set[int] = set()
    spans: dict[int, list[tuple[int, int]]] = {}
    written: list[WrittenLink] = []
    scope = None
    conflicts: list[tuple[int, int, int, bool]] = []
    deep = None
    if path.endswith(".md"):
        code_lines, spans, written, scope, fenced, conflicts, deep = reading if reading is not None else _parsed(data)
    lines = split_lines(data)
    directed = _directives(data, lines, fenced, spans)
    reasons = _reasons(directed)
    written = _read_links(written, reasons)
    if scope is not None:
        scope = _scoped(scope, directed)
    citations: list[Citation] = []
    lookalikes: list[Citation] = []
    exempt: list[Citation] = []
    foreign: list[ForeignCitation] = []
    heads: list[tuple[int, int, int, str]] = []
    destinations: dict[int, set[tuple[int, int]]] = {}
    for link in written:
        destinations.setdefault(link.destination_line, set()).add((link.destination_start, link.destination_end))
    unscoped = {number for first, last in scope["out"] for number in range(first, last + 1)} if scope else set()
    for source in lines:
        if source.number in code_lines:
            continue
        held = destinations.get(source.number, set())
        unread = reasons.get(source.number, [])
        tokens = foreign_line(source.text, [span for span in spans.get(source.number, []) if span not in held] + unread)
        foreign.extend(foreign_cited(path, source.number, start, end, scope, token)
                       for start, end, scope, token in tokens)
        excluded = spans.get(source.number, []) + unread
        if scope is not None and "::" in source.text and source.number >= scope["body"] \
                and source.number not in unscoped:
            outside = directing.Ranges(excluded)
            heads.extend((source.number, match.start(), match.end(), match.group(1))
                         for match in HEAD.finditer(source.text) if not outside.overlap(match.start(), match.end()))
        found = scan_line(source.text, pattern, excluded)
        citations.extend(cited(path, source.number, start, end, token) for start, end, token in found)
        if padded is not None:
            claimed = [(start, end) for start, end, _ in found]
            reported, silent = padded_tokens(source.text, padded, excluded + claimed, slugs)
            lookalikes.extend(Citation(path, source.number, start, end, token) for start, end, token in reported)
            exempt.extend(Citation(path, source.number, start, end, token) for start, end, token in silent)
    links = [Link(path, link.line, link.column, link.destination, link.end_line, link.end_column, link.destination_line,
                  link.destination_start, link.destination_end) for link in written]
    named = {target for _, _, target in directed if target is not None}
    texts = {(link.line, link.start): lines[link.line - 1].text[link.start:link.end if link.end_line == link.line
                                                                    else None]
             for link in links if link.line in named}
    return Scan(citations, lookalikes, exempt, links, scope, conflicts, foreign, heads, directed, texts,
                ("E-CHECK-DEPTH", deep) if deep is not None else None)


def scan_bytes(path: str, data: bytes, pattern: re.Pattern[str]) -> list[Citation]:
    """The tokens of one file as written, a line a directive names included: what a shape judges, a field that cites
    included, and what an adoption reads of a document (C6 judges the line as written, ADR-7.2)."""
    return scan(path, data, pattern, None, DEFAULT_POLICY).citations


ANY_ID = re.compile(r"(?<![A-Za-z0-9_-])(?<!::)[A-Z][A-Z0-9]{0,7}[- ]0*[1-9][0-9]*")
"""A token of any prefix the configuration takes, then `-` or one space, then a number (ADR-26.2.26): what a draft
counts before a prefix is declared, read as `token_pattern` reads a declared one, its leading zeros whatever they are;
the space is a spelling no key of this build reads (ADR-26.2.26.2)."""
ANY_ID_BYTES = re.compile(ANY_ID.pattern.encode("ascii"))
"""`ANY_ID` over a file's bytes: a token holds no line end and only ASCII, so a file it finds nothing in holds none."""
_READ_ANY = re.compile(r"([A-Z][A-Z0-9]*)([- ])0*([1-9][0-9]*)")
_TITLE_LINE = re.compile(r" {0,3}# ")


def evidence_of(path: str, data: bytes, reading: ParseReading | None, lines: list[SourceLine] | None = None
                ) -> tuple[list[declaring.Written], list[declaring.Written], list[declaring.Linked]]:
    """What a draft counts in one file of the Citation scope (ADR-26.2.26), read as `scan_read` reads it, outside
    code and the lines its directives leave unread: its dashed tokens of any prefix; its tokens written with a space,
    outside a link's text and outside a level-1 heading, where a record states its own id (`# ADR 29: Use queues`), a
    declaration and no Citation (ADR-7.2); and its links written on one line, each with its text, the repository path
    its destination resolves to and its fragment, an external destination left out. `reading` is a markdown file's
    one parse as a scan reads it (`read_parse`), which the draft also reads its root title from and its citation
    table scans from; None for any other file, read as text. `lines` are the file's lines (`split_lines`), the
    parse's own for a markdown file; any other file holding no token of `ANY_ID` holds no evidence, and is not split
    into lines."""
    if b"\0" in data[:BINARY_PROBE] or reading is None and ANY_ID_BYTES.search(data) is None:
        return [], [], []
    lines = lines if lines is not None else split_lines(data)
    code_lines: set[int] = set()
    fenced: set[int] = set()
    spans: dict[int, list[tuple[int, int]]] = {}
    written_links_: list[WrittenLink] = []
    if reading is not None:
        code_lines, spans, written_links_, _, fenced, _, _ = reading
    directed = _directives(data, lines, fenced, spans)
    reasons = _reasons(directed)
    unread = {target for _, _, target in directed if target is not None}
    linked: list[declaring.Linked] = []
    link_spans: dict[int, list[tuple[int, int]]] = {}
    for link in _read_links(written_links_, reasons):
        if link.destination_line != link.line or link.line in unread:
            continue
        text = lines[link.line - 1].text[link.column:link.destination_start].removeprefix("!").removeprefix("[")
        for close in ("](<", "]("):
            if text.endswith(close):
                text = text[:-len(close)]
                break
        else:
            continue
        link_spans.setdefault(link.line, []).append((link.column, link.destination_start))
        target = resolve_destination(path, link.destination)
        if target is not None:
            linked.append(declaring.Linked(path, link.line, text, target.path, target.fragment))
    dashed: list[declaring.Written] = []
    spaced: list[declaring.Written] = []
    in_links = {line: directing.Ranges(ranges) for line, ranges in link_spans.items()}
    for source in lines:
        if source.number in code_lines or source.number in unread:
            continue
        for start, end, _ in scan_line(source.text, ANY_ID, spans.get(source.number, []) + reasons.get(source.number,
                                                                                                      [])):
            written = source.text[start:end]
            match = _READ_ANY.match(written)
            number = number_of(match.group(3)) if match is not None else None
            if match is None or number is None:
                continue
            token = declaring.Written(path, source.number, match.group(1), number, written)
            if match.group(2) == "-":
                dashed.append(token)
            elif not _TITLE_LINE.match(source.text) and not (
                    source.number in in_links and in_links[source.number].overlap(start, start + 1)):
                spaced.append(token)
    return dashed, spaced, linked


def scan_read(path: str, data: bytes, pattern: re.Pattern[str]) -> list[Citation]:
    """The citations of one file the Citation scope reads (`scan_bytes` less the lines its directives name)."""
    found = scan(path, data, pattern, None, DEFAULT_POLICY)
    unread = found.unread()
    return [citation for citation in found.citations if citation.line not in unread]


def markdown_links(data: bytes) -> list[WrittenLink]:
    """The links of a markdown blob its scope reads (ADR-7.2): none whose first character stands on a line a directive
    names or in a directive's word or reason, so no rewriter changes one."""
    _, spans, written, _, fenced, _, _ = _parsed(data)
    directed = _directives(data, split_lines(data), fenced, spans)
    unread = {target for _, _, target in directed if target is not None}
    return [link for link in _read_links(written, _reasons(directed)) if link.line not in unread]


def markdown_scope(data: bytes) -> dict[str, Any]:
    """The scope record of a markdown blob (`_parsed`, its directives read), for a name scan that found none
    recorded."""
    _, spans, _, scope, fenced, _, _ = _parsed(data)
    return _scoped(scope, _directives(data, split_lines(data), fenced, spans))


def scope_key(oid: str) -> dict[str, Any]:
    """The key of a markdown blob's scope record (ADR-23.2.8): the object, nothing else, since its value is a function
    of the blob's bytes alone and the build that computes it names its directory (ADR-6.2)."""
    return {"object": oid}


# -- the citation table of a judged tree -----------------------------------------------------------------

@dataclass(frozen=True)
class NameCitation:
    """A name citation (ADR-23.2.1): its file, the 1-based line and 0-based character offset of its first code point,
    the declared name it matches, the span as written (a span crossing a line ending holds it, N6), whether a preview
    lists it first (it touches a hyphen compound, opens a sentence or stands in a heading), and the address of the
    entry the name is bound to, None for a name no ledger row binds (a declaration still drafted, or a name a
    declaration would bind)."""

    path: str
    line: int
    start: int
    name: str
    span: str
    first: bool
    address: str | None = None

    kind = "name"

    @property
    def column(self) -> int:
        return self.start + 1

    @property
    def pieces(self) -> list[tuple[int, int, int]]:
        """The span's code points line by line (ADR-23.2.1): `(line, start, end)` of each line it covers, 0-based
        character offsets, the spaces and tabs around a line ending it crosses (N6) left out. A span on one line is
        one piece; the next line's part of a crossing span begins at that line's first character."""
        parts = self.span.split("\n")
        if len(parts) == 1:
            return [(self.line, self.start, self.start + len(self.span))]
        out = []
        for offset, part in enumerate(parts):
            first = self.start if offset == 0 else 0
            kept = part.rstrip(" \t") if offset < len(parts) - 1 else part
            lead = 0 if offset == 0 else len(kept) - len(kept.lstrip(" \t"))
            out.append((self.line + offset, first + lead, first + len(kept)))
        return out

    @property
    def last(self) -> tuple[int, int]:
        """The line of the span's last code point and the 0-based character offset past it."""
        line, _, end = self.pieces[-1]
        return line, end

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"


@dataclass
class CitationTable:
    """Every citation of a judged tree's scope, sorted by path, line, column; the git line of each; each
    citing file's blob id (for a working-tree file that may differ from the index, the id git would give the bytes it
    would commit, `WorktreeTree.committed_blobs`, so a file the working tree holds as a commit does is one record);
    the paths the scope excluded; the zero-padded lookalikes, which are no citations; the links of
    its markdown files, sorted the same way, which a restriction keeps whole (`check`'s arm C5 selects its own);
    the declarations, each entry's own id where it declares it (UGD-8.2), the tokens the citations leave out;
    each markdown file's first body line, the line after its front matter, every line above it read whole;
    and the name citations (`names`, the table's second kind, ADR-23.2.1), sorted the same way, once a name set is
    matched (`naming.with_names`). `sources` keeps what the scan read for the name scan of the same request: each
    file's address record, the bytes it read and the scope records it wrote."""

    citations: list[Citation]
    git_line: dict[tuple[str, int], int]
    blobs: dict[str, str]
    excluded: list[str] = field(default_factory=list)
    padded: list[Citation] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    declarations: list[Citation] = field(default_factory=list)
    body: dict[str, int] = field(default_factory=dict)
    names: list[NameCitation] = field(default_factory=list)
    sources: "Sources | None" = None
    former: list[Citation] = field(default_factory=list)
    """The tokens written in a former prefix (ADR-1.2, ADR-7.2): each would be a citation were that prefix declared,
    and is refused with its one rewrite, so no other reader of the table sees it as a citation."""
    untracked: list[str] = field(default_factory=list)
    """The untracked candidates the working tree's scope holds (ADR-26.2.17), in path order, those `citations.exclude`
    matches included: each is a file a link lands on. Empty for every other tree."""
    conflicts: list[Conflict] = field(default_factory=list)
    """The unresolved git conflicts of its markdown files (ADR-26.2.18), sorted by path and line."""
    foreign: list[ForeignCitation] = field(default_factory=list)
    """Its foreign Citations (ADR-33.2.2), sorted by path, line and column, each of a scope other than this
    repository's own: one written in its own scope is a local Citation, among `citations`."""
    scopes: tuple[str, ...] = ()
    """The foreign scopes the configuration declares (`[scopes]`), in byte order: the name scan claims the foreign
    head after each (`naming.claimed_spans`)."""
    foreign_names: list[ForeignName] = field(default_factory=list)
    """Its foreign name Citations (ADR-33.2.11), in path, line and column order, once `scopes.with_foreign_names` read
    them: each one span, which the name scan claims whole (`naming.claimed_spans`)."""
    own: str | None = None
    """This repository's own scope (`project.scope`, ADR-33.2.2): a name written after it is a local name Citation,
    matched case folded as a foreign one is (AC-434)."""
    scope_keys: tuple[str, ...] = ()
    """The coordinate of each declared scope whose names `foreign_names` read, `<scope> <tip> <ledger digest>`: a name
    record's key holds them, since a fetch moves where a foreign name ends."""
    directives: list[Directive] = field(default_factory=list)
    """Its directives (ADR-7.2), in path, line and column order, each with what it takes out: no citation, lookalike,
    token in a former prefix, foreign Citation, link or name of the line it names is among the table's."""
    unread_foreign_names: list[ForeignName] = field(default_factory=list)
    """The foreign names its directives take out (ADR-8.2), read as if their lines were read: the name scan of those
    lines claims each whole, as it claims `foreign_names`, so a local name inside one is never counted a second time."""
    refused: list[Refused] = field(default_factory=list)
    """Its markdown files that `check` refuses as a whole, in path order."""

    def untracked_judged(self) -> list[str]:
        """The untracked candidates whose citations the table reads (ADR-26.2.17): `untracked` less the files the
        scope excludes, a record included; what `check`'s verdict counts."""
        return [path for path in self.untracked if path in self.blobs]

    def read_whole(self, found: Citation) -> bool:
        """Whether `found` is in text read whole, where a code span exempts nothing: a file other than
        markdown, or a markdown file's front matter."""
        return found.line < self.body.get(found.path, found.line + 1)

    def lines_by_path(self, keep: Callable[[Citation], bool]) -> dict[str, list[int]]:
        out: dict[str, set[int]] = {}
        for citation in self.citations:
            if keep(citation):
                out.setdefault(citation.path, set()).add(self.git_line[(citation.path, citation.line)])
        return {path: sorted(lines) for path, lines in out.items()}

    def citers(self) -> dict[str, list[Citation | NameCitation]]:
        """The reverse map: each cited address and its citations, the address citations in table order, then the name
        citations in table order."""
        out: dict[str, list[Citation | NameCitation]] = {}
        for citation in self.citations:
            out.setdefault(citation.address, []).append(citation)
        for named in self.names:
            if named.address is not None:
                out.setdefault(named.address, []).append(named)
        return out

    def restricted(self, keep: Callable[[Citation | NameCitation], bool]) -> "CitationTable":
        return CitationTable([citation for citation in self.citations if keep(citation)], self.git_line, self.blobs,
                             self.excluded, [lookalike for lookalike in self.padded if keep(lookalike)], self.links,
                             [declaration for declaration in self.declarations if keep(declaration)], self.body,
                             [named for named in self.names if keep(named)], self.sources,
                             [citation for citation in self.former if keep(citation)], self.untracked,
                             [conflict for conflict in self.conflicts if keep(conflict)],
                             [citation for citation in self.foreign if keep(citation)], self.scopes,
                             [named for named in self.foreign_names if keep(named)], self.own, self.scope_keys,
                             [directive for directive in self.directives if keep(directive)],
                             [named for named in self.unread_foreign_names if keep(named)],
                             [refused for refused in self.refused if keep(refused)])


@dataclass
class Sources:
    """What a citation table's scan read, kept for the name scan of the same request (ADR-23.2.8: no request parses
    a blob twice): each scanned path's address record, the bytes read (a working-tree file's, and every blob a miss
    read), and the scope record of each markdown blob the scan parsed, by object."""

    records: dict[str, dict[str, Any]]
    data: dict[str, bytes]
    scopes: dict[str, dict[str, Any]]


def git_lines(data: bytes) -> list[int]:
    """Each line's git line (git counts LF only, the reader also a bare CR), by 0-based line index."""
    out = []
    count = 1
    position = 0
    for source in split_lines(data):
        count += data.count(b"\n", position, source.start)
        position = source.start
        out.append(count)
    return out


def _scan_record(path: str, data: bytes, pattern: re.Pattern[str], padded: re.Pattern[str],
                 slugs: str, reading: ParseReading | None = None) -> tuple[dict[str, list[list]], dict[str, Any] | None]:
    """One file's address record (`citations`), its citations, its lookalikes reported (`padded`) and exempt
    (`exempt`, the claimed spans the name scan reads, N1), its links, a markdown file's unresolved conflicts
    (`conflicts`, none for any other file) and first body line, the code and line of its refusal as a whole
    (`refused`, `Refused`; none for nearly every file), its directives (`directives`, `[line, start, form,
    reason, target]` each) and the text of each link on a line they name (`link_texts`); and the scope record of a
    markdown file, from the same parse. Every token is recorded, a line a directive names included: the table takes
    those lines out once the declarations are read (`citation_table`)."""
    lines = git_lines(data)
    found = scan(path, data, pattern, padded, slugs, reading)
    record = {name: [[item.line, lines[item.line - 1], item.start, item.end, item.written] for item in listed]
              for name, listed in (("citations", found.citations), ("padded", found.lookalikes),
                                   ("exempt", found.exempt))}
    record["links"] = [[link.line, link.start, link.destination, link.end_line, link.end, link.destination_line,
                        link.destination_start, link.destination_end] for link in found.links]
    record["conflicts"] = [list(conflict) for conflict in found.conflicts]
    record["foreign"] = [[item.line, lines[item.line - 1], item.start, item.end, item.scope,
                          padded_as(item.address, item.zeros)] for item in found.foreign]
    record["heads"] = [list(head) for head in found.heads]
    record["directives"] = [[line, written.start, written.form, written.reason, target]
                            for line, written, target in found.directives]
    record["link_texts"] = [[line, start, text] for (line, start), text in sorted(found.link_texts.items())]
    if found.refused is not None:
        record["refused"] = list(found.refused)
    if path.endswith(".md"):
        record["body"] = front_matter_end(split_lines(data)) + 1
    return record, found.scope


def _scan_key(state: "DesiredState", path: str, oid: str, former: Collection[str]) -> dict[str, Any]:
    out = {"prefixes": sorted(state.prefixes()), "object": oid, "markdown": path.endswith(".md"), "slugs": state.slugs,
           "relaxed": state.relaxed(), "own": state.scope}
    return {**out, "former": sorted(former)} if former else out


def tokens_of(index, state: "DesiredState", path: str, oid: str, data: Callable[[], bytes]
              ) -> tuple[list[Citation], dict[int, int]]:
    """Every token of one file, `data` its bytes and `oid` their object, in any version of it: a former prefix's, a
    declaration's and one of an Entry the tree lacks included, a line a directive names left out; and the git line of
    each of their lines. Read from the scan's record (`citations`), else scanned and recorded."""
    former = list(state.former_prefixes())
    key = _scan_key(state, path, oid, former)
    record = index.get("citations", key)
    if record is None:
        relaxed = state.relaxed()
        record, _ = _scan_record(path, data(), token_pattern([*state.prefixes(), *former], relaxed, state.scope),
                                 padded_pattern([prefix for prefix in state.prefixes() if prefix not in relaxed],
                                                state.scope), state.slugs)
        index.put("citations", key, record)
    unread = {directive[4] for directive in record["directives"]}
    held = [found for found in record["citations"] if found[0] not in unread]
    return ([cited(path, line, start, end, token) for line, _, start, end, token in held],
            {line: number for line, number, _, _, _ in held})


def listing(git: Git, tree) -> dict[str, str]:
    """The regular files of `tree`'s commit (a commit's tree), of the index or of a `BlobTree`, with their blob ids,
    `.tessera/` left out; the working tree's index as the tree read it once, the listing its stamp names (ADR-26.2.8)."""
    if tree.kind == "commit":
        out = git.check("ls-tree", "-r", "-z", "--full-tree", tree.commit).stdout
        files = {}
        for record in out.split(b"\0"):
            if record:
                meta, _, path = record.partition(b"\t")
                mode, kind_name, oid = meta.decode("ascii").split()
                if kind_name == "blob" and mode in _REGULAR:
                    files[path.decode("utf-8", "surrogateescape")] = oid
    elif tree.kind == "worktree":
        files = {path: oid for path, (mode, oid) in tree.index_entries().items() if mode in _REGULAR}
    elif tree.kind == "blobs":
        files = tree.held
    else:
        out = git.check("ls-files", "-s", "-z").stdout
        files = {}
        for record in out.split(b"\0"):
            if record:
                meta, _, path = record.partition(b"\t")
                mode, oid, stage = meta.decode("ascii").split()
                if stage == "0" and mode in _REGULAR:
                    files[path.decode("utf-8", "surrogateescape")] = oid
    return {path: oid for path, oid in files.items() if not path.startswith(TESSERA_DIR)}


def untracked_citations(git: Git, prefixes: list[str], relaxed: Collection[str], exclude: Callable[[str], bool],
                        scoped: Collection[str], own: str | None = None) -> list[Citation]:
    """The citations of the working tree's untracked, not ignored text files (`ls-files -o --exclude-standard`)
    outside the scope, `.tessera/`, `exclude` and `scoped` (the untracked candidates a citation table already read),
    each file read as the scope reads a tracked one: markdown code and a link's destination hold none, a
    binary file (a NUL in its first 8 000 bytes) is skipped. A rewrite that must reach every file not yet added
    (`sync`'s) reads these beside the table."""
    pattern = token_pattern(prefixes, relaxed, own)
    root = Path(git.worktree)
    out: list[Citation] = []
    for raw in git.check("ls-files", "-z", "-o", "--exclude-standard").stdout.split(b"\0"):
        path = raw.decode("utf-8", "surrogateescape")
        full = root / path
        if (not raw or path.startswith(TESSERA_DIR) or exclude(path) or path in scoped
                or not clonefiles.regular(full)):
            continue
        data = clonefiles.content(full)
        if b"\0" not in data[:BINARY_PROBE]:
            with leftout.refusing(path, data):
                out.extend(scan_read(path, data, pattern))
    return out


def _worktree_overrides(tree, paths: set[str], shown: bool = False) -> dict[str, bytes | None]:
    """For the working tree: the bytes of each of `paths` that may differ from the index (a `diff-files` record or an
    editor buffer), None for one no longer a regular file there. The bytes git would commit (ADR-6.2), or with
    `shown` the disk's and the buffers' own, for a read that only shows text."""
    changed = tree.differing(paths)
    if shown:
        return {path: tree.shown(path) for path in changed}
    return tree.read_many(changed)


def tree_contents(git: Git, tree) -> dict[str, bytes]:
    """The bytes of every regular file of the judged tree's listing (the citation scope and the files it
    excludes, `.tessera/` left out), working-tree edits and editor buffers included as the disk shows them: `brief`
    only shows these lines."""
    every = listing(git, tree)
    out: dict[str, bytes] = {}
    if tree.kind == "worktree":
        for path, data in _worktree_overrides(tree, set(every), shown=True).items():
            del every[path]
            if data is not None:
                out[path] = data
    found = git.read_objects(sorted(set(every.values()))) if every else {}
    for path, oid in every.items():
        if found.get(oid):
            out[path] = found[oid][1]
    return out


Declared = dict[tuple[str, str, int], tuple[int, list[list]]]
"""What an entry declares, by (path, entry id, the first byte of its row, 0 for a document): its root title heading's
line (0 without one), and each node label's declaration, `[address, line, first column, end column]`, one per source
line the span its label rule reads covers (ADR-4.2, ADR-7.2)."""


def _declared_of(index, registry, path: str, data: bytes, entry_id: str, row) -> tuple[int, list[list]] | None:
    """What the entry `entry_id` declares in `data`, its document's bytes or, given its heading `row`, the file's: the
    root title heading's line, and its node labels' spans under a declared form, located in the file. Under the default
    form the line is read from the entry's address table, which the index keeps. None where the file was not read."""
    if registry.form is None:
        read = index.entry_addresses(registry, path, data, entry_id, None)
        return None if read is UNREAD_NODES else (read["root"][7], [])
    piece = data if row is None else data[row.start:row.end]
    shift = 0 if row is None else row.line - 1
    with leftout.reading(path, piece):
        table = node_table(piece, entry_id, registry.form, registry.slugs, row=row is not None)
        labels = [[node.address, line + shift, start, end] for node in table.nodes for line, start, end in node.declared]
        return (table.root.text_line + shift if table.root.text_line else 0), labels
    return None


def _declaring_lines(git: Git, tree, index, documents: list[tuple[Any, str, str, Any]], objects: dict[str, str],
                     contents: dict[str, bytes]) -> Declared:
    """What each entry document, or heading row under a declared form, declares (`Declared`), by (path, entry id, its
    row's first byte). A file of the tree's listing is answered by its `declarations` record, keyed by its object (its
    blob id, the one git would give the working-tree bytes `contents` holds), so an unchanged file is never read again; a
    miss reads the object's own bytes, every blob in one batch. A file outside the listing (an untracked candidate
    while `check --propose` judges the tree, which holds none of them) is read from the tree and keyed by nothing."""

    def key(registry, path: str, entry_id: str, row) -> dict[str, Any]:
        out = {"object": objects[path], "entry": entry_id, "form": form_key(registry.form, registry.slugs)}
        return out if row is None else {**out, "row": [row.start, row.end, row.line]}

    def slot(path: str, entry_id: str, row) -> tuple[str, str, int]:
        return path, entry_id, row.start if row is not None else 0

    def record(registry, path: str, entry_id: str, row, data: bytes) -> None:
        found = _declared_of(index, registry, path, data, entry_id, row)
        if found is not None:
            index.put("declarations", key(registry, path, entry_id, row), {"line": found[0], "labels": found[1]})
            out[slot(path, entry_id, row)] = found

    out: Declared = {}
    blob_misses: list[tuple[Any, str, str, Any]] = []
    unlisted: list[tuple[Any, str, str, Any]] = []
    for registry, path, entry_id, row in documents:
        if path not in objects:
            unlisted.append((registry, path, entry_id, row))
            continue
        cached = index.get("declarations", key(registry, path, entry_id, row))
        if cached is not None:
            out[slot(path, entry_id, row)] = (cached["line"], cached["labels"])
        elif path in contents:
            record(registry, path, entry_id, row, contents[path])
        else:
            blob_misses.append((registry, path, entry_id, row))
    found = git.read_objects(sorted({objects[path] for _, path, _, _ in blob_misses})) if blob_misses else {}
    for registry, path, entry_id, row in blob_misses:
        data = found[objects[path]]
        if data is not None:
            record(registry, path, entry_id, row, data[1])
    read = tree.read_many(sorted({path for _, path, _, _ in unlisted})) if unlisted else {}
    for registry, path, entry_id, row in unlisted:
        data = read.get(path)
        found = _declared_of(index, registry, path, data, entry_id, row) if data is not None else None
        if found is not None:
            out[slot(path, entry_id, row)] = found
    return out


@dataclass
class Declarations:
    """Where the entries of the judged tree declare (UGD-8.2, ADR-7.2): `own`, (path, line) -> (the entry's id, the
    first column its token may start at), and `labels`, (path, line) -> each node label's span on that line as (first
    column, end column, the node's address, its entry's id)."""

    own: dict[tuple[str, int], tuple[str, int]] = field(default_factory=dict)
    labels: dict[tuple[str, int], list[tuple[int, int, str, str]]] = field(default_factory=dict)


def declarations(git: Git, judgements: dict, tree, index, objects: dict[str, str],
                 contents: dict[str, bytes], within: Collection[str] | None = None) -> Declarations:
    """Where each entry of the judged tree declares its own id (UGD-8.2) and its nodes' labels (ADR-7.2). Its own id:
    an entry document's root title heading line; a heading row's heading line; an id-keyed table row's key cell.
    Bound and followed entries declare, a retired entry whose recorded file or row the judged tree still holds, and an
    unregistered candidate whose own id position holds an id of its registry (a file its template numbers, a heading or
    id-keyed row stating its id): any other file declares nothing. Its labels: under a declared form, the span each
    labelled node's rule reads, in an entry document or a heading row. `objects` is the tree's listing, each path's
    object, and `contents` the working-tree bytes it names by digest (`_declaring_lines`). `within`, the files alone to
    read, every one by default."""
    out = Declarations()
    documents: list[tuple[Any, str, str, Any]] = []

    def row_declares(registry, row, entry_id: str) -> None:
        if row.kind != ROW_TABLE:
            out.own[(registry.path, row.line)] = (entry_id, 0)
            if registry.form is not None:
                documents.append((registry, registry.path, entry_id, row))
        elif registry.rows.key == ID_KEY:
            out.own[(registry.path, row.key_line)] = (entry_id, row.key_column - 1)

    for judgement in judgements.values():
        registry = judgement.registry
        if within is not None and registry.is_file and registry.path not in within:
            continue
        for number in sorted(judgement.entries):
            entry = judgement.entries[number]
            if not entry.declares or within is not None and entry.path not in within:
                continue
            if not registry.is_file:
                documents.append((registry, entry.path, entry.entry_id, None))
                continue
            row = judgement.rows.find(entry.key)
            if row is not None:
                row_declares(registry, row, entry.entry_id)
        for member in judgement.unregistered:
            if within is not None and not registry.is_file and member not in within:
                continue
            if registry.is_file:
                row = judgement.rows.find(registry.locator(member)[len(LOCATOR_MARK):])
                if row is not None and row.number is not None and row.key == registry.entry_id(row.number):
                    row_declares(registry, row, row.key)
                continue
            number = registry.read(registry.locator(member)).number
            if number is not None:
                documents.append((registry, member, registry.entry_id(number), None))
    declared = _declaring_lines(git, tree, index, documents, objects, contents)
    for registry, path, entry_id, row in documents:
        line, labels = declared.get((path, entry_id, row.start if row is not None else 0), (0, []))
        if line and row is None:
            out.own[(path, line)] = (entry_id, 0)
        for address, label_line, start, end in labels:
            out.labels.setdefault((path, label_line), []).append((start, end, address, entry_id))
    return out


_LEADING_ZEROS = re.compile(r"\A([A-Z][A-Z0-9]{0,7})-0+(?=[1-9])")


def _unpadded(token: str) -> str:
    """A token with the leading zeros of its number dropped: what a zero-padded lookalike reads."""
    return _LEADING_ZEROS.sub(r"\1-", token, count=1)


@dataclass(frozen=True)
class Width:
    """A zero-padded lookalike padded to another width than its Registry's own (ADR-7.2, RUL-162.3, RUL-163.1): the
    key of the Registry its prefix names, the width W that Registry's file-name template pads to (0 when it pads none,
    a File registry's and the Global registry's included), and the count of digits the token's number is written
    with."""

    key: str
    width: int
    digits: int


def other_width(state: "DesiredState", lookalike: Citation) -> Width | None:
    """The `Width` of a zero-padded lookalike (`padded_pattern`) whose digits are not as many as its Registry's
    template pads to, `E-CITE-WIDTH`; None when they are, an `E-CITE-PADDED`. An unpadded template pads to none, so
    every padded token of its prefix is of another width: Tessera has no width to read it against."""
    prefix, _, digits = lookalike.address.split(".", 1)[0].rpartition("-")
    registry = next((registry for registry in state.registries.values() if registry.prefix == prefix), None)
    if registry is not None:
        key, width = registry.key, registry.template.template.number_field.width
    elif state.names is not None and state.names.prefix == prefix:
        key, width = state.names.key, 0
    else:
        raise ValueError(f"{lookalike.address} is no lookalike of a declared prefix")
    return None if len(digits) == width else Width(key, width, len(digits))


def without_declarations(citations: list[Citation], lookalikes: list[Citation], declared: Declarations
                         ) -> tuple[list[Citation], list[Citation], list[Citation]]:
    """The citations and the zero-padded lookalikes less each declaration, and the declarations, each by the address
    it declares. On a line declaring an entry's own id, the first token at or after the declaration's first column
    that reads the entry's own id, padded or not (UGD-8.2, ADR-7.2); every other token stays. Inside the span a node
    label's rule reads, every token that reads the node's address or its entry's id (ADR-4.2, ADR-7.2)."""
    removed: dict[tuple[str, int, int], Citation] = {}
    first: dict[tuple[str, int], Citation] = {}
    for token in [*citations, *lookalikes]:
        slot = (token.path, token.line)
        read = _unpadded(token.address)
        own = declared.own.get(slot)
        if own is not None and read == own[0] and token.start >= own[1] and (
                slot not in first or token.start < first[slot].start):
            first[slot] = replace(token, address=read)
        for start, end, address, entry_id in declared.labels.get(slot, ()):
            if start <= token.start and token.end <= end and read in (address, entry_id):
                removed[(token.path, token.line, token.start)] = replace(token, address=read)
    removed.update(((token.path, token.line, token.start), token) for token in first.values())
    kept = [token for token in citations if (token.path, token.line, token.start) not in removed]
    padded = [token for token in lookalikes if (token.path, token.line, token.start) not in removed]
    return kept, padded, sorted(removed.values(), key=lambda token: (token.path, token.line, token.start))


@leftout.of_tree(1)
def citation_table(git: Git, tree, state: "DesiredState", index, judgements: dict,
                   former: Collection[str] = (), parsed: Mapping[str, Parsed] | None = None,
                   between: Callable[[], None] | None = None, within: Collection[str] | None = None) -> CitationTable:
    """The citation table of `tree`, as `state`, the judging configuration, scopes it: its tracked files
    outside `citations.exclude`, and in the working tree its unmerged paths and the untracked candidates of `state`'s
    Registries (ADR-26.2.17), each scanned from the bytes the tree read once and its stamp digested, never the disk
    again; each file's scan cached per content in the derived index (`citations`), assembled against the tree's
    entries (`judgements`, registry key -> `entries.Judgement`): an entry's declaration of its own id is not a
    citation (UGD-8.2). The project's slug policy is what the padded lookalikes' title exemption reads. A token in one
    of the `former` prefixes (ADR-1.2) is scanned as a citation is, in the citation scope, and kept apart
    (`CitationTable.former`), an entry's own id written in one included; a zero-padded lookalike of one is not read. A
    foreign token (ADR-33.2.2) is one span: written in this repository's own scope (`project.scope`), its Address is a
    local Citation; in any other, a `ForeignCitation` (`CitationTable.foreign`). `parsed`, by path, holds the parses a
    draft read the tree's evidence from (`Parsed`): a file whose bytes are those it parsed is scanned from it, never
    parsed again. `between`, when given, runs before each file scanned: the Prompt hint's background build pauses there
    while a hint is answered (ADR-22.2.4), and holds no key while it does, since that hint may wait for the key.
    `within` names the files alone to read, every one by default."""
    prefixes, exclude, slugs, relaxed = state.prefixes(), state.citation_excluded, state.slugs, state.relaxed()
    pattern = token_pattern([*prefixes, *former], relaxed, state.scope)
    padded = padded_pattern([prefix for prefix in prefixes if prefix not in relaxed], state.scope)
    every = listing(git, tree)
    if tree.proposed is not None and not tree.proposed.startswith(TESSERA_DIR):
        every.setdefault(tree.proposed, "")
    untracked: list[str] = []
    unindexed: list[str] = []
    if tree.kind == "worktree" and tree.proposed is None:
        untracked = tree.untracked_candidates(state.registries.values())
        unindexed = [*tree.unmerged(), *untracked]
        every.update((path, "") for path in unindexed)
    if within is not None:
        every = {path: oid for path, oid in every.items() if path in within}
        unindexed = [path for path in unindexed if path in within]
    excluded = sorted((path for path in every if exclude(path)), key=lambda name: name.encode("utf-8", "surrogateescape"))
    objects = dict(every)
    contents: dict[str, bytes] = {}
    if tree.kind == "worktree":
        fresh = _worktree_overrides(tree, set(objects))
        fresh.update(tree.read_many(unindexed))
        committed = tree.committed_blobs(sorted(path for path, data in fresh.items() if data is not None))
        for path, data in fresh.items():
            if data is None:
                del objects[path]
            else:
                contents[path] = data
                objects[path] = committed[path]
    blobs = {path: oid for path, oid in objects.items() if not exclude(path)}

    def key(path: str) -> dict[str, Any]:
        return _scan_key(state, path, blobs[path], former)

    records: dict[str, dict[str, list[list]]] = {}
    read: dict[str, bytes] = dict(contents)
    scopes: dict[str, dict[str, Any]] = {}

    def reading(path: str, data: bytes) -> ParseReading | None:
        held = parsed.get(path) if parsed else None
        return held.reading if held is not None and held.digest == hashlib.sha256(data).hexdigest() else None

    def written(path: str, result: scanpool.Result | leftout.Failure) -> None:
        if isinstance(result, leftout.Failure):
            return  # note: no record says that a file was not read, so the next read reads it again
        record, scope = result
        index.put("citations", key(path), record)
        if scope is not None:
            index.put("scope", scope_key(blobs[path]), scope)

    missing = []
    unscanned: dict[str, bytes] = {}
    for path in blobs:
        cached = index.get("citations", key(path))
        if cached is not None:
            records[path] = cached
        elif path in contents:
            unscanned[path] = contents[path]
        else:
            missing.append(path)
    if missing:
        found = git.read_objects([blobs[path] for path in missing])
        for path in missing:
            _, read[path] = found[blobs[path]]
            unscanned[path] = read[path]
    # One scan per key: files of the same bytes and kind share their record, and a key another read is scanning is
    # waited for, then read from the index (ADR-3.2).
    sharing: dict[str, list[str]] = {}
    for path in unscanned:
        sharing.setdefault(canonical_json(key(path)).decode(), []).append(path)

    def recorded(names: Iterable[str]) -> None:
        for name in names:
            cached = index.get("citations", key(sharing[name][0]))
            if cached is not None:
                records.update((path, cached) for path in sharing.pop(name))

    left: dict[str, tuple[leftout.Failure, bytes]] = {}
    while sharing:
        names = list(sharing)
        if between is not None:
            names = names[:max(scanpool.POOL.workers, 1)]
            for _ in names:
                between()
            recorded(names)
            names = [name for name in names if name in sharing]
        keys = [key(sharing[name][0]) for name in names]
        positions, others = IN_FLIGHT.claim("citations", keys, lambda taken: index.get("citations", taken) is not None)
        own = [names[at] for at in positions]
        try:
            results = _scanned_here([(sharing[claimed][0], unscanned[sharing[claimed][0]]) for claimed in own],
                                    reading, written, (pattern, padded, slugs))
        finally:
            IN_FLIGHT.release("citations", [keys[at] for at in positions])
        for claimed in own:
            paths = sharing.pop(claimed)
            result = results[paths[0]]
            if isinstance(result, leftout.Failure):
                left.update((path, (result, unscanned[path])) for path in paths)
                continue
            record, scope = result
            for path in paths:
                records[path] = record
                if scope is not None:
                    scopes[blobs[path]] = scope
        for running in others:
            running.wait()
        recorded([name for name in names if name in sharing])
    leftout.met(left)
    citations: list[Citation] = []
    lookalikes: list[Citation] = []
    links: list[Link] = []
    found: list[Conflict] = []
    foreign: list[ForeignCitation] = []
    owned: list[Citation] = []
    body = {path: record["body"] for path, record in records.items() if "body" in record}
    git_line: dict[tuple[str, int], int] = {}
    for path in sorted(records, key=lambda name: name.encode("utf-8", "surrogateescape")):
        with leftout.reading(path):
            for line, number, start, end, token in records[path]["citations"]:
                citations.append(cited(path, line, start, end, token))
                git_line[(path, line)] = number
            for line, number, start, end, token in records[path]["padded"]:
                lookalikes.append(Citation(path, line, start, end, token))
                git_line[(path, line)] = number
            for line, number, start, end, scope, token in records[path]["foreign"]:
                git_line[(path, line)] = number
                if scope != state.scope:
                    foreign.append(foreign_cited(path, line, start, end, scope, token))
                elif pattern.fullmatch(token.split(".", 1)[0]):
                    owned.append(cited(path, line, start + len(scope) + 2, end, token))
            links.extend(Link(path, *fields) for fields in records[path]["links"])
            found.extend(Conflict(path, *lines) for lines in records[path]["conflicts"])
    for path in leftout.files().keys() & blobs.keys():
        del blobs[path]
        if records.pop(path, None) is not None:
            for listed in (citations, lookalikes, foreign, owned, links, found):
                listed[:] = [item for item in listed if item.path != path]
    if owned:  # the scan of local tokens reads all of them but those of link destinations
        read_once = set(citations)
        citations += [citation for citation in owned if citation not in read_once]
    citations.sort(key=lambda citation: (citation.path.encode("utf-8", "surrogateescape"), citation.line,
                                         citation.start))
    written: list[Citation] = []
    if former:
        stale = set(former)
        written = [citation for citation in citations if _prefix_of(citation.address) in stale]
        citations = [citation for citation in citations if _prefix_of(citation.address) not in stale]
    kept, lookalikes, declared = without_declarations(citations, lookalikes,
                                                      declarations(git, judgements, tree, index, objects, contents, within))
    read_out = _ReadOut(records)
    return CitationTable(read_out.citations(kept), git_line, blobs, excluded, read_out.citations(lookalikes),
                         read_out.links(links), declared, body, sources=Sources(records, read, scopes),
                         former=read_out.citations(written), untracked=[path for path in untracked if path in objects],
                         conflicts=found, foreign=read_out.citations(foreign), scopes=tuple(sorted(state.scopes)),
                         own=state.scope, directives=read_out.directives(),
                         refused=[Refused(path, *records[path]["refused"]) for path in sorted(
                             (path for path, record in records.items() if "refused" in record),
                             key=lambda name: name.encode("utf-8", "surrogateescape"))])


def _scanned_here(jobs: list[scanpool.Job], reading: Callable[[str, bytes], ParseReading | None],
                  written: Callable[[str, scanpool.Result | leftout.Failure], None],
                  inputs: tuple[re.Pattern[str], re.Pattern[str], str]) -> dict[str, scanpool.Result | leftout.Failure]:
    """Each job's scan, by path, or why the file was not read, each written as it is had (`written`): a file whose parsed reading the request holds,
    an editor's buffer, on this thread, every other one on the scan pool (ADR-3.2). A worker lost during the scan is
    `E-ENGINE-INTERNAL`, naming the files whose records were written; those stand, and the next read scans the rest."""
    pattern, padded, slugs = inputs
    results: dict[str, scanpool.Result | leftout.Failure] = {}
    pooled: list[scanpool.Job] = []
    for path, data in jobs:
        held = reading(path, data)
        if held is None:
            pooled.append((path, data))
            continue
        results[path] = scanpool.attempted(_scan_record, path, data, pattern, padded, slugs, held)
        written(path, results[path])
    try:
        for path, result in scanpool.POOL.scan((pattern.pattern, pattern.flags, padded.pattern, padded.flags, slugs),
                                               pooled):
            written(path, result)
            results[path] = result
    except scanpool.Lost as lost:
        raise fail("E-ENGINE-INTERNAL", "citation scan", "a worker of the scan pool exited during the scan",
                   f"each of the {len(pooled)} files to scan scanned",
                   f"{len(lost.scanned)} of {len(pooled)} files scanned, their records written: "
                   + (", ".join(sorted(lost.scanned)) if lost.scanned else "none"),
                   "send the request again: it scans the files not scanned") from None
    return results


class _ReadOut:
    """What the directives of a table's files take out (ADR-7.2): every citation, zero-padded lookalike, token in a
    former prefix, foreign Citation and link whose first character stands on a line a directive names, each kept apart
    by its line for the directives that name it (`directives`). A declaration stays: it is read before (`citation_table`)."""

    def __init__(self, records: dict[str, dict[str, Any]]):
        self.records = records
        self.unread = {(path, target) for path, record in records.items()
                       for _, _, _, _, target in record["directives"] if target is not None}
        self.taken: dict[tuple[str, int], list[Unread]] = {}

    def citations(self, listed: list[Any]) -> list[Any]:
        kept = []
        for item in listed:
            if (item.path, item.line) in self.unread:
                self.taken.setdefault((item.path, item.line), []).append(
                    Unread(CITATION, item.line, item.start, item.written))
            else:
                kept.append(item)
        return kept

    def links(self, listed: list[Link]) -> list[Link]:
        kept = []
        texts = {(path, line, start): text for path, record in self.records.items()
                 for line, start, text in record["link_texts"]}
        for link in listed:
            if (link.path, link.line) in self.unread:
                self.taken.setdefault((link.path, link.line), []).append(
                    Unread(LINK, link.line, link.start, texts[(link.path, link.line, link.start)]))
            else:
                kept.append(link)
        return kept

    def directives(self) -> list[Directive]:
        out = []
        for path in sorted(self.records, key=lambda name: name.encode("utf-8", "surrogateescape")):
            first: dict[int, tuple[int, int]] = {}
            for line, start, form, reason, target in self.records[path]["directives"]:
                same_as = first.setdefault(target, (line, start)) if target is not None else (line, start)
                out.append(Directive(path, line, start, form, reason, target,
                                     same_as=same_as if same_as != (line, start) else None))
        return directing.taking(out, self.taken)


def _prefix_of(address: str) -> str | None:
    """The prefix of a scanned token, a final id's or a Provisional id's: one in a former prefix is a token of that
    prefix, refused with its rewrite (ADR-1.2, ADR-2.2)."""
    parsed = parse_address(address)
    return parsed.prefix if parsed is not None else provisional_prefix(address.split(".", 1)[0])


def _undecoded(error: UnicodeError) -> tuple[str, int]:
    """The bytes `split_lines` reads as one U+FFFD, for `byte_offset`: a low surrogate for the first and a high one for
    each other, none of which UTF-8 decodes to."""
    first, *others = error.object[error.start:error.end]
    return chr(0xDC00 + first) + "".join(chr(0xD800 + byte) for byte in others), error.end


codecs.register_error("tessera-undecoded", _undecoded)


def byte_offsets(raw: bytes) -> Sequence[int]:
    """The bytes of the line `raw` before each of its characters, and before its end, counted as `split_lines` decodes
    it: a sequence that is not UTF-8 is one character, and as many bytes as it holds."""
    if raw.isascii():
        return range(len(raw) + 1)
    out = [0]
    for item in raw.decode("utf-8", "tessera-undecoded"):
        if "\ud800" <= item <= "\udbff":
            out[-1] += 1
        else:
            out.append(out[-1] + (1 if "\udc00" <= item <= "\udfff" else len(item.encode("utf-8"))))
    return out


def byte_offset(raw: bytes, character: int) -> int:
    """The bytes of the line `raw` before its character `character` (`byte_offsets`)."""
    offsets = byte_offsets(raw)
    return offsets[min(character, len(offsets) - 1)]


def rewrite(data: bytes, edits: list[tuple[int, int, int, str]]) -> bytes:
    """`data` with each (line, start, end, replacement) applied; character offsets within the decoded line.
    Line terminators and every other byte are kept."""
    return rewrite_spans(data, [(line, start, line, end, replacement) for line, start, end, replacement in edits])


def rewrite_spans(data: bytes, edits: list[tuple[int, int, int, int, str]]) -> bytes:
    """`data` with each (line, start, end line, end, replacement) applied: the text from character `start` of `line`
    to character `end` of `end line` (1-based lines, offsets within each decoded line), the line terminators between
    them included, is replaced, so a span that crossed a line ending is written on one line (ADR-23.2.4). Every other
    byte is kept, those that are not UTF-8 included, in the span too where the replacement begins or ends with them."""
    lines = {source.number: source for source in split_lines(data)}
    offsets: dict[int, Sequence[int]] = {}

    def offset(line: int, character: int) -> int:
        source = lines[line]
        if line not in offsets:
            offsets[line] = byte_offsets(data[source.start:source.end])
        return source.start + offsets[line][min(character, len(offsets[line]) - 1)]

    def narrowed(line: int, start: int, end_line: int, end: int, replacement: str) -> tuple[int, int, str]:
        if REPLACEMENT in replacement and line == end_line:
            old = lines[line].text[start:end]
            kept = len(commonprefix([old, replacement]))
            start, old, replacement = start + kept, old[kept:], replacement[kept:]
            kept = len(commonprefix([old[::-1], replacement[::-1]]))
            end, replacement = end - kept, replacement[:len(replacement) - kept]
        return offset(line, start), offset(end_line, end), replacement

    spans = sorted(narrowed(*edit) for edit in edits)
    out = bytearray()
    position = 0
    for low, high, replacement in spans:
        out += data[position:low] + replacement.encode("utf-8")
        position = high
    out += data[position:]
    return bytes(out)
