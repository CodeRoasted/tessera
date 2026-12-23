"""An imported Knowledge base as a source of a Judged tree (ADR-30.2.6): the second source the engine reads through
the seam a clone's `brief.Graph` is the first of. It answers each question a read asks of the judgement from the lines
the exporting engine wrote (ADR-30.2.1, 2.3) and judges nothing: no Citation, field, state, section boundary or name
binding is read from text again. What is composed from the answers is the engine's own code, shared with a clone
(`brief.compose`, `brief.citers_of`, `brief.outline`, `navigation.citers`).

- **What the file does not hold** is refused `E-KB-ABSENT` (`absent`), with the same bytes but the argument, whether
  its view withholds it or its repository never allocated it: no counter, state or suggestion reaches the answer, and
  no `E-RESOLVE-UNKNOWN`, `E-RESOLVE-SECTION`, `E-RESOLVE-ADDRESS` or `E-BRIEF-TERM` is ever answered (AC-332).
- **What the file holds a refusal for** (a pending, released or unbound Entry) is refused with that refusal, as its
  repository refuses it.
- **A value the file does not carry** is `null`: a Global entry's case variants and the count read with them
  (ADR-30.2.6), and the source coordinates of a root that holds a cut (ADR-30.2.5).

A `Part` is one file's members read once into memory (ADR-30.2.3): the file is read whole."""

from __future__ import annotations

import bisect
import json
import re
from dataclasses import dataclass
from typing import Any

from ..citations import hints, suggestions
from ..citations.brief import ADDRESSED, LINKED, NAMED, Span, _under
from ..citations.navigation import to_units
from ..citations.resolution import padded_error, without_zeros
from ..documents import address as grammar
from ..documents.written import declared_forms, split
from ..foundation.errors import Diagnostic, TesseraError, fail, sent
from ..foundation.slug import slug
from ..kb.container import TEXT, Piece
from ..registries.entries import BOUND, RESOLVING
from ..registries.names import shape_refusal

NODES, CITATIONS = "nodes.jsonl", "citations.jsonl"
RELAXED = "relaxed"
RETIRED, REMOVED = "retired", "removed"
VERIFIED = "verified"
TABLE = "table"
UTF32 = "utf-32"
NAME_NUMBER = "E-CITE-NAME-NUMBER"
_PADDED = re.compile(r"([A-Z][A-Z0-9]{0,7})-0+([1-9][0-9]*)((?:\..*)?)\Z", re.DOTALL)
_SHAPED = re.compile(r"([A-Z][A-Z0-9]{0,7})-[0-9]")
"""The start of an Address, padded or not: its prefix is the first group."""
ABSENT = "E-KB-ABSENT"
NOT_HERE = "is not in this knowledge base: its repository never allocated it, or this file's view does not show it"
"""ADR-30.2.6's sentence for what a file does not hold, after the argument."""
NO_TEXT = "its text is not in this knowledge base"
"""ADR-30.2.6's sentence for a card, in `text_absent` of its `resolve` and of its brief's node."""
NO_REGISTRY = ("is no registry of this knowledge base: its repository never declared it, or this file's view shows "
               "nothing of it")
"""ADR-30.2.6's sentence for a Registry the file shows nothing of, after the argument."""


def stored_resolve(node: dict[str, Any]) -> dict[str, Any]:
    """The `resolve` record of a node's line. A card `allow` keeps holds none (ADR-30.2.5): its record is the card's
    own fields, its Address, Registry and state, and no path, as the record of an Entry whose text the file does not
    hold."""
    held = node["resolve"]
    if held is not None:
        return held
    return {"address": node["address"], "id": node["address"], "registry": node["registry"], "state": node["state"],
            "path": None}


def highest_clause(prefix: str, highest: str) -> str:
    """The clause `E-KB-ABSENT`'s sentence ends with for an argument of `prefix` (ADR-30.2.6): the highest Address the
    source holds of the Registry of that prefix, as `kinds` gives it."""
    return f"; the highest {prefix} it holds is {highest}"


def absent(argument: str, clause: str = "") -> TesseraError:
    """`E-KB-ABSENT` for `argument`: the same bytes for every argument of one prefix but the argument itself (AC-332),
    `clause` the one `highest_clause` writes when its prefix is that of a Registry the file shows an Entry of, empty
    otherwise. `found` writes it as the clone's refusal of the same argument does, by its shape alone, which tells
    nothing of what the file holds: an Address bare, as `E-RESOLVE-UNKNOWN` writes it; any other text between double
    quotes, as `E-BRIEF-TERM` writes a name. The `next:` sends to `find` by words and names neither `hint`, which has
    just named the argument absent, nor `list`, whose numbers a guess is made from (ADR-30.2.6)."""
    return fail(ABSENT, argument, f"{argument} {NOT_HERE}{clause}", "an address or a name this knowledge base holds",
                argument if grammar.parse(argument) is not None else sent(argument),
                "search for its topic with find, by words; a number near it names another document, so offer none "
                "in its place")


def absent_registry(argument: str, shown: list[dict[str, Any]]) -> TesseraError:
    """`E-KB-ABSENT` for a Registry the file shows nothing of, in `find` and in `list` (ADR-30.2.6): the same bytes
    whether its repository never declared it or the view withholds all of it, the `next:` naming the registries the
    file shows, `shown`, each by key and prefix, and `found` the argument between double quotes, as the clone's
    `E-FIND-REGISTRY` writes it."""
    listed = ", ".join(f"{row['registry']} ({row['prefix']})" for row in shown)
    return fail(ABSENT, argument, f"{argument} {NO_REGISTRY}", "a registry this knowledge base shows",
                sent(argument),
                f"name one registry this knowledge base shows: {listed}")


@dataclass(frozen=True)
class Written:
    """One Citation or link as a file's line stores it, read as a brief reads a citer (`brief.Cited`): the citing
    file's path, its line and column there (None for a root that holds a cut, whose source coordinates the file
    withholds), its kind, the Address it cites (`to`, or the Address its token writes when it resolves to none), a
    name's span, the node holding it (None outside every Entry's document), and its stored judgement."""

    path: str
    line: int | None
    start: int | None
    kind: str
    address: str
    span: str | None
    holder: str | None
    root: str | None
    within: tuple[int, int] | None
    outside_policy: bool
    history: bool
    range: Any
    to: str | None
    edge: bool


@dataclass(frozen=True)
class Part:
    """One part of a Knowledge base read into memory: its manifest, its node and citation lines, its text member and
    its content identity."""

    manifest: dict[str, Any]
    nodes: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    text: bytes
    identity: str

    @property
    def stamp(self) -> dict[str, Any]:
        return self.manifest["stamp"]


def part(piece: Piece) -> Part:
    """The part `piece` (`container.read_any`, which checked its file whole and proved the part) as a `Part`."""
    def lines(name: str) -> list[dict[str, Any]]:
        return [json.loads(line) for line in piece.members[name].splitlines() if line]
    nodes, citations, forms = lines(NODES), lines(CITATIONS), declared_forms(piece.manifest["registries"])
    if forms:
        nodes, citations = forms.addresses(nodes), forms.addresses(citations)
    return Part(piece.manifest, nodes, citations, piece.members[TEXT], piece.identity)


class Imported:
    """One part's stored judgement, asked as `brief.Graph` is asked (`brief.compose`)."""

    def __init__(self, held: Part):
        self.part = held
        self.stamp = held.stamp
        self.slugs = held.stamp["slugs"]
        self.project = held.stamp["project"]
        self._titles: hints.Titles | None = None
        self.registries: dict[str, dict[str, Any]] = {row["registry"]: row for row in held.manifest["registries"]}
        self.forms = declared_forms(held.manifest["registries"])
        self.by_prefix = {row["prefix"]: row for row in self.registries.values()}
        self.nodes: dict[str, dict[str, Any]] = {}
        self.roots: dict[str, str] = {}
        self.under: dict[str, list[str]] = {}
        self.highest: dict[str, str] = {}
        """Each Registry's highest-numbered Entry the file shows, by its key: the last Address `list` gives of it."""
        self.scope_written: str | None = None
        """The Scope the merge serves this part under, which an Address a refusal's sentence writes carries; None for
        a file served alone, whose Addresses are bare."""
        for node in held.nodes:
            address = node["address"]
            self.nodes[address] = node
            self.roots[address] = address if node["parent"] is None else self.roots[node["parent"]]
            self.under.setdefault(self.roots[address], []).append(address)
            if node["parent"] is None:
                shown = self.highest.get(node["registry"])
                if shown is None or grammar.parse(shown).number < grammar.parse(address).number:
                    self.highest[node["registry"]] = address
        self.names: dict[str, str] = {}
        self.ended: dict[str, dict[str, Any]] = {}
        for node in held.nodes:
            for name in node.get("names") or ():
                self.names.setdefault(name, node["address"])
            for item in node.get("ended") or ():
                self.ended.setdefault(item["name"], item)
        self._spans: dict[str, Span | None] = {}
        self._inside: dict[str, list[Written]] = {}
        self._citers: dict[str, list[Written]] | None = None
        self._sorted: list[str] | None = None
        self.written: dict[str, list[Written]] = {}
        for line in held.citations:
            if line.get("scope") == self.stamp["scope"] or line.get("verdict") is None and line["kind"] == LINKED:
                self.written.setdefault(line["root"], []).append(self._written(line))
        self.foreign: dict[str, list[dict[str, Any]]] = {}
        for line in held.citations:
            if self._foreign(line):
                self.foreign.setdefault(line["root"], []).append(line)
        self.verified = {(line["scope"], line["to"]) for found in self.foreign.values() for line in found
                         if line["verdict"] == VERIFIED}
        """Each foreign Address a shown root's Citation verified in its store, by its scope (ADR-30.2.6)."""
        for root, found in self.written.items():
            self.written[root] = self._edges(found)

    # -- reading an argument -------------------------------------------------------------------------------------

    def read(self, argument: str) -> str:
        """`argument` as the Address it reads as: one written with leading zeros in a prefix its Registry reads under
        the cite policy `relaxed` is its Address (ADR-7.2), by the reading keys the file carries (ADR-30.2.1)."""
        found = self._spelled(argument)
        if found is not None and not found[1]:
            raise padded_error(argument, found[0]) if found[0] in self.nodes else absent(argument, self.clause(found[0]))
        if found is not None:
            return found[0]
        address = self.unpadded(argument)
        if address is None or self._policy(address) != RELAXED:
            return argument
        return address

    def _spelled(self, argument: str) -> tuple[str, bool] | None:
        """`resolution.spelled` by the forms the file carries, for a prefix that declares one."""
        read = split(argument)
        if read is None or read[0] not in self.forms.own:
            return None
        return f"{read[0]}-{read[3]}{read[4]}", self.forms.own[read[0]].reads(read[1])

    def spans(self, text: str) -> list[tuple[int, int, str]]:
        return hints.spelled_spans(text, self.forms.own)

    def unpadded(self, argument: str) -> str | None:
        """The Address `argument` reads as but for the zeros of its number, when the file declares its prefix
        (`resolution.unpadded`); None for any other text."""
        found = self._spelled(argument)
        if found is not None:
            return found[0]
        match = _PADDED.match(argument)
        if match is None or match.group(1) not in self.by_prefix:
            return None
        return without_zeros(match)

    def _policy(self, address: str) -> str | None:
        """The cite policy the file declares for the Registry of `address`'s prefix."""
        return (self.by_prefix[address.split("-", 1)[0]].get("declared") or {}).get("cite_policy")

    def _foreign(self, line: dict[str, Any]) -> bool:
        return line["kind"] != LINKED and line.get("scope") != self.stamp["scope"]

    def is_global(self, address: str) -> bool:
        parsed = grammar.parse(address)
        return parsed is not None and bool(self.by_prefix.get(parsed.prefix, {}).get("global"))

    def owner(self, address: str) -> str | None:
        parsed = grammar.parse(address)
        row = self.by_prefix.get(parsed.prefix) if parsed is not None else None
        return row["registry"] if row is not None else None

    def row_node(self, key: str) -> bool:
        row = self.registries[key]
        return bool(row.get("global")) or (row["storage"] == "file"
                                           and ((row.get("declared") or {}).get("rows") or {}).get("on") == TABLE)

    def highest_of(self, prefix: str) -> str | None:
        """The highest Address the file shows of the Registry of `prefix` (`highest`), None for a prefix of no Registry
        the file shows an Entry of."""
        row = self.by_prefix.get(prefix)
        return self.highest.get(row["registry"]) if row is not None else None

    def clause(self, argument: str) -> str:
        """The highest clause of `E-KB-ABSENT`'s sentence for `argument` (`highest_clause`), its Address scoped as the
        merge serves the part (`scope_written`); empty for an argument of no prefix, its number padded or not, or of
        one no shown Entry has."""
        shaped = _SHAPED.match(argument)
        highest = self.highest_of(shaped.group(1)) if shaped is not None else None
        if highest is None:
            return ""
        return highest_clause(shaped.group(1), highest if self.scope_written is None
                              else f"{self.scope_written}::{highest}")

    def node(self, address: str) -> dict[str, Any]:
        """The line of the node at `address`, refused `E-KB-ABSENT` when the file holds none."""
        found = self.nodes.get(address)
        if found is None:
            raise absent(address, self.clause(address))
        return found

    # -- resolve ---------------------------------------------------------------------------------------------------

    def resolve(self, argument: str) -> dict[str, Any]:
        """`resolve`'s stored answer for `argument`, its Address put back; the refusal the file stores for it, raised;
        `E-KB-ABSENT` for an Address the file holds no node for."""
        address = self.read(argument)
        stored = stored_resolve(self.node(address))
        if "error" in stored:
            raise TesseraError(Diagnostic.from_json(stored["error"]))
        return {**stored, "text_absent": NO_TEXT} if self.is_card(address) else dict(stored)

    def is_card(self, address: str) -> bool:
        """Whether the node at `address` is a card (ADR-30.2.5): an Entry the file names and holds no text of, kept by
        `allow`, its line holding no `resolve`, or retired or removed under a view without history."""
        line = self.nodes[address]
        return line["parent"] is None and (line["resolve"] is None or (
            not self.part.manifest["stamp"]["view"]["history"] and line["state"] in (RETIRED, REMOVED)))

    def briefs(self, address: str) -> bool:
        """Whether a brief answers the node at `address`: its `resolve` answers, or its line holds the fields a brief
        gives a removed Entry, which `resolve` refuses (`knowledge.Knowledge._briefs`)."""
        node = self.nodes[address]
        return "error" not in stored_resolve(node) or "equal_titles" in node

    def resolution(self, argument: str) -> dict[str, Any]:
        """What a brief's argument names (`brief._resolution`): an Address the file holds a node for, then a declared
        name, exactly, then by slug; `E-KB-ABSENT` otherwise."""
        address = self.read(argument)
        node = self.nodes.get(address)
        if node is not None:
            stored = stored_resolve(node)
            if "error" in stored and not self.briefs(address):
                raise TesseraError(Diagnostic.from_json(stored["error"]))
            return {"argument": argument, "by": ADDRESSED, "address": stored.get("address", address),
                    "row": stored.get("row")}
        name = argument if argument in self.names else None
        if name is None:
            wanted = slug(argument, self.stamp["slugs"])
            name = next((held for held in self.names if wanted and slug(held, self.stamp["slugs"]) == wanted), None)
        if name is None:
            raise absent(argument, self.clause(address))
        found = self.resolve(self.names[name])
        named = {"argument": argument, "by": NAMED, "address": found["address"], "row": found.get("row"),
                 "name": name}
        if name in self.ended:
            named["name_state"] = {key: value for key, value in self.ended[name].items() if key != "name"}
        return named

    def suggested(self, argument: str, refusal: TesseraError) -> TesseraError:
        """A refusal over an import carries no suggestion (ADR-30.2.6): each would be an Address and a title."""
        return refusal

    # -- the node --------------------------------------------------------------------------------------------------

    def text_of(self, address: str) -> str | None:
        """The text the file serves for the node at `address`: a root's bytes of `text.md`, a section's bytes inside
        its root's; None for a node whose root holds no text (a card, an Entry the tree shows no text of)."""
        root = self.nodes[self.roots[address]]
        if root.get("text_at") is None:
            return None
        served = self.served(root)
        node = self.nodes[address]
        if node["parent"] is not None:
            served = served[node["within"][0]:node["within"][1]]
        return served.decode("utf-8")

    def served(self, root: dict[str, Any]) -> bytes:
        """The bytes of `text.md` the file serves for the root line `root`, which holds a text."""
        return self.part.text[root["text_at"]:root["text_at"] + root["text_bytes"]]

    def node_of(self, address: str) -> tuple[dict[str, Any], str | None, str | None]:
        """A brief's node of `address` (`brief.node_of`) from its line and its root's: its registry, None for a
        Global entry; and the node its cites are read in, None when the file holds no text for it."""
        line = self.nodes[address]
        root = self.nodes[self.roots[address]]
        row = self.registries[line["registry"]]
        stored = stored_resolve(line)
        shown = self._shown(line, stored)
        text = self.text_of(address)
        node = {"address": address, "registry": line["registry"], "registry_title": row["title"],
                "state": line["state"], "path": stored.get("path") if "error" not in stored else None,
                "title": line["title"] if shown else None, "lines": stored.get("lines") if shown else None,
                "table_header": root.get("table_header") if line["parent"] is None else None,
                "text": text if text is not None else ""}
        for key in ("superseded_by", "text_from", "removed_by"):
            if key in root and (line["parent"] is None or key != "removed_by"):
                node[key] = root[key]
        if root.get("text_at") is None and "text" in root:
            node["text"] = root["text"]
        if self.is_card(self.roots[address]):
            node["text"], node["text_absent"] = None, NO_TEXT
        registry = None if row.get("global") else line["registry"]
        return node, registry, address if text is not None else None

    # -- spans -----------------------------------------------------------------------------------------------------

    def span_of(self, address: str) -> Span | None:
        """The node at `address` as a brief reads a located node: its title and its place in its source file, each
        coordinate None where the file withholds it; None for a Global entry, which is a row, and for a node the file
        holds no text of."""
        if address not in self._spans:
            node = self.nodes.get(address)
            found = None
            if node is not None and not self.is_global(address) and node.get("line") is not None \
                    and self.nodes[self.roots[address]].get("text_at") is not None:
                stored = stored_resolve(node)
                lines = stored.get("lines") or [node["line"], None]
                extent = stored.get("bytes") or [None, None]
                found = Span(address, node["title"], node["path"], lines[0], lines[1], extent[0], extent[1], lines[0],
                             stored.get("kind", node["kind"]))
            self._spans[address] = found
        return self._spans[address]

    def spans_holding(self, address: str) -> list[Span]:
        root = self.roots.get(address)
        return [span for other in self.under.get(root, []) if (span := self.span_of(other)) is not None]

    def order_under(self, address: str, registry: str | None) -> dict[str, int]:
        if registry is None:
            return {address: 0}
        return {other: position for position, other in enumerate(self.under[self.roots[address]])
                if self.span_of(other) is not None}

    # -- citations -------------------------------------------------------------------------------------------------

    def _written(self, line: dict[str, Any]) -> Written:
        root = self.nodes[line["root"]]
        place = line.get("range") or {}
        address = line["to"] if line["to"] is not None else self.read(line["span"])
        return Written(root["path"], place.get("line"), place.get("start"), line["kind"], address,
                       line["span"] if line["kind"] == NAMED else None, line["node"], line["root"],
                       (line["within"][0], line["within"][1]), bool(line["outside_policy"]), bool(line["history"]),
                       line.get("range"), line["to"], False)

    def _edges(self, found: list[Written]) -> list[Written]:
        """A root's lines with each link that is a link edge marked (`brief.Graph.link_edges`): one that lands on a
        node of another Entry and whose own text holds no Citation of that Entry or of a node of it."""
        cited = [item for item in found if item.kind == ADDRESSED]
        out = []
        for item in found:
            edge = False
            if item.kind == LINKED and item.to is not None and self.roots[item.to] != item.root:
                target = self.roots[item.to]
                edge = not any(_under(other.address, target) and item.within[0] <= other.within[0]
                               and other.within[1] <= item.within[1] for other in cited)
            out.append(Written(*item.__dict__.values()) if not edge else
                       Written(**{**item.__dict__, "edge": True}))
        return out

    def numbers_a_name(self, item: Written) -> bool:
        """Whether an Address Citation writes a Global entry's number, which cites nothing (ADR-23.2.10)."""
        return item.kind == ADDRESSED and self.is_global(item.address)

    def inside(self, address: str) -> list[Written]:
        """The Citations and links the node at `address` holds, in the order of their bytes."""
        if address not in self._inside:
            node = self.nodes[address]
            found = self.written.get(self.roots[address], [])
            if node["parent"] is not None:
                first, last = node["within"]
                found = [item for item in found if first <= item.within[0] < last]
            self._inside[address] = found
        return self._inside[address]

    def citations_in(self, span: Span) -> list[Written]:
        return [item for item in self.inside(span.address) if item.kind == ADDRESSED]

    @property
    def citers(self) -> dict[str, list[Written]]:
        """Each cited Address and what cites it (`brief.Graph.citers`): the Citations of an Address and of a name
        and the link edges inside the entries' documents, then those the file lists outside every Entry's document
        (`outside_citers`)."""
        if self._citers is None:
            out: dict[str, list[Written]] = {}
            for found in self.written.values():
                for item in found:
                    if (item.kind == LINKED and not item.edge) or self.numbers_a_name(item):
                        continue
                    out.setdefault(item.address, []).append(item)
            for address, node in self.nodes.items():
                for outside in node.get("outside_citers") or ():
                    for place in outside.get("ranges") or [None]:
                        out.setdefault(address, []).append(Written(
                            outside["path"], outside["line"], place["start"] if place else None, outside["kind"],
                            address, outside.get("span"), None, None, None, bool(outside["outside_policy"]),
                            bool(outside["history"]), place, address, outside["kind"] == LINKED))
            self._citers = out
            self._sorted = sorted(out)
        return self._citers

    def citations_of(self, node: str) -> list[Written]:
        citers = self.citers
        at = bisect.bisect_left(self._sorted, node)
        out = list(citers.get(node, []))
        prefix = node + "."
        if self._sorted[at:at + 1] == [node]:
            at += 1
        for address in self._sorted:
            if address.startswith(prefix):
                out.extend(citers[address])
        return out

    def citer(self, citation: Written) -> Span | None:
        return self.span_of(citation.holder) if citation.holder is not None else None

    def historic(self, citation: Written) -> bool:
        return citation.history

    def outside(self, registry: str | None, citation: Written, historic: bool) -> bool:
        return citation.outside_policy

    def token_range(self, citation: Written, units: str) -> Any:
        """A citer's token range: as the file stores it in Unicode code points, the unit the MCP door asks in. In
        another unit, a citer in a shown root has its columns counted again in that root's text, and one outside every
        Entry's document, whose line the file does not hold, has none (ADR-30.2.6's third answer)."""
        stored = citation.range
        if units == UTF32 or stored is None:
            return stored
        if citation.root is None or citation.within is None:
            return None
        root = self.nodes[citation.root]
        if root.get("text_at") is None:
            return None
        text = self.served(root)

        def column(at: int) -> int:
            start = text.rfind(b"\n", 0, at) + 1
            end = text.find(b"\n", at)
            line = text[start:end if end >= 0 else len(text)].decode("utf-8")
            return to_units(line, len(text[start:at].decode("utf-8")), units)

        return {**stored, "start": column(citation.within[0]), "end": column(citation.within[1])}

    def declaration_of(self, address: str) -> dict[str, Any] | None:
        node = self.nodes.get(address)
        if node is None or node.get("line") is None:
            return None
        return {"path": node["path"], "address": address, "range": {"line": node["line"], "start": 0, "end": 0}}

    # -- cites -----------------------------------------------------------------------------------------------------

    def describe(self, address: str, to: str | None, ranged: bool) -> dict[str, Any]:
        """A cited Address as a brief's cites describe it (`brief.describe`), from the cited node's line: one that
        resolves, a removed one its Registry's policy admits, or the refusal the file stores for it; `E-KB-ABSENT`
        for an Address the file holds no node for."""
        node = self.nodes.get(to if to is not None else address)
        if node is None:
            return {"address": address, "entry": None, "code": ABSENT, "title": None, "registry": None, "path": None,
                    "line": None, "state": None}
        stored = stored_resolve(node)
        if "error" in stored:
            if to is not None:
                return {"address": address, "entry": grammar.entry_of(to), "code": None, "title": None,
                        "registry": node["registry"], "path": None, "line": None, "state": REMOVED}
            return {"address": address, "entry": None, "code": stored["error"]["code"], "title": None,
                    "registry": None, "path": None, "line": None, "state": None}
        ranges = {"lines": stored["lines"], "bytes": stored["bytes"]} if ranged and "lines" in stored else {}
        shown = stored["state"] != RETIRED
        if self.is_global(stored["address"]):
            return {"address": stored["address"], "entry": grammar.entry_of(stored["address"]), "code": None,
                    "title": node["title"] if shown else None, "registry": stored["registry"],
                    "path": stored.get("path"), "line": node["line"] if shown else None, "state": stored["state"],
                    **ranges}
        return {"address": stored["address"], "entry": grammar.entry_of(stored["address"]), "code": None,
                "title": node["title"], "registry": stored["registry"],
                "path": stored.get("path"), "line": node["line"] if shown else None, "state": stored["state"],
                **ranges}

    def _foreign_item(self, line: dict[str, Any]) -> dict[str, Any]:
        """A foreign Citation as a brief's cites list it (`scopes.cited`), from its line: the Address it writes with
        its scope, and its stored verdict's code; its target is in another repository's file, never in this one."""
        written = line["span"] if "::" in line["span"] else f"{line['scope']}::{line['span']}"
        return {"address": written, "entry": None, "code": line.get("code"), "title": None, "registry": None,
                "path": None, "line": None, "state": None, "scope": line["scope"], "verdict": line.get("verdict")}

    def cites_on(self, own: str | None, ranged: bool = False) -> list[dict[str, Any]]:
        """What the node `own` cites, one hop out, in first-occurrence order (`brief.cites_on`)."""
        if own is None:
            return []
        node = self.nodes[own]
        listed: dict[str, dict[str, Any]] = {}
        held: list[tuple[int, str, dict[str, Any] | Written]] = []
        for item in self.inside(own):
            if (item.kind == LINKED and not item.edge) or self.numbers_a_name(item):
                continue
            held.append((item.within[0], item.address, item))
        first, last = node["within"] if node["parent"] is not None else (0, float("inf"))
        for line in self.foreign.get(self.roots[own], []):
            if first <= line["within"][0] < last:
                item = self._foreign_item(line)
                held.append((line["within"][0], item["address"], item))
        for _, address, item in sorted(held, key=lambda found: found[0]):
            if address not in listed:
                listed[address] = item if isinstance(item, dict) else self.describe(address, item.to, ranged)
        return list(listed.values())

    def node_cites(self, argument: str) -> dict[str, Any]:
        """The cites of one Address (`brief.node_cites`), exactly as its brief lists them."""
        found = self.resolve(argument)["address"]
        return {"address": found, "cites": self.cites_on(self.node_of(found)[2])}

    # -- coverage --------------------------------------------------------------------------------------------------

    def case_variants(self, address: str, own: Any, neighbours: list[Span], citing: Any) -> tuple[None, None]:
        """A Global entry's case variants, and the count read with them, are read from every text file of the tree,
        which the file does not carry (ADR-30.2.1, 2.6): both `null`."""
        return None, None

    def equal_titles(self, address: str, title: str | None) -> list[dict[str, Any]]:
        return list(self.nodes[address].get("equal_titles") or []) if title else []

    def excluded_files(self) -> int | None:
        return self.stamp.get("excluded_files")

    # -- the prompt hint -------------------------------------------------------------------------------------------

    def _named(self) -> list[dict[str, Any]]:
        """The Global entries' lines, in number order."""
        return [node for node in self.part.nodes if node["parent"] is None and self.is_global(node["address"])]

    def bound_names(self) -> list[tuple[str, str]]:
        """Each name or alias a Global entry's row declares that its Ledger binds to it and has not released, with
        that Entry's Address: the line's `names` (`hints.own_entries`)."""
        return [(name, node["address"]) for node in self._named() for name in node["names"]]

    def name_keys(self) -> list[tuple[str, str, str | None]]:
        """Each name the hint's name class reads (ADR-22, ADR-23.2.1): a name of a bound Global entry's line that its
        Ledger binds `active` (in `names`, not in `ended`) and whose shape no declared prefix refuses, with the Entry's
        Address and its title, its row's primary name. A name the view withholds is on no line, so it is never read."""
        prefixes = sorted(row["prefix"] for row in self.registries.values())
        keys = []
        for node in self._named():
            if node["state"] != BOUND:
                continue
            ended = {item["name"] for item in node.get("ended") or ()}
            keys += [(name, node["address"], node["title"]) for name in node["names"]
                     if name not in ended and shape_refusal(name, prefixes) is None]
        return keys

    def declares(self, prefix: str) -> bool:
        return prefix in self.by_prefix

    def removed(self, address: str) -> hints.Removed | None:
        """The removal the file records for the Entry holding `address`, None when it holds no removed Entry there."""
        parsed = grammar.parse(address)
        node = self.nodes.get(f"{parsed.prefix}-{parsed.number}") if parsed is not None else None
        if node is None or node["state"] != REMOVED:
            return None
        return hints.Removed(node.get("removed_by"))

    @staticmethod
    def _shown(line: dict[str, Any], stored: dict[str, Any]) -> bool:
        """Whether a brief shows the title and lines of the node of `line`, whose stored resolution is `stored`: it
        resolves, and it is neither retired nor removed."""
        return "error" not in stored and line["state"] not in (RETIRED, REMOVED)

    def brief_title(self, address: str) -> str | None:
        """The `title` a brief of the node at `address` gives (`node_of`), None where the brief shows none; asked only
        of an Address the file holds."""
        line = self.nodes[address]
        return line["title"] if self._shown(line, stored_resolve(line)) else None

    def title_of(self, address: str) -> str | None:
        """The title the line of the node at `address` holds, a card's included (ADR-30.2.6: a card is named by its
        Address and title); asked only of an Address `resolve` answered, so the file holds its node."""
        return self.nodes[address]["title"]

    def resolve_span(self, token: str) -> dict[str, Any]:
        """The resolution of `token`, an address-shaped span of a prompt as `read` reads it (`resolve`), but for one
        still padded, its prefix read `strict`, whose Address the file holds a node for: refused `E-RESOLVE-ADDRESS` as
        the clone refuses it, so that the hint reads it as the clone does (ADR-30.2.6); one whose Address it holds no
        node for stays absent."""
        address = self.unpadded(token)
        if address is not None and address in self.nodes:
            raise padded_error(token, address)
        return self.resolve(token)

    def unresolved_why(self, token: str, refusal: TesseraError) -> str:
        """What an address-shaped span is when the file refuses it: for an Address it holds no node for, the reason
        of `E-KB-ABSENT`'s sentence (`NOT_HERE`), its highest clause included, never a counter or a suggestion
        (ADR-30.2.6); for a span the file's
        grammar reads as another Address, padded or in a former prefix, what it reads as and what that Address is, as
        the clone says it (`hints._refused`); for one it holds a refusal for, what that refusal says
        (`hints.refusal_words`)."""
        if not refusal.is_list and refusal.diagnostics[0].code == ABSENT:
            return NOT_HERE + self.clause(token)
        reading = self.unpadded(token) or self.rewrite(token)
        if reading is None:
            return hints.refusal_words(refusal)
        removal = self.removed(reading)
        if removal is not None:
            return f"reads as {reading}, {hints.removal_words(removal)}"
        try:
            self.resolve(reading)
        except TesseraError as stored:
            return f"reads as {reading}, {hints.refusal_words(stored)}"
        return f"reads as {reading}"

    def rewrite(self, token: str) -> str | None:
        """`token` in a former prefix (ADR-1.2) read through its one rewrite to the prefix of the Registry the file
        declares it a former prefix of (`declared.former`, ADR-30.2.6); None for a prefix that is no former one, or
        that two registries held, which no one rewrite reads (`hints._former`)."""
        prefix = token.split("-", 1)[0]
        owners = [row["prefix"] for row in self.registries.values()
                  if prefix in (row.get("declared") or {}).get("former", ())]
        return owners[0] + token[len(prefix):] if len(owners) == 1 else None

    def undeclared_why(self, prefix: str) -> str:
        """What an address-shaped span is whose prefix the file knows neither as declared nor as former: the reason of
        `E-KB-ABSENT`'s sentence (`NOT_HERE`), as for an Address it holds no node for, so that a Registry the view shows
        nothing of is told apart from none never declared (ADR-30.2.6)."""
        return NOT_HERE

    def foreign_resolves(self, scope: str, address: str) -> bool:
        """Whether a shown root's Citation of `<scope>::<address>` was verified in that scope's store (ADR-30.2.6): the
        foreign Address the file vouches for, never by the digest it carries (`cited`)."""
        return (scope, address) in self.verified

    def candidates(self, argument: str, code: str, excluded: frozenset[str]) -> tuple[dict[str, Any], ...]:
        """"did you mean" for a span `resolve_span` refused `E-RESOLVE-ADDRESS`, the one refusal of a span the file
        answers with a candidate: the Address the padded span reads as, held by the file, titled from its line when
        its Entry resolves or is retired, as the clone names it (`suggestions._padded`); a section only when its Entry
        resolves."""
        address = self.unpadded(argument)
        node = self.nodes[address]
        state = self.nodes[self.roots[address]]["state"]
        if node["parent"] is not None and state not in RESOLVING:
            return ()
        title = node["title"] if state in (*RESOLVING, RETIRED) else None
        return suggestions.read_as(self, argument, address, state, title, excluded)

    def addressed(self, argument: str, excluded: frozenset[str]) -> tuple[dict[str, Any], ...]:
        return suggestions.addressed(self, argument, excluded)

    def registry_prefixes(self) -> list[str]:
        return [row["prefix"] for row in self.registries.values() if not row.get("global")]

    def suggestable(self, entry_id: str) -> suggestions.Suggestable | None:
        """The Entry `entry_id` as "did you mean" may name it, from its line: one that resolves or is retired, with
        its title and its nodes the file serves; None for any other, and where the file holds no node."""
        node = self.nodes.get(entry_id)
        if node is None or node["state"] not in (*RESOLVING, RETIRED):
            return None
        return suggestions.Suggestable(node["state"] == RETIRED, node["title"], self.spans_holding(entry_id))

    def superseded_by(self, address: str) -> list[dict[str, Any]]:
        """The chain of successors the root line of `address` records (`resolve`'s `superseded_by`)."""
        return list(self.nodes[self.roots[address]].get("superseded_by") or [])

    def titles(self) -> hints.Titles:
        """The hint's title table (`hints.Titles`), computed once from the roots the file shows: each resolving root's
        title, a card's included, each title of a section under one of them, and the token sets of each served root
        text; never a byte the view withholds, and
        never incomplete, since the whole file is in memory (ADR-30.2.6)."""
        if self._titles is None:
            roots = [node for node in self.part.nodes if node["parent"] is None and node["state"] in RESOLVING
                     and not self.is_global(node["address"])]
            shown = {node["address"] for node in roots}
            self._titles = hints.Titles(
                self.slugs, [(node["address"], node["title"]) for node in roots if node["title"]],
                [hints.sets_of(self.served(node), self.slugs) for node in roots if node.get("text_at") is not None],
                [(node["address"], node["title"]) for node in self.part.nodes
                 if node["parent"] is not None and node["title"] and self.roots[node["address"]] in shown])
        return self._titles
