"""`tessr brief <argument>`: what the repository declares about one address or declared name,
read only, deterministic.

- **Resolution**: an argument that parses as an address of a declared prefix is that address and must
  resolve in the judged tree (its `E-RESOLVE-*` code otherwise); else it is a name of the global registry, exactly,
  then by slug; else, parsed as an address of a prefix no registry declares, `E-RESOLVE-ADDRESS` naming the
  declaration (ADR-26.2.21); else `E-BRIEF-TERM`, stating facts only and never a near match; a refusal of resolution names its
  nearest addresses, never resolving one (`suggestions`). A declared name no ledger act binds is
  `E-ENTRY-UNREGISTERED`: it has no address to brief.
- **The long brief**: the node (address, title, registry, path, line range, state, full text; a table
  row's text is its own line, and `table_header` carries its own table's header and delimiter rows, both the file's
  bytes), what it cites (one hop out, first occurrence order), what cites it or an
  address inside it (one hop in, the node's own address first, then its descendants in document order; each citer
  marked `outside_policy` when the node's registry's cite-from policy does not admit the place it lies in
  (for a temporary registry declaring none, outside every temporary entry: rooting), and `history` when the
  citer is in history, which no policy judges), and
  the coverage: addresses and citers one hop beyond, a global entry's case variants (listed, never edges), entries
  whose title has the node title's slug, and the files outside the citation scope.
- **A retired or removed node** (ADR-10.2) prints its last text, marked: from the judged tree while it holds the
  node's file or row, with its cites; else from the newest state of the tree's history holding its locator (the
  index, then the first-parent commits; a removed node's, the first parent of the removing commit), with no cites,
  `text_from` naming it; past a shallow boundary no text (`null`). When the ledger names a retired node's
  successor, it carries the chain of successors, `superseded_by`.
- **Titles**: a section's title is its node title (UGD-8.3); a row's, its row title; an entry
  document's, its root title heading on one line, less the `<id> — ` lead `tessr mint` writes.

- **The short brief** (ADR-10.2): the long brief with a document's text outlined, its case variants,
  equal titles and neighbours replaced by their counts, but a row's cites listed with the ranges `tessr resolve` gives,
  and `list`, the commands of the long brief that list what a count stands for, when a count is not zero.

Every list is sorted by a total order over repository paths (UTF-8 bytes), lines and addresses; the coordinate
stamp is the caller's (`check.stamp`)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from .. import quantity
from ..config.config import DesiredState, GlobalRegistry, Registry
from ..documents import address as grammar
from ..documents import destinations
from ..documents.anchors import heading_anchors
from ..documents.markdown import Block, line_bytes, parse, split_lines, split_row
from ..documents.rows import LOCATOR_MARK, TABLE
from ..foundation import leftout
from ..foundation.errors import COMMAND_SUGGESTION, NOWHERE, Diagnostic, TesseraError, adoption, fail, literal, operand
from ..foundation.gitio import Git, Memo, failed, kept_property
from ..foundation.slug import slug, word_character
from ..foundation.words import found as explained_word, shipped_words
from ..registries import ledger
from ..registries.drafts import stated
from ..registries.entries import (DRAFT, REMOVED, RETIRED, EntryState, Judgement, admitted, history_gap, judge,
                                  last_absence, places, removal_admitted, removing_commit)
from ..registries.index import UNREAD_NODES, DerivedIndex
from ..registries.names import NamesJudgement, judge_names, name_key, name_state
from ..registries.trees import Tree, WorktreeTree
from . import check, identity, naming, scopes, suggestions
from .citations import (BINARY_PROBE, Citation, CitationTable, ForeignCitation, ForeignName, Link, NameCitation,
                        citation_table, tree_contents)
from .resolution import global_row, padded_error, resolve, root_title, superseded_by, undeclared_error, unpadded

ADDRESSED = "address"
NAMED = "name"
LINKED = "link"
"""The `kind` of a link edge (`LinkEdge`) where a reader lists it beside the citations (ADR-7.2)."""


@dataclass(frozen=True)
class Span:
    """An addressable node located in the judged tree, with its kind (`root`, `heading`, `item`); a node with a
    declared label or an anchor carries it, and where it is written (its line, and its 0-based column)."""

    address: str
    title: str
    path: str
    line: int
    last_line: int
    start: int
    end: int
    declared_line: int
    kind: str
    label: str | None = None
    label_line: int = 0
    label_column: int = 0

    def holds(self, path: str, line: int) -> bool:
        return path == self.path and self.line <= line <= self.last_line


@dataclass(frozen=True)
class LinkEdge:
    """A link edge (ADR-7.2, RUL-200): a link of the citation table, judged by C5 or not, whose destination lands on the
    document of one Entry of a Directory registry, to that Entry, or with a fragment that is a heading's anchor to the
    node that heading declares (`address`). No Citation: it has no verdict of C4 and no rewrite of a token; the readers
    of citers and cites list it beside the citations, with the kind `link`."""

    link: Link
    address: str

    kind = LINKED

    @property
    def path(self) -> str:
        return self.link.path

    @property
    def line(self) -> int:
        return self.link.line

    @property
    def start(self) -> int:
        return self.link.start


Cited = Citation | NameCitation | LinkEdge
"""What a reader of an address's citers lists (`Graph.citers`): a Citation of an address or a name, or a link edge."""


INDEX = "index"
"""`node.text_from` for a last text read from the index beneath a working tree."""


@dataclass(frozen=True)
class LastText:
    """Where a retired or removed node the judged tree no longer holds last stood (`Graph.last_text`): the commit, or
    `INDEX`, and the bytes of its file there; `shallow` where its history is beyond the clone's boundary."""

    source: str | None
    data: bytes | None
    shallow: bool


def _by_bytes(path: str) -> bytes:
    return path.encode("utf-8", "surrogateescape")


def _under(address: str, node: str) -> bool:
    return address == node or address.startswith(node + ".")


@dataclass(frozen=True)
class Declared:
    """A name or an alias as the tree declares it (`Graph.declared`): its row's primary name, the row's meaning, and
    whether it is that primary name."""

    primary: str
    meaning: str
    is_primary: bool


def row_meaning(row: Any) -> str:
    """A declaring row's meaning: a registry's `description`; a table row's cells other than the names and aliases
    cells, joined by one space."""
    if row.meaning is not None:
        return row.meaning[2]
    held = set(row.cells)
    return " ".join(cell.text for cell in split_row(row.text) if (cell.start, cell.end) not in held and cell.text)


class Graph:
    """The judged tree's entries, their address tables and the citation table, computed once per brief."""

    def __init__(self, git: Git, index: DerivedIndex, state: DesiredState, tree: Tree,
                 heads: dict[str, ledger.LedgerHead | None], fetched: bool = False):
        """`fetched`: the ledgers were fetched just before the graph was read (a lazy fetch, ADR-26.2.8), so an
        address above a counter resolves as a wrong id, never as one to fetch (`resolution.unknown_next`)."""
        self.git, self.index, self.state, self.tree, self.heads = git, index, state, tree, heads
        self.fetched = fetched
        tree.prepare(state.registries.values())
        self.judgements: dict[str, Judgement] = {
            key: judge(git, registry, heads[key], tree, index, state.coordinate)
            for key, registry in state.registries.items()}
        self.prefixes = {registry.prefix: registry for registry in state.registries.values()}
        self._spans: Memo[tuple[str, str], list[Span]] = Memo()
        self._reasons: Memo[str, dict[int, str]] = Memo()
        self._releases: Memo[str, dict[int, int]] = Memo()
        self._removals: Memo[tuple[str, int], str | None] = Memo()
        self._deletions: Memo[tuple[str, int], str | None] = Memo()
        self._ignore_lists: Memo[str, check.IgnoreLists] = Memo()
        self.last_titles: Memo[str, str | None] = Memo()
        """The title each Entry the tree no longer holds has in its last text, by its Address, once `node_of` read it."""
        self._routed: Memo[tuple[Citation, ...], list[Diagnostic]] = Memo()
        self._classifications: Memo[tuple[str, str], list[dict[str, Any]]] = Memo()
        self._anchors: Memo[str, list[tuple[int, str]]] = Memo()
        self._foreign_cards: Memo[tuple[str, str], scopes.Card | None] = Memo()
        self.by_path: dict[str, list[tuple[Registry, EntryState]]] = {}
        for key, registry in state.registries.items():
            for number in sorted(self.judgements[key].entries):
                entry = self.judgements[key].entries[number]
                if entry.declares and not self.taken(registry, entry):
                    self.by_path.setdefault(entry.path, []).append((registry, entry))

    def taken(self, registry: Registry, entry: EntryState) -> bool:
        """Whether `entry` is retired and another entry of the judged tree binds the file or row it records, a term
        retired, its row deleted and minted again under the same key: a cheap test, no history read, that keeps the
        other entry's citers its own (ADR-10.2)."""
        if entry.state != RETIRED or entry.member is None:
            return False
        return any(other is not entry and other.resolves and other.member == entry.member
                   for other in self.judgements[registry.key].entries.values())

    def deleted(self, registry: Registry, entry: EntryState) -> str | None:
        """For a retired entry whose recorded file or row the judged tree holds, the newest first-parent commit of the
        tree's history that deleted that locator (`entries.last_absence`), read once per graph: once deleted, the
        locator is no longer the entry's, whatever the tree holds there now (ADR-10.2); None for any other entry, and
        while no commit deleted it."""
        if entry.state != RETIRED or entry.member is None or self.tree.commit is None:
            return None
        slot = (registry.key, entry.row.number)
        if slot in self._deletions:
            return self._deletions[slot]
        return self._deletions.keep(slot, last_absence(self.git, registry, entry.row, self.tree.commit, self.index))

    @kept_property
    def names(self) -> NamesJudgement | None:
        """The global registry judged in the tree against its ledger head, None when the project declares none."""
        if self.state.names is None:
            return None
        return judge_names(self.git, self.state, self.heads[self.state.names.key], self.tree, self.index)

    @kept_property
    def declared(self) -> dict[str, Declared]:
        """Each name and alias the tree declares, its first declaration kept (`Declared`), read once per graph for the
        completions that describe it, the shell's (ADR-31.2.5) and the editor's (ADR-25.2.13); empty when the project
        declares no global registry."""
        found: dict[str, Declared] = {}
        for row in self.names.rows if self.names is not None else []:
            meaning = row_meaning(row)
            for declared in row.names:
                found.setdefault(declared.name, Declared(row.names[0].name, meaning, declared.primary))
        return found

    @kept_property
    def table(self) -> CitationTable:
        """The judged tree's citation table, built on first use: a refusal's suggestions never need it; its foreign names
        read (ADR-33.2.11), then its name rows matched with the tree's name set when the project declares a global
        registry."""
        table = scopes.with_foreign_names(self.git, self.index, self.state,
                                          citation_table(self.git, self.tree, self.state, self.index, self.judgements))
        if self.names is None:
            return table
        return naming.with_names(self.git, self.index, table, self.state.prefixes(),
                                 naming.name_set(self.state, self.names))

    @kept_property
    def foreign_refusals(self) -> dict[ForeignCitation | ForeignName, str]:
        """Each foreign Citation and name of the tree that `check --tree worktree`, fetching nothing, refuses at its
        store's coordinate, with its finding's code: `check`'s own verdicts (`scopes.judged`, ADR-25.2.6.1), read once
        per graph from the stores, whose refs and configuration the graph's key holds, and from no record beside
        them. One whose scope was never fetched is unverified, and absent."""
        found = scopes.judged(self.git, self.index, self.state, self.table.foreign, False, check.fetch_dependent,
                              self.table.foreign_names)
        return {item.citation: item.finding.code for verdicts in found.verdicts.values() for item in verdicts
                if item.verdict == scopes.REFUSED}

    def foreign_verdicts(self, citations: list[ForeignCitation | ForeignName]) -> dict[Any, str | None]:
        """The verdict `check` gives each of `citations`, foreign Citations and names of the tree (ADR-33.2.4), as the
        Knowledge graph holds it (ADR-30.2.1): judged as `foreign_refusals` judges them, fetching nothing; `null` for
        one of a scope the configuration does not declare and for one in history, which `check` does not judge."""
        judged = [citation for citation in citations if not self.state.in_history(citation.path)]
        found = scopes.judged(self.git, self.index, self.state,
                              [citation for citation in judged if isinstance(citation, ForeignCitation)], False,
                              check.fetch_dependent, [citation for citation in judged if isinstance(citation, ForeignName)])
        verdicts = {item.citation: item.verdict for items in found.verdicts.values() for item in items}
        return {citation: verdicts.get(citation) for citation in citations}

    @kept_property
    def citers(self) -> dict[str, list[Cited]]:
        """Each cited address and its citations, by address then by name (`CitationTable.citers`), then its link edges
        in table order (`link_edges`): the one map every reader of an address's citers reads. A global entry's number
        written in prose cites nothing (`numbers_a_name`, ADR-23.2.10): it is a finding, never a citer."""
        out: dict[str, list[Cited]] = {
            address: kept for address, citations in self.table.citers().items()
            if (kept := [citation for citation in citations if not self.numbers_a_name(citation)])}
        for edge in self.link_edges:
            out.setdefault(edge.address, []).append(edge)
        return out

    @kept_property
    def link_edges(self) -> list[LinkEdge]:
        """The link edges of the tree, in table order (ADR-7.2): each link of the citation table, whatever C5 judges of
        its file, that lands on a node of another Entry (`link_target`). A link whose own text holds a Citation of
        the Entry it lands on, or of a node of it, is that Citation alone; a link inside the Entry it lands on is
        its table of contents, and no edge."""
        written: dict[tuple[str, int], list[Citation]] = {}
        for citation in self.table.citations:
            written.setdefault((citation.path, citation.line), []).append(citation)
        out = []
        for link in self.table.links:
            target = self.link_target(link)
            if target is None or target[2] == link.path:
                continue
            entry_id, address = target[:2]
            if any(_under(citation.address, entry_id) and (link.line, link.start) <= (citation.line, citation.start)
                   and (citation.line, citation.end) <= (link.end_line, link.end)
                   for line in range(link.line, link.end_line + 1) for citation in written.get((link.path, line), [])):
                continue
            out.append(LinkEdge(link, address))
        return out

    def link_target(self, link: Link) -> tuple[str, str, str] | None:
        """The Entry whose document is the file `link`'s destination lands on, the node it names and that file's
        path: the Entry itself, or with a fragment the node of that file whose heading has that anchor; None for an
        external destination, a file that is no single Entry's document (a File registry's, ADR-7.2), and a fragment
        that is no heading's anchor of it. Only a fragment reads the file."""
        resolved = destinations.resolve(link.path, link.destination)
        if resolved is None:
            return None
        held = [(registry, entry) for registry, entry in self.by_path.get(resolved.path, []) if not registry.is_file]
        if len(held) != 1:
            return None
        entry_id = held[0][1].entry_id
        if not resolved.fragment:
            return entry_id, entry_id, resolved.path
        spans = self.spans(*held[0])
        line = next((line for line, anchor in self._heading_anchors(resolved.path) if anchor == resolved.fragment),
                    None)
        address = next((span.address for span in spans
                        if (span.declared_line if span is spans[0] else span.line) == line), None)
        return (entry_id, address, resolved.path) if address is not None else None

    def _heading_anchors(self, path: str) -> list[tuple[int, str]]:
        """The anchor of each heading of the file at `path`, with its line, read once per graph and kept in the
        derived index by the file's content (`heading-anchors`), as C5 keeps a target's anchors; nothing kept once the
        request's reader has failed (ADR-29.2.2)."""
        if path in self._anchors:
            return self._anchors[path]
        oid = self.table.blobs.get(path)
        key = {"object": oid}
        cached = self.index.get("heading-anchors", key) if oid is not None else None
        if cached is not None:
            return self._anchors.keep(path, [(line, anchor) for line, anchor in cached])
        data = self.tree.shown(path)
        found = None
        with leftout.of(self.tree), leftout.reading(path, data):
            found = heading_anchors(data) if data is not None else []
        if found is None:
            return []
        if failed():
            return found
        if oid is not None and data is not None:
            self.index.put("heading-anchors", key, [[line, anchor] for line, anchor in found])
        return self._anchors.keep(path, found)

    def numbers_a_name(self, citation: Citation | NameCitation) -> bool:
        """Whether `citation` writes a global entry's number, in the Global registry's prefix or a former one, which
        `check` refuses `E-CITE-NAME-NUMBER` and which cites nothing (ADR-23.2.10)."""
        if isinstance(citation, NameCitation) or self.state.names is None:
            return False
        parsed = grammar.parse(citation.address)
        return parsed is not None and parsed.prefix in self.state.names.prefixes

    def resolve(self, text: str) -> dict[str, Any]:
        return resolve(self.state, self.tree, text, self.index, judge=lambda registry: self.judgements[registry.key],
                       reasons=self.retirement_reasons, releases=self.release_epochs, removal=self.removing_commit,
                       successors=self.successors, named=lambda: self.names, fetched=self.fetched, verb="brief")

    def withdrawn(self, citation: Citation | NameCitation) -> bool:
        """Whether `citation` writes a retired name the judged tree no longer declares (ADR-23.2.4): it has no
        location, as a retired entry whose row is gone has none, and a staged tree or a commit refuses it."""
        if not isinstance(citation, NameCitation) or self.names is None:
            return False
        bound = self.names.head.binding(citation.name) if self.names.head is not None else None
        return bound is not None and bound.state == RETIRED and citation.name not in self.names.declared()

    def is_global(self, address: str) -> bool:
        parsed = grammar.parse(address)
        return parsed is not None and self.state.names is not None and parsed.prefix == self.state.names.prefix

    def retirement_reasons(self, registry: Any) -> dict[int, str]:
        """The reasons the registry's ledger records for its retirements, read from its history once per graph: a
        graph the LSP door keeps answers its later requests with no git process beyond its key's (AC-225)."""
        if registry.key in self._reasons:
            return self._reasons[registry.key]
        return self._reasons.keep(registry.key, ledger.reasons_of(self.git, self.heads[registry.key]))

    def release_epochs(self, registry: Registry) -> dict[int, int]:
        """The epoch that released each released number of the registry's ledger, read once per graph."""
        if registry.key in self._releases:
            return self._releases[registry.key]
        return self._releases.keep(registry.key, ledger.release_epochs(self.git, self.heads[registry.key].commit))

    def removing_commit(self, registry: Registry, entry: EntryState) -> str | None:
        """The commit that removed a temporary registry's entry, or a number a durable registry's history removed
        before its ledger existed (`entries.removing_commit`, ADR-5.2), read once per graph."""
        slot = (registry.key, entry.row.number)
        if slot in self._removals:
            return self._removals[slot]
        return self._removals.keep(slot, removing_commit(self.git, registry, entry.row, self.tree.commit,
                                                         self.state.coordinate, self.index))

    def answer(self, address: str) -> dict[str, Any]:
        """`resolve`'s answer for `address`, but for an address of a removed entry, the entry or a section of it, which
        `resolve` refuses (`E-RESOLVE-REMOVED`) and a brief prints as it prints a retired entry's, its last text marked
        (ADR-10.2): its id, registry and state, with no path."""
        try:
            return self.resolve(address)
        except TesseraError:
            found = self.entry_of(address)
            if found is None or found[1].state != REMOVED:
                raise
            return {"address": address, "id": found[1].entry_id, "registry": found[0].key, "tree": self.tree.label,
                    "state": REMOVED, "path": None}

    def last_text(self, registry: Registry, entry: EntryState) -> "LastText":
        """Where a retired or removed entry the judged tree no longer holds last stood (ADR-10.2): for a removed entry,
        the first parent of its removing commit; for a retired entry whose locator a commit deleted (`deleted`), the
        first parent of the newest such commit, never the bytes that took its place; else the index beneath a working tree, then the judged tree's commit (a removal or deletion not yet
        committed), then the first parent of the first-parent commit after which its locator is absent; `shallow`
        where that history is beyond the clone's, and neither when no state of the history held it."""
        path = registry.path if registry.is_file else registry.repo_path(entry.row.locator)
        key = entry.row.locator[len(LOCATOR_MARK):] if registry.is_file else None

        def held(commit: str, spec: str) -> bytes | None:
            data = self.git.read_paths([spec])[spec]
            with leftout.older(commit):
                if data is None or (key is not None and self.index.rows(data, registry).find(key) is None):
                    return None
            return data

        removal = self.removing_commit(registry, entry) if entry.state == REMOVED else self.deleted(registry, entry)
        if removal is None and not self.taken(registry, entry):
            staged = self.tree.index_entries().get(path) if isinstance(self.tree, WorktreeTree) else None
            if staged is not None and (data := held(INDEX, staged[1])) is not None:
                return LastText(INDEX, data, False)
            tip = self.tree.commit
            if tip is not None and self.tree.kind != "commit" and (data := held(tip, f"{tip}:{path}")) is not None:
                return LastText(tip, data, False)
            removal = removing_commit(self.git, registry, entry.row, tip, None, self.index) if tip is not None else None
        parent = self.git.resolve(f"{removal}^") if removal is not None else None
        data = held(parent, f"{parent}:{path}") if parent is not None else None
        if data is not None:
            return LastText(parent, data, False)
        return LastText(None, None, history_gap(self.git) is not None)

    @kept_property
    def history_refusal(self) -> Diagnostic | None:
        """The identity of cited sections refused as a whole (`identity.history_refusal`), read once per graph."""
        return identity.history_refusal(self.git)

    def ignore_lists(self, tree_label: str) -> check.IgnoreLists:
        """The ignore lists `check` reads over this graph's tree judged as `tree_label` (`check.ignore_lists`), read
        once per graph: the default branch's list, the tree's, and the list-only test."""
        if tree_label in self._ignore_lists:
            return self._ignore_lists[tree_label]
        return self._ignore_lists.keep(tree_label, check.ignore_lists(self.git, self.state, self.tree, tree_label))

    def routed_verdicts(self, routed: tuple[Citation, ...]) -> list[Diagnostic]:
        """The refusals the identity of cited sections gives these `ROUTED` citations of the graph's table
        (`check.routed_verdicts`), read from history once per graph and citations. Another tree the identity judges
        is judged once per read, keyed by its object, which lives only as long as the read."""
        if routed in self._routed:
            return self._routed[routed]
        memo: dict[tuple[str, int], Judgement] = {}

        def judge_tree(registry: Registry, judged: Tree) -> Judgement:
            if judged is self.tree:
                return self.judgements[registry.key]
            slot = (registry.key, id(judged))
            if slot not in memo:
                memo[slot] = judge(self.git, registry, self.heads[registry.key], judged, self.index,
                                   self.state.coordinate)
            return memo[slot]

        return self._routed.keep(routed, check.routed_verdicts(self.git, self.index, self.state, self.heads, self.tree,
                                                               self.table, self.judgements, judge_tree,
                                                               list(routed))[0])

    def classification(self, path: str, units: str,
                       classify: Callable[[], list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """A file's classification in a column unit (`navigation.classification`, computed by `classify`), computed
        once per graph, path and unit (AC-231), so the semantic tokens and the Markdown
        preview's spans of one graph classify a file once. A member of the graph like its other lazy members
        (ADR-25.2.10): assigned only once complete, and a function of the graph's key, the path and the unit, since the
        graph is reached only through the slot under its key or through its own build, with the reach that build
        returned; it goes with the graph. Two concurrent requests may both compute it, and assign equal values."""
        slot = (path, units)
        if slot in self._classifications:
            return self._classifications[slot]
        return self._classifications.keep(slot, classify())

    def foreign_card(self, scope: str, address: str, read: Callable[[], scopes.Card | None]) -> scopes.Card | None:
        """The hover card of a foreign Address in its scope's store (`scopes.Card`, read by `read`), read once per graph,
        scope and Address: a member of the graph like its other lazy members (ADR-25.2.10), a function of its key, which
        holds every store's refs and configuration, and the configuration naming the scope's local clone."""
        slot = (scope, address)
        if slot in self._foreign_cards:
            return self._foreign_cards[slot]
        return self._foreign_cards.keep(slot, read())

    def successors(self, registry: Registry | GlobalRegistry) -> dict[int, str]:
        return ledger.successors(self.heads[registry.key], self.state.as_declared)

    def superseded_by(self, address: str) -> list[dict[str, Any]]:
        """The chain of successors of the retired entry holding `address`, a global entry's included; empty when the
        ledger names none or the entry is not retired."""
        if self.is_global(address):
            registry, number = self.state.names, grammar.parse(address).number
            if self.names.entries.get(number) != RETIRED:
                return []
        else:
            found = self.entry_of(address)
            if found is None or found[1].state != RETIRED:
                return []
            registry, number = found[0], found[1].row.number
        return superseded_by(self.state, self.tree, self.index, lambda other: self.judgements[other.key],
                             self.successors, registry, number, lambda: self.names)

    def spans(self, registry: Registry, entry: EntryState) -> list[Span]:
        """The entry's root then every node, in document order; empty when its document is not in the tree."""
        slot = (registry.key, entry.entry_id)
        if slot in self._spans:
            return self._spans[slot]
        data = self.document(registry, entry.path) if entry.path is not None else None
        out: list[Span] = []
        with leftout.of(self.tree):
            row = self.index.rows(data, registry).find(entry.key) if entry.key is not None and data is not None else None
            table = UNREAD_NODES if data is None or entry.key is not None and row is None else \
                self.index.entry_addresses(registry, entry.path, data, entry.entry_id, entry.key)
        if table is not UNREAD_NODES:
            root = table["root"]
            title = row.title if row is not None else root_title(entry.entry_id, root[6], registry.former)
            out.append(Span(root[0], title, entry.path, root[2], root[3], root[4], root[5], root[7] or root[2], root[1]))
            out.extend(Span(node[0], node[6], entry.path, node[2], node[3], node[4], node[5], node[2], node[1],
                            node[7], node[8], node[9]) for node in table["nodes"])
        return self._spans.keep(slot, out)

    def document(self, registry: Registry, path: str | None) -> bytes | None:
        """The bytes the brief shows for an entry's document (its file, or a file registry's file): the judged tree's,
        and in the working tree the disk's and the editor buffers' own, since a brief only shows text (ADR-6.2). Read
        once per graph, its tree reading each path once (`Tree.shown`), so every node, span and rename plan of one
        answer, and every address it resolves, reads the same bytes, whatever the disk does meanwhile."""
        if registry.is_file:
            if self.tree.kind != "worktree":
                return self.judgements[registry.key].data
            path = registry.path
        if not path:
            return None
        return self.tree.shown(path)

    @kept_property
    def drafts(self) -> dict[str, EntryState]:
        """Each draft the judged tree states (`drafts.stated`), by its Provisional id, as an entry in state `draft`
        that no ledger row records."""
        return {draft.entry_id: EntryState(None, draft.entry_id, DRAFT, draft.path,
                                           draft.row.key if draft.row is not None else None)
                for draft in stated(self.state, self.tree, self.index.rows)}

    def entry_of(self, address: str) -> tuple[Registry, EntryState] | None:
        parsed = grammar.parse(address)
        head = address.split(".", 1)[0]
        if parsed is None and grammar.provisional_prefix(head) in self.prefixes:
            entry = self.drafts.get(head)
            return (self.prefixes[grammar.provisional_prefix(head)], entry) if entry is not None else None
        if parsed is None or parsed.prefix not in self.prefixes:
            return None
        registry = self.prefixes[parsed.prefix]
        entry = self.judgements[registry.key].entries.get(parsed.number)
        return (registry, entry) if entry is not None else None

    def registry_prefixes(self) -> list[str]:
        """Every declared Registry's prefix, the Global registry's aside (`suggestions.addressed`)."""
        return list(self.prefixes)

    def suggestable(self, entry_id: str) -> suggestions.Suggestable | None:
        """The Entry `entry_id` as "did you mean" may name it, when it resolves or is retired; None otherwise."""
        found = self.entry_of(entry_id)
        if found is None or not (found[1].resolves or found[1].state == RETIRED):
            return None
        spans = self.spans(*found)
        return suggestions.Suggestable(found[1].state == RETIRED, spans[0].title if spans else None, spans)

    def span_of(self, address: str) -> Span | None:
        found = self.entry_of(address)
        if found is None:
            return None
        return next((span for span in self.spans(*found) if span.address == address), None)

    def citer(self, citation: Cited | Link) -> Span | None:
        """The smallest addressable node holding the citation, or the link, when the citing file is an entry's (a
        Citer)."""
        holding = [span for registry, entry in self.by_path.get(citation.path, [])
                   for span in self.spans(registry, entry) if span.holds(citation.path, citation.line)]
        if not holding:
            return None
        return min(holding, key=lambda span: (span.last_line - span.line, -span.line, -len(span.address)))

    def citations_in(self, span: Span) -> list[Citation]:
        return [citation for citation in self.table.citations if span.holds(citation.path, citation.line)]

    def names_in(self, path: str, first: int, last: int) -> list[NameCitation]:
        """The name citations of entries on lines `first` to `last` of `path`, in table order."""
        return [named for named in self.table.names
                if named.address is not None and named.path == path and first <= named.line <= last]

    def citations_of(self, node: str) -> list[Cited]:
        return [citation for address, found in self.citers.items() if _under(address, node) for citation in found]

    # -- what a brief asks of the judgement (`compose`, ADR-30.2.6) ----------------------------------------------

    def resolution(self, argument: str) -> dict[str, Any]:
        return _resolution(self, argument)

    def suggested(self, argument: str, refusal: TesseraError) -> TesseraError:
        return suggestions.suggested(self, argument, refusal)

    def node_of(self, address: str) -> tuple[dict[str, Any], Registry | None, tuple[str, int, int] | None]:
        return node_of(self, address)

    def cites_on(self, lines: tuple[str, int, int] | None, ranged: bool = False) -> list[dict[str, Any]]:
        return cites_on(self, lines, ranged)

    def row_node(self, key: str) -> bool:
        return row_node(self.state, key)

    def extent(self, span: Span) -> tuple[int, int]:
        """The bytes a node of an Entry covers, comparable with the others of that Entry."""
        return span.start, span.end

    def spans_holding(self, address: str) -> list[Span]:
        """The spans of the Entry holding `address`, its root first; none for an Address of no Entry."""
        found = self.entry_of(address)
        return self.spans(*found) if found is not None else []

    def order_under(self, address: str, registry: Registry | None) -> dict[str, int]:
        """The place of each node of the Entry holding `address`, in document order; a global entry's own alone."""
        if registry is None:
            return {address: 0}
        return {other.address: position for position, other in enumerate(self.spans_holding(address))}

    def historic(self, citation: Cited) -> bool:
        return self.state.in_history(citation.path)

    def outside(self, registry: Registry | None, citation: Cited, historic: bool) -> bool:
        return outside_policy(self, registry, citation, self._place_of, historic)

    @kept_property
    def _place_of(self) -> Callable[[str, int], str | None]:
        return places(self.judgements)

    @kept_property
    def owner(self) -> Callable[[str], str | None]:
        return registry_of(self.state)

    def case_variants(self, address: str, own: tuple[str, int, int] | None, neighbours: list[Span],
                      citing: set[tuple[str, int]]) -> tuple[list[dict[str, Any]], int]:
        """A global entry's case variants and the count of excluded files holding one (`mentions`), read from every
        text file of the tree."""
        held = held_names(naming.name_set(self.state, self.names).addresses, address)
        return mentions(mention_lines(self), lambda text: case_variants_of(text, held), own, neighbours, citing)

    def equal_titles(self, address: str, title: str | None) -> list[dict[str, Any]]:
        """The resolving entries, `address` aside, whose title has `title`'s slug, by Registry key then number."""
        equal: list[dict[str, Any]] = []
        if not title:
            return equal
        wanted = slug(title, self.state.slugs)
        for key in sorted(self.state.registries):
            other_registry = self.state.registries[key]
            for number in sorted(self.judgements[key].entries):
                other = self.judgements[key].entries[number]
                if other.entry_id == address or not other.resolves:
                    continue
                spans = self.spans(other_registry, other)
                if spans and spans[0].title and slug(spans[0].title, self.state.slugs) == wanted:
                    equal.append({"address": other.entry_id, "title": spans[0].title, "path": other.path})
        return equal

    def excluded_files(self) -> int:
        return len(self.table.excluded)

    def token_range(self, citation: Cited, units: str) -> dict[str, Any]:
        """A citer's token range in the tree's own lines (`navigation.Lines.token`)."""
        from .navigation import Lines
        return Lines(self.tree).token(citation, units)

    def declaration_of(self, address: str) -> dict[str, Any] | None:
        from .navigation import declaration_of
        return declaration_of(self, address)


def lead_paragraph(graph: Graph, registry: Registry, entry: EntryState, span: Span) -> str | None:
    """The node's lead paragraph (the hover card's): the first paragraph of its direct body,
    before its first child node, as its source lines; for a list item, the item's first paragraph. None for a
    table row (its fields summarise it) and for a node whose direct body holds no paragraph."""
    if registry.is_file and registry.rows.on == TABLE:
        return None
    data = graph.document(registry, span.path)
    if data is None:
        return None
    children = [other.line for other in graph.spans(registry, entry)
                if other.address.startswith(span.address + ".") and other.line > span.line]
    stop = min(children, default=span.last_line + 1) - span.line + 1
    for block in parse(data[span.start:span.end]).root.children:
        if block.start_line >= stop and not (block.start_line == 1 and block.kind == "list"):
            return None
        if block.kind == "heading" and block.start_line == 1:
            continue
        if block.kind == "list" and block.start_line == 1:
            first = _first_paragraph(block.children[0]) if block.children else None
            return first
        if block.kind == "paragraph" and block.lines:
            return block.text()
    return None


def _first_paragraph(item: Block) -> str | None:
    first = item.children[0] if item.children else None
    return first.text() if first is not None and first.kind == "paragraph" and first.lines else None


def _term_error(argument: str, graph: Graph) -> TesseraError:
    """`E-BRIEF-TERM`, stating the facts only: what the argument was compared against, the global registry's
    names (its key, declaring files and the count of names bound in the tree), or that the project declares no global
    registry. Its `next` lists the declared names, `tessr status <key>`, and never names a mint (ADR-26.2.24.7);
    `suggestions.suggested` makes it the brief the reader meant when the refusal has suggestions. Each fetched foreign scope
    declaring the argument is a `did you mean: tessr brief <scope>::<name>` (ADR-33.2.11)."""
    state = graph.state
    explained = explains(argument)
    scoped = tuple({"address": f"tessr brief {operand(f'{scope}::{argument}')}", "title": None,
                    "why": COMMAND_SUGGESTION}
                   for scope in scopes.declaring_scopes(graph.git, graph.index, state, argument))
    if state.names is None:
        return TesseraError(Diagnostic(
            "E-BRIEF-TERM", argument, "the argument is not an address of a declared prefix, and the project declares "
            "no global registry", "an address, or a name of a global registry", literal(argument),
            explained or "brief an address, or declare a [global] table in .tessera/registries.toml",
            suggestions=scoped, path=NOWHERE))
    names = state.names
    bound = len(naming.name_set(state, graph.names).addresses)
    ended = _ended_binding(graph, argument)
    message = (f"no name of the global registry {names.key} ({', '.join(names.files)}, "
               f"{quantity(bound, 'name', 'names')} bound) is the argument or has its slug "
               f'"{slug(argument, state.slugs)}", and the argument is not an address of a declared prefix')
    if ended is None:
        return TesseraError(Diagnostic(
            "E-BRIEF-TERM", argument, message, f"a name of the global registry {names.key}, or an address",
            literal(argument), explained or f"list the declared names: tessr status {operand(names.key)}",
            suggestions=scoped,
            path=NOWHERE))
    successor = f"tessr brief {operand(ended.successor)}" if ended.successor else None
    entry_id = names.entry_id(ended.number)
    return TesseraError(Diagnostic(
        "E-BRIEF-TERM", argument,
        f'{message}; the ledger binds "{ended.name}" to {entry_id}, {ended.state}: a '
        f"{ended.state} name is never granted again", f"a name of the global registry {names.key}, or an address",
        literal(argument), explained or successor or f"read the Entry it named: tessr brief {entry_id}",
        suggestions=scoped, path=NOWHERE))


ENDED_STATES = (ledger.RETIRED, ledger.RELEASED)
"""The states a name's binding ends in (ADR-23.2.4): a brief of such a name with no successor points to the Entry it
named, which `tessr brief` reads in every state, since a mint of the name would be refused `E-NAME-TAKEN`."""


def _ended_binding(graph: Graph, argument: str) -> ledger.NameBinding | None:
    """The binding of the global registry's Ledger, as last fetched, whose name is `argument` under case folding and
    whose state has ended it (retired or released): such a name is never granted again (ADR-23.2.2), so the brief's
    `next:` names no mint of it. None when no ended binding holds it."""
    head = graph.heads.get(graph.state.names.key)
    if head is None:
        return None
    key = name_key(argument, graph.state.slugs)
    return next((binding for binding in head.names if binding.state in ENDED_STATES
                 and name_key(binding.name, graph.state.slugs) == key), None)


def explains(argument: str) -> str | None:
    """The command that hands a brief's argument over to `tessr explain` (ADR-32.2.7): for an error code, `E-` and the
    rest, or a word `tessr explain` defines, `tessr explain <argument>`; None for any other argument. A brief refuses
    such a word only when the repository's Global registry does not declare it, so the explanation is the build's."""
    if argument[:2].upper() == "E-" or explained_word(argument, shipped_words()) is not None:
        return f"tessr explain {operand(argument)}"
    return None


def _resolution(graph: Graph, argument: str) -> dict[str, Any]:
    parsed = grammar.parse(argument)
    provisional = grammar.provisional_prefix(argument.split(".", 1)[0])
    if (parsed is not None and (parsed.prefix in graph.prefixes or graph.is_global(argument))) \
            or provisional in graph.prefixes:
        found = graph.answer(argument)
        return {"argument": argument, "by": ADDRESSED, "address": found["address"], "row": found.get("row")}
    padded = unpadded(graph.state, argument) if parsed is None else None
    if padded is not None:
        raise padded_error(argument, padded)
    named = _named(graph, argument)
    if named is None and parsed is not None:
        raise undeclared_error(graph.state, graph.git, argument, parsed.prefix)
    if named is None:
        raise _term_error(argument, graph)
    return named


def _named(graph: Graph, argument: str) -> dict[str, Any] | None:
    """The global entry a name argument names: a name of the tree's name set, exactly, then by slug; None
    when no name does. A name the tree declares and no ledger row binds has no address: `E-ENTRY-UNREGISTERED`,
    its `next:` the fetch first where the clone may hold an older Ledger (ADR-23.2.6). A
    name the tree does not read active carries its own state, `name_state`, as `names.name_state` answers it, its name
    left out (ADR-34.2.8)."""
    if graph.names is None:
        return None
    state = graph.state
    names = naming.name_set(state, graph.names)
    wanted = slug(argument, state.slugs)
    if argument in names.addresses:
        name = argument
    else:
        name = next((held for held in names.names if held in names.addresses and wanted
                     and slug(held, state.slugs) == wanted), None)
    if name is None:
        declared = graph.names.declared()
        unbound = argument if argument in declared else next(
            (held for held in names.names if held in declared and wanted and slug(held, state.slugs) == wanted), None)
        if unbound is None:
            return None
        written = declared[unbound]
        adopts = adoption(f"{written.path}#{unbound}")
        older = not state.local_mode and graph.names.head is not None and not graph.names.counted
        raise fail("E-ENTRY-UNREGISTERED", written.location,
                   f'the name {literal(unbound)} is declared and no ledger act binds it, so it has no address',
                   "a declared name bound by tessr mint or tessr adopt", f'the unregistered name {literal(unbound)}',
                   f"{check.OLDER_LEDGER}if it is still refused: {adopts}" if older else adopts)
    found = graph.resolve(names.addresses[name])
    named = {"argument": argument, "by": NAMED, "address": found["address"], "row": found.get("row"), "name": name}
    bound = graph.names.bindings().get(name)
    if bound is not None and bound.state != ledger.ACTIVE:
        named["name_state"] = {key: value for key, value in name_state(graph.names, bound).items() if key != "name"}
    return named


def declares_name(judgement: NamesJudgement, argument: str, slugs: str) -> bool:
    """Whether the tree declares the name `argument` names, exactly or by slug, as `_named` reads it, whatever its
    Ledger binds."""
    declared, wanted = judgement.declared(), slug(argument, slugs)
    return argument in declared or bool(wanted) and any(slug(held, slugs) == wanted for held in declared)


def describe(graph: Graph, address: str, place: str | None, ranged: bool = False) -> dict[str, Any]:
    """A cited address: the Address of its node's Entry (`entry`, ADR-12.2), title, registry, path and first line of its
    node, and state; a dangling one, its code, and `entry` null. A
    removed entry cited from `place`, the place the citing node lies in (`entries.places`), resolves where its
    registry's cite-from policy admits that place, as `check` judges it, with no title, path or line. With
    `ranged`, a node `tessr resolve` gives a range also carries it, `lines` and `bytes` (`row_cites`, ADR-10.2)."""
    try:
        found = graph.resolve(address)
    except TesseraError as exc:
        held = graph.entry_of(address)
        if held is not None and held[1].state == REMOVED and removal_admitted(held[0], place,
                                                                              graph.state.registries):
            return {"address": address, "entry": grammar.entry_of(address), "code": None, "title": None,
                    "registry": held[0].key, "path": None, "line": None, "state": REMOVED}
        return {"address": address, "entry": None, "code": exc.diagnostics[0].code, "title": None, "registry": None,
                "path": None, "line": None, "state": None}
    ranges = {"lines": found["lines"], "bytes": found["bytes"]} if ranged and "lines" in found else {}
    if graph.is_global(found["address"]):
        row = global_row(graph.tree, graph.names, grammar.parse(found["address"]).number)
        shown = row is not None and found["state"] != RETIRED
        return {"address": found["address"], "entry": grammar.entry_of(found["address"]), "code": None,
                "title": row["name"] if shown else None, "registry": found["registry"], "path": found.get("path"),
                "line": row["line"] if shown else None, "state": found["state"], **ranges}
    span = graph.span_of(found["address"])
    return {"address": found["address"], "entry": grammar.entry_of(found["address"]), "code": None,
            "title": span.title if span is not None else None,
            "registry": found["registry"], "path": found.get("path"),
            "line": span.line if span is not None and found["state"] != RETIRED else None, "state": found["state"],
            **ranges}


def cites_on(graph: Graph, lines: tuple[str, int, int] | None, ranged: bool = False) -> list[dict[str, Any]]:
    """What the node on `lines` (its path, first and last line) cites, one hop out, by address, by name and by link
    edge (ADR-7.2), in first-occurrence order, each foreign Citation with its scope and its verdict (`scopes.cited`,
    ADR-33.2.9, `Graph.foreign_verdicts`); nothing for no node. An item carries no `kind` (ADR-23.2.1). With `ranged`, each item `tessr resolve`
    gives a range carries it (`describe`)."""
    if lines is None:
        return []
    path, first, last = lines
    found: list[Cited] = [citation for citation in graph.table.citations
                          if citation.path == path and first <= citation.line <= last
                          and not graph.numbers_a_name(citation)]
    found += graph.names_in(path, first, last)
    found += [edge for edge in graph.link_edges if edge.path == path and first <= edge.line <= last]
    place = places(graph.judgements)(path, first)
    held = [citation for citation in [*graph.table.foreign, *graph.table.foreign_names]
            if citation.path == path and first <= citation.line <= last]
    foreign = scopes.cited(graph, held, graph.foreign_verdicts(held) if held else {}, ranged)
    listed: dict[str, dict[str, Any] | None] = {}
    for _, _, address, item in sorted([*((citation.line, citation.start, citation.address, None) for citation in found),
                                       *((line, start, item["address"], item) for line, start, item in foreign)],
                                      key=lambda held: (held[0], held[1])):
        listed.setdefault(address, item)
    return [item if item is not None else describe(graph, address, place, ranged) for address, item in listed.items()]


def _node_lines(graph: Graph, address: str) -> tuple[str, int, int] | None:
    """The lines a resolving node spans (its path, first and last line), a retired one's while the tree holds its
    file or row and no commit deleted it (ADR-10.2); None for a node the tree does not show."""
    found = graph.resolve(address)
    if graph.is_global(found["address"]):
        row = global_row(graph.tree, graph.names, grammar.parse(found["address"]).number)
        return (row["path"], row["line"], row["line"]) if row is not None and found["state"] != RETIRED else None
    held = graph.entry_of(found["address"])
    if held is not None and (graph.taken(*held) or graph.deleted(*held) is not None):
        return None
    span = graph.span_of(found["address"])
    return (span.path, span.line, span.last_line) if span is not None else None


def node_cites(graph: Graph, address: str) -> dict[str, Any]:
    """The cites of one address (UGD-21), exactly as its brief lists them; an address that does not resolve
    is refused with its `E-RESOLVE-*` code, and a retired entry cites what its file or row cites while the tree holds
    it, else nothing."""
    found = graph.resolve(address)["address"]
    return {"address": found, "cites": cites_on(graph, _node_lines(graph, found))}


def _table_header(data: bytes, line: int) -> dict[str, Any]:
    """The header and delimiter rows of a table row's own table: their 1-based lines and the file's bytes
    over them, line endings included, decoded as `node.text` is; never rebuilt from the header's cells."""
    start, end = line_bytes(data, line, line + 1)
    return {"lines": [line, line + 1], "text": data[start:end].decode("utf-8", "replace")}


def registry_of(state: DesiredState) -> Callable[[str], str | None]:
    """The key of the Registry an address of `state` belongs to, by its prefix: a Registry's, the Global registry's for
    a name's entry; None for an address of no declared prefix."""
    keys = {registry.prefix: key for key, registry in state.registries.items()}
    if state.names is not None:
        keys[state.names.prefix] = state.names.key

    def owner(address: str) -> str | None:
        parsed = grammar.parse(address)
        return None if parsed is None else keys.get(parsed.prefix)
    return owner


CITES, CITED_BY, OUTSIDE_POLICY = "cites", "cited_by", "outside_policy"
NEIGHBOURS = (CITES, CITED_BY, OUTSIDE_POLICY)
"""The brief's neighbour lists, in block order (ADR-10.2): what the node cites, its citers within its cite-from policy,
and its citers outside it; each a field of the short brief's JSON and a `list` of the MCP door."""
LIST_WORDS = {CITES: "cites", CITED_BY: "cited-by", OUTSIDE_POLICY: "outside-policy"}
"""The word `tessr brief <address> --list` takes for each neighbour list."""
PAGE = 100
"""The items a page of `tessr brief <address> --list` holds: the bound of the MCP door's Truncation record (ADR-10.2,
ADR-12)."""


def neighbours(payload: dict[str, Any], field: str) -> list[dict[str, Any]]:
    """The items of one neighbour list of a long brief, in the long brief's order: its cites; or its citers within
    (`cited_by`) or outside (`outside_policy`) its cite-from policy, flattened group by group, each carrying the
    Address it cites, `cited` (its own `address` is its citer's)."""
    if field == CITES:
        return list(payload[CITES])
    outside = field == OUTSIDE_POLICY
    return [{"cited": group["address"], **item} for group in payload[CITED_BY] for item in group["citers"]
            if item["outside_policy"] == outside]


def _counts(items: list[dict[str, Any]]) -> dict[str, Any]:
    """A neighbour list as counts (ADR-10.2): its total, and one count per Registry key, in key order by bytes, then
    the count of `null`, the items of no Registry; a count of zero is no item."""
    tally: dict[str | None, int] = {}
    for item in items:
        tally[item["registry"]] = tally.get(item["registry"], 0) + 1
    keys = sorted((key for key in tally if key is not None), key=_by_bytes)
    return {"total": len(items), "counts": [{"registry": key, "count": tally[key]}
                                            for key in [*keys, *([None] if None in tally else [])]]}


def row_node(state: DesiredState, key: str) -> bool:
    """Whether a node of the Registry `key` of `state` is a row (ADR-10.2): a Global entry's, or a File registry's
    table row, whose short brief lists what it cites (`row_cites`) where a document's counts it."""
    if state.names is not None and key == state.names.key:
        return True
    registry = state.registries[key]
    return registry.is_file and registry.rows is not None and registry.rows.on == TABLE


ROW_CITE = ("address", "entry", "title", "registry", "state", "path", "lines", "bytes")
"""The fields of an item of a row's short brief's `cites` (ADR-10.2), `lines` and `bytes` only where `tessr resolve`
gives a range; an item that does not resolve keeps its `code` in their place, a foreign one its `scope`."""


def row_cites(items: list[dict[str, Any]], own: str) -> list[dict[str, Any]]:
    """A row's cites as its short brief lists them (ADR-10.2): each item of the long brief's (`cites_on`, `ranged`)
    but the node's own Address, `own`, with the fields `ROW_CITE` names, then its `code` when it does not resolve and
    its `scope` when it is foreign."""
    return [{key: item[key] for key in (*ROW_CITE, "code", "scope") if key in item
             and (key != "code" or item[key] is not None)} for item in items if item["address"] != own]


def counted(payload: dict[str, Any], row: bool = False) -> dict[str, Any]:
    """The short brief of a long brief (AC-199, ADR-10.2): `coverage.case_variants` and
    `coverage.equal_titles` as counts (`case_variants` stays None for a node that is no global entry); `cites`,
    `cited_by` and `outside_policy` as counts per Registry (`_counts`), the citers within and outside the node's
    cite-from policy apart, but a `row`'s `cites` listed (`row_cites`, its long brief built `ranged`); and `list`, the
    commands that list what a count stands for, in block order: each neighbour list counted above zero, then the long
    brief of the node, once, when the node is outlined (`outline`) or a coverage count is not zero. Every other
    field is the long brief's. A foreign brief's commands write its node's Address with its scope (ADR-33.2.10)."""
    address = (f"{payload['scope']}::" if "scope" in payload else "") + payload["node"]["address"]
    coverage = dict(payload["coverage"])
    variants = coverage["case_variants"]
    coverage["case_variants"] = None if variants is None else len(variants)
    coverage["equal_titles"] = len(coverage["equal_titles"])
    counts: dict[str, Any] = {field: _counts(neighbours(payload, field)) for field in NEIGHBOURS
                              if not (row and field == CITES)}
    commands = [f"tessr brief {address} --list {LIST_WORDS[field]}" for field in NEIGHBOURS
                if field in counts and counts[field]["total"]]
    if row:
        counts[CITES] = row_cites(payload[CITES], address)
    if "outline" in payload["node"] or coverage["case_variants"] or coverage["equal_titles"]:
        commands.append(f"tessr brief {address}")
    return {**payload, **counts, "coverage": coverage, "list": commands}


STAMPED = ("configuration", "ledger_digest", "fetched")
"""The fields of a brief its stamp line reads besides its coordinate (ADR-26.2.20), kept on a neighbour list's page."""


def neighbour_page(payload: dict[str, Any], field: str, offset: int | None) -> dict[str, Any]:
    """A long brief read through one neighbour list (ADR-10.2): its coordinate, its node line (`NODE_LINE`)
    and that list (`neighbours`) under its field, as the MCP door reads a coverage list (`listed`), whose bounds cut
    it. With `offset`, the command line's page: the stamp fields its stamp line reads, the items at positions `offset`
    to `offset + PAGE - 1`, and `page`, the list's field and total, the offset and the next page's offset, None on the
    last page."""
    items = neighbours(payload, field)
    out = {"coordinate": payload["coordinate"], "node": {key: payload["node"][key] for key in NODE_LINE}}
    if offset is None:
        return {**out, field: items}
    following = offset + PAGE
    stamped = {key: payload[key] for key in STAMPED if key in payload}
    return {**out, **stamped, field: items[offset:following],
            "page": {"field": field, "total": len(items), "offset": offset,
                     "next_offset": following if following < len(items) else None}}


NODE_LINE = ("address", "title", "registry", "registry_title", "path", "lines", "state")
"""The node's fields its line in the brief shows: Address, title, Registry key and title, path and line range,
state."""


def listed(payload: dict[str, Any], field: str) -> dict[str, Any]:
    """A long brief read through one of its coverage lists or one list of `across`: its coordinate, its node line
    (`NODE_LINE`) and that one list, under the field the list has in the long brief (`coverage.case_variants` at
    `coverage` / `case_variants`); a list of `across` is empty where the answer holds none, no other part being
    served (ADR-38.2.5)."""
    head, name = field.split(".")
    return {"coordinate": payload["coordinate"], "node": {key: payload["node"][key] for key in NODE_LINE},
            head: {name: (payload.get(head) or {}).get(name, [])}}


def node_of(graph: Graph, address: str) -> tuple[dict[str, Any], Registry | None, tuple[str, int, int] | None]:
    """The brief's node of a resolved address: its fields, its registry (None for the global registry,
    whose entry is a declaring row), and the lines it spans (its path, first and last line), None when the tree
    shows no text for it."""
    state = graph.state
    if graph.is_global(address):
        registry = state.names
        number = grammar.parse(address).number
        entry_state = graph.names.entries[number]
        row = global_row(graph.tree, graph.names, number)
        shown = row is not None and entry_state != RETIRED
        node = {"address": address, "registry": registry.key, "registry_title": registry.title, "state": entry_state,
                "path": row["path"] if row is not None else None, "title": row["name"] if shown else None,
                "lines": row["lines"] if shown else None, "table_header": None,
                "text": row["text"] if shown else ""}
        chain = graph.superseded_by(address)
        if chain:
            node["superseded_by"] = chain
        if not shown:
            return node, None, None
        if row["header_line"] is None:
            return node, None, None
        node["table_header"] = _table_header(graph.tree.shown(row["path"]), row["header_line"])
        return node, None, (row["path"], row["line"], row["line"])
    registry, entry = graph.entry_of(address)
    ended = entry.state in (RETIRED, REMOVED)
    gone = entry.state == REMOVED or graph.taken(registry, entry) or graph.deleted(registry, entry) is not None
    span = graph.span_of(address) if not gone else None
    node = {"address": address, "registry": registry.key, "registry_title": registry.title, "state": entry.state,
            "path": entry.path if not gone else None, "title": span.title if span and not ended else None,
            "lines": [span.line, span.last_line] if span and not ended else None, "table_header": None, "text": ""}
    chain = graph.superseded_by(address)
    if chain:
        node["superseded_by"] = chain
    if span is None:
        if ended:
            node.update(_last_text(graph, registry, entry, address))
        return node, registry, None
    data = graph.document(registry, span.path)
    node["text"] = data[span.start:span.end].decode("utf-8", "replace")
    if ended:
        node["text_from"] = None
    elif registry.is_file and registry.rows.on == TABLE:
        node["table_header"] = _table_header(data, graph.index.rows(data, registry).find(entry.key).header_line)
    return node, registry, (span.path, span.line, span.last_line)


def _last_text(graph: Graph, registry: Registry, entry: EntryState, address: str) -> dict[str, Any]:
    """A retired or removed node's text where the judged tree's history last held it (ADR-10.2, `Graph.last_text`):
    `text` the bytes of the node's range there and `text_from` the commit or `index`, a removed node's `removed_by`
    its removing commit, None while its removal is not committed; `text` None past a shallow boundary, and `""` when
    no state of the history held it."""
    last = graph.last_text(registry, entry)
    out: dict[str, Any] = {"text": None if last.shallow else "", "text_from": last.source}
    if entry.state == REMOVED:
        out["removed_by"] = graph.removing_commit(registry, entry)
    if last.data is None:
        return out
    key = entry.row.locator[len(LOCATOR_MARK):] if registry.is_file else None
    with leftout.older(last.source):
        table = graph.index.entry_addresses(registry, registry.path if registry.is_file else registry.repo_path(
            entry.row.locator), last.data, entry.entry_id, key)
        row = graph.index.rows(last.data, registry).find(key) if key is not None else None
        graph.last_titles[entry.entry_id] = root_title(entry.entry_id, table["root"][6], registry.former) if key is None \
            else None if row is None else row.title
    found = next((node for node in [table["root"], *table["nodes"]] if node[0] == address), None)
    if found is not None:
        out["text"] = last.data[found[4]:found[5]].decode("utf-8", "replace")
    return out


def ranges_of(span: Span) -> dict[str, list[int] | None]:
    """A located node's line and byte ranges, each null where its source withholds it (ADR-30.2.5)."""
    return {"lines": [span.line, span.last_line] if span.line is not None and span.last_line is not None else None,
            "bytes": [span.start, span.end] if span.start is not None and span.end is not None else None}


def outline(graph: Any, address: str, node: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The short brief's outline of a node's text (ADR-10.2, RUL-165.3): the node, then each heading it holds that its
    Document form addresses, in document order, each `{"address", "title", "depth", "lines", "bytes"}` with the line
    and byte ranges `tessr resolve` gives that Address, `depth` 0 for the node and one more per outlined heading
    whose range holds it; a list item is no line. None for a node the short brief keeps the text of: a row (a table
    row of a File registry, a global entry's row), one line an outline would only restate (AC-78.b, AC-199); and an
    ended node, whose text is its last, or none past a shallow boundary, and which `resolve` gives no range, as it gives none
    in a document that a knowledge base file holds cut."""
    if (node["state"] in (RETIRED, REMOVED) or node["text"] is None or graph.is_global(address)
            or node["table_header"] is not None):
        return None
    spans = graph.spans_holding(address)
    own = next((span for span in spans if span.address == address), None)
    if own is None or any(span.start is None for span in spans):
        return None
    lines = [{"address": own.address, "title": own.title, "depth": 0, **ranges_of(own)}]
    holding = [own]

    def holds(outer: Span, inner: Span) -> bool:
        (start, end), (first, last) = graph.extent(outer), graph.extent(inner)
        return start <= first and last <= end

    for span in spans:
        if span.kind != "heading" or span is own or not holds(own, span):
            continue
        while not holds(holding[-1], span):
            holding.pop()
        lines.append({"address": span.address, "title": span.title, "depth": len(holding), **ranges_of(span)})
        holding.append(span)
    return lines


def highest_entry(graph: Graph, key: str) -> str | None:
    """The Address of the highest-numbered Entry `list` gives of the Registry `key` in the clone's judged tree
    (`highest`, ADR-12.2): its last allocated number; None for a Registry that gives none, or that the configuration
    judging the tree does not declare, which `list` refuses."""
    state = graph.state
    if state.names is not None and key == state.names.key:
        numbers = graph.names.entries
        return state.names.entry_id(max(numbers)) if numbers else None
    if key not in state.registries:
        return None
    entries = graph.judgements[key].entries
    return entries[max(entries)].entry_id if entries else None


def build(git: Git, index: DerivedIndex, state: DesiredState, tree: Tree,
          heads: dict[str, ledger.LedgerHead | None], argument: str, fetched: bool = False,
          short: bool = False, beyond_citers: Callable[[str, list[Span]], int] | None = None) -> dict[str, Any]:
    """The long brief of `argument` in a clone's Judged tree (`compose` over its `Graph`)."""
    return compose(Graph(git, index, state, tree, heads, fetched), argument, short, beyond_citers)


def compose(graph: Any, argument: str, short: bool = False,
            beyond_citers: Callable[[str, list[Span]], int] | None = None) -> dict[str, Any]:
    """The long brief of `argument` over one source of a Judged tree (ADR-30.2.6): a clone's `Graph`, which judges
    git's tree, or an imported Knowledge base, which answers from the judgement its file stores. Every question a
    brief asks of the judgement is a method of the source (`resolution`, `node_of`, `cites_on`, `citations_of`,
    `citer`, `citations_in`, `span_of`, `case_variants`, `equal_titles`, `excluded_files`, and those `citers_of` and
    `outline` ask); what is composed from the answers is here, once for both. With `short`, its node's text replaced
    by its `outline` when it has one and a row's cites carrying their ranges (`row_node`, `cites_on`), the rest for
    `counted` to count. `beyond_citers`, given the node's Address and its neighbours, counts `coverage.beyond.citers`
    in place of the tree's own citations of them: a foreign brief's, which counts this repository's (ADR-33.2.9)."""
    try:
        resolved = graph.resolution(argument)
    except TesseraError as refusal:
        raise graph.suggested(argument, refusal) from None
    address = resolved["address"]
    node, registry, own = graph.node_of(address)
    node = {**node, "entry": grammar.entry_of(address)}
    cites = graph.cites_on(own, short and graph.row_node(node["registry"]))
    cited_by = citers_of(graph, address, registry)
    neighbours = neighbour_spans(graph, cites, cited_by)
    citer_addresses = {item["address"] for group in cited_by for item in group["citers"] if item["address"] is not None}
    plain_citers = {(item["path"], item["line"]) for group in cited_by for item in group["citers"]
                    if item["address"] is None}
    cite_addresses = {cited["address"] for cited in cites}

    def in_brief(other: str) -> bool:
        return _under(other, address) or other in cite_addresses or other in citer_addresses

    beyond_addresses = {citation.address for neighbour in neighbours for citation in graph.citations_in(neighbour)
                        if not in_brief(citation.address)}
    beyond: set[Any] = set()
    for neighbour in {neighbour.address for neighbour in neighbours} if beyond_citers is None else ():
        for citation in graph.citations_of(neighbour):
            holder = graph.citer(citation)
            if holder is None:
                if (citation.path, citation.line) not in plain_citers:
                    beyond.add((citation.path, citation.line))
            elif not in_brief(holder.address):
                beyond.add(holder.address)

    title = node["title"] if node["title"] else None
    variants: list[dict[str, Any]] | None = None
    mentioning: int | None = None
    citing = {(item["path"], item["line"]) for group in cited_by for item in group["citers"]}
    if registry is None:
        variants, mentioning = graph.case_variants(address, own, neighbours, citing)
    coverage = {"beyond": {"addresses": len(beyond_addresses),
                           "citers": len(beyond) if beyond_citers is None else beyond_citers(address, neighbours)},
                "case_variants": variants, "equal_titles": graph.equal_titles(address, title),
                "excluded": {"files": graph.excluded_files(), "mentioning": mentioning}}
    if short:
        outlined = outline(graph, address, node)
        if outlined is not None:
            node = {**{key: value for key, value in node.items() if key != "text"}, "outline": outlined}
    return {"resolved": resolved, "node": node, "cites": cites, "cited_by": cited_by, "coverage": coverage}


def outside_policy(graph: Graph, registry: Registry | None, citation: Cited | Any,
                   place_of: Callable[[str, int], str | None], historic: bool) -> bool:
    """Whether a citation of a node of `registry` (None for a global entry, or a citation that resolves to no node)
    stands outside that Registry's cite-from policy, `historic` whether it stands in history, which no
    policy judges: a brief's citer's `outside_policy`. A link, an edge or not, is never outside it:
    the policy judges citations alone (ADR-7.2)."""
    return (not historic and registry is not None and not isinstance(citation, (Link, LinkEdge))
            and not admitted(registry, place_of(citation.path, citation.line), graph.state.registries))


def citers_of(graph: Any, address: str, registry: Any) -> list[dict[str, Any]]:
    """The brief's `cited_by` of the node at `address` of `registry`, None for a global entry: its
    citers grouped by the Address they cite, the node's own first, then its descendants in document order, each
    group's items by path, line, citer, kind and span. Composed over either source (`compose`): the order of the
    node's descendants (`order_under`), each citation's citer (`citer`), whether it stands in history (`historic`)
    or outside the cited Registry's cite-from policy (`outside`), and a citer's Registry (`owner`) are the source's.
    Each group and each citer carries `entry`, the Entry of the node it names by `address` (ADR-12.2)."""
    order = graph.order_under(address, registry)
    groups: dict[str, dict[tuple, dict[str, Any]]] = {}
    for citation in graph.citations_of(address):
        holder = graph.citer(citation)
        historic = graph.historic(citation)
        outside = graph.outside(registry, citation, historic)
        item = {"path": citation.path, "line": citation.line, "address": holder.address if holder else None,
                "entry": grammar.entry_of(holder.address) if holder else None,
                "title": holder.title if holder else None, "registry": graph.owner(holder.address) if holder else None,
                "kind": citation.kind, "outside_policy": outside, "history": historic}
        if citation.kind == NAMED:
            item["span"] = citation.span
        slot = (citation.path, citation.line, item["address"], citation.kind, item.get("span"))
        groups.setdefault(citation.address, {})[slot] = item
    cited_by = []
    for cited in sorted(groups, key=lambda name: (name != address, order.get(name, len(order)), _by_bytes(name))):
        items = sorted(groups[cited].values(), key=lambda item: (_by_bytes(item["path"]), item["line"] or 0,
                                                                 _by_bytes(item["address"] or ""), item["kind"],
                                                                 item.get("span", "")))
        cited_by.append({"address": cited, "entry": grammar.entry_of(cited), "citers": items})
    return cited_by


def neighbour_spans(graph: Any, cites: list[dict[str, Any]], cited_by: list[dict[str, Any]]) -> list[Span]:
    """The nodes one hop from a node: each node it cites that resolves and is not retired, then each
    node that cites it, in the brief's order."""
    neighbours: list[Span] = []
    for cited in cites:
        found = graph.span_of(cited["address"]) if cited["code"] is None and cited["state"] != RETIRED else None
        if found is not None:
            neighbours.append(found)
    neighbours.extend(graph.span_of(item["address"]) for group in cited_by for item in group["citers"]
                      if item["address"] is not None)
    return neighbours


def held_names(bound: dict[str, str], address: str) -> list[str]:
    """The names of the tree's name set (`naming.NameSet.addresses`, each name's Address) bound to the global entry
    at `address`, sorted: the names its case variants are read for."""
    return sorted(name for name, held_at in bound.items() if held_at == address)


def variant_pattern(name: str) -> str:
    """The pattern of a name's case variants (`case_variants_of`): its words, each space standing for spaces or tabs."""
    return r"[ \t]+".join(re.escape(word) for word in name.split(" "))


def case_variants_of(text: str, names: list[str]) -> list[str]:
    """The spans of `text` whose slug equals one of `names`' slugs and that are written in another case: matched
    case-insensitively, each space of a name standing for spaces or tabs, neither preceded nor followed by a word
    character, and no name as written (ADR-23.2.1, brief's case variants)."""
    out = []
    for name in names:
        pattern = re.compile(variant_pattern(name), re.IGNORECASE)
        for found in pattern.finditer(text):
            start, end = found.span()
            if found.group() in names:
                continue
            if (start == 0 or not word_character(text[start - 1])) and (end == len(text)
                                                                         or not word_character(text[end])):
                out.append(found.group())
    return out


MentionLines = list[tuple[str, bool, list[tuple[int, str]]]]
"""Lines a global entry's case variants are read in (`mention_lines`): each text file's path, whether the Citation
scope excludes it, and its lines, each its number and its text as `split_lines` decodes it, in path order by
bytes."""


def text_files(graph: Graph) -> list[tuple[str, bool, bytes]]:
    """Every tracked text file of the tree, read once: its path, whether the Citation scope excludes
    it, and its bytes, in path order by bytes; a file holding a NUL in its first `BINARY_PROBE` bytes is none."""
    contents = tree_contents(graph.git, graph.tree)
    return [(path, graph.state.citation_excluded(path), contents[path]) for path in sorted(contents, key=_by_bytes)
            if b"\0" not in contents[path][:BINARY_PROBE]]


def mention_lines(graph: Graph) -> MentionLines:
    """Every line of every tracked text file of the tree (`text_files`)."""
    return [(path, excluded, [(source.number, source.text) for source in split_lines(data)])
            for path, excluded, data in text_files(graph)]


def mentions(lines: MentionLines, holds: Callable[[str], Any], own: tuple[str, int, int] | None,
              neighbours: list[Span], citing: set[tuple[str, int]]) -> tuple[list[dict[str, Any]], int]:
    """Every line of `lines` outside the node (its path, first and last line, `own`) and outside `citing` that
    `holds` (a global entry's case variants, each line with its spans), the excluded ones marked, a
    line inside a neighbour marked with the smallest neighbour holding it. `citing` are the lines, `(path, line)`, the
    brief lists as citers of the node: a line that cites the entry, by its Address or by a declared name, is a citer
    and never also a case variant (ADR-10.2)."""
    out: list[dict[str, Any]] = []
    excluded_with: set[str] = set()
    beside: dict[str, list[Span]] = {}
    for other in neighbours:
        beside.setdefault(other.path, []).append(other)
    for path, excluded, sources in lines:
        for number, text in sources:
            found = holds(text)
            if not found or (own is not None and own[0] == path and own[1] <= number <= own[2]) \
                    or (path, number) in citing:
                continue
            holding = [other for other in beside.get(path, ()) if other.holds(path, number)]
            inside = min(holding, key=lambda other: (other.last_line - other.line, -other.line)).address if holding else None
            item = {"path": path, "line": number, "excluded": excluded, "in": inside}
            if isinstance(found, list):
                item["spans"] = found
            out.append(item)
            if excluded:
                excluded_with.add(path)
    return out, len(excluded_with)
