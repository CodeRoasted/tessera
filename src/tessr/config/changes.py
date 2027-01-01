"""What one configuration changes in another, by the words of the stamp (ADR-8.2, ADR-26.2.20): a description, which refuses
nothing and chooses no configuration. Each configuration is read as plain TOML."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..foundation import deal
from ..foundation.wire import CONFIGURATION_VERBS, DECLARATION_VERBS, REGISTRIES_FILE
from .config import CANDIDATES_ALL, DIRECTORY, GLOBAL_KEY, GLOBAL_PREFIX, REWRITTEN_LISTS, SCHEMA_VERSION, rewrite_prefix
from .template import DEFAULT_TEMPLATE

Documents = dict[str, dict[str, Any]]

TREE_SOURCE = "tree"
NAMING_KEYS = ("title", "names", "description")
"""The keys of a registry kept that a declaration may change (ADR-23.2.6): its names and its meaning."""
REDECLARABLE = ("storage", "document", "rows", "shape", "check_links")
"""The keys of a Registry's table that a redeclaration changes (ADR-8.2)."""
FORM_TABLES = ("document", "rows")
"""A registry's tables that declare its forms (ADR-8.2): its Document form and its Row form."""
PLACE_KEYS = ("path", "kind", "file_name")
"""The keys of a storage that say where an Entry stands: an adoption beside a change of one waits for its landing
(ADR-26.2.21)."""
PLACING_KEYS = (*PLACE_KEYS, "candidates")
"""The keys of a storage that a relocation changes (UGD-7.1)."""


@dataclass(frozen=True)
class Change:
    """What the judged tree's configuration changes: the judged tree's kind (`staged`, `worktree` or `commit`, never the
    `--tree` argument as typed), and the registries, or for `changes` the dotted keys, of each word of the stamp."""

    tree: str
    declares: tuple[str, ...] = ()
    redeclares: tuple[str, ...] = ()
    edits: tuple[str, ...] = ()
    removes: tuple[str, ...] = ()
    relocates: tuple[str, ...] = ()
    reforms: tuple[str, ...] = ()
    changes: tuple[str, ...] = ()
    renames: tuple[tuple[str, str], ...] = ()
    """The primary name, the first of `names`, of each registry of `edits` that renames it, before and after
    (ADR-23.2.6)."""
    recandidates: tuple[str, ...] = ()
    """The registries of `relocates` whose `candidates` change (ADR-8.2): such a change moves no file, so the files it puts
    in or out of the Registry are no changed path, and `--changed` judges as the full check does."""
    default_schema: int | None = None
    """The default branch's schema where the tree raises it, a schema bump."""
    first: bool = False
    """Whether it is the first configuration, the default branch holding none (ADR-8.2): every Registry it declares is
    judged as its initialisation, the fetch shown or not, since no Ledger exists before it lands."""

    @property
    def bumps(self) -> bool:
        return self.default_schema is not None

    def to_json(self) -> dict[str, Any]:
        bump = {"default_schema": self.default_schema, "tool_schema": SCHEMA_VERSION} if self.bumps else {}
        said = {verb: list(getattr(self, verb)) for verb in CONFIGURATION_VERBS}
        declares = any(said[verb] for verb in DECLARATION_VERBS)
        return {"source": TREE_SOURCE, "tree": self.tree, **bump,
                **{verb: named for verb, named in said.items() if named or declares and verb in DECLARATION_VERBS}}


def flat(node: Any, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], Any]:
    """A TOML document's leaves by dotted path; an array is a leaf."""
    if not isinstance(node, dict):
        return {path: node}
    out: dict[tuple[str, ...], Any] = {}
    for key, value in node.items():
        out.update(flat(value, (*path, key)))
    return out


def registries_of(documents: Documents) -> dict[str, dict[str, Any]]:
    table = documents.get(REGISTRIES_FILE, {}).get("registries")
    return {key: value for key, value in table.items() if isinstance(value, dict)} if isinstance(table, dict) else {}


def storages(documents: Documents) -> dict[str, dict[str, Any]]:
    return {key: decl["storage"] for key, decl in registries_of(documents).items() if isinstance(decl.get("storage"), dict)}


def global_key(judged: Documents) -> str:
    """The ledger key the judged `[global]` table names, its default when it names none."""
    table = judged.get(REGISTRIES_FILE, {}).get("global")
    key = table.get("key", GLOBAL_KEY) if isinstance(table, dict) else GLOBAL_KEY
    return key if isinstance(key, str) else GLOBAL_KEY


def _ledgers(documents: Documents) -> set[str]:
    return {*registries_of(documents), *([global_key(documents)] if "global" in documents.get(REGISTRIES_FILE, {}) else [])}


def _recandidated(before: dict[str, Any], after: dict[str, Any]) -> bool:
    return before.get("kind") == after.get("kind") == DIRECTORY \
        and before.get("candidates", CANDIDATES_ALL) != after.get("candidates", CANDIDATES_ALL)


def _replaced(before: dict[str, Any], after: dict[str, Any]) -> bool:
    return any(before.get(name) != after.get(name) for name in ("path", "kind")) or _recandidated(before, after) or \
        after.get("kind") == DIRECTORY and before.get("file_name", DEFAULT_TEMPLATE) != after.get("file_name", DEFAULT_TEMPLATE)


def relocated_keys(was: Documents, now: Documents) -> list[str]:
    """The registries whose storage path, kind, directory file-name template or `candidates` change (UGD-7.1)."""
    before, after = storages(was), storages(now)
    return sorted(key for key in before.keys() & after.keys() if _replaced(before[key], after[key]))


def storage_moves(was: Documents, now: Documents) -> tuple[tuple[str, str], ...]:
    """Each storage path that `now` changes, with the new one."""
    before, after = storages(was), storages(now)
    places = [(before[key].get("path"), after[key].get("path")) for key in sorted(before.keys() & after.keys())]
    return tuple((old, new) for old, new in places if old and new and old != new)


def item_moved(item: str, moves: tuple[tuple[str, str], ...]) -> str:
    """The item of a list of `REWRITTEN_LISTS` as the storage moves rewrite it (UGD-7.1)."""
    for old, new in moves:
        item = rewrite_prefix(item, old, new)
    return item


def _kind(declaration: dict[str, Any]) -> Any:
    storage = declaration.get("storage")
    return storage.get("kind") if isinstance(storage, dict) else None


def _reformed(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Whether a registry's form changes: a change of kind brings its own `rows` table, a relocation's part."""
    return before.get("document") != after.get("document") \
        or before.get("rows") != after.get("rows") and _kind(before) == _kind(after)


def _edited(was: Documents, now: Documents) -> set[str]:
    before, after = registries_of(was), registries_of(now)
    named = {key for key in before.keys() & after.keys()
             if any(before[key].get(name) != after[key].get(name) for name in (*NAMING_KEYS, "prefix"))}
    old, new = was[REGISTRIES_FILE].get("global"), now[REGISTRIES_FILE].get("global")
    if isinstance(old, dict) and isinstance(new, dict) and global_key(was) == global_key(now) \
            and old.get("prefix", GLOBAL_PREFIX) != new.get("prefix", GLOBAL_PREFIX):
        named.add(global_key(now))
    return named


def _primary(table: dict[str, Any]) -> str | None:
    names = table.get("names")
    return names[0] if isinstance(names, list) and names and isinstance(names[0], str) else None


def _dotted(path: tuple[str, ...]) -> tuple[str, ...]:
    """The key that the stamp names for the leaf at `path`: a key of a registry, or of its storage table, else a key of a
    top-level table."""
    if path[0] != "registries":
        return path[:2]
    return path[:4] if path[2:3] == ("storage",) else path[:3]


@deal.ensure(lambda _: not _.result.declares or not set(_.result.declares) & set(_.result.removes),
             message="no key is both declared and removed")
@deal.ensure(lambda _: (_.was == _.now) <= (_.result == Change(_.tree)), message="the same configuration changes nothing")
def changed(tree: str, was: Documents, now: Documents, holds_entry: Callable[[str], bool]) -> Change:
    """What the configuration `now` of the judged tree of kind `tree` changes in `was`; `holds_entry` says that the Ledger
    of a registry holds a row, asked only of one whose table changes."""
    before, after = registries_of(was), registries_of(now)
    kept = {key for key in before.keys() & after.keys() if before[key] != after[key]}
    redeclared = {key for key in kept if any(before[key].get(name) != after[key].get(name) for name in REDECLARABLE)
                  and before[key].get("prefix") == after[key].get("prefix") and not holds_entry(key)}
    declares, removes = _ledgers(now) - _ledgers(was), _ledgers(was) - _ledgers(now)
    edits = _edited(was, now)
    relocates = [key for key in relocated_keys(was, now) if key not in redeclared]
    reforms = {key for key in kept - redeclared if _reformed(before[key], after[key])}
    old, new = flat(was[REGISTRIES_FILE]), flat(now[REGISTRIES_FILE])
    for name in REWRITTEN_LISTS:
        if isinstance(items := old.get(("citations", name)), list):
            old["citations", name] = [item_moved(item, storage_moves(was, now)) for item in items]
    others = {_dotted(path) for path in old.keys() | new.keys() if old.get(path) != new.get(path)}
    whole = {("registries", key) for key in declares | removes} | {("schema",)}
    if global_key(now) in declares or global_key(was) in removes:
        whole.add(("global",))
    named = {*(("registries", key, name) for key in edits for name in (*NAMING_KEYS, "prefix")), ("global", "prefix"),
             *(("registries", key, name) for key in redeclared for name in REDECLARABLE),
             *(("registries", key, "storage", name) for key in relocates for name in PLACING_KEYS),
             *(("registries", key, name) for key in reforms for name in FORM_TABLES),
             *(("registries", key, "rows") for key in relocates if _kind(before[key]) != _kind(after[key]))}
    rest = sorted(path for path in others if not any(path[:length] in whole | named for length in range(1, len(path) + 1)))
    primaries = [(_primary(before[key]), _primary(after[key])) for key in sorted(edits & kept)]
    return Change(tree, tuple(sorted(declares)), tuple(sorted(redeclared)), tuple(sorted(edits)), tuple(sorted(removes)),
                  tuple(relocates), tuple(sorted(reforms)), tuple(map(".".join, rest)),
                  tuple((name, other) for name, other in primaries if name and other and name != other),
                  tuple(key for key in relocates if _recandidated(storages(was)[key], storages(now)[key])))
