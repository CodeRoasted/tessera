"""The prompt hint's matches (ADR-22): the declared addresses a prompt names, pointers and never answers.

- **The input**: the prompt's first `INPUT_BYTES` bytes of UTF-8, cut back to a code-point boundary; a text that is not
  UTF-8 has no item.
- **The tokens** are the suggestions' (ADR-10.2): the slug's tokens of the text under the project's slug policy, each
  with the prompt's words it comes from (`slug.words`), so a matched span quotes the prompt as written.
- **Four classes, in order**, one item per address, its first class:
  1. *address*: every address-shaped span (`<prefix>-<n>[.<sections>]`, any case, markdown code included) whose prefix
     is declared as written, the global registry's included, and which resolves: a node the tree binds (a global entry
     titled by its primary name, a retired one too), or a retired entry with its chain of successors; an entry
     removed from a temporary registry is no item, and the commit that removed it is never read; any other
     address-shaped span goes to class 4;
  2. *name*: a bound entry of the global registry one of whose names or aliases (declared in its row, bound `active`)
     has slug tokens that occur contiguous and in order in the prompt's tokens, titled by its primary name; the
     project's own Entry (`own_entries`, ADR-22.2) is no item of this class nor of class 4, nor a candidate of class 4,
     its Address written still an item of class 1, and its occurrence still holds its span.
     Case-folding stays (ADR-23.2.1), and two Citation rules hold (ADR-23.2.3): an occurrence with `/` or `\\` just
     before or after its text, or `.` and a word character just after it, is no match (N4, `naming.in_path`); the
     prompt is then read from the left, and at each token position the longest remaining occurrence is taken and the
     scan resumes after it (N7), so a shorter name inside a longer one and a path name nothing. An entry's item spans
     its first occurrence taken; a longer name (more tokens) first, then the earlier first position;
  3. *title*: a resolving entry's title (its root title or its row's) of at least 2 tokens whose slug no other
     resolving entry's title shares, when the prompt holds a contiguous run of at least max(2, ⌈n/2⌉) of its n tokens,
     contiguous in the title too, that holds every token of the title's anchor (ADR-22.2.1); and a section's title of
     at least `SECTION_MIN_TOKENS` tokens whose set of tokens no other node's title has, when the prompt holds every one
     of its tokens, each as written or plural, in any order, the item naming the section, its `why` `section title
     "<title>"`, its span the prompt's text from the first of those tokens to the last. A title the prompt holds
     whole first, then the longer run, then the earlier position;
  4. *near*: "did you mean" (`suggestions.candidates`, unchanged) for each address-shaped span that does not resolve,
     with the code its resolution is refused with; and for each span of at most `NEAR_SPAN_BYTES` bytes between
     backticks or double quotes on one line that overlaps no match of classes 1 to 3, the name it misspells, if any
     (ADR-22.2.3): its tokens the name's, as many and in order, each as written or plural but one word, of at least
     `QUOTED_MIN` code points, one edit from the name's token of at least `MISSPELT_MIN`, with its first code point,
     and written in prose (`prose`) in no resolving Entry's document; spans in prompt order, each span's suggestions
     in their order; a padded span (`DN-003`) is read as `brief` reads it, its unpadded reading its near item when that reading
     resolves.
- **What it cannot resolve, it names** (ADR-22.2, RUL-167.9): every address-shaped span the four classes leave with no
  item is an item of class `unresolved`, in prompt order, its `why` what it is (`removed by <c12>`, `never granted in
  <key>, counter <n>`, `above this clone's ledger view at counter <n>`, `released`, `no registry here has the prefix
  <P>`); a span in a former prefix (ADR-1.2) is read through its one rewrite, as a padded span is, that rewrite its
  near item when it resolves, else the span named with what the rewrite is; the note names them on one line after
  the items (`foundation.notes`), outside the item bound.

  Ties by address in UTF-8 byte order. Never "did you mean" over the prompt's other words.
- **A token's use** (ADR-22.2.1) is a pair of counts over the judged tree: how many resolving entries have a document
  holding it (a directory registry's entry its file, a file registry's its row, read with the slug's tokens and counted
  once per document), then how many titles of the title table hold it; pairs order by the first, then the second. **A
  title's anchor** is the set of its tokens of least use: one token in general, several when they tie on both counts.
- **The title table** (`Titles`) is the one part computed from every entry; the engine keeps it per judged tree,
  keyed by what it is computed from (`title_key`), in memory only. It is summed from each document's two token sets
  (`Corpus`, `TokenSets`, `Sets`), every token it holds and the tokens it writes in prose (`prose`), the misspelling
  guard's: two derived-index records keyed by the document's blob id (a row's own `sha256:` digest) and the slug
  policy, under the build's directory, written only by the engine's background build, so a hint writes no record. A
  prompt tokenises at most `PROMPT_TOKENISE_BYTES` of documents whose sets the index lacks (`slug.token_set`, the
  ASCII fast path, and the markdown parse `prose` reads); past that bound the table is incomplete.
- **Whole, partial or absent** (ADR-22.2.4): an answer is whole, or partial, `"partial": true` with its reason
  `"partial_reason"` and the classes it lacks, `"missing"`, in class order (`notes.CLASSES`); a partial answer's items
  are a subsequence of the whole answer's, never an item it would not have. `unfetched`, a clone that shows no fetch of
  the ledgers, has no item (`unfetched`); `reading` (`notes.READING`) holds the address and name classes while the
  title table is incomplete, and the address class alone, without the Global registry's addresses, while the Global
  registry's creation the answer needs is not read (`named` False). A whole answer's reason is null, its `"missing"`
  `[]`.
- **The bounds** (`foundation.notes`): titles cut at 96 bytes, the items the note shows and how many it leaves out,
  and the notice's labels.

Every item is `{"address", "title", "class", "span", "why", "superseded_by", "cut", "anchor"}`: `span` the prompt's
text it matched (each run of ASCII whitespace written as one space), `why` the note's parenthesis (None for a node an
address names), `superseded_by` the chain of a retired entry ([] otherwise), `cut` whether the title was cut, `anchor`
a title item's anchor tokens in title order, each `{"token", "documents", "titles"}` with its two counts ([] in the other
classes; the note never shows it). Nothing in an item is a
node's text: a title, an address and the prompt's own words."""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING, Any, Callable, NamedTuple

from ..documents.forms import form_key
from ..documents.rows import row_slice
from ..foundation import notes
from ..documents import address as grammar
from ..foundation.errors import CLONE, RETIRED_SUGGESTION, STATE_SUGGESTIONS, TesseraError
from ..foundation.gitio import failed
from ..foundation.slug import slug, token_set, words
from ..foundation.spelling import distance
from ..documents.markdown import Block, parse
from ..registries.entries import BOUND, REMOVED, RETIRED
from ..registries.ledger import ACTIVE
from . import naming, scopes, suggestions
from .citations import foreign_line, markdown_code, scan_line
from .resolution import global_row, relaxed_reading, unpadded

if TYPE_CHECKING:
    from ..registries.index import DerivedIndex
    from .brief import Graph

INPUT_BYTES = 32768
PROMPT_TOKENISE_BYTES = 256 * 1024
WORDS = "words"
PROSE = "prose"
NEAR_SPAN_BYTES = 64
TITLE_MIN_TOKENS = 2
SECTION_MIN_TOKENS = 3
ADDRESS = notes.ADDRESS
NAME = notes.NAME
TITLE = notes.TITLE
NEAR = notes.NEAR
UNRESOLVED = notes.UNRESOLVED
_SHAPE = r"[A-Za-z][A-Za-z0-9]{0,7}-0*[1-9][0-9]*"
_SHAPED = re.compile(rf"(?<![A-Za-z0-9_-])(?<!::){_SHAPE}")
_QUOTED = re.compile(r"`([^`\n]+)`|\"([^\"\n]+)\"")
_SPACE = re.compile("[\t\n\v\f\r ]+")
_LINE_END = re.compile("\r\n|\n|\r")
_DOUBLE_QUOTED = re.compile('"[^"]*"')
PLURAL_MIN = 4
"""The code points a name's token holds at least to match with `es` after it, and, ending in `y`, with `ies` in place
of its `y` (ADR-22.2.2)."""
MISSPELT_MIN = 6
"""The code points a prompt word and a name's token each hold at least for the word to be read as its misspelling
(ADR-22.2.2)."""
QUOTED_MIN = 5
"""The code points the misspelt word of a quoted or code span holds at least, the name's token holding
`MISSPELT_MIN` (ADR-22.2.3): the quotes are the evidence for the one code point less."""


def plurals(token: str) -> tuple[str, ...]:
    """The plural forms a name's token also matches in the name class (ADR-22.2.2): `s` after it; for a token of at
    least `PLURAL_MIN` code points, `es` after it, and `ies` in place of a final `y`."""
    forms = [token + "s"]
    if len(token) >= PLURAL_MIN:
        forms.append(token + "es")
        if token.endswith("y"):
            forms.append(token[:-1] + "ies")
    return tuple(forms)


def _written_as(written: str, token: str) -> bool:
    """Whether the prompt's token `written` is a name's `token`, or one of its `plurals`."""
    return written == token or written in plurals(token)


def _code_ranges(text: str) -> list[tuple[int, int]]:
    """The prompt's markdown code (`citations.markdown_code`) as character ranges of `text`: each line of a code block
    whole, and each code span."""
    starts = [0, *(match.end() for match in _LINE_END.finditer(text))]
    lines, spans = markdown_code(parse(text.encode("utf-8"), tables=True))
    out = [(starts[line - 1], starts[line] if line < len(starts) else len(text)) for line in lines]
    out += [(starts[line - 1] + low, starts[line - 1] + high) for line, ranges in spans.items() for low, high in ranges]
    return out


def prose(data: bytes) -> str:
    """What a document writes in prose (ADR-22.2.2, the guard reads prose): its text with its markdown code
    (`citations.markdown_code`: each line of a code block, fenced or indented, and each code span) and each
    double-quoted span blanked. A double-quoted span runs from one `"` to the next within one paragraph, across its
    line breaks: a paragraph or a heading is one, a table's row is one, and so is each other line; a `"` left with no
    partner in its paragraph blanks nothing. Code is blanked first, so a `"` inside a code span pairs with nothing.
    A blanked character or span becomes a space, so no two words around it join."""
    document = parse(data, tables=True)
    code, spans = markdown_code(document)
    lines: dict[int, str] = {}
    for source in document.source:
        text = "" if source.number in code else source.text
        for low, high in spans.get(source.number, ()):
            text = text[:low] + " " * (high - low) + text[high:]
        lines[source.number] = text
    paragraph: dict[int, int] = {}

    def visit(block: Block) -> None:
        if block.kind in ("paragraph", "heading"):
            for content in block.lines:
                paragraph[content.line] = block.lines[0].line
        for child in block.children:
            visit(child)

    visit(document.root)
    out: list[str] = []
    run: list[str] = []
    for number in sorted(lines):
        run.append(lines[number])
        following = number + 1
        if number not in paragraph or paragraph.get(following) != paragraph[number]:
            out.append(_DOUBLE_QUOTED.sub(" ", "\n".join(run)))
            run = []
    return "\n".join(out)


def judged_text(text: str) -> str | None:
    """The prompt's first `INPUT_BYTES` bytes, cut back to a code-point boundary; None when it is not UTF-8."""
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        return None
    if len(data) <= INPUT_BYTES:
        return text
    end = INPUT_BYTES
    while end > 0 and data[end] & 0xC0 == 0x80:
        end -= 1
    return data[:end].decode("utf-8")


def _quoted(text: str) -> str:
    return _SPACE.sub(" ", text)


def _item(address: str, title: str | None, kind: str, span: str, why: str | None,
          chain: list[dict[str, Any]] | None = None, anchor: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """An item of the note: the node it names by `address` and the Address of that node's Entry, `entry`, null for an
    unresolved span, which names no node (ADR-12.2)."""
    cut, was_cut = notes.cut_title(title) if title is not None else (None, False)
    return {"address": address, "entry": None if kind == UNRESOLVED else grammar.entry_of(address), "title": cut,
            "class": kind, "span": _quoted(span), "why": why, "superseded_by": chain or [], "cut": was_cut,
            "anchor": anchor or []}


def _successor_why(chain: list[dict[str, Any]], named: bool = False) -> str:
    """`retired`, then the chain's last hop when the ledger names a successor; a global entry's (`named`) by
    its name alone, never its number (ADR-23.2.10)."""
    if not chain:
        return "retired"
    last = chain[-1]
    title = f'"{notes.cut_title(last["title"])[0]}"' if last["title"] is not None else ""
    if named and title:
        return f"retired; superseded by {title}"
    return f"retired; superseded by {last['address']}{' ' + title if title else ''}"


def own_entries(source: Any) -> frozenset[str]:
    """The project's own Entry (ADR-22.2): the Address of each Global entry one of whose names or aliases, declared in
    the judged tree and bound by its Ledger (`bound_names`), has the slug of `project.name` under the project's slug
    policy; none when the project declares no Global registry, or no name has that slug."""
    wanted = slug(source.project, source.slugs)
    return frozenset(entry_id for name, entry_id in source.bound_names() if slug(name, source.slugs) == wanted)


def _own_shaped(scope: str) -> re.Pattern[str]:
    """An address-shaped span written after the scope `scope`, as one span (ADR-30.2.6)."""
    return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(scope)}::{_SHAPE}")


class _Matcher:
    def __init__(self, graph: Any, text: str, scope: str | None):
        self.graph = graph
        self.text = text
        self.scope = scope
        """The source's own scope: an address-shaped span written after it is read as the span alone (ADR-30.2.6)."""
        self.own = own_entries(graph)
        """The project's own Entry, no item of the name or near classes and no near candidate (ADR-22.2)."""
        self.keys: list[tuple[str, str | None, list[str]]] = []
        """Each name the name class reads (`names`): its Entry's Address, the Entry's primary name and its tokens."""
        self._index: dict[tuple[str, int], list[tuple[str, int, int]]] | None = None
        self.tokens = words(text, graph.slugs)
        self.starts: dict[str, list[int]] = {}
        for position, (token, _, _) in enumerate(self.tokens):
            self.starts.setdefault(token, []).append(position)
        self.matched: list[tuple[int, int]] = []
        self.unresolved: dict[int, tuple[str, str, str]] = {}
        """Each address-shaped span with no item yet, by its start: the span as read, as written and what it is
        (ADR-22.2)."""

    def span(self, first: int, last: int) -> tuple[str, int, int]:
        """The prompt's text from token `first`'s word to token `last`'s."""
        start, end = self.tokens[first][1], self.tokens[last][2]
        return self.text[start:end], start, end

    def foreign(self) -> list[dict[str, Any]]:
        """Class 1's foreign Addresses (ADR-33.2.9), in prompt order: each `<scope>::<Address>` of a declared scope
        that resolves in its fetched store; an id written after `::` is never read as a local one."""
        found = []
        for start, end, scope, address in foreign_line(self.text, []):
            if scope == self.scope or not self.graph.foreign_resolves(scope, address):
                continue
            self.matched.append((start, end))
            found.append(_item(f"{scope}::{address}", None, ADDRESS, self.text[start:end], None))
        return found

    def shaped(self) -> list[tuple[int, int, str, str]]:
        """Each address-shaped span of the prompt, in prompt order: its start and end, the span as read and as written.
        One written after the source's own scope is read as what follows `::` (ADR-30.2.6), and written whole."""
        found = [(start, end, written, written) for start, end, written in scan_line(self.text, _SHAPED, [])]
        if self.scope is not None:
            cut = len(self.scope) + 2
            found += [(start, end, written[cut:], written)
                      for start, end, written in scan_line(self.text, _own_shaped(self.scope), [])]
        return sorted(found)

    def addresses(self) -> tuple[list[dict[str, Any]], list[tuple[int, str, str, str]]]:
        """Class 1's items in prompt order, and the address-shaped spans that do not resolve, each as read, with its
        refusal code and as written, for class 4; each span that resolves neither is kept with what it is
        (`unresolved`, ADR-22.2). A span is read as `shaped` reads it, and its item names it as written."""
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
        """Every position at which `wanted` occurs contiguous in the prompt's tokens, each token as written or in one of
        its `plurals` (ADR-22.2.2), and N4 does not refuse its text (`naming.in_path`): no `/` or `\\` just before or
        after it, no `.` and a word character just after it."""
        width = len(wanted)
        found = []
        for position in sorted({position for form in (wanted[0], *plurals(wanted[0]))
                                for position in self.starts.get(form, ())}):
            if position + width <= len(self.tokens) and all(
                    _written_as(self.tokens[position + offset][0], wanted[offset]) for offset in range(1, width)):
                _, start, end = self.span(position, position + width - 1)
                if not naming.in_path(self.text, start, end):
                    found.append(position)
        return found

    def names(self) -> list[dict[str, Any]]:
        """Class 2: every bound global entry by each name and alias its row declares and the ledger binds `active`,
        matched by slug tokens (ADR-22, ADR-23.2.1). Every occurrence
        N4 does not refuse is read from the left, and at each token position the longest (in tokens) is taken and
        the scan resumes after it (N7), so no match overlaps another; occurrences tied at the longest are taken
        together, as their spans are the same. An entry's item is its first taken occurrence. The project's own Entry
        (`own_entries`) is matched as any other, so its occurrence holds its tokens and its span, and gives no item
        (ADR-22.2)."""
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
        """The near item of a span in a former prefix whose one rewrite resolves (ADR-22.2): that Address, titled, `did
        you mean, for "<argument>"`, a retired one marked with its chain; its span `span`, as written."""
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
        """The class `unresolved` (ADR-22.2, RUL-167.9): each address-shaped span no class gave an item, in prompt
        order, with what it is and `highest`, the highest Address the source holds of the Registry its prefix names,
        None where that prefix names no Registry the source shows an Entry of (ADR-30.2.6)."""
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
            run, position = _anchored_run(prompt, tokens, {token for token, _, _ in anchor})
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
        """The sections whose whole title the prompt holds (ADR-22.2, class 3): read only those `table` indexes under a
        token the prompt holds, each title token found as written or plural, with its sort key; whole, so first."""
        held = set(prompt)
        out = []
        for index in sorted({index for token in held for index in table.by_least.get(token, ())}):
            address, title, tokens = table.sections[index]
            positions = []
            for token in dict.fromkeys(tokens):
                found = [at for written in (token, *plurals(token)) for at in self.starts.get(written, ())]
                if not found:
                    break
                positions.append(min(found))
            else:
                text, start, end = self.span(min(positions), max(positions))
                self.matched.append((start, end))
                out.append(((False, -len(tokens), min(positions), address.encode("utf-8")),
                             _item(address, title, TITLE, text, f'section title "{_quoted(title)}"')))
        return out

    def _quoted_spans(self) -> list[tuple[str, int, int]]:
        """Each span of at most `NEAR_SPAN_BYTES` bytes between backticks or double quotes on one line, blank ones
        aside, that overlaps no match taken so far: its text and its character range."""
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
        """Class 4: "did you mean" for each address-shaped span that does not resolve, and the name each quoted span
        misspells (`_quoted_misspelling`), in prompt order; then the prompt's misspellings of a name (`misspelt`). The
        title table's words, `table`, guard both misspellings: with no table, none is read."""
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
        """Each token of at least `MISSPELT_MIN` code points of a name the name class reads, the project's own Entry's
        left out, by its first code point and its length: the token, its name's place in `keys` and its place in the
        name (ADR-22.2.2); built once, after `names`."""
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
        """The names the quoted span `argument`, at `start`, misspells (ADR-22.2.3): those whose tokens are the span's
        tokens, as many and in order, each as written or plural (`_written_as`) but one word, at distance 1 from the
        name's token with its first code point, of at least `QUOTED_MIN` code points, the token of at least
        `MISSPELT_MIN` (`_near_tokens`), and written in prose by no resolving Entry's document (`Titles.written`).
        Ties by Address; the project's own Entry is no candidate (`_spellings`)."""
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
        """Whether a quoted span holds a word that misspells a name's token as `_quoted_misspelling` reads one: the
        prompt then reads the title table, whose words guard it."""
        index = self._spellings()
        return any(self._near_tokens(index, token, QUOTED_MIN)
                   for _, start, end in self._quoted_spans()
                   for token, low, high in self.tokens if start <= low and high <= end)

    @staticmethod
    def _near_tokens(index: dict[tuple[str, int], list[tuple[str, int, int]]], word: str,
                     least: int = MISSPELT_MIN) -> list[tuple[int, int]]:
        """The names' tokens `word`, of at least `least` code points, misspells: those of `index` with its first code
        point, within 1 of its length, at distance 1 from it; each as its name's place in `keys` and its place in the
        name."""
        if len(word) < least:
            return []
        return [(place, at) for length in (len(word) - 1, len(word), len(word) + 1)
                for token, place, at in index.get((word[0], length), ()) if distance(word, token) == 1]

    def may_misspell(self) -> bool:
        """Whether a prompt word outside the matches taken so far misspells a name's token (`_near_tokens`): a prompt of
        one word then reads the title table, whose words the misspellings need."""
        index = self._spellings()
        return any(self._near_tokens(index, token) and not any(low < end and start < high
                                                                for low, high in self.matched)
                   for token, start, end in self.tokens)

    def misspelt(self, table: Titles, read: list[tuple[int, int]]) -> list[dict[str, Any]]:
        """Class 4's misspellings, after its spans (ADR-22.2.2): each name whose tokens occur contiguous in the prompt,
        each as written or plural (`_written_as`), but one prompt word at distance 1 from the name's token, with its
        first code point, both of at least `MISSPELT_MIN` code points (`_near_tokens`); that word in no match of classes
        1 to 3 and no span `read` (the quoted spans this class read), outside markdown code (`_code_ranges`), and
        written in prose by no resolving Entry's document (`Titles.written`). One item per name and span, its span the
        name's words in the prompt, `did you mean, for "<span>"`, in prompt order, ties by Address. The project's own
        Entry is no candidate (`_spellings`)."""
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


UNRESOLVING = (STATE_SUGGESTIONS["removed"], STATE_SUGGESTIONS["released"])
"""What ends a suggestion's `why` that resolves no node: a padded span's reading as a removed or released Entry is no
near item, and the span is named unresolved (ADR-22.2)."""


FORMER = "former"
"""The class 4 code of a span in a former prefix whose one rewrite resolves: its near item is that rewrite."""
QUOTED = "quoted"
"""The class 4 code of a quoted or code span: its near items are the names it misspells (ADR-22.2.3)."""
UNDECLARED = "undeclared"
"""The class 4 code of an address-shaped span in a prefix no registry declares, read as no former one: its near items
are `E-RESOLVE-ADDRESS`'s candidates, the declared prefixes near its own (`suggestions.addressed`)."""


class Removed(NamedTuple):
    """A removed Entry, by the commit its Ledger row records, None when it records none (ADR-22.2)."""

    commit: str | None


def _former(graph: Graph, token: str) -> str | None:
    """`token` in a former prefix (ADR-1.2) read through its one rewrite to the declared prefix (ADR-22.2); None for a
    prefix that is no former one, or that two ledgers own, which no one rewrite reads."""
    prefix = token.split("-", 1)[0]
    owners = graph.state.former_prefixes().get(prefix)
    if not owners or len(owners) != 1:
        return None
    return owners[0][1] + token[len(prefix):]


def removal_words(removal: Removed) -> str:
    """What a removed Entry is: removed, by the commit its Ledger row records, never walked for (ADR-22.2)."""
    return f"removed by {removal.commit[:12]}" if removal.commit is not None else "removed"


def refusal_words(refusal: TesseraError) -> str:
    """What an address-shaped span is when the refusal of its resolution says it alone: `released`, or the refusal's
    own words."""
    if not refusal.is_list and refusal.diagnostics[0].code == "E-RESOLVE-RELEASED":
        return "released"
    return refusal.diagnostics[0].message


def _refused(graph: Graph, token: str, refusal: TesseraError) -> str:
    """What an address-shaped span of a declared prefix is when its resolution is refused (ADR-22.2): a number never
    granted, said as `check` says it (above this clone's Ledger view in a clone of a remote), a released one, a padded
    one by its reading, or the refusal's own words."""
    code = refusal.diagnostics[0].code if not refusal.is_list else ""
    padded = unpadded(graph.state, token) or _former(graph, token)
    if padded is not None:
        held = graph.entry_of(padded)
        if held is not None and held[1].state == REMOVED:
            return f"reads as {padded}, {removal_words(Removed(held[1].row.removed_by))}"
        try:
            graph.resolve(padded)
        except TesseraError as reading:
            return f"reads as {padded}, {_refused(graph, padded, reading)}"
        return f"reads as {padded}"
    if code == "E-RESOLVE-UNKNOWN":
        parsed = grammar.parse(token)
        global_ = graph.is_global(token)
        registry = graph.state.names if global_ else graph.prefixes[parsed.prefix]
        head = graph.names.head if global_ else graph.judgements[registry.key].head
        counter = head.counter if head is not None else registry.counter_start - 1
        if not graph.state.local_mode and parsed.number > counter:
            return f"above this clone's ledger view at counter {counter}"
        return f"never granted in {registry.key}, counter {counter}"
    return refusal_words(refusal)


class Clone:
    """A clone's judged tree, `brief.Graph`, as the hint asks a source of a Judged tree (ADR-30.2.6): what the
    matcher reads, each question answered from the clone's judgement. An imported Knowledge base answers the same
    questions from its file (`engine.imported.Imported`); the matcher above them is one."""

    def __init__(self, graph: Graph):
        self.graph = graph
        self.slugs = graph.state.slugs
        self.project = graph.state.project

    def bound_names(self) -> list[tuple[str, str]]:
        """Each name or alias the judged tree declares that its Ledger binds, with the Address it is bound to."""
        if self.graph.state.names is None:
            return []
        judgement = self.graph.names
        bindings = judgement.bindings()
        return [(name, judgement.registry.entry_id(bindings[name].number)) for name in judgement.declared()
                if name in bindings]

    def name_keys(self) -> list[tuple[str, str, str | None]]:
        """Each name the name class reads (ADR-22, ADR-23.2.1), in the order the tree declares them: a name or alias
        of the name set the Ledger binds `active` to a bound Global entry, with that Entry's Address and its primary
        name."""
        graph, state = self.graph, self.graph.state
        if state.names is None:
            return []
        judgement = graph.names
        bindings = judgement.bindings()
        held = naming.name_set(state, judgement).addresses
        titles: dict[int, str | None] = {}
        keys = []
        for name in judgement.declared():
            bound = bindings.get(name)
            if (name not in held or bound is None or bound.state != ACTIVE
                    or judgement.entries.get(bound.number) != BOUND):
                continue
            if bound.number not in titles:
                row = global_row(graph.tree, judgement, bound.number)
                titles[bound.number] = row["name"] if row is not None else None
            keys.append((name, held[name], titles[bound.number]))
        return keys

    def read(self, written: str) -> str:
        """`written` as the Address it reads as under the cite policy `relaxed` (ADR-7.2), else as written."""
        return relaxed_reading(self.graph.state, written) or written

    def declares(self, prefix: str) -> bool:
        state = self.graph.state
        return prefix in self.graph.prefixes or prefix == (state.names.prefix if state.names else None)

    def highest_of(self, prefix: str) -> str | None:
        """The highest Address `list` gives of the Registry of `prefix` (`brief.highest_entry`), None for a prefix no
        Registry declares."""
        from .brief import highest_entry

        state = self.graph.state
        if state.names is not None and prefix == state.names.prefix:
            return highest_entry(self.graph, state.names.key)
        key = next((key for key, registry in state.registries.items() if registry.prefix == prefix), None)
        return highest_entry(self.graph, key) if key is not None else None

    def is_global(self, address: str) -> bool:
        return self.graph.is_global(address)

    def removed(self, address: str) -> Removed | None:
        held = self.graph.entry_of(address)
        return Removed(held[1].row.removed_by) if held is not None and held[1].state == REMOVED else None

    def resolve(self, address: str) -> dict[str, Any]:
        return self.graph.resolve(address)

    def resolve_span(self, token: str) -> dict[str, Any]:
        """The resolution of an address-shaped span of a prompt, as `brief` resolves its argument: a padded one in a
        prefix read `strict` is refused `E-RESOLVE-ADDRESS`, read as its Address by "did you mean"."""
        return self.graph.resolve(token)

    def title_of(self, address: str) -> str | None:
        """The title an item gives the node at `address`: a Global entry's primary name, else the node's title as the
        judged tree locates it; None where it locates none."""
        graph = self.graph
        if graph.is_global(address):
            row = global_row(graph.tree, graph.names, grammar.parse(address).number)
            return row["name"] if row is not None else None
        node = graph.span_of(address)
        return node.title if node is not None else None

    def unresolved_why(self, token: str, refusal: TesseraError) -> str:
        return _refused(self.graph, token, refusal)

    def rewrite(self, token: str) -> str | None:
        return _former(self.graph, token)

    def undeclared_why(self, prefix: str) -> str:
        """What an address-shaped span is whose prefix no Registry declares, now or formerly (ADR-22.2)."""
        return f"{notes.UNDECLARED}{prefix}"

    def foreign_resolves(self, scope: str, address: str) -> bool:
        """Whether `<scope>::<address>` names a declared scope and resolves in its fetched store (ADR-33.2.9)."""
        graph = self.graph
        if scope not in graph.state.scopes:
            return False
        view = scopes.opened(graph.git, graph.index, scope)
        if view is None or view.state is None:
            return False
        try:
            scopes.resolved(view, address, False)
        except TesseraError:
            return False
        return True

    def candidates(self, argument: str, code: str, excluded: frozenset[str]) -> tuple[dict[str, Any], ...]:
        return suggestions.candidates(self.graph, argument, code, excluded)

    def addressed(self, argument: str, excluded: frozenset[str]) -> tuple[dict[str, Any], ...]:
        return suggestions.addressed(self.graph, argument, excluded)


def document_blob(data: bytes) -> str:
    """A row's own key: the `sha256:` digest of its bytes, which no blob id git gives an object can equal."""
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Corpus:
    """What a title table is computed from, read from a judged tree in registry then number order: each resolving
    entry's document (a directory registry's entry its file as the tree would commit it, keyed by its blob id; a file
    registry's its row, keyed by `document_blob`), read but never tokenised nor parsed, so it costs reads only; and,
    from `titled`, every resolving entry's title (its root title or its row's), which parses each document whose node
    table the index lacks, so a prompt reads them only within its bound."""

    def __init__(self, graph: Graph):
        self.graph = graph
        self.policy = graph.state.slugs
        self.located: list[tuple[Any, Any]] = []
        self.documents: list[tuple[str, bytes]] = []
        for key in sorted(graph.state.registries):
            registry = graph.state.registries[key]
            judgement = graph.judgements[key]
            resolving = [judgement.entries[number] for number in sorted(judgement.entries)
                         if judgement.entries[number].resolves and judgement.entries[number].declares]
            if registry.is_file:
                data = graph.document(registry, registry.path)
                table = graph.index.rows(data, registry)
                for entry in resolving:
                    row = table.find(entry.key) if data is not None else None
                    if row is not None:
                        piece = row_slice(data, row)
                        self.located.append((registry, entry))
                        self.documents.append((document_blob(piece), piece))
            else:
                paths = [entry.path for entry in resolving]
                blobs, contents = graph.tree.blobs(paths), graph.tree.read_many(paths)
                for entry in resolving:
                    if contents[entry.path] is not None:
                        self.located.append((registry, entry))
                        self.documents.append((blobs[entry.path], contents[entry.path]))

    def titled(self, between: Callable[[], None]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
        """Each located entry's id and title, where it has one, and each of its sections' Address and title, where it
        has one; `between` runs before each entry."""
        entries, sections = [], []
        for registry, entry in self.located:
            between()
            spans = self.graph.spans(registry, entry)
            if spans and spans[0].title:
                entries.append((entry.entry_id, spans[0].title))
            sections.extend((span.address, span.title) for span in spans[1:] if span.title)
        return entries, sections


class Sets(NamedTuple):
    """A document's two token sets: `words`, every token it holds (ADR-22.2.1), which the anchor counts read, and
    `prose`, the tokens of what it writes in prose (`prose`), which the misspelling guard reads (ADR-22.2.2)."""

    words: frozenset[str]
    prose: frozenset[str]


def sets_of(data: bytes, policy: str) -> Sets:
    """A document's two token sets (`Sets`) under the slug policy `policy`, read from its bytes."""
    return Sets(token_set(data.decode("utf-8", "replace"), policy), token_set(prose(data), policy))


class TokenSets:
    """Each document's token sets (ADR-22.2.1, ADR-22.2.2): the derived index's `words` and `prose` records, each keyed
    by the document's blob id and the slug policy, under the build's directory, and in memory the sets of the documents
    the last table was built from, the ones a prompt tokenised among them. The memory map is replaced whole, never
    mutated, so concurrent builds share it without a lock."""

    def __init__(self, index: DerivedIndex) -> None:
        self.index = index
        self._memory: dict[tuple[str, str], Sets] = {}

    @staticmethod
    def key(policy: str, blob: str) -> dict[str, str]:
        return {"slugs": policy, "blob": blob}

    def known(self, corpus: Corpus) -> list[Sets | None]:
        """Each document's sets, from memory or the index; None where neither holds both."""
        memory = self._memory
        out: list[Sets | None] = []
        for blob, _ in corpus.documents:
            sets = memory.get((corpus.policy, blob))
            if sets is None:
                key = self.key(corpus.policy, blob)
                words = self.index.get(WORDS, key, frozenset)
                written = self.index.get(PROSE, key, frozenset) if words is not None else None
                sets = Sets(words, written) if written is not None else None
            out.append(sets)
        return out

    def complete(self, corpus: Corpus, known: list[Sets | None], record: bool,
                 between: Callable[[], None]) -> list[Sets]:
        """Every document's sets, tokenising each document `known` lacks; `record`, the background build's, writes
        each as its `words` and `prose` records, a prompt's keeps them in memory only; `between` runs before each
        document tokenised. Neither is kept once the request's reader has failed (ADR-29.2.2)."""
        out = []
        for (blob, data), sets in zip(corpus.documents, known):
            if sets is None:
                between()
                sets = sets_of(data, corpus.policy)
                if record:
                    key = self.key(corpus.policy, blob)
                    self.index.put(WORDS, key, sorted(sets.words), sets.words)
                    self.index.put(PROSE, key, sorted(sets.prose), sets.prose)
            out.append(sets)
        if not failed():
            self._memory = {(corpus.policy, blob): sets for (blob, _), sets in zip(corpus.documents, out)}
        return out


def missing_bytes(corpus: Corpus, known: list[Sets | None]) -> int:
    return sum(len(data) for (_, data), sets in zip(corpus.documents, known) if sets is None)


class Titles:
    """One judged tree's title table: every resolving entry's title of at least `TITLE_MIN_TOKENS` tokens whose slug no
    other resolving entry's title shares, with its tokens, its anchor (each token of least use with its two counts, in
    title order, each once, ADR-22.2.1), and the entries each pair of adjacent tokens occurs in, since a run of at least
    2 tokens holds one; and every section title the class reads whole (`sections`, `by_least`); from a corpus's
    `titled` entries and sections and its documents' token sets (`Sets`). A function of
    `title_key`'s inputs alone, so the engine keeps it per key (ADR-22: the hint's token tables kept per judged tree)."""

    def __init__(self, policy: str, titled: list[tuple[str, str]], documents: list[Sets],
                 sections: list[tuple[str, str]] = ()):
        self.written: frozenset[str] = frozenset().union(*(document.prose for document in documents))
        """Every token some resolving Entry's document writes in prose (`prose`): a prompt word outside it is one this
        repository never writes, which a misspelling must be (ADR-22.2.2); a word the documents only quote or show as
        code guards nothing."""
        sets = [document.words for document in documents]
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
        """Each section whose title has at least `SECTION_MIN_TOKENS` tokens and a set of tokens no other node's title
        has (ADR-22.2, class 3): its Address, its title and its tokens."""
        self.by_least: dict[str, list[int]] = indexed[1]
        """Each section of `sections` by its token of least use, and by that token's plurals: a prompt reads only the
        sections whose rarest token it holds."""


def _section_index(policy: str, found: list[tuple[str, str, list[str]]], sections: list[tuple[str, str]],
                   sets: list[frozenset[str]]) -> tuple[list[tuple[str, str, list[str]]], dict[str, list[int]]]:
    """The title table's sections (`Titles.sections`) and their index by least-used token (`Titles.by_least`): a
    token's use is how many documents hold it, then how many node titles, `found`'s and the sections', ties by
    bytes."""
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


def title_key(graph: Graph) -> str:
    """What a title table is computed from: the slug policy, each registry's form or row declaration, and each
    resolving entry's id, row key and the blob id of its document as the judged tree holds it; never a version, since
    the table lives in one engine's memory, of one build."""
    state = graph.state
    lines = [f"slugs {state.slugs}"]
    for key in sorted(state.registries):
        registry = state.registries[key]
        judgement = graph.judgements[key]
        form = registry.rows.key_text() if registry.is_file else form_key(registry.form, registry.slugs)
        lines.append(f"registry {key} {registry.prefix} {form}")
        resolving = [judgement.entries[number] for number in sorted(judgement.entries)
                     if judgement.entries[number].resolves and judgement.entries[number].declares]
        paths = [registry.path if registry.is_file else entry.path for entry in resolving]
        blobs = graph.tree.blobs(sorted(set(paths)))
        lines.extend(f"entry {entry.entry_id} {entry.key} {path} {blobs[path]}" for entry, path in zip(resolving, paths))
    return hashlib.sha256("\n".join(lines).encode("utf-8", "surrogateescape")).hexdigest()


def _anchored_run(prompt: list[str], title: list[str], anchor: set[str]) -> tuple[int, int]:
    """The longest run of tokens contiguous in both that holds every token of `anchor`, and its earliest position in
    the prompt; (0, 0) when none does. Only maximal runs are read: a run holding the anchor lies in a maximal one,
    which holds it too and is at least as long."""
    best, where = 0, 0
    for start, token in enumerate(prompt):
        for column, other in enumerate(title):
            if token != other or (start and column and prompt[start - 1] == title[column - 1]):
                continue
            length = 1
            while (start + length < len(prompt) and column + length < len(title)
                   and prompt[start + length] == title[column + length]):
                length += 1
            if length > best and anchor <= set(title[column:column + length]):
                best, where = length, start
    return best, where


def unfetched(text: str) -> dict[str, Any]:
    """The answer in a clone that shows no fetch of the ledgers (ADR-22.2.4), read before any projection: partial,
    `unfetched`, every class missing and no item, since no Address can be told granted there; a text that is not UTF-8
    has the whole answer, no item, which no table changes."""
    if judged_text(text) is None:
        return _answer([], 0, None, [])
    return _answer([], 0, notes.UNFETCHED, list(notes.CLASSES))


def _answer(items: list[dict[str, Any]], not_shown: int, reason: str | None, missing: list[str]) -> dict[str, Any]:
    return {"items": items, "not_shown": not_shown, "partial": reason is not None, "partial_reason": reason,
            "missing": missing}


def hint(graph: Any, text: str, titles: Callable[[], Titles | None], named: bool = True,
         scope: str | None = None) -> dict[str, Any]:
    """The items the note shows over `graph`, a source of a Judged tree (`Clone`, or an imported Knowledge base's
    `Imported`), in order, how many it leaves out (`not_shown`), and whether the answer is `partial`, with its
    `partial_reason` and the classes it lacks, `missing` (ADR-22.2.4). `titles` gives the judged tree's title
    table, read only when the prompt holds two adjacent tokens or a word that may misspell a name
    (`_Matcher.may_misspell`, `_Matcher.may_misspell_quoted`), or None while it is incomplete: the answer is then
    `reading`, the address and name classes only, since near reads the spans the title class matched (ADR-22.2.1).
    `named` False, the Global registry's creation not read: the answer is `reading`, the address class alone, and the
    title table is not read; the Global registry's head is then None, so each of its Addresses is refused, counter 0,
    and left with the classes a partial answer lacks (near, unresolved), never an item the whole answer would not
    have. A partial answer names no unresolved span.
    A global entry's item carries `"global": true`, which the note and the notice read to name it by its name, never
    its number; its `address` stays (ADR-23.2.10). `scope`, the source's own scope: an address-shaped span written
    after it, in any case, is read as the span alone, and its items name the span as written (ADR-30.2.6)."""
    judged = judged_text(text)
    if judged is None:
        return _answer([], 0, None, [])
    matcher = _Matcher(graph, judged, scope)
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
    shown, not_shown = notes.fitted(list(items.values()), unnamed, CLONE.get(), reason)
    return _answer(shown + unnamed, not_shown, reason, missing)
