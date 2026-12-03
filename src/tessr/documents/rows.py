"""File registries (UG-12.5): a registry contained in one markdown file, its entries the
rows of that file, found by the mandatory declared row form.

- **Heading rows** (`on = "heading"`, UG-12.5): every top-level heading of `level` opens a row that runs to
  the next heading of the same or a lower level; a numbered row's plain heading text matches `syntax`
  anchored at its start (`{id}` is `<PREFIX>-<n>`, `{title}` one or more characters, the whole text when
  the syntax holds a title); any other row is unnumbered, keyed by the slug of its plain text.
- **Table rows** (`on = "table"`, UG-12.1): every body row of a top-level table whose header holds exactly one
  cell equal to `column`; its key cell's plain text is an id (`key = "id"`) or the row's term (`key =
  "text"`), the row's range is its own line, its fields are its cells paired with their headers.

The file is read as CommonMark 0.31.2 with the GitHub table extension (`markdown.parse(..., tables=True)`),
and so is the content of a heading row read in the registry's document form (`forms.node_table` with `row=True`): a
row is read as its own bytes, so a link reference definition outside the row does not apply inside it. A row key is
the ledger locator `#<key>`; refusals are `E-FORM-ROWS`, located at `<path>:<line>:<col>`."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..foundation.slug import slug
from .forms import FormError
from .markdown import (Block, SourceLine, TopHeadings, cells_under, parse, plain_text, split_lines, table_rows,
                       top_headings)

ID_FIELD = "{id}"
TITLE_FIELD = "{title}"
DEFAULT_ROW_SYNTAX = "{id} — {title}"
LOCATOR_MARK = "#"
HEADING = "heading"
TABLE = "table"
ID_KEY = "id"
TEXT_KEY = "text"


@dataclass(frozen=True)
class RowForm:
    """A file registry's declared row form (`registries.<key>.rows`, UG-15.3)."""

    on: str
    level: int = 0
    syntax: str = DEFAULT_ROW_SYNTAX
    column: str = ""
    key: str = ""
    title_column: str | None = None

    def key_text(self) -> str:
        """What a row table depends on besides the file's bytes, the prefixes and the slug policy: the Row form's
        declaration alone, never a version (ADR-6.2)."""
        return f"{self.on};{self.level};{self.syntax!r};{self.column!r};{self.key};{self.title_column!r}"


def syntax_fields(syntax: str) -> list[str] | None:
    """The tokens of a row syntax: literals, then `{id}` and `{title}` as themselves; None when the syntax is
    not acceptable: exactly one `{id}`, at most one `{title}` and only after it, `{{` and `}}` literal
    braces, no other brace (format `tessera-row-syntax`)."""
    tokens: list[str] = []
    literal: list[str] = []
    index = 0
    while index < len(syntax):
        if syntax.startswith("{{", index) or syntax.startswith("}}", index):
            literal.append(syntax[index])
            index += 2
            continue
        field_name = next((name for name in (ID_FIELD, TITLE_FIELD) if syntax.startswith(name, index)), None)
        if field_name is not None:
            if literal:
                tokens.append("".join(literal))
                literal = []
            tokens.append(field_name)
            index += len(field_name)
            continue
        if syntax[index] in "{}":
            return None
        literal.append(syntax[index])
        index += 1
    if literal:
        tokens.append("".join(literal))
    ids = [position for position, token in enumerate(tokens) if token == ID_FIELD]
    titles = [position for position, token in enumerate(tokens) if token == TITLE_FIELD]
    if len(ids) != 1 or len(titles) > 1 or (titles and titles[0] < ids[0]):
        return None
    return tokens


def render_syntax(syntax: str, entry_id: str, title: str) -> str:
    return "".join(entry_id if token == ID_FIELD else title if token == TITLE_FIELD else token
                   for token in syntax_fields(syntax))


def _own_ids(prefixes: tuple[str, ...]) -> str:
    """An id of the registry: one of its prefixes (its declared prefix, then its former ones), a dash and a number
    without leading zero."""
    return rf"{_alternatives(prefixes)}-[1-9][0-9]*"


def _alternatives(prefixes: tuple[str, ...]) -> str:
    """A group matching any of `prefixes`, the longest first."""
    alternatives = "|".join(re.escape(prefix) for prefix in sorted(set(prefixes), key=lambda p: (-len(p), p)))
    return rf"(?:{alternatives})"


def _syntax_pattern(syntax: str, prefixes: tuple[str, ...], draft: bool = False) -> re.Pattern[str]:
    """The heading syntax as a pattern: its id a final id, or with `draft` a Provisional id, of one of `prefixes` (the
    declared prefix, then the former ones, ADR-2.2)."""
    tokens = syntax_fields(syntax)
    parts = []
    number = r"draft-[0-9a-f]{6}-[1-9][0-9]*"
    for token in tokens:
        if token == ID_FIELD:
            parts.append(rf"(?P<id>{_alternatives(prefixes)}-{number})" if draft else rf"(?P<id>{_own_ids(prefixes)})")
        elif token == TITLE_FIELD:
            parts.append(r"(?P<title>.+)")
        else:
            parts.append(re.escape(token))
    body = "".join(parts)
    if TITLE_FIELD in tokens:
        return re.compile(body + r"\Z", re.DOTALL)
    if tokens[-1] == ID_FIELD:
        body += r"(?![A-Za-z0-9_])"
    return re.compile(body, re.DOTALL)


def draft_heading(form: RowForm, prefixes: tuple[str, ...], text: str) -> tuple[str, str] | None:
    """The Provisional id and the title a heading row's plain text states under the row syntax (UG-3), its id in one
    of `prefixes` (a registry's declared prefix, then its former ones), None when it states none."""
    match = _syntax_pattern(form.syntax, prefixes, draft=True).match(text)
    if match is None:
        return None
    return match.group("id"), match.group("title") if "title" in match.groupdict() else ""


def _id_pattern(prefixes: list[str]) -> re.Pattern[str] | None:
    if not prefixes:
        return None
    alternatives = "|".join(re.escape(prefix) for prefix in sorted(prefixes, key=lambda p: (-len(p), p)))
    return re.compile(rf"(?:{alternatives})-[1-9][0-9]*(?![A-Za-z0-9_])")


# -- the rows of a file --------------------------------------------------------------------------------

@dataclass(frozen=True)
class FileRow:
    """One row: its key, its number when numbered, its title (the plain heading text after the id, or the
    key cell's plain text under `key = "text"`, or the title column's), its range (A17 for a heading row,
    its own line for a table row), where its key is written, a table row's fields (the hover card's, UG-5.1), the
    1-based column just after a table row's key cell content, less the spaces around it, and the 1-based line of
    the header row of the table that holds a table row, its delimiter row the next (UG-4; both None for a heading
    row)."""

    key: str
    number: int | None
    title: str
    line: int
    last_line: int
    start: int
    end: int
    key_line: int
    key_column: int
    kind: str
    fields: tuple[tuple[str, str], ...] = ()
    key_end: int | None = None
    header_line: int | None = None

    @property
    def locator(self) -> str:
        return LOCATOR_MARK + self.key


@dataclass(frozen=True)
class RowTable:
    """Every row of a file in file order, the rows repeating an earlier row's key, and the refusals; immutable, so
    the engine's record cache shares one table between requests (AC-197)."""

    rows: tuple[FileRow, ...]
    duplicates: tuple[FileRow, ...]
    errors: tuple[FormError, ...]
    tables: int = 0

    def find(self, key: str) -> FileRow | None:
        return next((row for row in self.rows if row.key == key), None)

    def keys(self) -> list[str]:
        return [row.key for row in self.rows]


def _rows_error(line: int, column: int, message: str, expected: str, found: str, next_action: str) -> FormError:
    return FormError("E-FORM-ROWS", line, column, message, expected, found, next_action)


def _heading_position(block: Block) -> tuple[int, int, str]:
    first = block.lines[0] if block.lines else None
    if first is None:
        return block.start_line, 1, ""
    leading = len(first.text) - len(first.text.lstrip(" \t"))
    return first.line, first.column + leading + 1, block.text().strip(" \t")


def read_rows(data: bytes | None, form: RowForm, prefix: str, other_prefixes: list[str], slugs: str,
              former: tuple[str, ...] = ()) -> RowTable:
    """The rows of a file registry's file under its row form; an absent file holds no row. A row id written in one of
    the registry's `former` prefixes (ADR-1.2) numbers its row as one in its prefix, keyed by the id as written.
    Heading rows are read from the file's top-level headings (`top_headings`), which reads no segment of the file an
    earlier version already held, so a history of the file's versions is read about once."""
    if data is None:
        return RowTable((), (), ())
    others = _id_pattern(other_prefixes)
    prefixes = (prefix, *former)
    table = (_heading_rows(top_headings(data), data, form, prefixes, others, slugs) if form.on == HEADING
             else _table_rows(parse(data, tables=True), form, prefixes, others, slugs))
    seen: dict[str, FileRow] = {}
    unique: list[FileRow] = []
    duplicates: list[FileRow] = []
    errors = list(table.errors)
    for row in table.rows:
        if row.key in seen:
            duplicates.append(row)
            errors.append(_rows_error(row.key_line, row.key_column, "two rows have one key",
                                            "a key unique in the file",
                                            f"key {row.key}, also the row at line {seen[row.key].line}",
                                            "change one of the two rows so that every key is unique"))
        else:
            seen[row.key] = row
            unique.append(row)
    errors.sort(key=lambda error: (error.line, error.column))
    return RowTable(tuple(unique), tuple(duplicates), tuple(errors), table.tables)


def _last_line(source: list[SourceLine], first: int, end: int) -> int:
    while end > first and source[end - 1].blank:
        end -= 1
    return end


def _heading_rows(document: TopHeadings, data: bytes, form: RowForm, prefixes: tuple[str, ...],
                  others: re.Pattern[str] | None, slugs: str) -> RowTable:
    """Heading rows; a row's key and title are read within its own bytes (UG-12.5, ruled after items 1-2), so
    a link reference definition outside the row does not apply inside it. Those definitions are read, by a parse of
    the row's bytes, only for a heading holding a `[`: a heading with none opens no link, so no definition applies."""
    pattern = _syntax_pattern(form.syntax, prefixes)
    headings = document.headings
    errors: list[FormError] = []
    opened: list[tuple[Block, str, int, int]] = []
    boundaries: list[int] = []
    started = False
    for block in headings:
        line, column, raw = _heading_position(block)
        if block.level == form.level:
            started = True
            opened.append((block, raw, line, column))
            boundaries.append(block.start_line)
        elif block.level < form.level and started:
            boundaries.append(block.start_line)
            errors.append(_rows_error(line, column, "a heading of a lower level after the first row ends a row "
                                      "without opening one", f"after the first row, headings of level {form.level} "
                                      "or deeper", f"a level-{block.level} heading",
                                      f"make it a level-{form.level} row heading, or a deeper heading inside a row"))
    rows: list[FileRow] = []
    for block, raw, line, column in opened:
        later = [start for start in boundaries if start > block.start_line]
        end = later[0] - 1 if later else len(document.source)
        last = _last_line(document.source, block.start_line, end)
        start, stop = document.source[block.start_line - 1].start, document.source[last - 1].end_with_newline
        text = plain_text(raw, parse(data[start:stop]).refmap if "[" in raw else {})
        match = pattern.match(text)
        if match is not None:
            number = int(match.group("id").rsplit("-", 1)[1])
            title = match.group("title") if "title" in pattern.groupindex else ""
            key = match.group("id")
        elif others is not None and others.match(text):
            errors.append(_rows_error(line, column, "a row heading starts with another registry's id",
                                      f"a row of registry prefix {prefixes[0]}", others.match(text).group(0),
                                      "move the row to its own registry, or reword the heading"))
            continue
        else:
            number, title, key = None, text, slug(text, slugs)
        rows.append(FileRow(key, number, title, block.start_line, last, start, stop, line, column, HEADING))
    return RowTable(tuple(rows), (), tuple(errors))


def _table_rows(document, form: RowForm, prefixes: tuple[str, ...], others: re.Pattern[str] | None,
                slugs: str) -> RowTable:
    own = re.compile(rf"{_own_ids(prefixes)}\Z")
    errors: list[FormError] = []
    rows: list[FileRow] = []
    tables = 0
    for block in document.root.children:
        if block.kind != "table":
            continue
        header, body = table_rows(block)
        names = [plain_text(cell.text, {}) for cell in header]
        if names.count(form.column) != 1:
            continue
        tables += 1
        key_index = names.index(form.column)
        title_index = names.index(form.title_column) if form.title_column in names else None
        for content, written in body:
            cells = cells_under(header, written)
            values = [plain_text(cell.text, {}) if cell is not None else "" for cell in cells]
            cell = cells[key_index]
            column = content.column + (cell.start if cell is not None else len(content.text)) + 1
            text = values[key_index]
            source = document.source[content.line - 1]
            if text == "":
                errors.append(_rows_error(content.line, column, "the key cell is empty",
                                          f"a non-empty cell under column {form.column}", "an empty cell",
                                          "write the row's key in the cell, or remove the row"))
                continue
            number = None
            if form.key == ID_KEY and own.match(text):
                number, key = int(text.rsplit("-", 1)[1]), text
                title = values[title_index] if title_index is not None else ""
            elif form.key == ID_KEY and others is not None and others.fullmatch(text):
                errors.append(_rows_error(content.line, column, "a key cell holds another registry's id",
                                          f"an id of prefix {prefixes[0]}, or a text key", text,
                                          "move the row to its own registry's file, or correct the id"))
                continue
            elif form.key == ID_KEY:
                key = slug(text, slugs)
                title = values[title_index] if title_index is not None else text
            else:
                key, title = slug(text, slugs), text
            fields = tuple(zip(names, values))
            rows.append(FileRow(key, number, title, content.line, content.line, source.start, source.end_with_newline,
                                content.line, column, TABLE, fields, content.column + cell.end + 1,
                                block.lines[0].line))
    return RowTable(tuple(rows), (), tuple(errors), tables)


# -- what a mint writes ----------------------------------------------------------------------------------

def heading_row_bytes(form: RowForm, entry_id: str, title: str) -> bytes:
    return ("#" * form.level + " " + render_syntax(form.syntax, entry_id, title) + "\n").encode("utf-8")


def table_header(data: bytes, form: RowForm) -> tuple[list[str], int] | None:
    """The header of the last row table of the file and the line after which a mint inserts (its last body
    row, or its delimiter row when it has none); None when the file holds no row table."""
    document = parse(data, tables=True)
    found = None
    for block in document.root.children:
        if block.kind != "table":
            continue
        header, _ = table_rows(block)
        names = [plain_text(cell.text, {}) for cell in header]
        if names.count(form.column) == 1:
            found = (names, block.lines[-1].line)
    return found


def table_row_bytes(form: RowForm, names: list[str], entry_id: str, title: str, terminator: bytes = b"\n") -> bytes:
    written = title.replace("|", "\\|")
    cells = []
    for name in names:
        if name == form.column:
            cells.append(entry_id if form.key == ID_KEY else written)
        elif form.title_column is not None and name == form.title_column:
            cells.append(written)
        else:
            cells.append("")
    return ("| " + " | ".join(cells) + " |").encode("utf-8") + terminator


def insert_after_line(data: bytes, line: int, row: bytes) -> bytes:
    """`data` with `row` inserted after source line `line` (its terminator added when the line has none)."""
    source = split_lines(data)[line - 1]
    head = data[:source.end_with_newline]
    if source.end_with_newline == source.end:
        head += b"\n"
    return head + row + data[source.end_with_newline:]


def line_terminator(data: bytes, line: int) -> bytes:
    source = split_lines(data)[line - 1]
    return data[source.end:source.end_with_newline] or b"\n"


def row_text_key(title: str, slugs: str) -> str:
    """The key a minted row of a `key = "text"` table has: the slug of its title as written in its cell."""
    return slug(plain_text(title.replace("|", "\\|"), {}), slugs)


# -- addresses inside a row ----------------------------------------------------------------------------

def row_slice(data: bytes, row: FileRow) -> bytes:
    return data[row.start:row.end]
