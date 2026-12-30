"""What a change of the configuration stops judging: a pure function of two configurations and of the files of a tree.

Every key of the schema has a class here, so that a key added without one is seen (`unclassed`). A key is told by default:
only the values that are known to judge no less are silent."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any, NamedTuple

from ..documents.shapes import tightens
from . import wildmatch
from .config import DURABLE, DesiredState

NEVER = "never"
"""It judges nothing: a title, an act's own setting, or a key that another rule compares with the Default branch."""
ADDED = "added"
"""A list whose items take files or targets out: an item added is told."""
REMOVED = "removed"
"""A list whose items bring something in: an item removed is told."""
CHANGED = "changed"
"""Any change is told."""
FILES = "files"
"""It says which files a Registry holds: the files that leave are told."""

CLASSES: dict[tuple[str, ...], str] = {
    ("schema",): NEVER,
    ("project", "name"): NEVER, ("project", "slugs"): NEVER,
    ("project", "default_branch"): NEVER, ("allocator", "remote"): NEVER,
    ("project", "scope"): CHANGED,
    ("policy", "adopt_on_commit"): NEVER, ("policy", "draft"): NEVER,
    ("mcp", "clients"): NEVER, ("mcp", "max_results"): NEVER, ("mcp", "max_bytes"): NEVER,
    ("mcp", "max_calls_per_minute"): NEVER,
    ("identity", "baseline"): NEVER, ("identity", "vouched"): NEVER, ("horizon", "start"): NEVER,
    ("scopes", "*", "url"): CHANGED,
    ("citations", "exclude"): ADDED, ("citations", "history"): ADDED, ("citations", "debt"): ADDED,
    ("links", "untracked"): ADDED,
    ("global", "key"): NEVER, ("global", "title"): NEVER, ("global", "prefix"): CHANGED, ("global", "files"): REMOVED,
    ("global", "cite_policy"): CHANGED, ("global", "rows"): CHANGED,
    ("registries", "*", "title"): NEVER, ("registries", "*", "description"): NEVER,
    ("registries", "*", "counter_start"): NEVER, ("registries", "*", "max_age"): NEVER,
    ("registries", "*", "prefix"): CHANGED, ("registries", "*", "names"): REMOVED,
    ("registries", "*", "lifetime"): CHANGED, ("registries", "*", "document"): CHANGED,
    ("registries", "*", "rows"): CHANGED, ("registries", "*", "cite_policy"): CHANGED,
    ("registries", "*", "check_links"): CHANGED, ("registries", "*", "shape"): CHANGED,
    ("registries", "*", "reused"): CHANGED,
    ("registries", "*", "storage", "kind"): FILES, ("registries", "*", "storage", "path"): FILES,
    ("registries", "*", "storage", "file_name"): FILES, ("registries", "*", "storage", "include"): REMOVED,
    ("registries", "*", "storage", "candidates"): CHANGED, ("registries", "*", "storage", "exclude"): ADDED,
}
LISTS = (("citations", "exclude"), ("citations", "history"), ("citations", "debt"))
"""From the list that judges least to the one that judges most."""


class Less(NamedTuple):
    """One thing that is judged no more, or less: the key, as it is written, and the files of the tree that it takes out,
    None where the key names no file."""

    key: str
    files: tuple[str, ...] | None = None

    def __str__(self) -> str:
        if self.files is None:
            return self.key
        return f"{self.key} ({len(self.files)} file{'' if len(self.files) == 1 else 's'})"


def class_of(path: tuple[str, ...]) -> str | None:
    """The class of the key at `path`, or of the table that holds it."""
    for length in range(len(path), 0, -1):
        for known, kind in CLASSES.items():
            if len(known) == length and all(part in ("*", name) for part, name in zip(known, path)):
                return kind
    return None


def _table(document: Mapping[str, Any], *names: str) -> Mapping[str, Any]:
    found: Any = document
    for name in names:
        found = found.get(name, {}) if isinstance(found, Mapping) else {}
    return found if isinstance(found, Mapping) else {}


def moved_from(was: Mapping[str, Any], now: Mapping[str, Any], held: Callable[[str], bool]) -> Callable[[str], str]:
    """The path that a file had before the storage folders that moved, itself where none did. `held` says whether a path was
    a file before the change."""
    moves = []
    for key, new in _table(now, "registries").items():
        old = _table(was, "registries").get(key)
        before, after = (_table(old or {}, "storage").get("path"), _table(new, "storage").get("path"))
        if before is not None and before != after:
            moves.append((before, after))

    def origin(path: str) -> str:
        for before, after in moves:
            if after == ".":
                candidate = f"{before}/{path}"
            elif path == after:
                candidate = before
            elif path.startswith(after + "/"):
                candidate = path[len(after) + 1:] if before == "." else f"{before}/{path[len(after) + 1:]}"
            else:
                continue
            if held(candidate):
                return candidate
        return path
    return origin


def level(state: DesiredState, path: str, cited: Callable[[DesiredState, str], int]) -> tuple[int, bool, bool]:
    """How much `state` judges the file at `path`: its Citations (3 all, 2 as debt, 1 read alone, 0 none), its links, and
    whether it is a document of a Registry."""
    much = cited(state, path)
    held = [registry for registry in state.registries.values() if registry.holds(path)]
    return much, much > 1 and all(registry.check_links for registry in held), \
        any(registry.is_candidate(path) or registry.is_file for registry in held)


def judged_less(was: Mapping[str, Any], now: Mapping[str, Any], before: DesiredState | None, after: DesiredState,
                files: Iterable[str], held: Callable[[str], bool],
                cited: Callable[[DesiredState, str], int]) -> tuple[Less, ...]:
    """What `now` judges less than `was`: `before` and `after` are the same two, read; `before` is None where this build
    does not read the older schema, and each change of a storage is then told. Post: empty only where nothing is judged less."""
    told: list[Less] = []
    files = tuple(files)
    origin = moved_from(was, now, held)
    levels = {path: (level(before, origin(path), cited), level(after, path, cited)) for path in files} if before is not None else {}
    less = {path for path, (old, new) in levels.items() if any(b < a for a, b in zip(old, new))}
    named: set[str] = set()

    def matched(rule: Callable[[str], bool]) -> tuple[str, ...]:
        found = tuple(path for path in files if rule(path))
        named.update(found)
        return found

    storages = [(old, new) for old, new in _moved_paths(was, now)]
    for rank, (table, name) in enumerate(LISTS):
        kept: set[Any] = set()
        for lower in LISTS[:rank + 1]:
            kept.update(_table(was, lower[0]).get(lower[1], ()))
        rewritten = {_rewritten(item, storages) for item in kept if isinstance(item, str)}
        for item in _table(now, table).get(name, ()):
            if item in kept and not storages:
                continue
            out = matched(lambda path, item=item: _alone(after, table, name, item, path) and path in less)
            if item in kept or item in rewritten:
                if out:
                    told.append(Less(f"{table}.{name}: {item}", out))
            else:
                told.append(Less(f"{table}.{name} += {item}", tuple(path for path in files
                                                                    if _alone(after, table, name, item, path))))
    for item in _table(now, "links").get("untracked", ()):
        if item not in _table(was, "links").get("untracked", ()):
            told.append(Less(f"links.untracked += {item}"))
    told += _tables(was, now, ("global",), "global")
    if _table(was, "project").get("scope") != _table(now, "project").get("scope") and "scope" in _table(was, "project"):
        told.append(Less("project.scope"))
    for scope, table in _table(now, "scopes").items():
        if _table(was, "scopes").get(scope) != table:
            told.append(Less(f"scopes.{scope}"))
    old_registries, new_registries = _table(was, "registries"), _table(now, "registries")
    for key in sorted(set(old_registries) | set(new_registries)):
        base = f"registries.{key}"
        if key not in new_registries:
            told.append(Less(f"{base} is removed"))
            continue
        old, new = old_registries.get(key), new_registries[key]
        if new.get("check_links", True) is False and (old or {}).get("check_links", True) is not False:
            told.append(Less(f"{base}.check_links = false", matched(
                lambda path, key=key: after.registries[key].holds(path) and path in less) if before is not None else None))
        if old is None:
            continue
        told += _registry(base, old, new)
        old_storage, new_storage = _table(old, "storage"), _table(new, "storage")
        for item in new_storage.get("exclude", ()):
            if item not in old_storage.get("exclude", ()):
                told.append(Less(f"{base}.storage.exclude += {item}", matched(
                    lambda path, key=key, item=item: after.registries[key].contains(path) and wildmatch.matches(
                        item, after.registries[key].locator(path)))))
        if new.get("check_links", True) is False and old.get("check_links", True) is False and _widens(old_storage, new_storage):
            told.append(Less(f"{base}.check_links = false, over more files", matched(
                lambda path, key=key: path in less and after.registries[key].holds(path)) if before is not None else None))
        if new_storage.get("candidates", "all") == "named":
            told += [Less(f"{base}.storage.include -= {item}", matched(
                lambda path, key=key, item=item: path in less and after.registries[key].locator(path) == item))
                for item in old_storage.get("include", ()) if item not in new_storage.get("include", ())]
        if new_storage.get("candidates", "all") == "named" and old_storage.get("candidates", "all") != "named":
            told.append(Less(f"{base}.storage.candidates = named", matched(
                lambda path, key=key: path in less and after.registries[key].contains(path)) if before is not None else None))
        if before is None and old.get("storage") != new.get("storage"):
            told.append(Less(f"{base}.storage"))
    left: dict[str, list[str]] = {}
    for path in files:
        if path in less - named:
            left.setdefault(_holder(before, origin(path)) or _holder(after, path) or "", []).append(path)
    told += [Less(f"registries.{key}.storage", tuple(paths)) for key, paths in sorted(left.items())]
    return tuple(told)


def _holder(state: DesiredState, path: str) -> str | None:
    return next((key for key, registry in sorted(state.registries.items()) if registry.holds(path)), None)


def _widens(old: Mapping[str, Any], new: Mapping[str, Any]) -> bool:
    """Whether a storage of named candidates may hold a file at its place that it did not hold."""
    if old.get("candidates", "all") != "named":
        return False
    return new.get("candidates", "all") != "named" or old.get("file_name") != new.get("file_name") \
        or any(item not in old.get("include", ()) for item in new.get("include", ()))


def _moved_paths(was: Mapping[str, Any], now: Mapping[str, Any]) -> list[tuple[str, str]]:
    out = []
    for key, new in _table(now, "registries").items():
        before = _table(_table(was, "registries").get(key, {}), "storage").get("path")
        path = _table(new, "storage").get("path")
        if before is not None and before != path:
            out.append((before, path))
    return out


def _rewritten(item: str, moves: list[tuple[str, str]]) -> str:
    for before, after in moves:
        if item == before or item.startswith(before + "/"):
            return after + item[len(before):]
    return item


def _alone(state: DesiredState, table: str, name: str, item: str, path: str) -> bool:
    return path == item if name == "debt" else wildmatch.matches(item, path)


def _tables(was: Mapping[str, Any], now: Mapping[str, Any], names: tuple[str, ...], text: str) -> list[Less]:
    """The global registry's table: its keys by their class; nothing where it is added."""
    old, new = _table(was, *names), _table(now, *names)
    if not old:
        return []
    if not new:
        return [Less(f"{text} is removed")]
    told = [Less(f"{text}.files -= {item}") for item in old.get("files", ()) if item not in new.get("files", ())]
    if old.get("cite_policy", "relaxed") == "strict" != new.get("cite_policy", "relaxed"):
        told.append(Less(f"{text}.cite_policy"))
    return told + [Less(f"{text}.{key}") for key in ("prefix", "rows") if old.get(key) != new.get(key)]


def _registry(base: str, old: Mapping[str, Any], new: Mapping[str, Any]) -> list[Less]:
    told = [Less(f"{base}.names -= {item}") for item in old.get("names", ()) if item not in new.get("names", ())]
    if old.get("cite_policy", "relaxed") == "strict" != new.get("cite_policy", "relaxed"):
        told.append(Less(f"{base}.cite_policy"))
    if old.get("lifetime", DURABLE) != new.get("lifetime", DURABLE):
        told.append(Less(f"{base}.lifetime"))
    told += [Less(f"{base}.{key}") for key in ("prefix", "document", "rows") if old.get(key) != new.get(key)]
    told += [Less(f"{base}.reused.{number}") for number, commit in _table(new, "reused").items()
             if _table(old, "reused").get(number) != commit]
    shapes = old.get("shape"), new.get("shape")
    if shapes[0] is not None and shapes[0] != shapes[1] and not tightens(*shapes, old.get("lifetime", DURABLE) == DURABLE):
        told.append(Less(f"{base}.shape"))
    return told


def unclassed(schema: Mapping[str, Any]) -> list[str]:
    """The keys of the configuration's JSON schema that have no class."""
    defs = schema["$defs"]
    out: list[str] = []

    def walk(node: Mapping[str, Any], path: tuple[str, ...]) -> None:
        while "$ref" in node:
            node = defs[node["$ref"].rsplit("/", 1)[-1]]
        if path in CLASSES:
            return
        below = {**{(name,): value for name, value in node.get("properties", {}).items()}}
        if isinstance(node.get("additionalProperties"), Mapping):
            below[("*",)] = node["additionalProperties"]
        if not below:
            out.append(".".join(path))
        for step, value in below.items():
            walk(value, path + step)
    walk(defs["registries"], ())
    return out
