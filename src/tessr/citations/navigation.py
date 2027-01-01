"""The LSP door's reads, answered by the engine so that `tessr system lsp` holds no
resolution, parsing or citation logic: what stands at a position (a citation of the one citation table, or a
node declared on that line), its card and its definition, its citers, the completions at a position, a file's
citations with their class (`Classes`: opens, retired with its file gone, refused by `check`) and its definition
spans, and the plan of a label or anchor rename. Every answer
is computed over one `brief.Graph` of the working tree with the editor buffers overlaid, so a citer the LSP lists
is a citer `brief` lists and a citation it rewrites is one `check` judges.

**Columns.** The engine counts columns in characters (code points) of a decoded line; an LSP client counts
them in UTF-16 code units unless it negotiates otherwise. Every position crossing this module's boundary
carries its unit: `utf-32` (code points) or `utf-16`, converted here against the judged line's text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cached_property
from typing import Any, Callable

from ..config.config import Registry
from ..documents import address as grammar
from ..documents.forms import NodeTable, node_table
from ..documents.markdown import line_bytes, line_texts, plain_text, split_row
from ..documents.rows import TABLE
from ..foundation.errors import NOWHERE, Diagnostic, TesseraError, fail, literal, quoted
from ..foundation.continuation import LIMIT as COMPLETIONS_MAX, STEM
from ..foundation.slug import casefold, word_character
from ..foundation.wire import shown_span
from ..foundation.words import plain
from ..registries.entries import REMOVED, RETIRED, EntryState, places, removal_admitted
from ..registries.ledger import ACTIVE, VACATED
from ..registries.trees import WORKTREE, Tree
from . import check, ignore, naming
from .brief import NAMED, Cited, Graph, LinkEdge, Span, lead_paragraph, row_meaning
from .citations import (Citation, ForeignCitation, ForeignName, NameCitation, cited, other_width, padded_line,
                        padded_pattern, rewrite, scan_line, scope_key, token_pattern)
from .resolution import global_row

UTF16 = "utf-16"
UTF32 = "utf-32"
UNITS = (UTF16, UTF32)
OPENS = "opens"
RETIRED_GONE = "retired"
REFUSED = "refused"
DECLARATION = "declaration"
PADDED = "E-CITE-PADDED"
WIDTH = "E-CITE-WIDTH"
TEXT = ""
"""The path of a text's citations (`text_links`): a text is no file of the tree."""
_SEGMENT = r"(?:[^\W_]|-)"


def _by_bytes(path: str) -> bytes:
    return path.encode("utf-8", "surrogateescape")


def to_units(text: str, column: int, units: str) -> int:
    """A code-point column of `text` in `units`."""
    if units == UTF32:
        return column
    return len(text[:column].encode("utf-16-le")) // 2


def from_units(text: str, character: int, units: str) -> int:
    """A column of `text` given in `units`, as a code-point column (clamped to the line)."""
    if units == UTF32:
        return min(max(character, 0), len(text))
    count = 0
    for index, char in enumerate(text):
        if count >= character:
            return index
        count += 2 if ord(char) > 0xFFFF else 1
    return len(text)


def definition(site: tuple[str, int]) -> dict[str, Any]:
    """The `definition` of a citation that opens, from its site alone (AC-231, a definition at its site's line): the
    site's path and line, and `character` 0, which is 0 in either unit whatever the line holds (`to_units` of column
    0 measures no text), so the site's file is never read. `locate`, `text_links` and `classification` share it."""
    return {"path": site[0], "line": site[1], "character": 0}


class Lines:
    """The decoded lines of the judged tree's files (editor buffers included), split once per tree
    (`Tree.shown_lines`)."""

    def __init__(self, tree: Tree):
        self.tree = tree

    def holds(self, path: str) -> bool:
        return self.tree.shown_lines(path) is not None

    def text(self, path: str, line: int) -> str:
        lines = self.tree.shown_lines(path) or []
        return lines[line - 1] if 0 < line <= len(lines) else ""

    def range(self, path: str, line: int, start: int, end: int, units: str,
              end_line: int | None = None) -> dict[str, Any]:
        """A range from `start` on `line` to `end` on `end_line` (`line` when None): `{"line", "start", "end"}`, and
        `end_line` beside them for a range that ends on a later line (a name crossing a line ending, ADR-23.2.1)."""
        text = self.text(path, line)
        if end_line is None or end_line == line:
            return {"line": line, "start": to_units(text, start, units), "end": to_units(text, end, units)}
        return {"line": line, "start": to_units(text, start, units), "end_line": end_line,
                "end": to_units(self.text(path, end_line), end, units)}

    def token(self, citation: Cited, units: str) -> dict[str, Any]:
        """A citation's token range: an address's on its line; a name's from its first code point to its last,
        across the line endings it crosses (ADR-23.2.1); a link edge's the link's whole, from its first character to
        just after its last (ADR-7.2)."""
        if isinstance(citation, LinkEdge):
            link = citation.link
            return self.range(link.path, link.line, link.start, link.end, units, link.end_line)
        if isinstance(citation, NameCitation):
            end_line, end = citation.last
            return self.range(citation.path, citation.line, citation.start, end, units, end_line)
        return self.range(citation.path, citation.line, citation.start, citation.end, units)


@dataclass(frozen=True)
class Target:
    """What stands at a position: a citation, or (`citation` None) the node declared on that line."""

    address: str
    citation: Citation | NameCitation | None


def at(graph: Graph, path: str, line: int, column: int) -> Target | None:
    """The citation of the table under the cursor (its end included, so a cursor just after a token is on it), by
    address or by a bound name (ADR-23.2.1: a name citation, on any line it covers, is answered as its entry's
    address citation), else the deepest node whose own line this is (its heading, label or row, the root's title heading
    line
    when it has one, which front matter puts below the root's first line, or a retired entry's declaration
    site, UGD-8.2). References, rename and the brief read both; hover and definition (`locate`) read the citation
    only (RUL-130)."""
    for citation in graph.table.citations:
        if citation.path == path and citation.line == line and citation.start <= column <= citation.end:
            return Target(citation.address, citation)
    for named in graph.table.names:
        if named.address is not None and named.path == path and any(
                covered == line and start <= column <= end for covered, start, end in named.pieces):
            return Target(named.address, named)
    declared = [span for registry, entry in graph.by_path.get(path, [])
                for span in graph.spans(registry, entry) if span.declared_line == line]
    if not declared:
        return None
    span = max(declared, key=lambda found: (len(found.address.split(".")), -(found.last_line - found.line)))
    return Target(span.address, None)


def _entry(graph: Graph, address: str) -> tuple[Registry, EntryState]:
    found = graph.entry_of(address)
    if found is None:
        raise ValueError(address)
    return found


def card(graph: Graph, found: dict[str, Any], by_name: bool = False) -> dict[str, Any]:
    """The hover card of a `resolve` answer: its fields, the brief's title, and the lead paragraph of the
    node or, for a table row, its fields; a global entry, a declaring row, has neither, and carries its `meaning`
    instead, as `tessr explain` prints it, each link written as its text, None where its row writes none. On a name
    Citation (`by_name`) a global entry's card is marked `global`, so that it is headed by the name, never its number
    (ADR-23.2.10)."""
    if graph.is_global(found["address"]):
        number = grammar.parse(found["address"]).number
        row = global_row(graph.tree, graph.names, number)
        shown = row is not None and found["state"] != RETIRED
        meaning = plain(row_meaning(graph.names.row_of(number)))[0] if shown else ""
        return {"address": found["address"], "title": row["name"] if shown else None, "registry": found["registry"],
                "registry_title": graph.state.names.title, "state": found["state"], "path": found.get("path"),
                "line": row["line"] if shown else None, "lead": None, "fields": None, "reason": found.get("reason"),
                "meaning": meaning or None, **({"global": True} if by_name else {})}
    registry, entry = _entry(graph, found["address"])
    span = graph.span_of(found["address"]) if found["state"] != RETIRED else None
    fields = None
    if span is not None and registry.is_file and registry.rows.on == TABLE:
        data = graph.judgements[registry.key].data
        row = graph.index.rows(data, registry).find(entry.key)
        first, end = line_bytes(data, row.header_line, row.header_line)
        header = [plain_text(cell.text, {}) for cell in split_row(line_texts(data[first:end])[0])]
        fields = [*(list(pair) for pair in row.fields), *([name, ""] for name in header[len(row.fields):])]
    return {"address": found["address"], "title": span.title if span is not None else None,
            "registry": registry.key, "registry_title": registry.title, "state": found["state"],
            "path": found.get("path"), "line": span.line if span is not None else None,
            "lead": lead_paragraph(graph, registry, entry, span) if span is not None else None, "fields": fields,
            "reason": found.get("reason")}


def resolution(graph: Graph, address: str) -> dict[str, Any] | None:
    """`resolve`'s answer for a citation's address, or None when it does not resolve: an answer, not a failure, so
    hover, definition, references and the citation's token read it alike. `definition_site` decides
    from it whether the citation opens."""
    try:
        return graph.resolve(address)
    except TesseraError:
        return None


def counts(graph: Graph, citation: Citation | NameCitation) -> bool:
    """Whether `citation` writes a name's number that this clone only counts (`NamesJudgement.counted`), so that nothing
    says which name it is; never a Citation by a name, whose count is read back from that name alone."""
    return not isinstance(citation, NameCitation) and graph.is_global(citation.address) and graph.names.counted


def count_card(graph: Graph, address: str) -> dict[str, Any]:
    """The card of a name's number that this clone only counts (`counts`): the number, `counted`, and no name."""
    return {"address": address, "registry": graph.state.names.key, "counted": True}


def reference_target(graph: Graph, path: str, line: int, column: int) -> Target | None:
    """What references answer on at a position: the node of its line (`at`), or a citation that resolves
    (`resolution`); a citation that does not resolve answers nothing (AC-83)."""
    found = at(graph, path, line, column)
    if found is None or (found.citation is not None and (counts(graph, found.citation)
                                                         or resolution(graph, found.address) is None)):
        return None
    return found


def definition_site(graph: Graph, found: dict[str, Any]) -> tuple[str, int] | None:
    """Where a `resolve` answer's definition opens, as a path and a line, the one decision of whether a citation has
    a location, for `locate` and `citations` both: a live node's first line; for a retired id, its declaration
    site (UGD-8.2), its root heading line or its row's, when the judged tree still holds its recorded file or row;
    else None (RUL-70). A global entry's site is its declaring row's line, while the tree holds it."""
    if graph.is_global(found["address"]):
        row = global_row(graph.tree, graph.names, grammar.parse(found["address"]).number)
        return (row["path"], row["line"]) if row is not None else None
    if found["state"] == RETIRED:
        registry, entry = _entry(graph, found["address"])
        spans = graph.spans(registry, entry) if entry.declares else []
        return (spans[0].path, spans[0].declared_line) if spans else None
    span = graph.span_of(found["address"])
    if span is None or found.get("path") is None:
        return None
    return found["path"], span.line


def opening(graph: Graph, address: str) -> tuple[dict[str, Any], tuple[str, int]] | None:
    """Whether a citation of `address` opens: its `resolve` answer and its definition site, or None when it
    has no location. `locate` reads only this; `Classes` reads it first."""
    resolved = resolution(graph, address)
    site = None if resolved is None else definition_site(graph, resolved)
    return None if site is None else (resolved, site)


class _FormErrors:
    """C2's entries whose form is refused (`check.entry_errors`, `check.RefusedForm`), read only for an entry whose
    citation asks: its section citations are judged against the nodes its form still reads (ADR-8.2)."""

    def __init__(self, graph: Graph):
        self.graph = graph
        self._known: dict[str, check.RefusedForm | None] = {}

    def get(self, entry_id: str, default: Any = None) -> check.RefusedForm | None:
        if entry_id not in self._known:
            registry, entry = _entry(self.graph, entry_id)
            data = (self.graph.judgements[registry.key].data if registry.is_file
                    else self.graph.tree.read(entry.path))
            table = self.graph.index.entry_addresses(registry, entry.path, data, entry.entry_id, entry.key)
            first = table["errors"][0] if table["errors"] else None
            self._known[entry_id] = None if first is None else check.RefusedForm(
                f"{entry.path}:{first['line']}:{first['column']}", first["code"],
                tuple(node[0] for node in table["nodes"]))
        return self._known[entry_id] if self._known[entry_id] is not None else default

    def __contains__(self, entry_id: object) -> bool:
        return isinstance(entry_id, str) and self.get(entry_id) is not None


class Classes:
    """The class of each citation of one file (RUL-131), decided once per address (a removed entry's, once per address
    and place, `entries.places`) by the routine that
    decides whether it opens: `OPENS`; else `RETIRED_GONE` for a citation of a retired entry whose recorded file or
    row the judged tree no longer holds; else `REFUSED` where `check --tree worktree` refuses it at its location, read
    from C4's own verdict (`check.entry_verdict`), never a second rule; else None. A routed section address (`ROUTED`)
    that names no node of the judged tree is refused whatever the identity of cited sections finds, so its identity
    is never judged, unless an applying ignore entry names its path and address, which needs its code. A citation of
    a history file is never refused, and none is where `check` locates no refusal at any citation because
    it stops before C4 (`reach`, `check.Reach.stop`), or refuses the identity judgement as a whole (`settled`). The
    judged tree is the working tree, which allows unfinished findings: a provisional id and a citation outside its cite-from policy
    are allowed, as `check --tree worktree` allows them. A section one readable node of an Entry whose form is refused
    holds has no class: it opens nothing, since `resolve` refuses it with the form's finding, and is no refusal at its
    own address (ADR-8.2). `path` None classifies a text that is no file of the tree
    (`text_links`): no record file, and no ignore entry, each naming a path, applies to it. Each address's
    `opening` is kept (`opened`), so a reader of its card asks nothing twice."""

    def __init__(self, graph: Graph, path: str | None, reach: check.Reach):
        self.graph, self.path, self.reach = graph, path, reach
        self.historic = path is not None and graph.state.in_history(path)
        self._unaddressable = _FormErrors(graph)
        self._by_address: dict[tuple[str, str | None], tuple[str | None, str | None]] = {}
        self._opened: dict[str, tuple[dict[str, Any], tuple[str, int]] | None] = {}

    @cached_property
    def stop(self) -> str | None:
        """Where `check` stops before C4 (`check.Reach.stop`), read once, by the drafts or the refusals, whichever
        asks first."""
        return self.reach.stop

    @cached_property
    def drafted(self) -> check.Drafts:
        """What judges a Citation of a Provisional id here, and of an id no Entry holds that a drafted adoption's
        file states (`check.stated_draft`), as `check --tree worktree` reads it (`check.draft_facts`), read on the
        first such Citation only; none where `check` stops before C4 (`check.Reach.stop`), since no
        citation is refused there (`settled`) and the ledgers may be unreadable."""
        if self.stop is not None:
            return check.Drafts({}, {}, str, frozenset(), frozenset(), {}.__getitem__)
        graph = self.graph
        return check.draft_facts(graph.state, graph.heads, graph.tree, graph.index)

    def opened(self, address: str) -> tuple[dict[str, Any], tuple[str, int]] | None:
        """`opening(address)`, computed once per address."""
        if address not in self._opened:
            self._opened[address] = opening(self.graph, address)
        return self._opened[address]

    def of(self, citation: Citation | NameCitation) -> tuple[str | None, str | None]:
        """The class of a citation of this file, before the ignore list (`settled`), and for `REFUSED` the code C4
        gives it (`check.ROUTED` for a routed section address). A name's number only counted opens no row."""
        if counts(self.graph, citation):
            return (None, None) if self.historic else (REFUSED, check.NAME_NUMBER)
        slot = (citation.address, self._place(citation))
        if slot not in self._by_address:
            self._by_address[slot] = self._decide(citation)
        return self._by_address[slot]

    def _place(self, citation: Citation | NameCitation) -> str | None:
        """The place a citation of a removed entry lies in (`entries.places`), which decides its class; None
        for a citation of any other entry, whose class its address alone decides."""
        found = self.graph.entry_of(citation.address)
        if found is None or found[1].state != REMOVED:
            return None
        return self.place_of(citation.path, citation.line)

    @cached_property
    def place_of(self) -> Callable[[str, int], str | None]:
        """The place each line of the judged tree lies in (`entries.places`), read for a citation of a removed entry
        only."""
        return places(self.graph.judgements)

    def _decide(self, citation: Citation | NameCitation) -> tuple[str | None, str | None]:
        if self.opened(citation.address) is not None:
            return OPENS, None
        found = self.graph.entry_of(citation.address)
        if found is not None and found[1].state == RETIRED and not (
                self.graph.spans(*found) if found[1].declares else []):
            return RETIRED_GONE, None
        if self.historic:
            return None, None
        code = check.entry_verdict(citation, self.graph.prefixes, self.graph.judgements, self._unaddressable, False,
                                   lambda: self.drafted,
                                   lambda registry: removal_admitted(registry, self._place(citation),
                                                                     self.graph.state.registries))
        if code == check.ROUTED and citation.address.split(".", 1)[0] in self._unaddressable:
            return None, None
        return (None, None) if code is None else (REFUSED, code)

    def foreign_refusals(self, foreign: list[ForeignCitation | ForeignName]) -> list[tuple[Any, str]]:
        """The foreign Citations and names of this file among `foreign` that `check --tree worktree`, fetching nothing,
        refuses where they stand, each with its code (ADR-25.2.6.1): `E-CITE-SCOPE` for a scope the configuration does
        not declare (`check.scope_error`), else `check`'s own verdict at the store's coordinate
        (`Graph.foreign_refusals`), read only when the file holds a foreign token of a declared scope; none in a history
        file, where `check` judges no foreign Citation. Before the ignore list (`settled`)."""
        if self.historic:
            return []
        state = self.graph.state
        out: list[tuple[Any, str]] = []
        for item in foreign:
            if item.scope not in state.scopes:
                out.append((item, check.scope_error(state, item).code))
            elif (code := self.graph.foreign_refusals.get(item)) is not None:
                out.append((item, code))
        return out

    def settled(self, refused: list[tuple[Citation, str]], foreign: list[tuple[Any, str]] = ()) -> list[Any]:
        """The refused citations and lookalikes of this file, each with its code (`of`), and its refused foreign
        Citations and names (`foreign_refusals`), less those the ignore list ignores as `check` applies it: by
        code, path and address, up to its count in location order, a foreign one keyed with no address, as `check`
        keys a finding no local Citation stands at (`ignore.apply`). None
        where `check` stops before C4 in the working tree (`check.Reach.stop`: a shallow repository, an unreadable
        configuration, ledgers never fetched, an absent ledger whose initialisation does not decide the tree), and
        no routed one where the identity of cited sections refuses its judgement as a whole
        (`identity.history_refusal`): there, `check` locates no refusal at them. The reach's stop, the repository
        and the lists are read only when something is refused, and once per graph (`Graph.history_refusal`,
        `Graph.ignore_lists`, `Graph.routed_verdicts`): a graph the LSP door keeps answers a repeat with no git
        process beyond its key's (AC-225). A text with no path reads no ignore list: every entry names a path."""
        if not (refused or foreign) or self.stop is not None:
            return []
        if any(code == check.ROUTED for _, code in refused) and self.graph.history_refusal is not None:
            refused = [(citation, code) for citation, code in refused if code != check.ROUTED]
            if not (refused or foreign):
                return []
        if self.path is None:
            return [*(citation for citation, _ in refused), *(item for item, _ in foreign)]
        lists = self.graph.ignore_lists(WORKTREE)
        if not lists.applies:
            return [*(citation for citation, _ in refused), *(item for item, _ in foreign)]
        named = {(path, address) for _, path, address in lists.applies}
        asked = [citation for citation, code in refused
                 if code == check.ROUTED and (self.path, citation.address) in named]
        codes = dict(refused)
        if asked:
            codes.update(self._routed_codes(asked))
        ordered = sorted([*((citation, codes[citation], citation.address) for citation, _ in refused),
                          *((item, code, None) for item, code in foreign)],
                         key=lambda found: (found[0].line, found[0].start))
        findings = [(code, self.path, address) for _, code, address in ordered]
        return [token for (token, _, _), hit in zip(ordered, ignore.ignores(findings, lists.applies)) if not hit]

    def _routed_codes(self, asked: list[Citation]) -> dict[Citation, str]:
        """The codes the identity of cited sections gives routed citations whose address names no node, as C4's
        `routed_verdicts` gives them, by location."""
        found = self.graph.routed_verdicts(tuple(asked))
        by_location = {error.location: error.code for error in found}
        return {citation: by_location.get(citation.location, check.ROUTED) for citation in asked}


def classified(classes: Classes, cited: list[Citation], lookalikes: list[Citation],
               foreign: list[tuple[Any, str]] = ()) -> list[tuple[Any, str]]:
    """The class of each of `cited` that has one (`Classes.of`), and `REFUSED` for each refusal of them, of the
    zero-padded `lookalikes` (`WIDTH` when padded to another width than its Registry's, `check.lookalike_error`, else
    `PADDED`; none in a history file) and of the `foreign` refusals (`Classes.foreign_refusals`) that `Classes.settled`
    keeps: citations first, in
    their order, then the refused ones. Every other citation (provisional, unbound, of an entry whose document holds
    a form error, history's that does not resolve, ignored) is absent. The editor's semantic tokens (`citations`)
    and a text's links (`text_links`) read it, so the two never classify an address apart."""
    out: list[tuple[Citation, str]] = []
    refused: list[tuple[Citation, str]] = []
    for citation in cited:
        kind, code = classes.of(citation)
        if kind == REFUSED and code is not None:
            refused.append((citation, code))
        elif kind is not None:
            out.append((citation, kind))
    if not classes.historic:
        state = classes.graph.state
        refused.extend((lookalike, PADDED if other_width(state, lookalike) is None else WIDTH)
                       for lookalike in lookalikes)
    out.extend((token, REFUSED) for token in classes.settled(refused, foreign))
    return out


def locate(graph: Graph, path: str, line: int, column: int, units: str) -> dict[str, Any]:
    """Hover and definition, only on a citation that opens (RUL-130): the address of the citation at the
    position, its token's range, the cited node's location (on a citation of a retired id, its tombstone) and its card.
    Off a citation, a node's own line included, the address is None; on a citation with no location (it does not
    resolve, its retired id's declaration site is gone, or it writes a retired name the tree no longer declares), the
    definition and the card are None (a name's number only counted keeps `count_card`), so the token, the definition and the card are decided by `opening`, the one
    routine `citations` reads."""
    target = at(graph, path, line, column)
    if target is None or target.citation is None:
        return {"address": None}
    lines = Lines(graph.tree)
    token = lines.token(target.citation, units)
    counted = counts(graph, target.citation)
    found = None if counted or graph.withdrawn(target.citation) else opening(graph, target.address)
    if found is None:
        return {"address": target.address, "range": token, "card": count_card(graph, target.address) if counted else None,
                "definition": None}
    resolved, site = found
    return {"address": target.address, "range": token,
            "card": card(graph, resolved, isinstance(target.citation, NameCitation)), "definition": definition(site)}


def text_links(graph: Graph, text: str, units: str, reach: check.Reach) -> list[dict[str, Any]]:
    """A text's links (terminal links): every citation of `text`, read as one line of prose,
    markdown code included, and every zero-padded lookalike, classified as the editor's semantic tokens classify a
    file's (`classified`, `reach` the working tree's, `check`'s own), the text being no file of the tree (`Classes`
    with no path): in text order, each with its offsets into `text` in `units` and its `kind`, `opens`, `refused` or
    `retired`. One that opens carries its card and definition exactly as `locate` answers them (`opening`, `card`,
    `definition_site`); the others carry None for both. A citation with no class (a provisional id, an unbound
    entry's) has no link. Each address is decided once."""
    prefixes, relaxed = graph.state.prefixes(), graph.state.relaxed()
    found = scan_line(text, token_pattern(prefixes, relaxed), [])
    citations = [cited(TEXT, 1, start, end, token, graph.state.as_declared) for start, end, token in found]
    lookalikes = [Citation(TEXT, 1, start, end, graph.state.as_declared(token), token) for start, end, token
                  in padded_line(text, padded_pattern([prefix for prefix in prefixes if prefix not in relaxed]),
                                 [(start, end) for start, end, _ in found],
                                 graph.state.slugs)]
    classes = Classes(graph, None, reach)
    shown: dict[str, dict[str, Any]] = {}
    out = []
    last, counted = 0, 0
    for token, kind in sorted(classified(classes, citations, lookalikes), key=lambda pair: pair[0].start):
        opened = classes.opened(token.address) if kind == OPENS else None
        if opened is None:
            about: dict[str, Any] = {"card": None, "definition": None}
        elif token.address in shown:
            about = shown[token.address]
        else:
            resolved, site = opened
            about = shown[token.address] = {"card": card(graph, resolved), "definition": definition(site)}
        counted += to_units(text[last:token.start], token.start - last, units)
        width = to_units(text[token.start:token.end], token.end - token.start, units)
        out.append({"address": token.address, "kind": kind, "start": counted, "end": counted + width, **about})
        last, counted = token.end, counted + width
    return out


def definition_spans(graph: Graph, path: str) -> list[tuple[int, int, int]]:
    """The definition spans of the nodes of the entries the file declares, as (line, start, end) in code
    points, read from the positions the parsers record: an entry document's root or a heading row, the declaration
    of its own id the citation table leaves out; a table row, its key cell; a declared label or an anchor, the range
    `prepareRename` answers, judged by the one judgement `prepareRename` reads (`_labelled`), so a label a rename
    refuses (its entry's form refused, say) has none. A default-form node has none."""
    declared = {(token.line, token.address): token for token in graph.table.declarations if token.path == path}
    out: list[tuple[int, int, int]] = []
    for registry, entry in graph.by_path.get(path, []):
        spans = graph.spans(registry, entry)
        if not spans:
            continue
        if registry.is_file and registry.rows.on == TABLE:
            row = graph.index.rows(graph.document(registry, path), registry).find(entry.key)
            out.append((row.key_line, row.key_column - 1, row.key_end - 1))
        else:
            own = declared.get((spans[0].declared_line, entry.entry_id))
            if own is not None:
                out.append((own.line, own.start, own.end))
        for span in spans[1:]:
            if span.label is None:
                continue
            try:
                _, _, labelled = _labelled(graph, span.address, _location(path, span.label_line, span.label_column))
            except TesseraError:
                continue
            out.append((labelled.label_line, labelled.label_column, labelled.label_column + len(labelled.label)))
    return out


def _sides(span: tuple[int, int, int], inside: list[Citation], text: str) -> list[tuple[int, int, int]]:
    """A definition span less the citations inside it: each side of a citation, less the spaces at its ends, when
    not empty."""
    line, start, end = span
    out = []
    for citation in sorted(inside, key=lambda found: found.start) + [None]:
        stop = citation.start if citation is not None else end
        piece = text[start:stop]
        left = start + len(piece) - len(piece.lstrip(" \t"))
        right = stop - (len(piece) - len(piece.rstrip(" \t")))
        if left < right:
            out.append((line, left, right))
        if citation is not None:
            start = citation.end
    return out


def classification(graph: Graph, path: str, units: str, reach: check.Reach) -> list[dict[str, Any]]:
    """A file's classification (AC-231): the citations of the file on which a
    definition answers, each at its token's range with its `definition` exactly as `locate` answers it, the site
    `opening` decided when it classified the address (`Classes.opened`), placed from that site alone (`definition`);
    those with no location that cite a retired entry whose file or row is gone, carrying `retired`, or that `check`
    refuses where they stand, carrying `refused` (`reach` is the working tree's, `check`'s own), with the file's
    zero-padded lookalikes `check` refuses (`classified`); its citations by a bound name (ADR-23.2.1), one token per
    line each covers, every one with the token a citation of its entry's address gets when that one opens or carries
    `retired`, and none where that one carries `refused`, a retired name the tree no longer declares carrying `retired`
    with no location (ADR-23.2.4: no name token carries `refused`); and the definition spans of the nodes it declares,
    each carrying `declaration`; by line then column, in `units`. A citation inside a definition span keeps its own
    token, or none, and splits the span, as a refused lookalike does. Each distinct address is classified once, no card
    or refusal message is built, and of the tree's files only `path`'s shown text is read for the ranges. A foreign
    Citation (ADR-33.2.2) is one token covering its scope, `::` and its Address, carrying `refused` where its scope is
    one the configuration does not declare (`E-CITE-SCOPE`) or where `check`, fetching nothing, refuses it at its store's
    coordinate (ADR-25.2.6.1); a foreign name one token covering its scope, `::` and the name, one per line it crosses
    (ADR-33.2.11), each carrying `refused` where `check` refuses the name; both less what the ignore list ignores, as
    `check` applies it (`Classes.foreign_refusals`, `Classes.settled`). The semantic
    tokens and the Markdown preview's spans are both answered from it (`served`), so the preview's colours and links
    and the editor's tokens and F12 never classify or open an address apart."""
    lines = Lines(graph.tree)
    cited = [citation for citation in graph.table.citations if citation.path == path]
    lookalikes = [lookalike for lookalike in graph.table.padded if lookalike.path == path]
    padded = set(lookalikes)
    found: list[tuple[int, int, int, str | None, str | None]] = []
    by_line: dict[int, list[Citation]] = {}
    for citation in cited:
        by_line.setdefault(citation.line, []).append(citation)
    classes = Classes(graph, path, reach)
    foreign: list[ForeignCitation | ForeignName] = [*(item for item in graph.table.foreign if item.path == path),
                                                    *(item for item in graph.table.foreign_names if item.path == path)]
    refused_foreign = set()
    for token, kind in classified(classes, cited, lookalikes, classes.foreign_refusals(foreign)):
        if isinstance(token, (ForeignCitation, ForeignName)):
            refused_foreign.add(token)
            continue
        found.append((token.line, token.start, token.end, None if kind == OPENS else kind,
                      token.address if kind == OPENS else None))
        if token in padded:
            by_line.setdefault(token.line, []).append(token)
    for item in foreign:
        modifier = REFUSED if item in refused_foreign else None
        if isinstance(item, ForeignName):
            found.extend((line, start, end, modifier, None) for line, start, end in item.pieces)
        else:
            found.append((item.line, item.start, item.end, modifier, None))
    withdrawn: dict[str, bool] = {}  # One question a name, however often the file writes it.
    for named in graph.table.names:
        if named.path != path or named.address is None:
            continue
        if named.name not in withdrawn:
            withdrawn[named.name] = graph.withdrawn(named)
        kind = RETIRED_GONE if withdrawn[named.name] else classes.of(named)[0]
        if kind not in (OPENS, RETIRED_GONE):
            continue
        for line, start, end in named.pieces:
            found.append((line, start, end, None if kind == OPENS else kind, named.address if kind == OPENS else None))
            by_line.setdefault(line, []).append(Citation(path, line, start, end, named.address))
    for span in definition_spans(graph, path):
        line, start, end = span
        inside = [citation for citation in by_line.get(line, []) if start <= citation.start and citation.end <= end]
        found.extend((*side, DECLARATION, None) for side in _sides(span, inside, lines.text(path, line)))
    sites: dict[str, dict[str, Any]] = {}
    ranges = []
    for line, start, end, modifier, address in sorted(found, key=lambda token: token[:2]):
        token = lines.range(path, line, start, end, units)
        if modifier is not None:
            token[modifier] = True
        if address is not None:
            if address not in sites:
                _, site = classes.opened(address)
                sites[address] = definition(site)
            token["definition"] = sites[address]
        ranges.append(token)
    return ranges


def served(ranges: list[dict[str, Any]], definitions: bool) -> dict[str, Any]:
    """`/v1/citations`'s answer from a file's classification (`classification`): its ranges, each a copy, less each
    `definition` unless `definitions` (the Markdown preview's spans) is asked, so no answer shares a range
    with the classification a graph keeps (`Graph.classification`)."""
    if definitions:
        return {"ranges": [dict(token) for token in ranges]}
    return {"ranges": [{key: value for key, value in token.items() if key != "definition"} for token in ranges]}


def citations(graph: Graph, path: str, units: str, reach: check.Reach, definitions: bool = False) -> dict[str, Any]:
    """Semantic tokens, and with `definitions` the Markdown preview's spans: a file's
    classification computed for this answer alone (`classification`, `served`), what a graph that keeps nothing
    answers. The engine answers `/v1/citations` from the classification its graph keeps instead
    (`Graph.classification`)."""
    return served(classification(graph, path, units, reach), definitions)


def citers(graph: Any, address: str, include_declaration: bool, units: str) -> dict[str, Any]:
    """References: every citation of the address or of an address inside it (the brief's citers, its link
    edges included), by path (UTF-8 bytes), line, column, each with its `kind`, `address`, `name` or `link`, a name's
    with its `span` as written, at its token's range (`Lines.token`), and `entry`, the Entry of the node it cites
    (ADR-12.2); with
    `include_declaration`, the node's own first line first, a global entry's its definition site, its declaring row's
    line (`opening`). Composed over either source of a Judged tree (ADR-30.2.6): a citer's token range
    (`token_range`) and the declaration's site (`declaration_of`) are the source's."""
    found = sorted(graph.citations_of(address), key=lambda citation: (_by_bytes(citation.path), citation.line or 0,
                                                                     citation.start or 0))
    out = []
    for citation in found:
        item = {"path": citation.path, "address": citation.address, "entry": grammar.entry_of(citation.address),
                "kind": citation.kind, "range": graph.token_range(citation, units)}
        if citation.kind == NAMED:
            item["span"] = citation.span
        out.append(item)
    return {"address": address, "declaration": graph.declaration_of(address) if include_declaration else None,
            "citers": out}


def declaration_of(graph: Graph, address: str) -> dict[str, Any] | None:
    """Where the node at `address` is declared in a clone's tree: a global entry's definition site, its declaring
    row's line (`opening`); any other node's own first line; None for a node the tree does not show."""
    if graph.is_global(address):
        opened = opening(graph, address)
        if opened is None:
            return None
        site = opened[1]
        return {"path": site[0], "address": address, "range": {"line": site[1], "start": 0, "end": 0}}
    span = graph.span_of(address)
    if span is None:
        return None
    return {"path": span.path, "address": span.address, "range": {"line": span.line, "start": 0, "end": 0}}


def _children(spans: list[Span], address: str) -> list[Span]:
    """The nodes directly under `address`: under it, with no other node between."""
    under = [span for span in spans if span.address.startswith(address + ".")]
    names = {span.address for span in under}
    return [span for span in under
            if not any(span.address.startswith(other + ".") for other in names if other != span.address)]


def listed(graph: Graph, before: str) -> tuple[list[dict[str, Any]], int]:
    """The ids and sections a text completes to (ADR-31.2.6), the one function of the editor's completion and
    the shell's: after a declared prefix and `-`, the registry's allocated numbers ascending with their titles,
    retired ones marked and released ones left out (they resolve to nothing); after a resolving address and `.`, the
    nodes directly under it, in document order. Each item holds its whole Address (`label`), the part the editor
    inserts (`insert`), its `title`, its entry's `state` and whether it is `retired`; with the character of `before`
    where the inserted part starts, -1 when `before` ends with neither. Never a fuzzy match."""
    prefixes = sorted(graph.prefixes, key=lambda prefix: (-len(prefix), prefix))
    alternatives = "|".join(re.escape(prefix) for prefix in prefixes)
    items: list[dict[str, Any]] = []
    if not alternatives:
        return items, -1
    number = re.search(rf"(?<![A-Za-z0-9_-])({alternatives})-([0-9]*)\Z", before)
    # Only the text's last run of segments is searched, or each id of a long line would be read to where the run breaks.
    run = len(before)
    while run > 0 and (before[run - 1] == "-" or before[run - 1].isalnum()
                       or before[run - 1] == "." and before[run:run + 1] != "."):
        run -= 1
    segment = re.compile(rf"(?<![A-Za-z0-9_-])((?:{alternatives})-[1-9][0-9]*(?:\.{_SEGMENT}+)*)\.({_SEGMENT}*)\Z"
                         ).search(before, run)
    if number is not None:
        registry = graph.prefixes[number.group(1)]
        judgement = graph.judgements[registry.key]
        for entry_number in sorted(judgement.entries):
            entry = judgement.entries[entry_number]
            if entry.state in VACATED:
                continue
            spans = graph.spans(registry, entry)
            items.append({"label": entry.entry_id, "insert": str(entry_number),
                          "title": spans[0].title if spans else None, "state": entry.state,
                          "retired": entry.state == RETIRED})
        return items, number.start(2)
    if segment is not None:
        for child, parent, state in _under(graph, segment.group(1)):
            items.append({"label": child.address, "insert": child.address[len(parent) + 1:], "title": child.title,
                          "state": state, "retired": False})
        return items, segment.start(2)
    return items, -1


def _under(graph: Graph, address: str) -> list[tuple[Span, str, str]]:
    """The nodes directly under `address` when it resolves to a node that is not retired, each with that node's
    Address and its entry's state; none otherwise."""
    try:
        found = graph.resolve(address)
    except TesseraError:
        return []
    if found["state"] == RETIRED:
        return []
    registry, entry = _entry(graph, found["address"])
    return [(child, found["address"], entry.state) for child in _children(graph.spans(registry, entry), found["address"])]


ADDRESS, NAME, ALIAS, PREFIX_STEM = "address", "name", "alias", "stem"
"""The kinds of an editor completion item (ADR-25.2.13): an Address, an id or a section, after an Address's start; a
name and an alias of the Global registry and a Registry's prefix stem from a word's first letters (ADR-25.2.12)."""
_ADDRESS_BEFORE = re.compile(r"[A-Za-z0-9_-]")
"""What may not stand before an Address's start."""


@dataclass(frozen=True)
class Citable:
    """Where in one file of the working tree completion may answer (ADR-25.2.14): a file of the Citation scope, its
    scan of the buffer as it stands. `record`, a markdown file's scope record (`citations.scope_key`): its first body
    line, its code and HTML block lines (`code`), its lines where no name is read (`out`) and per line the excluded
    character ranges, code spans and link destinations (`excluded`); None for a file read whole, where every position
    reads an Address and none reads a name."""

    record: dict[str, Any] | None

    def _excluded(self, line: int, start: int, end: int) -> bool:
        return any(row == line and low < end and start < high for row, low, high in self.record["excluded"])

    def address(self, line: int, start: int, end: int, before: str) -> bool:
        """Whether an Address written from `start` to `end` of `line`, after the text `before`, would be read: outside
        markdown code and a link's destination, and never after a Scope's `::` (ADR-33.2.2)."""
        if before.endswith("::"):
            return False
        return self.record is None or not (_in_runs(line, self.record["code"]) or self._excluded(line, start, end))

    def name(self, line: int, start: int, end: int, before: str) -> bool:
        """Whether a name written from `start` to `end` of `line`, after the text `before`, would be read: in a
        markdown file's body, outside its code, its block quotes and its excluded ranges, never next to `/` or `\\`
        (N4) and never after a Scope's `::`."""
        if self.record is None or before.endswith("::") or before[-1:] in ("/", "\\"):
            return False
        return line >= self.record["body"] and not (_in_runs(line, self.record["out"])
                                                    or self._excluded(line, start, end))


def _in_runs(line: int, runs: list[list[int]]) -> bool:
    return any(first <= line <= last for first, last in runs)


def citable(graph: Graph, path: str) -> Citable | None:
    """Where completion may answer in `path` (`Citable`), None for a file outside the Citation scope: one
    `citations.exclude` matches, or, in the working tree, an untracked file that is no Registry's candidate."""
    table = graph.table
    oid = table.blobs.get(path)
    if oid is None:
        return None
    if not path.endswith(".md"):
        return Citable(None)
    record = (table.sources.scopes.get(oid) if table.sources is not None else None) \
        or graph.index.get("scope", scope_key(oid))
    return Citable(record) if record is not None else None


def complete(graph: Graph, path: str, line: int, column: int, units: str) -> dict[str, Any]:
    """Completion at a position (ADR-25.2.12 to ADR-25.2.14), answered only where accepting an item writes a
    Citation (`citable`): after an Address's start, its ids or sections (`listed`), as the shell completes them; else
    at a word's first letters, the declared names and the prefix stems that typed text begins (`worded`). Each item is
    ranged at the part it replaces; at most 200, then `incomplete`."""
    where = citable(graph, path)
    if where is None:
        return {"items": [], "incomplete": False}
    lines = Lines(graph.tree)
    before = lines.text(path, line)[:column]
    items, start = listed(graph, before)
    if start >= 0:
        begins = start - (len(items[0]["label"]) - len(items[0]["insert"])) if items else start
        if not items or not where.address(line, begins, column, before[:begins]):
            return {"items": [], "incomplete": False}
        replace = lines.range(path, line, start, column, units)
        for item in items:
            item.update({"kind": ADDRESS, "range": replace})
    else:
        items = worded(graph, before, line, where)
        for item in items:
            item["range"] = lines.range(path, line, item.pop("start"), column, units)
    return {"items": items[:COMPLETIONS_MAX], "incomplete": len(items) > COMPLETIONS_MAX}


def worded(graph: Graph, before: str, line: int, where: Citable) -> list[dict[str, Any]]:
    """The items a word's first letters complete to (ADR-25.2.12): for each word start of `before` (a position with
    no word character before it and no space at it: a typed text that begins with a space begins no name or stem, so
    one is tried and matches nothing), longest typed text first, the prefix stems that typed text begins
    where an Address may start, by their UTF-8 bytes, then the names and aliases the Global registry's Ledger binds
    active, by theirs, each compared after case folding and inserting its declared spelling. A name or stem met at a
    longer typed text is not answered again. Each item holds `start`, the character its replacement starts at."""
    stems = _stems(graph)
    names = _active_names(graph)
    longest = max((len(text) for text, *_ in [*stems, *names]), default=0)
    column = len(before)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for start in range(max(0, column - longest), column):
        if start > 0 and word_character(before[start - 1]):
            continue
        typed = casefold(before[start:])
        prefix = before[:start]
        if where.address(line, start, column, prefix) and _ADDRESS_BEFORE.fullmatch(prefix[-1:] or " ") is None:
            for label, title in stems:
                if label not in seen and casefold(label).startswith(typed):
                    seen.add(label)
                    out.append({"label": label, "insert": label, "kind": PREFIX_STEM, "title": title, "start": start})
        if where.name(line, start, column, prefix):
            for label, kind, said in names:
                if label not in seen and casefold(label).startswith(typed):
                    seen.add(label)
                    out.append({"label": label, "insert": label, "kind": kind, "title": None, "start": start,
                                **({"primary": said} if kind == ALIAS else {"meaning": said})})
    return out


def _stems(graph: Graph) -> list[tuple[str, str]]:
    """Each Registry's prefix as its stem, `<PREFIX>-`, with its title, by UTF-8 bytes; never the Global registry's
    (ADR-23.2.10)."""
    titles = {f"{registry.prefix}-": registry.title for registry in graph.state.registries.values()}
    return [(stem, titles[stem]) for stem in sorted(titles, key=lambda text: text.encode("utf-8"))]


def _active_names(graph: Graph) -> list[tuple[str, str, str]]:
    """Each name and alias the working tree declares (`Graph.declared`) that the Global registry's Ledger binds active,
    by UTF-8 bytes: `(label, kind, said)`, `said` a primary name's meaning's first sentence, an alias's primary name. A
    name no row of the Ledger binds, or one it binds retired, cites nothing a writer should add, and is not answered."""
    if graph.names is None:
        return []
    bindings = graph.names.bindings()
    active = [name for name in graph.declared if (bound := bindings.get(name)) is not None and bound.state == ACTIVE]
    return [(name, NAME, first_sentence(said.meaning)) if (said := graph.declared[name]).is_primary
            else (name, ALIAS, said.primary) for name in sorted(active, key=lambda text: text.encode("utf-8"))]


def first_sentence(text: str) -> str:
    """A meaning's first sentence (ADR-25.2.13): up to its first full stop followed by a space, that stop included,
    else the whole text, on one line."""
    flat = " ".join(text.split())
    stop = flat.find(". ")
    return flat if stop < 0 else flat[:stop + 1]


def completion_card(graph: Graph, label: str) -> dict[str, Any] | None:
    """The hover card of the Citation an item writes (ADR-25.2.13), read as hover reads it (`locate`): an id's or a
    section's, or a name's or an alias's global entry headed by its name; None for a stem and for an item hover
    answers nothing on."""
    parsed = grammar.parse(label)
    if parsed is not None:
        if graph.is_global(label) and graph.names.counted:
            return count_card(graph, label)
        found = opening(graph, label)
        return None if found is None else card(graph, found[0])
    if graph.names is None:
        return None
    address = naming.name_set(graph.state, graph.names).addresses.get(label)
    found = opening(graph, address) if address is not None else None
    return None if found is None else card(graph, found[0], True)


# -- the shell's completion (ADR-31) -----------------------------------------------------------------------------

WORD = "word"
"""A candidate the shell follows with a space; a `STEM` it follows with none (ADR-31.2.3)."""
DROPPED = "a section dropped on purpose"
"""The description of `-`, the target of a `fix renumber` pair that drops its section."""


def _id_candidates(graph: Graph, word: str, sections: bool) -> list[tuple[str, str, str]]:
    """The ids, and with `sections` the sections, `word` completes to (ADR-31.2.6), as `listed` lists them for that
    text: each a `word` described by its title, a retired id `retired: <title>`. With `sections`, one Address alone
    with nodes under it is answered with its stem too, described `<n> more`."""
    items, _ = listed(graph, word)
    if not sections and items and any(item["label"].count(".") for item in items):
        return []
    found = [(item["label"], WORD, (f"retired: {item['title']}" if item["title"] else "retired") if item["retired"]
              else item["title"] or "") for item in items if item["label"].startswith(word)]
    if sections and len(found) == 1:
        under = _under(graph, found[0][0])
        if under:
            found.append((found[0][0] + ".", STEM, f"{len(under)} more"))
    return found


def _prefix_stems(graph: Graph, word: str) -> list[tuple[str, str, str]]:
    """The declared prefixes of the registries, each a stem ending in `-` described by its registry's title, in byte
    order: what a word holding no `-` after a prefix completes to (ADR-31.2.6). The global registry's prefix is never
    one: a name is cited by its name, never by its number (RUL-172), and nothing completes after that prefix."""
    titles = {registry.prefix: registry.title for registry in graph.state.registries.values()}
    return [(f"{prefix}-", STEM, titles[prefix]) for prefix in sorted(titles, key=lambda text: text.encode("utf-8"))
            if f"{prefix}-".startswith(word)]


def _addressed(graph: Graph, word: str, sections: bool) -> list[tuple[str, str, str]]:
    """`entry`'s candidates (no section) or `address`'s: the prefix stems while `word` follows no declared prefix and
    `-`, else the ids and sections of `_id_candidates`."""
    ids = _id_candidates(graph, word, sections)
    return ids if ids or listed(graph, word)[1] >= 0 else _prefix_stems(graph, word)


def _names(graph: Graph, word: str) -> list[tuple[str, str, str]]:
    """Every declared name and alias that begins with `word` (`Graph.declared`), in byte order, a name described by its
    meaning as its declaring row writes it, an alias `alias of <name>` (ADR-31.2.5)."""
    declared = graph.declared
    return [(name, WORD, said.meaning if (said := declared[name]).is_primary else f"alias of {said.primary}")
            for name in sorted(declared, key=lambda text: text.encode("utf-8")) if name.startswith(word)]


def _pairs(graph: Graph, word: str) -> list[tuple[str, str, str]]:
    """`fix renumber`'s `<from>=<to>` (ADR-31.2.5): before `=`, `address`'s candidates, each a stem; after it,
    `<from>=` before each of `address`'s candidates for the rest, then `<from>=-`."""
    source, equals, target = word.partition("=")
    if not equals:
        return [(candidate, STEM, described) for candidate, _, described in _addressed(graph, word, True)]
    found = [(f"{source}={candidate}", kind, described) for candidate, kind, described in _addressed(graph, target, True)]
    return found + ([(f"{source}=-", WORD, DROPPED)] if "-".startswith(target) else [])


def shell_candidates(graph: Graph, kind: str, word: str) -> list[tuple[str, str, str]]:
    """The candidates of an engine kind of ADR-31.2.5 but `registry` and `tree`, which read no graph: `entry`,
    `address`, `term` (`address`'s, then the names), `name` and `pair`."""
    if kind == "entry":
        return _addressed(graph, word, False)
    if kind == "address":
        return _addressed(graph, word, True)
    if kind == "term":
        addressed = _addressed(graph, word, True) if "-" in word else _prefix_stems(graph, word)
        return addressed + _names(graph, word)
    if kind == "name":
        return _names(graph, word)
    if kind == "pair":
        return _pairs(graph, word)
    raise ValueError(f"no shell completion kind {kind!r} reads a graph")


# -- rename ----------------------------------------------------------------------------------------------

def _rename_error(location: str, message: str, expected: str, found: str, next_action: str) -> TesseraError:
    return fail("E-LSP-RENAME", location, message, expected, found, next_action)


def _table(graph: Graph, registry: Registry, data: bytes, entry: EntryState) -> tuple[NodeTable, int] | None:
    """The entry's node table with its label positions, and the line shift of a heading row inside its file."""
    if entry.key is None:
        return node_table(data, entry.entry_id, registry.form, registry.slugs), 0
    row = graph.index.rows(data, registry).find(entry.key)
    if row is None or row.kind == "table":
        return None
    return node_table(data[row.start:row.end], entry.entry_id, registry.form, registry.slugs, row=True), row.line - 1


def _location(path: str, line: int, column: int) -> str:
    return f"{path}:{line}:{column + 1}"


def _labelled(graph: Graph, address: str, where: str) -> tuple[Registry, EntryState, Span]:
    """The node a rename answers on, with its entry: the node of an address that resolves and ends with a
    declared label or an anchor, its label where the entry's address table (`Graph.spans`) records it; refused
    otherwise, with the code the resolution or the rename answers. The one judgement of a label: `prepareRename`
    answers its range and the semantic tokens colour it as a definition span, never one without the other."""
    found = graph.resolve(address)
    parsed = grammar.parse(found["address"])
    if not parsed.segments:
        raise _rename_error(where, f"{found['address']} is an entry id, and an id is never renumbered",
                            "a declared label or anchor", f"the entry id {found['address']}",
                            "rename a label or an anchor; an entry keeps its id for good")
    registry, entry = _entry(graph, found["address"])
    span = graph.span_of(found["address"])
    if span is None:
        held = ("inside a table row, which holds no address" if registry.is_file and registry.rows.on == TABLE
                else f"no node of {entry.path}")
        raise _rename_error(where, f"{found['address']} is {held}", "a declared label or anchor", found["address"],
                            "rename a label or an anchor")
    if span.label is None:
        what = "a slug segment follows its heading" if span.kind == "heading" else "a position segment follows its item"
        raise _rename_error(where, f"{found['address']} ends with a default-form segment: {what}",
                            "a declared label or an anchor {#id}", f"the segment {parsed.segments[-1]}",
                            "edit the heading, then rewrite its citations: tessr fix renumber --plan <old address>=<new address>" if span.kind == "heading"
                            else "give the item an anchor {#id} to rename it")
    return registry, entry, span


def rename(graph: Graph, path: str, line: int, column: int, new_name: str | None, units: str) -> dict[str, Any]:
    """`prepareRename` (`new_name` None) and `rename`: a declared label or an anchor, at its declaration or
    under a citation of an address it ends. The plan edits the label where it is declared and rewrites every citation of
    every address the rename changes (the node's and its descendants'), with the exact-token rewriter `renumber` uses.
    On a name citation it is refused `E-LSP-RENAME` at the cursor, its `next:` the ledger act that renames it, `tessr
    retire --name`, then the new name written in its row and `tessr fix name` (ADR-23.2.4); the new name is proven by reading the edited document under its
    form, so a name that breaks the label's shape or collides is refused, never guessed. Nothing is written."""
    target = at(graph, path, line, column)
    if target is None:
        return {"address": None}
    if isinstance(target.citation, NameCitation):
        written = shown_span(target.citation.span)
        raise _rename_error(_location(path, line, column),
                            f'{literal(written)} is a declared name of {target.address}: a name is never renamed by an edit',
                            "a declared label or anchor", f'the name {literal(written)}',
                            "a name changes only by a ledger act, and the language server writes no ledger: "
                            f'tessr retire --name {quoted(target.citation.name)} --by "<new name>"; then write "<new '
                            'name>" in the name\'s row, and rewrite its citations: tessr fix name --plan')
    registry, entry, span = _labelled(graph, target.address, _location(path, line, column))
    label, declared_line = span.label, span.label_line
    lines = Lines(graph.tree)
    if target.citation is not None:
        citation = target.citation
        edit_range = lines.range(path, line, citation.end - len(label), citation.end, units)
    else:
        edit_range = lines.range(entry.path, declared_line, span.label_column, span.label_column + len(label), units)
    result: dict[str, Any] = {"address": span.address, "label": label, "range": edit_range}
    if new_name is None:
        return result
    declaration = _location(entry.path, declared_line, span.label_column)
    if new_name == label:
        raise _rename_error(declaration, "the new name equals the current label", "a different label",
                            new_name, "type another name")
    data = graph.document(registry, entry.path)
    read = _table(graph, registry, data, entry) if data is not None else None
    node = read[0].find(span.address) if read is not None else None
    if read is None or node is None:
        raise _rename_error(declaration, f"{entry.path} does not hold {span.address} where its address table "
                            "records it", f"the node {span.address} in {entry.path}", "no such node",
                            "check the tree, then rename again: tessr check")
    table, shift = read
    edited = rewrite(data, [(declared_line, span.label_column, span.label_column + len(label), new_name)])
    rebuilt = _table(graph, registry, edited, entry)
    if rebuilt is None or rebuilt[0].errors:
        reason = rebuilt[0].errors[0].message if rebuilt is not None else "the row is no longer read"
        raise _rename_error(declaration, f"renaming {label} to {new_name} breaks the document form: {reason}",
                            "a name of the label's shape, unique where it is declared", new_name,
                            "choose a name that keeps the label's shape and collides with no other address")
    after_table, after_shift = rebuilt
    renamed = next((other for other in after_table.nodes
                    if other.line + after_shift == node.line + shift and other.kind == node.kind), None)
    if renamed is None or renamed.label != new_name:
        raise _rename_error(declaration, f"{new_name} is not read as the node's label",
                            "a name of the label's shape", new_name,
                            "choose a name that keeps the label's shape")
    by_line = {(other.line + after_shift, other.kind): other.address for other in after_table.nodes}
    mapping = {old.address: by_line[(old.line + shift, old.kind)] for old in table.nodes
               if (old.address == node.address or old.address.startswith(node.address + "."))
               and (old.line + shift, old.kind) in by_line}
    edits: dict[str, list[tuple[int, int, int, str]]] = {
        entry.path: [(declared_line, span.label_column, span.label_column + len(label), new_name)]}
    rewrites = []
    for citation in graph.table.citations:
        if citation.address in mapping and not graph.state.in_history(citation.path):
            edits.setdefault(citation.path, []).append((citation.line, citation.start, citation.end,
                                                        citation.replacement(mapping[citation.address])))
            rewrites.append({"path": citation.path, "line": citation.line, "column": citation.column,
                             "from": citation.address, "to": mapping[citation.address]})
    out_edits = []
    for edit_path in sorted(edits, key=_by_bytes):
        for edit_line, start, end, text in sorted(edits[edit_path]):
            out_edits.append({"path": edit_path, **lines.range(edit_path, edit_line, start, end, units),
                              "text": text})
    result.update({"new_name": new_name, "renames": [[old, mapping[old]] for old in sorted(mapping, key=_by_bytes)],
                   "edits": out_edits, "rewrites": rewrites, "plan": edits})
    return result


def term_at(graph: Graph, path: str, line: int, column: int) -> str | None:
    """The brief's argument at a position: the address at it, else the word (letters, digits, `_`, `-`) under
    the cursor. A name whose number only counts is asked as written: the Ledger may give it another (ADR-23.2.6)."""
    target = at(graph, path, line, column)
    if target is not None:
        return target.citation.name if isinstance(target.citation, NameCitation) and graph.names.counted else target.address
    text = Lines(graph.tree).text(path, line)
    for match in re.finditer(r"[\w-]+", text):
        if match.start() <= column <= match.end():
            return match.group(0)
    return None


_LOCATED = re.compile(r"(.+):([0-9]+):([0-9]+)\Z")
_LINE_COLUMN = re.compile(r":([0-9]+):([0-9]+)\Z")


def _located(error: Diagnostic) -> tuple[str, int, int]:
    """The file an error is located in, with the line and the code-point column of its location (line 1, column 0 for
    an error located at a file, `<path>` or `<path>#<key>`). The path is the one the error carries beside its
    location, never cut from the text, since a path may hold `:` or `#` (ADR-8.2). The text is parsed only for an
    error that carries none, or that is located in no file of the judged tree (`NOWHERE`): a ref or a configuration
    key, which no file holds, or `info/grafts`, which the editor can still open."""
    if error.path is not None and error.path != NOWHERE:
        rest = error.location[len(error.path):] if error.location.startswith(error.path) else ""
        at = _LINE_COLUMN.match(rest)
        return (error.path, int(at.group(1)), int(at.group(2)) - 1) if at else (error.path, 1, 0)
    at = _LOCATED.match(error.location)
    if at:
        return at.group(1), int(at.group(2)), int(at.group(3)) - 1
    return error.location.split("#", 1)[0], 1, 0


def error_ranges(tree: Tree, errors: list[Diagnostic], tokens: dict[str, Citation],
                 units: str) -> list[dict[str, Any] | None]:
    """Each error's range in the tree (AC-224), `{"path", "line", "start", "end"}` with columns in `units`: the
    token of the citation table `check` judged (`tokens`, by location) whose first character the error is located
    at, a citation or a zero-padded lookalike, converted as a semantic token's range is; else a zero-width range at
    the error's line and column, or at line 1, column 0 for an error located at a file (`_located`); None for one
    located in no file of the tree (a registry key, a ref)."""
    lines = Lines(tree)
    out: list[dict[str, Any] | None] = []
    for error in errors:
        token = tokens.get(error.location)
        if token is not None:
            out.append({"path": token.path, **lines.range(token.path, token.line, token.start, token.end, units)})
            continue
        located = _located(error)
        if not lines.holds(located[0]):
            out.append(None)
            continue
        path, line, column = located
        out.append({"path": path, **lines.range(path, line, column, column, units)})
    return out
