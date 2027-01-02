"""`tessr ledger reset`: a red button that starts a registry's bindings over without ever handing out a
number twice.

The plan reads the remote ledger head and the registry's reset refs (`ls-remote`, then a fetch of objects only:
no ref, no `FETCH_HEAD`, no automatic maintenance), the clone's high-water mark and every witness of the floor,
and writes nothing: no ref, no runtime state, no derived-index record. The apply recomputes the plan, refuses
unless the registry's key is typed and the digest equals the recomputed plan's, writes one reset commit E whose
parents are every known history, and moves the ledger and creates `refs/tessera/reset/<registry>/<k>` in one
atomic push without force, each ref naming the value the plan read (local mode: one `update-ref --stdin`
transaction). It judges that push by its exit code and a read-back of both refs, never by the push's per-ref report,
which on GitHub listed a losing atomic push's rolled-back ref as updated (measured 2026-10-26): the reset ref must read
back as the reset commit itself, and the Ledger ref as that commit or a commit that descends from it, another clone's
mint landed on top of the reset before the read-back (ADR-2.2, *Never twice*)."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Collection, Iterable
from contextlib import suppress
from dataclasses import dataclass, replace
from typing import Any, Callable

from ..citations.citations import citation_table, scan_bytes, token_pattern
from ..config.config import DesiredState, GlobalRegistry, Registry
from ..config.template import NUMBERED
from ..documents.rows import LOCATOR_MARK, FileRow
from ..foundation import acted, leftout
from ..foundation.errors import Blank, TesseraError, adoption, fail, operand, renaming
from ..foundation.gitio import Completed, Git, push_refusal, unrepeated
from ..foundation.numbers import number_of
from ..foundation.runtime import Runtime
from ..foundation.wire import canonical_json
from ..registries import ledger, moves
from ..registries.allocator import Allocator, ConvergenceRefusal, lease, restoring
from ..registries.held_head import Choice, Known
from ..registries.entries import judge, proven_path, relink_path, stated_number
from ..registries.granted import committer_day, stamped_days
from ..registries.index import DerivedIndex
from ..registries.converge import check_unaccepted, landed
from ..registries.ledger import (FETCHED_RESET_PREFIX, RELEASED, REMOVED, RESET_PREFIX, RETIRED, LedgerHead, Row,
                                 ref_epoch)
from ..registries.returning import gone_next
from ..registries.trees import CommitTree
from .standing import Record, Standing

DIGEST_HEX = 16
UNNUMBERED = "unnumbered"
TWICE = "granted twice before this reset"
EARLIER = "released by an earlier reset"
UNKNOWN = "unknown"
REMOTE_HEAD = "remote head"
LOCAL_HEAD = "ledger head"
LAST_SEEN = "last seen"
INCLUDED = "--include"
GIT_NEEDS = ("tessr ledger reset needs git 2.34.1 or later, Tessera's floor: its fetch passes --no-auto-maintenance and "
             "--no-write-fetch-head")
WITNESSES = (("W1", "histories"), ("W2", "high-water mark"), ("W3", "reset refs"), ("W4", "branch tips"),
             ("W5", "--floor"))


@dataclass(frozen=True)
class Document:
    """A released row's document in the default branch's tree: the number the row records, its path, its
    bytes (None when the tree holds neither the locator nor a proven move, nor for a file registry the row's key), and
    for a file registry its row under the locator's key."""

    number: int
    path: str
    data: bytes | None
    row: FileRow | None = None

    def blob(self, git: Git, recorded: str) -> str:
        """The released row's blob: the document's as the default branch holds it, else the one `recorded` last."""
        if self.data is None:
            return recorded
        if self.row is not None:
            return git.object_oid("blob", self.data[self.row.start:self.row.end])
        return git.object_oid("blob", self.data)


def reset_prefix(registry: str) -> str:
    return f"{RESET_PREFIX}{registry}/"


def reset_ref(registry: str, epoch: int) -> str:
    return f"{reset_prefix(registry)}{epoch}"


def fetched_reset_prefix(remote: str, registry: str) -> str:
    return f"{FETCHED_RESET_PREFIX}{remote}/{registry}/"


def digest_of(plan: dict[str, Any]) -> str:
    """The first 16 hex digits of the SHA-256 of the plan's canonical JSON without the digest."""
    body = {key: value for key, value in plan.items() if key != "digest"}
    return hashlib.sha256(canonical_json(body)).hexdigest()[:DIGEST_HEX]


@dataclass(frozen=True)
class Plan:
    """The plan's response (`json`, digest included) and what the apply writes from it."""

    json: dict[str, Any]
    remote_head: str | None
    parents: tuple[str, ...]
    rows: tuple[Row, ...]
    counter: int
    epoch: int
    prefixes: tuple[str, ...]
    superseded: ledger.Superseded
    released: tuple[int, ...]
    drafts: tuple[ledger.DraftPair, ...]
    read: tuple[str, ...] = ()
    """The ledger commits E's rows were read from: each parent that is a ledger commit, then the nearest ledger
    ancestors of each parent that is none (ADR-34.2.5)."""
    names: tuple[ledger.NameBinding, ...] = ()
    """The Global registry's names record in E (ADR-34.2.4), empty for any other Registry."""
    unbound: tuple[tuple[int, str], ...] = ()
    """The bindings E voids, each `(number, name)`: an `unbind-name <n> <name>` op line each (ADR-34.2.4)."""
    days: dict[int, str] | None = None
    """Each row's grant day, given by the names join, which moves numbers; None to read them from the parents."""
    acts: tuple[ledger.Recorded, ...] = ()
    """The acts E records, each Entry's and name's generations read from the heads it joins (`ledger.joined_acts`,
    ADR-34.2.4)."""
    mark: str | None = None
    """This clone's mark as the plan judged it, None for none."""

    @property
    def empty(self) -> bool:
        return self.json["empty"]

    @property
    def digest(self) -> str:
        return self.json["digest"]


@dataclass(frozen=True)
class Request:
    registry: str
    include: tuple[str, ...] = ()
    floor: int | None = None
    unknown: str | None = None


def remote_error(remote: str, message: str, result: Completed):
    found = unrepeated(result.stderr + result.stdout).decode("utf-8", "replace").strip() or "no output from git"
    return fail("E-ALLOC-REMOTE", remote, message, "a reachable remote that accepts refs/tessera/*", found,
                f"check that this clone reaches the remote: git ls-remote {operand(remote)}")


def read_back(git: Git, state: DesiredState, names: list[str], what: str) -> dict[str, str | None]:
    """Each of the refs `names` where the counters live, read after `what`'s push: `ls-remote`, or the local refs."""
    if state.local_mode:
        return {name: git.refs(name).get(name) for name in names}
    listed = git.run("ls-remote", state.remote, *names)
    if listed.returncode != 0:
        raise remote_error(state.remote, f"reading {what}'s refs back failed: whether it landed is unknown; "
                           "git ls-remote shows it", listed)
    found = {}
    for line in listed.lines:
        oid, _, name = line.partition("\t")
        found[name] = oid
    return {name: found.get(name) for name in names}


def unmoved(state: DesiredState) -> tuple[str, str]:
    """What the atomic push of a red button carries beside its own refs, a lease and a refspec, so that it lands only while
    the default branch still stands at the commit read, `state.coordinate`, whose configuration says that the Ledger is dead,
    or whose documents say which numbers are theirs (ADR-13.2). git compares both with what the remote advertises to that
    very push: where the branch stands there still, it is up to date and nothing is sent for it; where it moved, the lease
    is stale, and `--atomic` refuses every other ref with it. So the push never writes the branch."""
    name = f"refs/heads/{state.default_branch}"
    return f"--force-with-lease={name}:{state.coordinate}", f"{state.coordinate}:{name}"


def verified(state: DesiredState) -> str:
    """`unmoved` in Local mode: the line of a red button's `update-ref --stdin` transaction which verifies the default
    branch at the commit read, so that a commit made at any moment before it stops every write."""
    return f"verify refs/heads/{state.default_branch} {state.coordinate}\n"


def branch_moved(git: Git, state: DesiredState, code: str, what: str, again: str) -> TesseraError | None:
    """The refusal of `what`, whose push landed nothing, when the default branch no longer stands at the commit read
    (`unmoved`, `verified`); None when it does."""
    name = f"refs/heads/{state.default_branch}"
    now = read_back(git, state, [name], what)[name]
    if now == state.coordinate:
        return None
    return fail(code, name, f"the default branch moved before {what} landed; nothing of it landed",
                f"{name} at {state.coordinate}", f"{name} at {now or 'no ref'}", again)


def _only_deleted(remote_head: str | None, parents: list[tuple[str, str, LedgerHead | None]], floor: int) -> bool:
    """Whether the reset has a deleted Ledger to put back and nothing else (ADR-34.2.6): no Ledger stands, one history
    is known, and no witness is above its counter. Nothing was granted twice, so every row stays as it records it,
    whatever its document states, and the plan ends on the push of that head."""
    return remote_head is None and len(parents) == 1 and parents[0][2] is not None and floor == parents[0][2].counter


def numbered_by(registry: Registry, locator: str, number: int) -> bool:
    """Whether the configuration of `registry` reads `number` at the place `locator`: its template in the name of a file, or
    the id that keys a row."""
    if registry.is_file or locator.startswith(LOCATOR_MARK):
        return locator.startswith(LOCATOR_MARK)
    outcome = registry.read(locator)
    return outcome.kind == NUMBERED and outcome.number == number


def _stated_counter(git: Git, commit: str) -> int | None:
    """The `counter` a commit that is no ledger commit states, when that file is a number (ADR-34.2.5)."""
    return ledger.counted(git.read_paths([f"{commit}:counter"])[f"{commit}:counter"])


class Reset:
    def __init__(self, git: Git, runtime: Runtime, state: DesiredState, index: DerivedIndex,
                 view: Callable[[], dict[str, LedgerHead | None]], known: Known | None = None):
        """`known`, what the engine knows of the Ledger commits of its clone."""
        self.git = git
        self.runtime = runtime
        self.state = state
        self.index = index.reading()
        self.view = view
        self.known = known
        self._records: dict[str, str] = {}
        self._above: dict[str, tuple[str, ...]] = {}
        """The parents of each commit that a history read so far reaches (`_histories`)."""

    def _put_back(self, key: str, seen: str, gone: bool) -> str:
        """The `next` of a plan that has only `key`'s last-seen head to put back: a fetch's refusal of the same state
        (`gone_next`), or the push, where an old record covers that head (ADR-13.2)."""
        return gone_next(self.git, self.state, key) if gone else restoring(self.state, key, seen, None)

    @staticmethod
    def _raising(key: str, request: Request, greatest: int) -> str:
        """The `next` of a plan whose `--floor` stands at or below `greatest`, a number it reads: the command typed, with a
        greater one."""
        typed = [*(f"--include {operand(name)}" for name in request.include),
                 *(["--unknown released"] if request.unknown == "released" else []), f"--floor <a number above {greatest}>", "--plan"]
        return (f"raise --floor above {greatest}, the greatest number this plan reads: tessr ledger reset {operand(key)} "
                f"{' '.join(typed)}")

    def _covered(self, key: str, heads: Iterable[tuple[str, int | None]]) -> bool:
        """Whether an old record covers each of `heads`, a head of `key`'s Ledger by its counter, None where it does not read:
        of the remote's records as `_remote` read them, since a clone's clear deletes its view, or of this clone's in Local
        mode."""
        allocator = Allocator(self.git, self.runtime, self.state)
        covered = allocator.covered(allocator.fetched_refs() if self.state.local_mode else
                                    {allocator.view_of(ref): commit for ref, commit in self._records.items()})
        return all(counter is not None and covered(key, head, counter) for head, counter in heads)

    def _refuse_unjoined(self, registry: Registry | GlobalRegistry, request: Request, remote_head: str | None,
                         history: Collection[str], numbers: set[int]) -> None:
        """Refuse a plan while git still holds in this clone a head of the Ledger, outside the joined `history`, that records a
        number none of its commits does (`numbers`, ADR-2.2, *A reset asks which*): the Ledger lost it, or its owner took it
        back. `--include` joins one, and `--unknown released` leaves out the others."""
        if request.unknown == "released":
            return
        allocator = Allocator(self.git, self.runtime, self.state, known=self.known)
        copied = {allocator.view_ref(key): copy.value for key, copy in allocator.copies(allocator.fetched_refs()).items()}
        held = allocator.beside(registry.key, ledger.read_head(self.git, remote_head) if remote_head is not None else None,
                                {**copied, **{allocator.view_of(ref): commit for ref, commit in self._records.items()}})
        left = tuple((head.commit, unjoined) for head in held.heads if head.rows and head.commit not in history
                     and (unjoined := head.numbers - numbers))
        if left:
            choice = Choice(registry.key, registry.prefix, left)
            raise fail("E-RESET-HISTORY", ledger.ledger_ref(registry.key), "git still holds in this clone what no joined history "
                       f"records{choice.mixed}", "each such ledger head joined, or left out on purpose", choice.found,
                       choice.next(None if request.floor is None else str(request.floor), request.include))

    # -- reading ---------------------------------------------------------------------------------------------

    def _remote(self, key: str) -> tuple[str | None, dict[str, str]]:
        """The ledger head and the reset refs where the counters live; in remote mode their objects are fetched,
        and no ref or file outside the object database is written."""
        alloc, prefix = ledger.ledger_ref(key), reset_prefix(key)
        if self.state.local_mode:
            return self.git.refs(alloc).get(alloc), {name: oid for name, oid in self.git.refs(prefix).items()
                                                     if ref_epoch(prefix, name) is not None}
        remote = self.state.remote
        listed = self.git.run("ls-remote", "--refs", remote, alloc, prefix + "*", ledger.FLOOR_PREFIX + "*", ledger.CLEARED_REF)
        if listed.returncode != 0:
            raise remote_error(remote, "listing the ledger and reset refs failed", listed)
        refs: dict[str, str] = {}
        records: dict[str, str] = {}
        for line in listed.lines:
            oid, _, name = line.partition("\t")
            if name == alloc or ref_epoch(prefix, name) is not None:
                refs[name] = oid
            elif name == ledger.CLEARED_REF or name.startswith(ledger.FLOOR_PREFIX):
                records[name] = oid
        self._records = records
        wanted = {**refs, **{name: oid for name, oid in records.items() if not self.git.has_commit(oid)}}
        if wanted:
            fetched = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", remote,
                                   *sorted(wanted))
            if fetched.returncode != 0:
                raise remote_error(remote, "fetching the ledger and reset refs failed", fetched)
            moved = ledger.unheld(self.git, wanted)
            if moved:
                raise fail("E-RESET-MOVED", ", ".join(moved), "the remote refs moved while the plan read them",
                           "the commits ls-remote listed", "other commits after the fetch",
                           f"plan it again: tessr ledger reset {key} --plan")
        return refs.get(alloc), {name: oid for name, oid in refs.items() if name != alloc}

    def _parents(self, key: str, remote_head: str | None, seen: str | None,
                 include: tuple[str, ...]) -> tuple[list[tuple[str, str, LedgerHead | None]], dict[str, tuple[str, ...]]]:
        """E's parents in order; a candidate equal to or an ancestor of an earlier parent adds no history and
        is left out. The Ledger's own head, the remote's or in Local mode the clone's, that is no Tessera ledger commit
        is a parent E reads no row from (ADR-34.2.5), its head None: E is its child, so the push is a fast-forward
        and nothing is forced; it is answered with the nearest ancestors of it that are ledger commits of the
        registry, which the rows are read from (`unread`). Any other candidate that is no ledger commit of the
        registry, an `--include` above all, is refused `E-RESET-INCLUDE`."""
        first = LOCAL_HEAD if self.state.local_mode else REMOTE_HEAD
        candidates = ([(remote_head, first)] if remote_head else []) + ([(seen, LAST_SEEN)] if seen else [])
        for name in include:
            commit = self.git.revision(name)
            if commit is None:
                raise fail("E-RESET-INCLUDE", name, "--include names no commit of this clone",
                           f"a ledger commit of registry {key}", "no such commit",
                           f"fetch it, then plan again: git fetch {operand(self.state.remote) if self.state.remote else '<remote>'} "
                           f"{operand(name)}")
            candidates.append((commit, INCLUDED))
        parents: list[tuple[str, str, LedgerHead | None]] = []
        unread: dict[str, tuple[str, ...]] = {}
        for commit, source in candidates:
            head = ledger.read_head(self.git, commit)
            if (head is None and source != first) or (head is not None and head.registry != key):
                found = "not a Tessera ledger commit" if head is None else f'the ledger of registry "{head.registry}"'
                raise fail("E-RESET-INCLUDE", commit, f"the {source} is not a ledger commit of registry {key}",
                           f"a ledger commit whose `registry` file names {key}", found,
                           "name a ledger commit of this registry")
            if any(commit == chosen or self.git.is_ancestor(commit, chosen) for chosen, _, _ in parents):
                continue
            parents.append((commit, source, head))
            if head is None:
                unread[commit] = self._nearest_ledgers(key, commit)
        return parents, unread

    def _nearest_ledgers(self, key: str, commit: str) -> tuple[str, ...]:
        """The nearest ancestors of `commit` that are ledger commits of registry `key` (ADR-34.2.5): each one no other
        of them descends from, in `rev-list --topo-order` order; none when no ancestor is one."""
        commits = self.git.check("rev-list", "--topo-order", commit).text.split()[1:]
        read = ledger.read_heads(self.git, commits) if commits else {}
        nearest: list[str] = []
        covered: set[str] = set()
        for ancestor in commits:
            head = read[ancestor]
            if ancestor in covered or head is None or head.registry != key:
                continue
            nearest.append(ancestor)
            covered.update(self.git.check("rev-list", ancestor).text.split())
        return tuple(nearest)

    def _histories(self, tips: list[str]) -> dict[str, tuple[int, int, tuple[Row, ...]]]:
        """Every ledger commit reachable from `tips`, in `rev-list` order (newest first, so a witness tie names the
        newest commit): (counter, epoch, rows); each blob is read once."""
        if not tips:
            return {}
        above = {commit: tuple(parents) for commit, *parents in
                 (line.split() for line in self.git.check("rev-list", "--parents", *tips).lines)}
        self._above.update(above)
        commits = list(above)
        specs = [f"{commit}:{name}" for commit in commits for name in ("counter", "epoch", "entries")]
        ids = self.git.object_ids(specs)
        blobs = sorted({found[0] for found in ids.values() if found is not None and found[1] == "blob"})
        data = self.git.read_paths(blobs) if blobs else {}
        parsed: dict[str, tuple[Row, ...]] = {}
        out = {}
        for commit in commits:
            def blob(name: str) -> tuple[str, bytes] | None:
                found = ids[f"{commit}:{name}"]
                return (found[0], data[found[0]]) if found is not None and data.get(found[0]) is not None else None
            counter, epoch, entries = blob("counter"), blob("epoch"), blob("entries")
            reached = ledger.counted(counter[1]) if counter is not None else None
            if reached is None:
                continue
            if entries is not None and entries[0] not in parsed:
                parsed[entries[0]] = ledger.parse_entries(entries[1]) or ()
            rows = parsed[entries[0]] if entries is not None else ()
            out[commit] = (reached, (ledger.counted(epoch[1]) or 0) if epoch is not None else 0, rows)
        return out

    def _tips(self, registry: Registry) -> tuple[int | None, str | None]:
        """W4: the greatest number the registry's form states in its storage at every branch tip of the clone."""
        tips = {**self.git.refs("refs/heads/"), **self.git.refs("refs/remotes/")}
        names = sorted(tips)
        ids = self.git.object_ids([f"{tips[name]}:{registry.object_path}" for name in names]) if names else {}
        by_object: dict[str, int | None] = {}
        best: tuple[int | None, str | None] = (None, None)
        for name in names:
            found = ids[f"{tips[name]}:{registry.object_path}"]
            if found is None:
                continue
            oid, kind = found
            if oid not in by_object:
                by_object[oid] = stated_number(self.git, self.index, registry, tips[name], oid, kind)
            value = by_object[oid]
            if value is not None and (best[0] is None or value > best[0]):
                best = (value, f"{name}:{registry.path}")
        return best

    def _resets(self, key: str, remote_resets: dict[str, str]) -> dict[str, tuple[str, int]]:
        """Every reset ref of the registry, local or remote (W3): label -> (commit, epoch of its name)."""
        found: dict[str, tuple[str, int]] = {}
        local = reset_prefix(key)
        for name, oid in self.git.refs(local).items():
            if (epoch := ref_epoch(local, name)) is not None:
                found[name] = (oid, epoch)
        if not self.state.local_mode:
            view = fetched_reset_prefix(self.state.remote, key)
            for name, oid in self.git.refs(view).items():
                if (epoch := ref_epoch(view, name)) is not None:
                    found[name] = (oid, epoch)
            for name, oid in remote_resets.items():
                found[f"{self.state.remote}:{name}"] = (oid, ref_epoch(local, name))
        return found

    # -- the plan --------------------------------------------------------------------------------------------

    def plan(self, request: Request, registry: Registry) -> Plan:
        key = registry.key
        self.runtime.high_water()  # a file that does not read is refused before any fetch (AC-451)
        remote_head, remote_resets = self._remote(key)
        mark = ledger.ledger_marks(self.git, self.runtime.high_water()).get(key)
        copied = ledger.copies(self.git, {key: remote_head}).get(key) if remote_head is not None else None
        if copied is not None:
            raise Allocator(self.git, self.runtime, self.state).copy_refusal(copied)
        if remote_head is not None and ledger.commitless(self.git, remote_head):
            raise ledger.foreign_head(self.git, self.state.remote, key, remote_head, None)
        if remote_head is not None:  # a key the other kind of registry took: its epoch would replace the holder's rows
            check_unaccepted(self.git, self.state, key, remote_head)
        allocator = Allocator(self.git, self.runtime, self.state)
        guarded = allocator.guarded(key, remote_head, allocator.fetched_view())
        if guarded is not None:
            raise guarded
        seen = mark["ledger"] if mark else None
        seen_missing = seen is not None and not self.git.has_commit(seen)
        if isinstance(registry, Registry) and registry.is_file and self.state.coordinate is not None:
            with leftout.giving():
                landed(self.git, self.index, self.state, registry, self.state.coordinate)
        parents, unread = self._parents(key, remote_head, None if seen_missing else seen, request.include)
        read_from = [commit for commit, _, head in parents if head is not None] + list(dict.fromkeys(
            ancestor for commits in unread.values() for ancestor in commits))
        history = self._histories(read_from)
        resets = self._resets(key, remote_resets)
        reset_history = self._histories(sorted({oid for oid, _ in resets.values()}))

        numbers: set[int] = set()
        w1: tuple[int | None, str | None] = (None, None)
        for commit in unread:
            stated = _stated_counter(self.git, commit)
            if stated is not None and (w1[0] is None or stated > w1[0]):
                w1 = (stated, commit)
        for commit in history:
            counter, _, rows = history[commit]
            for value in (counter, max((row.number for row in rows), default=counter)):
                if w1[0] is None or value > w1[0]:
                    w1 = (value, commit)
            numbers.update(row.number for row in rows)
        self._refuse_unjoined(registry, request, remote_head, history, numbers)
        top_counter = max((counter for counter, _, _ in history.values()), default=None)
        if mark is not None and (seen_missing or top_counter is None or mark["counter"] > top_counter):
            if request.unknown != "released":
                self._missing(key, seen, seen_missing, mark["counter"], top_counter)
        w2 = (mark["counter"], seen) if mark is not None else (None, None)
        w3: tuple[int | None, str | None] = (None, None)
        for label in sorted(resets):
            oid = resets[label][0]
            reachable = self.git.check("rev-list", oid).text.split() if oid in reset_history else []
            value = max((reset_history[commit][0] for commit in reachable if commit in reset_history), default=None)
            if value is not None and (w3[0] is None or value > w3[0]):
                w3 = (value, label)
        read = ledger.read_heads(self.git, read_from)
        heads = [read[commit] for commit in read_from
                 if not any(commit != other and self.git.is_ancestor(commit, other) for other in read_from)]
        joining = isinstance(registry, GlobalRegistry)
        if not joining:
            registry = self._reading(registry, heads)
        w4 = (None, None) if joining else self._tips(registry)
        w5 = (request.floor, "--floor") if request.floor is not None else (None, None)
        witnesses = [w1, w2, w3, w4, w5]
        floor = max([registry.counter_start - 1, *(value for value, _ in witnesses if value is not None)])
        set_by = next((WITNESSES[index][0] for index, (value, _) in enumerate(witnesses) if value == floor),
                      "counter_start")
        others = max([registry.counter_start - 1, *(value for value, _ in witnesses[:-1] if value is not None)])
        absent = remote_head is None and (bool(parents) or mark is not None) and not self._covered(key, [
            *((commit, head.counter if head is not None else None) for commit, _, head in parents),
            *([(seen, mark["counter"])] if mark is not None else [])])
        raising = (self._raising(key, request, others) if absent and request.floor is not None and request.floor <= others
                   else None)
        gone = absent and bool(parents)
        stopped = gone and (request.floor is None or raising is not None)
        lost = absent and not parents and request.floor is not None and raising is None
        epoch = 1 + max([0, *(item[1] for item in history.values()), *(item[1] for item in reset_history.values()),
                         *(epoch for _, epoch in resets.values() if epoch is not None)])

        common = {"plan": True, "registry": key, "mode": "local" if self.state.local_mode else "remote",
                  "remote": self.state.remote, "read": self.state.coordinate, "epoch": epoch,
                  "parents": [{"commit": commit, "counter": head.counter, "source": source} if head is not None else
                              {"commit": commit, "counter": _stated_counter(self.git, commit), "source": source,
                               "ledger": False, "rows_from": list(unread[commit])}
                              for commit, source, head in parents],
                  "witnesses": [{"witness": WITNESSES[index][0], "name": WITNESSES[index][1], "value": value,
                                 "source": source} for index, (value, source) in enumerate(witnesses)],
                  "floor": floor, "floor_set_by": set_by}
        if joining:
            return replace(self._joined(request, registry, common, remote_head, parents, unread, read_from, heads, floor,
                                        epoch, gone, stopped, lost, raising), mark=seen)
        rows, kept, retired, removed, released, carried, by_path = self._rows(
            registry, heads, history, numbers, _only_deleted(remote_head, parents, floor))
        if request.unknown == "released":
            for number in range(1, floor + 1):
                if number not in numbers:
                    rows[number] = Row(number, RELEASED, "", "")
                    released.append((number, UNKNOWN))
        released.sort()
        documents = self._documents(registry, [row for number, _ in released for row in (
            *(head.row(number) for head in heads), rows[number]) if row is not None and row.locator], tuple(rows.values()))
        for number, reason in released:
            if reason in (TWICE, UNNUMBERED):
                rows[number] = replace(rows[number], blob=documents[rows[number].locator].blob(self.git,
                                                                                               rows[number].blob))
        successors: dict[int, str] = {}
        for head in heads:
            for number, address in head.superseded:
                if rows[number].state == RETIRED:
                    successors.setdefault(number, address)
        prefixes: tuple[str, ...] = ()
        for prefix in [prefix for head in heads for prefix in head.prefixes] + [registry.prefix]:
            prefixes = ledger.with_prefix(prefixes, prefix)
        empty = stopped or not parents and not lost or (not unread and not released and len(parents) == 1
                                           and floor == heads[0].counter)
        restorable = stopped or (remote_head is None and len(parents) == 1 and not unread)
        plan = {
            **common,
            "kept": [registry.entry_id(number) for number in kept],
            "kept_by_path": [{"id": registry.entry_id(number), "number": number,
                              "path": place if registry.is_file else registry.repo_path(place)} for number, place in by_path],
            **self._kept_twice(registry, heads, kept, rows),
            "retired": [registry.entry_id(number) for number in retired],
            "removed": [registry.entry_id(number) for number in removed],
            "released": [{"id": registry.entry_id(number), "number": number, "reason": reason,
                          "path": registry.repo_path(rows[number].locator) if rows[number].locator else None}
                         for number, reason in released],
            "already_released": [registry.entry_id(number) for number in carried],
            "citations": self._citations({registry.entry_id(number) for number, _ in released}),
            "next": ([raising or (self._put_back(key, parents[0][0], gone) if restorable else "nothing to do")] if empty else
                     ([adoption(registry.path)] if any(rows[number].locator
                                                                             for number, _ in released) else [])
                     + ["tessr check --tree default"]),
            "steps": self._steps(registry, documents,
                                 {registry.entry_id(number) for number in [*(n for n, _ in released), *carried]}),
            "empty": empty, **(self._unseen(registry, heads, rows, floor) if gone and not stopped else {}),
        }
        plan["digest"] = digest_of(plan)
        return Plan(plan, remote_head, tuple(commit for commit, _, _ in parents),
                    tuple(rows[number] for number in sorted(rows)), floor, epoch, prefixes,
                    tuple(sorted(successors.items())), tuple(number for number, _ in released),
                    tuple(sorted({pair for head in heads for pair in head.drafts})), tuple(read_from),
                    acts=ledger.joined_acts(heads, rows.values(), (), lambda head, row: row.number), mark=seen)

    def _kept_twice(self, registry: Registry, heads: list[LedgerHead], kept: list[int], rows: dict[int, Row]) -> dict[str, Any]:
        """The kept numbers that two histories gave to one place under titles that differ, each with those titles
        (ADR-13.2); nothing where there is none. A title that both recorded, or none in one, says nothing."""
        if len(heads) < 2:
            return {}
        given = [ledger.granted_titles(self.git, registry.key, head.commit) for head in heads]
        out = []
        for number in kept:
            named = [dict.fromkeys(titles[number]) for titles in given if titles.get(number)]
            if len(named) > 1 and not set(named[0]).intersection(*named[1:]):
                out.append({"id": registry.entry_id(number), "number": number, "path": relink_path(registry, rows[number].locator),
                            "titles": list(dict.fromkeys(title for titles in named for title in titles))})
        return {"kept_twice": out} if out else {}

    def _joined(self, request: Request, registry: GlobalRegistry, common: dict[str, Any], remote_head: str | None,
                parents: list[tuple[str, str, LedgerHead | None]], unread: dict[str, tuple[str, ...]],
                read_from: list[str], heads: list[LedgerHead], floor: int, epoch: int, gone: bool, stopped: bool,
                lost: bool, raising: str | None) -> Plan:
        """The plan of a reset of the Global registry (ADR-34.2.4): the join of its histories by their names
        (`join.join`) in place of the rows rule, which would release every global entry for stating no number. The
        branch tips' declarations give rule 5's names; `--unknown released` releases each number at or below the floor
        no history records, as for any Registry. `gone`, `stopped` and `lost`, a deleted Ledger whose history this clone
        holds no more and that `--floor` starts above every number it knows of, are `plan`'s, and so is `raising`, the
        `next` where `--floor` is too low."""
        from ..registries.names import declared_at
        from . import join as joining

        tips = {**self.git.refs("refs/heads/"), **self.git.refs("refs/remotes/")}
        declared = frozenset().union(*(declared_at(self.git, oid, registry) for oid in sorted(set(tips.values()))))
        branches = {oid: name.split("/", 2 if name.startswith("refs/heads/") else 3)[-1] for name, oid in tips.items()}
        with leftout.giving():
            leftout.needed([leftout.Place(path, oid) for oid in sorted(branches) for path in registry.files],
                           lambda place: leftout.reads_on(place, branches[place.commit]))
        joined = (joining.recorded(heads[0], declared) if _only_deleted(remote_head, parents, floor)
                  else joining.join(registry, heads, floor, declared))
        rows = {row.number: row for row in joined.rows}
        days = dict(joined.days)
        released = [(number, TWICE) for number in joined.released]
        if request.unknown == "released":
            undated = committer_day(self.git, self.state.coordinate) if self.state.coordinate else ledger.today()
            for number in range(1, floor + 1):
                if number not in rows:
                    rows[number] = Row(number, RELEASED, "", "")
                    days[number] = undated
                    released.append((number, UNKNOWN))
        released.sort()
        counter = max([joined.counter, *rows]) if rows else joined.counter
        prefixes: tuple[str, ...] = ()
        for prefix in [prefix for head in heads for prefix in head.prefixes] + [registry.prefix]:
            prefixes = ledger.with_prefix(prefixes, prefix)
        unchanged = (len(heads) == 1 and not released and not joined.unbound and not joined.moves
                     and not joined.nameless and counter == heads[0].counter)
        empty = stopped or not parents and not lost or (not unread and len(parents) == 1 and unchanged)
        restorable = stopped or (remote_head is None and len(parents) == 1 and not unread)
        state = {number: row.state for number, row in rows.items()}
        plan = {
            **common, "counter": counter,
            "kept": [registry.entry_id(number) for number in sorted(rows) if state[number] == ledger.ACTIVE],
            "retired": [registry.entry_id(number) for number in sorted(rows) if state[number] == RETIRED],
            "removed": [],
            "released": [{"id": registry.entry_id(number), "number": number, "reason": reason, "path": None}
                         for number, reason in released],
            "already_released": [],
            "moved": [{"from": registry.entry_id(old), "to": registry.entry_id(new), "name": name}
                      for old, new, name in joined.moves],
            "merged": [registry.entry_id(number) for number in joined.merged],
            "unbound": [{"name": name, "ids": [registry.entry_id(number) for number, bound in joined.unbound
                                               if bound == name]}
                        for name in dict.fromkeys(name for _, name in joined.unbound)],
            "twice": list(joined.twice),
            "successors": [{"name": name, "successors": list(recorded)} for name, recorded in joined.successors],
            "nameless": [registry.entry_id(number) for number in joined.nameless],
            "declared": list(joined.declared),
            "citations": self._citations({registry.entry_id(number) for number, _ in released}),
            "next": ([raising or (self._put_back(registry.key, parents[0][0], gone) if restorable else "nothing to do")]
                     if empty else ["tessr check --tree default"]),
            "steps": [], "empty": empty, **(self._unseen(registry, heads, rows, counter) if gone and not stopped else {}),
        }
        plan["digest"] = digest_of(plan)
        return Plan(plan, remote_head, tuple(commit for commit, _, _ in parents),
                    tuple(rows[number] for number in sorted(rows)), counter, epoch, prefixes, joined.superseded,
                    tuple(number for number, _ in released), tuple(sorted({pair for head in heads for pair in head.drafts})),
                    tuple(read_from), joined.names, joined.unbound, days,
                    ledger.joined_acts(heads, rows.values(), joined.names, joining.entry_of(joined)))

    def _documents(self, registry: Registry, recorded: list[Row], rows: tuple[Row, ...]) -> dict[str, "Document"]:
        """The document of each released row's locator, as the default branch's tree at the commit the plan
        reads holds it: a directory registry's file at the locator, or at the path git proves it moved to; a file
        registry's row under its key. `rows` are E's rows, whose locators are no move target."""
        if not recorded or self.state.coordinate is None:
            return {row.locator: Document(row.number, registry.path if registry.is_file
                                          else registry.repo_path(row.locator), None) for row in recorded}
        tree = CommitTree(self.git, "default", self.state.coordinate)
        out: dict[str, Document] = {}
        for row in recorded:
            if row.locator in out:
                continue
            if registry.is_file:
                data = tree.read(registry.path)
                with leftout.of(tree):
                    found = self.index.rows(data, registry).find(row.locator[len(LOCATOR_MARK):]) if data else None
                out[row.locator] = Document(row.number, registry.path, data if found is not None else None, found)
                continue
            path = registry.repo_path(row.locator)
            data = tree.read(path)
            if data is None:
                moved = proven_path(self.git, registry, rows, row, tree, self.index)
                if moved is not None:
                    path, data = moved, tree.read(moved)
            out[row.locator] = Document(row.number, path, data)
        return out

    def _steps(self, registry: Registry, documents: dict[str, "Document"], ids: set[str]) -> list[dict[str, Any]]:
        """UGD-18 item 7: for each released row's document of every history the reset joins (`documents`, by
        locator), in path then line order, the steps it needs since adoption changes no file: a file whose name, at the
        path the default branch holds it (its locator, or where git proves it moved), states its released number is
        renamed, a row whose key states it is keyed anew, and each line of the document, as the
        default branch holds it, citing a released id (`ids`), its title heading included, is rewritten or removed."""
        pattern = token_pattern(self.state.prefixes(), self.state.relaxed())
        steps: list[tuple[tuple[bytes, int], dict[str, Any]]] = []
        scanned: dict[str, list] = {}
        for locator, document in documents.items():
            place = document.path.encode("utf-8", "surrogateescape")
            if registry.is_file:
                row = document.row
                if row is None:
                    continue
                if locator == LOCATOR_MARK + registry.entry_id(document.number):
                    steps.append(((place, row.key_line), {"path": document.path, "line": row.key_line,
                                                          "rekey": locator[len(LOCATOR_MARK):]}))
                lines = range(row.line, row.last_line + 1)
            else:
                outcome = registry.read(registry.locator(document.path))
                if outcome.kind == NUMBERED and outcome.number == document.number:
                    steps.append(((place, 0), {"path": document.path, "rename": renaming(
                        True, [document.path, Blank("<a name stating no number>")])}))
                lines = None
            if document.data is None:
                continue
            if document.path not in scanned:
                scanned[document.path] = scan_bytes(document.path, document.data, pattern)
            cited = dict.fromkeys((citation.line, citation.address.split(".", 1)[0])
                                  for citation in scanned[document.path]
                                  if citation.address.split(".", 1)[0] in ids
                                  and (lines is None or citation.line in lines))
            steps += [((place, line), {"path": document.path, "line": line, "cites": entry_id})
                      for line, entry_id in cited]
        return [step for _, step in sorted(steps, key=lambda item: item[0])]

    def _granted(self, registry: Registry, plan: Plan) -> dict[int, str]:
        """Each row's grant day in E (UGD-17): the earliest any parent records, a reset keeping every recorded date;
        a row no parent dates (a number released as unknown) is dated from the default branch's first-parent history
        (`stamped_days`)."""
        if plan.days is not None:
            return {row.number: plan.days[row.number] for row in plan.rows}
        heads = [head for commit in plan.read if (head := ledger.read_head(self.git, commit)) is not None]
        recorded: dict[int, str] = {}
        for head in heads:
            for number, day in head.granted:
                recorded[number] = min(day, recorded.get(number, day))
        undated = [row for row in plan.rows if row.number not in recorded]
        if undated:
            recorded.update(stamped_days(self.git, registry, self.state.coordinate, undated))
        return {row.number: recorded[row.number] for row in plan.rows}

    def _missing(self, key: str, seen: str, missing: bool, counter: int, top: int | None) -> None:
        fetch = (f"git fetch {operand(self.state.remote)} {seen} && tessr ledger reset {key} --plan --include {seen}"
                 if not self.state.local_mode else f"restore commit {seen}, then plan the reset with it: tessr ledger reset {key} --plan --include {seen}")
        raise fail("E-RESET-HISTORY", seen, "this clone saw grants that no reachable ledger history records",
                   f"the ledger commit {seen} (counter {counter}) in this clone",
                   "no such commit in the object database" if missing else
                   f"every reachable ledger at counter {top if top is not None else 'none'}",
                   f"{fetch}; if that history is lost, add --unknown released")

    def _reading(self, registry: Registry, heads: list[LedgerHead]) -> Registry:
        """`registry` with every other prefix a joined history records as a former one, read so by the state from here on:
        the clone's view may hold none of those histories."""
        former = tuple(dict.fromkeys(prefix for head in heads for prefix in head.prefixes if prefix != registry.prefix))
        registry = registry.reading(former)
        self.state = replace(self.state, registries={**self.state.registries, registry.key: registry})
        return registry

    def _records_of(self, number: int, heads: list[LedgerHead], history: dict[str, tuple[int, int, tuple[Row, ...]]]
                    ) -> list[Record]:
        """What each joined history records of `number` last; for one that no head records, each row that a commit of them
        recorded, with the newest such commit."""
        records = [(head.commit, row) for head in heads if (row := head.row(number)) is not None]
        if records:
            return records
        found: dict[Row, str] = {}
        for commit, (_, _, rows) in history.items():
            found.update((row, commit) for row in rows if row.number == number and row not in found)
        return [(commit, row) for row, commit in found.items()]

    def _rows(self, registry: Registry, heads: list[LedgerHead], history: dict[str, tuple[int, int, tuple[Row, ...]]],
              numbers: set[int], whole: bool = False):
        """Every number of H gets exactly one row of E, judged on each history's latest record (ADR-13.2, *The rows rule*):
        an ending in any history stands, but a removal that another history records the return of (ADR-5.2), and an active number is released where two documents hold it, or where its own
        states another or none; with `whole` (`_only_deleted`), it is kept whatever its document states. Answered with each
        number kept by its path alone, with that path's locator."""
        tree = None if self.state.coordinate is None else CommitTree(self.git, "default", self.state.coordinate)
        standing = Standing(self.git, self.index, registry, tree, self._above,
                            {commit: rows for commit, (_, _, rows) in history.items()})
        rows: dict[int, Row] = {}
        kept: list[int] = []
        by_path: list[tuple[int, str]] = []
        retired: list[int] = []
        removed: list[int] = []
        released: list[tuple[int, str]] = []
        carried: list[int] = []
        returned = {number for head in heads for number in ledger.recorded_returns(self.git, head.commit)}
        for number in sorted(numbers):
            records = self._records_of(number, heads, history)
            if number in returned:
                records = [record for record in records if record[1].state != REMOVED] or records
            ended = {row.state: row for _, row in reversed(records)}
            if RETIRED in ended and RELEASED not in ended:
                rows[number] = replace(ended[RETIRED], locator=standing.place_since(records) or ended[RETIRED].locator)
                retired.append(number)
                continue
            placed = [record for record in records if record[1].locator] or records  # `--unknown released` records no document
            place = standing.one_place(placed)
            commit, row = next((record for record in placed if record[1].locator == place), placed[0])
            if place is None:
                rows[number] = replace(row, state=RELEASED)
                released.append((number, TWICE))
            elif ended.keys() == {RELEASED}:
                rows[number] = row
                carried.append(number)
            elif RELEASED in ended:
                rows[number] = ended[RELEASED]
                released.append((number, EARLIER))
            elif REMOVED in ended:
                rows[number] = ended[REMOVED]
                removed.append(number)
            elif whole:
                rows[number] = row
                kept.append(number)
            elif (stated := standing.stated_at((commit, row))) is not None:
                rows[number] = row
                kept.append(number)
                if not numbered_by(registry, stated, number):
                    by_path.append((number, stated))
            else:
                rows[number] = replace(row, state=RELEASED)
                released.append((number, UNNUMBERED))
        return rows, kept, retired, removed, released, carried, by_path

    def _citations(self, released: set[str]) -> list[dict[str, Any]]:
        """The default branch's citations of every released id: what `check` refuses once the reset lands."""
        return self._cited(released.__contains__) if released else []

    def _unseen(self, registry: Registry | GlobalRegistry, heads: list[LedgerHead], rows: dict[int, Row], floor: int
                ) -> dict[str, Any]:
        """What a reset of a Ledger that is gone cannot list (ADR-2.2, *What was given after this clone's head has no
        row*): `last`, the last number it knows, and `unseen`, the only trace of the later ones, each Citation on the
        default branch, as the remote holds it, of a number at or below `floor` with no row."""
        prefix = f"{registry.prefix}-"

        def given(entry_id: str) -> bool:
            number = number_of(entry_id.removeprefix(prefix)) if entry_id.startswith(prefix) else None
            return number is not None and number <= floor and number not in rows

        return {"last": registry.entry_id(max(head.counter for head in heads)), "unseen": self._cited(given)}

    def _cited(self, wanted: Callable[[str], bool]) -> list[dict[str, Any]]:
        """The citations, in the default branch's tree at the commit read, of each entry id `wanted` holds for (UGD-8.2's
        table), in path then line order."""
        if self.state.coordinate is None:
            return []
        tree = CommitTree(self.git, "default", self.state.coordinate)
        heads = self.view()
        judgements = {key: judge(self.git, reg, heads[key], tree, self.index)
                      for key, reg in self.state.registries.items()}
        table = citation_table(self.git, tree, self.state, self.index,
                               judgements)
        found = [citation for citation in table.citations if wanted(citation.address.split(".", 1)[0])]
        found.sort(key=lambda citation: (citation.path.encode("utf-8", "surrogateescape"), citation.line,
                                         citation.start))
        return [{"address": citation.address, "path": citation.path, "line": citation.line,
                 "column": citation.column} for citation in found]

    # -- the apply -------------------------------------------------------------------------------------------

    def apply(self, request: Request, registry: Registry, confirm: str | None, digest: str | None) -> dict[str, Any]:
        key = registry.key
        again = (f"read the plan: tessr ledger reset {key} --plan; then confirm it with its digest: tessr ledger reset "
                 f"{key} --confirm {key} --digest <its digest>")
        if confirm != key:
            raise fail("E-RESET-CONFIRM", "confirm", "a reset is applied only when the registry's key is typed",
                       f'the registry key "{key}"', "no key" if confirm is None else f'"{confirm}"', again)
        if digest is None:
            raise fail("E-RESET-CONFIRM", "digest", "a reset is applied only with the digest of the plan it confirms",
                       "the digest tessr ledger reset --plan printed", "no digest", again)
        plan = self.plan(request, registry)
        alloc, created = ledger.ledger_ref(key), reset_ref(key, plan.epoch)
        if digest != plan.digest:
            raise fail("E-RESET-MOVED", alloc, "the plan changed since it was confirmed", f"digest {digest}",
                       plan.digest, f"plan it again, read it, and confirm the new digest: tessr ledger reset {key} --plan")
        if plan.empty:
            raise fail("E-RESET-CONFIRM", key, "the reset would change nothing, and a reset that changes nothing is "
                       "not written", "a reset that releases a number, joins histories or raises the counter",
                       "nothing to reset", plan.json["next"][0])
        built = ledger.build_reset(self.git, key, plan.parents, plan.counter, plan.epoch, list(plan.rows),
                                   plan.prefixes, self._granted(registry, plan), plan.superseded,
                                   list(plan.released), self.runtime.clone_id(), secrets.token_hex(8),
                                   plan.drafts, self.state.horizon, plan.names, plan.unbound, plan.acts)
        built.write(self.git)
        result = self.push(built.commit, plan.remote_head, alloc, created)
        back = read_back(self.git, self.state, [alloc, created], "the reset")
        if result.returncode == 0 and back[created] == built.commit and self._holds(built.commit, alloc, back[alloc]):
            self._record(key, plan, built.commit)
            head = ledger.read_head(self.git, plan.remote_head) if plan.remote_head is not None else None
            if head is None or registry.prefix not in head.prefixes:
                allocator = Allocator(self.git, self.runtime, self.state)
                with suppress(ConvergenceRefusal):  # another Ledger's loss, which its own acts refuse
                    allocator.read_back()
                allocator.judged(key, plan.remote_head, allocator.fetched_view())
            return {"plan": False, "registry": key, "epoch": plan.epoch, "ledger": built.commit,
                    "counter": plan.counter, "refs": [alloc, created], "digest": plan.digest,
                    "released": [item["id"] for item in plan.json["released"]], "next": plan.json["next"]}
        raise self._lost(key, plan, built.commit, alloc, created, result, back)

    def push(self, commit: str, old: str | None, alloc: str, created: str) -> Completed:
        """Both refs in one transaction without force: an atomic push, each ref naming the value the plan read, `old`
        for the Ledger and none for the epoch's reset ref (`allocator.lease`, ADR-2.2), so a Ledger forced back or
        deleted since takes nothing, and which lands only while the default branch stands where the plan read it (`unmoved`);
        or in local mode one `update-ref --stdin` transaction that verifies the same (`verified`); refused
        `E-DRAFT-SHARED` in a drafting tree (`moves.guard_shared`)."""
        moves.guard_shared(self.git, "tessr ledger reset", self.state)
        if self.state.local_mode:
            update = f"update {alloc} {commit} {old}\n" if old else f"create {alloc} {commit}\n"
            return self.git.run("update-ref", "--stdin", input_bytes=(
                verified(self.state) + update + f"create {created} {commit}\n").encode("utf-8", "surrogateescape"))
        held, branch = unmoved(self.state)
        return self.git.run("push", "--atomic", "--porcelain", lease(alloc, old), lease(created, None), held,
                            self.state.remote, f"{commit}:{alloc}", f"{commit}:{created}", branch)

    def _holds(self, commit: str, alloc: str, head: str | None) -> bool:
        """Whether the Ledger ref `alloc`, read back at `head`, holds the reset commit `commit` (ADR-2.2, *Never
        twice*): `head` is `commit`, or a commit that descends from it, another clone's write on top of the reset made
        between its push and its read-back. `commit` holds a nonce drawn for this reset, so no other clone builds on it
        before the remote holds it. A `head` this clone lacks, which only a remote holds, is fetched first, its objects
        only, as the plan fetches (`_remote`); a `head` the fetch does not bring, the ref forced elsewhere meanwhile,
        holds nothing."""
        if head is None:
            return False
        if head == commit:
            return True
        if not self.git.has_commit(head):
            fetched = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=",
                                   self.state.remote, alloc)
            if fetched.returncode != 0:
                raise remote_error(self.state.remote, "fetching the ledger the reset's read-back found failed: whether "
                                   "the reset landed is unknown; git ls-remote shows it", fetched)
        return self.git.has_commit(head) and self.git.is_ancestor(commit, head)

    def _record(self, key: str, plan: Plan, commit: str) -> None:
        """The clone's view of a landed reset: its ledger head, its reset ref, its high-water mark, each the reset
        commit itself, never a head read back that descends from it: what another clone wrote on top is fetched as any
        other write is."""
        if not self.state.local_mode:
            remote = self.state.remote
            self.git.check("update-ref", f"refs/tessera/fetched/{remote}/{key}", commit)
            self.git.check("update-ref", f"{fetched_reset_prefix(remote, key)}{plan.epoch}", commit)
        acted.land(key, [f"reset at {commit[:12]}"])
        Allocator(self.git, self.runtime, self.state).reset_mark(key, commit, plan.counter, plan.mark)

    def _lost(self, key: str, plan: Plan, commit: str, alloc: str, created: str, result: Completed,
              back: dict[str, str | None]) -> TesseraError:
        """What the read-back shows, never what the push's report said."""
        shown = f"read back: {alloc} at {back[alloc] or 'no ref'}, {created} at {back[created] or 'no ref'}"
        landed = [name for name, holds in ((alloc, self._holds(commit, alloc, back[alloc])),
                                           (created, back[created] == commit)) if holds]
        if landed:
            what = "both refs landed, yet the push exited " + str(result.returncode) if len(landed) == 2 else (
                f"only {landed[0]} landed")
            return fail("E-ALLOC-REMOTE", alloc, f"the reset push did not complete as one transaction: {what}",
                        f"both refs at {commit} and a push that exits 0", shown,
                        "see the ledger as it stands: tessr status && git ls-remote")
        if back[alloc] != plan.remote_head or back[created] is not None:
            return fail("E-RESET-MOVED", alloc, "the ledger moved before the reset landed; nothing of this reset landed",
                        f"{alloc} at {plan.remote_head or 'no ref'} and no {created}", shown,
                        f"plan it again, read it, and confirm the new digest: tessr ledger reset {key} --plan")
        moved = branch_moved(self.git, self.state, "E-RESET-MOVED", "the reset",
                             f"plan it again, read it, and confirm the new digest: tessr ledger reset {key} --plan")
        if moved is not None:
            return moved
        refusal = push_refusal(result, None if self.state.local_mode else self.state.remote)
        refused = ("the local ledger and reset refs could not be updated" if self.state.local_mode
                   else "the remote refused the reset push")
        return fail(refusal.code, alloc, f"{refused}; nothing landed", "both refs updated",
                    f"{shown}; {refusal.words}", refusal.next)
