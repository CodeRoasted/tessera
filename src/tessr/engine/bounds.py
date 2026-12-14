"""The engine's bounds: a request's `bounds` (a maximum item count per list and a maximum response
size) and `offset`, applied by the engine to its own response, never by a door.

- **Count**: each bounded list is cut to the items at positions `offset` to `offset + max_results - 1` of its
  canonical order; `offset` applies to the one list of `cites`, `citers`, `check` and `list`, and to `brief` only
  with `list` naming one of its lists (`BRIEF_LISTS`), the one list its answer then holds, a neighbour list's citers
  flat; `list` naming a neighbour list (`NEIGHBOUR_LISTS`) takes an offset without bounds (the CLI's `--offset`),
  which the service applies, by pages of 100.
- **Size**: the response is the prefix, in fill order, of the units that survived the count cut (a list item, or
  one line of `node.text` with its LF; a table row's `node.text`, under its `node.table_header`, is not bounded) that
  a greedy fill keeps: units are added one by one, and the first unit whose addition makes the canonical JSON
  encoding of the whole response (the `bounds` object and its truncation record included) exceed `max_bytes` stops
  its field and every later field. A response that exceeds `max_bytes`
  with every bounded field emptied is refused `E-MCP-BOUND`.
- **The truncation record**: `bounds.truncated` lists, in fill order, every bounded field that does not hold all
  of its units, so a client that reads `truncated == []` knows the answer is complete.

The bounded response is a function of the unbounded response, the two bounds and the offset: the
encoded size of each step is computed from per-unit byte lengths, and the response finally built is measured
again, so the size the fill reasoned about is the size sent."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from .. import quantity
from ..config.config import load_schema
from ..foundation.errors import fail, sent
from ..foundation.wire import BRIEF_LISTS, NEIGHBOUR_LISTS, canonical_json

TEXT = "node.text"
CITED_BY = "cited_by"
ACROSS = "across."
ACROSS_CITERS, ACROSS_BINDINGS = "across.citers", "across.bindings"
"""What other parts of a merged knowledge base add about a node (ADR-38.2.5): bounded as lists of their own, filled
after every list of the part's own answer, their truncation record `across.truncated`, apart from `bounds.truncated`,
so no count, cap, offset or record of the part's own lists depends on them."""
FIELDS: dict[str, tuple[str, ...]] = {
    "/v1/resolve": (),
    "/v1/cites": ("cites", ACROSS_BINDINGS),
    "/v1/citers": ("citers", ACROSS_CITERS),
    "/v1/check": ("errors",),
    "/v1/brief": ("cites", CITED_BY, "coverage.equal_titles", TEXT, "coverage.case_variants", ACROSS_CITERS,
                  ACROSS_BINDINGS),
    "/v1/list": ("entries",),
    "/v1/registry": ("entries",),
    "/v1/kinds": (),
}
WITH_OFFSET = ("/v1/cites", "/v1/citers", "/v1/check", "/v1/list", "/v1/registry")
OFFSET_ALONE = ("/v1/list", "/v1/registry")
OWN = ("/v1/find",)
"""The endpoints that bound their own answer (ADR-36.2.7): `offset` and the limits are fields of the query, which the
operation applies, and a door's `bounds`, checked here, are the outer ones it applies too."""
BOUND_KEYS = ("max_results", "max_bytes")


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

    def __init__(self, name: str, payload: dict[str, Any], bounds: Bounds):
        self.name = name
        self.kept = 0
        self.grouped = False
        value = _get(payload, name)
        self.offset = 0 if name == TEXT else bounds.offset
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
        self.total = len(items)
        window = slice(self.offset, self.offset + bounds.max_results)
        self.units, self.groups = items[window], self.groups[window]
        self.lengths = [_size(unit) for unit in self.units]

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
        return {"field": self.name, "total": self.total, "offset": self.offset, "returned": self.kept,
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


def _truncated(fields: list[_Field], across: bool = False) -> list[dict[str, Any]]:
    """The truncation record of the answer's own fields, or with `across` of the lists of `across` alone, which carries
    its own (ADR-38.2.5)."""
    return [record for record in (field.record() for field in fields if field.name.startswith(ACROSS) == across)
            if record is not None]


def _records(fields: list[_Field], across: bool) -> int:
    """The encoded length of the truncation records, the answer's own and, when the answer holds `across`, its own."""
    return _size(_truncated(fields)) + (_size(_truncated(fields, True)) if across else 0)


def _bounded(path: str, payload: dict[str, Any], bounds: Bounds) -> tuple[str, ...]:
    """The bounded fields of `path`'s response, in fill order: a brief read through `list` bounds that one list
    alone, the only list it holds; a table row's `node.text` is not one, since a row cut or emptied is half
    a definition, or none, with no offset to resume from, and neither is a `node.text` that is null, a retired or
    removed node's past a shallow boundary, nor a short brief's, which outlines the text in its place
    (ADR-10.2)."""
    if bounds.listed is not None:
        return (bounds.listed,)
    node = payload["node"] if path == "/v1/brief" else None
    if node is not None and (node["table_header"] is not None or node.get("text") is None):
        return tuple(name for name in FIELDS[path] if name != TEXT)
    return FIELDS[path]


def bound(path: str, payload: dict[str, Any], bounds: Bounds) -> dict[str, Any]:
    """The bounded response of `path` for the complete response `payload` (coordinate and engine version
    included): the count cut, then the greedy size fill, then the truncation record."""
    fields = [_Field(name, payload, bounds) for name in _bounded(path, payload, bounds)]
    empty = _containers(payload)
    for field in fields:
        field.place(empty)
    empty["bounds"] = {"max_results": bounds.max_results, "max_bytes": bounds.max_bytes, "truncated": []}
    across = isinstance(empty.get("across"), dict)
    if across:
        empty["across"]["truncated"] = []
    base = _size(empty) - (4 if across else 2)
    record = _records(fields, across)
    size = base + record
    if size > bounds.max_bytes:
        raise fail("E-MCP-BOUND", "bounds.max_bytes",
                   "the response exceeds the byte bound with every bounded field emptied",
                   f"at most {quantity(bounds.max_bytes, 'byte', 'bytes')}", quantity(size, "byte", "bytes"),
                   "raise max_bytes in the [mcp] table on the default branch, or ask for a smaller answer")
    for field in fields:
        while not field.full():
            grown = size - record + field.growth()
            field.kept += 1
            grown_record = _records(fields, across)
            if grown + grown_record > bounds.max_bytes:
                field.kept -= 1
                return _built(empty, fields, bounds, size)
            size, record = grown + grown_record, grown_record
    return _built(empty, fields, bounds, size)


def _built(empty: dict[str, Any], fields: list[_Field], bounds: Bounds, size: int) -> dict[str, Any]:
    out = _containers(empty)
    for field in fields:
        field.place(out)
    out["bounds"]["truncated"] = _truncated(fields)
    if isinstance(out.get("across"), dict):
        out["across"]["truncated"] = _truncated(fields, True)
    measured = _size(out)
    if measured != size or measured > bounds.max_bytes:
        raise RuntimeError(f"bounded response measured {quantity(measured, 'byte', 'bytes')}, computed {size}, "
                           f"bound {bounds.max_bytes}")
    return out
