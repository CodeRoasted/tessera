"""Knowledge base files that no reader can read whole (ADR-draft-32c1f8-13.2.9), each made from a sound one: whoever writes a
file chooses its bytes. Each states its members' lengths and digests truly, so that only what is odd is wrong with it."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from support.kb import MEMBERS_AFTER_MANIFEST, raw_zip

MANIFEST, NODES, CITATIONS, MERGE = "manifest.json", "nodes.jsonl", "citations.jsonl", "merge.json"
DEEPEST = 32
"""The arrays and objects that may stand inside one another."""
Members = dict[str, bytes]
Change = Callable[[Members], Members]


def packed(members: Members) -> bytes:
    return raw_zip(list(members.items()))


def stated(members: Members, manifest: dict[str, Any]) -> Members:
    """`members` under `manifest`, where that states them each with its length and digest."""
    if isinstance(manifest.get("members"), list):
        manifest = {**manifest, "members": [
            {"name": name, "bytes": len(members[name]), "sha256": hashlib.sha256(members[name]).hexdigest()}
            for name in MEMBERS_AFTER_MANIFEST]}
    return {**members, MANIFEST: json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode() + b"\n"}


def rewritten(name: str, change: Callable[[bytes], bytes]) -> Change:
    """The member `name` as `change` leaves its bytes, the manifest stating it as it is then."""
    def made(members: Members) -> Members:
        after = {**members, name: change(members[name])}
        return after if name in (MANIFEST, MERGE) else stated(after, json.loads(members[MANIFEST]))
    return made


def holding_first(value: bytes) -> Callable[[bytes], bytes]:
    """The first object of a member, given one more key, which no reader knows, whose value is `value`."""
    return lambda data: b'{"more":' + value + b"," + data[1:]


def nested(depth: int) -> bytes:
    """Arrays that, with the object they stand in, nest `depth` deep."""
    return b"[" * (depth - 1) + b"]" * (depth - 1)


def keyed(name: str, *path: str | int, value: Any = None, drop: bool = False) -> Change:
    """The key at `path` of the member `name` set to `value`, or dropped. A member of lines is a list of them."""
    def change(data: bytes) -> bytes:
        whole = json.loads(data) if name in (MANIFEST, MERGE) else [json.loads(line) for line in data.splitlines()]
        at = whole
        for step in path[:-1]:
            at = at[step]
        if drop:
            del at[path[-1]]
        else:
            at[path[-1]] = value
        lines = [whole] if name in (MANIFEST, MERGE) else whole
        return b"".join(json.dumps(line, sort_keys=True, separators=(",", ":")).encode() + b"\n" for line in lines)
    return rewritten(name, change)


def common(name: str) -> dict[str, Change]:
    return {"deep": rewritten(name, holding_first(nested(DEEPEST + 1))),
            "deeper": rewritten(name, holding_first(nested(200_000))),
            "digits": rewritten(name, holding_first(b"9" * 5_000)), "not-utf8": rewritten(name, holding_first(b'"\xff"')),
            "not-json": rewritten(name, lambda data: b"hello\n"), "a-list": rewritten(name, lambda data: b"[]\n")}


ODD: dict[str, dict[str, Change]] = {
    MANIFEST: {**common(MANIFEST), **{f"no-{key}": keyed(MANIFEST, key, drop=True)
                                      for key in ("format", "requires", "members", "stamp", "registries")},
               "no-commit": keyed(MANIFEST, "stamp", "commit", drop=True), "stamp-a-list": keyed(MANIFEST, "stamp", value=[]),
               "registries-null": keyed(MANIFEST, "registries", value=None),
               "registry-empty": keyed(MANIFEST, "registries", value=[{}]),
               "scope-a-number": keyed(MANIFEST, "stamp", "scope", value=3),
               "scope-a-surrogate": keyed(MANIFEST, "stamp", "scope", value="\ud800")},
    NODES: {**common(NODES), "no-address": keyed(NODES, 0, "address", drop=True),
            "address-a-number": keyed(NODES, 0, "address", value=3), "within-a-text": keyed(NODES, 1, "within", value="x"),
            "text-at-a-text": keyed(NODES, 0, "text_at", value="x")},
    CITATIONS: {**common(CITATIONS), "no-root": keyed(CITATIONS, 0, "root", drop=True),
                "root-a-number": keyed(CITATIONS, 0, "root", value=3)},
    MERGE: {**common(MERGE), "no-members": keyed(MERGE, "members", drop=True),
            "parts-a-text": keyed(MERGE, "merge", "parts", value="x")}}
"""By member, what is wrong with it: it nests too deep, holds a number too long, is no JSON or no UTF-8, lacks a key that
every reader needs, or holds a value of another type."""


def every_key(members: Members) -> dict[str, Change]:
    """Each key of the manifest, of its stamp, of a Registry, of the first two nodes and of the first citation, dropped, and
    set to a value of another type: a reader may need it or not."""
    manifest = json.loads(members[MANIFEST])
    places = [(MANIFEST, (key,)) for key in manifest] + [(MANIFEST, ("stamp", key)) for key in manifest["stamp"]] + \
        [(MANIFEST, ("registries", 0, key)) for key in manifest["registries"][0]] + \
        [(NODES, (at, key)) for at in (0, 1) for key in json.loads(members[NODES].splitlines()[at])] + \
        [(CITATIONS, (0, key)) for key in json.loads(members[CITATIONS].splitlines()[0])]
    out = {}
    for name, path in places:
        label = "-".join(str(step).replace("_", "-") for step in (name.partition(".")[0], *path))
        out[f"{label}-dropped"] = keyed(name, *path, drop=True)
        out[f"{label}-changed"] = keyed(name, *path, value=[7])
    return out
