"""A CommonMark 0.31.2 reader for what Tessera addresses: the block structure (with each block's
source lines), the plain text of a heading's inline content, and where markdown code sits.

The block algorithm follows the specification's appendix (the reference implementation's
`incorporateLine`): containers are matched line by line, new blocks are opened, the rest of the line is
added to the tip or continues a paragraph lazily. Link reference definitions are taken out of
paragraphs, because they change both block structure (a paragraph holding only definitions vanishes)
and inline content (reference links). Inline parsing is reduced to what a plain text needs: code
spans, escapes, entity references, autolinks, raw HTML, line breaks, emphasis (the delimiter algorithm
decides which `*` and `_` are markers) and links and images (their text stays, the rest goes). Each inline link
and image, and each link reference definition, is also kept with where its destination is written
(`written_links`), for `tessr registry move`'s link rewrites, the links arm of `check` (UGD-7.1) and the citation
scope that leaves a destination out.

With `tables = True` the reader also recognises the GitHub table extension (GFM 0.29): a paragraph's last line followed
by a delimiter row with as many cells opens a table,
which runs to the first blank line or the first line that starts another block (`TableCell`, `table_rows`); and a
GitHub footnote definition, a line opening `[^`, is never taken for a link reference definition (UGD-8.1).
Directory registries' documents are read without it, as CommonMark 0.31.2 (the document forms' version).

A file that opens with **front matter** (a first line `---`, through the first later line `---` or `...`, each
delimiter allowed trailing spaces and tabs) reaches the block parser with those lines empty, so they hold no block
and every line and byte keeps its number in the file (`front_matter_end`); `Document.source` keeps them as written.

Unicode classes (whitespace, punctuation) and case folding come from the carried Unicode 15.0.0 tables
(`slug.category_class`, `slug.casefold`), never from the runtime."""

from __future__ import annotations

import re
import threading
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, field
from heapq import heappop, heappush
from html.entities import html5
from itertools import accumulate
from typing import Any

from ..foundation.gitio import failed
from ..foundation.slug import casefold, category_class

CODE_INDENT = 4
TAB_STOP = 4
REPLACEMENT = "�"
MAX_DEPTH = 32
"""The most block quotes and list items inside one another, parentheses inside one another in a link destination, and
images inside the text of one another (ADR-draft-32c1f8-13.2.1)."""

_TAGNAME = r"[A-Za-z][A-Za-z0-9-]*"
_ATTRIBUTENAME = r"[a-zA-Z_:][a-zA-Z0-9:._-]*"
_UNQUOTEDVALUE = r"[^\"'=<>`\x00-\x20]+"
_ATTRIBUTEVALUE = rf"(?:{_UNQUOTEDVALUE}|'[^']*'|\"[^\"]*\")"
_ATTRIBUTEVALUESPEC = rf"(?:\s*=\s*{_ATTRIBUTEVALUE})"
_ATTRIBUTE = rf"(?:\s+{_ATTRIBUTENAME}{_ATTRIBUTEVALUESPEC}?)"
OPENTAG = rf"<{_TAGNAME}{_ATTRIBUTE}*\s*/?>"
CLOSETAG = rf"</{_TAGNAME}\s*[>]"

_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|"
    "dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[123456]|head|header|hr|html|"
    "iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|"
    "summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul"
)
_FLAGS = re.IGNORECASE | re.ASCII
_HTML_BLOCK_OPEN = (
    None,
    re.compile(r"^<(?:script|pre|textarea|style)(?:\s|>|$)", _FLAGS),
    re.compile(r"^<!--"),
    re.compile(r"^<[?]"),
    re.compile(r"^<![A-Za-z]"),
    re.compile(r"^<!\[CDATA\["),
    re.compile(rf"^<[/]?(?:{_BLOCK_TAGS})(?:\s|[/]?[>]|$)", _FLAGS),
    re.compile(rf"^(?:{OPENTAG}|{CLOSETAG})\s*$", _FLAGS),
)
_HTML_BLOCK_CLOSE = (
    None,
    re.compile(r"</(?:script|pre|textarea|style)>", _FLAGS),
    re.compile(r"-->"),
    re.compile(r"\?>"),
    re.compile(r">"),
    re.compile(r"\]\]>"),
)
_THEMATIC_BREAK = re.compile(r"^(?:\*[ \t]*){3,}$|^(?:_[ \t]*){3,}$|^(?:-[ \t]*){3,}$")
_MAYBE_SPECIAL = re.compile(r"^[#`~*+_=<>0-9-]")
_NON_SPACE = re.compile(r"[^ \t\f\v\r\n]")
_BULLET_MARKER = re.compile(r"^[*+-]")
_ORDERED_MARKER = re.compile(r"^(\d{1,9})([.)])")
_ATX_MARKER = re.compile(r"^#{1,6}(?:[ \t]+|$)")
_CODE_FENCE = re.compile(r"^`{3,}(?![^`]*`)|^~{3,}")
_CLOSING_FENCE = re.compile(r"^(?:`{3,}|~{3,})(?=[ \t]*$)")
_SETEXT_LINE = re.compile(r"^(?:=+|-+)[ \t]*$")
_LINE_END = re.compile(rb"\r\n|\n|\r")
_FRONT_MATTER_OPEN = re.compile(r"---[ \t]*\Z")
_FRONT_MATTER_CLOSE = re.compile(r"(?:---|\.\.\.)[ \t]*\Z")


# -- source lines -----------------------------------------------------------------------------------

@dataclass(frozen=True)
class SourceLine:
    """One line of the source: its text (decoded, NUL replaced) and its bytes in the file."""

    number: int
    text: str
    start: int
    end: int
    end_with_newline: int

    @property
    def blank(self) -> bool:
        return _NON_SPACE.search(self.text) is None


def canonical_body(data: bytes) -> bytes:
    """The bytes with every line terminator `split_lines` splits on (CR LF, LF, a bare CR) written as LF, nothing
    else changed: the bytes a body hash (UGD-8.3) and an entry move's canonical id name, so a line-ending
    flip changes neither."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def line_texts(data: bytes) -> list[str]:
    """The texts of `split_lines`'s lines, in order, without their byte positions."""
    pieces = _LINE_END.split(data)
    if pieces[-1] == b"":
        pieces.pop()
    return [_decode(piece) for piece in pieces]


def split_lines(data: bytes) -> list[SourceLine]:
    """Lines split at CR LF, LF or CR; a final line terminator does not open an empty last line."""
    lines: list[SourceLine] = []
    position = 0
    number = 0
    for match in _LINE_END.finditer(data):
        number += 1
        raw = data[position:match.start()]
        lines.append(SourceLine(number, _decode(raw), position, match.start(), match.end()))
        position = match.end()
    if position < len(data):
        number += 1
        lines.append(SourceLine(number, _decode(data[position:]), position, len(data), len(data)))
    return lines


def line_bytes(data: bytes, first: int, last: int) -> tuple[int, int]:
    """The bytes of lines `first` to `last` of `data` as `split_lines` splits it, `first` no later than `last`: the
    first's start and the last's end, its line ending included; read up to the last line alone. A line past the
    last is an `IndexError`, as it is in `split_lines`' list."""
    start = 0
    number = 0
    ended = 0
    for match in _LINE_END.finditer(data):
        number += 1
        if number == first - 1:
            start = match.end()
        if number == last:
            return start, match.end()
        ended = match.end()
    if last == number + 1 and ended < len(data):
        return start, len(data)
    raise IndexError(f"line {last} of a text of {number + (ended < len(data))} lines")


def front_matter_end(lines: list[SourceLine]) -> int:
    """The number of the front matter's closing line, 0 for a file that opens with none: a first line
    other than `---` (a blank line, a byte order mark, `----`, `+++`) opens none, and neither does a `---` never
    closed."""
    if not lines or _FRONT_MATTER_OPEN.match(lines[0].text) is None:
        return 0
    return next((line.number for line in lines[1:] if _FRONT_MATTER_CLOSE.match(line.text)), 0)


_FRONT_MATTER_TITLE = re.compile(r"title:(?:[ \t]+(.*))?\Z")
_PLAIN_INDICATORS = "[]{}&*!|>%@`\"'#,"
"""The characters a YAML plain scalar may not begin with (YAML 1.2.2, 7.3.3): a value opening with one is no plain
title (`front_matter_title`)."""
_ESCAPES = {"\\": "\\", '"': '"', "/": "/", "t": "\t"}
"""The escapes a double-quoted title may hold: a backslash, a quote, a slash and a tab; any other escape makes it no
title (`front_matter_title`)."""


def _comment_free(rest: str) -> bool:
    """Whether `rest`, what follows a quoted scalar on its line, is spaces and tabs, then possibly a comment."""
    stripped = rest.lstrip(" \t")
    return not stripped or (stripped.startswith("#") and stripped != rest)


def _quoted(value: str) -> str | None:
    """The text of a one-line YAML quoted scalar `value`, followed by nothing but spaces, tabs and a comment; None
    for any other value."""
    quote, out, index = value[0], [], 1
    while index < len(value):
        char = value[index]
        if char == quote and quote == "'" and value[index + 1:index + 2] == "'":
            out.append("'")
            index += 2
            continue
        if char == quote:
            return "".join(out) if _comment_free(value[index + 1:]) else None
        if char == "\\" and quote == '"':
            escaped = _ESCAPES.get(value[index + 1:index + 2])
            if escaped is None:
                return None
            out.append(escaped)
            index += 2
            continue
        out.append(char)
        index += 1
    return None


def _plain(value: str) -> str | None:
    """The text of a one-line YAML plain scalar `value`, its comment removed; None when it opens with an indicator,
    holds `: ` or ends with `:` (a mapping, no scalar), or reads as YAML's null."""
    if value[0] in _PLAIN_INDICATORS or value[:2] in ("- ", "? ", ": ") or value in ("-", "?", ":"):
        return None
    cut = re.search(r"[ \t]#", value)
    text = (value[:cut.start()] if cut is not None else value).rstrip(" \t")
    if ": " in text or ":\t" in text or text.endswith(":") or text in ("~", "null", "Null", "NULL"):
        return None
    return text


def front_matter_title_lines(lines: list[SourceLine]) -> list[int]:
    """The index in `lines` of each `title` line of the front matter."""
    end = front_matter_end(lines)
    return [index for index, line in enumerate(lines[1:end - 1], 1) if _FRONT_MATTER_TITLE.match(line.text) is not None]


def front_matter_title(lines: list[SourceLine]) -> str | None:
    """The title the front matter states (UGD-8.1.6), None when it states none: the value of its one top-level
    `title` key, written at the start of its line, when that value is a YAML scalar on that line alone, plain,
    single-quoted or double-quoted, whose text, trimmed of spaces and tabs, is not empty. A front matter holding two
    `title` lines, a value continued on the next line, a block scalar (`|`, `>`), a flow collection or an escape
    other than `\\\\`, `\\"`, `\\/` and `\\t` states none: the reader never guesses which line or what text a
    YAML reader would take."""
    end = front_matter_end(lines)
    found = [(index, match.group(1)) for index, line in enumerate(lines[1:end - 1], 1)
             if (match := _FRONT_MATTER_TITLE.match(line.text)) is not None]
    if len(found) != 1:
        return None
    index, value = found[0]
    following = lines[index + 1].text if index + 1 < end - 1 else ""
    value = (value or "").strip(" \t")
    if not value or following[:1] in (" ", "\t"):
        return None
    text = _quoted(value) if value[0] in "'\"" else _plain(value)
    return text.strip(" \t") or None if text is not None else None


def _decode(raw: bytes) -> str:
    return raw.decode("utf-8", "replace").replace("\0", REPLACEMENT)


# -- blocks ---------------------------------------------------------------------------------------------

@dataclass
class ListData:
    type: str
    bullet_char: str | None
    start: int | None
    delimiter: str | None
    padding: int
    marker_offset: int


@dataclass
class ContentLine:
    """A line of a leaf block's content: its source line number, the character offset of the content in
    that line, and the content text."""

    line: int
    column: int
    text: str


@dataclass
class Block:
    kind: str
    start_line: int
    parent: "Block | None" = None
    children: list["Block"] = field(default_factory=list)
    open: bool = True
    end_line: int = 0
    lines: list[ContentLine] = field(default_factory=list)
    level: int = 0
    setext: bool = False
    list_data: ListData | None = None
    fenced: bool = False
    fence_char: str = ""
    fence_length: int = 0
    fence_offset: int = 0
    html_type: int = 0

    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


_CAN_CONTAIN = {
    "document": lambda kind: kind != "item",
    "list": lambda kind: kind == "item",
    "block_quote": lambda kind: kind != "item",
    "item": lambda kind: kind != "item",
}
_ACCEPTS_LINES = frozenset({"paragraph", "code_block", "html_block", "table"})
_DELIMITER_CELL = re.compile(r":?-+:?\Z")
_DELIMITER_CHARACTERS = re.compile(r"[-|: \t]*\Z")
"""Every character a delimiter row can hold: each cell's trimmed text is `_DELIMITER_CELL`, and outside the cells a row
holds only the spaces and tabs trimmed from them and the pipes around them; any other character, a backslash included
(`\\|` reads as a pipe inside a cell), lands in a cell that no delimiter row holds."""
_ROW_SPACE = " \t"


@dataclass(frozen=True)
class TableCell:
    """One cell of a table row: its content's character range in the row's content text (trimmed), and its
    text with every `\\|` read as a literal `|`, as GFM does before inline parsing; `offsets[i]` is the
    character of the row text that `text[i]` comes from."""

    start: int
    end: int
    text: str
    offsets: tuple[int, ...]


def split_row(text: str) -> list[TableCell]:
    """The cells of one table row (GFM 0.29): an optional leading and trailing `|`, cells separated by every
    `|` not preceded by a backslash, each trimmed of spaces and tabs."""
    cells: list[TableCell] = []
    index = len(text) - len(text.lstrip(_ROW_SPACE))
    if index < len(text) and text[index] == "|":
        index += 1
    while index < len(text):
        start = index
        chars: list[str] = []
        offsets: list[int] = []
        while index < len(text) and text[index] != "|":
            if text[index] == "\\" and index + 1 < len(text) and text[index + 1] == "|":
                chars.append("|")
                offsets.append(index + 1)
                index += 2
                continue
            chars.append(text[index])
            offsets.append(index)
            index += 1
        piped = index < len(text)
        lead = 0
        while lead < len(chars) and chars[lead] in _ROW_SPACE:
            lead += 1
        tail = len(chars)
        while tail > lead and chars[tail - 1] in _ROW_SPACE:
            tail -= 1
        if piped or tail > lead:
            first = offsets[lead] if lead < tail else start
            last = offsets[tail - 1] + 1 if lead < tail else start
            cells.append(TableCell(first, last, "".join(chars[lead:tail]), tuple(offsets[lead:tail])))
        if piped:
            index += 1
    return cells


def delimiter_columns(text: str) -> int | None:
    """The column count of a GFM delimiter row, or None when `text` is not one. A line holding a character no
    delimiter row holds (`_DELIMITER_CHARACTERS`), as nearly every line of prose a paragraph goes on with does, is
    refused before its cells are split."""
    if "-" not in text or not _DELIMITER_CHARACTERS.match(text):
        return None
    cells = split_row(text)
    if not cells or not all(_DELIMITER_CELL.match(cell.text) for cell in cells):
        return None
    return len(cells)


def table_rows(block: "Block") -> tuple[list[TableCell], list[tuple["ContentLine", list[TableCell]]]]:
    """A table block's header cells and its body rows, each row's cells as written (GFM pads a short row
    with empty cells and drops the excess at rendering; `cells_under` applies that)."""
    header = split_row(block.lines[0].text)
    return header, [(line, split_row(line.text)) for line in block.lines[2:]]


class _Cells(list[TableCell]):
    """The cells a row writes, None at any index past them: a table of short rows under a wide header costs what it
    writes, never the cells GFM pads it with."""

    def __getitem__(self, index: int) -> TableCell | None:
        return super().__getitem__(index) if index < len(self) else None


def cells_under(header: list[TableCell], cells: list[TableCell]) -> _Cells:
    """A body row's cells aligned to the header: at most one per header cell, None at an index where the row is
    short."""
    return _Cells(cells[:len(header)])


class _BlockParser:
    def __init__(self, lines: list[SourceLine], tables: bool = False):
        self.source = lines
        self.tables = tables
        self.extended = False
        """Whether `tables` changed the reading of a line: without it, the same lines may read otherwise."""
        self.doc = Block("document", 1)
        self.tip = self.doc
        self.oldtip = self.doc
        self.refmap: dict[str, tuple[str, str]] = {}
        self.definitions: list["WrittenLink"] = []
        self.line = ""
        self.line_number = 0
        self.offset = 0
        self.column = 0
        self.next_nonspace = 0
        self.next_nonspace_column = 0
        self.indent = 0
        self.indented = False
        self.blank = False
        self.partially_consumed_tab = False
        self.all_closed = True
        self.last_matched_container = self.doc
        self.depth = 0
        self.too_deep: list[int] = []

    # -- cursor ------------------------------------------------------------------------------------

    def _peek(self, position: int) -> str:
        return self.line[position] if position < len(self.line) else ""

    def find_next_nonspace(self) -> None:
        index = self.offset
        cols = self.column
        char = ""
        while index < len(self.line):
            char = self.line[index]
            if char == " ":
                index += 1
                cols += 1
            elif char == "\t":
                index += 1
                cols += TAB_STOP - (cols % TAB_STOP)
            else:
                break
        else:
            char = ""
        self.blank = char in ("", "\n", "\r")
        self.next_nonspace = index
        self.next_nonspace_column = cols
        self.indent = self.next_nonspace_column - self.column
        self.indented = self.indent >= CODE_INDENT

    def advance_next_nonspace(self) -> None:
        self.offset = self.next_nonspace
        self.column = self.next_nonspace_column
        self.partially_consumed_tab = False

    def advance_offset(self, count: int, columns: bool) -> None:
        while count > 0 and self.offset < len(self.line):
            char = self.line[self.offset]
            if char == "\t":
                to_tab = TAB_STOP - (self.column % TAB_STOP)
                if columns:
                    self.partially_consumed_tab = to_tab > count
                    advance = count if to_tab > count else to_tab
                    self.column += advance
                    self.offset += 0 if self.partially_consumed_tab else 1
                    count -= advance
                else:
                    self.partially_consumed_tab = False
                    self.column += to_tab
                    self.offset += 1
                    count -= 1
            else:
                self.partially_consumed_tab = False
                self.offset += 1
                self.column += 1
                count -= 1

    # -- tree -----------------------------------------------------------------------------------------

    def touch(self, block: Block, line_number: int) -> None:
        node: Block | None = block
        while node is not None:
            node.end_line = max(node.end_line, line_number)
            node = node.parent

    def add_line(self) -> None:
        text = self.line[self.offset:]
        if self.partially_consumed_tab:
            self.offset += 1
            text = " " * (TAB_STOP - (self.column % TAB_STOP)) + self.line[self.offset:]
        self.tip.lines.append(ContentLine(self.line_number, self.offset, text))
        self.touch(self.tip, self.line_number)

    def add_child(self, kind: str, offset: int) -> Block:
        while not _CAN_CONTAIN.get(self.tip.kind, lambda _kind: False)(kind):
            self.finalize(self.tip, self.line_number - 1)
        child = Block(kind, self.line_number, parent=self.tip)
        self.tip.children.append(child)
        self.tip = child
        self.touch(child, self.line_number)
        return child

    def close_unmatched_blocks(self) -> None:
        if not self.all_closed:
            while self.oldtip is not self.last_matched_container:
                parent = self.oldtip.parent
                self.finalize(self.oldtip, self.line_number - 1)
                self.oldtip = parent
            self.all_closed = True

    def finalize(self, block: Block, line_number: int) -> None:
        above = block.parent
        block.open = False
        if block.kind == "paragraph":
            self._take_references(block)
            if not block.lines and above is not None:
                above.children.pop()  # The block: a parent takes no child after one still open.
        self.tip = above if above is not None else self.doc

    def _take_references(self, block: Block) -> None:
        """Remove the link reference definitions that open a paragraph; they consume whole lines. Each is kept in
        `definitions` with its source position. With the GitHub extensions (`tables`), a line opening `[^` is a
        footnote definition, never a link reference definition: it and the lines after it stay the paragraph's text,
        so a link written in a footnote is an inline link."""
        lines = block.lines
        if not lines or not lines[0].text.lstrip(" ").startswith("["):
            return
        content = "".join(line.text + "\n" for line in lines)
        starts = _line_starts(lines)
        taken = 0
        while taken < len(lines) and lines[taken].text.lstrip(" ").startswith("["):
            if self.tables and lines[taken].text.lstrip(" ").startswith("[^"):
                self.extended = True
                break
            deep: list[int] = []
            reference = parse_reference(content, self.refmap, starts[taken], deep)
            self.too_deep += [lines[taken].line for _ in deep]
            if reference is None:
                break
            label_line, label_column = _source_position(lines, starts, reference.label)
            destination_line, destination_start = _source_position(lines, starts, reference.destination_start)
            _, destination_end = _source_position(lines, starts, reference.destination_end)
            end_line, end_column = _source_position(lines, starts, reference.end)
            self.definitions.append(WrittenLink(label_line, label_column, destination_line, destination_start,
                                                destination_end, reference.destination, end_line, end_column))
            taken = bisect_left(starts, reference.consumed)
        block.lines = lines[taken:]

    # -- continuation -----------------------------------------------------------------------------

    def _continue(self, container: Block) -> int:
        kind = container.kind
        if kind in ("document", "list"):
            return 0
        if kind == "block_quote":
            if not self.indented and self._peek(self.next_nonspace) == ">":
                self.advance_next_nonspace()
                self.advance_offset(1, False)
                if self._peek(self.offset) in (" ", "\t"):
                    self.advance_offset(1, True)
                return 0
            return 1
        if kind == "item":
            data = container.list_data
            if self.blank:
                if not container.children:
                    return 1
                self.advance_next_nonspace()
            elif self.indent >= data.marker_offset + data.padding:
                self.advance_offset(data.marker_offset + data.padding, True)
            else:
                return 1
            return 0
        if kind in ("heading", "thematic_break"):
            return 1
        if kind == "code_block":
            if container.fenced:
                match = (_CLOSING_FENCE.match(self.line[self.next_nonspace:])
                         if self.indent <= 3 and self._peek(self.next_nonspace) == container.fence_char else None)
                if match and len(match.group(0)) >= container.fence_length:
                    self.touch(container, self.line_number)
                    self.finalize(container, self.line_number)
                    return 2
                skip = container.fence_offset
                while skip > 0 and self._peek(self.offset) in (" ", "\t"):
                    self.advance_offset(1, True)
                    skip -= 1
            else:
                if self.indent >= CODE_INDENT:
                    self.advance_offset(CODE_INDENT, True)
                elif self.blank:
                    self.advance_next_nonspace()
                else:
                    return 1
            return 0
        if kind == "html_block":
            return 1 if self.blank and container.html_type in (6, 7) else 0
        if kind == "paragraph":
            return 1 if self.blank else 0
        if kind == "table":
            return 1 if self.blank or self._starts_block() else 0
        raise ValueError(kind)

    def _starts_block(self) -> bool:
        """Whether the line opens a block other than a paragraph (what ends a GFM table): an indented code
        block, a block quote, an ATX heading, a code fence, an HTML block, a thematic break or a list item."""
        if self.indented:
            return True
        rest = self.line[self.next_nonspace:]
        if not _MAYBE_SPECIAL.match(rest):
            return False
        if rest.startswith(">") or _ATX_MARKER.match(rest) or _CODE_FENCE.match(rest) or _THEMATIC_BREAK.match(rest):
            return True
        if rest.startswith("<") and any(_HTML_BLOCK_OPEN[kind].search(rest) for kind in range(1, 8)):
            return True
        marker = _BULLET_MARKER.match(rest) or _ORDERED_MARKER.match(rest)
        return marker is not None and rest[marker.end():marker.end() + 1] in ("", " ", "\t")

    # -- block starts -----------------------------------------------------------------------------

    def _start(self, container: Block) -> tuple[int, Block]:
        rest = self.line[self.next_nonspace:]
        if not self.indented and self._peek(self.next_nonspace) == ">":
            if self.depth == MAX_DEPTH:
                self.too_deep.append(self.line_number)
                return 0, container
            self.depth += 1
            self.advance_next_nonspace()
            self.advance_offset(1, False)
            if self._peek(self.offset) in (" ", "\t"):
                self.advance_offset(1, True)
            self.close_unmatched_blocks()
            self.add_child("block_quote", self.next_nonspace)
            return 1, self.tip
        match = None if self.indented else _ATX_MARKER.match(rest)
        if match:
            self.advance_next_nonspace()
            self.advance_offset(len(match.group(0)), False)
            self.close_unmatched_blocks()
            heading = self.add_child("heading", self.next_nonspace)
            heading.level = len(match.group(0).strip())
            content = self.line[self.offset:]
            heading.lines.append(ContentLine(self.line_number, self.offset, _without_closing(content)))
            self.advance_offset(len(self.line) - self.offset, False)
            return 2, self.tip
        match = None if self.indented else _CODE_FENCE.match(rest)
        if match:
            fence_length = len(match.group(0))
            self.close_unmatched_blocks()
            code = self.add_child("code_block", self.next_nonspace)
            code.fenced = True
            code.fence_length = fence_length
            code.fence_char = match.group(0)[0]
            code.fence_offset = self.indent
            self.advance_next_nonspace()
            self.advance_offset(fence_length, False)
            return 2, self.tip
        if not self.indented and self._peek(self.next_nonspace) == "<":
            for block_type in range(1, 8):
                lazy_paragraph = not self.all_closed and not self.blank and self.tip.kind == "paragraph"
                if _HTML_BLOCK_OPEN[block_type].search(rest) and (
                        block_type < 7 or (container.kind != "paragraph" and not lazy_paragraph)):
                    self.close_unmatched_blocks()
                    html = self.add_child("html_block", self.offset)
                    html.html_type = block_type
                    return 2, self.tip
        match = None if self.indented or container.kind != "paragraph" else _SETEXT_LINE.match(rest)
        if match:
            self.close_unmatched_blocks()
            self._take_references(container)
            if container.lines:
                heading = Block("heading", container.start_line, parent=container.parent)
                heading.level = 1 if match.group(0)[0] == "=" else 2
                heading.setext = True
                heading.lines = container.lines
                container.parent.children[-1] = heading  # An open block is its parent's last child.
                heading.end_line = container.end_line
                self.tip = heading
                self.touch(heading, self.line_number)
                self.advance_offset(len(self.line) - self.offset, False)
                return 2, self.tip
        if not self.indented and _THEMATIC_BREAK.match(rest):
            self.close_unmatched_blocks()
            self.add_child("thematic_break", self.next_nonspace)
            self.advance_offset(len(self.line) - self.offset, False)
            return 2, self.tip
        if not self.indented or container.kind == "list":
            data = self._list_marker(container)
            if data is not None:
                if self.depth == MAX_DEPTH:
                    self.too_deep.append(self.line_number)
                    return 0, container
                self.depth += 1
                self.close_unmatched_blocks()
                if self.tip.kind != "list" or not _lists_match(container.list_data, data):
                    listing = self.add_child("list", self.next_nonspace)
                    listing.list_data = data
                item = self.add_child("item", self.next_nonspace)
                item.list_data = data
                return 1, self.tip
        if self.indented and self.tip.kind != "paragraph" and not self.blank:
            self.advance_offset(CODE_INDENT, True)
            self.close_unmatched_blocks()
            self.add_child("code_block", self.offset)
            return 2, self.tip
        if self.tables and not self.indented and container.kind == "paragraph" and container.lines:
            columns = delimiter_columns(rest)
            header = container.lines[-1]
            if columns is not None and len(split_row(header.text)) == columns:
                self.extended = True
                self.close_unmatched_blocks()
                container.lines = container.lines[:-1]
                container.end_line = container.lines[-1].line if container.lines else container.start_line
                parent = container.parent
                self.finalize(container, self.line_number - 1)
                table = Block("table", header.line, parent=parent, lines=[header])
                parent.children.append(table)
                self.tip = table
                self.touch(table, self.line_number)
                self.advance_next_nonspace()
                return 2, table
        return 0, container

    def _list_marker(self, container: Block) -> ListData | None:
        if self.indent >= CODE_INDENT:
            return None
        rest = self.line[self.next_nonspace:]
        match = _BULLET_MARKER.match(rest)
        if match:
            data = ListData("bullet", match.group(0)[0], None, None, 0, self.indent)
        else:
            match = _ORDERED_MARKER.match(rest)
            if match is None or (container.kind == "paragraph" and match.group(1) != "1"):
                return None
            data = ListData("ordered", None, int(match.group(1)), match.group(2), 0, self.indent)
        marker = len(match.group(0))
        following = self._peek(self.next_nonspace + marker)
        if following not in ("", "\t", " "):
            return None
        if container.kind == "paragraph" and not _NON_SPACE.search(self.line[self.next_nonspace + marker:]):
            return None
        self.advance_next_nonspace()
        self.advance_offset(marker, True)
        spaces_start_col = self.column
        spaces_start_offset = self.offset
        while True:
            self.advance_offset(1, True)
            following = self._peek(self.offset)
            if not (self.column - spaces_start_col < 5 and following in (" ", "\t")):
                break
        blank_item = self._peek(self.offset) == ""
        spaces_after = self.column - spaces_start_col
        if spaces_after >= 5 or spaces_after < 1 or blank_item:
            data.padding = marker + 1
            self.column = spaces_start_col
            self.offset = spaces_start_offset
            if self._peek(self.offset) in (" ", "\t"):
                self.advance_offset(1, True)
        else:
            data.padding = marker + spaces_after
        return data

    # -- one line ---------------------------------------------------------------------------------

    def incorporate(self, source: SourceLine) -> None:
        container = self.doc
        self.oldtip = self.tip
        self.offset = 0
        self.column = 0
        self.blank = False
        self.partially_consumed_tab = False
        self.line_number = source.number
        self.line = source.text
        self.depth = 0
        all_matched = True
        while container.children and container.children[-1].open:
            container = container.children[-1]
            self.find_next_nonspace()
            outcome = self._continue(container)
            if outcome == 1:
                all_matched = False
                break
            if outcome == 2:
                return
            self.depth += container.kind in ("block_quote", "item")
        if not all_matched:
            container = container.parent
        self.all_closed = container is self.oldtip
        self.last_matched_container = container
        matched_leaf = container.kind != "paragraph" and container.kind in _ACCEPTS_LINES
        while not matched_leaf:
            self.find_next_nonspace()
            if (not self.indented and not _MAYBE_SPECIAL.match(self.line[self.next_nonspace:])
                    and not (self.tables and container.kind == "paragraph")):
                self.advance_next_nonspace()
                break
            outcome, container = self._start(container)
            if outcome == 1:
                continue
            if outcome == 2:
                matched_leaf = True
                break
            self.advance_next_nonspace()
            break
        if not self.all_closed and not self.blank and self.tip.kind == "paragraph":
            self.add_line()
            return
        self.close_unmatched_blocks()
        if container.kind in _ACCEPTS_LINES:
            self.add_line()
            if (container.kind == "html_block" and 1 <= container.html_type <= 5
                    and _HTML_BLOCK_CLOSE[container.html_type].search(self.line[self.offset:])):
                self.finalize(container, self.line_number)
        elif container.kind == "heading":
            return
        elif self.offset < len(self.line) and not self.blank:
            self.add_child("paragraph", self.offset)
            self.advance_next_nonspace()
            self.add_line()

    def parse(self) -> Block:
        for source in self.source:
            self.incorporate(source)
        while self.tip is not self.doc:
            self.finalize(self.tip, len(self.source))
        self.finalize(self.doc, len(self.source))
        return self.doc


def _without_closing(content: str) -> str:
    """The text of an ATX heading without its closing sequence: a run of `#` that opens the text or follows a space or
    a tab, with the spaces and tabs around it."""
    kept = content.rstrip(" \t")
    before = kept.rstrip("#")
    stripped = before.rstrip(" \t")
    return stripped if before != kept and (stripped != before or not before) else content


def _line_starts(lines: list[ContentLine]) -> list[int]:
    """The offset where each of the content `lines`, at least one, starts once they are joined with a line feed."""
    return list(accumulate((len(line.text) + 1 for line in lines[:-1]), initial=0))


def _source_position(lines: list[ContentLine], starts: list[int], offset: int) -> tuple[int, int]:
    """The source line and character offset of `offset` in the content `lines` joined with a line feed, each starting
    at its offset of `starts` (`_line_starts`)."""
    index = bisect_right(starts, offset) - 1
    return lines[index].line, lines[index].column + offset - starts[index]


def _lists_match(first: ListData | None, second: ListData) -> bool:
    return (first is not None and first.type == second.type and first.delimiter == second.delimiter
            and first.bullet_char == second.bullet_char)


@dataclass
class Document:
    source: list[SourceLine]
    root: Block
    refmap: dict[str, tuple[str, str]]
    definitions: list["WrittenLink"] = field(default_factory=list)
    conflicts: list[tuple[int, int, int, bool]] = field(default_factory=list)
    """Its unresolved merge conflicts, in order, each as its three marker lines (`conflicts`, `_unresolved`) and
    whether one of them stands in a code block of the document as written."""
    too_deep: list[int] = field(default_factory=list)
    """Its lines whose blocks would nest deeper than `MAX_DEPTH`, the rest of each read as a paragraph's text, and those
    where a link reference definition begins whose destination does (`written_links` gives those of the inline text)."""

    @property
    def size(self) -> int:
        return self.source[-1].end_with_newline if self.source else 0


OPENING = re.compile(r"<{7}(?: |\Z)")
MIDDLE = re.compile(r"={7}\Z")
CLOSING = re.compile(r">{7}(?: |\Z)")


def conflicts(lines: list[tuple[int, str]]) -> list[tuple[int, int, int]]:
    """The conflicts of a markdown file's `lines`, `(number, text)` each in order: a line opening with
    exactly seven `<` then a space or its end, a later line of exactly seven `=`, then a later line opening with
    exactly seven `>` then a space or its end, each conflict as its three lines. An opening line
    starts the conflict afresh, so a `diff3` base (`|||||||`) belongs to it and a lone opening line opens none; one
    after the middle line does only when a middle line of its own follows before the closing one, so an example left
    unfinished in a code block takes no marker of a later conflict."""
    found: list[tuple[int, int, int]] = []
    opened: int | None = None
    middle: int | None = None
    unfinished: tuple[int, int] | None = None
    for number, text in lines:
        if OPENING.match(text):
            if opened is not None and middle is not None:
                unfinished = opened, middle
            opened, middle = number, None
        elif opened is not None and middle is None and MIDDLE.match(text):
            middle = number
        elif opened is not None and CLOSING.match(text) and (middle is not None or unfinished is not None):
            found.append((opened, middle, number) if middle is not None else (*unfinished, number))
            opened = middle = unfinished = None
    return found


def _code_blocks(block: Block, kinds: tuple[str, ...] = ("code_block", "html_block")) -> list[tuple[int, int]]:
    """The first and last line of each block of `kinds`, by default the code and HTML blocks, under `block`, in
    order."""
    if block.kind in kinds:
        return [(block.start_line, max(block.end_line, block.start_line))]
    return [lines for child in block.children for lines in _code_blocks(child, kinds)]


def _shown(markers: list[tuple[int, str]]) -> set[int]:
    """The marker lines of the conflicts one block holds whole, of its lines that can be a marker, `markers`: those
    `conflicts` finds, then those it finds in the lines they leave, until it finds none, all read in one pass. A middle
    line goes to the last opening line that has none, a closing line to the last opening line that has its middle one, so
    a conflict nested in either side of another leaves the outer one its own three lines."""
    shown: set[int] = set()
    opened: list[int] = []
    halves: list[tuple[int, int]] = []
    for number, text in markers:
        if OPENING.match(text):
            opened.append(number)
        elif MIDDLE.match(text):
            if opened:
                heappush(halves, (-opened.pop(), number))
        elif halves:
            first, middle = heappop(halves)
            shown.update((-first, middle, number))
    return shown


def _unresolved(markers: list[tuple[int, str]], root: Block) -> list[tuple[int, int, int]]:
    """The conflicts of a document's lines that can be a marker, `markers`, but those that are text (ADR-26.2.18): the
    conflicts one fenced code block or one raw HTML block of `root`, the document read as written, holds whole, set
    aside first by their marker lines alone (`_shown`), so a marker that stands between two of them is still read. An
    indented code block holds none: a marker stands at column 1."""
    numbers = [number for number, _ in markers]
    shown: set[int] = set()
    for first, last in _code_blocks(root):
        shown |= _shown(markers[bisect_left(numbers, first):bisect_right(numbers, last)])
    return conflicts([marker for marker in markers if marker[0] not in shown])


def parse(data: bytes, tables: bool = False) -> Document:
    """The document `data` holds; its front matter is read as blank lines, and so are the marker lines of each
    unresolved merge conflict (`_unresolved`), so a marker never ends a paragraph, a row or a section, and `=======`
    after a line of text is never a setext underline (ADR-8.2): each side's lines are read as written. A document
    holding a conflict is parsed twice, the first parse telling its code and so its conflicts: once their marker lines
    are blank, the sides of one may join into one code block."""
    lines = split_lines(data)
    front = front_matter_end(lines)
    read = [_blank(line) if line.number <= front else line for line in lines]
    document = _parsed(lines, read, tables)
    if not _can_conflict(data):
        return document
    markers = [(line.number, line.text) for line in lines
               if OPENING.match(line.text) or MIDDLE.match(line.text) or CLOSING.match(line.text)]
    found = _unresolved(markers, document.root)
    if not found:
        return document
    blank = {number for conflict in found for number in conflict}
    code = {number for first, last in _code_blocks(document.root, ("code_block",)) for number in range(first, last + 1)}
    document = _parsed(lines, [_blank(line) if line.number in blank else line for line in read], tables)
    document.conflicts = [(*conflict, not code.isdisjoint(conflict)) for conflict in found]
    return document


def _blank(line: SourceLine) -> SourceLine:
    return SourceLine(line.number, "", line.start, line.end, line.end_with_newline)


def _parsed(lines: list[SourceLine], read: list[SourceLine], tables: bool) -> Document:
    parser = _BlockParser(read, tables)
    root = parser.parse()
    return Document(lines, root, parser.refmap, parser.definitions, too_deep=parser.too_deep)


# -- top-level headings, a segment at a time ---------------------------------------------------------

SEGMENT_BUDGET = 32 * 1024 * 1024
"""How many characters of segment text the engine keeps the headings of (`top_headings`), the least recently read
segment dropped first."""
_CUT_CANDIDATE = re.compile(r" {0,3}#")
"""A line that can open a top-level ATX heading: at most three spaces, then `#` (a tab before it indents it as code)."""


class _Segments:
    """The segments `top_headings` keeps, each segment's headings by its key: whether it ends at a cut (else it runs
    to the end of its document), with the `tables` it was read by, None where both read it alike, and its text, its
    lines' texts with the terminators between them as the document writes them (LF for a document read from its list
    of lines), which names the lines, since no line's text holds a terminator; the least recently read dropped first
    past `SEGMENT_BUDGET` characters of segment text. A store that outlives a request (ADR-29.2.2): nothing is kept
    once the request's object reader has failed."""

    def __init__(self) -> None:
        self._items: OrderedDict[tuple[tuple[bool, bool | None], str], tuple[tuple[Any, ...], ...]] = OrderedDict()
        self.held = 0
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._items)

    def get(self, key: tuple[tuple[bool, bool | None], str]) -> tuple[tuple[Any, ...], ...] | None:
        with self._lock:
            found = self._items.get(key)
            if found is not None:
                self._items.move_to_end(key)
            return found

    def keep(self, key: tuple[tuple[bool, bool | None], str], found: tuple[tuple[Any, ...], ...]) -> None:
        size = len(key[1]) + 1
        if failed() or size > SEGMENT_BUDGET:
            return
        with self._lock:
            if key in self._items:
                return
            self._items[key] = found
            self.held += size
            while self.held > SEGMENT_BUDGET:
                dropped, _ = self._items.popitem(last=False)
                self.held -= len(dropped[1]) + 1

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self.held = 0


_SEGMENTS = _Segments()


class SourceLines(Sequence[SourceLine]):
    """A document's lines as `split_lines` splits it, each made when it is asked for: the positions of every line are
    found by one search for the line terminators, and no line's text is decoded before it is read. Equal, line for
    line, to `split_lines(data)`."""

    def __init__(self, data: bytes):
        self.data = data
        if b"\r" in data:
            spans = [match.span() for match in _LINE_END.finditer(data)]
            self.ends = [start for start, _ in spans]
            self.nexts = [end for _, end in spans]
        else:
            self.nexts = list(accumulate(len(piece) + 1 for piece in data.split(b"\n")[:-1]))
            self.ends = [end - 1 for end in self.nexts]
        self.starts = [0, *self.nexts]
        if self.starts[-1] < len(data):
            self.ends.append(len(data))
            self.nexts.append(len(data))
        else:
            self.starts.pop()

    def __len__(self) -> int:
        return len(self.starts)

    def __getitem__(self, index: int | slice) -> Any:
        if isinstance(index, slice):
            return [self[at] for at in range(*index.indices(len(self)))]
        at = index + len(self) if index < 0 else index
        if not 0 <= at < len(self):
            raise IndexError(f"line {index} of a text of {len(self)} lines")
        return SourceLine(at + 1, self.text(at), self.starts[at], self.ends[at], self.nexts[at])

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Sequence) or isinstance(other, (str, bytes)):
            return NotImplemented
        return len(self) == len(other) and all(mine == theirs for mine, theirs in zip(self, other))

    __hash__ = None

    def text(self, at: int) -> str:
        """The text of the line at index `at`, decoded as `split_lines` decodes it."""
        return _decode(self.data[self.starts[at]:self.ends[at]])

    def line_at(self, offset: int) -> int:
        """The index of the line holding the byte at `offset`."""
        return bisect_right(self.starts, offset) - 1


@dataclass(frozen=True)
class TopHeadings:
    """A document's source lines as `parse` keeps them, and its top-level heading blocks in order, each as
    `parse(data, tables).root.children` holds it (detached: no parent)."""

    source: Sequence[SourceLine]
    headings: list[Block]
    texts: "_ListedTexts | _ByteTexts | None" = field(default=None, repr=False, compare=False)
    """What the segments were read from, for the other reading of the same document (`top_headings`, `known`)."""


_CUT_LINE = re.compile(rb"\n {0,3}#")
_CUT_LINE_CR = re.compile(rb"(?:^|(?<=\r)) {0,3}#", re.MULTILINE)
"""Where a line that can open a top-level ATX heading starts (`_CUT_CANDIDATE`), in a document's bytes: a line starts
at the document's start or after a terminator, CR LF, LF or CR, and the run of spaces and `#` is ASCII, which no
decoding changes. `_CUT_LINE` finds the lines after an LF, and `_FIRST_CUT` the document's first; a document holding a CR
is searched with the slower `_CUT_LINE_CR`, which also starts a line after a CR."""
_FIRST_CUT = re.compile(rb" {0,3}#")
_OPENING_LINE = re.compile(rb"^<{7}(?: |\r|\n|\Z)", re.MULTILINE)
_OPENING_LINE_CR = re.compile(rb"(?<=\r)<{7}(?: |\r|\n|\Z)")
"""A line that can open a merge conflict (`OPENING`), in a document's bytes, searched only in a document holding
seven `<` in a row: at its start or after an LF, or, in a document holding a CR, after a CR."""


def _can_conflict(data: bytes) -> bool:
    """Whether the document `data` holds a line that can open a merge conflict (`_OPENING_LINE`)."""
    return b"<<<<<<<" in data and bool(_OPENING_LINE.search(data) or b"\r" in data and _OPENING_LINE_CR.search(data))


_FRONT_MATTER_LINE = re.compile(rb"---[ \t]*(?:\r|\n|\Z)")
"""A first line that can open front matter (`_FRONT_MATTER_OPEN`), in a document's bytes."""


class _ListedTexts:
    """The texts of a document's lines, as a list, front matter blanked: what `_segment` reads of a document parsed
    from its lines, a run of them joined by LF."""

    def __init__(self, texts: list[str]):
        self.texts = texts

    def __len__(self) -> int:
        return len(self.texts)

    def text(self, at: int) -> str:
        return self.texts[at]

    def candidate(self, begin: int) -> int:
        return next((at for at in range(begin, len(self.texts)) if _CUT_CANDIDATE.match(self.texts[at])),
                    len(self.texts))

    def joined(self, begin: int, end: int) -> str:
        return "\n".join(self.texts[begin:end])


class _ByteTexts:
    """The texts of a document's lines, read from its bytes (`SourceLines`): the lines that can be a cut found by one
    search (`_CUT_LINE`), and the text of a run of lines decoded as one, terminators included, which is the line texts
    joined by their terminators, since a terminator is ASCII and so belongs to no undecodable sequence."""

    def __init__(self, lines: SourceLines):
        self.lines = lines
        if b"\r" in lines.data:
            starts = [match.start() for match in _CUT_LINE_CR.finditer(lines.data)]
        else:
            starts = [0] * bool(_FIRST_CUT.match(lines.data)) + [match.start() + 1 for match in _CUT_LINE.finditer(lines.data)]
        self.cuts = [lines.line_at(start) for start in starts]

    def __len__(self) -> int:
        return len(self.lines)

    def text(self, at: int) -> str:
        return self.lines.text(at)

    def candidate(self, begin: int) -> int:
        at = bisect_left(self.cuts, begin)
        return self.cuts[at] if at < len(self.cuts) else len(self.lines)

    def joined(self, begin: int, end: int) -> str:
        end = min(end, len(self.lines))
        if begin >= end:
            return ""
        lines = self.lines
        return _decode(lines.data[lines.starts[begin]:lines.ends[end - 1]])


def top_headings(data: bytes, tables: bool = True, known: TopHeadings | None = None) -> TopHeadings:
    """The top-level headings of the document `data` holds, as `parse(data, tables)` reads them, without reading again a segment an earlier document already held.

    The block parser reads a line from its state and the line alone. A line that opens a top-level ATX heading (a cut)
    closes every other block and leaves that heading the tip, and a heading holds nothing, so the next line closes it
    whatever that line holds: from there on the parser reads every line as it reads the lines of a new document. So
    the document is read in segments, each ending at a cut or at the end, and a segment's headings are a function of
    its lines alone, kept by those in a bounded memo (`SEGMENT_BUDGET`) and shifted to where the segment starts; a
    segment read afresh runs to the first cut, so each line is read once. The lines are read from the bytes, each
    made only when asked for (`SourceLines`, `_ByteTexts`). A document that opens with a line that can open front
    matter is split into lines first and its front matter blanked, as `parse` does; a document holding a line that
    can open a merge conflict (`OPENING`) is parsed whole, since `parse` then blanks the conflict's markers from a
    reading of the whole document. `known`, the same document read with the other `tables`: its lines are not cut again."""
    if _can_conflict(data):
        document = parse(data, tables)
        return TopHeadings(document.source, [block for block in document.root.children if block.kind == "heading"])
    source: Sequence[SourceLine]
    texts: _ListedTexts | _ByteTexts
    if known is not None and known.texts is not None:
        source, texts = known.source, known.texts
    elif _FRONT_MATTER_LINE.match(data):
        source = split_lines(data)
        front = front_matter_end(source)
        texts = _ListedTexts(["" if line.number <= front else line.text for line in source])
    else:
        source = SourceLines(data)
        texts = _ByteTexts(source)
    headings: list[Block] = []
    begin = 0
    while begin < len(texts):
        found, end = _segment(texts, begin, tables)
        headings.extend(Block("heading", start + begin, open=False, end_line=last + begin, level=level, setext=setext,
                              lines=[ContentLine(line + begin, column, text) for line, column, text in content])
                        for start, last, level, setext, content in found)
        begin = end
    return TopHeadings(source, headings, texts)


def _segment(texts: _ListedTexts | _ByteTexts, begin: int, tables: bool) -> tuple[tuple[Any, ...], int]:
    """The headings of the segment of `texts` starting at index `begin`, each as (start line, end line, level,
    setext, content lines (line, column, text)) numbered from 1 at `begin`, and the index after the segment's last
    line. From the memo when it holds the segment that ends at the next line that can be a cut (`_CUT_CANDIDATE`) and
    is one, or that runs to the end with none; else read, and kept by the lines read: for both values of `tables` where it
    changes nothing in them (`_BlockParser.extended`)."""
    candidate = texts.candidate(begin)
    text = texts.joined(begin, candidate + 1)
    for reading in (None, tables):
        found = _SEGMENTS.get(((candidate < len(texts), reading), text))
        if found is not None:
            return found, min(candidate + 1, len(texts))
    parser, end, cut = _read_segment(texts, begin, True)
    if parser.extended and not tables:
        parser, end, cut = _read_segment(texts, begin, False)
    found = tuple((block.start_line, block.end_line, block.level, block.setext,
                   tuple((line.line, line.column, line.text) for line in block.lines))
                  for block in parser.doc.children if block.kind == "heading")
    _SEGMENTS.keep(((cut, tables if parser.extended or not parser.tables else None), texts.joined(begin, end)), found)
    return found, end


def _read_segment(texts: _ListedTexts | _ByteTexts, begin: int, tables: bool) -> tuple[_BlockParser, int, bool]:
    """The parser that read the segment of `texts` starting at index `begin`, the index after its last line, and whether it
    ends at a cut."""
    parser = _BlockParser([], tables)
    end = begin
    cut = False
    while end < len(texts) and not cut:
        number = end - begin + 1
        parser.incorporate(SourceLine(number, texts.text(end), 0, 0, 0))
        end += 1
        cut = parser.tip.kind == "heading" and parser.tip.parent is parser.doc and parser.tip.start_line == number
    return parser, end, cut


# -- inline content --------------------------------------------------------------------------------

_ESCAPABLE = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_ENTITY = re.compile(r"&(?:#[xX][a-fA-F0-9]{1,6}|#[0-9]{1,7}|[A-Za-z][A-Za-z0-9]{1,31});")
_TICKS = re.compile(r"`+")
_AUTOLINK = re.compile(r"<[A-Za-z][A-Za-z0-9.+-]{1,31}:[^<>\x00-\x20]*>")
_EMAIL_AUTOLINK = re.compile(
    r"<([a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*)>")
_HTML_TAG = re.compile(rf"{OPENTAG}|{CLOSETAG}", _FLAGS)
_HTML_SPAN = re.compile(r"<(?:(!--)|([?])|(!\[CDATA\[)|(![A-Z]))", _FLAGS)
_HTML_SPAN_CLOSE = (("-->", 2), ("?>", 2), ("]]>", 9), (">", 3))
"""How each of `_HTML_SPAN`'s kinds ends, a comment, an instruction, a CDATA section and a declaration: its closer, and
how far after its `<` the closer is looked for, which a comment's own dashes may belong to (`<!-->`)."""
_MAIN = re.compile(r"[^\n`\[\]\\!<&*_]+")
_INITIAL_SPACE = re.compile(r"[ \t]*")
_TITLE_STOPS = {'"': re.compile(r'(?<!\\)"'), "'": re.compile(r"(?<!\\)'"), "(": re.compile(r"(?<!\\)[()]")}
"""What no title runs past, by the character that opens it: its closer, or a second `(`, with no backslash before."""
_LINK_DEST_BRACES = re.compile(r"<(?:[^<>\n\\\x00]|\\.)*>")
_LINK_LABEL = re.compile(r"\[(?:[^\\\[\]]|\\.){0,1000}\]", re.DOTALL)
_SPNL = re.compile(r" *(?:\n *)?")
_WHITESPACE_RUN = re.compile(r"[ \t\r\n]+")
_SPACE_AT_LINE_END = re.compile(r" *(?:\n|$)")


def decode_entity(text: str) -> str:
    """The character(s) one entity or numeric character reference stands for; itself when unknown."""
    if text.startswith("&#"):
        number = int(text[3:-1], 16) if text[2] in "xX" else int(text[2:-1])
        if number == 0 or number > 0x10FFFF or 0xD800 <= number <= 0xDFFF:
            return REPLACEMENT
        return chr(number)
    return html5.get(text[1:], text)


def _is_unicode_whitespace(char: str) -> bool:
    return char in "\t\n\f\r" or category_class(ord(char)) == "z"


def _is_punctuation(char: str) -> bool:
    return char in _ESCAPABLE or category_class(ord(char)) == "p"


def normalize_reference(label: str) -> str:
    """A link label's matching key: brackets removed, trimmed, inner whitespace collapsed, case folded."""
    return casefold(_WHITESPACE_RUN.sub(" ", label[1:-1].strip()))


def unescape(text: str) -> str:
    out: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] in _ESCAPABLE:
            out.append(text[index + 1])
            index += 2
            continue
        if char == "&":
            match = _ENTITY.match(text, index)
            if match:
                out.append(decode_entity(match.group(0)))
                index = match.end()
                continue
        out.append(char)
        index += 1
    return "".join(out)


def _link_destination(subject: str, position: int, deep: list[int]) -> tuple[str, int] | None:
    """The link destination written at `position`, as it reads, and where it ends; None for none, `position` added to
    `deep` where its parentheses pass `MAX_DEPTH`."""
    match = _LINK_DEST_BRACES.match(subject, position)
    if match:
        return unescape(match.group(0)[1:-1]), match.end()
    if position < len(subject) and subject[position] == "<":
        return None
    depth = 0  # Past `MAX_DEPTH`, what bounds the read of a destination that nothing closes.
    index = position
    while index < len(subject):
        char = subject[index]
        if char == "\\" and index + 1 < len(subject) and subject[index + 1] in _ESCAPABLE:
            index += 2
            continue
        if char == "(":
            depth += 1
            if depth > MAX_DEPTH:
                deep.append(position)
                return None
        elif char == ")":
            if depth == 0:
                break
            depth -= 1
        elif ord(char) <= 0x20 or char == "\x7f":
            break
        index += 1
    if index == position and (index >= len(subject) or subject[index] != ")"):
        return None
    if depth != 0:
        return None
    return unescape(subject[position:index]), index


def _link_title_end(subject: str, position: int) -> int | None:
    """Where the link title that opens at `position` ends, after its closer; None when none does. A backslash takes the
    character after it into the title, but where that leaves the title with no closer (`"a\\"`), as the reference
    implementation's pattern reads it by trying again. So the ends are read from the last character the title can
    reach back to its first, each from the ends of the two after it."""
    opener = subject[position:position + 1]
    stops = _TITLE_STOPS.get(opener)
    if stops is None:
        return None
    closer = ")" if opener == "(" else opener
    stop = stops.search(subject, position + 1)
    last = stop.start() if stop else len(subject) - 1
    end = after = None
    for index in range(last, position, -1):
        char = subject[index]
        if char == closer:
            end, after = index + 1, end
        elif char == "(" and opener == "(":
            end, after = None, end
        else:
            end, after = (after or end) if char == "\\" else end, end
    return end


def _link_label_length(subject: str, position: int) -> int:
    match = _LINK_LABEL.match(subject, position)
    if match is None or len(match.group(0)) > 1001:
        return 0
    return len(match.group(0))


@dataclass(frozen=True)
class Reference:
    """One parsed link reference definition: the offset where what it consumes ends (always a line end), the offset
    of its label's `[`, its destination's offsets as written, the destination as it reads, and the offset just after
    its last character, its title's closing quote or its destination, before the spaces and the line end it
    consumes."""

    consumed: int
    label: int
    destination_start: int
    destination_end: int
    destination: str
    end: int


def parse_reference(content: str, refmap: dict[str, tuple[str, str]], position: int, deep: list[int]
                    ) -> Reference | None:
    """Parse one link reference definition of `content` at `position`, a line's start, None when none starts there
    (`deep`: `_link_destination`). A label already defined keeps its first definition."""
    while content.startswith(" ", position):
        position += 1
    label_at = position
    label_length = _link_label_length(content, position)
    if label_length == 0:
        return None
    label = content[position:position + label_length]
    position += label_length
    if position >= len(content) or content[position] != ":":
        return None
    position += 1
    position = _SPNL.match(content, position).end()
    destination_at = position
    destination = _link_destination(content, position, deep)
    if destination is None:
        return None
    dest, after_dest = destination
    before_title = after_dest
    position = _SPNL.match(content, after_dest).end()
    title = ""
    title_end = _link_title_end(content, position) if position != before_title else None
    at_line_end = None
    last = after_dest
    if title_end is not None:
        title = unescape(content[position + 1:title_end - 1])
        end = _SPACE_AT_LINE_END.match(content, title_end)
        if end:
            at_line_end = end.end()
            last = title_end
    if at_line_end is None:
        end = _SPACE_AT_LINE_END.match(content, before_title)
        if end is None:
            return None
        title = ""
        at_line_end = end.end()
    key = normalize_reference(label)
    if key == "":
        return None
    refmap.setdefault(key, (dest, title))
    return Reference(at_line_end, label_at, destination_at, after_dest, dest, last)


@dataclass
class _Piece:
    kind: str
    text: str
    start: int
    end: int
    alive: bool = True


@dataclass
class _Delimiter:
    char: str
    count: int
    original: int
    piece: int
    can_open: bool
    can_close: bool
    previous: "_Delimiter | None" = None
    following: "_Delimiter | None" = None


@dataclass
class _Bracket:
    piece: int
    previous: "_Bracket | None"
    previous_delimiter: _Delimiter | None
    index: int
    image: bool
    bracket_after: bool = False
    images: int = 0
    """How many images inside one another its text holds so far."""


@dataclass(frozen=True)
class InlineLink:
    """An inline link or image: the subject offset of its first character (`[`, or an image's `!`), its destination's
    offsets as written (angle brackets included), the destination as it reads, and the subject offset just after its
    closing `)`."""

    start: int
    destination_start: int
    destination_end: int
    destination: str
    end: int


@dataclass(frozen=True)
class Inline:
    """The reduced inline content: its plain text, the code spans' character ranges in the subject, its inline links
    and images in subject order of their closing bracket, its raw HTML tags as written, and where each link and image
    begins that passes `MAX_DEPTH`, and so is none."""

    plain: str
    code_spans: tuple[tuple[int, int], ...]
    links: tuple[InlineLink, ...] = ()
    html: tuple[str, ...] = ()
    too_deep: tuple[int, ...] = ()


def _plain_of(piece: _Piece) -> str | None:
    """What a parsed piece writes into the plain text, as `_InlineParser.parse` writes it, which keeps its own loop on
    the hot path: a text's or a code span's text, a space for a line break, and nothing (None) for a piece that died
    in the emphasis pass, a raw HTML tag, or any other kind."""
    if not piece.alive:
        return None
    if piece.kind in ("text", "code"):
        return piece.text
    return " " if piece.kind == "break" else None


class _InlineParser:
    def __init__(self, subject: str, refmap: dict[str, tuple[str, str]]):
        self.subject = subject
        self.refmap = refmap
        self.pos = 0
        self.pieces: list[_Piece] = []
        self.delimiters: _Delimiter | None = None
        self.brackets: _Bracket | None = None
        self.code_spans: list[tuple[int, int]] = []
        self.links: list[InlineLink] = []
        self.linked = -1
        """The piece of the last link's `[`: no `[` before it opens a link, since a link holds no other."""
        self.last_ticks: dict[int, int] | None = None
        """Once a run of backticks found no closing one, where the last run of each length starts."""
        self.unclosed: set[str] = set()
        """The closers of raw HTML (`_HTML_SPAN_CLOSE`) that the rest of the subject does not hold."""
        self.marks: list[_Delimiter] = []
        """The delimiter runs that emphasis took marks of: an opener's from its end, a closer's from its start."""
        self.too_deep: list[int] = []

    def _add(self, kind: str, text: str, start: int, end: int) -> int:
        self.pieces.append(_Piece(kind, text, start, end))
        return len(self.pieces) - 1

    def _peek(self) -> str:
        return self.subject[self.pos] if self.pos < len(self.subject) else ""

    def parse(self) -> Inline:
        while self.pos < len(self.subject):
            self._parse_one()
        self._process_emphasis(None)
        for delimiter in self.marks:
            piece = self.pieces[delimiter.piece]
            piece.text = piece.text[:delimiter.count]
            piece.alive = delimiter.count > 0
        out: list[str] = []
        for piece in self.pieces:
            if not piece.alive:
                continue
            if piece.kind in ("text", "code"):
                out.append(piece.text)
            elif piece.kind == "break":
                out.append(" ")
        html = tuple(self.subject[piece.start:piece.end] for piece in self.pieces if piece.kind == "html")
        return Inline("".join(out), tuple(self.code_spans), tuple(self.links), html, tuple(self.too_deep))

    def _parse_one(self) -> None:
        char = self._peek()
        start = self.pos
        if char == "\n":
            self.pos += 1
            last = self.pieces[-1] if self.pieces else None
            if last is not None and last.alive and last.kind == "text" and last.text.endswith(" "):
                last.text = last.text.rstrip(" ")
            self._add("break", "", start, self.pos)
            self.pos = _INITIAL_SPACE.match(self.subject, self.pos).end()
        elif char == "\\":
            self.pos += 1
            following = self._peek()
            if following == "\n":
                self.pos += 1
                self._add("break", "", start, self.pos)
                self.pos = _INITIAL_SPACE.match(self.subject, self.pos).end()
            elif following in _ESCAPABLE and following != "":
                self.pos += 1
                self._add("text", following, start, self.pos)
            else:
                self._add("text", "\\", start, self.pos)
        elif char == "`":
            self._parse_backticks()
        elif char in "*_":
            self._handle_delimiter(char)
        elif char == "[":
            self.pos += 1
            self._add_bracket(self._add("text", "[", start, self.pos), start, False)
        elif char == "!":
            self.pos += 1
            if self._peek() == "[":
                self.pos += 1
                self._add_bracket(self._add("text", "![", start, self.pos), start + 1, True)
            else:
                self._add("text", "!", start, self.pos)
        elif char == "]":
            self._parse_close_bracket()
        elif char == "<":
            self._parse_angle()
        elif char == "&":
            match = _ENTITY.match(self.subject, self.pos)
            if match:
                self.pos = match.end()
                self._add("text", decode_entity(match.group(0)), start, self.pos)
            else:
                self.pos += 1
                self._add("text", "&", start, self.pos)
        else:
            match = _MAIN.match(self.subject, self.pos)
            self.pos = match.end()
            self._add("text", match.group(0), start, self.pos)

    def _parse_backticks(self) -> None:
        start = self.pos
        ticks = _TICKS.match(self.subject, self.pos).group(0)
        after_open = self.pos + len(ticks)
        search = after_open
        seen: dict[int, int] = {}
        while True:
            possible = self.last_ticks is None or self.last_ticks.get(len(ticks), -1) >= after_open
            match = _TICKS.search(self.subject, search) if possible else None
            if match is None:
                if self.last_ticks is None:
                    self.last_ticks = seen
                self.pos = after_open
                self._add("text", ticks, start, self.pos)
                return
            if match.group(0) == ticks:
                content = self.subject[after_open:match.start()].replace("\n", " ")
                if len(content) > 0 and content.strip(" ") != "" and content[0] == " " and content[-1] == " ":
                    content = content[1:-1]
                self.pos = match.end()
                self._add("code", content, start, self.pos)
                self.code_spans.append((start, self.pos))
                return
            seen[len(match.group(0))] = match.start()
            search = match.end()

    def _parse_angle(self) -> None:
        start = self.pos
        for pattern, kind in ((_AUTOLINK, "auto"), (_EMAIL_AUTOLINK, "auto"), (_HTML_TAG, "html")):
            match = pattern.match(self.subject, self.pos)
            if match:
                self.pos = match.end()
                text = match.group(0)[1:-1] if kind == "auto" else ""
                self._add("text" if kind == "auto" else "html", text, start, self.pos)
                return
        match = _HTML_SPAN.match(self.subject, self.pos)
        if match:
            closer, skipped = _HTML_SPAN_CLOSE[match.lastindex - 1]
            end = -1 if closer in self.unclosed else self.subject.find(closer, start + skipped)
            if end >= 0:
                self.pos = end + len(closer)
                self._add("html", "", start, self.pos)
                return
            self.unclosed.add(closer)
        self.pos += 1
        self._add("text", "<", start, self.pos)

    def _scan_delims(self, char: str) -> tuple[int, bool, bool]:
        start = self.pos
        count = 0
        while self._peek() == char:
            count += 1
            self.pos += 1
        before = self.subject[start - 1] if start > 0 else "\n"
        after = self._peek() or "\n"
        after_space = _is_unicode_whitespace(after)
        after_punct = _is_punctuation(after)
        before_space = _is_unicode_whitespace(before)
        before_punct = _is_punctuation(before)
        left = not after_space and (not after_punct or before_space or before_punct)
        right = not before_space and (not before_punct or after_space or after_punct)
        if char == "_":
            can_open = left and (not right or before_punct)
            can_close = right and (not left or after_punct)
        else:
            can_open, can_close = left, right
        self.pos = start
        return count, can_open, can_close

    def _handle_delimiter(self, char: str) -> None:
        count, can_open, can_close = self._scan_delims(char)
        start = self.pos
        self.pos += count
        index = self._add("text", self.subject[start:self.pos], start, self.pos)
        if can_open or can_close:
            delimiter = _Delimiter(char, count, count, index, can_open, can_close, previous=self.delimiters)
            if self.delimiters is not None:
                self.delimiters.following = delimiter
            self.delimiters = delimiter

    def _remove_delimiter(self, delimiter: _Delimiter) -> None:
        if delimiter.previous is not None:
            delimiter.previous.following = delimiter.following
        if delimiter.following is not None:
            delimiter.following.previous = delimiter.previous
        else:
            self.delimiters = delimiter.previous

    def _process_emphasis(self, stack_bottom: _Delimiter | None) -> None:
        if self.delimiters is stack_bottom:
            return  # A link whose text holds no delimiter: the runs before it are not walked.
        openers_bottom: dict[tuple[str, int], int] = {}
        closer = self.delimiters
        while closer is not None and closer.previous is not stack_bottom:
            closer = closer.previous
        while closer is not None:
            if not closer.can_close:
                closer = closer.following
                continue
            bottom_key = (closer.char, (3 if closer.can_open else 0) + closer.original % 3)
            opener = closer.previous
            found = False
            bottom = openers_bottom.get(bottom_key, -1)
            while opener is not None and opener is not stack_bottom and opener.piece > bottom:
                odd = ((closer.can_open or opener.can_close) and closer.original % 3 != 0
                       and (opener.original + closer.original) % 3 == 0)
                if opener.char == closer.char and opener.can_open and not odd:
                    found = True
                    break
                opener = opener.previous
            old_closer = closer
            if not found:
                closer = closer.following
            else:
                use = 2 if closer.count >= 2 and opener.count >= 2 else 1
                for delimiter in (opener, closer):
                    if delimiter.count == delimiter.original:
                        self.marks.append(delimiter)
                    delimiter.count -= use
                if opener.following is not closer:
                    opener.following = closer
                    closer.previous = opener
                if opener.count == 0:
                    self._remove_delimiter(opener)
                if closer.count == 0:
                    following = closer.following
                    self._remove_delimiter(closer)
                    closer = following
            if not found:
                openers_bottom[bottom_key] = old_closer.previous.piece if old_closer.previous is not None else -1
                if not old_closer.can_open:
                    self._remove_delimiter(old_closer)
        while self.delimiters is not None and self.delimiters is not stack_bottom:
            self._remove_delimiter(self.delimiters)

    def _add_bracket(self, piece: int, index: int, image: bool) -> None:
        if self.brackets is not None:
            self.brackets.bracket_after = True
        self.brackets = _Bracket(piece, self.brackets, self.delimiters, index, image)

    def _spnl(self) -> None:
        self.pos = _SPNL.match(self.subject, self.pos).end()

    def _pop_bracket(self, images: int) -> None:
        """Drop the last bracket, whose text, itself included, holds `images` images inside one another."""
        self.brackets = self.brackets.previous
        if self.brackets is not None:
            self.brackets.images = max(self.brackets.images, images)

    def _parse_close_bracket(self) -> None:
        start = self.pos
        self.pos += 1
        opener = self.brackets
        if opener is None:
            self._add("text", "]", start, self.pos)
            return
        if not opener.image and opener.piece < self.linked:
            self._add("text", "]", start, self.pos)
            self._pop_bracket(opener.images)
            return
        matched = False
        saved = self.pos
        written: InlineLink | None = None
        begins = self.pieces[opener.piece].start
        if self._peek() == "(":
            self.pos += 1
            self._spnl()
            destination_at = self.pos
            deep: list[int] = []
            destination = _link_destination(self.subject, self.pos, deep)
            self.too_deep += [begins for _ in deep]
            if destination is not None:
                self.pos = destination[1]
                before_title = self.pos
                self._spnl()
                if self.pos != before_title:
                    self.pos = _link_title_end(self.subject, self.pos) or self.pos
                self._spnl()
                if self._peek() == ")":
                    self.pos += 1
                    matched = True
                    written = InlineLink(begins, destination_at, destination[1],
                                         destination[0], self.pos)
            if not matched:
                self.pos = saved
        if not matched:
            before_label = self.pos
            length = _link_label_length(self.subject, self.pos)
            label = None
            if length > 2:
                label = self.subject[before_label:before_label + length]
            elif not opener.bracket_after:
                label = self.subject[opener.index:start + 1]
            self.pos = saved if length == 0 else before_label + length
            matched = label is not None and normalize_reference(label) in self.refmap
        if matched and opener.image and opener.images == MAX_DEPTH:
            self.too_deep.append(begins)
            matched = False
        if matched:
            if written is not None:
                self.links.append(written)
            self._process_emphasis(opener.previous_delimiter)
            self._pop_bracket(opener.images + opener.image)
            self.pieces[opener.piece].alive = False
            if not opener.image:
                self.linked = opener.piece
            return
        self._pop_bracket(opener.images)
        self.pos = start + 1
        self._add("text", "]", start, self.pos)



@dataclass(frozen=True)
class WrittenLink:
    """A link of a markdown file outside code (an inline link, an image, a reference definition): the source line and
    character offset of its first character, where its destination is written (a line and a character range, angle
    brackets included), the destination as it reads, and the source line and character offset just after its last
    character (an inline link's closing `)`; a reference definition's title, or its destination when it has none)."""

    line: int
    column: int
    destination_line: int
    destination_start: int
    destination_end: int
    destination: str
    end_line: int
    end_column: int


def written_links(document: Document, deep: list[int] | None = None) -> list[WrittenLink]:
    """Every link of a parsed document outside code, in source order: each paragraph's, heading's and table cell's
    inline links and images (a cell parsed on its own, as GFM splits cells first), and every reference definition. The
    line where each inline link and image begins that passes `MAX_DEPTH` is added to `deep`."""
    out: list[WrittenLink] = []

    def paragraph(block: Block) -> None:
        starts = _line_starts(block.lines)

        def at(position: int) -> tuple[int, int]:
            return _source_position(block.lines, starts, position)

        read = inline("\n".join(line.text for line in block.lines), document.refmap)
        if deep is not None:
            deep.extend(at(position)[0] for position in read.too_deep)
        for link in read.links:
            line, start = at(link.destination_start)
            out.append(WrittenLink(*at(link.start), line, start, start + link.destination_end - link.destination_start,
                                   link.destination, *at(link.end)))

    def table(block: Block) -> None:
        for content in block.lines:
            for cell in split_row(content.text):
                read = inline(cell.text, document.refmap)
                if deep is not None:
                    deep.extend(content.line for _ in read.too_deep)
                for link in read.links:
                    start = content.column + cell.offsets[link.destination_start]
                    end = content.column + cell.offsets[link.destination_end - 1] + 1
                    out.append(WrittenLink(content.line, content.column + cell.offsets[link.start], content.line, start,
                                           end, link.destination, content.line,
                                           content.column + cell.offsets[link.end - 1] + 1))

    def visit(block: Block) -> None:
        if block.kind in ("code_block", "html_block"):
            return
        if block.kind in ("paragraph", "heading") and block.lines:
            paragraph(block)
        if block.kind == "table":
            table(block)
        for child in block.children:
            visit(child)

    visit(document.root)
    out.extend(document.definitions)
    return sorted(out, key=lambda link: (link.line, link.column))

MASK = "\0"


def masked_form(data: bytes) -> bytes | None:
    """The masked form of a blob: its canonical form with every link destination `written_links` reads (the
    document parsed with the table extension) replaced by one NUL byte, the destination's whole written range,
    angle brackets included, an empty one too. None for a blob that is not valid UTF-8 or that holds a NUL byte; a
    blob holding neither `](` nor `]:` holds no destination and is its canonical form, without a parse."""
    canonical = canonical_body(data)
    if b"\0" in canonical:
        return None
    try:
        canonical.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if b"](" not in canonical and b"]:" not in canonical:
        return canonical
    lines = {line.number: line for line in split_lines(canonical)}
    out = []
    position = 0
    number = read = at = 0
    for link in sorted(written_links(parse(canonical, tables=True)),
                       key=lambda link: (link.destination_line, link.destination_start)):
        line = lines[link.destination_line]
        if line.number != number:
            number, read, at = line.number, 0, line.start
        start = at + len(line.text[read:link.destination_start].encode("utf-8"))
        read = link.destination_end
        at = start + len(line.text[link.destination_start:read].encode("utf-8"))
        out += [canonical[position:start], MASK.encode("ascii")]
        position = at
    out.append(canonical[position:])
    return b"".join(out)


def inline(subject: str, refmap: dict[str, tuple[str, str]]) -> Inline:
    """Parse `subject` (a paragraph's or heading's content, already trimmed) into its plain text."""
    return _InlineParser(subject, refmap).parse()


def plain_text(subject: str, refmap: dict[str, tuple[str, str]]) -> str:
    return inline(subject.strip(" \t\n"), refmap).plain


def plain_text_sources(subject: str, refmap: dict[str, tuple[str, str]]) -> tuple[str, tuple[int, ...]]:
    """`plain_text(subject, refmap)`, and for each of its characters the index in `subject` of the character it is read
    from: that character where the construct writes its text as it stands (plain text, a code span's content, an
    escaped character), else the construct's first character (an entity reference, a code span whose line ending reads
    as a space, a line break). So a part of the plain text is located where it is written."""
    trimmed = subject.strip(" \t\n")
    lead = len(subject) - len(subject.lstrip(" \t\n"))
    parser = _InlineParser(trimmed, refmap)
    plain = parser.parse().plain
    sources: list[int] = []
    for piece in parser.pieces:
        written = _plain_of(piece)
        if not written:
            continue
        at = trimmed.find(written, piece.start, piece.end)
        sources.extend(lead + (at + index if at >= 0 else piece.start) for index in range(len(written)))
    return plain, tuple(sources)
