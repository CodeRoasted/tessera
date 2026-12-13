"""The Knowledge base file's container as the exporter writes it (ADR-30.2.3): its format number, its members in
order, and every key a member holds, declared once, each with the feature a reader must understand to read it
truthfully, if any (amended on 2026-12-13).

A field that only adds names no feature. One that changes how another field must be read names one, and a file that
holds a value of it lists that name in `manifest.json`'s `requires`. The exporter writes these keys and no other: a key
it does not know is one it cannot cut under a view. Whatever reads the file (the engine, which serves an imported file)
reads it against this declaration."""

from __future__ import annotations

FORMAT = 3
"""The second floor's format number (ADR-30.2.1)."""
MANIFEST = "manifest.json"
README = "README.md"
TEXT = "text.md"
MEMBERS = (MANIFEST, README, "nodes.jsonl", "citations.jsonl", TEXT)
"""The members of a file, in the order they are stored: the manifest first, naming what the file is, then the reading
instructions and index an agent with no tool but a file reader starts from (amended on 2026-12-13)."""
FEATURES = ("cited", "judged", "outside_citers", "withholds")
"""Every feature name a file's `requires` may hold."""

KEYS: dict[str, dict[str, str | None]] = {
    "manifest": {"format": None, "requires": None, "stamp": None, "registries": None, "counts": None,
                 "members": None},
    "stamp": {"commit": None, "committed": None, "configuration": None, "ledger_digest": None,
              "tessera_version": None, "exporter_version": None, "scope": None, "project": None, "slugs": None,
              "scopes": None, "identity": None, "view": None},
    "stamp.view": {"name": None, "dangling": None, "history": None, "open": None, "withholds": "withholds"},
    "stamp.identity": {"repository": None, "fingerprint": None},
    "stamp.scope": {"tip": None, "ledgers": None, "identity": None, "committed": None},
    "registry": {"counter": None, "counts": None, "forms": None, "global": None, "ledger": None, "lifetime": None,
                 "path": None, "prefix": None, "registry": None, "storage": None, "title": None},
    "node": {"address": None, "registry": None, "kind": None, "parent": None, "title": None, "state": None,
             "path": None, "line": None, "resolve": None, "text_from": None, "removed_by": None,
             "table_header": None, "superseded_by": None, "within": None, "equal_titles": None,
             "outside_citers": "outside_citers", "text_bytes": None, "text_at": None, "line_at": None,
             "whole": None},
    "resolve": {"address": None, "id": None, "registry": None, "state": None, "path": None, "kind": None,
                "lines": None, "bytes": None, "row": None, "reason": None, "superseded_by": None,
                "followed_from": None, "recorded_as": None, "error": None},
    "resolve.error": {"code": None, "message": None, "location": None, "expected": None, "found": None, "next": None},
    "citation": {"root": None, "node": None, "kind": None, "scope": None, "to": None, "verdict": None, "code": None,
                 "span": None, "within": None, "destination": None, "range": None, "outside_policy": None,
                 "history": None, "judged": "judged", "cited": "cited"},
}
"""Each object a member holds, by its place, and its keys, each with the feature name it requires or None: the
manifest; its `stamp`, the stamp's `view` and `identity`, and each item of its `scopes`; each item of `registries`; a
line of `nodes.jsonl`, its `resolve` and a refused `resolve`'s `error`; a line of `citations.jsonl`."""


def required(nodes: list[dict], citations: list[dict]) -> list[str]:
    """The sorted feature names a file with these lines requires: `withholds`, which every stamp holds, and the name
    of each declared key a line holds a value of."""
    names = {"withholds"}
    for place, lines in (("node", nodes), ("citation", citations)):
        for key, feature in KEYS[place].items():
            if feature is not None and any(line.get(key) is not None for line in lines):
                names.add(feature)
    return sorted(names)
