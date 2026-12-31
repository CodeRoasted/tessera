"""What a change of the configuration stops judging (ADR-8.2), a pure function of two configurations and of the files of a
tree; which file with no number a change adds (ADR-8.2); and the configuration as the arms of `check` read it."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from typing import Any

from ..documents.shapes import tightens
from ..foundation import deal
from ..foundation.slug import DEFAULT_POLICY
from . import wildmatch
from .changes import item_moved, storage_moves
from .config import (CANDIDATES_ALL, CANDIDATES_NAMED, CANDIDATES_NUMBERED, DURABLE, GLOBAL_KEY, GLOBAL_PREFIX, REGISTRIES_FILE,
                     RELAXED, ROOT, STRICT, DesiredState, rewrite_prefix)

LISTS = (("citations", "exclude"), ("citations", "history"), ("citations", "debt"))
"""The lists that take files out of what is judged, from the one that judges least to the one that judges most."""
NARROWER = (CANDIDATES_ALL, CANDIDATES_NUMBERED, CANDIDATES_NAMED)
"""The values of `candidates`, from the one that takes the most files to the one that takes the fewest."""
TOLD_WHEN_CHANGED: Mapping[str, Any] = {"prefix": None, "document": None, "rows": None, "lifetime": DURABLE,
                                        "reused": None, "counter_start": None}
"""The keys of a Registry that are told when they change at all, each with its default."""
GLOBAL_TOLD_WHEN_CHANGED: Mapping[str, Any] = {"key": GLOBAL_KEY, "prefix": GLOBAL_PREFIX, "rows": None}

Table = Mapping[str, Any]
Cited = Callable[[DesiredState, str], int]


@dataclass(frozen=True)
class Less:
    """One thing that a change judges no more, or less: the key, the change of its value, and the files that it bears on,
    None where it names none."""

    path: tuple[str, ...]
    change: str
    files: tuple[str, ...] | None = None
    judged_before: bool = True
    item: str | None = None
    """The item of the list at `path` that the change adds."""

    @property
    def key(self) -> str:
        return ".".join(self.path)


@dataclass(frozen=True)
class Level:
    """How much one configuration judges one file."""

    citations: int
    links: bool
    document: bool

    def falls_to(self, now: "Level") -> bool:
        return now.citations < self.citations or now.links < self.links or now.document < self.document


@dataclass(frozen=True)
class _Moves:
    """The storage paths that a change moves, each with the new one, and the files that it moves byte for byte."""

    storages: tuple[tuple[str, str], ...]
    files: Mapping[str, str]

    def origin(self, path: str, stood: Callable[[str], bool]) -> str:
        """The path at which the file at `path` stood before the change, itself where it stood at no other."""
        for before, after in self.storages:
            origin = rewrite_prefix(path, after, before) if after != ROOT else f"{before}/{path}"
            if origin != path and stood(origin):
                return origin
        return self.files.get(path, path)


def _table(document: Any, *names: str) -> Table:
    for name in names:
        document = document.get(name) if isinstance(document, Mapping) else None
    return document if isinstance(document, Mapping) else {}


def _items(table: Table, name: str) -> tuple[Any, ...]:
    listed = table.get(name)
    return tuple(listed) if isinstance(listed, (list, tuple)) else ()


def _added(old: Table, new: Table, name: str) -> list[Any]:
    return [item for item in _items(new, name) if item not in _items(old, name)]


def _level(state: DesiredState, path: str, cited: Cited) -> Level:
    held = [registry for registry in state.registries.values() if registry.holds(path)]
    citations = cited(state, path)
    return Level(citations, citations > 1 and all(registry.check_links for registry in held),
                 any(registry.is_file or registry.is_candidate(path) for registry in held))


def _shape_loosened(old: Table, new: Table) -> bool:
    was, now = old.get("shape", {}), new.get("shape", {})
    return was != now and not tightens(was, now, old.get("lifetime", DURABLE) == DURABLE)


def _more_candidates(old: Table, new: Table) -> bool:
    """Whether a storage whose candidates are named may take a file, at the place where it stood, that it did not take."""
    was, now = (NARROWER.index(table.get("candidates", CANDIDATES_ALL)) for table in (old, new))
    return was > 0 and (now < was or old.get("file_name") != new.get("file_name") or bool(_added(old, new, "include")))


def _unlisted(base: tuple[str, ...], old: Table, new: Table, name: str) -> Iterator[Less]:
    return (Less((*base, name), f"-= {item}") for item in _added(new, old, name))


def _changed(base: tuple[str, ...], old: Table, new: Table, defaults: Table) -> Iterator[Less]:
    if old.get("cite_policy", RELAXED) == STRICT != new.get("cite_policy", RELAXED):
        yield Less((*base, "cite_policy"), f"= {new.get('cite_policy', RELAXED)}")
    yield from (Less((*base, name), "changed") for name, default in defaults.items()
                if old.get(name, default) != new.get(name, default))


def _keys(was: Table, now: Table) -> Iterator[Less]:
    """The parts that name no file, each read from the two documents alone."""
    yield from (Less(("links", "untracked"), f"+= {item}", item=item)
                for item in _added(_table(was, "links"), _table(now, "links"), "untracked"))
    yield from _changed(("project",), _table(was, "project"), _table(now, "project"),
                        {"slugs": DEFAULT_POLICY, "scope": None})
    yield from _changed(("scopes",), _table(was, "scopes"), _table(now, "scopes"),
                        dict.fromkeys(sorted({*_table(was, "scopes"), *_table(now, "scopes")})))
    if "global" in was:
        old, new = _table(was, "global"), _table(now, "global")
        if new:
            yield from _unlisted(("global",), old, new, "files")
            yield from _changed(("global",), old, new, GLOBAL_TOLD_WHEN_CHANGED)
        else:
            yield Less(("global",), "removed")
    for key, old in sorted(_table(was, "registries").items()):
        base, new = ("registries", key), _table(now, "registries", key)
        if new:
            yield from _unlisted(base, old, new, "names")
            yield from _changed(base, old, new, TOLD_WHEN_CHANGED)
            if _shape_loosened(old, new):
                yield Less((*base, "shape"), "changed")
        else:
            yield Less(base, "removed")


def _listed(name: str, item: str, path: str) -> bool:
    return path == item if name == "debt" else wildmatch.matches(item, path)


def _taken(now: Table, path: str) -> tuple[tuple[str, str], str] | None:
    """The first item of `LISTS` that takes the file at `path`, with its list."""
    return next((((table, name), item) for table, name in LISTS for item in _items(_table(now, table), name)
                 if _listed(name, item, path)), None)


def _taken_by_citations(was: Table, now: Table, moves: _Moves, files: tuple[str, ...]) -> Iterator[Less]:
    judged_as_little: set[Any] = set()
    for table, name in LISTS:
        judged_as_little |= {each for item in _items(_table(was, table), name) for each in (item, item_moved(item, moves.storages))}
        for item in _items(_table(now, table), name):
            if item not in judged_as_little:
                yield Less((table, name), f"+= {item}", tuple(path for path in files if _listed(name, item, path)), item=item)


def _taken_by_storage(was: Table, now: Table, after: DesiredState, files: tuple[str, ...],
                      unlinked: Callable[[str], bool], undocumented: Callable[[str], bool]) -> Iterator[Less]:
    for key, new in sorted(_table(now, "registries").items()):
        old, registry, base = _table(was, "registries", key), after.registries[key], ("registries", key)
        before, storage = _table(old, "storage"), _table(new, "storage")
        silent = new.get("check_links", True) is False
        if silent and (old.get("check_links", True) is not False or _more_candidates(before, storage)):
            wider = "" if old.get("check_links", True) is not False else ", over more files"
            yield Less((*base, "check_links"), f"= false{wider}",
                       tuple(path for path in files if registry.holds(path) and unlinked(path)))
        if not old:
            continue
        below = tuple(path for path in files if registry.contains(path)) if before != storage else ()
        yield from (Less((*base, "storage", "exclude"), f"+= {item}",
                         tuple(path for path in below if wildmatch.matches(item, registry.locator(path))), item=item)
                    for item in _added(before, storage, "exclude"))
        candidates = storage.get("candidates", CANDIDATES_ALL)
        if candidates == CANDIDATES_ALL:
            continue
        yield from (Less((*base, "storage", "include"), f"-= {item}",
                         tuple(path for path in below if registry.locator(path) == item and undocumented(path)))
                    for item in _added(storage, before, "include"))
        if NARROWER.index(candidates) > NARROWER.index(before.get("candidates", CANDIDATES_ALL)):
            yield Less((*base, "storage", "candidates"), f"= {candidates}",
                       tuple(path for path in below if undocumented(path)))


def _holder(state: DesiredState, path: str) -> str | None:
    return next((key for key, registry in sorted(state.registries.items()) if registry.holds(path)), None)


def _levels(before: DesiredState, after: DesiredState, files: Iterable[str], cited: Cited,
            origin: Callable[[str], str]) -> dict[str, tuple[Level, Level]]:
    """Each of `files` that `after` judges less than `before` judged it where it stood, with the two levels."""
    pairs = {path: (_level(before, origin(path), cited), _level(after, path, cited)) for path in files}
    return {path: (was, now) for path, (was, now) in pairs.items() if was.falls_to(now)}


@deal.ensure(lambda _: bool(_.result) or _.before is None or not _levels(
    _.before, _.after, _.files, _.cited, lambda path: moves_of(_.was, _.now, _.moved).origin(path, _.stood)),
    message="silent only where no file is judged less")
@deal.ensure(lambda _: all(set(part.files or ()) <= set(_.files) for part in _.result), message="a part names files of the tree")
def judged_less(was: Table, now: Table, before: DesiredState | None, after: DesiredState, files: tuple[str, ...],
                stood: Callable[[str], bool], cited: Cited, moved: Mapping[str, str] | None = None) -> tuple[Less, ...]:
    """What the configuration `now` judges less than `was`, over the `files` of the tree: `before` and `after` are the two as
    this build reads them, `before` None where it cannot; `stood` says that a file stood at a path before the change, and
    `moved` gives, for each file moved byte for byte, that path."""
    moves = moves_of(was, now, moved)

    def origin(path: str) -> str:
        return moves.origin(path, stood)

    less = _levels(before, after, files, cited, origin) if before is not None else dict.fromkeys(files)

    def falls(name: str) -> Callable[[str], bool]:
        return lambda path: path in less and (less[path] is None or getattr(less[path][1], name) < getattr(less[path][0], name))

    named = [*_taken_by_citations(was, now, moves, files), *_keys(was, now),
             *_taken_by_storage(was, now, after, files, falls("links"), falls("document"))]
    told = {path for part in named for path in part.files or ()}
    if before is None:
        named += [Less(("registries", key, "storage"), "changed") for key, new in sorted(_table(now, "registries").items())
                  if key in _table(was, "registries") and _table(was, "registries", key, "storage") != new.get("storage")]
    else:
        left: dict[str, list[str]] = {}
        entered: dict[tuple[tuple[str, str], str], list[str]] = {}
        for path in less.keys() - told:
            if falls("citations")(path) and (list_item := _taken(now, path)) is not None:
                entered.setdefault(list_item, []).append(path)
                continue
            holder = _holder(before, origin(path)) or _holder(after, path)
            if holder is None or holder in _table(now, "registries"):
                left.setdefault(holder or "", []).append(path)
        named += [Less(at, f": {item}", tuple(sorted(paths)), item=item) for (at, item), paths in sorted(entered.items())]
        named += [Less(("registries", key, "storage") if key else ("citations",), "changed", tuple(sorted(paths)))
                  for key, paths in sorted(left.items())]
    return tuple(replace(part, judged_before=part.files is None or any(path in less and stood(origin(path)) for path in part.files))
                 for part in named)


def moves_of(was: Table, now: Table, moved: Mapping[str, str] | None) -> _Moves:
    return _Moves(storage_moves({REGISTRIES_FILE: was}, {REGISTRIES_FILE: now}), moved or {})


@deal.ensure(lambda _: set(_.result) == {key for key, registry in _.after.registries.items() if registry.is_candidate(_.path)},
             message="each Registry that takes the path has an answer, and no other")
@deal.ensure(lambda _: not (_.stood and any(_.result.values())), message="a file that stood is never refused")
def unnumbered(after: DesiredState, before: DesiredState | None, path: str, stood: bool) -> dict[str, bool]:
    """For each Registry whose candidate the file with no number at `path` is under the configuration `after`, whether the
    change adds it: it did not stand, and the configuration `before` took its path already (ADR-8.2)."""
    earlier = before.registries if before is not None else {}
    return {key: not stood and key in earlier and earlier[key].is_candidate(path)
            for key, registry in after.registries.items() if registry.is_candidate(path)}


def arms_read(state: DesiredState) -> DesiredState:
    """`state` with no value for a key that no verdict reads (ADR-8.2)."""
    return replace(state, project="", adopt_on_commit=False, draft_all=False, mcp=None, source=None,
                   names=replace(state.names, title="") if state.names is not None else None,
                   registries={key: replace(registry, title="", description=None, max_age=None)
                               for key, registry in state.registries.items()})
