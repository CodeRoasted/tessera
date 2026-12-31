"""Name citations (ADR-23.2.1, ADR-23.2.3, ADR-23.2.8): where a declared name, written in markdown prose,
cites its entry, by rules N1 to N8; the names record that keeps one blob's name citations; and the preview a
declaration prints before it binds.

- **The name scope** of a markdown file is its scope record (`citations.scope_key`), written by the address scan's
  one parse of the blob: its lines out of scope (the front matter, code blocks, HTML blocks and block quotes), per
  line the excluded character ranges (code spans and link destinations), and the lines whose ending a multi-word
  name may cross (N6). A name scan that finds no scope record parses the blob once and writes it. A file read whole
  (any other file) holds no name citation.
- **The claimed spans** (N1) are read from the address scan's record of the same blob and prefixes: its citations,
  its reported zero-padded lookalikes and its exempt ones. The name scan never runs the address lexer.
- **The matcher** (`Matcher`): every name compiled into one pattern, a prefix tree whose node tries its longer
  continuation first, each space of a name standing for one or more spaces or tabs, or one line ending with the
  spaces and tabs around it (N6); the code points before and after a match are read for N2 (no word character), N3
  (no `-` and an ASCII digit after) and N4 (no `/` or `\\` either side, no `.` and a word character after). A match
  that overlaps a claimed span or an excluded range is refused as N2 to N4 refuse one, and the next shorter name at
  its position is tried (N7). Code points are compared exactly (N5).
- **The names record** (`names`) holds one markdown blob's name citations, keyed by the blob, the prefixes and the
  name set's digest, under the build's directory (ADR-6.2): a declaration change misses the names records alone.
- **The table's name rows** (`with_names`): each markdown file's names record, less the matches inside a declaring
  row's name and aliases cells, which declare and cite nothing, each resolved to the address its name is bound to
  by one lookup.
- **A foreign name** (`foreign_scan`, ADR-33.2.11): at the head after a declared scope's `::` in prose, the longest
  name of that scope's fetched names matching there, code points compared after case folding (RUL-173.3) and an
  exact-case match winning, N2 to N4 and N6 read as for a local name; one span from the scope to the name's end,
  which the local scan claims whole. Before a fetch, the head alone.
- **The preview** (`preview`): for each name a declaration would bind, every citation it would make, read from the
  same table rows, matched with the tree's names beside it, so that a longer declared name keeps its matches: its
  count, its files, and its lines, those touching a hyphen compound, at a sentence start or in a heading first."""

from __future__ import annotations

import bisect
import hashlib
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, Callable, Iterable, Iterator

from .. import quantity
from ..config.config import DesiredState
from ..documents.markdown import line_texts
from ..foundation import leftout
from ..foundation.gitio import Git
from ..foundation.slug import casefold
from ..foundation.spelling import distance
from ..foundation.slug import word_character, word_class
from ..registries import ledger
from ..registries.deciding import MINT, decide
from ..registries.granted import committer_day, next_commit_day
from ..registries.ledger import RELEASED, RETIRED
from ..registries.names import (Creation, NamesJudgement, creation_bindings, creation_rows, judge_names,
                                shape_refusal)
from .citations import (BINARY_PROBE, HEAD_ONLY, MATCHED, UNMATCHED, CitationTable, ForeignName, NameCitation,
                        citation_table, markdown_scope, scope_key)
from .directives import NAME, Ranges, Unread, taking

GAP = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
JOINED = "\n"
SEPARATED = "\n\0"
SENTENCE_ENDS = frozenset(".!?")
PREVIEW_LINES = 50
MATCHERS = 8
_GAPS = re.compile(r"[ \t]*\n[ \t]*|[ \t]+")
PATH_CHARACTERS = "/\\"
"""The code points that refuse a name next to them on either side (N4): a match there is a path's part."""
PATH_DOT = "."
"""The code point that refuses a name it follows when a word character follows it (N4): a file's extension."""


ForeignTree = tuple[dict[str, Any], re.Pattern[str]]
"""The names of a scope as a folded text is matched against them (`_foreign_patterns`)."""


def _name_pattern(name: str) -> str:
    return "".join(GAP if char == " " else re.escape(char) for char in name)


def _after() -> str:
    word, path = word_class(), re.escape(PATH_CHARACTERS)
    return rf"(?![{word}{path}]|-[0-9]|{re.escape(PATH_DOT)}[{word}])"


def _before() -> re.Pattern[str]:
    """The code point that refuses a match it precedes (N2, N4): a word character, `/` or `\\`. It is read apart from
    the pattern, once per match found: a lookbehind in the pattern is tried at every position of the text."""
    return re.compile(rf"[{word_class()}{re.escape(PATH_CHARACTERS)}]")


def in_path(text: str, start: int, end: int) -> bool:
    """Whether N4 alone refuses the span `text[start:end]`: `/` or `\\` just before or just after it, or `.` and a
    word character (`slug.word_character`) just after it. The prompt hint reads it on a prompt's words (ADR-22)."""
    if start > 0 and text[start - 1] in PATH_CHARACTERS:
        return True
    if end < len(text) and text[end] in PATH_CHARACTERS:
        return True
    return end + 1 < len(text) and text[end] == PATH_DOT and word_character(text[end + 1])


def _trie(names: Iterable[str]) -> str:
    root: dict = {}
    for name in names:
        node = root
        for atom in (GAP if char == " " else re.escape(char) for char in name):
            node = node.setdefault(atom, {})
        node[""] = {}

    def emit(node: dict) -> str:
        alternatives = [atom + emit(child) for atom, child in sorted(node.items()) if atom != ""]
        if "" in node:
            alternatives.append("")
        return alternatives[0] if len(alternatives) == 1 else "(?:" + "|".join(alternatives) + ")"

    return emit(root)


class Matcher:
    """Every name of a name set compiled once: the prefix tree with N2 to N4 read after the match, the code point
    before it read apart (`before`), and, for the fallback after a refused overlap (N7), the lengths of the names,
    longest first, and N2 to N4 alone (`after`), compiled once, since their class of characters is long to compile."""

    def __init__(self, names: Iterable[str]):
        self.names = sorted(set(names))
        self.pattern = re.compile("(?:" + _trie(self.names) + ")" + _after()) if self.names else None
        self.before = _before()
        self.after = re.compile(_after())
        self.known = frozenset(self.names)
        self.lengths = sorted({len(name) for name in self.names}, reverse=True)

    def shorter(self, text: str, start: int, written: str) -> Iterator[tuple[str, int]]:
        """Each name shorter than `written`, the longest that `text` writes at `start`, that it writes there too, with
        where it ends, longest first: all are the start of `written`."""
        for length in self.lengths:
            if length < len(written) and written[:length] in self.known:
                end = re.compile(_name_pattern(written[:length])).match(text, start).end()
                if self.after.match(text, end):
                    yield written[:length], end


@dataclass(frozen=True)
class NameScope:
    """A markdown file's name scope, read from its scope record: its lines out of scope (the front matter's
    included), per line the excluded character ranges, the lines whose ending N6 crosses, the lines of headings, and
    the lines its directives name (`unread`, ADR-7.2), where no name is read, in whole or in part."""

    out: frozenset[int]
    body: int
    excluded: dict[int, list[tuple[int, int]]]
    joined: frozenset[int]
    headings: frozenset[int]
    unread: frozenset[int] = frozenset()

    @classmethod
    def of(cls, record: dict[str, Any]) -> "NameScope":
        def lines(runs) -> frozenset[int]:
            return frozenset(number for first, last in runs for number in range(first, last + 1))

        excluded: dict[int, list[tuple[int, int]]] = {}
        for line, start, end in record["excluded"]:
            excluded.setdefault(line, []).append((start, end))
        return cls(lines(record["out"]), record["body"], excluded, lines(record["joined"]), lines(record["headings"]),
                   lines(record["unread"]))

    def outside(self, number: int) -> bool:
        return number < self.body or number in self.out or number in self.unread

    def as_if_read(self) -> "NameScope":
        """This scope with the lines its directives name read: what those directives take out (ADR-8.2)."""
        return replace(self, unread=frozenset())


@dataclass
class _Lines:
    """A file's in-scope text joined, each line's offset in it, and the excluded and claimed ranges by line."""

    text: str
    starts: list[int]
    numbers: list[int]
    lines: list[str]
    blocked: dict[int, Ranges] = field(default_factory=dict)

    def at(self, offset: int) -> int:
        return bisect.bisect_right(self.starts, offset) - 1

    def blocked_span(self, start: int, end: int) -> bool:
        """Whether the joined text's `[start, end)` overlaps an excluded or claimed range of any line it covers."""
        index = self.at(start)
        while index < len(self.starts) and self.starts[index] < end:
            low = max(start, self.starts[index]) - self.starts[index]
            high = min(end, self.starts[index] + len(self.lines[index])) - self.starts[index]
            blocked = self.blocked.get(self.numbers[index])
            if blocked is not None and blocked.overlap(low, high):
                return True
            index += 1
        return False


def _joined(data: bytes, scope: NameScope, claimed: dict[int, list[tuple[int, int]]]) -> _Lines:
    lines = ["" if scope.outside(number) else text for number, text in enumerate(line_texts(data), start=1)]
    joined = _Lines("", [], list(range(1, len(lines) + 1)), lines)
    parts: list[str] = []
    offset = 0
    for number, text in enumerate(lines, start=1):
        if text:
            blocked = scope.excluded.get(number, []) + claimed.get(number, [])
            if blocked:
                joined.blocked[number] = Ranges(blocked)
        separator = JOINED if number in scope.joined else SEPARATED
        joined.starts.append(offset)
        parts.append(text)
        parts.append(separator)
        offset += len(text) + len(separator)
    joined.text = "".join(parts)
    return joined


def claimed_spans(record: dict[str, Any], scopes: tuple[str, ...] = (),
                  foreign: Iterable[ForeignName] = ()) -> dict[int, list[tuple[int, int]]]:
    """The spans N1 claims in one file, by line, from its address record: its citations, its reported zero-padded
    lookalikes and its exempt ones (a provisional id is a citation token), and its foreign tokens, the scope word
    included (ADR-33.2.2); the foreign head after each scope of `scopes`, the declared ones, so `pub::Ledger` never
    cites a local `Ledger` (RUL-173); and each piece of the file's foreign names (`foreign`), so `State` inside
    `pub::Desired State` cites nothing once the scope's names say where it ends (ADR-33.2.11)."""
    out: dict[int, list[tuple[int, int]]] = {}
    for name in ("citations", "padded", "exempt", "foreign"):
        for line, _, start, end, *_ in record[name]:
            out.setdefault(line, []).append((start, end))
    for line, start, end, scope in record["heads"]:
        if scope in scopes:
            out.setdefault(line, []).append((start, end))
    for named in foreign:
        for line, start, end in named.pieces:
            out.setdefault(line, []).append((start, end))
    return out


@dataclass(frozen=True)
class ForeignNames:
    """The names of one fetched foreign scope a foreign name may end at (ADR-33.2.11): the names and aliases its
    declaring files declare at its fetched tip and the retired and released names its Global registry's Ledger
    records, by their folding."""

    names: tuple[str, ...]

    @property
    def compiled(self) -> ForeignTree:
        return _foreign_patterns(self.names)


@lru_cache(maxsize=MATCHERS)
def _foreign_patterns(names: tuple[str, ...]) -> ForeignTree:
    """The names under full case folding (`foundation`'s `casefold`), looked up in a folded text (`Folded`): a prefix
    tree by code point, the names that end at a node under `""`, so a text is read no further than some name goes; and N2 to N4 alone."""
    out: dict[str, Any] = {}
    for name in sorted(names):
        node = out
        for char in casefold(name):
            node = node.setdefault(char, {})
        node.setdefault("", []).append(name)
    return out, re.compile(_after())


class Folded:
    """A text under Unicode's full case folding (`foundation`'s `casefold`, ADR-33.2.11), one-to-many mappings
    included, so `Straße` and `STRASSE` both fold to `strasse`; with the offset of each of the text's code points in the
    folded text and the way back, so a match in the folded text is a span of the text's whole code points."""

    def __init__(self, text: str) -> None:
        self._at: list[int] | None = None
        self._back: dict[int, int] | None = None
        if text.isascii():
            self.text = text.lower()
            return
        parts: list[str] = []
        at, back, offset = [], {}, 0
        for index, char in enumerate(text):
            at.append(offset)
            back[offset] = index
            parts.append(casefold(char))
            offset += len(parts[-1])
        at.append(offset)
        back[offset] = len(text)
        self.text, self._at, self._back = "".join(parts), at, back

    def folded(self, offset: int) -> int:
        """The folded text's offset of the text's `offset`."""
        return offset if self._at is None else self._at[offset]

    def original(self, offset: int) -> int | None:
        """The text's offset of the folded text's `offset`; None inside the folding of one code point."""
        return offset if self._back is None else self._back.get(offset)

    def matches(self, offset: int, patterns: ForeignTree) -> tuple[list[tuple[str, int]], bool]:
        """Each name of `patterns` (`_foreign_patterns`) matching at the text's `offset`, with the text's offset its
        match ends at, and whether a name's folded code points stand there whose N2 to N4 refuse every such match. A
        match ending inside one code point's folding is none."""
        at = self.folded(offset)
        found, refused, (node, after) = [], False, patterns
        while at < len(self.text):
            gap = _GAPS.match(self.text, at)
            node = node.get(self.text[at] if gap is None else " ")
            if node is None:
                break
            at = at + 1 if gap is None else gap.end()
            if "" in node:
                end = self.original(at) if after.match(self.text, at) else None
                refused = refused or end is None
                found += [(name, end) for name in node[""] if end is not None]
        return found, refused


def foreign_scan(path: str, data: bytes, scope: NameScope, heads: list[list], addresses: set[tuple[int, int]],
                 tables: dict[str, ForeignNames | None]) -> list[ForeignName]:
    """The foreign names of one markdown file (ADR-33.2.11), in text order: at each head `(line, start, end, scope)`
    of a scope `tables` holds, none starting where a foreign Address does (`addresses`, N1 puts an Address first). A
    scope never fetched (None) gives its head alone; a fetched one the longest of its names matching after `::`, case
    folded, an exact-case match winning, the match ending where N2 to N4 admit it and touching no excluded range. A
    head where no name matches is `unknown`, located there; where only N2 to N4 refuse every name that matches the
    text (`pub::Ledger-2`), nothing is cited. Two names matching only after folding tie: `unknown`, naming both. A
    head on a line `scope` leaves out, a line a directive names among them (ADR-7.2), reads nothing."""
    if not heads or b"\0" in data[:BINARY_PROBE]:
        return []
    lines = _joined(data, scope, {})
    text = lines.text
    folded = Folded(text)
    out: list[ForeignName] = []
    for line, start, end, name_scope in heads:
        if name_scope not in tables or (line, start) in addresses or scope.outside(line):
            continue
        head = lines.lines[line - 1][start:end]
        table = tables[name_scope]
        if table is None:
            out.append(ForeignName(path, line, start, head, name_scope, None, HEAD_ONLY))
            continue
        offset = lines.starts[line - 1] + start + len(name_scope) + 2
        found: list[tuple[int, str, bool]] = []
        matched, refused = folded.matches(offset, table.compiled)
        for name, end_at in matched:
            written = _written_name(text[offset:end_at])
            if casefold(written) != casefold(name) or lines.blocked_span(offset, end_at):
                continue
            found.append((end_at, name, written == name))
        if not found:
            if not refused:
                out.append(ForeignName(path, line, start, head, name_scope, None, UNMATCHED))
            continue
        longest = max(end_at for end_at, _, _ in found)
        at = [(name, exact) for end_at, name, exact in found if end_at == longest]
        exact = [name for name, same in at if same]
        span = text[lines.starts[line - 1] + start:longest]
        if exact or len(at) == 1:
            out.append(ForeignName(path, line, start, span, name_scope, (exact or [at[0][0]])[0], MATCHED))
        else:
            out.append(ForeignName(path, line, start, head, name_scope, None, UNMATCHED,
                                   tuple(sorted(name for name, _ in at))))
    return out


def own_scope_names(path: str, data: bytes, scope: NameScope, heads: list[list], own: str, names: tuple[str, ...],
                    found: list[NameCitation]) -> list[NameCitation]:
    """The local name Citations written after this repository's own scope that the exact scan (`found`) did not match
    (AC-434): `priv::state` cites `priv`'s `State`, its code points compared after case folding as a foreign name's are
    (RUL-173.3), an exact-case match winning, the longest name matching after `::`. The file is joined and folded
    only when a head after the own scope is left to read."""
    starts = {(item.line, item.start) for item in found}
    wanted = [(line, start + len(own) + 2) for line, start, _, head_scope in heads
              if head_scope == own and (line, start + len(own) + 2) not in starts and not scope.outside(line)]
    if not wanted:
        return []
    lines = _joined(data, scope, {})
    text = lines.text
    folded = Folded(text)
    out = []
    for line, at in wanted:
        offset = lines.starts[line - 1] + at
        matches = []
        for name, end_at in folded.matches(offset, _foreign_patterns(names))[0]:
            if lines.blocked_span(offset, end_at):
                continue
            span = text[offset:end_at]
            if casefold(_written_name(span)) == casefold(name):
                matches.append((end_at, _written_name(span) == name, name, span))
        if matches:
            _, _, name, span = max(matches, key=lambda item: (item[0], item[1]))
            out.append(NameCitation(path, line, at, name, span, False))
    return out


def near_names(head: str, names: Iterable[str]) -> list[str]:
    """The names of a scope within an edit distance of 2 of what an unmatched head writes after its `::`, both folded
    (ADR-33.2.11): its `did you mean:`."""
    word = casefold(head.split("::", 1)[1])
    return sorted(name for name in names if distance(word, casefold(name)) <= 2)


def scan_names(path: str, data: bytes, matcher: Matcher, scope: NameScope,
               claimed: dict[int, list[tuple[int, int]]]) -> list[NameCitation]:
    """The name citations of one markdown file, in text order, none resolved to an address yet: `scope` is its name
    scope, `claimed` the spans its address record claims (N1)."""
    if matcher.pattern is None or b"\0" in data[:BINARY_PROBE]:
        return []
    lines = _joined(data, scope, claimed)
    text = lines.text
    out: list[NameCitation] = []
    position = 0
    while True:
        found = matcher.pattern.search(text, position)
        if found is None:
            return out
        start, end, name = found.start(), found.end(), None
        if start > 0 and matcher.before.match(text, start - 1):
            position = start + 1
            continue
        written = _written_name(text[start:end])
        if not lines.blocked_span(start, end):
            name = written
        else:
            for candidate, ended in matcher.shorter(text, start, written):
                if not lines.blocked_span(start, ended):
                    end, name = ended, candidate
                    break
        if name is None:
            position = start + 1
            continue
        index = lines.at(start)
        column = start - lines.starts[index]
        number = lines.numbers[index]
        out.append(NameCitation(path, number, column, name, text[start:end],
                                _first(text, start, end, number, column, lines, scope)))
        position = end


def _written_name(span: str) -> str:
    """The declared name a matched span writes: its gaps read as one space each."""
    return _GAPS.sub(" ", span) if " " in span or "\t" in span or "\n" in span else span


def _first(text: str, start: int, end: int, number: int, column: int, lines: _Lines, scope: NameScope) -> bool:
    """Whether a citation is listed first in a preview: it touches `-` (a hyphen compound), stands in a heading, or
    opens a sentence: before it in its paragraph or heading, nothing but spaces, tabs and a list item's marker, or a
    `.`, `!` or `?` after them."""
    if (start > 0 and text[start - 1] == "-") or (end < len(text) and text[end] == "-"):
        return True
    if number in scope.headings:
        return True
    index = lines.at(start)
    before, last = lines.lines[index], _back(lines.lines[index], column, " \t".__contains__)
    while last == 0 and index > 0 and lines.numbers[index - 1] in scope.joined:
        index -= 1
        before, last = lines.lines[index], _back(lines.lines[index], len(lines.lines[index]), " \t".__contains__)
    if last == 0 or before[last - 1] in SENTENCE_ENDS:
        return True
    marker = last - 1
    if before[marker] == ")":
        marker = _back(before, marker, str.isdigit)
        if marker == last - 1:
            return False
    elif before[marker] not in "-*+":
        return False
    return _back(before, marker, " \t".__contains__) == 0


def _back(text: str, end: int, holds: Callable[[str], bool]) -> int:
    """Where the run of characters that `holds` takes and that ends before `end` starts: read from its end, so that a
    long line is not read again for each name on it."""
    while end > 0 and holds(text[end - 1]):
        end -= 1
    return end


# -- the name set and the table's name rows -------------------------------------------------------------------------

@dataclass(frozen=True)
class NameSet:
    """The names the matcher holds for a judged tree (ADR-23.2.4): the names its declaring rows declare in a form the
    grammar admits and the ledger has not released, and the ledger's retired names it no longer declares that a
    version of a declaring file in its history declared, every commit it reaches (a tree whose history never held one
    writes those words as plain words); the address each name the ledger binds resolves to; and the character ranges
    of every declaring row's name and aliases cells, by file and line, which declare and cite nothing."""

    names: tuple[str, ...]
    addresses: dict[str, str]
    cells: dict[str, dict[int, tuple[tuple[int, int], ...]]]

    @property
    def digest(self) -> str:
        return hashlib.sha256("\n".join(self.names).encode("utf-8")).hexdigest()

    def adding(self, wanted: Iterable[str]) -> "NameSet":
        """The set with names a declaration would bind added, bound to no address yet."""
        return replace(self, names=tuple(sorted({*self.names, *wanted})))

    def without(self, *names: str) -> "NameSet":
        """The set with `names` left out, as a release leaves them (ADR-23.2.4)."""
        return replace(self, names=tuple(other for other in self.names if other not in names))

    def declares(self, citation: NameCitation) -> bool:
        """Whether a match lies inside a declaring row's name or aliases cell."""
        ranges = self.cells.get(citation.path, {}).get(citation.line, ())
        end = citation.start + len(citation.span)
        return any(low <= citation.start and end <= high for low, high in ranges)


def name_set(state: DesiredState, judgement: NamesJudgement) -> NameSet:
    """The name set of the tree `judgement` judged (`NameSet`)."""
    prefixes = state.prefixes()
    bindings = judgement.bindings()
    declared = {name for name in judgement.declared() if shape_refusal(name, prefixes) is None
                and (name not in bindings or bindings[name].state != RELEASED)}
    retired = {bound.name for bound in bindings.values() if bound.state == RETIRED and bound.name in judgement.seen}
    names = declared | retired
    cells: dict[str, dict[int, list[tuple[int, int]]]] = {}
    for row in judgement.rows:
        cells.setdefault(row.path, {}).setdefault(row.line, []).extend(row.cells)
    return NameSet(tuple(sorted(names)),
                   {name: judgement.registry.entry_id(bindings[name].number) for name in names if name in bindings},
                   {path: {line: tuple(ranges) for line, ranges in lines.items()} for path, lines in cells.items()})


@lru_cache(maxsize=MATCHERS)
def matcher(names: tuple[str, ...]) -> Matcher:
    """The matcher of a name set, compiled once per name set (ADR-23.2.8)."""
    return Matcher(names)


def names_key(oid: str, prefixes: list[str], digest: str, scopes: tuple[str, ...] = (),
              coordinates: tuple[str, ...] = (), own: str | None = None) -> dict[str, Any]:
    """A names record's key: the blob, the prefixes and the name set's digest; the declared scopes, whose heads it
    claims; each fetched scope's coordinate, which says where its foreign names end (ADR-33.2.11); and the repository's
    own scope, after which a name is matched case folded."""
    key = {"prefixes": sorted(prefixes), "digest": digest, "object": oid}
    if scopes:
        key["scopes"] = list(scopes)
    if coordinates:
        key["fetched"] = list(coordinates)
    if own is not None:
        key["own"] = own
    return key


def with_names(git: Git, index, table: CitationTable, prefixes: list[str], names: NameSet,
               only: set[str] | None = None, between: Callable[[], None] | None = None) -> CitationTable:
    """`table` with its name rows (ADR-23.2.8): every markdown file of its scope, or of it those `only` names (`check
    --changed` while no declaring row changes: a name citation then turns only in a changed file, or counts for one an
    ignore item or a debt entry names), answered by its names record, keyed by its object
    (`names_key`); a miss scans the file with the scope record its address scan wrote and the spans its address
    record claims, reading the bytes the table's scan did not, every blob in one batch, and parsing only a blob whose
    scope is recorded nowhere. `prefixes` are the table's own. `between`, when given, runs before each file scanned:
    the Prompt hint's background build pauses there while a hint is answered (ADR-22.2.4)."""
    sources = table.sources
    paths = sorted((path for path in table.blobs if path.endswith(".md") and (only is None or path in only)),
                   key=lambda path: path.encode("utf-8", "surrogateescape"))
    if not names.names or not paths:
        return replace(table, names=[])
    digest = names.digest
    compiled = matcher(names.names)
    rows: dict[str, Any] = {}
    missing = []
    for path in paths:
        cached = index.get("names", names_key(table.blobs[path], prefixes, digest, table.scopes, table.scope_keys,
                                              table.own))
        if cached is None:
            missing.append(path)
        else:
            rows[path] = cached
    foreign: dict[str, list[ForeignName]] = {}
    for named in table.foreign_names:
        foreign.setdefault(named.path, []).append(named)
    unread_foreign: dict[str, list[ForeignName]] = {}
    for named in table.unread_foreign_names:
        unread_foreign.setdefault(named.path, []).append(named)
    unread = sorted({table.blobs[path] for path in missing if path not in sources.data})
    found = git.read_objects(unread) if unread else {}
    for path in missing:
        if between is not None:
            between()
        oid = table.blobs[path]
        data = sources.data.get(path)
        if data is None and found.get(oid):
            data = found[oid][1]
        with leftout.reading(path, data):
            value: dict[str, list[list]] = {"names": [], "unread": []}
            if data is not None and b"\0" not in data[:BINARY_PROBE]:
                record = sources.scopes.get(oid) or index.get("scope", scope_key(oid))
                if record is None:
                    record = markdown_scope(data)
                    index.put("scope", scope_key(oid), record)
                scope = NameScope.of(record)
                claimed = claimed_spans(sources.records[path], table.scopes, foreign.get(path, ()))
                value["names"] = _rows(_names_of(path, data, compiled, scope, claimed, sources.records[path]["heads"],
                                                 table.own, names.names))
                if scope.unread:
                    read = claimed_spans(sources.records[path], table.scopes,
                                         [*foreign.get(path, ()), *unread_foreign.get(path, ())])
                    value["unread"] = _rows(
                        item for item in _names_of(path, data, compiled, scope.as_if_read(), read,
                                                   sources.records[path]["heads"], table.own, names.names)
                        if any(line in scope.unread for line, _, _ in item.pieces))
            index.put("names", names_key(oid, prefixes, digest, table.scopes, table.scope_keys, table.own), value)
            rows[path] = value
    out = []
    taken: list[NameCitation] = []
    for path in filter(rows.__contains__, paths):
        for listed, kind in ((out, "names"), (taken, "unread")):
            for line, start, name, span, first in rows[path][kind]:
                citation = NameCitation(path, line, start, name, span, first, names.addresses.get(name))
                if not names.declares(citation):
                    listed.append(citation)
    return replace(table, names=out, directives=taking(table.directives, taken_by_line(taken)))


def _names_of(path: str, data: bytes, compiled: Matcher, scope: NameScope, claimed: dict[int, list[tuple[int, int]]],
              heads: list[list], own: str | None, names: tuple[str, ...]) -> list[NameCitation]:
    """The name citations of one markdown file under `scope`, those written after this repository's own scope
    included (`own_scope_names`), in line and column order."""
    matched = scan_names(path, data, compiled, scope, claimed)
    if own is None:
        return matched
    return sorted([*matched, *own_scope_names(path, data, scope, heads, own, names, matched)],
                  key=lambda item: (item.line, item.start))


def _rows(found: Iterable[NameCitation]) -> list[list]:
    return [[item.line, item.start, item.name, item.span, item.first] for item in found]


def taken_by_line(taken: Iterable[NameCitation | ForeignName]) -> dict[tuple[str, int], list[Unread]]:
    """The names, local or foreign, that directives take out (ADR-8.2, `directives.taking`): each with its span as
    written, at every line a piece of it stands on."""
    out: dict[tuple[str, int], list[Unread]] = {}
    for item in taken:
        for line, _, _ in item.pieces:
            out.setdefault((item.path, line), []).append(Unread(NAME, item.line, item.start, item.span))
    return out


@dataclass(frozen=True)
class Preview:
    """What binding one name would cite (ADR-23.2.2): its citations, the first-listed before the others, each group
    in path, line and column order, each with its line's text."""

    name: str
    citations: tuple[tuple[NameCitation, str], ...]

    @property
    def files(self) -> int:
        return len({citation.path for citation, _ in self.citations})

    def counts(self) -> str:
        return f"{quantity(len(self.citations), 'citation', 'citations')} in {quantity(self.files, 'file', 'files')}"

    def to_json(self) -> dict:
        return {"name": self.name, "citations": len(self.citations), "files": self.files,
                "lines": [{"path": item.path, "line": item.line, "column": item.column, "text": text,
                           "first": item.first} for item, text in self.citations]}


def texts_once(previews: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The `previews` of one answer (`Preview.to_json`, a release's plan among them), each line's text given once
    (ADR-40.2.2): by the first citation of the line in column order, whatever its name. Each other one has
    `text` null and `same_as`, the line and column of that one, or many names on a long line would each carry it."""
    listed = list(previews)
    lines = [line for item in listed for line in item["lines"]]
    first: dict[tuple[str, int], int] = {}
    for line in lines:
        slot = line["path"], line["line"]
        first[slot] = min(first.get(slot, line["column"]), line["column"])
    given = set()
    for line in lines:
        slot = line["path"], line["line"]
        if line["column"] == first[slot] and slot not in given:
            given.add(slot)
        else:
            line.update(text=None, same_as=f"{line['line']}:{first[slot]}")
    return listed


def preview(git: Git, table: CitationTable, wanted: list[str]) -> list[Preview]:
    """The preview of binding `wanted`, read from the name rows of the working tree's citation table matched with
    the tree's name set and `wanted` added (`NameSet.adding`), records included; each citing file's lines read as
    git would commit them."""
    found: dict[str, list[NameCitation]] = {name: [] for name in wanted}
    for citation in table.names:
        if citation.name in found:
            found[citation.name].append(citation)
    paths = sorted({citation.path for listed in found.values() for citation in listed})
    data = {path: table.sources.data[path] for path in paths if path in table.sources.data}
    unread = sorted({table.blobs[path] for path in paths if path not in data})
    read = git.read_objects(unread) if unread else {}
    texts = {path: line_texts(data[path] if path in data else read[table.blobs[path]][1])
             for path in paths}
    return [Preview(name, tuple((item, texts[item.path][item.line - 1])
                                for item in sorted(found[name], key=lambda item: (
                                    not item.first, item.path.encode("utf-8", "surrogateescape"), item.line,
                                    item.start))))
            for name in wanted]


def granted_head(registry, counter: int, rows: tuple, bound: tuple) -> ledger.LedgerHead:
    """The ledger head a creation's bindings make, read before its commit is built: what the creation judges the
    declaring rows and scans the names against."""
    return ledger.LedgerHead("", counter, registry.key, rows, None, prefixes=(registry.prefix,), projected=True,
                             names=ledger.with_names((), list(bound)))


def creation(git: Git, index, state: DesiredState, tree, floor: int | None, coordinate: str | None,
             between: Callable[[], None] | None = None) -> Creation:
    """The global ledger's creation on `tree` (ADR-23.2.6), for convergence (on the default branch's commit) and for
    the projection of the absent ledger: the bindings `creation_bindings` grants, refused as it refuses, then
    the declaring rows of `tree` the tree accepts (`creation_rows`, judged against those bindings), and a commit authored by Tessera's fixed identity whose message records, for each name it binds, the citations the
    name scan finds in `tree` (`preview`, the scan `check` runs), `at <coordinate>`, the default-branch commit the
    creation is a function of. Each granted row's grant day is that commit's committer day, or, while the default
    branch has no commit, the day of the commit being made (`next_commit_day`), as a registry's initialisation reads
    it. `between`, when given, runs before each file the scans read (`citation_table`, `with_names`)."""
    registry = state.names
    counter, rows, bound = creation_bindings(git, state, floor)
    judgement = judge_names(git, state, granted_head(registry, counter, rows, bound), tree, index)
    counter, declared, named = creation_rows(git, state, judgement, tree, counter)
    rows, bound = rows + declared, bound + named
    day = None if not rows else committer_day(git, coordinate) if coordinate is not None else next_commit_day(git)
    names = name_set(state, judge_names(git, state, granted_head(registry, counter, rows, bound), tree, index))
    table = citation_table(git, tree, state, index, {}, between=between)
    previews = preview(git, with_names(git, index, table, state.prefixes(), names, between=between),
                       [item.name for item in bound])
    record = "".join(f'bind "{item.name}" to {registry.entry_id(binding.number)}: {item.counts()} at {coordinate}\n'
                     for item, binding in zip(previews, bound))
    built = ledger.build_initial(git, registry.key, registry.prefix, counter, list(rows), day, bound, record,
                                 start=state.horizon, grants=decide({}, {}, floor or 0, (
                                     MINT, *(row.locator for row in rows))).grants)
    return Creation(registry, counter, rows, bound, day, built, tuple(previews))


def fallbacks(released: str, held: list[NameCitation], left: list[NameCitation]
              ) -> list[tuple[NameCitation, list[NameCitation]]]:
    """What each citation of `released` becomes once the name leaves the name set (ADR-23.2.4): the difference of two
    name scans of one tree, `held` with the name and `left` without it. Each citation of the name in `held`, in path,
    line and column order, with the citations of `left` that overlap its span and that `held` does not hold: the
    shorter names rule N7 then takes at its position, none when it becomes plain words."""
    kept = set(held)
    by_path: dict[str, list[NameCitation]] = {}
    for citation in left:
        if citation not in kept:
            by_path.setdefault(citation.path, []).append(citation)

    def overlaps(one: NameCitation, other: NameCitation) -> bool:
        return (one.line, one.start) < other.last and (other.line, other.start) < one.last

    return [(citation, [other for other in by_path.get(citation.path, ()) if overlaps(citation, other)])
            for citation in sorted((item for item in held if item.name == released),
                                   key=lambda item: (item.path.encode("utf-8", "surrogateescape"), item.line,
                                                     item.start))]
