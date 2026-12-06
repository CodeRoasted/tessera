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
- **Citations**: every address and name Citation, and every link `check`'s arm C5 judges, inside a root's text, by
  root in node order then by their bytes there. `to` is the Address a brief's cites name for it when it resolves,
  else `null`; for a link, the node of the file its destination names (`_link_target`). `code` is the finding
  `check` locates at its first character, a link's being one of C5's. `within` and `destination` count bytes of the
  UTF-8 of the root's text as served, never of the file (`_Offsets`); `range` is the file's, as `/v1/citers` answers
  it in UTF-32 units. Every Citation carries its `scope`: this repository's own (`project.scope`) for one written
  without a scope; for a foreign one (ADR-33.2.2, ADR-33.2.11), the scope it writes and `verdict`, the verdict `check`
  gave it (`scopes.Judged`), `to` the Address it resolves to in that scope when verified, `code` its refusal's when
  refused; a foreign Citation of a scope the configuration does not declare holds `verdict` `null` and the code
  `check` locates at it, `E-CITE-SCOPE`. A local Citation's `verdict` is `null`.
- **Names**: every global entry, its names as its declaring row writes them and the Ledger binds them to it.

Reads only: it writes no file, ref or Ledger, and never fetches."""

from __future__ import annotations

import codecs
from typing import Any

from ..config.config import Registry
from ..documents.anchors import heading_anchors
from ..documents.markdown import SourceLine, split_lines
from ..foundation.errors import Diagnostic, TesseraError
from ..foundation.slug import slug
from ..registries import drafts
from ..registries.entries import RETIRED, REMOVED, EntryState, places
from ..registries.ledger import RELEASED
from . import brief as briefing, links as linking, resolution, scopes as foreign_scopes, suggestions
from .citations import Citation, ForeignCitation, ForeignName, Link, NameCitation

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


Written = Citation | NameCitation | Link | ForeignCitation | ForeignName
"""A token `_written` lists: a local Citation, a judged link, or a foreign Citation of an Address or a name."""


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
        self.place_of = places(graph.judgements)
        self.owner = briefing.registry_of(self.state)
        self._sources: dict[str, list[SourceLine]] = {}
        self._described: dict[tuple[str, str | None], dict[str, Any]] = {}
        self._anchors: dict[str, list[tuple[int, str]]] = {}
        self._registries: dict[str, Registry | None] = {}
        self._slugs: dict[str, str] = {}
        self._by_path: dict[str, list[tuple[Written, int, int, str]]] | None = None
        self.judged_link = linking.unjudged(self.state)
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
        return {"project": self.state.project, "slugs": self.state.slugs, "scope": self.state.scope,
                "scopes": self._scopes(), "nodes": nodes, "citations": citations, "names": self._names()}

    def _entry(self, registry: Registry, entry: EntryState) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """An Entry of a Directory or File registry: its root, then its sections when the tree shows its text; and
        the citations inside that text."""
        spans = self.graph.spans(registry, entry) if entry.declares else []
        root = spans[0] if spans else None
        address = entry.entry_id
        node = {"address": address, "registry": registry.key, "kind": ROW if registry.is_file else ROOT,
                "parent": None, "title": root.title if root else None, "state": entry.state,
                "path": entry.path if root else None, "line": root.line if root else None,
                "resolve": self._resolve(address)}
        own = self._root_brief(node)
        if own is None or root is None:
            return [node], []
        data = self.graph.document(registry, root.path)
        offsets = _Offsets(data, self._source(root.path, data), root.start, root.end)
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

    def _global(self, number: int) -> tuple[dict[str, Any], tuple[str, int, int] | None]:
        """A global entry, its row: the node and the lines its brief's cites are read on."""
        names = self.state.names
        address = names.entry_id(number)
        entry_state = self.graph.names.entries[number]
        row = resolution.global_row(self.graph.tree, self.graph.names, number) if entry_state != RETIRED else None
        node = {"address": address, "registry": names.key, "kind": ROW, "parent": None,
                "title": row["name"] if row else None, "state": entry_state, "path": row["path"] if row else None,
                "line": row["line"] if row else None, "resolve": self._resolve(address)}
        return node, self._root_brief(node)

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
        Ledger binds to it and has not released; none when no row of the tree declares it."""
        if self.state.names is None:
            return []
        judgement = self.graph.names
        bindings = judgement.bindings()
        out = []
        for number in sorted(judgement.entries):
            row = judgement.row_of(number)
            names = [] if row is None else [
                declared.name for declared in row.names
                if declared.name in bindings and bindings[declared.name].number == number
                and bindings[declared.name].state != RELEASED]
            out.append({"address": self.state.names.entry_id(number), "state": judgement.entries[number],
                        "names": names})
        return out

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
        line): its address and name Citations, local and foreign, and the links C5 judges, by their bytes in that
        text."""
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
            if isinstance(written, (ForeignCitation, ForeignName)):
                to, item["scope"], item["verdict"], item["code"] = self._foreign(written)
                item["outside_policy"] = False
            else:
                if kind == LINK:
                    to = self._link_target(written)
                    item["destination"] = [offsets.at(written.destination_line, written.destination_start),
                                           offsets.at(written.destination_line, written.destination_end)]
                    item["code"] = self._code(written.location, True)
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
        """Every address Citation, bound name Citation, judged link and foreign Citation of the tree, by path, each
        with the line and character just after it and its kind: read once, so each root reads only its own file's."""
        if self._by_path is None:
            table = self.graph.table
            self._by_path = {}
            for citation in table.citations:
                self._by_path.setdefault(citation.path, []).append((citation, citation.line, citation.end, ADDRESS))
            for named in table.names:
                if named.address is not None:
                    self._by_path.setdefault(named.path, []).append((named, *named.last, NAME))
            for link in table.links:
                if self._judged(link):
                    self._by_path.setdefault(link.path, []).append((link, link.end_line, link.end, LINK))
            for foreign in table.foreign:
                self._by_path.setdefault(foreign.path, []).append((foreign, foreign.line, foreign.end, ADDRESS))
            for foreign_name in table.foreign_names:
                end_line, _, end = foreign_name.pieces[-1]
                self._by_path.setdefault(foreign_name.path, []).append((foreign_name, end_line, end, NAME))
        return self._by_path

    def _foreign(self, written: ForeignCitation | ForeignName) -> tuple[str | None, str, str | None, str | None]:
        """A foreign Citation's `to`, `scope`, `verdict` and `code` (ADR-30.2.1); its `outside_policy` is false, as for
        every Citation of no Registry of this repository (UG-14.4). Of a scope the configuration declares: the verdict
        `check` gave it (`scopes.judged`), its Address in its scope when verified, its refusal's code when refused. Of
        any other scope: no verdict, and the code `check` locates at it, `E-CITE-SCOPE`. `check` judges no Citation in
        history (UG-8.1): one there holds no verdict, no `to` and no code, as a local Citation there holds no code."""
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

    def _scopes(self) -> dict[str, dict[str, str | None]]:
        """Each declared foreign scope a listed Citation cites, with the coordinate `check` read it at (ADR-33.2.4):
        its tip and Ledger digest, both `null` for a scope never fetched; a scope only Citations in history cite,
        which `check` does not read, at its store's coordinate (`scopes.opened`)."""
        out = {}
        for scope in self.cited:
            view = (self.views[scope] if scope in self.views
                    else foreign_scopes.opened(self.graph.git, self.graph.index, scope))
            out[scope] = view.to_json() if view is not None else {"tip": None, "ledgers": None}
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
        cited node's Registry's (UG-14.4)."""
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

    def _judged(self, link: Link) -> bool:
        """Whether C5 judges `link` (UGD-7.1): written in a file it reads, relative, and not left unjudged under
        `links.untracked`."""
        return (not self.judged_link(link.path) and linking.resolve(link.path, link.destination) is not None
                and link not in self.untracked)

    def _link_target(self, link: Link) -> str | None:
        """The node a judged link's destination names: the Entry whose document is the file it lands on, or, with
        a fragment, the node of that file whose heading has that anchor; None when no Entry's document is that file,
        or the fragment is no heading's anchor of one."""
        resolved = linking.resolve(link.path, link.destination)
        held = [(registry, entry) for registry, entry in self.graph.by_path.get(resolved.path, [])
                if not registry.is_file]
        if len(held) != 1:
            return None
        spans = self.graph.spans(*held[0])
        if not spans:
            return None
        if not resolved.fragment:
            return spans[0].address
        line = next((line for line, anchor in self._heading_anchors(spans[0].path) if anchor == resolved.fragment),
                    None)
        if line is None:
            return None
        return next((span.address for span in spans if (span.declared_line if span is spans[0] else span.line) == line),
                    None)

    def _heading_anchors(self, path: str) -> list[tuple[int, str]]:
        if path not in self._anchors:
            data = self.graph.tree.shown(path)
            self._anchors[path] = heading_anchors(data) if data is not None else []
        return self._anchors[path]


def _range(line: int, start: int, end_line: int, end: int) -> dict[str, int]:
    """A citation's place in its file as `/v1/citers` answers it in UTF-32 units (`navigation.Lines.range`): a
    column there is the code point column itself, so no line is read; `end_line` only when it ends on a later line."""
    if end_line == line:
        return {"line": line, "start": start, "end": end}
    return {"line": line, "start": start, "end_line": end_line, "end": end}


def answer(graph: briefing.Graph, findings: list[Diagnostic], untracked: list[Link],
           foreign: foreign_scopes.Judged) -> dict[str, Any]:
    """The Knowledge graph of `graph`'s tree, less its stamp (`Knowledge`)."""
    return Knowledge(graph, findings, untracked, foreign).answer()

