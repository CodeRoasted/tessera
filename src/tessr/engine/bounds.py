"""The engine's bounds: a request's `bounds` (a maximum item count per list and a maximum response
size) and `offset`, applied by the engine to its own response, never by a door.

- **Count**: each bounded list is cut to the items at positions `offset` to `offset + max_results - 1` of its
  canonical order; `offset` applies to the one list of `cites`, `citers`, `check` and `list`, and to `brief` only
  with `list` naming one of its lists (`BRIEF_LISTS`), the one list its answer then holds, a neighbour list's citers
  flat; the two lists of `check` count as one (`CONTINUES`); `list` naming a neighbour list (`NEIGHBOUR_LISTS`) takes an offset without bounds (the CLI's `--offset`),
  which the service applies, by pages of 100.
- **Size**: the response's content is the prefix, in fill order, of the units that survived the count cut (a list
  item, or one line of `node.text` with its LF; a table row's `node.text`, under its `node.table_header`, is not
  bounded) that a greedy fill keeps: units are added one by one, and the first unit whose addition makes the canonical
  JSON encoding of the response less its stamp (`STAMP`; the `bounds` object and its truncation record included)
  exceed `max_bytes` stops its field and every later field. A response whose content exceeds `max_bytes` with every
  bounded field emptied is refused `E-MCP-BOUND`.
- **The stamp's share**: the stamp adds at most `CEILING - max_bytes` bytes while its fields that are never cut fit
  there; the lists of `across`, filled after them, are cut by the same greedy fill within that share, with their own
  truncation record `across.truncated`.
- **The truncation record**: `bounds.truncated` lists, in fill order, every bounded field of the content that does not
  hold all of its units, so a client that reads `truncated == []` and, when there is one, `across.truncated == []`
  knows the answer is complete.

The bounded response is a function of the unbounded response, the two bounds and the offset: the
encoded size of each step is computed from per-unit byte lengths, and the response finally built is measured
again, its content and its stamp, so the sizes the fill reasoned about are the sizes sent."""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field
from functools import lru_cache
from typing import Any, Callable, Mapping

from .. import quantity
from ..config.config import load_schema
from ..foundation.errors import fail, sent
from ..foundation.wire import BRIEF_LISTS, NEIGHBOUR_LISTS, canonical_json, names_left_out

TEXT = "node.text"
CITED_BY = "cited_by"
ACROSS = "across."
ACROSS_CITERS, ACROSS_BINDINGS = "across.citers", "across.bindings"
"""What other parts of a merged knowledge base add about a node (ADR-38.2.5): bounded as lists of their own, filled in
the stamp's share after the part's own answer is filled in `max_bytes`, their truncation record `across.truncated`,
apart from `bounds.truncated`, so no count, cap, offset, cut or record of the part's own lists depends on them."""
FIELDS: dict[str, tuple[str, ...]] = {
    "/v1/resolve": (),
    "/v1/cites": ("cites", ACROSS_BINDINGS),
    "/v1/citers": ("citers", ACROSS_CITERS),
    "/v1/check": ("errors", "unregistered"),
    "/v1/brief": ("cites", CITED_BY, "coverage.equal_titles", TEXT, "coverage.case_variants", ACROSS_CITERS,
                  ACROSS_BINDINGS),
    "/v1/list": ("entries",),
    "/v1/registry": ("entries",),
    "/v1/kinds": (),
}
CONTINUES = {"unregistered": "errors"}
"""A field whose items follow those of another in one list (ADR-12.2): one count, one `offset`, at most one record, and
positions that count from the first item of the other."""
WITH_OFFSET = ("/v1/cites", "/v1/citers", "/v1/check", "/v1/list", "/v1/registry")
OFFSET_ALONE = ("/v1/list", "/v1/registry")
OWN = ("/v1/find",)
"""The endpoints that bound their own answer (ADR-36.2.7): `offset` and the limits are fields of the query, which the
operation applies, and a door's `bounds`, checked here, are the outer ones it applies too."""
BOUND_KEYS = ("max_results", "max_bytes")
STAMP = ("coordinate", "fetched", "knowledge_base", "across", "clone")
"""The response's stamp, which `max_bytes` does not count: the fields a clone and an import, or a part served alone and
the same part merged, write differently (ADR-12.2), so every source cuts one answer at the same unit."""
CEILING = 50_000
"""The bytes of a whole answer while its stamp fits: the stamp's share is `CEILING - max_bytes`, which the lists of
`across` are cut to fit, and the most a clone's answer reaches as it fills its foreign `cites` items (ADR-12.2)."""
ADDRESS_KEYS = frozenset({"address", "id", "entry", "superseded_by", "highest"})
"""The keys whose value, an Address of the part answering, a merged answer scopes (ADR-38.2.4): a node's or an
item's, its Entry's (`entry`, ADR-12.2), a `find` hit's `superseded_by`, and a Registry's `highest` (ADR-12.2). A value that is not a string, as `superseded_by`'s chain of
hops in a brief, is read for the Addresses it holds."""
MEASURED_KEYS = ADDRESS_KEYS | {"argument"}
"""The keys whose value the measured form counts as an Address of its part (ADR-12.2): `ADDRESS_KEYS`, and the
argument `resolved` echoes as asked, which names the part's Address bare in a clone and scoped over a merge."""
SHAPED = re.compile(r"([A-Z][A-Z0-9]{0,7})-[0-9]")
"""The start of an Address, padded or not: its prefix is the first group."""
CITED = ("path", "line", "title", "state", "registry", "entry")
"""The cited node's fields in a foreign Citation's item of `cites`, an item that carries its `scope`: an import holds
them `null` (ADR-30.2.6), and the measured form counts them so (ADR-12.2)."""
UNFILLED = "cites.cited"
"""The field of the Truncation record of a clone's fill (ADR-12.2): `total`, the foreign items of `cites`, and
`returned`, those filled, written when the fill stopped before the last."""


def _declares_none(prefix: str) -> bool:
    return False


@dataclass(frozen=True)
class Measure:
    """The form `max_bytes` measures an answer's content in, whatever its source (ADR-12.2): each Address of a part,
    and each `find` hit's `registry`, counted as its part's own Scope writes it, and a foreign Citation's cited-node
    fields counted `null`.

    `scope` is the own Scope a bare Address is counted under when `declares` its prefix: a clone's, or a file's served
    alone; None counts it bare. `names` maps each name a merge serves a part under to the part's own Scope, so an
    Address scoped by a name the trust file gave counts as its own Scope writes it."""

    scope: str | None = None
    declares: Callable[[str], bool] = _declares_none
    names: Mapping[str, str] = dataclass_field(default_factory=dict)

    def address(self, value: str) -> str:
        name, scoped, rest = value.partition("::")
        if scoped:
            return f"{self.names[name]}::{rest}" if name in self.names else value
        shaped = SHAPED.match(value)
        if self.scope is not None and shaped is not None and self.declares(shaped.group(1)):
            return f"{self.scope}::{value}"
        return value

    def key(self, value: str) -> str:
        """A `find` hit's `registry` in its measured form, `<scope>::<key>` under the part's own Scope (ADR-36.2.1):
        a merge scopes it as it scopes the hit's `address`, so a key bare in a clone or a file served alone counts as
        that Scope writes it; None counts it bare."""
        name, scoped, rest = value.partition("::")
        if scoped:
            return f"{self.names[name]}::{rest}" if name in self.names else value
        return f"{self.scope}::{value}" if self.scope is not None else value

    def of(self, value: Any) -> Any:
        """`value` with each Address under `MEASURED_KEYS`, and each hit's `registry` under `hits`, in its measured
        form."""
        if isinstance(value, dict):
            return {key: self._hits(item) if key == "hits" and isinstance(item, list)
                    else self.address(item) if key in MEASURED_KEYS and isinstance(item, str) else self.of(item)
                    for key, item in value.items()}
        if isinstance(value, list):
            return [self.of(item) for item in value]
        return value

    def _hits(self, hits: list[Any]) -> list[Any]:
        return [{**self.of(hit), "registry": self.key(hit["registry"])}
                if isinstance(hit, dict) and isinstance(hit.get("registry"), str) else self.of(hit) for hit in hits]


BARE = Measure()
"""The measure of a repository that declares no Scope: every Address counted as written."""


def cited_null(item: Any) -> Any:
    """An item of `cites` as an import holds it: a foreign Citation's, one that carries its `scope`, with its cited
    node's fields `null`."""
    if isinstance(item, dict) and "scope" in item:
        return {**item, **{key: None for key in CITED if key in item}}
    return item


@dataclass(frozen=True)
class Bounds:
    max_results: int
    max_bytes: int
    offset: int
    listed: str | None = None
    """The one coverage list a `/v1/brief` request's `list` names: its answer's only bounded field."""


@lru_cache(maxsize=1)
def ranges() -> dict[str, tuple[int, int]]:
    """The accepted range of each bound: the published schema's `[mcp]` keys, one definition."""
    keys = load_schema()["$defs"]["registries"]["properties"]["mcp"]["properties"]
    return {key: (keys[key]["minimum"], keys[key]["maximum"]) for key in BOUND_KEYS}


def _usage(location: str, message: str, expected: str, found: str, next_action: str):
    return fail("E-CLI-USAGE", location, message, expected, found, next_action)


def _integer(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def requested(path: str, body: dict[str, Any]) -> Bounds | None:
    """The request's bounds, None when it carries neither `bounds` nor `offset`; a field the endpoint does not
    take, or a value outside its range, is `E-CLI-USAGE` before the operation runs."""
    if path in OWN:
        if "bounds" in body:
            _limits(body["bounds"])
        return None
    if "bounds" not in body and "offset" not in body:
        return None
    if path not in FIELDS:
        field = "bounds" if "bounds" in body else "offset"
        raise _usage(field, f"{path} takes no {field}", "bounds on resolve, cites, citers, brief, check, list, registry or kinds",
                     f"{field} on {path}", f"remove {field} from the request")
    if "offset" in body and path not in WITH_OFFSET and not (path == "/v1/brief" and "list" in body):
        raise _usage("offset", f"{path} takes no offset", "an offset on cites, citers, check, list or registry, or on brief "
                     "with list", f"an offset on {path}",
                     f"remove offset, or name the list it reads with list, one of {', '.join(BRIEF_LISTS)}"
                     if path == "/v1/brief" else "remove offset")
    if path == "/v1/check" and body.get("units") is not None:
        raise _usage("units", "a bounded check takes no units", "bounds without units, or units without bounds",
                     "bounds and units", "remove units: their ranges list follows errors one for one")
    if "bounds" not in body and (path in OFFSET_ALONE or (path == "/v1/brief" and body.get("list") in NEIGHBOUR_LISTS)):
        _position(body["offset"])
        return None
    if "bounds" not in body:
        raise _usage("offset", "an offset without bounds", "an offset together with bounds", "an offset alone",
                     'add "bounds": {"max_results": R, "max_bytes": B}, or remove offset')
    limits = _limits(body["bounds"])
    offset = body.get("offset", 0)
    _position(offset)
    return Bounds(limits["max_results"], limits["max_bytes"], offset,
                  body.get("list") if path == "/v1/brief" else None)


def _limits(limits: Any) -> dict[str, int]:
    """A request's `bounds`, refused `E-CLI-USAGE` unless it names exactly the two bounds, each within its range."""
    if not isinstance(limits, dict) or sorted(limits) != sorted(BOUND_KEYS):
        found = sorted(limits) if isinstance(limits, dict) else type(limits).__name__
        raise _usage("bounds", "bounds must name exactly max_results and max_bytes",
                     '{"max_results": R, "max_bytes": B}', str(found), "send both bounds and nothing else")
    for key, (low, high) in ranges().items():
        value = limits[key]
        if not _integer(value) or not low <= value <= high:
            raise _usage(f"bounds.{key}", f"{key} is out of range", f"an integer from {low} to {high}",
                         sent(value), f"send {key} within {low}..{high}")
    return limits


def _position(offset: Any) -> None:
    if not _integer(offset) or offset < 0:
        raise _usage("offset", "offset is not a position", "an integer >= 0", sent(offset), "send offset >= 0")


def _size(value: Any) -> int:
    return len(canonical_json(value))


def _lines(text: str) -> list[str]:
    pieces = text.split("\n")
    lines = [piece + "\n" for piece in pieces[:-1]]
    return lines + [pieces[-1]] if pieces[-1] else lines


def _get(payload: dict[str, Any], field: str) -> Any:
    head, _, rest = field.partition(".")
    return payload.get(head) if not rest else (payload.get(head) or {}).get(rest)


def _put(payload: dict[str, Any], field: str, value: Any) -> None:
    head, _, rest = field.partition(".")
    if rest:
        payload[head][rest] = value
    else:
        payload[head] = value


class _Field:
    """One bounded field: its units after the count cut, their encoded lengths, and how many are kept."""

    def __init__(self, name: str, payload: dict[str, Any], bounds: Bounds, offset: int, measure: Measure):
        self.name = name
        self.kept = 0
        self.grouped = False
        value = _get(payload, name)
        self.offset = offset
        self.groups: list[int] = []
        if name == TEXT:
            self.units: list[Any] = _lines(value)
            self.total = len(value.encode("utf-8"))
            self.lengths = [_size(unit) - 2 for unit in self.units]
            self.returned = [0]
            for unit in self.units:
                self.returned.append(self.returned[-1] + len(unit.encode("utf-8")))
            return
        self.grouped = name == CITED_BY and bounds.listed is None and isinstance(value, list)
        if self.grouped:
            items = [item for group in value for item in group["citers"]]
            self.groups = [index for index, group in enumerate(value) for _ in group["citers"]]
        else:
            items = value if isinstance(value, list) else []
        before = len(_get(payload, CONTINUES[name]) or ()) if name in CONTINUES else 0
        self.offset = max(offset, before)
        self.total = before + len(items) if items else 0
        after = next((_get(payload, other) for other, first in CONTINUES.items() if first == name), None)
        self.whole = self.total + len(after or ())
        window = slice(self.offset - before, max(offset + bounds.max_results - before, 0))
        self.units, self.groups = items[window], self.groups[window]
        measured = (lambda unit: cited_null(measure.of(unit))) if name == "cites" else measure.of
        self.lengths = [_size(measured(unit)) for unit in self.units]

    def full(self) -> bool:
        return self.kept == len(self.units)

    def growth(self) -> int:
        """The bytes the next unit adds: its encoding, plus a comma after a kept unit of the same JSON list."""
        joined = self.kept > 0 and self.name != TEXT and (not self.grouped
                                                          or self.groups[self.kept - 1] == self.groups[self.kept])
        return self.lengths[self.kept] + (1 if joined else 0)

    def record(self) -> dict[str, Any] | None:
        if self.name == TEXT:
            returned = self.returned[self.kept]
            return None if returned == self.total else {"field": TEXT, "total_bytes": self.total,
                                                        "returned_bytes": returned}
        following = self.offset + self.kept
        if following >= self.total:
            return None
        return {"field": self.name, "total": self.whole, "offset": self.offset, "returned": self.kept,
                "next_offset": following}

    def place(self, payload: dict[str, Any]) -> None:
        kept = self.units[:self.kept]
        if self.name == TEXT:
            _put(payload, TEXT, "".join(kept))
        elif self.grouped:
            for index, group in enumerate(payload[CITED_BY]):
                group["citers"] = [unit for unit, owner in zip(kept, self.groups) if owner == index]
        elif isinstance(_get(payload, self.name), list):
            _put(payload, self.name, kept)


def _containers(payload: dict[str, Any]) -> dict[str, Any]:
    """A copy of the response sharing every value except the containers a bounded field is placed in."""
    out = dict(payload)
    for key in ("node", "coverage", "across"):
        if isinstance(out.get(key), dict):
            out[key] = dict(out[key])
    if isinstance(out.get(CITED_BY), list):
        out[CITED_BY] = [dict(group) for group in out[CITED_BY]]
    if isinstance(out.get("bounds"), dict):
        out["bounds"] = dict(out["bounds"])
    return out


def _truncated(fields: list[_Field]) -> list[dict[str, Any]]:
    """The truncation record of `fields`, in fill order: of two that are one list, the first that is cut has the one record."""
    records = {field.name: record for field in fields if (record := field.record()) is not None}
    return [record for name, record in records.items() if CONTINUES.get(name) not in records]


def content(payload: dict[str, Any]) -> dict[str, Any]:
    """The response less its stamp (`STAMP`)."""
    return {key: value for key, value in payload.items() if key not in STAMP}


def measured(payload: dict[str, Any], measure: Measure) -> dict[str, Any]:
    """What `max_bytes` counts (ADR-12.2): the response less its stamp, in `measure`'s form, each foreign item of
    `cites` with its cited node's fields `null`. It is measured before a clone's fill, which writes the `UNFILLED`
    record."""
    out = measure.of(content(payload))
    if isinstance(out.get("cites"), list):
        out["cites"] = [cited_null(item) for item in out["cites"]]
    return out


def content_size(payload: dict[str, Any], measure: Measure) -> int:
    """The canonical JSON size of `payload` less its stamp, measured in `measure`'s form."""
    return _size(measured(payload, measure))


def _stamp_size(payload: dict[str, Any]) -> int:
    """The bytes the stamp adds to the response's canonical JSON."""
    return _size(payload) - _size(content(payload))


def _bounded(path: str, payload: dict[str, Any], bounds: Bounds) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The bounded fields of `path`'s response, in fill order: the content's, then the lists of `across`, which are
    the stamp's. A brief read through `list` bounds that one list alone among its own; a table row's `node.text` is
    not one, since a row cut or emptied is half a definition, or none, with no offset to resume from, and neither is a
    `node.text` that is null, a retired or removed node's past a shallow boundary, nor a short brief's, which outlines
    the text in its place (ADR-10.2). Every list of `across` the endpoint holds is bounded, whatever `list` names, so
    the stamp stays in its share (ADR-12.2)."""
    across = tuple(name for name in FIELDS[path] if name.startswith(ACROSS))
    if bounds.listed is not None:
        return ((), across) if bounds.listed.startswith(ACROSS) else ((bounds.listed,), across)
    own = tuple(name for name in FIELDS[path] if not name.startswith(ACROSS))
    node = payload["node"] if path == "/v1/brief" else None
    if node is not None and (node["table_header"] is not None or node.get("text") is None):
        own = tuple(name for name in own if name != TEXT)
    return own, across


def _offset(name: str, bounds: Bounds) -> int:
    """The position a bounded list is read from: `offset`, but for `node.text`, and, when `list` names one list, for
    every other one."""
    if name == TEXT or (bounds.listed is not None and name != bounds.listed):
        return 0
    return bounds.offset


def _fill(fields: list[_Field], size: int, limit: int) -> int:
    """The greedy fill of `fields` from `size`, the encoded size with each of them emptied and their truncation record
    `[]`, within `limit`: the first unit that does not fit stops its field and every later one. The size reached."""
    record = _size(_truncated(fields))
    size += record
    for field in fields:
        while not field.full():
            grown = size - record + field.growth()
            field.kept += 1
            grown_record = _size(_truncated(fields))
            if grown + grown_record > limit:
                field.kept -= 1
                return size
            size, record = grown + grown_record, grown_record
    return size


def fewer_names(payload: dict[str, Any]) -> dict[str, Any] | None:
    """`payload` with the last name of its `unregistered` left out and counted in `more` (ADR-23.2.6), so that a notice
    never refuses an answer; None where it holds none."""
    left = names_left_out(payload)
    if not left or not left["names"]:
        return None
    return {**payload, "unregistered": {**left, "names": left["names"][:-1], "more": left.get("more", 0) + 1}}


def bound(path: str, payload: dict[str, Any], bounds: Bounds, measure: Measure) -> dict[str, Any]:
    """The bounded response of `path` for the complete response `payload` (stamp and engine version included): the
    count cut, the greedy size fill of the content, in `measure`'s form, within `max_bytes`, then that of the lists of
    `across` within the stamp's share, `CEILING - max_bytes`, unbounded by bytes when there is none, the truncation
    records, and last the fill of the foreign items of `cites` (ADR-12.2)."""
    own_names, across_names = _bounded(path, payload, bounds)
    own = [_Field(name, payload, bounds, _offset(name, bounds), measure) for name in own_names]
    across = [_Field(name, payload, bounds, _offset(name, bounds), measure) for name in across_names]
    empty = _containers(payload)
    for field in own + across:
        field.place(empty)
    empty["bounds"] = {"max_results": bounds.max_results, "max_bytes": bounds.max_bytes, "truncated": []}
    stamped = isinstance(empty.get("across"), dict)
    if stamped:
        empty["across"]["truncated"] = []
    base = content_size(empty, measure) - 2
    first = max((field.lengths[0] for field in own if field.units), default=0)  # a page of names alone would never end
    if base + _size(_truncated(own)) + first > bounds.max_bytes and (fewer := fewer_names(payload)) is not None:
        return bound(path, fewer, bounds, measure)
    if base + _size(_truncated(own)) > bounds.max_bytes:
        raise fail("E-MCP-BOUND", "bounds.max_bytes",
                   "the response less its stamp exceeds the byte bound with every bounded field emptied",
                   f"at most {quantity(bounds.max_bytes, 'byte', 'bytes')}",
                   quantity(base + _size(_truncated(own)), "byte", "bytes"),
                   "raise max_bytes in the [mcp] table on the default branch, or ask for a smaller answer")
    size = _fill(own, base, bounds.max_bytes)
    share = CEILING - bounds.max_bytes if bounds.max_bytes < CEILING else None
    if not stamped:
        stamp = _stamp_size(empty)
    elif share is None:
        for field in across:
            field.kept = len(field.units)
        stamp = None
    else:
        stamp = _fill(across, _stamp_size(empty) - 2, share)
    return _cited(_built(empty, own, across, bounds, measure, size, stamp))


def _built(empty: dict[str, Any], own: list[_Field], across: list[_Field], bounds: Bounds, measure: Measure,
           size: int, stamp: int | None) -> dict[str, Any]:
    out = _containers(empty)
    for field in own + across:
        field.place(out)
    out["bounds"]["truncated"] = _truncated(own)
    if isinstance(out.get("across"), dict):
        out["across"]["truncated"] = _truncated(across)
    counted, stamped = content_size(out, measure), _stamp_size(out)
    if counted != size or counted > bounds.max_bytes or stamped != (stamped if stamp is None else stamp):
        raise RuntimeError(f"bounded response measured {quantity(counted, 'byte', 'bytes')} and a stamp of "
                           f"{quantity(stamped, 'byte', 'bytes')}, computed {size} and {stamp}, bound "
                           f"{bounds.max_bytes}")
    return out


def _cited(out: dict[str, Any]) -> dict[str, Any]:
    """`out` with each foreign item of `cites` holding its cited node's fields as the source wrote them, filled in fill
    order while the whole answer, the fill's record included, stays at most `CEILING` bytes. The first item that does
    not fit stops the fill, as a cut stops its field: it and every later item keep those fields `null`, and the
    `UNFILLED` Truncation record counts the items and those filled (ADR-12.2). An item an import holds, `null`
    already, costs nothing to fill."""
    items = out.get("cites")
    if not isinstance(items, list):
        return out
    nulled = [cited_null(item) for item in items]
    foreign = [index for index, item in enumerate(items) if isinstance(item, dict) and "scope" in item]
    records = out["bounds"]["truncated"]

    def recorded(filled: int) -> list[dict[str, Any]]:
        return records + ([{"field": UNFILLED, "total": len(foreign), "returned": filled}]
                          if filled < len(foreign) else [])

    out = {**out, "cites": nulled, "bounds": {**out["bounds"], "truncated": recorded(0)}}
    size = _size(out)
    filled = 0
    for index in foreign:
        grown = size + _size(items[index]) - _size(nulled[index]) + _size(recorded(filled + 1)) - \
            _size(recorded(filled))
        if grown > CEILING:
            break
        nulled[index] = items[index]
        filled, size = filled + 1, grown
    out["bounds"]["truncated"] = recorded(filled)
    if _size(out) != size:
        raise RuntimeError(f"filled response measured {quantity(_size(out), 'byte', 'bytes')}, computed {size}")
    return out
