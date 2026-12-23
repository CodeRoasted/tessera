"""What a view withholds, looked for in every string its file holds that a document, a Ledger or the configuration
wrote (ADR-30.2.5): the withheld things of one graph, the strings read, and the places found, in four groups by what to
do about them."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from .edits import Edit
from .gate import Gate, Places, Thing, Words, address_thing, anchor_things, by_word, name_things, readings, \
    standing, title_things, Traced
from .title import last_title
from ..foundation.slug import slug
from ..foundation.wire import REGISTRIES_FILE

LINE, HISTORY, NAME, CONFIGURATION = "line", "history", "name", "configuration"
GROUPS = (LINE, HISTORY, NAME, CONFIGURATION)
"""The kinds of place, in the order they are listed: a line of a file the tree holds; the history; the name of a shown
thing; the configuration."""


@dataclass(frozen=True)
class Residue:
    """A withheld thing standing in the file where no cut reaches it (ADR-30.2.5): the shown `root` it stands in, None
    for the configuration; its file and `line`, or the `field` that has no line; `literal`, the thing as the repository
    writes it, or a title that a cut stands in and that cannot be cut; and the `group` it is listed under."""

    root: str | None
    path: str | None
    line: int | None
    literal: str
    group: str
    field: str | None = None


@dataclass(frozen=True)
class Read:
    """The view as the gate reads it: the graph, the addresses it shows and the roots it shows as cards alone, the
    lines of its file, each served root's edits, `cuts`, and `marks`, those that write over an Address or a name; and
    the title of a node with the edits given made in it."""

    graph: dict[str, Any]
    dangling: str
    shown: set[str]
    roots_of: dict[str, str]
    nodes: list[dict[str, Any]]
    registries: list[dict[str, Any]]
    sources: Callable[[str], bytes]
    cuts: dict[str, list[Edit]]
    marked: dict[str, list[Edit]]
    titled: Callable[[dict[str, Any], list[Edit]], str | None]
    served: frozenset[str]


def traced(source: bytes, edits: list[Edit], first: int) -> tuple[str, Callable[[], list[int]]]:
    """The text of `source` with `edits` made, sorted and apart, and the line each of its characters came from, the
    source's first being `first`."""
    pieces = []
    at = 0
    for edit in edits:
        pieces += [(source[at:edit.start], True), (edit.new, False)]
        at = edit.end
    pieces.append((source[at:], True))

    def lines() -> list[int]:
        out: list[int] = []
        line = first
        for (piece, written), edit in zip(pieces, [each for edit in edits for each in (None, edit)] + [None]):
            for char in piece.decode("utf-8"):
                out.append(line)
                line += written and char == "\n"
            if edit is not None:
                line += source.count(b"\n", edit.start, edit.end)
        return out

    return b"".join(piece for piece, _ in pieces).decode("utf-8"), lines


# -- what the view withholds ----------------------------------------------------------------------------------------

def withheld_paths(graph: dict[str, Any], shown: set[str]) -> dict[str, list[str]]:
    """The path of each withheld root, in the tree and as its Ledger row records it, with the roots it holds: none that
    a shown Entry's file has too, nor the configuration's."""
    kept = {node["path"] for node in graph["nodes"] if node["address"] in shown and node["path"]} | {REGISTRIES_FILE}
    held: dict[str, list[str]] = {}
    for node in graph["nodes"]:
        if node["parent"] is None and node["address"] not in shown:
            for path in dict.fromkeys((node["path"], node.get("recorded"))):
                if path and path not in kept:
                    held.setdefault(path, []).append(node["address"])
    return held


def place_things(read: Read) -> Iterator[Thing]:
    """What no policy lets out: each withheld file and its page, and the anchor of each withheld section of a shown
    Entry."""
    graph = read.graph
    places = Places((node["path"] for node in graph["nodes"] if node["address"] in read.shown and node["path"]),
                    (kind["prefix"] for kind in graph["kinds"]))
    for path, roots in withheld_paths(graph, read.shown).items():
        yield from places.things(roots[0] if len(roots) == 1 else path, path)
    sections = [node for node in _withheld(read) if node["parent"] is not None and node["title"]]
    if sections:
        anchors = {slug(reading.text, graph["slugs"]) for node in graph["nodes"] if node["address"] in read.shown
                   and node["title"] for reading in readings(Traced(node["title"]))}
        for node in sections:
            yield from anchor_things(node["address"], node["title"], anchors, lambda text: slug(text, graph["slugs"]))


def word_things(read: Read) -> Iterator[Thing]:
    """What `redact` keeps in too: the Address, the names and the title of each withheld Entry and of each withheld
    section of a shown one."""
    graph = read.graph
    shown_names = by_word(name for item in graph["names"] if item["address"] in read.shown for name in item["names"])
    names = {item["address"]: [*item["names"], *(ended["name"] for ended in item["ended"])] for item in graph["names"]}
    titles = {tuple(Words(reading).exact) for node in graph["nodes"] if node["address"] in read.shown and node["title"]
              for reading in readings(Traced(node["title"]))}
    for node in _withheld(read):
        address = node["address"]
        yield from address_thing(address)
        if address in names:
            yield from name_things(address, names[address], shown_names)
            continue
        title = node["title"] or (last_title(node) if node["parent"] is None else None)
        if title:
            yield from title_things(address, title, titles, lambda text: slug(text, graph["slugs"]))


def _withheld(read: Read) -> Iterator[dict[str, Any]]:
    """Each withheld Entry, and each withheld section of a shown one."""
    return (node for node in read.graph["nodes"] if node["address"] not in read.shown
            and (node["parent"] is None or read.roots_of[node["address"]] in read.shown))


# -- the strings read -----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Written:
    """A string of the file: its place, and its text as it is read for a path and for a word, each with the line of
    each character. `text` and `words` are one where no Address nor name was written over."""

    root: str | None
    path: str | None
    field: str | None
    group: str
    text: str
    lines: Callable[[], list[int | None]]
    in_text: bool = False
    words: tuple[str, Callable[[], list[int | None]]] | None = None


def at_field(root: str | None, named: str, group: str, text: str) -> Written:
    return Written(root, None, named, group, text, lambda: [None] * len(text))


def at_lines(root: str | None, path: str | None, group: str, text: str, first: int) -> Written:
    return Written(root, path, None, group, text, lambda: traced(text.encode("utf-8"), [], first)[1]())


def strings(read: Read) -> Iterator[Written]:
    """Every string the gate reads, in the file's order."""
    by_address = {node["address"]: node for node in read.graph["nodes"]}
    paths: set[str] = set()
    bodies: dict[str, str] = {}
    for line in read.nodes:
        address, root = line["address"], read.roots_of[line["address"]]
        node = by_address[address]
        gone = by_address[root].get("text_from") is not None
        if address in read.served:
            yield (body := _body(read, node, gone))
            bodies[address] = body.text
        yield from _title(read, node, bodies.get(root), gone)
        if node["parent"] is None:
            yield from _entry(line, node, bodies.get(address, ""), paths)
    for kind in read.registries:
        for key in ("title", "path", "declared"):
            for text in dict.fromkeys(_texts(kind.get(key))):
                yield at_field(None, f"registries.{kind['registry']}.{key}", CONFIGURATION, text)
    yield at_field(None, "project.name", CONFIGURATION, read.graph["project"] or "")


def _body(read: Read, node: dict[str, Any], gone: bool) -> Written:
    address = node["address"]
    source, first = read.sources(address), node["line"] or 1
    text, lines = traced(source, read.cuts.get(address, []), first)
    marked = traced(source, read.marked[address], first) if read.marked.get(address) else None
    if gone:
        return Written(address, None, "text", HISTORY, text, lambda: [None] * len(text), True,
                       (marked[0], lambda: [None] * len(marked[0])) if marked else None)
    return Written(address, node["path"], None, LINE, text, lines, True, marked)


def _title(read: Read, node: dict[str, Any], body: str | None, gone: bool) -> Iterator[Written]:
    """The title of a card, or one that its root's text does not hold as it is."""
    root = read.roots_of[node["address"]]
    title = read.titled(node, read.cuts.get(root, []))
    if not title or body is not None and title in body:
        return
    words = read.titled(node, read.marked[root]) if read.marked.get(root) else None

    def lines(text: str) -> Callable[[], list[int | None]]:
        return lambda: [None if gone else node["line"]] * len(text)

    yield Written(root, None if gone else node["path"], "title" if gone else None, HISTORY if gone else LINE, title,
                  lines(title), body is not None, (words, lines(words)) if words is not None else None)


def _entry(line: dict[str, Any], node: dict[str, Any], body: str, paths: set[str]) -> Iterator[Written]:
    address = line["address"]
    header = node.get("table_header") if line.get("table_header") else None
    if header:
        yield at_lines(address, node["path"], LINE, header["text"], header["lines"][0]) if header.get("lines") else \
            at_field(address, "table_header", HISTORY, header["text"])
    resolve = line.get("resolve") or {}
    if resolve.get("reason"):
        yield at_field(address, "reason", HISTORY, resolve["reason"])
    for ended in line.get("ended") or ():
        yield at_field(address, "ended", HISTORY, ended["name"])
    if line.get("path") and line["path"] not in paths:
        paths.add(line["path"])
        yield at_field(address, "path", NAME, line["path"])
    names = line.get("names") or []
    for name in names:
        if name not in body:
            yield at_field(address, "names", NAME, name)
    if resolve.get("row") and resolve["row"] not in body and resolve["row"] not in names:
        yield at_field(address, "row", NAME, resolve["row"])
    for text in dict.fromkeys(_texts(resolve.get("error"))):
        yield at_field(address, "resolve", NAME, text)
    if line.get("declaration"):
        yield at_lines(None, REGISTRIES_FILE, CONFIGURATION, _less(line["declaration"]["text"], names),
                       node_lines(line, node))


def node_lines(line: dict[str, Any], node: dict[str, Any]) -> int:
    return (line["declaration"].get("lines") or [node["line"]])[0]


def _less(text: str, names: list[str]) -> str:
    """The lines that declare an Entry's names, without the names, each read as the Entry's own."""
    for name in names:
        text = text.replace(f'"{name}"', '""')
    return text


def _texts(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _texts(item)


# -- the places ----------------------------------------------------------------------------------------------------

def residue(read: Read) -> list[Residue]:
    """Each place where a withheld thing stands: the paths under every policy; the words under `redact`, and under
    `block` in the strings that stand in no root's text. A withheld node is listed once a line."""
    own = read.graph["scope"]
    files = Gate(place_things(read), own)
    words = Gate(word_things(read) if read.dangling in ("redact", "block") else (), own)
    found: dict[Any, Residue] = {}
    for written in strings(read):
        reads_words = read.dangling == "redact" or not written.in_text
        if written.words is None or not reads_words:
            hits = standing([files, words] if reads_words else [files], written.text, written.lines)
        else:
            hits = _longest(standing([files], written.text, written.lines), standing([words], *written.words))
        for (line, node), thing in sorted(hits.items(), key=lambda hit: (hit[0][0] or 0, hit[1].said, hit[0][1])):
            place = (written.path, line, node) if line is not None else (written.root, written.field, node)
            found.setdefault(place, Residue(written.root, written.path, line, thing.said, written.group, written.field))
    return [*found.values()]


def _longest(first: dict[Any, Thing], second: dict[Any, Thing]) -> dict[Any, Thing]:
    return {place: max((held[place] for held in (first, second) if place in held), key=lambda thing: len(thing.said))
            for place in {**first, **second}}


def ordered(places: Iterable[Residue]) -> list[Residue]:
    return sorted(places, key=lambda place: GROUPS.index(place.group))

