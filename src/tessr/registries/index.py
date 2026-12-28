"""The derived local index: `$GIT_DIR/tessera/index/<build>/`, per clone, never committed,
never pushed, never the source of truth. `<build>` is the build digest (`build_digest`), so a record is read
only by the build that wrote it (ADR-6.2), and within the build every record is keyed by everything else its value
depends on (judged commit, locators, form and declaration), so a changed input reads as a miss and is recomputed,
never patched; deleting the directory changes no answer, only latency. The digest of each object view that a
record was read through is in every key but those of the kinds made from texts alone (`FROM_TEXTS`).

Record kinds:
- `walks`: per registry storage path, locator set and judged-tree slot, the move-following tracks at
  the last walked tip, from which the next walk continues when that tip is on the new tip's
  first-parent chain (`history.walk`);
- `nodes`: per (document bytes, entry id, form key), the address table of the document, each node
  with its title (UGD-8.3; the root's, its root title heading);
- `rows`: per (file bytes, row form, prefix, peer prefixes, slug policy), a file registry's row table; `row-history`:
per (tip, file path, the same keys), every row key the file held on the
  tip's first-parent chain (an absent row is pending until its key has existed); `row-removals`: per (tip,
  file path, the same keys), every row key the file held on the tip's first-parent chain, whether the tip holds it,
  and the commits after which it was last absent (`entries._row_removals`, ADR-10.2);
- `declarations`: per (document object, entry id, form key), the line of an entry document's root title heading,
  where it declares its own id (UGD-8.2; `citations.py`), keyed by the git blob id (for working-tree bytes, the id git
  would give them) so an unchanged document is never read again to find it;
- `evidence`: per (path, file bytes), what a draft reads of one file of the
  Citation scope, its tokens, its links and its root title (ADR-26.2.26; `service._Readings`), so a repeated draft
  parses no file it read;
- `sizes`: per (document blob, or heading row bytes, and form key), an entry's sizes as its shape's caps count them,
  read for the ratchet from the baseline's tree (`held.Held.sizes`, ADR-21.2);
- `baseline-texts`: per (commit, storage path), the digests each markdown file of the storage is compared by
  (`held.Text`, ADR-21.2);
- `ledger-records`: per registry, every locator and blob its Ledger recorded for each number, oldest first, up to the
  head it names, from which the next read continues when that head stands on the new head's line
  (`recorded_documents.recorded`);
- `recorded-titles`: per registry, the title of each text its Ledger recorded, by blob; `titles`: per blob, the title of
  one other document (`recorded_documents.RecordedDocuments`);
- the citation table's `citations` and the identity judge's records (`identity.py`, `citations.py`).

Serialisation is canonical JSON (sorted keys, no insignificant whitespace) and one newline, so two clones
holding the same inputs hold byte-identical files.

Durability (AC-194): a record is written to a temporary file in its own directory and renamed into place, with no
`fsync`. A record is derived and rebuildable, so losing one costs only its recomputation; what a record must never
be is wrong. The rename keeps a killed process from leaving a partial record under the final name, and a power loss
that still leaves one there (an empty file, a truncated one, zero blocks) is caught by the reader, which accepts a
record only when its bytes end with one newline and hold no other, parse as JSON and carry the requested key:
anything else is a miss, recomputed by the request that needed it and written in its place. Temporary files a killed
writer left are deleted by `sweep_temporaries`, which the engine runs at start once it holds its lock.

Pruning (ADR-6.2, `prune`): the engine, at its start and holding its lock, renames every entry of `index/` other
than its build's directory to `index/.prune-<random hex>`, and a background thread deletes every `.prune-*` entry;
at most once in 24 hours, timed by its build's `PRUNED` file, which the pass writes when it ends, the same thread
deletes every record of the build whose modification time is more than 30 days before the engine started. A record's
modification time is when it was last written or last read from disk: a read that misses the record cache and
accepts the record sets it (a view that writes nothing sets none), so a record in use is never pruned. A deleted
record is a miss, recomputed by the request that needs it: no answer depends on pruning.

The record cache (AC-197): the engine's index keeps the records it reads and writes, decoded, in one cache keyed by
kind and canonical key, bounded by a byte budget counted in the records' encoded size (`RECORD_CACHE_BYTES`, set by
`TESSR_RECORD_CACHE_BYTES`; 0 caches nothing), the least recently requested record that no request in flight holds
evicted first, shared by the request threads under one lock. A key names everything its value depends on, so no
entry is ever stale; a cached value is immutable (`FrozenDict`, `FrozenList`, a frozen `RowTable`), so nothing a
request does to an answer reaches a later request. A file registry's row table is cached as its objects. `clear` empties the cache with the directory, and
so does the first request after the directory was deleted or replaced under the engine (`begin_request`), so a
deleted index reads as cold, as it does with no engine running.

Progress (ADR-3.4, *A judgement that derives records is progress too*): each record a request writes that the index
did not hold, no file standing at its path before the write, is told to what `deriving` set for the request, on every
thread its context is copied to. A put that finds its record held, a value a request only memoises, and a view that
writes nothing tell nothing."""

from __future__ import annotations

import contextlib
import contextvars
import copy
import hashlib
import json
import os
import secrets
import itertools
import sys
import threading
import time
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any, Callable, Iterator

from ..documents.forms import DocumentForm, FormError, form_key, node_table
from ..documents.rows import FileRow, RowTable, read_rows
from ..foundation import clonefiles, environment
from ..foundation.errors import visible
from ..foundation.gitio import Git, failed, remembered
from ..foundation.runtime import read_bytes, remove, remove_tree, rename, freshen, write_atomic
from ..foundation.opened import make_folder
from ..foundation.leftout import reading
from ..foundation.wire import build_digest, canonical_json
from .history import Track

INDEX_DIR = "index"
TEMPORARY_SUFFIX = ".tmp"
FROM_TEXTS = frozenset({"nodes", "rows", "node-facts", "row-facts", "lineage", "citations", "scope", "names",
                        "declarations", "sizes", "anchors", "heading-anchors", "words", "prose", "evidence"})
"""The kinds of record made from texts alone, each with its id or its digest in the key. Every other kind's key also
holds the digest of each object view it was read through (ADR-29.2.5), so a kind missing here is computed again, and never wrong."""
PRUNE_PREFIX = ".prune-"
PRUNED_FILE = "PRUNED"
PRUNE_AGE_SECONDS = 30 * 86400
"""A record not read or written for this long before the engine started is pruned (ADR-6.2)."""
PRUNE_INTERVAL_SECONDS = 24 * 3600
"""The age pass runs at most once in this long, timed by its build's `PRUNED` file (ADR-6.2)."""


def _refuse(*args: Any, **kwargs: Any) -> None:
    raise TypeError("a cached index record is immutable")


class FrozenDict(dict):
    """A decoded record's object as the cache holds it: a dict no caller can change, equal to and encoded as a
    dict."""

    __setitem__ = __delitem__ = __ior__ = clear = pop = popitem = setdefault = update = _refuse


class FrozenList(list):
    """A decoded record's array as the cache holds it: a list no caller can change, equal to and encoded as a
    list."""

    __setitem__ = __delitem__ = __iadd__ = __imul__ = append = clear = extend = insert = pop = remove = _refuse
    reverse = sort = _refuse


def freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return FrozenDict((name, freeze(item)) for name, item in value.items())
    if isinstance(value, list):
        return FrozenList(freeze(item) for item in value)
    return value


_DERIVED: contextvars.ContextVar[Callable[[], None] | None] = contextvars.ContextVar("tessr_record_derived",
                                                                                   default=None)
"""What a record the request writes and the index did not hold is told to (`deriving`)."""


@contextlib.contextmanager
def deriving(told: Callable[[], None]) -> Iterator[None]:
    """Within it, each record this context writes that the index did not hold is told to `told` (ADR-3.4), on every
    thread the context is copied to."""
    token = _DERIVED.set(told)
    try:
        yield
    finally:
        _DERIVED.reset(token)


_REQUESTS = itertools.count(1)
_REQUEST: contextvars.ContextVar[tuple[int, int | None] | None] = contextvars.ContextVar("tessr_record_request",
                                                                                        default=None)
"""The request a record cache charges what it reads or stores to, and the request begun before it
(`RecordCache.begin`)."""


class RecordCache:
    """Decoded records by (kind, canonical key), least recently requested first, holding at most `budget` encoded
    bytes; `hits` and `misses` count the lookups since the engine started. It resists a scan (ADR-3.2, AC-197): to
    admit a record it missed, a request (`begin`, in the context that serves it) may evict only a record that neither
    it nor the request begun before it has read or stored, least recently requested first; when no such record is
    left, the miss is not admitted. A working set over the budget keeps a budget's worth of itself, the next identical
    request is served every record of it that it asks for, in whatever order, and a record no request asks for twice in
    a row leaves at the next miss that needs its room."""

    def __init__(self, budget: int):
        self.budget = budget
        self.held = 0
        self.hits = 0
        self.misses = 0
        self._entries: OrderedDict[tuple[str, bytes], tuple[Any, int, int | None]] = OrderedDict()
        """Each record's value, encoded size and the request that last read or stored it, least recent first."""
        self._requested: Counter[int] = Counter()
        """The bytes each request holds, by request, for the requests that still hold one."""
        self._lock = threading.Lock()
        self._begun: int | None = None
        """The request begun last on this cache."""

    def begin(self) -> None:
        """A new request starts in this context: the records it reads or stores from now on are its own, on every
        thread its context is copied to (the attribution pool's tasks run in a copy of the request's); the request
        begun before it on this cache is kept beside it."""
        with self._lock:
            request = next(_REQUESTS)
            _REQUEST.set((request, self._begun))
            self._begun = request

    def _request(self) -> int | None:
        """The request this context serves; None outside one."""
        found = _REQUEST.get()
        return found[0] if found is not None else None

    def _protected(self) -> tuple[int, ...]:
        """The requests whose records a miss of this context may not evict: its own and the one begun before it;
        none outside a request."""
        found = _REQUEST.get()
        return () if found is None else tuple(request for request in found if request is not None)

    def _own(self, slot: tuple[str, bytes], value: Any, size: int, request: int | None) -> None:
        """`slot` held as the most recently requested record, charged to the latest request that read or stored it,
        `request` unless a later one already has; nothing changes once the request's reader has failed
        (ADR-29.2.2)."""
        if failed():
            return
        previous = self._entries.get(slot)
        if previous is not None and previous[2] is not None and (request is None or previous[2] > request):
            request = previous[2]
        self._drop(slot)
        self._entries[slot] = (value, size, request)
        self.held += size
        if request is not None:
            self._requested[request] += size

    def _drop(self, slot: tuple[str, bytes]) -> None:
        """`slot` no longer held, its size no longer charged to its request; a removal, made even once the request's
        reader has failed, since it keeps nothing a failed request computed (ADR-29.2.2)."""
        previous = self._entries.pop(slot, None)
        if previous is None:
            return
        _, size, owner = previous
        self.held -= size
        if owner is not None:
            self._requested.subtract({owner: size})
            if not self._requested[owner]:
                del self._requested[owner]

    def get(self, slot: tuple[str, bytes]) -> Any:
        with self._lock:
            found = self._entries.get(slot)
            if found is None:
                self.misses += 1
                return None
            self.hits += 1
            self._own(slot, found[0], found[1], self._request())
            return found[0]

    def put(self, slot: tuple[str, bytes], value: Any, size: int) -> None:
        """`value` held under `slot`, evicting past the budget only records that neither this request nor the one
        begun before it has read or stored, least recently requested first; not held when those leave no room for it,
        nor once the request's reader has failed (ADR-29.2.2)."""
        if value is None or size > self.budget or failed():
            return
        protected = self._protected()
        with self._lock:
            previous = self._entries.get(slot)
            kept = sum(self._requested[request] for request in protected)
            if previous is not None and previous[2] in protected:
                kept -= previous[1]
            if kept + size > self.budget:
                return
            self._own(slot, value, size, self._request())
            while self.held > self.budget:
                self._drop(next(held for held, (_, _, owner) in self._entries.items() if owner not in protected))

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._requested.clear()
            self.held = 0


UNREAD_ROWS = RowTable((), (), ())
"""The row table of a file no reader could read, told by its identity (`DerivedIndex.rows`)."""
UNREAD_NODES: dict[str, Any] = {"root": ["", "root", 1, 1, 0, 0, "", 0], "nodes": [], "errors": []}
"""The address table of a file no reader could read, told by its identity (`DerivedIndex.entry_addresses`)."""


class DerivedIndex:
    """The records of one build, under `index/<build>/` (`build`: this process's build digest unless given).
    `persist` false: a view that reads the records and writes none, its reads included, for a computation that must
    leave the clone's runtime state unchanged (`tessr ledger reset --plan` R2); it caches nothing.
    `cache_bytes` is the record cache's budget (the engine's index: `RECORD_CACHE_BYTES` unless
    `TESSR_RECORD_CACHE_BYTES` says). `through`, the repositories whose object views its records are read through
    (`_keyed`); none, an index opened for no repository."""

    def __init__(self, runtime_dir: Path, persist: bool = True, cache_bytes: int = 0, build: str | None = None,
                 through: tuple[Git, ...] = ()):
        self.runtime_dir = runtime_dir
        self.through = through
        self.build = build_digest() if build is None else build
        self.folder = runtime_dir / INDEX_DIR
        self.root = self.folder / self.build
        self.persist = persist
        self.cache = RecordCache(cache_bytes if persist else 0)
        self._directory = self._identity()
        self._whole = self
        """The index whose requests begin on this directory (`begin_request`): itself, or the one `read_through` bound."""
        # The background half of the last `prune`, which `clear` waits for: it writes under the build's directory.
        self._pruning: threading.Thread | None = None
        self._writing = threading.Lock()
        """Held by each write of a record and by `clear`, so that none makes the directory again while it is deleted."""

    def _identity(self) -> tuple[int, int] | None:
        found = clonefiles.seen(self.root)
        return None if found is None else (found.st_dev, found.st_ino)

    def begin_request(self) -> bool:
        """A request starts on this thread (`RecordCache.begin`); empty the cache when the index directory was deleted
        or replaced since the cache last saw it; whether it did."""
        self.cache.begin()
        identity = self._identity()
        if identity == self._directory:
            return False
        self.cache.clear()
        self._directory = identity
        return True

    def reading(self) -> "DerivedIndex":
        return DerivedIndex(self.runtime_dir, persist=False, build=self.build, through=self.through)

    def _keyed(self, kind: str, key: dict[str, Any]) -> dict[str, Any] | None:
        """`key` with the digest of each object view this index's records are read through, unless `kind` is made from
        texts alone (`FROM_TEXTS`); None for any other kind in an index opened for no store, which neither finds nor
        keeps it."""
        if kind in FROM_TEXTS:
            return key
        if not self.through:
            return None
        return {**key, "views": sorted({git.view().digest for git in self.through})}

    def read_through(self, *repositories: Git) -> "DerivedIndex":
        """This index, its directory and its cache, for records read through the object views of `repositories`, a
        Scope's store for one, in place of its own."""
        index = copy.copy(self)
        index.through = repositories
        index._whole = self
        return index

    def _file(self, kind: str, encoded: bytes) -> Path:
        return self.root / kind / f"{hashlib.sha256(encoded).hexdigest()}.json"

    def get(self, kind: str, key: dict[str, Any], decode: Callable[[Any], Any] = freeze) -> Any:
        """The record's value, immutable: from the cache, or read and `decode`d (by default frozen) and cached. A
        record read from disk has its modification time set to now, unless this is a view that writes nothing."""
        key = self._keyed(kind, key)
        if key is None:
            return None
        slot = (kind, canonical_json(key))
        cached = self.cache.get(slot)
        if cached is not None:
            return cached
        path = self._file(kind, slot[1])
        try:
            data = read_bytes(path, anew=True)
        except FileNotFoundError:
            return None
        value = _value(data, key)
        if value is None:
            return None
        if self.persist:
            _touch(path)
        decoded = decode(value)
        self.cache.put(slot, decoded, len(data))
        return decoded

    def put(self, kind: str, key: dict[str, Any], value: Any, decoded: Any = None) -> None:
        """Write the record, and cache `decoded` (an immutable object of `value`), or `value` frozen; neither once the
        request's reader has failed (ADR-29.2.2), so no later request reads a record a failed one computed. A record
        that cannot be written, for any reason, is left out, and the read answers as it would have (ADR-3.2). A record
        the index did not hold is then told to what `deriving` set (ADR-3.4)."""
        if not self.persist or failed():
            return
        key = self._keyed(kind, key)
        if key is None:
            return
        encoded = canonical_json(key)
        path = self._file(kind, encoded)
        data = canonical_json({"key": key, "value": value}) + b"\n"
        held = clonefiles.stands(path)
        try:
            with self._writing:
                try:
                    _write(path, data)
                except FileNotFoundError:
                    self._kind_directory(path.parent)
                    _write(path, data)
        except OSError:
            pass
        self.cache.put((kind, encoded), freeze(value) if decoded is None else decoded, len(data))
        if not held and (told := _DERIVED.get()) is not None:
            told()

    def _kind_directory(self, directory: Path) -> None:
        """A record kind's directory, created on its first record, with the build's directory when it was deleted
        since this index opened (the engine running). The cache adopts the directory it creates, so the next request
        that finds it gone again empties the cache."""
        make_folder(directory)
        self._whole._directory = self._identity()

    def sweep_temporaries(self) -> None:
        """Delete the temporary files a killed writer left under the build's directory; only the engine writes
        records, so it runs this at start, once it holds the clone's engine lock and no writer can be mid-record.
        Those under any other entry of `index/` go with that entry (`prune`)."""
        if not self.persist or not clonefiles.is_folder(self.root):
            return
        for path in [*self._records(), *(self.root / name for name in clonefiles.names(self.root))]:
            if path.name.startswith(".") and path.name.endswith(TEMPORARY_SUFFIX):
                remove(path)

    def _records(self) -> Iterator[Path]:
        """Each file in a folder of the build's, a record's kind."""
        for kind in clonefiles.names(self.root):
            yield from (self.root / kind / name for name in clonefiles.names(self.root / kind))

    def prune(self, started: int) -> threading.Thread | None:
        """Prune the index (ADR-6.2), run by the engine at its start, once it holds the clone's engine lock and before
        its first request; `started` is the wall-clock time the engine started, in integer nanoseconds
        (`time.time_ns()`), as every time the pass compares is (`_age_pass_due`). Every entry of `index/` other than the
        build's directory is renamed at once to `index/.prune-<random hex>`; then a background thread, returned
        started, deletes every `.prune-*` entry and, when the age pass is due (`_age_pass_due`), every record of the
        build whose modification time is more than `PRUNE_AGE_SECONDS` before both `started` and the pass's start,
        and writes `PRUNED` last. An entry whose rename is refused is left, said on the engine's log, and pruned by a
        later start: nothing here changes an answer. A view prunes nothing (None)."""
        if not self.persist:
            return None
        doomed = []
        for name in sorted(clonefiles.names(self.folder)):
            if name == self.build:
                continue
            if name.startswith(PRUNE_PREFIX):
                doomed.append(self.folder / name)
                continue
            target = self.folder / f"{PRUNE_PREFIX}{secrets.token_hex(8)}"
            try:
                rename(self.folder / name, target)
            except OSError as exc:
                print(f"tessr engine {os.getpid()}: index/{visible(name)} not pruned: {visible(str(exc))}", file=sys.stderr, flush=True)
                continue
            doomed.append(target)
        due = self._age_pass_due()
        thread = threading.Thread(target=self._pruned, args=(doomed, due, started), name="tessr-prune", daemon=True)
        thread.start()
        self._pruning = thread
        return thread

    def _age_pass_due(self) -> bool:
        """Whether the age pass runs at this start: no `PRUNED`, or one written `PRUNE_INTERVAL_SECONDS` or more ago,
        or one dated after now (a clock set back). Both times are read in integer nanoseconds: as floats, one instant
        is two values, `st_mtime` and `time.time()` rounding its nanoseconds each their own way, and on Windows, whose
        clock and file times advance by the same tick, a start in the tick that wrote `PRUNED` read its `st_mtime` up
        to a float's last digit after `time.time()`, a clock set back, in 1573 of 20000 writes (CPython 3.12.10,
        Windows 10.0.26300, 2026-12-07)."""
        found = clonefiles.seen(self.root / PRUNED_FILE)
        return found is None or not 0 <= time.time_ns() - found.st_mtime_ns < PRUNE_INTERVAL_SECONDS * 1_000_000_000

    def _pruned(self, doomed: list[Path], due: bool, started: int) -> None:
        """The background half of `prune`: the renamed entries deleted, a file among them as a directory is, then the
        age pass when it is due, `PRUNED` written last (`_mark_pruned`)."""
        for path in doomed:
            if clonefiles.is_folder(path) and not clonefiles.is_link(path):
                remove_tree(path, quiet=True)
            else:
                remove(path)
        if not due:
            return
        cutoff = min(started, time.time_ns()) - PRUNE_AGE_SECONDS * 1_000_000_000
        for record in self._records():
            found = clonefiles.seen(record) if record.name.endswith(".json") else None
            if found is not None and found.st_mtime_ns < cutoff:
                remove(record)
        self._mark_pruned()

    def _mark_pruned(self) -> None:
        """`PRUNED` written under the build's directory, made with `index/` when the pass found none, never above the
        engine's runtime directory. A directory taken away while the pass ran, the clone moved or deleted (ADR-3.2: its
        engine then stops) or `index/` deleted by hand, between the directory's making and the temporary file's write
        or between the write and its rename into place, ends the pass unmarked, said on the engine's log: the next
        start runs it again, and no answer depends on it. Made again at the old path, the runtime directory would
        plant a `.git` there, in the moved clone's copy or where no clone is."""
        try:
            make_folder(self.folder, parents=False)
            make_folder(self.root, parents=False)
            _write(self.root / PRUNED_FILE, b"")
        except FileNotFoundError as exc:
            print(f"tessr engine {os.getpid()}: index/{self.build}/{PRUNED_FILE} not written, its directory gone "
                  f"during the pass: {exc}", file=sys.stderr, flush=True)

    def clear(self) -> None:
        """Delete every record of the build, with its directory, and empty the cache: once the background half of this
        index's `prune` has ended, since its age pass makes the directory again and writes `PRUNED` in it, which a
        deletion it overlapped would find there (a first request reaches an engine as soon as it serves)."""
        if self._pruning is not None:
            self._pruning.join()
        with self._writing:
            remove_tree(self.root, quiet=True)
            if clonefiles.exists(self.root):
                remove(self.root)
            self.cache.clear()
            self._directory = self._identity()

    # -- walks ---------------------------------------------------------------------------------------

    @staticmethod
    def _walk_key(storage_path: str, locators: list[str], slot: str) -> dict[str, Any]:
        return {"path": storage_path, "locators": sorted(locators), "slot": slot}

    def walk_start(self, storage_path: str, locators: list[str], slot: str) -> tuple[str, dict[str, Track]] | None:
        value = self.get("walks", self._walk_key(storage_path, locators, slot))
        if value is None:
            return None
        return value["tip"], {locator: Track.from_json(track) for locator, track in value["tracks"].items()}

    def save_walk(self, storage_path: str, locators: list[str], slot: str, tip: str,
                  tracks: dict[str, Track]) -> None:
        value = {"tip": tip, "tracks": {locator: track.to_json() for locator, track in sorted(tracks.items())}}
        self.put("walks", self._walk_key(storage_path, locators, slot), value)

    # -- address tables --------------------------------------------------------------------------------

    def addresses(self, data: bytes, entry_id: str, form: DocumentForm | None, slugs: str,
                  row: bool = False) -> dict[str, Any]:
        """`{"root": [..., title line], "nodes": [[address, kind, line, last line, start, end, title, label, label
        line, label column], ...], "errors": [...]}`; the root carries an eighth field, its title heading's line (0
        without one); a node's label is its declared label or anchor (None, with line and column 0, for the default
        form), at the 0-based column `prepareRename` answers."""
        key = nodes_key(data, entry_id, form, slugs, row)
        value = self.get("nodes", key)
        if value is None and IN_FLIGHT.joined("nodes", key):
            value = self.get("nodes", key)
        if value is not None:
            return value
        value = address_value(data, entry_id, form, slugs, row)
        self.put("nodes", key, value)
        return value

    def entry_addresses(self, registry, path: str, data: bytes, entry_id: str, key: str | None) -> dict[str, Any]:
        """The address table of an entry: its document's, or for a file registry its row's (UGD-12), with
        lines and bytes counted in the file; a table row is one node and holds no address inside it. `UNREAD_NODES` for a
        file left out because it could not be read (`leftout.reading`)."""
        with reading(path, data):
            return self._entry_addresses(registry, data, entry_id, key)
        return UNREAD_NODES

    def _entry_addresses(self, registry, data: bytes, entry_id: str, key: str | None) -> dict[str, Any]:
        if key is None:
            return self.addresses(data, entry_id, registry.form, registry.slugs)
        row = self.read_rows(data, registry).find(key)
        if row.kind == "table":
            return {"root": [entry_id, "root", row.line, row.last_line, row.start, row.end, row.title, row.line],
                    "nodes": [], "errors": []}
        table = self.addresses(data[row.start:row.end], entry_id, registry.form, registry.slugs, row=True)
        shift, offset = row.line - 1, row.start

        def moved(node: list) -> list:
            return [node[0], node[1], node[2] + shift, node[3] + shift, node[4] + offset, node[5] + offset, node[6]]

        def labelled(node: list) -> list:
            return moved(node) + [node[7], node[8] + shift if node[7] is not None else 0, node[9]]

        root = table["root"]
        return {"root": moved(root) + [root[7] + shift if root[7] else 0],
                "nodes": [labelled(node) for node in table["nodes"]],
                "errors": [{**error, "line": error["line"] + shift} for error in table["errors"]]}

    # -- file registries ---------------------------------------------------------------------------------

    @staticmethod
    def _rows_key(registry) -> dict[str, Any]:
        key = {"rows": registry.rows.key_text(), "prefix": registry.prefix, "peers": list(registry.peers),
               "slugs": registry.slugs}
        return {**key, "former": list(registry.former)} if registry.former else key

    def rows(self, data: bytes | None, registry) -> RowTable:
        """The file's row table, cached as its objects (AC-197); a record another derivation is making is waited for
        (`IN_FLIGHT`), never made twice. `UNREAD_ROWS` for a file left out because it could not be read
        (`leftout.reading`)."""
        with reading(registry.path, data):
            return self.read_rows(data, registry)
        return UNREAD_ROWS

    def read_rows(self, data: bytes | None, registry) -> RowTable:
        """`rows`, a failure to read the file left to whoever knows whose it is."""
        if data is None:
            return RowTable((), (), ())
        key = {**self._rows_key(registry), "bytes": _content_digest(data)}
        table = self.get("rows", key, _table_from)
        if table is None and IN_FLIGHT.joined("rows", key):
            table = self.get("rows", key, _table_from)
        if table is None:
            table = read_rows(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs,
                              registry.former)
            value = {"rows": [_row_json(row) for row in table.rows],
                     "duplicates": [_row_json(row) for row in table.duplicates],
                     "headers": _headers([*table.rows, *table.duplicates]),
                     "errors": [_error_json(error) for error in table.errors], "tables": table.tables}
            self.put("rows", key, value, table)
        return table

    def row_history_key(self, commit: str, path: str, registry, cut: str) -> dict[str, Any]:
        """The key of the `row-history` record of `commit`'s first-parent history of the file at `path`."""
        return {**self._rows_key(registry), "commit": commit, "path": path, "cut": cut}

    def row_history(self, commit: str, path: str, registry, cut: str) -> list[str] | None:
        """Every row key the file at `path` held on the first-parent history of `commit`, `commit` itself included,
        as this clone reads that history (`cut`, the digest of its object view): a fold over the chain,
        so the record of a commit is a function of the commit, and of the cut."""
        return self.get("row-history", self.row_history_key(commit, path, registry, cut))

    def save_row_history(self, commit: str, path: str, registry, cut: str, keys: list[str]) -> None:
        self.put("row-history", self.row_history_key(commit, path, registry, cut), sorted(keys))


RECENT_DIGESTS = 16
"""The file contents whose SHA-256 a request keeps (`_content_digest`), the least recently asked dropped first: the
request holds their bytes until it ends, so the bound is what a walk over a file registry's history keeps."""


class _Digests:
    """The SHA-256 of the last `RECENT_DIGESTS` file contents a request asked for, keyed by the bytes themselves, so an
    equal content held in another object is found by Python's hash of the bytes, computed once per object."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: OrderedDict[bytes, str] = OrderedDict()

    def of(self, data: bytes) -> str:
        with self._lock:
            found = self._held.get(data)
            if found is not None:
                self._held.move_to_end(data)
                return found
        digest = hashlib.sha256(data).hexdigest()
        with self._lock:
            self._held[data] = digest
            while len(self._held) > RECENT_DIGESTS:
                self._held.popitem(last=False)
        return digest


def _content_digest(data: bytes) -> str:
    """The SHA-256 of a file's bytes, computed once per request and content among its last `RECENT_DIGESTS`
    (`gitio.remembered`), each time outside a request. A request reads a file registry's row table once per Entry it
    reads: hashed at each read, a 1 MB file registry was hashed 2 627 times by one check of an edit to it, 1.1 s of the
    check (Tessera's repository, 2026-12-09)."""
    return remembered(("tessr.registries.index", "digests"), _Digests).of(data)


def _write(path: Path, data: bytes) -> None:
    """`data` at `path`, whole or not at all, with no `fsync` (AC-194); its temporary file's name ends in
    `TEMPORARY_SUFFIX` (`runtime.temporary_name`)."""
    write_atomic(path, data, sync=False)


def _touch(path: Path) -> None:
    """`path`'s modification time set to now (ADR-6.2, a read refreshes its record); a record deleted since its read,
    by a prune racing the request, or a disk that refuses the write, is no failure: the read already holds its value."""
    try:
        freshen(path)
    except OSError:
        pass


def _value(data: bytes, key: dict[str, Any]) -> Any:
    """A record's value when `data` is a complete record of `key`, else None: one trailing newline and no other
    (canonical JSON holds none), a JSON object that parses, and the stored key equal to `key`."""
    if not data.endswith(b"\n") or data.count(b"\n") != 1:
        return None
    try:
        record = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(record, dict) or record.get("key") != key or "value" not in record:
        return None
    return record["value"]


def nodes_key(data: bytes, entry_id: str, form: DocumentForm | None, slugs: str, row: bool = False) -> dict[str, Any]:
    """The key of the `nodes` record, the address table, of `data` as `entry_id`'s document or row."""
    return {"bytes": hashlib.sha256(data).hexdigest(), "entry": entry_id, "form": form_key(form, slugs, row)}


def address_value(data: bytes, entry_id: str, form: DocumentForm | None, slugs: str, row: bool = False
                  ) -> dict[str, Any]:
    """The `nodes` record of `data` as `entry_id`'s document or row: a pure function of its key's inputs, so a worker
    of the scan pool derives it as the engine would (ADR-3.2)."""
    table = node_table(data, entry_id, form, slugs, row)
    return {
        "root": [table.root.address, "root", table.root.line, table.root.last_line, table.root.start,
                 table.root.end, table.root.title, table.root.text_line],
        "nodes": [[node.address, node.kind, node.line, node.last_line, node.start, node.end, node.title,
                   node.label, node.label_line, node.label_column] for node in table.nodes],
        "errors": [_error_json(error) for error in table.errors],
    }


class InFlight:
    """The records being derived in this process, by environment, kind and key: a read that needs a record that another
    derivation of its environment is making waits for that one (`joined`) and never derives it a second time (ADR-3.2).
    One of another environment does its own work, so it waits for no git but its own (ADR-3.2.2)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running: dict[tuple[bytes, str, bytes], threading.Event] = {}

    @staticmethod
    def _slot(kind: str, key: dict[str, Any]) -> tuple[bytes, str, bytes]:
        return environment.current().identity, kind, canonical_json(key)

    def claim(self, kind: str, keys: list[dict[str, Any]], made: Callable[[dict[str, Any]], bool]
              ) -> tuple[list[int], list[threading.Event]]:
        """Of `keys`, the positions now this caller's to derive, and the ends of those another caller derives. A key whose
        record is `made` once it is taken, by a derivation that ended since the caller looked, is in neither."""
        own: list[int] = []
        others: list[threading.Event] = []
        with self._lock:
            for at, key in enumerate(keys):
                slot = self._slot(kind, key)
                running = self._running.get(slot)
                if running is None:
                    self._running[slot] = threading.Event()
                    own.append(at)
                else:
                    others.append(running)
        ended = own
        try:
            ended = [at for at in own if made(keys[at])]
        finally:
            self.release(kind, [keys[at] for at in ended])
        return sorted(set(own).difference(ended)), others

    def release(self, kind: str, keys: list[dict[str, Any]]) -> None:
        """`keys`, claimed by this caller, derived or given up: whoever waits on them reads the index again."""
        with self._lock:
            ended = [self._running.pop(self._slot(kind, key)) for key in keys]
        for event in ended:
            event.set()

    def joined(self, kind: str, key: dict[str, Any]) -> bool:
        """Whether the record was being derived by another caller, waited for until it ended."""
        with self._lock:
            running = self._running.get(self._slot(kind, key))
        if running is None:
            return False
        running.wait()
        return True


IN_FLIGHT = InFlight()
"""The records being derived in this process, of every index."""


def _headers(rows: list[FileRow]) -> dict[str, list[str]]:
    """The names of the columns of each table of a file, by its header's line, as many as its longest row fills: kept
    once, since a header repeated for each row would make the record grow as the square of the file."""
    out: dict[str, list[str]] = {}
    for row in rows:
        if len(row.fields) > len(out.get(str(row.header_line), ())):
            out[str(row.header_line)] = [name for name, _ in row.fields]
    return out


def _row_json(row: FileRow) -> list:
    return [row.key, row.number, row.title, row.line, row.last_line, row.start, row.end, row.key_line,
            row.key_column, row.kind, [value for _, value in row.fields], row.key_end, row.header_line]


def _row_from(item: list, headers: dict[str, list[str]]) -> FileRow:
    return FileRow(*item[:10], tuple(zip(headers.get(str(item[12]), ()), item[10])), *item[11:])


def _table_from(value: dict[str, Any]) -> RowTable:
    """A `rows` record's table as its objects, the form the cache holds it in."""
    errors = tuple(FormError(**{name: error[name] for name in ("code", "line", "column", "message", "expected", "found",
                                                               "next")}) for error in value["errors"])
    return RowTable(tuple(_row_from(item, value["headers"]) for item in value["rows"]),
                    tuple(_row_from(item, value["headers"]) for item in value["duplicates"]), errors, value["tables"])


def _error_json(error: FormError) -> dict[str, Any]:
    return {"code": error.code, "line": error.line, "column": error.column, "message": error.message,
            "expected": error.expected, "found": error.found, "next": error.next}
