"""An answer read from a folder above its clone (ADR-37.2.3): the engine writes every path of the clone that the answer
names from that folder, and names the clone, so a door started there holds no rule of an answer (ADR-12.2).

The door sends the clone's path from its folder, `X-Tessera-Clone`. The engine serves the request with it set as
`errors.CLONE`, so that a finding located in a file of the tree is written from the folder (`Diagnostic.to_json`), as
are the few locations the answer writes outside a finding (`errors.from_folder`). Every other path is a value of a
field of its own, which `written_from` rewrites once the answer is built, by the field's name:

- `path`, `target` and `resolved`, a string: a file or folder of the clone; a Global registry's row (`"global": true`)
  writes its declaring files joined by `, `, each rewritten;
- `worktree_differs`, `untracked_judged`, `files` and `unread`, a list of strings: files of the clone;
- `label`, in an item whose `prefix` is null: a folder the Horizon frees numbers in.

Two kinds of answer write paths that are not the clone's, and keep them as written. An item carrying `scope` describes
a node of another repository (ADR-33.2.10): its own fields are that repository's. An answer carrying `scope` is a read
of another repository: only its citers, this clone's files, are rewritten. `followed_from`, `recorded_as` and a link's
`destination` are relative to a folder of the clone, not to its root, and are never rewritten; nor is a path a message,
an `expected`, a `found` or a `next` names in its prose."""

from __future__ import annotations

from typing import Any

from ..foundation.errors import from_folder

WHOLE = ("path", "target", "resolved")
"""The fields whose string value is a path of the clone."""
LISTS = ("worktree_differs", "untracked_judged", "files", "unread")
"""The fields whose list of strings are paths of the clone."""
GLOBAL_FILES = ", "
"""What a Global registry's row writes between its declaring files, in its `path`."""
FOREIGN = "scope"
"""The field naming the other repository an item or an answer describes (ADR-33.2.10)."""
CLONE = "clone"
"""The answer's field naming the clone, its path from the folder."""


def written_from(answer: dict[str, Any], clone: str) -> dict[str, Any]:
    """`answer`, built while `errors.CLONE` names `clone`, with every path of a field of its own written from the folder
    above the clone, and `clone` named."""
    if answer.get(FOREIGN):
        written = {key: _citers(value) if key in ("cited_by", "citers") else value for key, value in answer.items()}
        if isinstance(answer.get("configuration"), dict):
            written["configuration"] = _rewritten(answer["configuration"])
    else:
        written = _rewritten(answer)
    return {**written, CLONE: clone}


def _citers(value: Any) -> Any:
    """A foreign answer's citers, this clone's files: `citers[]`, or `cited_by[].citers[]`."""
    if isinstance(value, list):
        return [_citers(item) for item in value]
    if isinstance(value, dict):
        return {key: _citers(item) if key == "citers" else _path(item) if key == "path" else item
                for key, item in value.items()}
    return value


def _rewritten(value: Any) -> Any:
    if isinstance(value, list):
        return [_rewritten(item) for item in value]
    if not isinstance(value, dict):
        return value
    if value.get(FOREIGN):
        return value
    out = {}
    for key, item in value.items():
        if key in WHOLE and isinstance(item, str):
            out[key] = _joined(item) if key == "path" and value.get("global") is True else from_folder(item)
        elif key in LISTS and isinstance(item, list):
            out[key] = [from_folder(entry) if isinstance(entry, str) else _rewritten(entry) for entry in item]
        elif key == "label" and "prefix" in value and value["prefix"] is None and isinstance(item, str):
            out[key] = from_folder(item)
        else:
            out[key] = _rewritten(item)
    return out


def _path(value: Any) -> Any:
    return from_folder(value) if isinstance(value, str) else value


def _joined(paths: str) -> str:
    """A Global registry's declaring files, joined by `GLOBAL_FILES`, each written from the folder."""
    return GLOBAL_FILES.join(from_folder(path) for path in paths.split(GLOBAL_FILES))
