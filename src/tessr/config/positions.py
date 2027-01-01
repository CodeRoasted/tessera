"""Where a TOML document writes each of its string values (ADR-23.2.6): a registry's `title` and `names` declare its
global entry, and a finding about one of them is located at the line of `.tessera/registries.toml` that holds it.

`string_positions` reads a document that parses as TOML (the configuration is validated first) and maps the key path
of every string value, an array's element by its index, to where its content is written: the 1-based line and the
0-based character offset in that line of its first character, and the 1-based line and the 0-based character offset
in that line past its last character. Every form of TOML key and table is followed: a table header, an array of tables (each element by its index),
a dotted key, an inline table and an array, nested in any way."""

from __future__ import annotations

import re
from functools import lru_cache

from ..foundation import deal

Path = tuple[str | int, ...]
Position = tuple[int, int, int, int]

_BARE = re.compile(r"[A-Za-z0-9_-]+")
_ESCAPE = re.compile(r'\\(?:u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)', re.S)
_SIMPLE_ESCAPES = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\", "e": "\x1b"}


class _Reader:
    """A cursor over the document's text that knows the line and the character offset in that line of where it
    stands."""

    def __init__(self, text: str):
        self.text = text
        self.at = 0
        self.line_starts = [0] + [match.end() for match in re.finditer("\n", text)]
        self.found: dict[Path, Position] = {}
        self.keys: dict[Path, int] = {}

    def key_at(self, table: Path, parts: Path, at: int) -> None:
        """Record the line of the key `parts` of `table`, written at the offset `at`, and of each table it opens."""
        line = self.where(at)[0]
        for length in range(1, len(parts) + 1):
            self.keys.setdefault(table + parts[:length], line)

    def where(self, at: int) -> tuple[int, int]:
        low, high = 0, len(self.line_starts) - 1
        while low < high:
            middle = (low + high + 1) // 2
            if self.line_starts[middle] <= at:
                low = middle
            else:
                high = middle - 1
        return low + 1, at - self.line_starts[low]

    def peek(self, count: int = 1) -> str:
        return self.text[self.at:self.at + count]

    def blank(self, newlines: bool) -> None:
        """Skip spaces and tabs, comments, and, when `newlines`, line endings."""
        while self.at < len(self.text):
            char = self.text[self.at]
            if char in " \t" or newlines and char in "\r\n":
                self.at += 1
            elif char == "#":
                end = self.text.find("\n", self.at)
                self.at = len(self.text) if end < 0 else end
            else:
                return

    def string(self) -> tuple[str, int, int]:
        """The string that starts here, its value and the offsets of its content (from past its opening quotes to
        its closing ones)."""
        for quote, raw in (('"""', False), ("'''", True), ('"', False), ("'", True)):
            if self.text.startswith(quote, self.at):
                break
        start = self.at + len(quote)
        end = self.text.find(quote, start)
        if len(quote) == 3:
            while not raw and _escaped(self.text, end):
                end = self.text.find(quote, end + 1)
            while self.text.startswith(quote[0], end + 3) and end + 3 < len(self.text):
                end += 1
        else:
            while not raw and _escaped(self.text, end):
                end = self.text.find(quote, end + 1)
        self.at = end + len(quote)
        content = self.text[start:end]
        if len(quote) == 3 and content.startswith(("\r\n", "\n")):
            content = content[2:] if content.startswith("\r\n") else content[1:]
            start += 2 if self.text.startswith("\r\n", start) else 1
        return (content if raw else _unescaped(content, len(quote) == 3)), start, end

    def key(self) -> list[str]:
        parts = []
        while True:
            self.blank(False)
            if self.peek() in ('"', "'"):
                parts.append(self.string()[0])
            else:
                match = _BARE.match(self.text, self.at)
                parts.append(match.group(0))
                self.at = match.end()
            self.blank(False)
            if self.peek() != ".":
                return parts
            self.at += 1

    def value(self, path: Path) -> None:
        """A value written at `path`: a string is recorded, an array's and an inline table's members by their own
        paths, any other scalar skipped."""
        char = self.peek()
        if char in ('"', "'"):
            _, start, end = self.string()
            self.found[path] = (*self.where(start), *self.where(end))
        elif char == "[":
            self.at += 1
            index = 0
            while True:
                self.blank(True)
                if self.peek() == "]":
                    self.at += 1
                    return
                self.value(path + (index,))
                index += 1
                self.blank(True)
                if self.peek() == ",":
                    self.at += 1
        elif char == "{":
            self.at += 1
            while True:
                self.blank(False)
                if self.peek() == "}":
                    self.at += 1
                    return
                self.pair(path)
                self.blank(False)
                if self.peek() == ",":
                    self.at += 1
        else:
            while self.at < len(self.text) and self.text[self.at] not in ",]}#\r\n":
                self.at += 1

    def pair(self, table: Path) -> None:
        at = self.at
        parts = self.key()
        self.key_at(table, tuple(parts), at)
        self.blank(False)
        self.at += 1
        self.blank(False)
        self.value(table + tuple(parts))


def _escaped(text: str, at: int) -> bool:
    """Whether the quote at `at` is escaped: an odd run of backslashes stands before it."""
    count = 0
    while at - count - 1 >= 0 and text[at - count - 1] == "\\":
        count += 1
    return count % 2 == 1


def _unescaped(content: str, multiline: bool) -> str:
    if multiline:
        content = re.sub(r"\\[ \t]*\r?\n[ \t\r\n]*", "", content)

    def one(match: re.Match[str]) -> str:
        escape = match.group(0)[1:]
        if escape[0] in "uU":
            return chr(int(escape[1:], 16))
        return _SIMPLE_ESCAPES.get(escape, escape)
    return _ESCAPE.sub(one, content)


def _within(named: Path, arrays: dict[Path, int]) -> Path:
    """A header's key path with the index of the latest element of every array of tables it reaches through."""
    out: Path = ()
    for part in named:
        out += (part,)
        if out in arrays and out != named:
            out += (arrays[out],)
    return out


def string_positions(data: bytes) -> dict[Path, Position]:
    """Where `data`, a document that parses as TOML, writes each of its string values (the module's docstring)."""
    return _read(data).found


@deal.post(lambda result: result >= 1, message="a line of the document")
def key_line(data: bytes, path: Path, item: str | None = None) -> int:
    """The line of `data`, a document that parses as TOML, that writes `item` in the list at the key `path`; for no item,
    that writes this key, or, where the document holds none, the nearest table that would; its first line for none."""
    read = _read(data)
    if item is not None:
        text = read.text.split("\n")
        for at, (line, start, last, end) in read.found.items():
            if at[:-1] == path and (line != last or _unescaped(text[line - 1][start:end], False) == item
                                    or text[line - 1][start:end] == item):
                return line
    return next((read.keys[path[:length]] for length in range(len(path), 0, -1) if path[:length] in read.keys), 1)


@lru_cache(maxsize=16)
def _read(data: bytes) -> _Reader:
    reader = _Reader(data.decode("utf-8"))
    table: Path = ()
    arrays: dict[Path, int] = {}
    while True:
        reader.blank(True)
        if reader.at >= len(reader.text):
            return reader
        at = reader.at
        if reader.text.startswith("[[", reader.at):
            reader.at += 2
            named = _within(tuple(reader.key()), arrays)
            reader.at += 2
            arrays[named] = arrays.get(named, -1) + 1
            table = named + (arrays[named],)
            reader.key_at((), table, at)
        elif reader.peek() == "[":
            reader.at += 1
            table = _within(tuple(reader.key()), arrays)
            reader.key_at((), table, at)
            reader.at += 1
        else:
            reader.pair(table)
