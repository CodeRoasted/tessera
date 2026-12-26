"""An imported Knowledge base as the source `tessr find` reads (`find.Source`, ADR-36.2.10, ADR-30.2.6): the entries
of a Registry the file shows, each with its parts, their passages and the values of its declared fields, read from the
lines the exporting engine wrote and the text the file serves. It judges nothing: no field is parsed, no section
boundary found and no Citation read from the text again; the passages are cut by the engine's one rule
(`passages.passages`) over the served text, as in a clone.

- **An Entry** is one root line of the Registry, by number. It has text where the file serves its root's text as the
  document the tree holds for it: a root line with a line and a served text; a text read from the history, whose
  root names a `text_from`, has no line. A pending, unbound or removed Entry, a retired one whose text is read from
  the history, and a card hold none: each is counted in its Registry's row, by its state, and no filter keeps
  anything of it. Its successor is the first hop of its root's
  `superseded_by`, which the export cuts before the first hop the view withholds. A Global entry the configuration
  declares has no text, and its one part is its `declaration`, the configuration's lines a clone's `find` reads.
- **A part** is one node line of the Entry, its root first, in the file's order, which is the order of their bytes.
  A section's lines are those its `within` covers in its root's text, and a line belongs to the deepest node that
  holds it. Its kind is the one `resolve` answers for it, `entry` for the root; a retired Entry's sections, which
  `resolve` answers with no kind, take theirs from the block of the served text their first line opens.
- **Line numbers** are the source file's: a root's text is the bytes of its root node, from the start of its first
  line, so the text's first line is that line of its file (`resolve`'s first line, else the root's own). A root
  that holds a cut, whose line is not `whole`, has no source coordinates in the file (ADR-30.2.5): its hits name no
  lines (`find.Entry.located`).
- **A field's value** is the first line of each declared field the root's `fields` hold, the value the exporting
  engine read with `check`'s reader. The value of a field written as a block below its name is read for a `text`
  field alone (`shapes._empty`): for any other kind it is `""`, as in a clone. A block value starts on the line
  after its name, so its `within` opens a line of the served text; a value on the name's line never does. The
  addresses it cites are those of the Address Citations the file holds inside its `within`. A field the view cut or
  whose line it rewrote is not in the file, so it is not written for that view.
- **The weights** count the passages of every part of every Entry of every Registry the file shows, the Global
  registry's included: never a byte the view does not serve.
- **A path** is one the file names: a shown node's file, or a folder holding one. The file carries no other file of
  the tree."""

from __future__ import annotations

import bisect
from dataclasses import replace
from typing import Any, Iterator, Sequence, overload

from ..citations import find
from ..citations.brief import ADDRESSED
from ..documents import address as grammar
from ..documents import markdown
from ..documents.markdown import SourceLine, split_lines
from ..documents.passages import Passage, Weights, passages, terms
from ..documents.shapes import TEXT
from .imported import Imported, stored_resolve

ENDINGS = (b"\n", b"\r")
ITEM_BLOCK = "item"


class Numbered(Sequence[SourceLine]):
    """A root's served lines as its file numbers them: the served text's first line is line `first` of the file. No
    line before it is held, and asking for one is an `IndexError`."""

    def __init__(self, lines: list[SourceLine], first: int):
        self.lines = lines
        self.before = first - 1

    def __len__(self) -> int:
        return self.before + len(self.lines)

    @overload
    def __getitem__(self, index: int) -> SourceLine: ...

    @overload
    def __getitem__(self, index: slice) -> Sequence[SourceLine]: ...

    def __getitem__(self, index: int | slice) -> SourceLine | Sequence[SourceLine]:
        if isinstance(index, slice):
            start, stop, step = index.indices(len(self))
            if step != 1 or (start < self.before and start < stop):
                raise IndexError(f"lines {start + 1} to {stop} reach before line {self.before + 1}")
            return self.lines[start - self.before:max(stop - self.before, 0)]
        at = index if index >= 0 else len(self) + index
        if at < self.before:
            raise IndexError(f"line {at + 1} is before line {self.before + 1}")
        return self.lines[at - self.before]

    def __iter__(self) -> Iterator[SourceLine]:
        raise TypeError("a root's lines are read by number, never from the file's first")


class Found:
    """The source of one imported part: a Registry's entries are read once, and the weights once."""

    def __init__(self, graph: Imported):
        self.graph = graph
        self._entries: dict[str, list[find.Entry]] = {}
        self._weights: Weights | None = None
        self._paths: frozenset[str] | None = None
        self._roots: dict[str, list[dict[str, Any]]] = {key: [] for key in graph.registries}
        for node in graph.part.nodes:
            if node["parent"] is None:
                self._roots[node["registry"]].append(node)
        for held in self._roots.values():
            held.sort(key=lambda node: grammar.parse(node["address"]).number)

    def holds_path(self, text: str) -> bool:
        if self._paths is None:
            paths = set()
            for node in self.graph.part.nodes:
                path = node.get("path")
                while path:
                    paths.add(path)
                    path = path.rpartition("/")[0]
            self._paths = frozenset(paths)
        return text.rstrip("/") in self._paths

    def count(self, key: str) -> int:
        return len(self._roots[key])

    def entries(self, key: str) -> list[find.Entry]:
        if key not in self._entries:
            row = self.graph.registries[key]
            kinds = {rule["name"]: rule["value"] for rule in (row.get("declared") or {}).get("fields") or ()}
            self._entries[key] = [self._entry(root, kinds) for root in self._roots[key]]
        return self._entries[key]

    def _entry(self, root: dict[str, Any], kinds: dict[str, str]) -> find.Entry:
        address = root["address"]
        number = grammar.parse(address).number
        chain = root.get("superseded_by") or []
        successor = chain[0]["address"] if chain else None
        if root.get("declaration") is not None:
            return _declared(number, address, root, successor)
        if root.get("path") is None or root.get("text_at") is None:
            return find.Entry(number, address, root["state"], successor, None, None, (), {}, None, None)
        data = self.graph.served(root)
        stored = stored_resolve(root)
        source = stored.get("lines") if "error" not in stored else None
        first = source[0] if source else root.get("line") or 1
        lines = Numbered([replace(line, number=line.number + first - 1) for line in split_lines(data)], first)
        starts = [line.start for line in lines.lines]
        last = first + len(lines.lines) - 1
        title = root["title"] or None
        nodes = [self.graph.nodes[other] for other in self.graph.under[address]]
        places = {node["address"]: at for at, node in enumerate(nodes)}
        extents = [(first, last)]
        owner = [0] * len(lines.lines)
        depths, chains = [0], [(title,)]
        for at, node in enumerate(nodes[1:], 1):
            start, end = node["within"]
            opened = first + bisect.bisect_right(starts, start) - 1
            closed = first + bisect.bisect_right(starts, max(end - 1, start)) - 1
            extents.append((opened, closed))
            parent = places[node["parent"]]
            depths.append(depths[parent] + 1)
            chains.append((*chains[parent], node["title"]))
            for line in range(max(opened, first), closed + 1):
                owner[line - first] = at
        held: list[list[int]] = [[] for _ in nodes]
        for offset, at in enumerate(owner):
            held[at].append(first + offset)
        part_kinds = _kinds(nodes, data, first, [extent[0] for extent in extents])
        parts = tuple(find.Part(node["address"], part_kinds[at], depths[at],
                                title if at == 0 else node["title"], None, chains[at],
                                None if at == 0 else places[node["parent"]], extents[at][0],
                                tuple(passages(lines, held[at])))
                      for at, node in enumerate(nodes))
        return find.Entry(number, address, root["state"], successor, title, root["path"], parts,
                          self._fields(root, data, kinds), data, lines, located=_located(root))

    def _fields(self, root: dict[str, Any], data: bytes, kinds: dict[str, str]) -> dict[str, find.Field]:
        """The first line of each declared field the root's `fields` hold, read as a clone reads it."""
        cited = [item for item in self.graph.written.get(root["address"], []) if item.kind == ADDRESSED]
        out: dict[str, find.Field] = {}
        for item in root.get("fields") or ():
            name = item["name"]
            if name in out:
                continue
            start, end = item["within"]
            unread = start > 0 and data[start - 1:start] in ENDINGS and kinds.get(name) != TEXT
            out[name] = find.Field("" if unread else item["value"], item["fits"], () if unread else tuple(
                written.address for written in cited if start <= written.within[0] and written.within[1] <= end))
        return out

    def weights(self) -> Weights:
        if self._weights is None:
            holding: dict[bytes, int] = {}
            count = 0
            for key in self._roots:
                for entry in self.entries(key):
                    for part in entry.parts:
                        for passage in part.passages:
                            count += 1
                            for term in terms(_raw(entry, passage)):
                                holding[term] = holding.get(term, 0) + 1
            self._weights = Weights(count, holding)
        return self._weights


def _located(root: dict[str, Any]) -> bool:
    """Whether the lines of a root's text are its file's: the file states where it starts, and no cut stands in it."""
    return bool(root["whole"]) and root.get("line") is not None


def _declared(number: int, address: str, root: dict[str, Any], successor: str | None) -> find.Entry:
    """A Global entry the configuration declares, read as a clone reads it (`parts.Parts`): one part, the Entry's own,
    titled by its primary name, whose passages are cut from its `declaration`, the configuration's lines a clone's
    `find` reads, numbered from their first line."""
    first, _ = root["declaration"]["lines"] or (1, None)
    data = root["declaration"]["text"].encode("utf-8")
    lines = Numbered([replace(line, number=line.number + first - 1) for line in split_lines(data)], first)
    title = root["title"]
    part = find.Part(address, find.ENTRY, 0, title, None, (title,), None, first,
                     tuple(passages(lines, range(first, first + len(lines.lines)))))
    return find.Entry(number, address, root["state"], successor, title, root["path"], (part,), {}, data, lines,
                      located=_located(root))


def _kinds(nodes: list[dict[str, Any]], data: bytes, first: int, lines: list[int]) -> list[str]:
    """The kind of each part: `entry` for the root, and for a section the kind `resolve` answers for it. A retired
    Entry's `resolve` answers no kind, so a section of one is a list item where an item block of the root's text, as
    the engine's markdown reader parses it, opens on its first line, and a heading otherwise."""
    kinds = [find.ENTRY, *(stored_resolve(node).get("kind") for node in nodes[1:])]
    if None not in kinds:
        return kinds
    items: set[int] = set()
    blocks = [markdown.parse(data).root]
    while blocks:
        block = blocks.pop()
        if block.kind == ITEM_BLOCK:
            items.add(block.start_line + first - 1)
        blocks.extend(block.children)
    return [kind if kind is not None else find.ITEM if line in items else find.HEADING
            for kind, line in zip(kinds, lines)]


def _raw(entry: find.Entry, passage: Passage) -> bytes:
    return entry.data[passage.start:passage.end]
