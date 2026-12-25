"""`POST /v1/graph` (ADR-30.2.1, AC-323): one Judged tree's Knowledge graph in one read, what a brief answers for
every node at once, under the one Ledger view and the one stamp the caller read.

- **Nodes**: every allocated number of every Registry, the Global registry's included, by Registry key in bytes then
  number, each root followed by its sections in document order. A root's `title`, `state`, `path` and `line` are
  `list`'s; a section's are its own title and first line, its root's state and path. `resolve` is `resolve`'s answer
  for the node's Address less its `tree` (the stamp fields are the answer's own), or `{"error": …}`, the refusal with
  the suggestions `resolve` adds. A root's `text`, `text_from`, `removed_by`, `table_header` and `superseded_by` are
  its brief's `node`'s, and every node's `equal_titles` its brief's `coverage`'s: a node whose brief refuses holds
  none of them. A Global entry's case variants are not in the answer (format 3): a brief asked of the engine still
  answers them. A section, listed only under a root whose text the tree shows, holds no text and its `within`, its
  bytes inside its root's text.
- **Citations**: every address and name Citation, and every relative link of the citation table, inside a root's
  text, by root in node order then by their bytes there: a link C5 judges carries `judged` true, one written in
  history or in a file of a Registry that declares `check_links = false` `judged` false, and one C5 leaves unjudged
  under `links.untracked` is not listed (ADR-30.2.1). `to` is the Address a brief's cites name for it when it
  resolves, else `null`; for a link, the node of the file its destination names (`Graph.link_target`). `code` is the
  finding `check` locates at its first character, a link's being one of C5's. `within` and `destination` count bytes
  of the UTF-8 of the root's text as served, never of the file (`_Offsets`); `range` is the file's, as `/v1/citers`
  answers it in UTF-32 units. Every Citation carries its `scope`: this repository's own (`project.scope`) for one written
  without a scope; for a foreign one (ADR-33.2.2, ADR-33.2.11), the scope it writes and `verdict`, the verdict `check`
  gave it (`scopes.Judged`), `to` the Address it resolves to in that scope when verified, `code` its refusal's when
  refused; a foreign Citation of a scope the configuration does not declare holds `verdict` `null` and the code
  `check` locates at it, `E-CITE-SCOPE`. A local Citation's `verdict` is `null`.
- **Names**: every global entry, its names as its declaring row writes them and the Ledger binds them to it, and
  `ended`, its names the tree does not read active, as `list` answers them.
- **Excluded files**: `excluded_files`, how many tracked files the Citation scope leaves out, a brief's
  `coverage.excluded.files`.
- **Scopes**: `scopes` gives each scope a listed Citation cites its coordinate, the fingerprint its last fetch
  brought and its tip's own committer date; `declared_scopes` every scope the configuration declares, cited or not.
  A verified foreign Citation carries `cited`, the digest of the node it was verified against (`cited_digest`), read
  from the scope's store as a brief of it reads it at the fetched tip.
- **Outside citers**: every node lists the citations of its exact Address that no Entry's document holds
  (`outside_citers`), which `citations` cannot list, since their text is in no root.
- **Fields**: every root lists the lines of its Registry's declared fields (`fields`), each read by the reader
  `check` judges by (`shapes.read_fields`).

Reads only: it writes no file, ref or Ledger, and never fetches."""

from __future__ import annotations

import bisect
import codecs
from typing import Any

from ..config.config import Registry
from ..config.config import DesiredState
from ..documents import address as grammar, destinations, shapes
from ..documents.forms import outline
from ..documents.markdown import SourceLine, split_lines
from ..documents.rows import LOCATOR_MARK, TABLE
from ..foundation.errors import Diagnostic, TesseraError
from ..foundation.slug import slug
from ..kb.cited import cited_digest
from ..registries import drafts
from ..registries.entries import RETIRED, REMOVED, EntryState, places
from ..registries.granted import committer_instant
from ..registries.ledger import ACTIVE, RELEASED
from ..registries.names import NamesJudgement, name_state
from . import brief as briefing, links as linking, resolution, scopes as foreign_scopes, suggestions
from .check import owner_keys
from .citations import Citation, ForeignCitation, ForeignName, Link, NameCitation, scan_bytes, token_pattern

FORMAT = 3
"""The second floor's format number (ADR-30.2.1): the graph answer's and the Knowledge base file's."""
ROOT, SECTION, ROW = "root", "section", "row"
"""A node's `kind`: a Directory registry's Entry, a node inside one, and an Entry of a File registry or the Global
registry, which is a row."""
ADDRESS, NAME, LINK = "address", "name", "link"
BRIEF_FIELDS = ("text", "text_from", "removed_by", "table_header", "superseded_by")
"""A root's fields its brief's `node` gives (ADR-30.2.1), each where the brief holds it."""
LINK_CODES = "E-LINK-"
"""The prefix of C5's codes: a link's `code` is one of them, an address or name Citation's never is."""


def _by_bytes(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def _column_bytes(raw: bytes, column: int) -> int:
    """The byte offset in a line's bytes `raw` of its code point `column`, as `split_lines` decodes it: each invalid
    sequence one U+FFFD, so a column past one counts it once whatever its length."""
    try:
        return len(raw.decode("utf-8")[:column].encode("utf-8"))
    except UnicodeDecodeError:
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        decoded = 0
        for offset in range(len(raw)):
            if decoded >= column and not decoder.getstate()[0]:
                return offset
            decoded += len(decoder.decode(raw[offset:offset + 1]))
        return len(raw)


def bound_names(judgement: NamesJudgement, number: int) -> list[str]:
    """The names of the Global entry `number`: those its declaring row writes, primary first, that the Ledger binds
    to it and has not released; none when no row of the tree declares it."""
    row = judgement.row_of(number)
    if row is None:
        return []
    bindings = judgement.bindings()
    return [declared.name for declared in row.names
            if declared.name in bindings and bindings[declared.name].number == number
            and bindings[declared.name].state != RELEASED]


def declared_scopes(state: DesiredState) -> list[dict[str, Any]]:
    """Every scope the configuration declares, cited or not, in the order of their bytes (ADR-30.2.1). Each is
    judged: the configuration this build reads declares a scope by its `url` alone, and a scope so declared is fetched
    and its Citations judged (ADR-33.2.3)."""
    return [{"scope": scope, "judged": True} for scope in sorted(state.scopes, key=_by_bytes)]


class _Offsets:
    """Byte offsets inside one root's text as a brief serves it, the bytes `data[start:end]` decoded with each
    invalid sequence replaced by U+FFFD, three bytes in UTF-8 (ADR-30.2.1): equal to the file's offsets less `start`
    while those bytes are valid UTF-8, else counted in the decoded text."""

    def __init__(self, data: bytes, lines: list[SourceLine], start: int, end: int):
        self.data, self.lines, self.start = data, lines, start
        try:
            data[start:end].decode("utf-8")
        except UnicodeDecodeError:
            self.served = data[start:end].decode("utf-8", "replace").encode("utf-8")
            self.valid = False
        else:
            self.served = data[start:end]
            self.valid = True

    def of(self, absolute: int) -> int:
        """The offset in the served text of the file's byte `absolute`, a character boundary inside the root."""
        if self.valid:
            return absolute - self.start
        return len(self.data[self.start:absolute].decode("utf-8", "replace").encode("utf-8"))

    def at(self, line: int, column: int) -> int:
        """The offset in the served text of a code point `column` of the file's `line`."""
        source = self.lines[line - 1]
        return self.of(source.start + _column_bytes(self.data[source.start:source.end], column))

    def text(self, within: list[int]) -> str:
        """The served text's bytes `within`, decoded: a citation's span as written."""
        return self.served[within[0]:within[1]].decode("utf-8")

    def line_end(self, line: int) -> int:
        """The offset in the served text just after the last character of the file's `line` that is no blank."""
        source = self.lines[line - 1]
        return self.of(source.start + len(self.data[source.start:source.end].rstrip(b" \t\r")))


Written = Citation | NameCitation | Link | ForeignCitation | ForeignName
"""A token `_written` lists: a local Citation, a link, or a foreign Citation of an Address or a name."""


def recorded_path(registry: Registry, entry: EntryState) -> str | None:
    """The path an Entry's Ledger row records (ADR-30.2.1, `recorded`), whether or not the tree holds a file there:
    a followed Entry's below the declaration it was followed from; None for a row that records none."""
    if entry.followed_from is not None:
        return entry.followed_from.partition(LOCATOR_MARK)[0] if registry.is_file else entry.followed_from
    if entry.row is None or not entry.row.locator:
        return None
    return registry.path if registry.is_file else registry.repo_path(entry.row.locator)


class Knowledge:
    """The Knowledge graph of `graph`'s tree (`answer`): `findings`, the findings `check` gave that tree, keyed by the
    location of their first character; `untracked`, the links C5 left unjudged under `links.untracked`; `foreign`, the
    verdicts `check` gave that tree's foreign Citations and the scopes it read them in (`scopes.Judged`)."""

    def __init__(self, graph: briefing.Graph, findings: list[Diagnostic], untracked: list[Link],
                 foreign: foreign_scopes.Judged):
        self.graph = graph
        self.state = graph.state
        self.found: dict[str, list[Diagnostic]] = {}
        for finding in findings:
            self.found.setdefault(finding.location, []).append(finding)
        self.untracked = frozenset(untracked)
        self.verdicts = {(isinstance(item.citation, ForeignName), item.citation.location): item
                         for items in foreign.verdicts.values() for item in items}
        self.views = foreign.views
        self.cited: set[str] = set()
        self._foreign_graphs: dict[str, briefing.Graph] = {}
        self._digests: dict[tuple[str, str], str] = {}
        self._outside: dict[str, list[dict[str, Any]]] | None = None
        self._pattern = token_pattern(self.state.prefixes(), self.state.relaxed())
        self._owners = owner_keys(self.state)
        self.place_of = places(graph.judgements)
        self.owner = briefing.registry_of(self.state)
        head = graph.names.head if graph.names is not None else None
        self._declaring = {row.number: row.locator.rpartition(LOCATOR_MARK)[0] or None
                           for row in (head.rows if head is not None else ())}
        """The file each global entry's Ledger row records."""
        self._sources: dict[str, list[SourceLine]] = {}
        self._described: dict[tuple[str, str | None], dict[str, Any]] = {}
        self._registries: dict[str, Registry | None] = {}
        self._slugs: dict[str, str] = {}
        self._by_path: dict[str, list[tuple[Written, int, int, str]]] | None = None
        self.unjudged = linking.unjudged(self.state)
        self.titled = self._titled()

    # -- the answer ------------------------------------------------------------------------------------------------

    def answer(self) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        citations: list[dict[str, Any]] = []
        keys = list(self.state.registries)
        if self.state.names is not None:
            keys.append(self.state.names.key)
        for key in sorted(keys, key=_by_bytes):
            if self.state.names is not None and key == self.state.names.key:
                for number in sorted(self.graph.names.entries):
                    node, own = self._global(number)
                    nodes.append(node)
                    if own is not None:
                        citations.extend(self._citations_of(node, own, [], self._row_offsets(own)))
                continue
            registry = self.state.registries[key]
            judgement = self.graph.judgements[key]
            for number in sorted(judgement.entries):
                emitted, cited = self._entry(registry, judgement.entries[number])
                nodes.extend(emitted)
                citations.extend(cited)
        outside = self._outside_citers()
        for node in nodes:
            node["outside_citers"] = outside.get(node["address"], [])
        return {"project": self.state.project, "slugs": self.state.slugs, "scope": self.state.scope,
                "scopes": self._scopes(), "declared_scopes": declared_scopes(self.state), "nodes": nodes,
                "citations": citations, "names": self._names(), "excluded_files": len(self.graph.table.excluded)}

    def _entry(self, registry: Registry, entry: EntryState) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """An Entry of a Directory or File registry: its root, then its sections when the tree shows its text; and
        the citations inside that text."""
        spans = self.graph.spans(registry, entry) if entry.declares else []
        root = spans[0] if spans else None
        address = entry.entry_id
        node = {"address": address, "registry": registry.key, "kind": ROW if registry.is_file else ROOT,
                "parent": None, "title": root.title if root else None, "state": entry.state,
                "path": entry.path if root else None, "line": root.line if root else None,
                "resolve": self._resolve(address), "recorded": recorded_path(registry, entry)}
        own = self._root_brief(node)
        if own is None or root is None:
            if node.get("text"):
                node["last_title"] = self._last_title(registry, entry)
            node["fields"] = []
            return [node], []
        data = self.graph.document(registry, root.path)
        offsets = _Offsets(data, self._source(root.path, data), root.start, root.end)
        node["fields"] = self._fields(registry, entry, root, spans, data, offsets)
        ended = entry.state in (RETIRED, REMOVED)
        nodes = [node]
        holding = [root]
        for span in spans[1:]:
            while not (holding[-1].start <= span.start and span.end <= holding[-1].end):
                holding.pop()
            section = {"address": span.address, "registry": registry.key, "kind": SECTION,
                       "parent": holding[-1].address, "title": span.title, "state": entry.state,
                       "path": entry.path, "line": span.line, "resolve": self._resolve(span.address),
                       "within": [offsets.of(span.start), offsets.of(span.end)]}
            holding.append(span)
            if self._briefs(span.address, section["resolve"]):
                section["equal_titles"] = self._equal_titles(span.address, None if ended else span.title)
            nodes.append(section)
        return nodes, self._citations_of(node, own, spans, offsets)

    def _last_title(self, registry: Registry, entry: EntryState) -> str | None:
        """The title an Entry the tree no longer holds had in its last text (ADR-30.2.1), read as the tree's are."""
        data = self.graph.last_text(registry, entry).data
        if registry.is_file:
            return self.graph.index.rows(data, registry).find(entry.row.locator[len(LOCATOR_MARK):]).title
        root = self.graph.index.entry_addresses(registry, data, entry.entry_id, None)["root"]
        return briefing.root_title(entry.entry_id, root[6], registry.former)

    def _global(self, number: int) -> tuple[dict[str, Any], tuple[str, int, int] | None]:
        """A global entry, its row: the node and the lines its brief's cites are read on."""
        names = self.state.names
        address = names.entry_id(number)
        entry_state = self.graph.names.entries[number]
        row = resolution.global_row(self.graph.tree, self.graph.names, number) if entry_state != RETIRED else None
        node = {"address": address, "registry": names.key, "kind": ROW, "parent": None,
                "title": row["name"] if row else None, "state": entry_state, "path": row["path"] if row else None,
                "line": row["line"] if row else None, "resolve": self._resolve(address), "fields": [],
                "recorded": self._declaring.get(number)}
        return node, self._root_brief(node)

    def _fields(self, registry: Registry, entry: EntryState, root: briefing.Span, spans: list[briefing.Span],
                data: bytes, offsets: _Offsets) -> list[dict[str, Any]]:
        """A root's `fields` (ADR-30.2.1): one item for each line of a field its Registry's shape declares, in line
        order, read by the reader `check` judges an Entry's fields by (`shapes.read_fields`, on the bytes and with the
        facts C6 reads, `check.shape_findings`): `node` the deepest node holding the line, `value` the value read,
        `within` its bytes inside the root's text, from its first character to its last, and `fits` whether C6 finds
        nothing to refuse in it. None for a Registry that declares no field, or whose entries are table rows, which
        C6 does not read."""
        shape = registry.shape
        if shape is None or not shape.fields or (registry.is_file and registry.rows.on == TABLE):
            return []
        piece = data[root.start:root.end] if registry.is_file else data
        shift = root.line - 1 if registry.is_file else 0
        head = self.graph.heads.get(registry.key)
        granted = dict(head.granted).get(entry.row.number) if head is not None else None
        cited = tuple((citation.line, citation.start, citation.end, citation.address)
                      for citation in scan_bytes(root.path, piece, self._pattern))
        facts = shapes.EntryFacts(entry.entry_id, registry.key, granted, cited, self._owners)
        out = []
        for line, fits in shapes.read_fields(shape, outline(piece, registry.form, row=registry.is_file), facts):
            first, last = line.first + shift, line.last + shift
            if line.block:
                within = ([offsets.at(first, 0), offsets.line_end(last)] if first <= last
                          else [offsets.line_end(line.line + shift)] * 2)
            else:
                within = [offsets.at(first, line.start),
                          offsets.at(first, line.end) if first == last else offsets.line_end(last)]
            out.append({"node": self._holder(root.address, spans, line.line + shift), "name": line.name,
                        "value": line.value, "within": within, "fits": fits})
        return out

    # -- the answers each field is taken from ------------------------------------------------------------------------

    def _resolve(self, address: str) -> dict[str, Any]:
        """`resolve`'s answer for `address` in the tree (`Service._resolved`), less `tree`; or its refusal, with the
        suggestions `resolve` adds, as `{"error": …}`."""
        graph = self.graph
        try:
            found = resolution.resolve(self.state, graph.tree, address, graph.index,
                                       judge=lambda registry: graph.judgements[registry.key],
                                       reasons=graph.retirement_reasons, releases=graph.release_epochs,
                                       removal=graph.removing_commit, successors=graph.successors,
                                       named=lambda: graph.names, granted=self._granted)
        except TesseraError as refusal:
            return {"error": suggestions.suggested(graph, address, refusal).to_json()}
        return {key: value for key, value in found.items() if key != "tree"}

    def _granted(self) -> dict[str, str]:
        return drafts.granted_all(self.state, self.graph.heads)

    def _briefs(self, address: str, resolved: dict[str, Any]) -> bool:
        """Whether `tessr brief <address>` answers (`Service.brief`), from `resolved`, `resolve`'s answer for it: the
        brief resolves an Address as `resolve` does (`Graph.answer`), but answers a removed Entry and its sections,
        which `resolve` refuses, unless the Address is written in a former prefix."""
        if "error" not in resolved:
            return True
        found = self.graph.entry_of(address)
        return (found is not None and found[1].state == REMOVED
                and resolution.former_refusal(self.state, address, "brief", self._granted) is None)

    def _root_brief(self, node: dict[str, Any]) -> tuple[str, int, int] | None:
        """A root's fields its brief gives (`brief.node_of`): `text`, `text_from`, `removed_by`, `table_header` and
        `superseded_by` where the brief's `node` holds them, then its `equal_titles`; none when the brief refuses. The
        lines its cites are read on, None for none."""
        address = node["address"]
        if not self._briefs(address, node["resolve"]):
            return None
        shown, _, own = briefing.node_of(self.graph, address)
        for field_name in BRIEF_FIELDS:
            if field_name in shown:
                node[field_name] = shown[field_name]
        node["equal_titles"] = self._equal_titles(address, shown["title"])
        return own

    def _titled(self) -> dict[str, list[dict[str, Any]]]:
        """Every resolving Entry with a title, by its title's slug, in the brief's order (key, then number): the
        candidates of every node's `equal_titles`."""
        out: dict[str, list[dict[str, Any]]] = {}
        for key in sorted(self.state.registries):
            registry = self.state.registries[key]
            judgement = self.graph.judgements[key]
            for number in sorted(judgement.entries):
                other = judgement.entries[number]
                if not other.resolves:
                    continue
                spans = self.graph.spans(registry, other)
                if spans and spans[0].title:
                    out.setdefault(self._slug(spans[0].title), []).append(
                        {"address": other.entry_id, "title": spans[0].title, "path": other.path})
        return out

    def _slug(self, title: str) -> str:
        """`title`'s slug under the project's policy, computed once per title: a document form's section titles
        repeat across its entries."""
        if title not in self._slugs:
            self._slugs[title] = slug(title, self.state.slugs)
        return self._slugs[title]

    def _equal_titles(self, address: str, title: str | None) -> list[dict[str, Any]]:
        """A node's `equal_titles` as its brief's `coverage` gives them: the entries whose title has the slug of the
        brief's title, `title` (`None` for an ended node, which has none)."""
        if not title:
            return []
        return [item for item in self.titled.get(self._slug(title), []) if item["address"] != address]

    def _names(self) -> list[dict[str, Any]]:
        """Every global entry with its state and its names: those its declaring row writes, primary first, that the
        Ledger binds to it and has not released; none when no row of the tree declares it. And `ended`, every name
        of it the tree does not read active, as `list` answers them (`names.name_state`), in the order of the
        Ledger's names record: what `list` and a brief by such a name say of it."""
        if self.state.names is None:
            return []
        judgement = self.graph.names
        ended: dict[int, list[dict[str, Any]]] = {}
        for bound in judgement.bindings().values():
            if bound.state != ACTIVE:
                ended.setdefault(bound.number, []).append(name_state(judgement, bound))
        out = []
        for number in sorted(judgement.entries):
            item = {"address": self.state.names.entry_id(number), "state": judgement.entries[number],
                    "names": bound_names(judgement, number), "ended": ended.get(number, [])}
            declaration = self._declaration(number)
            if declaration is not None:
                item["declaration"] = declaration
            out.append(item)
        return out

    def _declaration(self, number: int) -> dict[str, Any] | None:
        """A Global entry the configuration declares, a Registry's own names (ADR-23.2.6), has no brief text, and a
        clone's `find` reads its one part from the configuration's lines that `resolution.global_row` locates
        (`parts.Parts`): those lines and their bytes, the last line's ending left out, comments included
        (ADR-30.2.1, `declaration`). None for an entry a declaring file's row declares, or no row."""
        judgement = self.graph.names
        row = judgement.row_of(number)
        if row is None or row.registry is None:
            return None
        found = resolution.global_row(self.graph.tree, judgement, number)
        if found is None:
            return None
        first, last = found["lines"]
        source = split_lines(judgement.config)
        text = judgement.config[source[first - 1].start:source[last - 1].end]
        return {"lines": [first, last], "text": text.decode("utf-8", "replace")}

    # -- citations -----------------------------------------------------------------------------------------------

    def _source(self, path: str, data: bytes) -> list[SourceLine]:
        if path not in self._sources:
            self._sources[path] = split_lines(data)
        return self._sources[path]

    def _row_offsets(self, own: tuple[str, int, int]) -> _Offsets:
        """A global entry's row: its line, its line ending included, as `resolution.global_row` serves it."""
        data = self.graph.tree.shown(own[0])
        source = self._source(own[0], data)[own[1] - 1]
        return _Offsets(data, self._source(own[0], data), source.start, source.end_with_newline)

    def _citations_of(self, node: dict[str, Any], own: tuple[str, int, int], spans: list[briefing.Span],
                      offsets: _Offsets) -> list[dict[str, Any]]:
        """The citations inside a root's text, on the lines `own` its brief reads its cites on (path, first and last
        line): its address and name Citations, local and foreign, and its links, each with whether C5 judges it, by
        their bytes in that text."""
        path, first, last = own
        place = self.place_of(path, first)
        historic = self.state.in_history(path)
        out = []
        for written, end_line, end, kind in self._written().get(path, []):
            if not first <= written.line <= last:
                continue
            within = [offsets.at(written.line, written.start), offsets.at(end_line, end)]
            item = {"root": node["address"], "node": self._holder(node["address"], spans, written.line),
                    "kind": kind, "within": within,
                    "span": offsets.text(within),
                    "range": _range(written.line, written.start, end_line, end)}
            item["cited"] = None
            if isinstance(written, (ForeignCitation, ForeignName)):
                to, item["scope"], item["verdict"], item["code"] = self._foreign(written)
                item["outside_policy"] = False
                if item["verdict"] == foreign_scopes.VERIFIED:
                    item["cited"] = self._cited(item["scope"], to)
            else:
                if kind == LINK:
                    target = self.graph.link_target(written)
                    to = target[1] if target is not None else None
                    item["destination"] = [offsets.at(written.destination_line, written.destination_start),
                                           offsets.at(written.destination_line, written.destination_end)]
                    item["code"] = self._code(written.location, True)
                    item["judged"] = not self.unjudged(written.path)
                else:
                    described = self._describe(written.address, place)
                    to = described["address"] if described["code"] is None else None
                    item["code"] = self._code(written.location, False)
                item["scope"], item["verdict"] = self.state.scope, None
                item["outside_policy"] = briefing.outside_policy(self.graph, self._registry(to), written,
                                                                 self.place_of, historic)
            item["to"] = to
            item["history"] = historic
            out.append(item)
        return sorted(out, key=lambda item: (item["within"][0], item["within"][1], item["kind"]))

    def _written(self) -> dict[str, list[tuple[Written, int, int, str]]]:
        """Every address Citation, bound name Citation, listed link (`_listed`) and foreign Citation of the tree, by
        path, each with the line and character just after it and its kind: read once, so each root reads only its own
        file's."""
        if self._by_path is None:
            table = self.graph.table
            self._by_path = {}
            for citation in table.citations:
                self._by_path.setdefault(citation.path, []).append((citation, citation.line, citation.end, ADDRESS))
            for named in table.names:
                if named.address is not None:
                    self._by_path.setdefault(named.path, []).append((named, *named.last, NAME))
            for link in table.links:
                if self._listed(link):
                    self._by_path.setdefault(link.path, []).append((link, link.end_line, link.end, LINK))
            for foreign in table.foreign:
                self._by_path.setdefault(foreign.path, []).append((foreign, foreign.line, foreign.end, ADDRESS))
            for foreign_name in table.foreign_names:
                end_line, _, end = foreign_name.pieces[-1]
                self._by_path.setdefault(foreign_name.path, []).append((foreign_name, end_line, end, NAME))
        return self._by_path

    def _foreign(self, written: ForeignCitation | ForeignName) -> tuple[str | None, str, str | None, str | None]:
        """A foreign Citation's `to`, `scope`, `verdict` and `code` (ADR-30.2.1); its `outside_policy` is false, as for
        every Citation of no Registry of this repository. Of a scope the configuration declares: the verdict
        `check` gave it (`scopes.judged`), its Address in its scope when verified, its refusal's code when refused. Of
        any other scope: no verdict, and the code `check` locates at it, `E-CITE-SCOPE`. `check` judges no Citation in
        history: one there holds no verdict, no `to` and no code, as a local Citation there holds no code."""
        scope = written.scope
        if scope not in self.state.scopes:
            return None, scope, None, self._code(written.location, False)
        self.cited.add(scope)
        judged = self.verdicts.get((isinstance(written, ForeignName), written.location))
        if judged is None:
            return None, scope, None, None
        if judged.verdict == foreign_scopes.REFUSED:
            return None, scope, judged.verdict, judged.finding.code
        if judged.verdict == foreign_scopes.UNVERIFIED:
            return None, scope, judged.verdict, None
        if isinstance(written, ForeignCitation):
            return written.address, scope, judged.verdict, None
        view = self.views[scope]
        number = view.names().bindings()[written.name].number
        return view.state.names.entry_id(number), scope, judged.verdict, None

    def _cited(self, scope: str, address: str) -> str:
        """`cited` of a verified Citation of `address` in `scope` (`cited_digest`): the node read from the scope's
        store at its fetched tip as its brief reads it (`brief.node_of` over `scopes.foreign_graph`), the names bound
        to it there when it is a Global entry. Computed once per node cited."""
        slot = (scope, address)
        if slot not in self._digests:
            view = self.views[scope]
            if scope not in self._foreign_graphs:
                self._foreign_graphs[scope] = foreign_scopes.foreign_graph(view)
            graph = self._foreign_graphs[scope]
            node = briefing.node_of(graph, address)[0]
            names = (bound_names(graph.names, grammar.parse(address).number)
                     if graph.is_global(address) else [])
            self._digests[slot] = cited_digest(names, node)
        return self._digests[slot]

    def _scopes(self) -> dict[str, dict[str, str | None]]:
        """Each declared foreign scope a listed Citation cites, with the coordinate `check` read it at (ADR-33.2.4):
        its tip and Ledger digest, the fingerprint its last fetch brought (`Foreign.identity`) and its tip's own
        committer date, read in its store; every one `null` for a scope never fetched, the fingerprint alone for a
        fetch that brought none (ADR-30.2.1). A scope only Citations in history cite, which `check` does not read,
        at its store's coordinate (`scopes.opened`)."""
        out = {}
        for scope in self.cited:
            view = (self.views[scope] if scope in self.views
                    else foreign_scopes.opened(self.graph.git, self.graph.index, scope))
            out[scope] = ({**view.to_json(), "identity": view.identity,
                           "committed": committer_instant(view.git, view.tip)} if view is not None
                          else {"tip": None, "ledgers": None, "identity": None, "committed": None})
        return out

    def _outside_citers(self) -> dict[str, list[dict[str, Any]]]:
        """Each node's `outside_citers` by its Address (ADR-30.2.1): the citations and link edges of that exact
        Address that no node holds (`Graph.citer`), so that no root's text holds them and `citations` lists none of
        them, each as a brief lists such a citer, less the citing node it has none of (`brief.citers_of`): its
        `path`, `line`, `kind`, `outside_policy`, `history`, and a name's `span`, one item for a line that cites it
        several times, in the brief's order; and `ranges`, the token range of each Citation the item stands for, as
        `/v1/citers` answers it in UTF-32 units, by their first column, so `citers` over the file lists each. A line no root's span holds is held by no node: every node lies inside
        its root, so each file's root spans, read once, answer it for every citation of the file."""
        graph = self.graph
        roots: dict[str, list[tuple[int, int]]] = {}
        out: dict[str, list[dict[str, Any]]] = {}
        for address, citations in graph.citers.items():
            registry = None if graph.is_global(address) else self._registry(address)
            items: dict[tuple, dict[str, Any]] = {}
            for citation in citations:
                if citation.path not in roots:
                    roots[citation.path] = sorted(
                        (spans[0].line, spans[0].last_line) for held in graph.by_path.get(citation.path, [])
                        if (spans := graph.spans(*held)) and spans[0].path == citation.path)
                held = roots[citation.path]
                at = bisect.bisect_right(held, (citation.line, float("inf"))) - 1
                if at >= 0 and held[at][0] <= citation.line <= held[at][1]:
                    continue
                historic = self.state.in_history(citation.path)
                item = {"path": citation.path, "line": citation.line, "kind": citation.kind,
                        "outside_policy": briefing.outside_policy(graph, registry, citation, self.place_of, historic),
                        "history": historic}
                if isinstance(citation, NameCitation):
                    item["span"] = citation.span
                slot = (_by_bytes(citation.path), citation.line, citation.kind, item.get("span", ""))
                items.setdefault(slot, {**item, "ranges": []})["ranges"].append(_token_range(citation))
            if items:
                out[address] = [{**items[slot], "ranges": sorted(items[slot]["ranges"], key=lambda place: place["start"])}
                                for slot in sorted(items)]
        return out

    def _holder(self, root: str, spans: list[briefing.Span], line: int) -> str:
        """The deepest node of the root holding `line`, as a brief's citer is found (`Graph.citer`); the root itself
        for a row."""
        holding = [span for span in spans if span.line <= line <= span.last_line]
        if not holding:
            return root
        return min(holding, key=lambda span: (span.last_line - span.line, -span.line, -len(span.address))).address

    def _registry(self, address: str | None) -> Registry | None:
        """The Registry of a cited Address, None for a global entry's and for none: a citer's policy is its
        cited node's Registry's."""
        if address is None:
            return None
        if address not in self._registries:
            self._registries[address] = self.state.registries.get(self.owner(address) or "")
        return self._registries[address]

    def _describe(self, address: str, place: str | None) -> dict[str, Any]:
        slot = (address, place)
        if slot not in self._described:
            self._described[slot] = briefing.describe(self.graph, address, place)
        return self._described[slot]

    def _code(self, location: str, link: bool) -> str | None:
        """The code of the first finding `check` locates at `location`, a link's from C5, a Citation's from any other
        arm; None when it locates none."""
        for finding in self.found.get(location, []):
            if finding.code.startswith(LINK_CODES) == link:
                return finding.code
        return None

    def _listed(self, link: Link) -> bool:
        """Whether the answer lists `link` (ADR-30.2.1): relative, and not left unjudged by C5 under
        `links.untracked`, whether or not C5 reads its file (UGD-7.1)."""
        return destinations.resolve(link.path, link.destination) is not None and link not in self.untracked


def _range(line: int, start: int, end_line: int, end: int) -> dict[str, int]:
    """A citation's place in its file as `/v1/citers` answers it in UTF-32 units (`navigation.Lines.range`): a
    column there is the code point column itself, so no line is read; `end_line` only when it ends on a later line."""
    if end_line == line:
        return {"line": line, "start": start, "end": end}
    return {"line": line, "start": start, "end_line": end_line, "end": end}


def _token_range(citation: briefing.Cited) -> dict[str, int]:
    """A citer's token range as `/v1/citers` answers it in UTF-32 units (`navigation.Lines.token`): an Address's on
    its line, a name's to its last code point, a link edge's the link's whole."""
    if isinstance(citation, briefing.LinkEdge):
        link = citation.link
        return _range(link.line, link.start, link.end_line, link.end)
    if isinstance(citation, NameCitation):
        return _range(citation.line, citation.start, *citation.last)
    return _range(citation.line, citation.start, citation.line, citation.end)


def answer(graph: briefing.Graph, findings: list[Diagnostic], untracked: list[Link],
           foreign: foreign_scopes.Judged) -> dict[str, Any]:
    return Knowledge(graph, findings, untracked, foreign).answer()

