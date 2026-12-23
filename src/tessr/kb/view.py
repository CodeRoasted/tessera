"""One view cut from one graph (ADR-30.2.3 to 2.5): the nodes it shows, each shown root's text as the view serves it,
the citations it keeps, and every Citation that leaves it.

A node is shown when the view selects it. A withheld section is cut from its root's text, its heading included, and
replaced by one line, `[withheld]`. A Citation in shown text whose target is not shown leaves the view and meets the
view's `dangling` policy; a foreign one stays open when `open` names its scope and its verdict is `verified` or
`unverified`, or when `open` names its scope and the view declares `foreign_broken = "mark"` for one `check` refuses,
whatever `dangling` says. A root's cuts are applied from its last byte to its first, and every `within` of its sections and kept
citations is recomputed from the cut list. A root that holds a cut serves no source coordinate, `lines`, `bytes` or
`range`, since beside the served offsets they give each cut's length (ADR-30.2.5, amended on 2026-12-13); every other
node keeps the source file's.

The four policies (ADR-30.2.5): `block` writes nothing; `remove` keeps an Address or a name as written, a link its
text, and drops every edge; `allow` keeps the text and every edge, and shows each withheld Entry a kept Citation names
as a card; `redact` writes the marker in place of each Address, name and foreign Citation, keeps a link's text, and
drops every edge. Under `redact`, a token of the Citation grammar naming a withheld node that no cut reaches, in a
code span or a code block, is a residue the export refuses."""

from __future__ import annotations

import bisect
import html
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote, urlsplit

from ..foundation.wire import ledger_digest
from .container import KEYS
from .policy import STATES_CARDED, Selection

MARKER = b"[withheld]"
"""The one marker (ADR-30.2.4): the same bytes at every place it stands, never numbered, never derived from what it
replaces, holding no line ending."""
REFUSED = "refused"
"""The verdict `check` gives a foreign Citation it refuses (ADR-33.2.4)."""
NO_TARGET = "targets that are no Entry"
"""The group of a local Citation that names no node (ADR-30.2.8, amended on 2026-12-13): a link to a file that is no
Entry's document, or an Address `check` refuses."""
COUNTED = ("released", "removed", "retired")
"""The states `kinds` counts by name; every other state of a number counts as `active`."""


@dataclass(frozen=True)
class Edit:
    """Bytes `[start, end)` of a root's text replaced by `new`."""

    start: int
    end: int
    new: bytes


@dataclass(frozen=True)
class Leaving:
    """A Citation that leaves the view: `kind` (`address`, `link`, `name` or `superseded_by`), its source node, the
    file and line where it is written, its span, and its target's group (a Registry key or a scope, `scope` telling
    which) and Address, `None` when it names no node."""

    kind: str
    source: str
    root: str
    path: str | None
    line: int | None
    span: str
    group: str
    scope: bool
    target: str | None


@dataclass(frozen=True)
class Residue:
    """What a view withholds standing in shown text where no cut reaches it (ADR-30.2.5's residue gate): a destination
    no Citation covers that names a withheld root's file or its folder (`residue`), a title a cut stands in whose words
    its heading line does not hold, so that it cannot be cut, or under `redact` a token naming a withheld node; the
    shown root, its file, the line in that file, and the literal. A token in a member other than `text.md` names the
    member in place of the root, and no file."""

    root: str
    path: str | None
    line: int
    literal: str


@dataclass
class Cut:
    """The view of one graph: `nodes` and `citations`, the lines of the file in the graph's order; `text`, `text.md`:
    every shown root's served text after its header line (`joined`); `leaving`, every Citation that leaves the view in
    the graph's order; `open`, the count of open citations per foreign scope; `withholds`, whether anything of the graph
    is not in the file as the graph gives it; `registries` and `scopes`, the manifest's and the stamp's, each Registry
    holding its Ledger head `ledger` while the file withholds nothing and `null` while it withholds, since a head moves
    with a Ledger act on a withheld Entry; `shown`, the entries and sections shown per Registry key; `ledger_digest`,
    the stamp's: the graph's when the file withholds nothing, else the digest of the shown registries' Ledger heads
    alone, so a mint in a withheld Registry changes no byte; `tokens`, under `redact`, the pattern of every token naming
    a withheld node (`withheld_tokens`), which no member may hold."""

    nodes: list[dict[str, Any]] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    text: bytes = b""
    leaving: list[Leaving] = field(default_factory=list)
    tokens: re.Pattern[str] | None = None
    open: Counter = field(default_factory=Counter)
    withholds: bool = False
    registries: list[dict[str, Any]] = field(default_factory=list)
    scopes: dict[str, Any] = field(default_factory=dict)
    shown: dict[str, Counter] = field(default_factory=dict)
    ledger_digest: str = ""
    residue: list[Residue] = field(default_factory=list)


def line_end(text: bytes, at: int) -> int:
    """The offset just past the line ending at or after `at`, or the text's end."""
    found = text.find(b"\n", at)
    return len(text) if found < 0 else found + 1


def link_edits(text: bytes, within: list[int], destination: list[int]) -> list[Edit]:
    """What leaves of a markdown link when its destination goes: a reference definition is cut, its line ending
    included, from its line's first byte; an inline link or an image keeps its link text, or its alternative text, and
    loses the brackets around it and its destination."""
    start, end = within
    head = text[start:destination[0]]
    if head.rstrip().endswith(b"]:"):
        return [Edit(text.rfind(b"\n", 0, start) + 1, line_end(text, end), b"")]
    opening = 2 if head.startswith(b"![") else 1
    closing = head.rfind(b"](")
    return [Edit(start, start + opening, b""), Edit(start + closing, end, b"")]


def applied(text: bytes, edits: list[Edit]) -> tuple[bytes, list[Edit]]:
    """The text with `edits` applied, from its last byte to its first, and the edits kept, sorted: an edit inside
    another goes with it (a Citation inside a cut reference definition). The graph's spans nest or stand apart, so
    two edits that overlap otherwise are a defect of the graph, never an input to serve."""
    kept: list[Edit] = []
    for edit in sorted(edits, key=lambda edit: (edit.start, -edit.end)):
        if kept and kept[-1].start <= edit.start and edit.end <= kept[-1].end:
            continue
        if kept and edit.start < kept[-1].end:
            raise RuntimeError(f"two cuts of one root overlap, [{kept[-1].start}, {kept[-1].end}) and "
                               f"[{edit.start}, {edit.end}): the graph's spans neither nest nor stand apart")
        kept.append(edit)
    served = bytearray(text)
    for edit in reversed(kept):
        served[edit.start:edit.end] = edit.new
    return bytes(served), kept


class Offsets:
    """Positions in a root's text moved into its served text by the edits kept on it, sorted and apart: a position
    moves by every edit that ends at or before it. So a range's end standing at a cut's end, a section whose last
    subsection is cut, takes the cut in; a range starting where a cut ends starts after it. `served`, the text they
    serve."""

    def __init__(self, edits: list[Edit], served: bytes):
        self.edits = edits
        self.served = served
        self.ends = [edit.end for edit in edits]
        self.shifts = [0]
        for edit in edits:
            self.shifts.append(self.shifts[-1] + len(edit.new) - (edit.end - edit.start))

    def touched(self, start: int, end: int) -> bool:
        """Whether `[start, end)` meets the bytes of an edit."""
        return any(edit.start < end and start < edit.end for edit in self.edits)

    def at(self, position: int) -> int:
        return position + self.shifts[bisect.bisect_right(self.ends, position)]

    def range(self, within: list[int]) -> list[int]:
        return [self.at(within[0]), self.at(within[1])]


CARD_KEYS = ("address", "registry", "kind", "parent", "title", "state")
"""What a card `allow` keeps tells of a withheld Entry (ADR-30.2.5): its Address, Registry, kind and state, and its title,
which a Citation of it shows."""
CARD = {"path": None, "line": None, "resolve": None, "text_bytes": 0, "whole": False}
"""What a card holds of the rest: no path, line, `resolve` or text; its place in `text.md`, `text_at` and `line_at`,
null as every root's with no text there (`joined`)."""
COMPUTED = ("text_bytes", "text_at", "line_at", "whole")
"""A node line's keys the exporter computes; every other declared key it copies from the graph's node."""
NODE_KEYS = tuple(key for key in KEYS["node"] if key not in COMPUTED)
RESOLVE_KEYS = tuple(KEYS["resolve"])
ERROR_KEYS = tuple(KEYS["resolve.error"])
"""A refused `resolve`'s keys the file keeps: never `suggestions`, each an Address and a title."""
CITATION_KEYS = tuple(KEYS["citation"])
KIND_KEYS = tuple(KEYS["registry"])
FIELD_KEYS = tuple(KEYS["field"])
SCOPE_KEYS = tuple(KEYS["stamp.scope"])


def known(item: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: item[key] for key in keys if key in item}


def resolved(answer: Any, root_cut: bool, withholds: bool, history: bool) -> Any:
    """A node's `resolve` as the file holds it (ADR-30.2.5): its known keys; a refusal without its suggestions; no
    `lines` or `bytes` in a root that holds a cut; no `followed_from` while the file withholds anything; no `reason`
    on a card."""
    if not isinstance(answer, dict):
        return answer
    held = known(answer, RESOLVE_KEYS)
    if isinstance(held.get("error"), dict):
        held["error"] = known(held["error"], ERROR_KEYS)
    if root_cut:
        held.update({key: None for key in ("lines", "bytes") if key in held})
    if withholds:
        held.pop("followed_from", None)
    if not history:
        held.pop("reason", None)
    return held


def declared_in(kind: dict[str, Any], shown_kinds: set[str]) -> dict[str, Any]:
    """A shown Registry's `declared` under a view that withholds (ADR-30.2.3): the graph's, each field's `cites` cut
    to the keys of the registries the view shows a node of; nothing for a graph that states none."""
    if "declared" not in kind:
        return {}
    declared = kind["declared"]
    return {"declared": {**declared, "fields": [{**rule, "cites": [key for key in rule["cites"] if key in shown_kinds]}
                                                for rule in declared["fields"]]}}


def cut(graph: dict[str, Any], selection: Selection) -> Cut:
    view = selection.view
    nodes = graph["nodes"]
    named_entries = {item["address"]: item for item in graph["names"]}
    by_address = {node["address"]: node for node in nodes}
    carded = {node["address"] for node in nodes if node["parent"] is None and not view.history
              and node["state"] in STATES_CARDED and selection.selects(node)}
    roots_of: dict[str, str] = {}
    for node in nodes:
        roots_of[node["address"]] = node["address"] if node["parent"] is None else roots_of[node["parent"]]
    shown = {node["address"] for node in nodes if selection.selects(node)
             and (node["parent"] is None or roots_of[node["address"]] not in carded)}
    own = graph["scope"]
    result = Cut()
    for node in nodes:
        if node["address"] in shown:
            result.shown.setdefault(node["registry"], Counter())["entries" if node["parent"] is None else "sections"] += 1

    def leaving(kind: str, citation: dict[str, Any] | None, holder: dict[str, Any], target: str | None,
                span: str) -> None:
        foreign = citation is not None and citation["scope"] != own
        group = citation["scope"] if foreign else by_address[target]["registry"] if target in by_address else NO_TARGET
        root = by_address[roots_of[holder["address"]]]
        result.leaving.append(Leaving(kind, holder["address"], root["address"], root["path"],
                                      citation["range"]["line"] if citation else holder["line"], span, group, foreign,
                                      target))

    kept_citations: dict[int, dict[str, Any]] = {}
    edits: dict[str, list[Edit]] = {}
    cards: set[str] = set()
    for index, citation in enumerate(graph["citations"]):
        if citation["node"] not in shown or citation["root"] in carded:
            continue
        holder = by_address[citation["node"]]
        target = citation["to"]
        if by_url(citation, by_address[citation["root"]]["text"].encode("utf-8")):
            if target in shown:
                kept_citations[index] = citation
            continue
        if citation["scope"] != own:
            if citation["scope"] in view.open and citation["verdict"] in ("verified", "unverified"):
                result.open[citation["scope"]] += 1
                kept_citations[index] = citation
                continue
            if citation["scope"] in view.open and view.foreign_broken == "mark" and citation["verdict"] == REFUSED:
                kept_citations[index] = citation
                continue
        elif target is not None and target in shown:
            kept_citations[index] = citation
            continue
        leaving(citation["kind"], citation, holder, target, citation["span"])
        if view.dangling == "allow":
            kept_citations[index] = citation
            if citation["scope"] == own and target in by_address:
                cards.add(roots_of[target])
        elif citation["kind"] == "link":
            root_text = by_address[citation["root"]]["text"].encode("utf-8")
            edits.setdefault(citation["root"], []).extend(link_edits(root_text, citation["within"],
                                                                     citation["destination"]))
        elif view.dangling == "redact":
            edits.setdefault(citation["root"], []).append(Edit(*citation["within"], MARKER))

    def hops(field_value: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        """A successor list cut before its first withheld hop; whole under `allow`, each withheld hop a card."""
        if not field_value or view.dangling == "allow":
            return field_value
        for at, hop in enumerate(field_value):
            if hop["address"] not in shown:
                return field_value[:at]
        return field_value

    for node in nodes:
        if node["address"] not in shown:
            continue
        for hop in node.get("superseded_by") or []:
            if hop["address"] not in shown:
                leaving("superseded_by", None, node, hop["address"], hop["address"])
                if view.dangling == "allow" and hop["address"] in by_address:
                    cards.add(roots_of[hop["address"]])
    cards -= shown

    for node in nodes:
        if node["parent"] is not None and node["address"] not in shown and node["parent"] in shown:
            written = node_bytes(by_address, roots_of, node)
            ending = b"\r\n" if written.endswith(b"\r\n") else b"\n" if written.endswith(b"\n") else b""
            edits.setdefault(roots_of[node["address"]], []).append(Edit(*node["within"], MARKER + ending))

    texts: dict[str, bytes] = {}
    offsets: dict[str, Offsets] = {}
    for node in nodes:
        if node["address"] in shown and node["parent"] is None and node["address"] not in carded and "text" in node:
            texts[node["address"]], kept = applied(node["text"].encode("utf-8"), edits.get(node["address"], []))
            offsets[node["address"]] = Offsets(kept, texts[node["address"]])

    for index, citation in enumerate(graph["citations"]):
        if index not in kept_citations:
            continue
        moved = offsets.get(citation["root"])
        if moved is None or moved.touched(*citation["within"]):
            continue
        line = known(citation, CITATION_KEYS)
        line["within"] = moved.range(citation["within"])
        if "destination" in line:
            line["destination"] = moved.range(citation["destination"])
        if moved.edits:
            line["range"] = None
        result.citations.append(line)

    result.withholds = (len(shown) != len(nodes) or bool(carded)
                        or any(offset.edits for offset in offsets.values())
                        or len(result.citations) != len(graph["citations"]))
    for node in nodes:
        address = node["address"]
        if address in cards:
            result.nodes.append({**known(node, CARD_KEYS), **CARD})
            continue
        if address not in shown:
            continue
        root = roots_of[address]
        root_cut = bool(offsets[root].edits) if root in offsets else False
        line = known(node, NODE_KEYS)
        if address in carded:
            line.pop("text_from", None)
        if node["parent"] is None:
            served = texts.get(address, b"")
            line["text_bytes"] = len(served)
            line["whole"] = address not in carded and not root_cut
        else:
            moved = offsets[root]
            line["within"] = moved.range(node["within"])
            line["whole"] = not moved.touched(*node["within"])
        line["resolve"] = resolved(line.get("resolve"), root_cut, result.withholds, view.history)
        if "equal_titles" in line:
            line["equal_titles"] = [item for item in line["equal_titles"] if item["address"] in shown]
        if "superseded_by" in line:
            line["superseded_by"] = hops(line["superseded_by"])
        if isinstance(line["resolve"], dict) and "superseded_by" in line["resolve"]:
            line["resolve"]["superseded_by"] = hops(line["resolve"]["superseded_by"])
        if result.withholds and "outside_citers" in line:
            line["outside_citers"] = None
        if "fields" in line:
            moved = offsets.get(root)
            line["fields"] = [] if moved is None else [
                {**known(item, FIELD_KEYS), "within": moved.range(item["within"])} for item in node["fields"]
                if item["node"] in shown and not moved.touched(*item["within"])]
        if address in named_entries:
            line["names"], line["ended"] = named_entries[address]["names"], named_entries[address]["ended"]
            if "declaration" in named_entries[address]:
                line["declaration"] = named_entries[address]["declaration"]
        result.nodes.append(line)
    result.residue = residue(graph, shown, roots_of, carded)
    if view.dangling == "redact":
        result.tokens = withheld_tokens(graph, shown)
        for root, moved in offsets.items():
            result.residue += served_residue(by_address[root], moved, result.tokens)
    for line in result.nodes:
        root = roots_of[line["address"]]
        if root in offsets:
            title, located = served_title(by_address[line["address"]], line, offsets[root], by_address[root])
            if located:
                line["title"] = title
            else:
                node = by_address[line["address"]]
                result.residue.append(Residue(root, by_address[root]["path"], node["line"], title))
    result.text = joined(result.nodes, texts)

    roots = [node for node in nodes if node["parent"] is None and node["address"] in shown]
    shown_kinds = {node["registry"] for node in nodes if node["address"] in shown}
    for kind in graph["kinds"]:
        if not result.withholds:
            result.registries.append(known(kind, KIND_KEYS))
            continue
        counted = Counter(node["state"] if node["state"] in COUNTED else "active"
                          for node in roots if node["registry"] == kind["registry"])
        if kind["registry"] in shown_kinds:
            result.registries.append({**known(kind, KIND_KEYS), "counter": None,
                                      "ledger": None if result.withholds else kind.get("ledger"),
                                      "counts": {state: counted[state] for state in ("active", *COUNTED)},
                                      **declared_in(kind, shown_kinds)})
    named = {line["scope"] for line in result.citations if line["scope"] != own}
    result.scopes = {scope: known(coordinate, SCOPE_KEYS) for scope, coordinate in graph["scopes"].items()
                     if scope in named}
    shown_keys = {kind["registry"] for kind in result.registries}
    result.ledger_digest = ledger_digest({kind["registry"]: kind.get("ledger") for kind in graph["kinds"]
                                          if kind["registry"] in shown_keys}) if result.withholds else \
        graph["ledger_digest"]
    return result


def heading(text: bytes, start: int) -> tuple[int, int] | None:
    """The `[start, end)` of the markdown heading line at or after `start` in a root's text, its line ending left out:
    a section's first line, a root's first line written with `#`; None when the node has no such line."""
    at = start
    while at < len(text):
        end = line_end(text, at)
        if text[at:end].lstrip(b" ").startswith(b"#"):
            return at, len(text[at:end].rstrip(b"\r\n")) + at
        if start != 0:
            return None
        at = end
    return None


def served_title(node: dict[str, Any], line: dict[str, Any], moved: Offsets,
                 root: dict[str, Any]) -> tuple[str | None, bool]:
    """A shown node's title as its served heading gives it (ADR-30.2.5), and whether it was located: the graph's,
    unless a cut stands in the heading line; then the served bytes of the title's own span in that line, so a link
    destination cut from a heading is cut from its title too, whatever stands before the title (its `#` marks, an
    Entry's id, a section's label) or after it (an anchor). A title whose words the heading line does not hold
    cannot be cut, and is answered unlocated, a residue the export refuses rather than serve the title stale."""
    source = root["text"].encode("utf-8")
    found = heading(source, node["within"][0] if node["parent"] is not None else 0)
    title = line.get("title")
    if found is None or not moved.touched(*found) or title is None:
        return title, True
    written = source[found[0]:found[1]]
    at = written.rfind(title.encode("utf-8"))
    if at < 0:
        return title, False
    start = found[0] + at
    served = moved.served[moved.at(start):moved.at(start + len(title.encode("utf-8")))]
    return served.decode("utf-8").strip(), True


def joined(nodes: list[dict[str, Any]], texts: dict[str, bytes]) -> bytes:
    """`text.md` (ADR-30.2.3, amended on 2026-12-13): each shown root's served text after one line
    `<!-- tessera: <Address> · <title> · <state> -->`, then a line ending when its text has none; each root's line
    given `text_at`, the byte its text starts at, and `line_at`, the line, both null for a root with no text here (a
    card)."""
    out = bytearray()
    lines = 1
    for line in nodes:
        if line["parent"] is not None:
            continue
        text = texts.get(line["address"])
        if text is None:
            line["text_at"] = line["line_at"] = None
            continue
        out += f"<!-- tessera: {line['address']} · {line.get('title') or ''} · {line['state']} -->\n".encode("utf-8")
        lines += 1
        line["text_at"], line["line_at"] = len(out), lines
        out += text
        lines += text.count(b"\n")
        if not text.endswith(b"\n"):
            out += b"\n"
            lines += 1
    return bytes(out)


URL = re.compile(rb"<?https?://")


def by_url(citation: dict[str, Any], text: bytes) -> bool:
    """Whether a graph's citation is an edge by a declared URL (ADR-draft-4ba790-1), whose destination `text`, its root's,
    holds: such a URL never leaves a view, and no cut covers it."""
    return citation["kind"] == "link" and URL.match(text, citation["destination"][0]) is not None


HREF = re.compile(rb"""(?<=[ \t\r\n])(?:href|src)[ \t\r\n]*=[ \t\r\n]*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""",
                  re.IGNORECASE)
"""A raw HTML `href` or `src` attribute, after the white space that parts it from the tag's name or another attribute,
and its value, quoted or not."""
FOLDER_FILE = "README.md"
"""The file a host shows for its folder: a link to the folder of a withheld Entry stored as one is a link to it."""


def destinations(text: bytes) -> list[tuple[int, int, str]]:
    """Each destination a root's text writes where the residue gate reads (ADR-30.2.5): every markdown link's, image's
    and reference definition's outside code, and every raw HTML `href` and `src` value; its byte span and the
    destination as it reads, an attribute's character references decoded. `documents` is imported here, so only an
    export that withholds a file loads its parser (ADR-19.2): no door starting does."""
    from ..documents.markdown import parse, written_links

    starts = [0]
    for line in text.split(b"\n")[:-1]:
        starts.append(starts[-1] + len(line) + 1)
    lines = text.decode("utf-8").split("\n")

    def at(line: int, column: int) -> int:
        return starts[line - 1] + len(lines[line - 1][:column].encode("utf-8"))

    found = [(at(link.destination_line, link.destination_start), at(link.destination_line, link.destination_end),
              link.destination) for link in written_links(parse(text))]
    for hit in HREF.finditer(text):
        group = next(index for index in (1, 2, 3) if hit.group(index) is not None)
        found.append((hit.start(group), hit.end(group), html.unescape(hit.group(group).decode("utf-8", "replace"))))
    return found


def names_withheld(source: str, destination: str, withheld: set[str]) -> bool:
    """Whether `destination`, written in the file `source`, names a path of `withheld` (each withheld root's file
    path, and the folder of each such file named `README.md`, a host showing it for the folder): resolved as a link is
    (`destinations.resolve`, which drops a trailing `/`); an `http(s)` URL, or one starting with `//`, when its decoded
    path ends, after a `/`, with one of them."""
    from ..documents.destinations import resolve

    if destination.startswith("//") or re.match(r"(?i)https?:", destination):
        path = unquote(urlsplit(destination).path, errors="replace").rstrip("/")
        return any(path.endswith("/" + named) for named in withheld)
    resolved = resolve(source, destination)
    return resolved is not None and resolved.path in withheld


def residue(graph: dict[str, Any], shown: set[str], roots_of: dict[str, str], carded: set[str]) -> list[Residue]:
    """Every place a shown root's text names a withheld root's file outside every Citation's bytes and every withheld
    section (ADR-30.2.5): a link `links.untracked` leaves unjudged, or a raw HTML `href` or `src`, which no Citation
    cuts, whose destination `names_withheld`. Nothing else in the text is read for a path, so the words of a file name
    in prose are no residue. A file holding a shown root too is no residue. Each place names the file line it stands on
    and the destination as written."""
    nodes = graph["nodes"]
    shown_paths = {node["path"] for node in nodes if node["address"] in shown and node.get("path")}
    withheld: set[str] = set()
    for node in nodes:
        path = node.get("path")
        if node["parent"] is None and path and node["address"] not in shown and path not in shown_paths:
            withheld.add(path)
            folder, _, name = path.rpartition("/")
            if name == FOLDER_FILE and folder:
                withheld.add(folder)
    if not withheld:
        return []
    covered: dict[str, list[tuple[int, int]]] = {}
    served = {node["address"]: node["text"].encode("utf-8") for node in nodes if "text" in node}
    for citation in graph["citations"]:
        if by_url(citation, served[citation["root"]]):
            continue
        covered.setdefault(citation["root"], []).append(tuple(citation["within"]))
    for node in nodes:
        if node["parent"] is not None and node["address"] not in shown:
            covered.setdefault(roots_of[node["address"]], []).append(tuple(node["within"]))
    places = []
    for node in nodes:
        if node["parent"] is not None or node["address"] not in shown or node["address"] in carded or "text" not in node:
            continue
        text = node["text"].encode("utf-8")
        spans = covered.get(node["address"], [])
        for start, end, destination in sorted(destinations(text)):
            if any(begin <= start and end <= stop for begin, stop in spans):
                continue
            if names_withheld(node["path"], destination, withheld):
                places.append(Residue(node["address"], node["path"],
                                      (node["line"] or 1) + text[:start].count(b"\n"), destination))
    return places


def withheld_tokens(graph: dict[str, Any], shown: set[str]) -> re.Pattern[str] | None:
    """The pattern of every token of the Citation grammar naming a node the view withholds (ADR-30.2.5's residue gate):
    each withheld Entry's Address, its number written with or without padding, at an Address's bounds, so `ADR-21` and
    `ADR-1` are no token of a withheld `ADR-2`, while `ADR-2.1` is; each withheld section's; and each
    name of a withheld Global entry, in its declared case, at a word's bounds. None when the view withholds no node."""
    numbers: dict[str, list[str]] = {}
    forms = []
    for node in graph["nodes"]:
        if node["address"] in shown:
            continue
        entry, dot, section = node["address"].partition(".")
        prefix, number = entry.rsplit("-", 1)
        if dot:
            forms.append(rf"{re.escape(prefix)}-0*{number}{re.escape(dot + section)}")
        else:
            numbers.setdefault(prefix, []).append(number)
    forms += [rf"{re.escape(prefix)}-0*(?:{'|'.join(found)})" for prefix, found in numbers.items()]
    addresses = [rf"(?<![\w-])(?:{'|'.join(forms)})(?!\w)"] if forms else []
    names = [re.escape(name) for item in graph["names"] if item["address"] not in shown for name in item["names"]]
    words = [rf"(?<!\w)(?:{'|'.join(sorted(names, key=len, reverse=True))})(?!\w)"] if names else []
    return re.compile("|".join(addresses + words)) if addresses or words else None


def named(text: bytes, tokens: re.Pattern[str] | None) -> list[tuple[int, int, str]]:
    """Each token of `tokens` in `text`, UTF-8: its byte span and the token."""
    if tokens is None:
        return []
    decoded = text.decode("utf-8")
    found = []
    for hit in tokens.finditer(decoded):
        start = len(decoded[:hit.start()].encode("utf-8"))
        found.append((start, start + len(hit.group().encode("utf-8")), hit.group()))
    return found


def served_residue(root: dict[str, Any], moved: Offsets, tokens: re.Pattern[str] | None) -> list[Residue]:
    """Each token of `tokens` standing in a shown root's text outside every edit kept on it, so in what the view
    serves, with the line of the root's file it stands on: a code span or a code block cites nothing, and no cut
    reaches what it holds."""
    text = root["text"].encode("utf-8")
    return [Residue(root["address"], root["path"], (root["line"] or 1) + text[:start].count(b"\n"), token)
            for start, end, token in named(text, tokens) if not moved.touched(start, end)]


def node_bytes(by_address: dict[str, dict[str, Any]], roots_of: dict[str, str], node: dict[str, Any]) -> bytes:
    """A section's bytes in its root's text."""
    start, end = node["within"]
    return by_address[roots_of[node["address"]]]["text"].encode("utf-8")[start:end]
