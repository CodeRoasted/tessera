"""The Prompt hint's matcher as it was before it read a long prompt once (ADR-22), frozen: the reference a faster one
answers as, byte for byte (`tests/citations/test_hints_long_prompt.py`).

A copy of `tessr.citations.hints` at commit 1262fec3, its docstrings left out: the matcher, its title table, and what
they read the prompt with (`slug.words`, `spelling.distance`, `in_path`, `citations.scan_line`). It imports from
the product only what a prompt's length does not touch: the slug of one word, the markdown parse, the note's bounds, and
the words of an answer. Never edit it with the code: it changes only when ADR-22 changes what a hint answers. It did
so once, from the contract alone and written the plain way, a position at a time: a prompt is judged whole, a run that is
not a whole title needs words that are not common, a section's title a stretch, and an id of a prefix nothing declares is
named nowhere (ADR-22.2, ADR-22.2.1). `distinct` says how the two words that are not common are counted, which
the contract leaves open for a title that repeats one."""

from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from typing import Any, Callable

from tessr.citations import suggestions
from tessr.citations.citations import foreign_line, markdown_code
from tessr.documents import address as grammar
from tessr.documents.markdown import parse
from tessr.foundation import notes
from tessr.foundation.errors import RETIRED_SUGGESTION, STATE_SUGGESTIONS, TesseraError
from tessr.foundation.notes import ADDRESS, NAME, NEAR, TITLE, UNRESOLVED
from tessr.foundation.slug import casefold, category_class, nfc, nfkd, slug, word_character
from tessr.registries.entries import RETIRED

NEAR_SPAN_BYTES = 64
TITLE_MIN_TOKENS = 2
SECTION_MIN_TOKENS = 3
PLURAL_MIN = 4
MISSPELT_MIN = 6
QUOTED_MIN = 5
_SHAPE = r"[A-Za-z][A-Za-z0-9]{0,7}-0*[1-9][0-9]*"
_SHAPED = re.compile(rf"(?<![A-Za-z0-9_-])(?<!::){_SHAPE}")
_QUOTED = re.compile(r"`([^`\n]+)`|\"([^\"\n]+)\"")
_SPACE = re.compile("[\t\n\v\f\r ]+")
_LINE_END = re.compile("\r\n|\n|\r")
UNRESOLVING = (STATE_SUGGESTIONS["removed"], STATE_SUGGESTIONS["released"])
FORMER = "former"
QUOTED = "quoted"
UNDECLARED = "undeclared"
PATH_CHARACTERS = "/\\"
PATH_DOT = "."


_ASCII_LETTERS = frozenset(range(ord("A"), ord("Z") + 1)) | frozenset(range(ord("a"), ord("z") + 1))
_ASCII_KEPT = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")
_MARK_CLASSES = frozenset("nce")
_KEPT_CLASSES = frozenset("ncedNL")
_ASCII_RUN = re.compile(r"[a-z0-9]+")


def _drop_marks(text: str, policy: str) -> str:
    kept: list[str] = []
    base: int | None = None
    for char in text:
        code = ord(char)
        cls = category_class(code)
        if cls == "n" and (policy == "ascii" or base in _ASCII_LETTERS):
            continue
        if cls not in _MARK_CLASSES:
            base = code
        kept.append(char)
    return "".join(kept)


def _runs(text: str, policy: str) -> list[str]:
    if text.isascii():
        return _ASCII_RUN.findall(text.lower())
    return _folded_runs(text, policy)


def _folded_runs(text: str, policy: str) -> list[str]:
    if policy == "ascii":
        folded = casefold(_drop_marks(nfkd(text), policy))
    else:
        folded = nfc(_drop_marks(casefold(_drop_marks(nfkd(text), policy)), policy))
    if policy == "ascii":
        keep = [char in _ASCII_KEPT for char in folded]
    else:
        keep = [category_class(ord(char)) in _KEPT_CLASSES for char in folded]
    runs: list[str] = []
    pieces: list[str] = []
    for char, kept in zip(folded, keep):
        if kept:
            pieces.append(char)
        elif pieces:
            runs.append("".join(pieces))
            pieces = []
    if pieces:
        runs.append("".join(pieces))
    return runs


@lru_cache(maxsize=4096)
def _separates(char: str, policy: str) -> bool:
    return category_class(ord(char)) not in _MARK_CLASSES and not _runs(char, policy)


def words(text: str, policy: str) -> list[tuple[str, int, int]]:
    out: list[tuple[str, int, int]] = []
    start: int | None = None
    for position, char in enumerate(text + " "):
        if position < len(text) and not _separates(char, policy):
            if start is None:
                start = position
            continue
        if start is not None:
            out.extend((token, start, position) for token in _runs(text[start:position], policy))
            start = None
    return out


def distance(left: str, right: str) -> int:
    far = len(left) + len(right)
    table = [[far] * (len(right) + 2) for _ in range(len(left) + 2)]
    for i in range(len(left) + 1):
        table[i + 1][1] = i
    for j in range(len(right) + 1):
        table[1][j + 1] = j
    last_row: dict[str, int] = {}
    for i in range(1, len(left) + 1):
        last_column = 0
        for j in range(1, len(right) + 1):
            row, column = last_row.get(right[j - 1], 0), last_column
            same = left[i - 1] == right[j - 1]
            if same:
                last_column = j
            table[i + 1][j + 1] = min(table[i][j] + (0 if same else 1), table[i + 1][j] + 1, table[i][j + 1] + 1,
                                      table[row][column] + (i - row - 1) + 1 + (j - column - 1))
        last_row[left[i - 1]] = i
    return table[len(left) + 1][len(right) + 1]


def in_path(text: str, start: int, end: int) -> bool:
    if start > 0 and text[start - 1] in PATH_CHARACTERS:
        return True
    if end < len(text) and text[end] in PATH_CHARACTERS:
        return True
    return end + 1 < len(text) and text[end] == PATH_DOT and word_character(text[end + 1])


def _segment_char(char: str) -> bool:
    return char == "-" or char.isalnum()


def _segment_start(char: str) -> bool:
    return char.isalnum()


def scan_line(text: str, pattern: re.Pattern[str], excluded: list[tuple[int, int]]) -> list[tuple[int, int, str]]:
    out = []
    position = 0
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
        if any(low < end and match.start() < high for low, high in excluded):
            continue
        out.append((match.start(), end, text[match.start():end]))


def plurals(token: str) -> tuple[str, ...]:
    forms = [token + "s"]
    if len(token) >= PLURAL_MIN:
        forms.append(token + "es")
        if token.endswith("y"):
            forms.append(token[:-1] + "ies")
    return tuple(forms)


def _written_as(written: str, token: str) -> bool:
    return written == token or written in plurals(token)


def _code_ranges(text: str) -> list[tuple[int, int]]:
    starts = [0, *(match.end() for match in _LINE_END.finditer(text))]
    lines, spans = markdown_code(parse(text.encode("utf-8"), tables=True))
    out = [(starts[line - 1], starts[line] if line < len(starts) else len(text)) for line in lines]
    out += [(starts[line - 1] + low, starts[line - 1] + high) for line, ranges in spans.items() for low, high in ranges]
    return out


def judged_text(text: str) -> str | None:
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return data.decode("utf-8")


def _quoted(text: str) -> str:
    return _SPACE.sub(" ", text)


def _item(address: str, title: str | None, kind: str, span: str, why: str | None,
          chain: list[dict[str, Any]] | None = None, anchor: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    cut, was_cut = notes.cut_title(title) if title is not None else (None, False)
    return {"address": address, "entry": None if kind == UNRESOLVED else grammar.entry_of(address), "title": cut,
            "class": kind, "span": _quoted(span), "why": why, "superseded_by": chain or [], "cut": was_cut,
            "anchor": anchor or []}


def _successor_why(chain: list[dict[str, Any]], named: bool = False) -> str:
    if not chain:
        return "retired"
    last = chain[-1]
    title = f'"{notes.cut_title(last["title"])[0]}"' if last["title"] is not None else ""
    if named and title:
        return f"retired; superseded by {title}"
    return f"retired; superseded by {last['address']}{' ' + title if title else ''}"


def own_entries(source: Any) -> frozenset[str]:
    wanted = slug(source.project, source.slugs)
    return frozenset(entry_id for name, entry_id in source.bound_names() if slug(name, source.slugs) == wanted)


def _own_shaped(scope: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(scope)}::{_SHAPE}")


def removal_words(removal: Any) -> str:
    return f"removed by {removal.commit[:12]}" if removal.commit is not None else "removed"


class _Matcher:
    def __init__(self, graph: Any, text: str, scope: str | None, distinct: bool = True):
        self.graph = graph
        self.distinct = distinct
        self.text = text
        self.scope = scope
        self.own = own_entries(graph)
        self.keys: list[tuple[str, str | None, list[str]]] = []
        self._index: dict[tuple[str, int], list[tuple[str, int, int]]] | None = None
        self.tokens = words(text, graph.slugs)
        self.starts: dict[str, list[int]] = {}
        for position, (token, _, _) in enumerate(self.tokens):
            self.starts.setdefault(token, []).append(position)
        self.matched: list[tuple[int, int]] = []
        self.unresolved: dict[int, tuple[str, str, str]] = {}

    def span(self, first: int, last: int) -> tuple[str, int, int]:
        start, end = self.tokens[first][1], self.tokens[last][2]
        return self.text[start:end], start, end

    def foreign(self) -> list[dict[str, Any]]:
        found = []
        for start, end, scope, address in foreign_line(self.text, []):
            if scope == self.scope or not self.graph.foreign_resolves(scope, address):
                continue
            self.matched.append((start, end))
            found.append(_item(f"{scope}::{address}", None, ADDRESS, self.text[start:end], None))
        return found

    def shaped(self) -> list[tuple[int, int, str, str]]:
        found = [(start, end, written, written) for start, end, written in scan_line(self.text, _SHAPED, [])]
        if self.scope is not None:
            cut = len(self.scope) + 2
            found += [(start, end, written[cut:], written)
                      for start, end, written in scan_line(self.text, _own_shaped(self.scope), [])]
        return sorted(found)

    def addresses(self) -> tuple[list[dict[str, Any]], list[tuple[int, str, str, str]]]:
        graph = self.graph
        found, misses = self.foreign(), []
        for start, end, written, span in self.shaped():
            self.matched.append((start, end))
            token = graph.read(written)
            prefix = token.split("-", 1)[0]
            declared = graph.declares(prefix)
            try:
                removal = graph.removed(token) if declared and not graph.is_global(token) else None
                if removal is not None:
                    self.unresolved[start] = (written, span, removal_words(removal))
                    continue
                answer = graph.resolve_span(token) if declared else None
            except TesseraError as refusal:
                code = refusal.diagnostics[0].code if not refusal.is_list else ""
                if code in suggestions.REFUSALS:
                    misses.append((start, written, code, span))
                self.unresolved[start] = (written, span, graph.unresolved_why(token, refusal))
                continue
            if answer is None:
                rewritten = graph.rewrite(token)
                if rewritten is None:
                    misses.append((start, written, UNDECLARED, span))
                    if graph.declares(prefix.upper()):  # AC-334: `adr-2`, over an import that does not hold it
                        self.unresolved[start] = (written, span, graph.undeclared_why(prefix))
                    continue
                try:
                    graph.resolve(rewritten)
                except TesseraError as refusal:
                    self.unresolved[start] = (written, span, graph.unresolved_why(token, refusal))
                    continue
                misses.append((start, written, FORMER, span))
                continue
            if graph.is_global(token):
                retired = answer["state"] == RETIRED
                chain = answer.get("superseded_by", [])
                found.append(_item(answer["id"], graph.title_of(answer["id"]), ADDRESS, span,
                                   _successor_why(chain, True) if retired else None, chain))
                continue
            if answer["state"] == RETIRED:
                chain = answer.get("superseded_by", [])
                found.append(_item(answer["id"], graph.title_of(answer["id"]), ADDRESS, span,
                                   _successor_why(chain), chain))
                continue
            found.append(_item(token, graph.title_of(token), ADDRESS, span, None))
        return found, misses

    def _occurrences(self, wanted: list[str]) -> list[int]:
        width = len(wanted)
        found = []
        for position in sorted({position for form in (wanted[0], *plurals(wanted[0]))
                                for position in self.starts.get(form, ())}):
            if position + width <= len(self.tokens) and all(
                    _written_as(self.tokens[position + offset][0], wanted[offset]) for offset in range(1, width)):
                _, start, end = self.span(position, position + width - 1)
                if not in_path(self.text, start, end):
                    found.append(position)
        return found

    def names(self) -> list[dict[str, Any]]:
        if not self.tokens:
            return []
        policy = self.graph.slugs
        keys = [(entry_id, title, slug(name, policy).split("-")) for name, entry_id, title in self.graph.name_keys()]
        self.keys = keys
        at: dict[int, list[tuple[int, str, str | None]]] = {}
        for entry_id, title, key in keys:
            for position in self._occurrences(key):
                at.setdefault(position, []).append((len(key), entry_id, title))
        first: dict[str, tuple[int, int, str | None]] = {}
        position = 0
        while position < len(self.tokens):
            here = at.get(position)
            if not here:
                position += 1
                continue
            width = max(length for length, _, _ in here)
            for length, entry_id, title in here:
                if length == width and entry_id not in first:
                    first[entry_id] = (position, width, title)
            position += width
        ranked: list = []
        for entry_id, (position, width, title) in first.items():
            text, start, end = self.span(position, position + width - 1)
            self.matched.append((start, end))
            if entry_id in self.own:
                continue
            ranked.append(((-width, position, entry_id.encode("utf-8")),
                           _item(entry_id, title, NAME, text, f'name "{_quoted(text)}"')))
        return [item for _, item in sorted(ranked, key=lambda pair: pair[0])]

    def _read_through(self, argument: str, span: str) -> dict[str, Any]:
        graph = self.graph
        rewritten = graph.rewrite(argument)
        answer = graph.resolve(rewritten)
        why = f'did you mean, for "{_quoted(argument)}"'
        if answer.get("state") == RETIRED:
            chain = answer.get("superseded_by", [])
            return _item(answer["id"], graph.title_of(answer["id"]), NEAR, span,
                         f"{why}; {_successor_why(chain)}", chain)
        return _item(rewritten, graph.title_of(rewritten), NEAR, span, why)

    def unnamed(self) -> list[dict[str, Any]]:
        return [{**_item(token, None, UNRESOLVED, span, why),
                 "highest": self.graph.highest_of(self.graph.read(token).split("-", 1)[0])}
                for _, (token, span, why) in sorted(self.unresolved.items())]

    def titles(self, table: Titles) -> list[dict[str, Any]]:
        prompt = [token for token, _, _ in self.tokens]
        ranked = self._sections(table, prompt)
        candidates = sorted({index for position in range(len(prompt) - 1)
                             for index in table.by_pair.get((prompt[position], prompt[position + 1]), ())})
        for index in candidates:
            entry_id, title, tokens = table.entries[index]
            anchor = table.anchors[index]
            run, position = _anchored_run(prompt, tokens, {token for token, _, _ in anchor},
                                          lambda held: table.rare(held, self.distinct))
            if run < max(TITLE_MIN_TOKENS, -(-len(tokens) // 2)):
                continue
            text, start, end = self.span(position, position + run - 1)
            self.matched.append((start, end))
            ranked.append(((run < len(tokens), -run, position, entry_id.encode("utf-8")),
                           _item(entry_id, title, TITLE, text, f'title words "{_quoted(text)}"', anchor=[
                               {"token": token, "documents": documents, "titles": titles}
                               for token, documents, titles in anchor])))
        return [item for _, item in sorted(ranked, key=lambda pair: pair[0])]

    def _sections(self, table: Titles, prompt: list[str]) -> list[tuple[tuple, dict[str, Any]]]:
        held = set(prompt)
        out = []
        for index in sorted({index for token in held for index in table.by_least.get(token, ())}):
            address, title, tokens = table.sections[index]
            stretch = self._stretch(tokens, table.rare(tokens, self.distinct), prompt)
            if stretch is None:
                continue
            first, last = stretch
            text, start, end = self.span(first, last)
            self.matched.append((start, end))
            out.append(((False, -len(tokens), first, address.encode("utf-8")),
                        _item(address, title, TITLE, text, f'section title "{_quoted(title)}"')))
        return out

    def _stretch(self, tokens: list[str], rare: int, prompt: list[str]) -> tuple[int, int] | None:
        """The shortest stretch of at most 2n words that holds the title's n, then the earliest: its words in sequence
        when one of them is not common, in any order when two are."""
        width, found = len(tokens), []
        for first in sorted({at for token in tokens for written in (token, *plurals(token))
                             for at in self.starts.get(written, ())}):
            window = prompt[first:first + 2 * width]
            if rare >= 1 and len(window) >= width and all(map(_written_as, window, tokens)):
                found.append((width, first))
            if rare >= 2:
                ends = [next((at for at, word in enumerate(window) if _written_as(word, token)), None)
                        for token in tokens]
                if None not in ends:
                    found.append((max(ends) + 1, first))
        if not found:
            return None
        length, first = min(found)
        return first, first + length - 1

    def _quoted_spans(self) -> list[tuple[str, int, int]]:
        out = []
        for match in _QUOTED.finditer(self.text):
            group = 1 if match.group(1) is not None else 2
            inner, start, end = match.group(group), match.start(group), match.end(group)
            if len(inner.encode("utf-8")) > NEAR_SPAN_BYTES or _SPACE.fullmatch(inner):
                continue
            if any(low < end and start < high for low, high in self.matched):
                continue
            out.append((inner, start, end))
        return out

    def near(self, misses: list[tuple[int, str, str, str]], table: Titles | None) -> list[dict[str, Any]]:
        spans = list(misses)
        read: list[tuple[int, int]] = []
        for inner, start, end in self._quoted_spans():
            spans.append((start, inner, QUOTED, inner))
            read.append((start, end))
        out = []
        for start, argument, code, span in sorted(spans, key=lambda item: item[0]):
            if code == QUOTED:
                out.extend(self._quoted_misspelling(argument, start, table) if table is not None else [])
                continue
            if code == FORMER:
                out.append(self._read_through(argument, span))
                continue
            found = (self.graph.addressed(argument, self.own) if code == UNDECLARED
                     else self.graph.candidates(argument, code, self.own))
            for suggestion in found:
                if suggestion["why"].endswith(UNRESOLVING):
                    continue
                self.unresolved.pop(start, None)
                retired = suggestion["why"].endswith(RETIRED_SUGGESTION)
                chain = suggestion.get("superseded_by", [])
                named = self.graph.is_global(suggestion["address"])
                why = f'did you mean, for "{_quoted(argument)}"' + (f"; {_successor_why(chain, named)}" if retired else "")
                out.append(_item(suggestion["address"], suggestion["title"], NEAR, span, why, chain))
        return out + (self.misspelt(table, read) if table is not None else [])

    def _spellings(self) -> dict[tuple[str, int], list[tuple[str, int, int]]]:
        if self._index is not None:
            return self._index
        index: dict[tuple[str, int], list[tuple[str, int, int]]] = {}
        for place, (entry_id, _, tokens) in enumerate(self.keys):
            if entry_id in self.own:
                continue
            for at, token in enumerate(tokens):
                if len(token) >= MISSPELT_MIN:
                    index.setdefault((token[0], len(token)), []).append((token, place, at))
        self._index = index
        return index

    def _quoted_misspelling(self, argument: str, start: int, table: Titles) -> list[dict[str, Any]]:
        end = start + len(argument)
        inside = [token for token, low, high in self.tokens if start <= low and high <= end]
        index = self._spellings()
        found: dict[str, dict[str, Any]] = {}
        for position, word in enumerate(inside):
            if word in table.written:
                continue
            for place, at in self._near_tokens(index, word, QUOTED_MIN):
                entry_id, title, tokens = self.keys[place]
                if at != position or len(tokens) != len(inside) or not all(
                        offset == at or _written_as(inside[offset], tokens[offset]) for offset in range(len(tokens))):
                    continue
                found.setdefault(entry_id, _item(entry_id, title, NEAR, argument,
                                                 f'did you mean, for "{_quoted(argument)}"'))
        return [found[entry_id] for entry_id in sorted(found, key=lambda entry_id: entry_id.encode("utf-8"))]

    def may_misspell_quoted(self) -> bool:
        index = self._spellings()
        return any(self._near_tokens(index, token, QUOTED_MIN)
                   for _, start, end in self._quoted_spans()
                   for token, low, high in self.tokens if start <= low and high <= end)

    @staticmethod
    def _near_tokens(index: dict[tuple[str, int], list[tuple[str, int, int]]], word: str,
                     least: int = MISSPELT_MIN) -> list[tuple[int, int]]:
        if len(word) < least:
            return []
        return [(place, at) for length in (len(word) - 1, len(word), len(word) + 1)
                for token, place, at in index.get((word[0], length), ()) if distance(word, token) == 1]

    def may_misspell(self) -> bool:
        index = self._spellings()
        return any(self._near_tokens(index, token) and not any(low < end and start < high
                                                                for low, high in self.matched)
                   for token, start, end in self.tokens)

    def misspelt(self, table: Titles, read: list[tuple[int, int]]) -> list[dict[str, Any]]:
        index = self._spellings()
        taken = [*self.matched, *read]
        code: list[tuple[int, int]] | None = None
        found = []
        for position, (word, start, end) in enumerate(self.tokens):
            near = self._near_tokens(index, word)
            if not near or word in table.written:
                continue
            if code is None:
                code = _code_ranges(self.text)
            if any(low < end and start < high for low, high in code):
                continue
            for place, at in near:
                entry_id, title, tokens = self.keys[place]
                first, last = position - at, position - at + len(tokens) - 1
                if first < 0 or last >= len(self.tokens) or not all(
                        offset == at or _written_as(self.tokens[first + offset][0], tokens[offset])
                        for offset in range(len(tokens))):
                    continue
                text, low, high = self.span(first, last)
                if any(other_low < high and low < other_high for other_low, other_high in taken):
                    continue
                found.append(((low, entry_id.encode("utf-8")),
                              _item(entry_id, title, NEAR, text, f'did you mean, for "{_quoted(text)}"')))
        return [item for _, item in sorted(found, key=lambda pair: pair[0])]


class Titles:
    def __init__(self, policy: str, titled: list[tuple[str, str]], documents: list[Any],
                 sections: list[tuple[str, str]] = ()):
        self.written: frozenset[str] = frozenset().union(*(document.prose for document in documents))
        sets = [document.words for document in documents]
        self.common = {token for token, held in Counter(token for held in sets for token in held).items()
                       if 2 * held > len(sets)}
        found = [(entry_id, title, slug(title, policy).split("-")) for entry_id, title in titled]
        owners: dict[str, int] = {}
        for _, _, tokens in found:
            owners["-".join(tokens)] = owners.get("-".join(tokens), 0) + 1
        self.entries = [entry for entry in found
                        if len(entry[2]) >= TITLE_MIN_TOKENS and owners["-".join(entry[2])] == 1]
        vocabulary = {token for _, _, tokens in self.entries for token in tokens}
        held: dict[str, int] = dict.fromkeys(vocabulary, 0)
        for tokens in sets:
            for token in tokens & vocabulary:
                held[token] += 1
        titled: dict[str, int] = dict.fromkeys(vocabulary, 0)
        for _, _, tokens in self.entries:
            for token in set(tokens):
                titled[token] += 1
        self.anchors: list[list[tuple[str, int, int]]] = []
        self.by_pair: dict[tuple[str, str], list[int]] = {}
        for index, (_, _, tokens) in enumerate(self.entries):
            least = min((held[token], titled[token]) for token in tokens)
            self.anchors.append([(token, *least) for token in dict.fromkeys(tokens)
                                 if (held[token], titled[token]) == least])
            for pair in sorted({(tokens[position], tokens[position + 1]) for position in range(len(tokens) - 1)}):
                self.by_pair.setdefault(pair, []).append(index)
        indexed = _section_index(policy, found, sections, sets)
        self.sections: list[tuple[str, str, list[str]]] = indexed[0]
        self.by_least: dict[str, list[int]] = indexed[1]

    def rare(self, tokens: list[str], distinct: bool) -> int:
        """How many of `tokens` are not common, a repeated one counted once or each time."""
        return len([token for token in (set(tokens) if distinct else tokens) if token not in self.common])


def _section_index(policy: str, found: list[tuple[str, str, list[str]]], sections: list[tuple[str, str]],
                   sets: list[frozenset[str]]) -> tuple[list[tuple[str, str, list[str]]], dict[str, list[int]]]:
    tokenised = [(address, title, slug(title, policy).split("-")) for address, title in sections]
    shapes: dict[frozenset[str], int] = {}
    for _, _, tokens in (*found, *tokenised):
        shape = frozenset(tokens)
        shapes[shape] = shapes.get(shape, 0) + 1
    kept = [section for section in tokenised
            if len(section[2]) >= SECTION_MIN_TOKENS and shapes[frozenset(section[2])] == 1]
    vocabulary = {token for _, _, tokens in kept for token in tokens}
    held: dict[str, int] = dict.fromkeys(vocabulary, 0)
    for tokens in sets:
        for token in tokens & vocabulary:
            held[token] += 1
    titled: dict[str, int] = dict.fromkeys(vocabulary, 0)
    for _, _, tokens in (*found, *tokenised):
        for token in set(tokens) & vocabulary:
            titled[token] += 1
    by_least: dict[str, list[int]] = {}
    for index, (_, _, tokens) in enumerate(kept):
        least = min(tokens, key=lambda token: (held[token], titled[token], token.encode("utf-8")))
        for key in (least, *plurals(least)):
            by_least.setdefault(key, []).append(index)
    return kept, by_least


def _anchored_run(prompt: list[str], title: list[str], anchor: set[str], rare: Callable[[list[str]], int]
                  ) -> tuple[int, int]:
    best, where = 0, 0
    for start, token in enumerate(prompt):
        for column, other in enumerate(title):
            if token != other or (start and column and prompt[start - 1] == title[column - 1]):
                continue
            length = 1
            while (start + length < len(prompt) and column + length < len(title)
                   and prompt[start + length] == title[column + length]):
                length += 1
            held = title[column:column + length]
            if length > best and anchor <= set(held) and (length == len(title) or rare(held) >= 2):
                best, where = length, start
    return best, where


def _answer(items: list[dict[str, Any]], not_shown: int, reason: str | None, missing: list[str]) -> dict[str, Any]:
    return {"items": items, "not_shown": not_shown, "partial": reason is not None, "partial_reason": reason,
            "missing": missing}


def hint(graph: Any, text: str, titles: Callable[[], Titles | None], named: bool = True,
         scope: str | None = None, distinct: bool = True) -> dict[str, Any]:
    judged = judged_text(text)
    if judged is None:
        return _answer([], 0, None, [])
    matcher = _Matcher(graph, judged, scope, distinct)
    addressed, misses = matcher.addresses()
    classes = [addressed]
    missing: list[str] = []
    if not named:
        missing = [NAME, TITLE, NEAR, UNRESOLVED]
    else:
        classes.append(matcher.names())
        wanted = len(matcher.tokens) > 1 or matcher.may_misspell() or matcher.may_misspell_quoted()
        table = titles() if wanted else None
        if wanted and table is None:
            missing = [TITLE, NEAR, UNRESOLVED]
        else:
            classes.append(matcher.titles(table) if table is not None else [])
            classes.append(matcher.near(misses, table))
    items: dict[str, dict[str, Any]] = {}
    for found in classes:
        for item in found:
            items.setdefault(item["address"], item)
    for item in items.values():
        if graph.is_global(item["address"]):
            item[notes.GLOBAL] = True
    reason = notes.READING if missing else None
    unnamed = [] if missing else matcher.unnamed()
    shown, not_shown = notes.fitted(list(items.values()), unnamed, None, reason)
    return _answer(shown + unnamed, not_shown, reason, missing)
