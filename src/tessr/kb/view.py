"""One view cut from one graph (ADR-30.2.3 to 2.5): the nodes it shows, each shown root's text as the view serves it,
the citations it keeps, and every Citation that leaves it.

A node is shown when the view selects it. A withheld section is cut from its root's text, its heading included, and
replaced by one line, `[withheld]`. A Citation in shown text whose target is not shown leaves the view and meets the
view's `dangling` policy; a foreign one stays open when `open` names its scope and its verdict is `verified` or
`unverified`, or when `open` names its scope and the view declares `foreign_broken = "mark"` for one `check` refuses,
whatever `dangling` says. A root's cuts are applied from its last byte to its first, and every `within` of its sections and kept
citations is recomputed from the cut list. A file that withholds anything serves no source coordinate, a node's
`line`, `lines` and `bytes` and a Citation's `range`, since a line counts what stands above it (ADR-30.2.5).

The four policies (ADR-30.2.5): `block` writes nothing; `remove` keeps an Address or a name as written, a link its
text, and drops every edge; `allow` keeps each Address and name with its edge, and shows each withheld Entry one names
as a card, and keeps the text of a link to a withheld file alone; `redact` writes the marker in place of each Address,
name, foreign Citation and link, and drops every edge. What no cut reaches is read by the residue gate
(`residue`)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from ..foundation.wire import ledger_digest
from .container import KEYS
from .edits import MARKER, Edit, Offsets, applied, link_edits
from .policy import STATES_CARDED, Selection
from .residue import TEXT, Read, Residue, ordered, residue
from .title import place, regions, titled
from .withheld import Withheld, served_folder

REFUSED = "refused"
"""The verdict `check` gives a foreign Citation it refuses (ADR-33.2.4)."""
NO_TARGET = "targets that are no Entry"
"""The group of a local Citation that names no node (ADR-30.2.8, amended on 2026-12-13): a link to a file that is no
Entry's document, or an Address `check` refuses."""
COUNTED = ("released", "removed", "retired")
"""The states `kinds` counts by name; every other state of a number counts as `active`."""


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


@dataclass
class Cut:
    """The view of one graph: `nodes` and `citations`, the lines of the file in the graph's order; `text`, `text.md`:
    every shown root's served text after its header line (`joined`); `leaving`, every Citation that leaves the view in
    the graph's order; `open`, the count of open citations per foreign scope; `withholds`, whether anything of the graph
    is not in the file as the graph gives it; `registries` and `scopes`, the manifest's and the stamp's, each Registry
    holding its Ledger head `ledger` while the file withholds nothing and `null` while it withholds, since a head moves
    with a Ledger act on a withheld Entry; `shown`, the entries and sections shown per Registry key; `ledger_digest`,
    the stamp's: the graph's when the file withholds nothing, else the digest of the shown registries' Ledger heads
    alone, so a mint in a withheld Registry changes no byte; `residue`, the places the export refuses; `unrefused`, the
    withheld titles, addresses and files its text may still show, each `{"address", "title", "file", "lines"}`."""

    nodes: list[dict[str, Any]] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    text: bytes = b""
    leaving: list[Leaving] = field(default_factory=list)
    open: Counter = field(default_factory=Counter)
    withholds: bool = False
    registries: list[dict[str, Any]] = field(default_factory=list)
    scopes: dict[str, Any] = field(default_factory=dict)
    shown: dict[str, Counter] = field(default_factory=dict)
    ledger_digest: str = ""
    residue: list[Residue] = field(default_factory=list)
    unrefused: list[dict[str, Any]] = field(default_factory=list)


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


PLACED = re.compile(r"(?::[0-9]+){1,2}\Z")
"""The line, and the column, a refusal's location ends with."""


def resolved(answer: Any, withholds: bool, history: bool) -> Any:
    """A node's `resolve` as the file holds it (ADR-30.2.5): its known keys; a refusal without its suggestions; while
    the file withholds anything, no `lines` nor `bytes`, no line in a refusal's `location`, and no former path or
    locator; no `reason` on a card."""
    if not isinstance(answer, dict):
        return answer
    held = known(answer, RESOLVE_KEYS)
    if isinstance(held.get("error"), dict):
        held["error"] = known(held["error"], ERROR_KEYS)
    if withholds:
        held.update({key: None for key in ("lines", "bytes") if key in held})
        for key in ("followed_from", "recorded_as"):
            held.pop(key, None)
        if "error" in held and "location" in held["error"]:
            held["error"]["location"] = PLACED.sub("", held["error"]["location"])
    if not history:
        held.pop("reason", None)
    return held


def names_withheld(source: str, destination: str, withheld: set[str]) -> bool:
    """Whether `destination`, written in the file `source`, resolves as a link does to a path of `withheld`: each
    withheld root's file, and the folder a host shows its `README.md` for."""
    from ..documents.destinations import resolve

    target = resolve(source, destination)
    return target is not None and target.path in withheld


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

    def kept(citation: dict[str, Any]) -> bool:
        """Whether a Citation in shown text stays: its target is shown, or its scope is open to it."""
        if citation["scope"] == own:
            return citation["to"] is not None and citation["to"] in shown
        return citation["scope"] in view.open and (citation["verdict"] in ("verified", "unverified") or
                                                   view.foreign_broken == "mark" and citation["verdict"] == REFUSED)

    sources: dict[str, bytes] = {}

    def source(root: str) -> bytes:
        if root not in sources:
            sources[root] = by_address[root]["text"].encode("utf-8")
        return sources[root]

    withheld = Withheld(graph, shown, roots_of, view.open, source)
    files = {place for path in withheld.files_held() for place in (path, served_folder(path)) if place}

    def cuts(citation: dict[str, Any]) -> list[Edit]:
        """What `dangling` makes in the text of a Citation that leaves the view: `block`, which refuses it, takes its
        bytes from what the gate reads; `redact` writes over it, a whole link included; the others leave an Address and a
        name, and a link its text; `allow` leaves a link to a file that is no Entry's document as it is."""
        over = [Edit(*citation["within"], MARKER)]
        if citation["kind"] != "link" or view.dangling == "block":
            return over if view.dangling in ("block", "redact") else []
        text = source(citation["root"])
        if view.dangling == "allow" and citation["to"] is None and not names_withheld(
                by_address[citation["root"]]["path"], text[slice(*citation["destination"])].decode("utf-8"), files):
            return []
        made = link_edits(text, citation["within"], citation["destination"])
        return over if view.dangling == "redact" and len(made) > 1 else made

    def names_entry(citation: dict[str, Any]) -> bool:
        return citation["scope"] == own and citation["to"] in by_address

    sections: dict[str, list[list[int]]] = {}
    for node in nodes:
        if node["parent"] is not None and node["parent"] == roots_of[node["address"]]:
            sections.setdefault(node["parent"], []).append(node["within"])
    heads: dict[str, list[tuple[int, int]]] = {}

    def in_title(citation: dict[str, Any]) -> bool:
        """Whether a Citation of a root the file shows no text of stands in its title; in what may be its heading, when
        its title is not found there."""
        root = citation["root"]
        if root not in heads:
            node, inner = by_address[root], sections.get(root, [])
            stands = place(node, source(root), inner)
            heads[root] = [] if node["title"] is None else [stands] if stands is not None else \
                [*regions(node, source(root), inner)]
        start, end = citation["within"]
        return any(start < stop and first < end for first, stop in heads[root])

    kept_citations: dict[int, dict[str, Any]] = {}
    cut_edits: dict[str, list[Edit]] = {}
    path_edits: dict[str, list[Edit]] = {}
    """The edits a path is read after: all but the ones `redact` writes over an Address or a name."""
    cards: set[str] = set()
    for index, citation in enumerate(graph["citations"]):
        root = citation["root"]
        if citation["node"] not in shown and root not in carded or root in carded and not in_title(citation):
            continue
        if kept(citation):
            if root not in carded:
                kept_citations[index] = citation
                if citation["scope"] != own and citation["verdict"] != REFUSED:
                    result.open[citation["scope"]] += 1
            continue
        leaving(citation["kind"], citation, by_address[root if root in carded else citation["node"]], citation["to"],
                citation["span"])
        made = cuts(citation)
        cut_edits.setdefault(root, []).extend(made)
        if citation["kind"] == "link" or view.dangling == "block":
            path_edits.setdefault(root, []).extend(made)
        if view.dangling == "allow" and not made:
            if root not in carded:
                kept_citations[index] = citation
            if names_entry(citation):
                cards.add(roots_of[citation["to"]])

    def hops(field_value: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        """A successor list cut before its first withheld hop, empty where it is the first; whole under `allow`, each
        withheld hop a card."""
        if not field_value:
            return field_value
        ends = len(field_value) if view.dangling == "allow" else \
            next((at for at, hop in enumerate(field_value) if hop["address"] not in shown), len(field_value))
        return copied(field_value[:ends])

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
            for made in (cut_edits, path_edits):
                made.setdefault(roots_of[node["address"]], []).append(Edit(*node["within"], MARKER + ending))

    if view.dangling == "allow":
        for citation in graph["citations"]:
            root = citation["root"]
            if root in cards and citation["kind"] == "link" and not kept(citation) and in_title(citation):
                for made in (cut_edits, path_edits):
                    made.setdefault(root, []).extend(cuts(citation))

    edits, before_marks = ({root: applied(source(root), found)[1] for root, found in made.items()}
                           for made in (cut_edits, path_edits))

    def title_with(node: dict[str, Any], made: list[Edit]) -> tuple[str | None, bool]:
        root = roots_of[node["address"]]
        return titled(node, source(root), sections.get(root, []), made) if made else (node["title"], True)

    def title_line(node: dict[str, Any]) -> int:
        """The line of its file the title of `node` stands on: the node's own, but in a text that starts above it."""
        stands = place(node, source(node["address"]), sections.get(node["address"], [])) \
            if node["parent"] is None and "text" in node else None
        return (node["line"] or 1) + (source(node["address"]).count(b"\n", 0, stands[0]) if stands else 0)

    texts: dict[str, bytes] = {}
    offsets: dict[str, Offsets] = {}
    for node in nodes:
        if node["address"] in shown and node["parent"] is None and node["address"] not in carded and "text" in node:
            texts[node["address"]], kept_edits = applied(source(node["address"]), edits.get(node["address"], []))
            offsets[node["address"]] = Offsets(kept_edits, texts[node["address"]])

    for index, citation in kept_citations.items():
        moved = offsets.get(citation["root"])
        if moved is None or moved.touched(*citation["within"]):
            continue
        line = known(citation, CITATION_KEYS)
        line["within"] = moved.range(citation["within"])
        if "destination" in line:
            line["destination"] = moved.range(citation["destination"])
        result.citations.append(line)

    titles: dict[str, str | None] = {}
    for node in nodes:
        address, root = node["address"], roots_of[node["address"]]
        if address not in shown and address not in cards:
            continue
        titles[address], served = title_with(node, edits.get(root, []))
        if not served and view.dangling != "block":
            result.residue.append(Residue(root, by_address[root]["path"], node["line"], None, node["title"], TEXT))

    def copied(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Items that copy the title of a node of the file, each with the title the file gives that node."""
        return [{**item, "title": titles[item["address"]]} if item["address"] in titles else item for item in items]

    result.withholds = (len(shown) != len(nodes) or bool(carded)
                        or any(offset.edits for offset in offsets.values())
                        or len(result.citations) != len(graph["citations"]))
    if result.withholds:
        for line in result.citations:
            line["range"] = None
    for node in nodes:
        address = node["address"]
        if address in cards:
            result.nodes.append({**known(node, CARD_KEYS), "title": titles[address], **CARD})
            continue
        if address not in shown:
            continue
        root = roots_of[address]
        line = known(node, NODE_KEYS)
        line["title"] = titles[address]
        if address in carded:
            line.pop("text_from", None)
        if node["parent"] is None:
            served = texts.get(address, b"")
            line["text_bytes"] = len(served)
            line["whole"] = address not in carded and not (root in offsets and offsets[root].edits)
        else:
            moved = offsets[root]
            line["within"] = moved.range(node["within"])
            line["whole"] = not moved.touched(*node["within"])
        line["resolve"] = resolved(line.get("resolve"), result.withholds, view.history)
        if "equal_titles" in line:
            line["equal_titles"] = copied([item for item in line["equal_titles"] if item["address"] in shown])
        for holder in (line, line["resolve"] if isinstance(line["resolve"], dict) else {}):
            if holder.get("superseded_by"):
                holder["superseded_by"] = hops(holder["superseded_by"])
                if not holder["superseded_by"]:
                    del holder["superseded_by"]
        if result.withholds:
            line.update({key: None for key in ("line", "outside_citers") if key in line})
            if line.get("table_header"):
                line["table_header"] = {**line["table_header"], "lines": None}
        if "fields" in line:
            moved = offsets.get(root)
            line["fields"] = [] if moved is None else [
                {**known(item, FIELD_KEYS), "within": moved.range(item["within"])} for item in node["fields"]
                if item["node"] in shown and not moved.touched(*item["within"])]
        if address in named_entries:
            named = named_entries[address]
            line["names"] = named["names"]
            line["ended"] = named["ended"] if view.history or not result.withholds else []
            if "declaration" in named:
                line["declaration"] = {**named["declaration"], "lines": None} if result.withholds else \
                    named["declaration"]
        result.nodes.append(line)
    result.text = joined(result.nodes, texts)

    roots = [node for node in nodes if node["parent"] is None and node["address"] in shown]
    shown_kinds = {node["registry"] for node in nodes if node["address"] in shown}
    shown_paths = {node["path"] for node in roots}

    def shown_files(kind: dict[str, Any]) -> str:
        """A Registry's `path`; the Global registry's, its files that hold a shown Entry (ADR-30.2.3)."""
        return ", ".join(path for path in kind["path"].split(", ") if path in shown_paths) if kind.get("global") else \
            kind["path"]

    for kind in graph["kinds"]:
        if not result.withholds:
            result.registries.append(known(kind, KIND_KEYS))
            continue
        counted = Counter(node["state"] if node["state"] in COUNTED else "active"
                          for node in roots if node["registry"] == kind["registry"])
        if kind["registry"] in shown_kinds:
            result.registries.append({**known(kind, KIND_KEYS), "counter": None,
                                      "ledger": None, "path": shown_files(kind),
                                      "counts": {state: counted[state] for state in ("active", *COUNTED)},
                                      **declared_in(kind, shown_kinds)})
    named = {line["scope"] for line in result.citations if line["scope"] != own}
    result.scopes = {scope: known(coordinate, SCOPE_KEYS) for scope, coordinate in graph["scopes"].items()
                     if scope in named}
    shown_keys = {kind["registry"] for kind in result.registries}
    result.ledger_digest = ledger_digest({kind["registry"]: kind.get("ledger") for kind in graph["kinds"]
                                          if kind["registry"] in shown_keys}) if result.withholds else \
        graph["ledger_digest"]
    if result.withholds:
        places, result.unrefused = residue(Read(withheld, view, result.nodes, result.registries, source, edits,
                                                before_marks, lambda node, made: title_with(node, made)[0], title_line, frozenset(texts)))
        result.residue = ordered([*result.residue, *places])
    return result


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


def node_bytes(by_address: dict[str, dict[str, Any]], roots_of: dict[str, str], node: dict[str, Any]) -> bytes:
    """A section's bytes in its root's text."""
    start, end = node["within"]
    return by_address[roots_of[node["address"]]]["text"].encode("utf-8")[start:end]
