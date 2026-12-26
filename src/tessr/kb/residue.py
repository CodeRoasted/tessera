"""Where the residue gate reads (ADR-30.2.5): every string of a view's file that a document, a Ledger, the configuration
or the policy file wrote, and the places where a withheld thing stands in one, in four groups by what to do about them."""

from __future__ import annotations

import posixpath
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Any

from .edits import MARKER, Edit, applied
from .gate import Gate, Joined, Said, Thing, longest
from .policy import View
from .withheld import Withheld, before_colon, file_node
from ..foundation.wire import REGISTRIES_FILE

TEXT, HISTORY, NAME, CONFIGURATION = GROUPS = ("text", "history", "name", "configuration")
"""The kinds of place, in the order they are listed: a line of a file the tree holds; what nobody can rewrite; the name of
a shown thing; the configuration and the policy file."""


@dataclass(frozen=True)
class Residue:
    """A withheld thing standing in the file where no cut reaches it (ADR-30.2.5): the shown `root` it stands in, None
    for the configuration's and the policy file's; its file and `line`, or the `field` that has no line, `path` for a
    shown file's path, which `path` then holds whole; `literal`, the
    thing as the repository writes it, or a title that a cut stands in and that cannot be cut; and the `group` it is
    listed under."""

    root: str | None
    path: str | None
    line: int | None
    field: str | None
    literal: str
    group: str


@dataclass(frozen=True)
class Read:
    """The view as the gate reads it: what it withholds, and the lines of its file; each root's bytes; the edits the view
    makes in each, and of those the ones a path is read after, `cuts`, which write over no Address and no name; the title
    of a node with the edits given made in it, and the line it stands on; and the roots whose text is served."""

    withheld: Withheld
    view: View
    nodes: list[dict[str, Any]]
    registries: list[dict[str, Any]]
    source: Callable[[str], bytes]
    edits: dict[str, list[Edit]]
    cuts: dict[str, list[Edit]]
    titled: Callable[[dict[str, Any], list[Edit]], str | None]
    title_line: Callable[[dict[str, Any]], int]
    served: frozenset[str]


@dataclass(frozen=True)
class Written:
    """A string of the file: the root it is of; its file and the line of its first character, or its `field`; its
    group; as it is read for a word, and for a path; whether a Citation in it is listed, `cited`; the line of each
    character of either reading, from one where a string has none; and, for a declared name or a row's key, `written`, the
    file and the line that write it, and all the names and the key that line writes."""

    root: str | None
    path: str | None
    field: str | None
    group: str
    words: str
    paths: str
    cited: bool = False
    first: int = 1
    made: tuple[bytes, list[Edit], list[Edit]] | None = None
    written: tuple[str | None, int, tuple[str, ...]] | None = None

    def lines(self, paths: bool) -> list[int]:
        """The line of each character: those an edit wrote are of the line it starts on. A path may hold a byte that is no
        UTF-8."""
        source, words, cuts = self.made or ((self.paths if paths else self.words).encode("utf-8", "surrogatepass"), [], [])
        out: list[int] = []
        line, at = self.first, 0
        for edit in [*(cuts if paths else words), Edit(len(source), len(source), b"")]:
            for piece in source[at:edit.start].decode("utf-8", "surrogatepass").splitlines(True) if edit.start > at else ():
                out += [line] * len(piece)
                line += piece.endswith("\n")
            out += [line] * len(edit.new.decode("utf-8"))
            line += source.count(b"\n", edit.start, edit.end)
            at = edit.end
        return out


def parted(edits: list[Edit]) -> list[Edit]:
    """The edits as the gate reads them: the marker the format writes parts two words and is none, where one that an
    author wrote is a word."""
    return [replace(edit, new=edit.new.replace(MARKER, b"\0")) for edit in edits]


def at_field(root: str | None, field: str, group: str, text: str) -> Written:
    return Written(root, None, field, group, text, text)


# -- the strings read ----------------------------------------------------------------------------------------------

OF_A_ROW = ("names", "row")
"""The strings of a root's line that its row in the text writes, and that no edit of that row renames."""
HISTORIES = ("reason", "ended")
"""The strings of a root's line that nobody can rewrite; every other that has no line names a shown thing."""
OF_THE_FORMAT = frozenset({
    "address", "registry", "kind", "parent", "state", "text_from", "removed_by", "id", "code", "restored_from",
    "prefix", "former", "storage", "lifetime", "form", "on", "at", "scope", "shape", "headings", "cite_policy", "value",
    "cites", "ledger"})
"""The keys whose strings the format writes, or says elsewhere: an Address and its prefixes, a state, a kind, a code, a
commit, a word of the configuration's own grammar; and a shown Registry's key, read once as that Registry's."""
ELSEWHERE = frozenset({"title", "names", "declaration", "table_header", "superseded_by", "equal_titles", "fields"})
"""The keys of a root's line that `strings` reads for themselves, and the copies of what the same file says: another
node's title, and a field's value, whose words follow one another in the text as they do in it. Its `resolve` copies its
path too."""
KEYED = {"path": "storage.path", "file_name": "storage.file_name", "sections": "shape.sections",
         "fields": "shape.fields", "forms": "document.labels"}
"""Where `.tessera/registries.toml` declares what the graph gives of a Registry under another key."""


def leaves(value: Any, key: str, but: frozenset[str] = OF_THE_FORMAT,
           keyed: dict[str, str] = KEYED) -> Iterator[tuple[str, str]]:
    """Each string of `value`, with its dotted key below `key`, a key of `keyed` written as it says."""
    if isinstance(value, str):
        yield key, value
    elif isinstance(value, dict):
        for name, item in value.items():
            if name not in but:
                yield from leaves(item, f"{key}.{keyed.get(name, name)}", but, keyed)
    elif isinstance(value, list):
        for item in value:
            yield from leaves(item, key, but, keyed)


def strings(read: Read) -> Iterator[Written]:
    """Every string the gate reads, in the file's order."""
    graph, roots_of = read.withheld.graph, read.withheld.roots_of
    by_address = {node["address"]: node for node in graph["nodes"]}
    declared = {item["address"]: item["declaration"]["lines"][0] for item in graph["names"]
                if item.get("declaration")}
    paths: set[str] = set()
    for line in read.nodes:
        address = line["address"]
        node, root = by_address[address], roots_of[address]
        gone = by_address[root].get("text_from") is not None
        if address in read.served:
            yield _body(read, node, gone)
        yield from _title(read, node, root in read.served and not gone, gone)
        if node["parent"] is None:
            yield from _root(line, node, paths, declared)
    for kind in read.registries:
        key, keyed = ("global", {**KEYED, "path": "files"}) if kind.get("global") else \
            (f"registries.{kind['registry']}", KEYED)
        yield at_field(None, "global.key" if kind.get("global") else key, CONFIGURATION, kind["registry"])
        for name in ("title", "path", "forms", "declared"):
            for field, text in leaves(kind.get(name), f"{key}.{keyed.get(name, name)}"):
                yield at_field(None, field.replace(".declared.", "."), CONFIGURATION, text)
    view = f"views.{read.view.name}"
    for field, texts in (("project.name", [graph["project"]]), ("project.scope", [graph["scope"]]),
                         (view, [read.view.name]), (f"{view}.repository", [read.view.repository]),
                         (f"{view}.open", read.view.open)):
        yield from (at_field(None, field, CONFIGURATION, text) for text in texts if text)


def _body(read: Read, node: dict[str, Any], gone: bool) -> Written:
    address = node["address"]
    source, edits, cuts = read.source(address), *(parted(made.get(address, [])) for made in (read.edits, read.cuts))
    words, paths = (applied(source, made)[0].decode("utf-8") for made in (edits, cuts))
    return Written(address, None if gone else node["path"], "text" if gone else None, HISTORY if gone else TEXT, words,
                   paths, not gone, node["line"] or 1, (source, edits, cuts))


def _title(read: Read, node: dict[str, Any], cited: bool, gone: bool) -> Iterator[Written]:
    """The title of a node, whatever its root's text holds: a longer word there may hold one of its own."""
    root = read.withheld.roots_of[node["address"]]
    words, paths = (read.titled(node, parted(made.get(root, []))) for made in (read.edits, read.cuts))
    if words:
        yield Written(root, None if gone else node["path"], "title" if gone else None, HISTORY if gone else TEXT, words,
                      paths or "", cited, read.title_line(node))


def _root(line: dict[str, Any], node: dict[str, Any], paths: set[str], declared: dict[str, int]) -> Iterator[Written]:
    """What a root's line writes beside its text and its title, each path once."""
    address = line["address"]
    if line.get("table_header"):
        header = node["table_header"]
        yield Written(address, node["path"], None, TEXT, header["text"], header["text"], first=header["lines"][0])
    if line.get("declaration"):
        text = line["declaration"]["text"]
        yield Written(None, REGISTRIES_FILE, None, CONFIGURATION, text, text, first=declared[address])
    if (path := line.get("path")) and path not in paths:
        paths.add(path)
        yield Written(address, path, "path", NAME, path, path)
    said = [("names", name) for name in line.get("names") or ()]
    for name, value in line.items():
        if name not in ELSEWHERE | OF_THE_FORMAT | {"path"}:
            said += ((field.removeprefix("resolve."), text) for field, text in
                     leaves(value, name, OF_THE_FORMAT | {"superseded_by", "path"}, {}))
    row = tuple(text for field, text in said if field in OF_A_ROW)
    for field, text in dict.fromkeys(said):
        if field == "row" and ("names", text) in said:
            continue
        yield Written(address, None, field, HISTORY if field.partition(".")[0] in HISTORIES else NAME, text, text,
                      written=(node["path"], node["line"], row) if field in OF_A_ROW else None)


# -- the places ----------------------------------------------------------------------------------------------------

def residue(read: Read) -> tuple[list[Residue], list[dict[str, Any]]]:
    """Each place where a withheld thing stands: the paths under every policy; the words under `redact`, and under
    `block` where no Citation is listed. A withheld node is listed once a line, or once a field. Then, under `redact`,
    each withheld Address that stands in the served text with a letter joined to it, and each withheld title whose words
    do, on lines where nothing of its node does, with its count of them; the part of such a title before its first `:`; and, under every policy, each withheld file that a
    shown one's name equals but for what parts its words."""
    dangling, withheld = read.view.dangling, read.withheld
    scope = withheld.graph["scope"]
    places = Gate(withheld.places(), scope, withheld.anchors)
    words = Gate(withheld.words() if dangling in ("redact", "block") else (), scope, withheld.anchors)
    seen = Gate(withheld.seen() if dangling == "redact" else (), scope, withheld.anchors)
    found: dict[Any, Thing] = {}
    where: dict[Any, tuple[Written, int]] = {}
    parts = Gate(withheld.parts() if dangling == "redact" else (), scope, withheld.anchors)
    alike = Gate(withheld.alike(), scope, withheld.anchors)
    files: dict[str, set[str]] = {}
    for path, roots in withheld.files_held().items():
        files.setdefault(posixpath.basename(path), set()).add(file_node(path, roots))
    joined = Joined(withheld.addresses() if dangling == "redact" else (), withheld.prefixes, scope)
    named: set[Any] = set()
    body: Written | None = None
    lines: Counter[tuple[str | None, str | None, str | None]] = Counter()
    for written in strings(read):
        paths = Said(written.paths, lambda: written.lines(True))
        said = paths if written.words == written.paths else Said(written.words, lambda: written.lines(False))
        hits = places.standing(paths)
        if dangling == "redact" or not written.cited:
            for place, thing in words.standing(said).items():
                longest(hits, place, thing)
        for (line, node), thing in sorted(hits.items(), key=lambda hit: (hit[0][0], hit[1].said, hit[0][1])):
            place = (written.root, written.field, node) if written.field else (written.path, line, node)
            longest(found, place, thing)
            where.setdefault(place, (written, line))
        if written.written is not None and hits:
            path, first, texts = written.written
            rest = [less(text, texts) for text in (body.paths, body.words)] \
                if body is not None and body.root == written.root else []
            beside = {node for gate, text in zip((places, words), rest)
                      for _, node in gate.standing(Said(text, lambda: [1] * len(text)))}
            named |= {(path, first, node) for _, node in hits if node not in beside}
        if written.made is not None:
            body = written
            lines.update((node, None, None) for line, node in joined.standing(said) if (line, node) not in hits)
            lines.update((node, thing.said, None) for (line, node), thing in seen.standing(said).items()
                         if (line, node) not in hits)
            stands = parts.standing(said)
            lines.update((node, thing.said, None) for (line, node), thing in stands.items()
                         if not node.endswith(":") and (line, f"{node}:") not in stands)
            lines.update((None, None, name) for line, name in alike.standing(paths)
                         if not any((line, node) in hits for node in files.get(name, ())))
    listed = [Residue(written.root, written.path, None if written.field else line, written.field, found[place].said,
                      written.group) for place, (written, line) in where.items() if place not in named]
    titles = dict(withheld.withheld_titles())
    order = [(address, title, None) for address, _ in withheld.addresses()
             for title in dict.fromkeys((None, titles.get(address), before_colon(titles.get(address) or "")))]
    return ordered(listed), [{"address": address, "title": title, "file": name, "lines": lines[address, title, name]}
                             for address, title, name in [*order, *((None, None, name) for name in sorted(
                                 name for _, _, name in lines if name is not None))]
                             if (address, title, name) in lines]


def less(text: str, names: tuple[str, ...]) -> str:
    """The first line of a row's text without the names and the key it writes, each once, the longest first."""
    line = text.partition("\n")[0]
    for name in sorted(names, key=len, reverse=True):
        line = line.replace(name, "\0", 1)
    return line


def ordered(places: Iterable[Residue]) -> list[Residue]:
    return sorted(places, key=lambda place: GROUPS.index(place.group))
