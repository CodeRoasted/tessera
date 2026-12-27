"""A clone as the source `tessr find` reads (`find.Source`, ADR-36.2.2): the entries of a Registry of the Judged
tree, each with its parts, their passages and the values of its declared fields, read from the graph a brief reads
(`brief.Graph`).

- **An Entry** is one allocated number, as `list` answers it; its text is the document the tree holds for it. An
  Entry whose file or row the tree lacks, or that another Entry binds (`Graph.taken`), has no text and so no part:
  it is counted in its Registry's row, by its state, and no filter keeps anything of it.
- **A part** is one addressed node (`Graph.spans`), the Entry itself first. Nodes hold whole lines, and a line belongs
  to the deepest node that holds it, so every line of an Entry belongs to exactly one part.
- **A field's value** is the one `check` judges: the lines `shapes.read_fields` reads in the bytes and with the facts
  C6 reads them by (`check.shape_findings`), the first line of each field. The lines below a field's name are its
  value for a `text` field alone (`shapes._empty`): for any other kind, a field written so holds no value. A Registry of table rows, which C6 does not
  read, has none.
- **The Global registry** is a Registry of table rows: each Entry is the row that declares it (`resolution.global_row`).
- **The weights** of the passage score count the passages of every part of every Entry of every declared Registry,
  the Global registry's included (ADR-35.2.3, ADR-36.2.7): what a Knowledge base file of the tree carries, so the
  counts are the same over one.

Reads only."""

from __future__ import annotations

from typing import Callable

from ..config.config import DesiredState, Registry
from ..documents import shapes
from ..documents.forms import outline
from ..documents.markdown import SourceLine, split_lines
from ..documents.passages import Weights, passages, terms
from ..documents.rows import TABLE
from ..foundation import leftout
from ..registries.entries import EntryState
from ..registries.names import DeclaringRow
from ..registries.trees import Tree
from . import brief as briefing, find, resolution
from .check import owner_keys
from .citations import scan_bytes, token_pattern

ROOT = "root"
UNNUMBERED = "unregistered"
"""The state of a row that no number names, which no `--where state=` asks for."""


class Cloned:
    """The source of one Judged tree: its graph is built when an Entry is first read, so a query that a declaration
    refuses reads no document; every file is then split into lines once, and a Registry's entries are read once."""

    def __init__(self, state: DesiredState, tree: Tree, graph: Callable[[], briefing.Graph]):
        self.state, self.tree = state, tree
        self._build = graph
        self._graph: briefing.Graph | None = None
        self._lines: dict[str, tuple[bytes, list[SourceLine]]] = {}
        self._entries: dict[str, list[find.Entry]] = {}
        self._pattern = token_pattern(self.state.prefixes(), self.state.relaxed())
        self._owners = owner_keys(self.state)

    @property
    def graph(self) -> briefing.Graph:
        if self._graph is None:
            self._graph = self._build()
        return self._graph

    def _split(self, path: str, data: bytes) -> list[SourceLine]:
        kept = self._lines.get(path)
        if kept is None or kept[0] is not data:
            kept = self._lines[path] = (data, split_lines(data))
        return kept[1]

    def holds_path(self, text: str) -> bool:
        return bool(self.tree.files(text.rstrip("/")))

    def count(self, key: str) -> int:
        names = self.state.names
        if names is not None and key == names.key:
            return len(self.graph.names.entries)
        return len(self.graph.judgements[key].entries)

    def entries(self, key: str) -> list[find.Entry]:
        if key not in self._entries:
            names = self.state.names
            if names is not None and key == names.key:
                self._entries[key] = self._global()
            else:
                registry = self.state.registries[key]
                judgement = self.graph.judgements[key]
                successors = self.graph.successors(registry)
                self._entries[key] = [self._entry(registry, judgement.entries[number], successors.get(number))
                                      for number in sorted(judgement.entries)]
        return self._entries[key]

    def _global(self) -> list[find.Entry]:
        names, judgement = self.state.names, self.graph.names
        successors = self.graph.successors(names)
        out = []
        for number in sorted(judgement.entries):
            address = names.entry_id(number)
            row = resolution.global_row(self.graph.tree, judgement, number)
            declaring = judgement.row_of(number) if row is not None else None
            data = None
            if declaring is not None:
                data = judgement.config if declaring.registry is not None else self.graph.tree.shown(declaring.path)
            if row is None or data is None:
                out.append(find.Entry(number, address, judgement.entries[number], successors.get(number), None, None,
                                      (), {}, None, None))
                continue
            out.append(self._row(number, address, judgement.entries[number], successors.get(number), row["name"],
                                 row["path"], row["lines"], data))
        return out

    def _row(self, number: int, address: str, state: str, successor: str | None, name: str, path: str,
             lines: list[int], data: bytes) -> find.Entry:
        source = self._split(path, data)
        first, last = lines
        part = find.Part(address, find.ENTRY, 0, name, None, (name,), None, first,
                         tuple(passages(source, range(first, last + 1))))
        return find.Entry(number, address, state, successor, name, path, (part,), {}, data, source)

    def unnumbered(self, rows: list[DeclaringRow]) -> list[find.Entry]:
        """`rows`, which no number names, as a query reads a row; each stands under a number that no Entry has."""
        return [self._row(-at, "", UNNUMBERED, None, row.names[0].name, row.path, [row.line, row.line],
                          self.graph.tree.shown(row.path)) for at, row in enumerate(rows, 1)]

    def _entry(self, registry: Registry, entry: EntryState, successor: str | None) -> find.Entry:
        with leftout.reading(entry.path):
            return self._read(registry, entry, successor)
        return find.Entry(entry.row.number, entry.entry_id, entry.state, successor, None, None, (), {}, None, None)

    def _read(self, registry: Registry, entry: EntryState, successor: str | None) -> find.Entry:
        graph = self.graph
        spans = graph.spans(registry, entry) if entry.declares and not graph.taken(registry, entry) else []
        data = graph.document(registry, entry.path) if spans else None
        if not spans or data is None:
            return find.Entry(entry.row.number, entry.entry_id, entry.state, successor, None, None, (), {}, None, None)
        root = spans[0]
        lines = self._split(root.path, data)
        title = root.title or None
        owner = [0] * (root.last_line - root.line + 1)
        parents: list[int | None] = [None]
        depths = [0]
        chains: list[tuple[str | None, ...]] = [(title,)]
        open_spans = [0]
        for at, span in enumerate(spans[1:], 1):
            while len(open_spans) > 1 and not (spans[open_spans[-1]].line <= span.line
                                               and span.last_line <= spans[open_spans[-1]].last_line):
                open_spans.pop()
            parent = open_spans[-1]
            parents.append(parent)
            depths.append(depths[parent] + 1)
            chains.append((*chains[parent], span.title))
            open_spans.append(at)
            for line in range(max(span.line, root.line), min(span.last_line, root.last_line) + 1):
                owner[line - root.line] = at
        held: list[list[int]] = [[] for _ in spans]
        for offset, at in enumerate(owner):
            held[at].append(root.line + offset)
        parts = tuple(find.Part(span.address, find.ENTRY if span.kind == ROOT else span.kind, depths[at],
                                title if at == 0 else span.title, span.label, chains[at], parents[at], span.line,
                                tuple(passages(lines, held[at])))
                      for at, span in enumerate(spans))
        return find.Entry(entry.row.number, entry.entry_id, entry.state, successor, title, root.path, parts,
                          self._fields(registry, entry, root, data), data, lines)

    def _fields(self, registry: Registry, entry: EntryState, root: briefing.Span, data: bytes) -> dict[str, find.Field]:
        """The first line of each declared field the Entry writes, read as C6 reads it; none for a Registry that
        declares no field or whose entries are table rows."""
        shape = registry.shape
        if shape is None or not shape.fields or (registry.is_file and registry.rows.on == TABLE):
            return {}
        piece = data[root.start:root.end] if registry.is_file else data
        head = self.graph.heads.get(registry.key)
        granted = dict(head.granted).get(entry.row.number) if head is not None else None
        cited = tuple((citation.line, citation.start, citation.end, citation.address)
                      for citation in scan_bytes(root.path, piece, self._pattern))
        facts = shapes.EntryFacts(entry.entry_id, registry.key, granted, cited, self._owners)
        out: dict[str, find.Field] = {}
        kinds = {rule.name: rule.value for rule in shape.fields}
        for line, fits in shapes.read_fields(shape, outline(piece, registry.form, row=registry.is_file), facts):
            if line.name not in out:
                unread = line.block and kinds[line.name] != shapes.TEXT
                out[line.name] = find.Field("" if unread else line.value, fits, tuple(
                    address for at, start, end, address in cited if not unread and line.holds(at, start, end)))
        return out

    def weights(self) -> Weights:
        holding: dict[bytes, int] = {}
        count = 0
        keys = [*sorted(self.state.registries), *([self.state.names.key] if self.state.names is not None else [])]
        for key in keys:
            for entry in self.entries(key):
                for part in entry.parts:
                    for passage in part.passages:
                        count += 1
                        for term in terms(entry.data[passage.start:passage.end]):
                            holding[term] = holding.get(term, 0) + 1
        return Weights(count, holding)

