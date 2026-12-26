"""The JSON of a Knowledge base file, whose bytes a stranger chooses (ADR-draft-32c1f8-13.2.9), held to what
the merge and the engine take for granted, so that neither meets an odd value later, in the answer about another file.
`stamped` asks it of a manifest's stamp, for a command that reads no more, and `proved` of a whole part. Both refuse
`E-KB-MEMBER`, and ask for no key that no reader needs."""

from __future__ import annotations

from typing import Any

from .container import TEXT, Held, Piece, member_refused, parsed
from ..foundation.errors import TesseraError, escaped
from ..foundation.scope import SCOPE_NAME
from ..foundation.slug import POLICIES

MOST = 2 ** 53
"""What no count, line or place reaches."""


def _place(value: Any) -> bool:
    return type(value) is int and 0 <= value < MOST


def _extent(value: Any) -> bool:
    return isinstance(value, list) and len(value) == 2 and _place(value[0]) and _place(value[1]) and value[0] <= value[1]


def _scope(value: Any) -> bool:
    return isinstance(value, str) and SCOPE_NAME.match(value) is not None


_TEXT = (str, None)
_HOP = {"address": str, "state?": str, "title?": _TEXT, "name?": _TEXT}
STAMP = {"commit": str, "committed": str, "ledger_digest": _TEXT, "tessera_version": str,
         "configuration": {"source": str, "commit": str, "worktree_differs": [str]}, "scope": (_scope, None),
         "project": str, "slugs": lambda value: value in list(POLICIES), "excluded_files?": (_place, None),
         "scopes": {"*": {"tip": _TEXT, "identity": _TEXT}}, "identity": {"repository": _TEXT, "fingerprint": _TEXT},
         "view": {"name": str, "history": bool, "open": [str], "withholds": bool}}
_REGISTRY = {"registry": str, "prefix": str, "title": _TEXT, "storage": str, "global?": bool, "path?": _TEXT, "lifetime?": _TEXT,
             "counter?": (_place, None), "counts?": ({"*": _place}, None), "forms?": ([dict], None),
             "declared": {"cite_policy": _TEXT, "former": [str], "headings": str, "rows": ({"on": str}, None),
                          "sections": [{"label": _TEXT, "title": _TEXT}],
                          "fields": [{"name": str, "value": str, "values": [str], "cites": [str]}]}}
_REFUSAL = {key: str for key in ("code", "location", "message", "expected", "found", "next")}
_RESOLVED = {"address": str, "id": str, "registry": str, "state": str, "path": _TEXT, "kind?": _TEXT, "row?": _TEXT,
             "lines?": (_extent, None), "bytes?": (_extent, None), "reason?": _TEXT, "superseded_by?": [_HOP]}
_NODE = {"address": str, "registry": str, "kind": str, "parent": _TEXT, "title": _TEXT, "state": str, "path": _TEXT,
         "line": (_place, None), "resolve": (dict, None), "whole": bool, "text?": _TEXT, "text_from?": _TEXT, "removed_by?": _TEXT,
         "table_header?": ({"lines": (_extent, None), "text": str}, None), "superseded_by?": ([_HOP], None),
         "equal_titles?": ([{"address": str, "title": _TEXT, "path": _TEXT}], None), "text_bytes?": _place,
         "text_at?": (_place, None), "names?": ([str], None), "ended?": ([{"name": str}], None),
         "declaration?": ({"lines": _extent, "text": str}, None),
         "fields?": ([{"name": str, "value": str, "within": _extent, "fits": (bool, None)}], None),
         "outside_citers?": ([{"path": str, "line": _place, "kind": str, "span?": _TEXT, "outside_policy": bool, "history": bool,
                               "ranges?": ([{"start": _place}], None)}], None)}
_CITATION = {"root": str, "node": _TEXT, "kind": str, "scope": _TEXT, "to": _TEXT, "verdict": _TEXT, "code?": _TEXT, "span": str,
             "within": _extent, "range?": ({"line": _place, "start": _place}, None), "outside_policy": (bool, None),
             "history": (bool, None), "cited?": _TEXT}
"""What each record holds at least (`container.KEYS` names all of it): a type, a test, or a list of one shape; a pair with
None for a value that may be null; an object by its keys, `?` after one that may lack and `*` for any."""


def _held_to(value: Any, shape: Any, at: str) -> None:
    if isinstance(shape, tuple):
        if value is not None:
            _held_to(value, shape[0], at)
    elif isinstance(shape, dict):
        _held_to(value, dict, at)
        for key, each in dict.fromkeys(value, shape["*"]).items() if "*" in shape else shape.items():
            name = key.removesuffix("?")
            if name in value:
                _held_to(value[name], each, f"{at}.{name}")
            elif name == key:
                raise ValueError(f"{at} holds no {name}")
    elif isinstance(shape, list):
        _held_to(value, list, at)
        for each in value:
            _held_to(each, shape[0], at)
    elif not (type(value) is shape if isinstance(shape, type) else shape(value)):
        raise ValueError(f"{at} holds a value of another kind")


def _refused(name: str, cause: ValueError) -> TesseraError:
    return member_refused(name, "a record of the file is not one that a reader can use", "the records that an export writes",
                          escaped(str(cause)))


def stamped(manifest: dict[str, Any], name: str) -> dict[str, Any]:
    """The stamp of `manifest`."""
    try:
        _held_to(manifest.get("stamp"), STAMP, "stamp")
    except ValueError as cause:
        raise _refused(name, cause) from None
    return manifest["stamp"]


def proved(held: Held | Piece, name: str) -> None:
    """Refused where a record of the part `held` of the file `name` is odd. A `ValueError` alone is the file's: the checks
    raise it, as `json` and the reading of UTF-8 do. Any other failure is the machine's or ours, and is not taken for it."""
    stamp = stamped(held.manifest, name)
    try:
        _held_to(held.manifest.get("registries"), [_REGISTRY], "registries")
        texts = _texts(held, {row["registry"]: row for row in held.manifest["registries"]})
        for line in _lines(held, "citations.jsonl"):
            _held_to(line, _CITATION, "citations.jsonl")
            root, to, linked = texts.get(line["root"]), line["to"], line["kind"] == "link"
            if root is None or not root[2] or linked and to is not None and to not in texts or \
                    not linked and line["scope"] in stamp["view"]["open"] and line["scope"] not in stamp["scopes"]:
                raise ValueError(f"citations.jsonl names in {line['root']} what the file does not hold")
            _cut(held.members[TEXT], root, line["within"])
    except ValueError as cause:
        raise _refused(name, cause) from None


def _lines(held: Held | Piece, member: str) -> list[Any]:
    return [parsed(line) for line in held.members[member].splitlines() if line]


def _texts(held: Held | Piece, registries: dict[str, dict[str, Any]]) -> dict[str, tuple[int, int, bool] | None]:
    """Where the text of its root stands in `text.md` for each node of the part, by its Address, and whether the root has a
    path, as a retired one has none; None for one of no text. Each root's text is after the one before, and a node with a line
    has a path. A card alone may be of a Registry that the manifest does not list: an export under `dangling = "allow"` writes
    one."""
    from ..documents import address as grammar  # here: no door's start loads `documents`

    text, texts, end = held.members[TEXT], {}, 0
    text.decode("utf-8")
    for line in _lines(held, "nodes.jsonl"):
        _held_to(line, _NODE, "nodes.jsonl")
        address, parent, row, resolved = line["address"], line["parent"], registries.get(line["registry"]), line["resolve"]
        if grammar.parse(address) is None or address in texts or parent is not None and parent not in texts or \
                row is None and (parent, line["line"], resolved, line.get("text_at")) != (None,) * 4:
            raise ValueError(f"nodes.jsonl holds {address}, which has no place in it")
        if resolved is not None:
            _held_to(resolved.get("error", resolved), _REFUSAL if "error" in resolved else _RESOLVED, f"{address}.resolve")
        if parent is not None and resolved is None or resolved is not None and "error" not in resolved and (
                ("lines" in resolved) != ("bytes" in resolved)
                or (resolved["address"], resolved["id"]) != (address, grammar.entry_of(address))):
            raise ValueError(f"nodes.jsonl gives {address} no answer of its own")
        fields = line.get("fields") or []
        if parent is not None:
            _held_to(line.get("within"), _extent, f"{address}.within")
            texts[address] = texts[parent]
            within = [line["within"]]
        else:
            if {item["name"] for item in fields} - {rule["name"] for rule in (row["declared"]["fields"] if row else ())}:
                raise ValueError(f"nodes.jsonl gives {address} a field that its registry does not declare")
            at = line.get("text_at")
            texts[address] = None if at is None else (at, at + line.get("text_bytes", MOST), line["path"] is not None)
            if at is not None:
                _cut(text, (end, len(text)), [at - end, texts[address][1] - end])
                end = texts[address][1]
            within = [item["within"] for item in fields]
        if line["line"] is not None:
            _held_to(line["path"], str, f"{address}.path")
        if texts[address] is not None:
            for extent in within:
                _cut(text, texts[address], extent)
    return texts


def _cut(text: bytes, inside: tuple[int, ...], within: list[int]) -> None:
    """Refused where the bytes `within` those of `text` that `inside` gives are not all there, or no whole characters."""
    start, end = (inside[0] + at for at in within)
    if not inside[0] <= start <= end <= inside[1] or any(at < len(text) and text[at] & 0xC0 == 0x80 for at in (start, end)):
        raise ValueError(f"a record names a text that {TEXT} does not hold")
