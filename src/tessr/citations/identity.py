"""The identity of cited sections: a citation means the title its address held in the
commit that introduced the citation's line (plain blame), and the cited node is followed from there to
the judged tree by its title alone; anything else is refused with a named choice.

- **Citations** are `citations.py`'s, the one citation table. Only citations with
  segments whose entry is bound or followed in the judged tree reach this judge; every other citation is
  `check`'s.
- **Attribution** runs the pinned blame invocation, one call per citing file with every citation
  line as `-L n,n`, on a pool of workers merged in path order; the full call at a tip, the range call
  `<last-seen>..<tip>` when the last-seen tip is on the tip's first-parent chain, `^<HEAD> <judged>` for the
  working and the staged tree, their text a commit made for the call (`uncommitted`), with the five reading
  rules and the fallback.
- **A line in which Addresses alone changed** since `HEAD`, and lines alike that blame refuses, are read by
  `pending.py`'s rule instead (`CitationJudge._placed`, `_Sections`).
- **Git answers about commits in the object view** (ADR-29.2.5), where no setting and no replace ref reaches it; a
  non-empty `info/grafts` is refused.
- **Meaning and lineage** (UGD-8.3): the entry's document at the introducing commit is located on the judged tree's
  first-parent history by following its path back through exact moves (read backwards), and each version of the page
  from there is handed to `meaning.follow`, with the lines of the moves files only where a title does not tell
  (`CitationJudge._read_through`). A citation off the first-parent chain enters it at the first first-parent commit
  that has its introducing commit as an ancestor, judged as one step. A chain that starts at a commit relocating the
  registry (UGD-7.1) continues below the former storage, each document read under the declaration it was written in.

`judge` returns one verdict per citation it is given; `check` calls it for the citations its own
table routes here, and `renumber` and `confirm` call it too."""

from __future__ import annotations

import bisect
import contextlib
import contextvars
import hashlib
import os
import re
import threading
from collections import Counter, deque
from dataclasses import dataclass, field, replace
from functools import cached_property, partial
from typing import Any, Callable, Collection, Iterable, Sequence

from ..config.config import (REGISTRIES_FILE, DesiredState, FormatContext, Registry, declared_registries,
                             history_context, readable_at, registries_at, registries_at_many, relocated)
from ..documents import address as grammar
from ..documents.forms import form_key, heading_table, node_table
from ..documents.markdown import canonical_body, masked_form, split_lines
from ..documents import rows as rowform
from ..documents.rows import LOCATOR_MARK, TABLE
from ..foundation.environment import Remembered
from ..foundation import leftout, toml
from ..foundation.errors import NOWHERE, Diagnostic, TesseraError, fail, listed_in_next, literal, operand, place_in_next, title_in_next
from ..foundation.gitio import Git, failed
from ..foundation.numbers import number_of
from ..foundation.wire import canonical_json
from ..registries.changed_names import ChangedNames, changed_names
from ..registries.entries import EntryState, Judgement, judge, recorded_file
from ..registries.history import BlobForms, first_parent_reaches, follow_targets
from ..registries.index import DerivedIndex
from ..registries.recorded_documents import RecordedDocuments
from ..registries import drafts, moves as moving
from ..registries.ledger import VACATED, LedgerHead
from ..registries.moves import DROPPED as DROPPED_TARGET, Confirmation, SectionMove
from ..registries.trees import (INDEX, BlobTree, CommitTree, IndexTree, PastTree, Tree, has_grafts, holder, merge_heads,
                                parse_raw)
from . import baseline as baselines
from .citations import Citation, CitationTable, citation_table, tokens_of
from .rewritten import CHOSEN, Alike, OldLine, OldLines, Question, Rewriting, Told, Version, old_lines, squashed_over
from . import meaning, neighbours, pending
from .uncommitted import Uncommitted, committed

GIT_FLOOR = (2, 34, 1)
TREE = "tree"
SHALLOW_MARK = "shallow:"
BASELINE_MARK = "baseline:"
ADOPTED_MARK = "adopted:"
CHANGE = "change"
RESOLVES = "resolves"
STALE = "stale"
IDENTITY = "identity"
ASKED = "asked"
"""Nothing tells which section the line means since `HEAD` or since a commit: `E-CITE-STALE` with no rewrite (ADR-6.2)."""
DROPPED = "dropped"
HISTORY = "history"
SHALLOW = "shallow"
OUTSIDE = "outside"
_REGULAR = ("100644", "100755")
_NO_NODES: list[Any] = []
_VERSION = re.compile(r"git version (\d+)\.(\d+)(?:\.(\d+))?")
_HEADER = re.compile(rb"([0-9a-f]{40}|[0-9a-f]{64}) (\d+) (\d+)(?: \d+)?\Z")
BLAME = ("-c", "diff.algorithm=myers", "-c", "diff.indentHeuristic=true", "blame", "--porcelain",
         "--no-ignore-revs-file", "--no-textconv", "--no-root")
STALE_NEXT = "tessr fix"
SHALLOW_NEXT = "git fetch --unshallow"


def cpus() -> int:
    """The CPUs available to the engine, c: its affinity where the OS has one, else every CPU."""
    return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)


class Batch:
    """One request's blames on the pool: its tasks
    not yet started, in the order submitted, how many of them run, and its place in the pool's line. `results` waits
    for them; a request has at most one batch on the pool, since it waits for its batch before it submits another."""

    def __init__(self, pool: "BlamePool", tasks: list[Callable[[], Any]]):
        self._pool = pool
        self._done = threading.Condition(pool._mutex)
        self.waiting: deque[tuple[int, Callable[[], Any]]] = deque(enumerate(tasks))
        self.running = 0
        self.turn = 0
        self._left = len(tasks)
        self._values: list[Any] = [None] * len(tasks)
        self._failures: dict[int, BaseException] = {}

    def finished(self, index: int, value: Any, failure: BaseException | None) -> None:
        """Task `index` returned `value` or raised `failure`; called by its worker with the pool's lock held."""
        self.running -= 1
        self._left -= 1
        if failure is None:
            self._values[index] = value
        else:
            self._failures[index] = failure
        self._done.notify_all()

    def results(self) -> list[Any]:
        """Each task's result, in the order of the tasks, whatever order they ran in. When a task fails (or the
        waiting thread is interrupted), the tasks not yet started are withdrawn and those running are awaited before
        the exception is raised: of the failed tasks, the first in the order of the tasks."""
        with self._done:
            try:
                while self._left and not self._failures:
                    self._done.wait()
            finally:
                self._left -= self._pool._withdraw(self)
                while self.running:
                    self._done.wait()
            if self._failures:
                raise self._failures[min(self._failures)]
            return self._values


class BlamePool:
    """The engine's one pool of attribution workers: every blame of
    every request runs on it, none on a request's thread, so at most w blames run at once however many requests are
    served. The engine sizes it once at start (`size`, with the w of `connections.capacity`); a worker thread is
    started only when a task finds none idle, up to w.

    A request submits its blames as one batch, and the batches with blames waiting stand in a line: a batch joins the
    line's end when it is submitted and goes back to
    the end each time a worker takes one of its blames; a free worker takes the next blame of the batch that has the
    fewest blames running, the first in the line among those. So no batch waits for another to finish: a commit hook's
    few blames are not queued behind another request's full build. The order decides when a blame runs, never what it
    answers: each batch's results are returned in the order of its tasks (AC-31)."""

    def __init__(self) -> None:
        self._mutex = threading.Lock()
        self._ready = threading.Condition(self._mutex)
        self._line: list[Batch] = []
        self._turns = 0
        self._workers = 0
        self._threads = 0
        self._idle = 0
        self._local = threading.local()
        self._started: list[threading.Thread] = []

    def size(self, workers: int) -> None:
        """At most `workers` blames run at once from now on: a worker past that count ends once its task is done."""
        if workers < 1:
            raise ValueError(f"the attribution pool needs at least one worker, not {workers}")
        with self._ready:
            self._workers = workers
            self._ready.notify_all()

    def end(self) -> None:
        """Every worker ended and joined, the pool unsized until `size` is called again: what the engine does once it
        has stopped and no blame runs (`Engine.end`), so an engine served in a process that goes on leaves no worker
        behind."""
        with self._ready:
            self._workers = 0
            self._ready.notify_all()
            started, self._started = self._started, []
        for worker in started:
            worker.join()

    def on_pool(self) -> bool:
        return getattr(self._local, "worker", False)

    def run(self, tasks: list[Callable[[], Any]]) -> list[Any]:
        """Each task's result, in the order of `tasks`, every task run on the pool as one batch (`Batch.results`)."""
        return self.submit(tasks).results()

    def submit(self, tasks: list[Callable[[], Any]]) -> Batch:
        """`tasks` as one batch at the line's end; its results are read with `Batch.results`. Each runs in the context
        of the thread that submits it, so its object reads are its request's (ADR-29.2.1)."""
        batch = Batch(self, [partial(contextvars.copy_context().run, task) for task in tasks])
        if not tasks:
            return batch
        with self._ready:
            if self._workers < 1:
                raise RuntimeError("the attribution pool was never sized: the engine sizes it at start")
            batch.turn = self._next_turn()
            self._line.append(batch)
            waiting = sum(len(queued.waiting) for queued in self._line)
            self._started = [worker for worker in self._started if worker.is_alive()]
            for _ in range(min(self._workers - self._threads, waiting - self._idle)):
                worker = threading.Thread(target=self._work, name="tessr-blame", daemon=True)
                self._started.append(worker)
                worker.start()
                self._threads += 1
            self._ready.notify(len(tasks))
        return batch

    def _next_turn(self) -> int:
        self._turns += 1
        return self._turns

    def _withdraw(self, batch: Batch) -> int:
        """`batch`'s tasks not yet started leave the pool; how many. Called with the pool's lock held."""
        withdrawn = len(batch.waiting)
        if withdrawn:
            batch.waiting.clear()
            self._line.remove(batch)
        return withdrawn

    def _work(self) -> None:
        self._local.worker = True
        with self._ready:
            while True:
                while not self._line and self._threads <= self._workers:
                    self._idle += 1
                    self._ready.wait()
                    self._idle -= 1
                if self._threads > self._workers:
                    self._threads -= 1
                    self._ready.notify()
                    return
                batch = min(self._line, key=lambda queued: (queued.running, queued.turn))
                index, task = batch.waiting.popleft()
                if not batch.waiting:
                    self._line.remove(batch)
                batch.running += 1
                batch.turn = self._next_turn()
                self._mutex.release()
                value, failure = None, None
                try:
                    value = task()
                except BaseException as exc:
                    failure = exc
                finally:
                    self._mutex.acquire()
                batch.finished(index, value, failure)


POOL = BlamePool()
"""The engine's attribution pool: one per engine process, sized at its start."""


JUDGE_NEEDS = "the citation judge needs git 2.34.1 or later, the oldest git its blame invocation is measured on"


def check_git_version(git: Git, needs: str = JUDGE_NEEDS) -> None:
    """Below git 2.34.1 the citation judge does not start (UGD-8.3): every verdict exits 2. `needs` names the
    verb that refuses and why (`tessr ledger reset` checks the same floor before its first git call, UGD-18)."""
    text = git.check("--version").text.strip()
    match = _VERSION.match(text)
    found = tuple(int(group or 0) for group in match.groups()) if match else None
    if found is None or found < GIT_FLOOR:
        raise fail("E-GIT-VERSION", "git", needs, "git 2.34.1 or later", text or "no version", "install git 2.34.1 or later and put it first on PATH")


def grafts_error(git: Git) -> Diagnostic:
    location = git.check("rev-parse", "--git-path", "info/grafts").text.strip()
    return Diagnostic("E-RESOLVE-SHALLOW", location,
                      "the identity of cited sections reads history, and this repository holds info/grafts, "
                      "which no flag neutralises", "a repository without grafts", "a non-empty info/grafts",
                      "git replace --convert-graft-file", path=NOWHERE)


def history_refusal(git: Git) -> Diagnostic | None:
    """The identity of cited sections refused as a whole: a non-empty `info/grafts`, which no flag neutralises, is
    the judgement's one error and no citation gets a verdict; None when history can be read. `CitationJudge.judge`
    returns it, and the LSP door's semantic tokens read it, so no routed citation reads refused where `check`
    locates none (what reads grey or red)."""
    return grafts_error(git) if has_grafts(git) else None


def has_segments(citation: Citation) -> bool:
    return "." in citation.address


# -- attribution --------------------------------------------------------------------------------

@dataclass(frozen=True)
class BlameLine:
    final: int
    commit: str
    path: str
    line: int
    boundary: bool
    text: bytes = b""
    """The line's bytes in the blamed tip, its line ending excluded."""


def _unquote(raw: bytes) -> str:
    """A path as git writes it after `filename `: C-quoted when it holds special bytes."""
    if not raw.startswith(b'"'):
        return raw.decode("utf-8", "surrogateescape")
    out = bytearray()
    index = 1
    escapes = {ord("n"): 10, ord("t"): 9, ord('"'): 34, ord("\\"): 92, ord("a"): 7, ord("b"): 8, ord("f"): 12,
               ord("r"): 13, ord("v"): 11}
    while index < len(raw) - 1:
        byte = raw[index]
        if byte == 92:
            following = raw[index + 1]
            if 48 <= following <= 55:
                out.append(int(raw[index + 1:index + 4], 8))
                index += 4
                continue
            out.append(escapes[following])
            index += 2
            continue
        out.append(byte)
        index += 1
    return bytes(out).decode("utf-8", "surrogateescape")


def parse_porcelain(out: bytes) -> list[BlameLine]:
    """`git blame --porcelain`: a commit's `boundary` and `filename` are written with its first group; a
    later group of the same commit repeats `filename` only when the commit touched several paths."""
    rows: list[BlameLine] = []
    boundary: set[str] = set()
    filename: dict[str, str] = {}
    commit, original, final = "", 0, 0
    for raw in out.split(b"\n"):
        if raw.startswith(b"\t"):
            rows.append(BlameLine(final, commit, filename[commit], original, commit in boundary, raw[1:]))
            continue
        header = _HEADER.match(raw)
        if header is not None:
            commit, original, final = header.group(1).decode("ascii"), int(header.group(2)), int(header.group(3))
        elif raw == b"boundary":
            boundary.add(commit)
        elif raw.startswith(b"filename "):
            filename[commit] = _unquote(raw[len(b"filename "):])
    return rows


@dataclass(frozen=True)
class Shallow:
    """The clone's shallow file: its commits, and the digest of the object view, which every history-derived record of
    the index is keyed by, so a clone deepened, unshallowed or re-shallowed recomputes them."""

    commits: frozenset[str]
    digest: str

    @staticmethod
    def read(git: Git) -> "Shallow":
        view = git.view()
        return Shallow(view.cut(), view.digest)


class _Fallback(Exception):
    """A line the range call cannot attribute: the file is blamed in full."""


@dataclass(frozen=True)
class Bound:
    """The identity baseline an attribution is bounded by (ADR-6.2): `commit`, the effective identity
    baseline C, given as `^C` to every blame and keying every attribution record; and `earlier`, every value the key
    held on the default branch's first-parent history, newest declaration first, which bound the attribution of a line
    git credits to another boundary commit. The read point is no part of a key: a blame bounded by `^C` reads no
    configuration, and a line credited to C is read in a form every step to the read point leaves equal, which the
    lineage record's own key names."""

    commit: str
    earlier: Callable[[], list[str]]
    adopted: bool = False
    """Whether `commit` is a Registry's adoption commit A_K rather than the effective identity baseline (ADR-6.2,
    RUL-162.2): a line it holds is introduced there all the same, marked `ADOPTED_MARK`, since A_K is never verified
    and may be older than the readable boundary."""

    @property
    def mark(self) -> str:
        return ADOPTED_MARK if self.adopted else BASELINE_MARK

    def below(self, git: Git, commit: str) -> str | None:
        """The newest earlier identity baseline that is `commit` or one of its ancestors; None when there is none."""
        return next((value for value in self.earlier()
                     if value == commit or git.is_ancestor(value, commit)), None)


class Attributor:
    """Introducing commits of citation lines, cached per tip in the derived index (`attributions`), with
    the last tip each slot served (`attribution-last`) from which a range call continues."""

    def __init__(self, git: Git, index: DerivedIndex, prefixes: list[str], shallow: "Shallow",
                 bound: Bound | None = None, descends: Callable[[str, str, str], bool] | None = None):
        self.git = git
        self.index = index
        self.prefixes = sorted(prefixes)
        self.shallow = shallow.commits
        self.view_digest = shallow.digest
        self.zero = git.zero_oid()
        self.bound = bound
        self.descends = descends
        """Whether a commit descends from an adoption floor, `(floor, commit, tip)` (`History.descends_from`)."""
        self._roots: dict[str, bool] = {}
        self._roots_lock = threading.Lock()
        self._tip: str | None = None
        self.taken_out = True
        """Whether the judged tree can lack a file that `HEAD` holds: False once `at_tree` found that it lacks none."""

    def _key(self, **extra: Any) -> dict[str, Any]:
        bounded = ({"adopted" if self.bound.adopted else "baseline": self.bound.commit} if self.bound is not None
                   else {})
        return {"prefixes": self.prefixes, "view": self.view_digest, **bounded, **extra}

    def _bound(self) -> str | None:
        return self.bound.commit if self.bound is not None else None

    def _bounded(self, revision: list[str]) -> list[str]:
        return [f"^{self.bound.commit}", *revision] if self.bound is not None else revision

    def blame(self, path: str, lines: list[int], revision: list[str], judged: Uncommitted | None = None,
              first_parent: bool = False) -> list[BlameLine]:
        """One file's porcelain lines, blamed on the engine's pool and nowhere else: a blame on any other
        thread would run past the w the descriptor budget allows, so it is refused as a defect. `judged`, the commit
        of the judged tree when `revision` names it: a line git credits to it is no commit's (`self.zero`)."""
        if not POOL.on_pool():
            raise fail("E-ENGINE-INTERNAL", path, "a blame ran outside the engine's attribution pool",
                       "every blame on the pool's workers", f"a blame on thread {threading.current_thread().name}",
                       "report this to the Tessera maintainers")
        ranges = [arg for line in lines for arg in ("-L", f"{line},{line}")]
        followed = ["--first-parent"] if first_parent else []
        git = self.git if judged is None else judged.git
        rows = parse_porcelain(git.check(*BLAME, *followed, *ranges, *revision, "--", path).stdout)
        if judged is None:
            return rows
        return [replace(row, commit=self.zero) if row.commit == judged.commit else row for row in rows]

    def credited(self, lines: dict[str, list[int]], revision: list[str], judged: Uncommitted | None = None
                 ) -> dict[str, dict[int, str]]:
        """The commit blame credits each line of `lines` to under `revision`, which names `judged`, if given, as `blame`
        reads it. No record is read or written: the answer depends on the revisions a request was told."""
        rows = self._run({path: partial(self.blame, path, numbers, revision, judged)
                          for path, numbers in lines.items()})
        return {path: {row.final: row.commit for row in found} for path, found in rows.items()}

    def credited_in(self, asked: dict[str, tuple[str, list[str], list[int]]]) -> dict[str, dict[int, str]]:
        """`credited` for texts of several commits: by name, the path, the revisions and the lines of each."""
        rows = self._run({name: partial(self.blame, path, numbers, revision)
                          for name, (path, revision, numbers) in asked.items()})
        return {name: {row.final: row.commit for row in found} for name, found in rows.items()}

    def _is_root(self, commit: str) -> bool:
        """Whether `commit` has no parent, read once per commit whichever blame thread asks first (AC-195)."""
        with self._roots_lock:
            if commit not in self._roots:
                found = self.git.objects([commit])[0]
                if found is None or found[1] != "commit":
                    raise TesseraError(self.git.unreadable(
                        "git cat-file", "a commit git blame named cannot be read", f"commit {commit}",
                        "no such commit" if found is None else f"a {found[1]}"))
                header = found[2].split(b"\n\n", 1)[0]
                self._roots[commit] = not any(line.startswith(b"parent ") for line in header.split(b"\n"))
            return self._roots[commit]

    def read(self, rows: list[BlameLine], last: str | None, cached: dict[str, dict[int, str]] | None,
             full: bool, bound: str | None, path: str) -> dict[int, str]:
        """The five reading rules on one file's porcelain lines, `path` the file's path in the blamed tip; `last` is the
        range's last-seen tip; `bound`, the identity baseline the blame was given as `^<bound>`, None for an unbounded
        blame (ADR-6.2): a line the identity baseline holds is introduced there (`BASELINE_MARK`), one git credits to
        it and, in a full call, one git credits to another boundary commit whose bytes its blob holds (`_held`); any
        other line a full call credits to another boundary commit keeps its own introduction (`_beyond`)."""
        held = self._held(rows, last, bound, path) if full and bound is not None else set()
        out: dict[int, str] = {}
        for row in rows:
            if row.commit == self.zero:
                out[row.final] = TREE
            elif not row.boundary:
                out[row.final] = row.commit
            elif last is not None and row.commit == last:
                found = (cached or {}).get(row.path, {}).get(row.line)
                if found is None:
                    raise _Fallback()
                out[row.final] = found
            elif row.commit == bound or row.final in held:
                out[row.final] = (self.bound.mark if bound == self.bound.commit else BASELINE_MARK) + bound
            elif row.commit in self.shallow:
                out[row.final] = SHALLOW_MARK + row.commit
            elif self._is_root(row.commit):
                out[row.final] = row.commit
            elif not full:
                raise _Fallback()
            elif bound is not None:
                out[row.final] = self._beyond(row)
            else:
                raise fail("E-ENGINE-INTERNAL", row.path,
                           "an unbounded blame stopped on a commit that is neither a root nor a shallow boundary",
                           "a root commit or a commit of the shallow file", row.commit,
                           "report this repository's history shape to the Tessera maintainers")
        return out

    def _held(self, rows: list[BlameLine], last: str | None, bound: str, path: str) -> set[int]:
        """The lines a bounded blame credits to a boundary commit other than `bound` that `bound` holds all the same
        (ADR-6.2): a merge that reorders a block reads a line its first parent holds as changed, and git then
        passes it to the branch. Each is looked for in `bound`'s blob at `path`, every identical line counted once: the
        lines git credits to `bound` take their matches first, then the others in file order; a line matched is
        `bound`'s, by its final line number."""
        others = sorted((row for row in rows if row.boundary and row.commit not in (bound, last, self.zero)),
                        key=lambda row: row.final)
        if not others:
            return set()
        spec = f"{bound}:{path}"
        blob = self.git.read_paths([spec])[spec]
        if blob is None:
            return set()
        available = Counter(blob.split(b"\n"))
        for row in sorted(rows, key=lambda row: row.final):
            if row.boundary and row.commit == bound and available[row.text] > 0:
                available[row.text] -= 1
        held = set()
        for row in others:
            if available[row.text] > 0:
                available[row.text] -= 1
                held.add(row.final)
        return held

    def _beyond(self, row: BlameLine) -> str:
        """A line a bounded call credits to a boundary commit other than its bound, a commit reached through a branch
        forked before the identity baseline (ADR-6.2, the merge case): its introduction found by the same attribution
        at that commit, bounded by the newest earlier identity baseline below it, or by none."""
        earlier = self.bound.below(self.git, row.commit)
        if earlier == row.commit:
            return BASELINE_MARK + row.commit
        revision = [f"^{earlier}", row.commit] if earlier is not None else [row.commit]
        rows = self.blame(row.path, [row.line], revision)
        found = self.read(rows, None, None, True, earlier, row.path)
        return found[row.line]

    def _run(self, tasks: dict[str, Callable[[], dict[int, str]]]) -> dict[str, dict[int, str]]:
        """Each task on the engine's pool (`POOL`); the results merged in path order, so nothing depends on the pool's
        size, on completion order or on what else the pool ran (AC-31)."""
        order = sorted(tasks, key=lambda name: name.encode("utf-8", "surrogateescape"))
        return dict(zip(order, POOL.run([tasks[path] for path in order])))

    def at_commit(self, tip: str, lines: dict[str, list[int]], slot: str) -> dict[str, dict[int, str]]:
        """The attribution of every line of `lines` at commit `tip`. The record kept for a tip is the union of
        every line attributed there (`check --changed` asks for a part of a tip's lines): only the lines it
        lacks are attributed, and an attribution is a function of the tip and the line alone."""
        self._tip = tip
        cached = self.index.get("attributions", self._key(tip=tip))
        known = _decode(cached) if cached is not None else {}
        need = {path: [number for number in numbers if number not in known.get(path, {})]
                for path, numbers in lines.items()}
        need = {path: numbers for path, numbers in need.items() if numbers}
        if not need:
            self._served(tip, slot)
            return known
        result = self._attribute(tip, need, slot)
        merged = {path: dict(rows) for path, rows in known.items()}
        for path, rows in result.items():
            merged.setdefault(path, {}).update(rows)
        self.index.put("attributions", self._key(tip=tip), _encode(merged))
        self._served(tip, slot)
        return merged

    def _served(self, tip: str, slot: str) -> None:
        """The slot's last-seen tip becomes `tip` whenever the slot serves its attributions, computed or read whole
        from the tip's record (`check --tree default` fills `HEAD`'s record in the `commit` slot, a branch switch
        lands on a tip already attributed), so the next tip's range call continues from it rather than from an older
        tip or from nothing; written only when it moves."""
        key = self._key(slot=slot)
        last = self.index.get("attribution-last", key)
        if last is None or last.get("tip") != tip:
            self.index.put("attribution-last", key, {"tip": tip})

    def _attribute(self, tip: str, lines: dict[str, list[int]], slot: str) -> dict[str, dict[int, str]]:
        """Each line of `lines` at `tip`, its introducing commit; at the identity baseline itself, every line the tip
        holds is the baseline's (ADR-6.2), and no blame runs: `git blame ^<C> <C>` has no commit left to blame, and
        git then reads the working tree's file in its place."""
        if self._bound() == tip:
            return {path: {number: self.bound.mark + tip for number in numbers} for path, numbers in lines.items()}
        last_record = self.index.get("attribution-last", self._key(slot=slot))
        last = last_record["tip"] if last_record else None
        previous = None
        if last is not None and last != tip:
            stored = self.index.get("attributions", self._key(tip=last))
            if stored is not None and first_parent_reaches(self.git, last, tip):
                previous = _decode(stored)
        if previous is None:
            result = self._run({path: (lambda path=path, numbers=numbers: self._full(path, numbers, self._bounded([tip])))
                                for path, numbers in lines.items()})
        else:
            touched = self._touched(last, tip)
            tasks = {}
            result = {}
            for path, numbers in lines.items():
                old = previous.get(path, {})
                if path not in touched and all(number in old for number in numbers):
                    result[path] = {number: old[number] for number in numbers}
                else:
                    tasks[path] = (lambda path=path, numbers=numbers:
                                   self._ranged(path, numbers, [f"{last}..{tip}"], last, previous,
                                                self._bounded([tip]), None))
            result.update(self._run(tasks))
        return result

    def _full(self, path: str, numbers: list[int], revision: list[str], judged: Uncommitted | None = None) -> dict[int, str]:
        found = self.read(self.blame(path, numbers, revision, judged), None, None, True, self._bound(), path)
        return self._entered(path, found, revision, judged)

    def _entered(self, path: str, found: dict[int, str], revision: list[str], judged: Uncommitted | None) -> dict[int, str]:
        """Under an adoption floor (ADR-6.2), a line `found` credits to a commit that does not descend from A_K, one a
        branch forked before the adoption brought in, is introduced at its entry into the first-parent chain: the
        commit `git blame --first-parent` credits for it, one call per file holding such a line, so nothing written
        before the adoption is held against it and every rename after its entry is judged."""
        if self.bound is None or not self.bound.adopted:
            return found
        strays = sorted(line for line, credited in found.items()
                        if _is_commit(credited) and credited == introducing(credited) and not self._descends(credited))
        if not strays:
            return found
        rows = self.blame(path, strays, revision, judged, first_parent=True)
        return {**found, **self.read(rows, None, None, True, self._bound(), path)}

    def _descends(self, commit: str) -> bool:
        """Whether `commit`, credited by a blame bounded by `^A_K` at the tip being attributed, descends from A_K."""
        return self.descends(self.bound.commit, commit, self._tip)

    def _ranged(self, path: str, numbers: list[int], revision: list[str], last: str,
                previous: dict[str, dict[int, str]], full_revision: list[str], judged: Uncommitted | None) -> dict[int, str]:
        try:
            found = self.read(self.blame(path, numbers, revision, judged), last, previous, False, self._bound(), path)
            return self._entered(path, found, full_revision, judged)
        except _Fallback:
            return self._full(path, numbers, full_revision, judged)

    def _touched(self, last: str, tip: str) -> set[str]:
        """Files touched by any commit of the range, against any parent, both sides of a rename."""
        out = self.git.check("log", "--diff-merges=separate", "--raw", "--no-renames", "-z", "--format=",
                             f"{last}..{tip}").stdout
        return {record.path for record in parse_raw(out)}

    def at_tree(self, tree: Tree, table: CitationTable, head_table: CitationTable | None, tips: tuple[str, ...],
                keep: Callable[[Citation], bool] = has_segments) -> dict[str, dict[int, str]]:
        """The attribution of the lines of `table`'s citations that `keep` selects (by default those with segments,
        the identity judge's) in a judged tree; `head_table` is `HEAD`'s whole table beneath a staged or working tree,
        and its text is blamed as a commit on `tips`, `HEAD`'s and those of a merge in progress (`committed`). `HEAD`'s attributions are brought current for the
        lines of `head_table` in the judged paths alone: a line on
        the boundary at `HEAD` that the record lacks, a judged file renamed from another path, takes rule 2's
        fallback. A file `HEAD` cannot hold, an untracked candidate or the path `check --propose` writes untracked,
        has every line introduced by the judged tree."""
        lines = table.lines_by_path(keep)
        if tree.kind == "commit":
            return self.at_commit(tree.commit, lines, "commit")
        if tree.commit is None:
            return {path: {number: TREE for number in numbers} for path, numbers in lines.items()}
        head = self.at_commit(tree.commit, {path: numbers for path, numbers in head_table.lines_by_path(keep).items()
                                            if path in lines}, "head")
        self._tip = tree.commit
        cached = "--cached" if tree.kind == "index" else None
        # note: plumbing, so the index is never refreshed (porcelain `git diff` rewrites a stat-dirty index).
        out = self.git.check("diff-index", "--name-status", "--no-renames", "-z", *([cached] if cached else []),
                             tree.commit).stdout.split(b"\0")
        changed = {raw.decode("utf-8", "surrogateescape") for raw in out[1::2]}
        self.taken_out = b"D" in out[::2]
        buffers = tree.overlay if tree.kind == "worktree" else {}
        changed |= set(buffers)
        result: dict[str, dict[int, str]] = {}
        blamed = {}
        for path, numbers in lines.items():
            old = head.get(path, {})
            if path not in changed and all(number in old for number in numbers):
                result[path] = {number: old[number] for number in numbers}
                continue
            if path in table.untracked or (path == tree.proposed and not tree.tracked(path)):
                result[path] = {number: TREE for number in numbers}
                continue
            blamed[path] = numbers
        if blamed:
            with committed(self.git, tree, list(blamed), tips) as judged:
                result.update(self._run({
                    path: (lambda path=path, numbers=numbers:
                           self._ranged(path, numbers, [f"^{tree.commit}", judged.commit], tree.commit, head,
                                        self._bounded([judged.commit]), judged))
                    for path, numbers in blamed.items()}))
        return result


ADOPTIONS = "adoptions"
"""The Derived index's record of a Registry's adoption commit (`adoption_commit`), keyed by the Desired state's commit
and the Registry."""


UNKNOWN = "unknown"
"""`adoption_commit` of a Registry whose run of declarations reaches this clone's shallow boundary."""


def adoption_commit(git: Git, index: DerivedIndex, desired: str, key: str, shallow: "Shallow") -> str | None:
    """A_K (ADR-6.2, RUL-162.2): the first-parent commit of the default branch at `desired` whose configuration declares
    Registry `key` while its first parent's does not, the newest such when `key` was withdrawn and declared again: the
    commit that starts the unbroken run of declarations ending at `desired`'s. Read by one path-limited first-parent
    log of the configuration file and one batch read of its versions, newest first, stopping at the first that does
    not declare `key`. A configuration that does not parse as TOML is not read as declaring nothing: it stays in the
    run, so a declaration under a configuration this build cannot read keeps its adoption there, older than the
    readable boundary. None when `desired` does not declare it; `UNKNOWN` when the run reaches this clone's shallow
    boundary, which hides where it starts. Never stored in a Ledger; kept in the Derived index by `desired`, `key` and
    the object view."""
    record = {"desired": desired, "registry": key, "view": shallow.digest}
    found = index.get(ADOPTIONS, record)
    if found is not None:
        return found["commit"]
    commits = git.first_parent_changes(desired, REGISTRIES_FILE)
    read = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in commits])
    adopted, ended = None, False
    for commit in commits:
        data = read[f"{commit}:{REGISTRIES_FILE}"]
        if data is None:
            ended = True
            break
        try:
            registries = toml.loads(data.decode("utf-8")).get("registries")
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            adopted = commit
            continue
        if not isinstance(registries, dict) or key not in registries:
            ended = True
            break
        adopted = commit
    if adopted is not None and not ended and adopted in shallow.commits:
        adopted = UNKNOWN
    index.put(ADOPTIONS, record, {"commit": adopted})
    return adopted


def _encode(result: dict[str, dict[int, str]]) -> dict[str, list[list]]:
    return {path: [[number, result[path][number]] for number in sorted(result[path])] for path in result}


def _decode(stored: dict[str, list[list]]) -> dict[str, dict[int, str]]:
    return {path: {number: value for number, value in rows} for path, rows in stored.items()}


# -- the entry's history on the first-parent chain --------------------------------------------------------

@dataclass(frozen=True)
class Change:
    """One first-parent step that changes the entry's path or blob: its state before (None at the step
    that starts the entry's chain) and after."""

    commit: str
    before: tuple[str, str] | None
    after: tuple[str, str]


@dataclass
class Timeline:
    """The entry's (path, blob) along the tip's first-parent chain, then the steps HEAD -> index -> working
    tree of a staged or working tree. Each state is read under the declaration it was found under, which the timeline
    keeps beside it: `owners`, each change's state after, the former declaration of a relocation the chain crossed
    (UGD-7.1) for the states below it; `tip_owner`, the tip state's; `extra_owners`, each extra step's state after.
    One document id can be the Entry's under two declarations, at two places of its timeline, or another Entry's: the
    declaration is the state's own, never looked up by its document id."""

    tip: str | None
    position: dict[str, int]
    changes: list[Change]
    tip_state: tuple[str, str] | None
    extra: list[tuple[tuple[str, str] | None, tuple[str, str]]] = field(default_factory=list)
    owners: list[Registry] = field(default_factory=list)
    tip_owner: Registry | None = None
    extra_owners: list[Registry] = field(default_factory=list)

    def state_at(self, commit: str) -> tuple[str, str] | None:
        return self.owned_at(commit)[0]

    def owned_at(self, commit: str) -> tuple[tuple[str, str] | None, Registry | None]:
        """The entry's state at `commit` of the chain, and the declaration it is read under. Before the oldest change
        the entry has no state: a storage's log always reaches the commit that adds the file or the row, and a crossing
        continues the chain below the former storage, so the oldest change's state before is always None."""
        where = self.position[commit]
        newest = next((index for index, change in enumerate(self.changes) if self.position[change.commit] >= where),
                      None)
        if newest is not None:
            return self.changes[newest].after, self.owners[newest]
        if self.changes:
            return None, None
        return self.tip_state, self.tip_owner

    def steps_after(self, commit: str) -> list[tuple[Change, Registry]]:
        """The chain's changes newer than `commit`, oldest first, each with the declaration its state after is read
        under."""
        where = self.position[commit]
        return [(change, owner) for change, owner in reversed(list(zip(self.changes, self.owners)))
                if self.position[change.commit] < where]

    def renamed_by(self, commit: str | None) -> bool:
        """Whether the entry's path changed at a step of the chain up to `commit`; with None, at any step, a staged or
        working tree's own among them."""
        steps = [(change.before, change.after) for change in self.changes
                 if commit is None or self.position[change.commit] >= self.position[commit]]
        return any(before is not None and before[0] != after[0]
                   for before, after in (steps if commit is not None else [*steps, *self.extra]))

    def extra_steps(self) -> list[tuple[str, tuple[str, str], Registry]]:
        """A staged or working tree's own steps (your change): each (label, state after, its declaration)."""
        return [(CHANGE, after, owner) for (_, after), owner in zip(self.extra, self.extra_owners)]


_LOG = ("log", "--first-parent", "--diff-merges=first-parent", "--root", "--raw", "--no-renames", "--no-abbrev", "-r",
        "-z", "--format=%x01%H")


def _parse_log(data: bytes) -> list[list]:
    """`_LOG`'s output: per commit, newest first, `[commit, [[path, status, old mode, new mode, old blob, new blob],
    ...]]` in git's order."""
    out: list[list] = []
    tokens = data.split(b"\0")
    index = 0
    while index < len(tokens):
        token = tokens[index].lstrip(b"\n")
        index += 1
        if token.startswith(b"\x01"):
            out.append([token[1:].decode("ascii").split()[0], []])
        elif token.startswith(b":"):
            old_mode, new_mode, old_blob, new_blob, status = token[1:].decode("ascii").split()[:5]
            path = tokens[index].decode("utf-8", "surrogateescape")
            index += 1
            out[-1][1].append([path, status, old_mode, new_mode, old_blob, new_blob])
    return out


@dataclass(frozen=True)
class PathLog:
    """The first-parent log of a pathspec at a tip (AC-196), newest first: each commit, its raw records by path, and
    per path the positions of the commits whose records hold it, ascending."""

    commits: tuple[str, ...]
    records: tuple[dict[str, tuple[str, str, str, str, str]], ...]
    touching: dict[str, tuple[int, ...]]

    @staticmethod
    def of(steps: list[list]) -> "PathLog":
        records = tuple({path: (status, old_mode, new_mode, old_blob, new_blob)
                         for path, status, old_mode, new_mode, old_blob, new_blob in rows} for _, rows in steps)
        touching: dict[str, list[int]] = {}
        for position, by_path in enumerate(records):
            for path in by_path:
                touching.setdefault(path, []).append(position)
        return PathLog(tuple(commit for commit, _ in steps), records,
                       {path: tuple(positions) for path, positions in touching.items()})

    def next_touch(self, path: str, start: int) -> int | None:
        """The first position at or after `start` whose commit's records hold `path`."""
        positions = self.touching.get(path, ())
        where = bisect.bisect_left(positions, start)
        return positions[where] if where < len(positions) else None


def _sides(records: dict[str, Any], path: str, is_candidate: Callable[[str], bool]
           ) -> tuple[dict[str, str], dict[str, str]]:
    """The blob of each file before a step and after it, where names may have changed hands there and `path` be one of
    them; nothing on both sides at any other step."""
    before = {name: old for name, (kind, mode, _, old, _) in records.items()
              if kind in ("M", "D") and mode in _REGULAR and is_candidate(name)}
    after = {name: new for name, (kind, _, mode, _, new) in records.items()
             if kind in ("M", "A") and mode in _REGULAR and is_candidate(name)}
    return ({}, {}) if path not in after or len(before) < 2 or before.keys().isdisjoint(after) else (before, after)


def _changed_hands(records: dict[str, Any], path: str, is_candidate: Callable[[str], bool], forms: BlobForms
                   ) -> str | None:
    """Where the document that stands at `path` after a step stood before it, where names changed hands there
    (ADR-6.2): it took the name of a document that moved too, or it is that one, and another took its own. None at any
    other step."""
    before, after = _sides(records, path, is_candidate)
    if not before:
        return None
    outlines = forms.outlines([*before.values(), *after.values()])

    def pairs(blob: str) -> dict[str, str | None]:
        """The move rule among the files whose text can be that of `blob`."""
        alike = {name: (name, old) for name, old in before.items() if outlines[old] == outlines[blob]}
        return follow_targets(alike, {name: new for name, new in after.items() if outlines[new] == outlines[blob]},
                              forms)

    def source(name: str) -> str | None:
        sources = [came for came, target in pairs(after[name]).items() if target == name]
        return sources[0] if len(sources) == 1 and sources[0] != name else None

    came = source(path)
    if came is None:
        return None
    gone = pairs(before[path])[path] if path in before else None
    left = gone is not None and source(gone) == path
    return came if left or came in after and source(came) is not None else None


def _always(came: str) -> bool:
    """The answer of a reader that asks of no line: at a change of names, an entry moved with its document."""
    return True


def back_step(records: dict[str, Any], path: str, locators: frozenset[str], is_candidate: Callable[[str], bool],
              forms: BlobForms, taken: Callable[[str], bool] = _always) -> tuple[str, str] | None | bool:
    """The move rule read backwards on one step's records: the entry's (path, blob) before the step, None when
    the step starts its chain, False when the step leaves it untouched. `locators` are the other rows' paths, `path`
    left out: the entry's own recorded locator, where `tessr sync` recorded a move, and a name it had before another took
    it, are followed back like any path (ADR-6.2). The
    entry's state after the step is `path`'s record, its new blob, never a blob of the walk's own. The step's one deleted regular file that
    the forward rule (`history.follow_targets`, both forms) follows to `path` is where the entry was; none, or
    several, start the chain here. Where names changed hands, it was where its own document was (`_changed_hands`): where
    `path` names no file before the step, or where `taken`, told where the document stood, says that the entry moved with
    it; else its number stayed at `path`."""
    record = records.get(path)
    if record is None:
        return False
    status, old_mode, new_mode, old_blob, new_blob = record
    held = _changed_hands(records, path, is_candidate, forms)
    if held is not None and (status == "A" or taken(held)):
        return held, records[held][3]
    if status == "M":
        return path, old_blob
    if status not in ("A", "T") or path in locators:
        return None
    deleted = {name: (name, before) for name, (kind, mode, _, before, _) in records.items()
               if kind in ("D", "T") and mode in _REGULAR and name != path}
    candidates = {name: after for name, (kind, _, mode, _, after) in records.items()
                  if kind in ("A", "T") and mode in _REGULAR and is_candidate(name) and name not in locators}
    if path not in candidates:
        return None
    sources = [name for name, target in follow_targets(deleted, candidates, forms).items() if target == path]
    return deleted[sources[0]] if len(sources) == 1 else None


@dataclass(frozen=True)
class RelinkedEntry:
    """An entry whose steps are read, `judged` the paths that the judged tree's `relink` lines take it to: what the lines
    of the history are asked of, where names changed hands (`History.taken`), and `documents` the record of its registry,
    asked before them (`stood`); None where no Ledger tells one."""

    number: int
    judged: frozenset[str] = frozenset()
    documents: RecordedDocuments | None = None

    @property
    def key(self) -> dict[str, Any]:
        """What the entry's steps are a function of beside the history, for a `timelines` key."""
        return {"entry": self.number, "judged": sorted(self.judged),
                "record": self.documents.coordinate if self.documents is not None else None}

    def owns(self, blob: str) -> bool:
        """Whether the text is the entry's document by the record."""
        return self.documents is not None and self.documents.owner(blob) == self.number

    def owned(self, commit: str, path: str, blob: str) -> bool:
        """Whether the text that `commit` holds at `path` is the entry's document, or the last version of it that reads
        (`RecordedDocuments.standing`)."""
        if self.documents is None:
            return False
        return any(map(self.owns, self.documents.standing(commit, {path: blob}).get(path, ())))

    def stood(self, commit: str, records: dict[str, Any], path: str, is_candidate: Callable[[str], bool],
              taken: Callable[[str], bool]) -> tuple[str, str] | None:
        """The entry's (path, blob) before the step `commit` where names changed hands, by the record (ADR-5.2, *Its sections follow
        it*): `path` itself where its own document stood there, or the one other file of the step that was its document,
        where the entry moved with it: its document stands at `path` after the step, or `taken` says so. None where the
        record does not say, and at any other step: a move to a free name that leaves its own free is the move rule's."""
        if self.documents is None or path not in records or records[path][0] not in ("M", "A"):
            return None
        before = {name: old for name, (kind, mode, _, old, _) in records.items()
                  if kind in ("M", "D") and mode in _REGULAR and is_candidate(name)}
        if not before.keys() - {path}:
            return None
        above = f"{commit}^"
        if path in before and self.owned(above, path, before[path]):  # first: at most steps no other document is read
            return path, before[path]
        own = [name for name, old in before.items() if name != path and self.owned(above, name, old)]
        if len(own) != 1 or path not in before and records[own[0]][0] == "D":
            return None
        return (own[0], before[own[0]]) if self.owns(records[path][4]) or taken(own[0]) else None


@dataclass(frozen=True)
class Locators:
    """The repository paths no exact move may land on, every live row locator of a ledger under one
    declaration, and the digest that names them in a `timelines` key: the SHA-256 of the sorted paths' canonical
    JSON, so the key changes exactly when the set does and its length never grows with the ledger. `entry`: the one whose
    steps are read among them, None for a reader that asks of no change of names."""

    paths: frozenset[str]
    digest: str
    entry: RelinkedEntry | None = None

    @classmethod
    def of(cls, paths: Iterable[str]) -> "Locators":
        found = frozenset(paths)
        return cls(found, hashlib.sha256(canonical_json(sorted(found))).hexdigest())


ROW_ID = "row:"


def row_id(file_blob: str, key: str) -> str:
    """The id of a heading row's bytes in a file registry (UGD-12): the file's blob and the row key."""
    return f"{ROW_ID}{file_blob}:{key}"


def split_row_id(document: str) -> tuple[str, str]:
    file_blob, _, key = document[len(ROW_ID):].partition(":")
    return file_blob, key


KEPT_COMMITS = 4096
"""How many commits' author names, and how many commits' listings under a path, the engine keeps (`History.author`,
`History.listing`): what a commit holds never changes, so each is asked of git once while it is kept."""
_authors: Remembered[str] = Remembered("authors", dict)
_listings: Remembered[dict[str, str]] = Remembered("identity listings", dict)
_kept_lock = threading.Lock()


def _keep(kept: dict, key: Any, value: Any) -> None:
    """`value` kept under `key`, the oldest kept item dropped past `KEPT_COMMITS`; nothing kept once the request's
    reader has failed (ADR-29.2.2)."""
    if failed():
        return
    with _kept_lock:
        while len(kept) >= KEPT_COMMITS:
            kept.pop(next(iter(kept)))
        kept[key] = value


class History:
    """First-parent lists, the first-parent log of a pathspec per tip and the entry timelines derived from it,
    entry points and authors."""

    def __init__(self, git: Git, index: DerivedIndex, shallow: Shallow):
        self.git = git
        self.index = index
        self.shallow = shallow
        self._first_parent: dict[str, tuple[str, ...]] = {}
        self._positions: dict[str, dict[str, int]] = {}
        self._logs: dict[tuple[tuple[str, ...], str], PathLog] = {}
        self._relink_lines: dict[str, list[tuple[int, list[tuple[str, str]]]]] = {}
        self._forks: dict[tuple[str, str], int | None] = {}
        self._changed: dict[str, list[int]] = {}
        self._entry_points: dict[str, dict[str, str]] = {}
        self._boundaries: dict[str, str | None] = {}
        self._declaring: dict[str, tuple[list[str], dict[str, bool | None]]] = {}
        self._descends: dict[tuple[str, str], bool] = {}
        self._descents: dict[tuple[str, str], baselines.Descent] = {}
        self._parents: dict[str, dict[str, list[str]]] = {}
        self._descent: dict[tuple[str, str], dict[str, bool]] = {}
        self._behind: dict[str, set[str]] = {}
        self.written: neighbours.Written | None = None
        """The one listing of the whole history, once a judgement needs it (`listing_of`)."""
        self._readable: dict[str, bool | None] = {}
        self._walk_lock = threading.Lock()
        self.forms = BlobForms(git)

    @cached_property
    def formats(self) -> FormatContext:
        return history_context(self.git)

    def first_parent(self, tip: str) -> tuple[str, ...]:
        """`tip`'s first-parent chain, newest first: read once per History, and recorded per tip (`first-parents`),
        keyed as every history-derived record is, by the object view too (`Shallow`), so a repeated judgement at one
        tip reads none of it (ADR-3.2, row D)."""
        if tip not in self._first_parent:
            key = {"tip": tip, "view": self.shallow.digest}
            chain = self.written.chain(tip) if self._listed(tip) else next(
                (chain[where:] for known, chain in list(self._first_parent.items())
                 if (where := self.positions(known).get(tip)) is not None), None) or self.index.get("first-parents", key, tuple)
            if chain is None:
                chain = tuple(self.git.check("rev-list", "--first-parent", tip).text.split())
                self.index.put("first-parents", key, list(chain), chain)
            self._first_parent[tip] = chain
        return self._first_parent[tip]

    def listing_of(self, tips: tuple[str, ...]) -> neighbours.Written:
        """The one listing of all that `tips` reach."""
        if self.written is None or self.written.tips != tips:
            self.written = neighbours.Written(self.git, tips)
        return self.written

    def _listed(self, tip: str) -> bool:
        """Whether the listing of the whole history, once `written`, holds `tip`: it then answers for each of the many older
        commits that `pending` reads a line at, which start no git process."""
        return self.written is not None and tip in self.written.parents

    def positions(self, tip: str) -> dict[str, int]:
        """Each commit of `tip`'s first-parent chain by its position, the tip at 0; one mapping per tip."""
        if tip not in self._positions:
            self._positions[tip] = {commit: where for where, commit in enumerate(self.first_parent(tip))}
        return self._positions[tip]

    def parent(self, tip: str, commit: str) -> str | None:
        """The first parent of `commit`, a commit of `tip`'s first-parent chain: the chain's next commit, None at its
        root (or at a shallow boundary, whose parents the clone does not hold)."""
        chain = self.first_parent(tip)
        where = self.positions(tip)[commit] + 1
        return chain[where] if where < len(chain) else None

    def configured(self, tip: str) -> list[int]:
        """The positions on `tip`'s first-parent chain of the commits whose first-parent step changes a configuration
        file, ascending (newest first)."""
        if tip not in self._changed:
            positions = self.positions(tip)
            self._changed[tip] = sorted(positions[changed] for changed in self.log(tip, (REGISTRIES_FILE,)).commits)
        return self._changed[tip]

    def declared_at(self, tip: str, commit: str) -> dict[str, Registry] | None:
        """`registries_at(commit)` for a commit of `tip`'s first-parent chain, read at the newest commit at or below
        it whose first-parent step changes a configuration file, which holds the same configuration bytes: one read
        per configuration change on the chain, not one per commit asked about. A commit whose tree holds no registries
        file is read in the configuration of the oldest commit after it on the chain that holds one (ADR-6.2), None
        when none does: the judged tree's."""
        changed, declared = self._declarations(tip)
        at = bisect.bisect_left(self.configured(tip), self.positions(tip)[commit])
        found = next((holder for holder in reversed(changed[:at + 1]) if declared[holder] is not None), None)
        return registries_at(self.git, found, self.formats) if found is not None else None

    def _declarations(self, tip: str) -> tuple[list[str], dict[str, bool | None]]:
        """The commits of `tip`'s chain at which its configuration is read, newest first: each whose first-parent step
        changes a configuration file, then the chain's root; and what each declares (`readable_at`)."""
        if tip not in self._declaring:
            chain = self.first_parent(tip)
            changed = [chain[position] for position in self.configured(tip)]
            if chain[-1] not in changed:
                changed.append(chain[-1])
            unread = [commit for commit in changed if commit not in self._readable]
            self._readable.update(readable_at(self.git, unread, self.formats) if unread else {})
            self._declaring[tip] = changed, {commit: self._readable[commit] for commit in changed}
        return self._declaring[tip]

    def readable_boundary(self, tip: str) -> str | None:
        """The readable boundary of `tip`'s history (ADR-6.2): the oldest commit of its first-parent chain from which
        every commit to `tip` declares a configuration this build reads (`readable_at`), read at the commits whose
        step changes a configuration file, as `declared_at` reads them. A commit with no registries file is read in the
        configuration of the oldest commit after it on the chain that has one, the judged tree's when none does, and
        is readable when that one is. None when the whole chain is readable, `TREE` when `tip` itself is not, so that
        no commit is and the judged tree is the boundary."""
        if tip not in self._boundaries:
            changed, declared = self._declarations(tip)
            unread, newer = None, True
            for at, commit in enumerate(changed):
                newer = newer if declared[commit] is None else declared[commit]
                if not newer:
                    unread = at
                    break
            self._boundaries[tip] = None if unread is None else TREE if unread == 0 else changed[unread - 1]
        return self._boundaries[tip]

    def readable(self, tip: str, commit: str) -> bool:
        """Whether this build reads the configuration `commit` declares (ADR-6.2): a commit of `tip`'s first-parent
        chain read at the commit its configuration is read at, one with no registries file in the oldest later
        configuration that has one (the judged tree's, readable, when none does); a commit off the chain by its own
        file, else as the chain commit it enters at."""
        if commit in self.positions(tip):
            changed, declared = self._declarations(tip)
            at = bisect.bisect_left(self.configured(tip), self.positions(tip)[commit])
            return next((declared[holder] for holder in reversed(changed[:at + 1]) if declared[holder] is not None),
                        True)
        own = readable_at(self.git, [commit], self.formats)[commit]
        if own is not None:
            return own
        point = self.entry_point(tip, commit)
        return self.readable(tip, point) if point is not None else True

    def before(self, tip: str, boundary: str, commit: str) -> bool:
        """Whether `commit`, an ancestor of `tip` or of a merged head, is no descendant of `boundary`, a commit of
        `tip`'s first-parent chain: by where it enters the chain, an ancestry walk only for a commit entering it after
        the boundary."""
        point = self.entry_point(tip, commit)
        if point is None:
            return not self.descends(boundary, commit, tip)
        positions = self.positions(tip)
        if positions[point] > positions[boundary]:
            return True
        if point == boundary:
            return commit != boundary
        return not self.descends(boundary, commit, tip)

    def descends(self, ancestor: str, commit: str, tip: str) -> bool:
        """Whether `ancestor`, a commit of `tip`'s first-parent chain, is an ancestor of `commit`: as the one listing of
        `ancestor..tip` answers it (`listed`, ADR-6.2), else asked of `git merge-base --is-ancestor` once per pair and
        History: two commits' ancestry never changes, and a History lives one judge of one request, so every
        citation whose line one commit introduced reuses one answer."""
        listed = self.listed(ancestor, commit, tip)
        if listed is not None:
            return listed
        if (ancestor, commit) not in self._descends:
            self._descends[(ancestor, commit)] = self.git.is_ancestor(ancestor, commit)
        return self._descends[(ancestor, commit)]

    def listed(self, ancestor: str, commit: str, tip: str) -> bool | None:
        """Whether `ancestor` is an ancestor of `commit` as the listing of `ancestor..tip` answers it
        (`baseline.Descent`): read once per pair and History, or kept from the identity baseline's location (`keep`),
        never one process per commit; None for a commit outside the listing, which only the attribution of a merge
        in progress gives."""
        if (ancestor, tip) not in self._descents:
            self._descents[(ancestor, tip)] = baselines.Descent.read(self.git, ancestor, tip)
        return self._descents[(ancestor, tip)].descends(commit)

    def keep(self, descent: baselines.Descent) -> None:
        """`descent`, a listing read already, answering `listed` for its start and tip with no read of its own."""
        self._descents.setdefault((descent.start, descent.tip), descent)

    def _log_key(self, paths: tuple[str, ...], **extra: Any) -> dict[str, Any]:
        return {"paths": list(paths), "view": self.shallow.digest, **extra}

    def log(self, tip: str, paths: tuple[str, ...]) -> PathLog:
        """The first-parent log of `paths` at `tip`: read once per request, recorded per pathspec and tip
        (`path-logs`), and `path-log-last` naming the last tip read, from which the next tip continues."""
        if (paths, tip) not in self._logs and self._listed(tip):
            self._logs[(paths, tip)] = PathLog.of(self.written.log(self.first_parent(tip), paths))
        if (paths, tip) not in self._logs:
            key = self._log_key(paths, tip=tip)
            steps = self.index.get("path-logs", key)
            if steps is None:
                steps = self._read_log(tip, paths)
                self.index.put("path-logs", key, steps)
                self.index.put("path-log-last", self._log_key(paths), {"tip": tip})
            self._logs[(paths, tip)] = PathLog.of(steps)
        return self._logs[(paths, tip)]

    def _read_log(self, tip: str, paths: tuple[str, ...]) -> list[list]:
        """The range after the last tip read joined to its record when that tip is on `tip`'s first-parent chain;
        else the whole log."""
        last = self.index.get("path-log-last", self._log_key(paths))
        if last is not None and last["tip"] != tip:
            known = self.index.get("path-logs", self._log_key(paths, tip=last["tip"]))
            if known is not None and first_parent_reaches(self.git, last["tip"], tip):
                return _parse_log(self.git.check(*_LOG, f"{last['tip']}..{tip}", "--", *paths).stdout) + known
        return _parse_log(self.git.check(*_LOG, tip, "--", *paths).stdout)

    def relink_lines(self, tip: str) -> list[tuple[int, list[tuple[str, str]]]]:
        """The `relink` lines, (id, path), of each version of the moves file on `tip`'s first-parent chain, newest first,
        by the position of the commit that wrote it: one log, and one read of the versions together."""
        if tip not in self._relink_lines:
            commits = self.log(tip, (moving.MOVES_FILE,)).commits
            versions = self.git.read_paths([f"{commit}:{moving.MOVES_FILE}" for commit in commits]) if commits else {}
            at = self.positions(tip)
            self._relink_lines[tip] = [
                (at[commit], [(entry_id, path) for _, entry_id, path
                              in moving.parse(versions[f"{commit}:{moving.MOVES_FILE}"]).relink_lines]) for commit in commits]
        return self._relink_lines[tip]

    def taken(self, tip: str, registry: Registry, entry: RelinkedEntry, commit: str, newer: str | None, path: str
              ) -> Callable[[str], bool]:
        """Whether, at the step `commit`, the entry took the name `path` with its document, which stood at the path asked
        (ADR-5.2, *Its sections follow it*): a line that was not there before the step takes it to `path`, up to the
        entry's next move `newer`, or a line that was there before the step had it at the path that the document left."""
        def places(lines: Iterable[tuple[str, str]]) -> set[str]:
            return {to for entry_id, to in lines if registry.id_number(entry_id) == entry.number}

        def moved(came: str) -> bool:
            at, versions = self.positions(tip), self.relink_lines(tip)
            step, end = at[commit], at[newer] if newer is not None else -1
            before = next((places(lines) for where, lines in versions if where > step), set())
            after = {to for where, lines in versions if end < where <= step for to in places(lines)}
            return came in before or path in (after if newer is not None else after | entry.judged) - before
        return moved

    def fork(self, tip: str, commit: str) -> int | None:
        """The position on `tip`'s first-parent chain of the newest commit of it that `commit` holds, None for none."""
        if (tip, commit) not in self._forks:
            at = self.positions(tip)
            seen, asked, found = {commit}, [commit], []
            while asked:
                found += [at[each] for each in asked if each in at]
                read = self.git.objects([each for each in asked if each not in at])
                above = {parent for each in read if each is not None for parent in self.git.parents(each)}
                asked = sorted(above - seen)
                seen |= above
            self._forks[tip, commit] = min(found, default=None)
        return self._forks[tip, commit]

    def changes(self, tip: str, registry: Registry, path: str, blob: str, locators: Locators) -> list[Change]:
        entry = locators.entry
        key = {"tip": tip, "storage": registry.path, "path": path, "locators": locators.digest,
               "view": self.shallow.digest,
               **(entry.key if entry is not None else {})}
        cached = self.index.get("timelines", key)
        if cached is not None:
            return [Change(commit, tuple(before) if before else None, tuple(after)) for commit, before, after in cached]
        log = self.log(tip, (registry.path,))
        changes: list[Change] = []
        current = (path, blob)
        position = log.next_touch(path, 0)
        newer, whole = None, leftout.whole()
        sides = [side for each in log.touching.get(path, ()) for side in _sides(log.records[each], path, registry.follows)]
        self.forms.outlines([blob for side in sides for blob in side.values()])  # in one read, what each step then asks
        if entry is not None and entry.documents is not None:
            entry.documents.read_titles([side[path] for side in sides if path in side])
        while position is not None:
            commit = log.commits[position]
            taken = self.taken(tip, registry, entry, commit, newer, current[0]) if entry is not None else _always
            with leftout.older(commit):
                before = entry.stood(commit, log.records[position], current[0], registry.follows, taken) if entry is not None else None
                before = before or back_step(log.records[position], current[0], locators.paths - {current[0]},
                                             registry.follows, self.forms, taken)
            changes.append(Change(commit, before, current))
            if before is None:
                break
            if before[0] != current[0]:
                newer = commit
            current = before
            position = log.next_touch(current[0], position + 1)
        if whole():
            self.index.put("timelines", key, [[change.commit, list(change.before) if change.before else None,
                                               list(change.after)] for change in changes])
        return changes

    def row_changes(self, tip: str, registry: Registry, document: str,
                    content: Callable[[str, Registry], bytes | None],
                    row_key: Callable[[str, Registry, str, int | None], str | None]) -> list[Change]:
        """A heading row's timeline (UGD-9: no move inside a file): every first-parent step that changes the row's
        bytes, newest first, back to the step that adds the row. The row of each older version is the one `row_key`
        finds there: the same key, else the one row stating the Entry's number, so an id rewritten in another prefix
        is the same row."""
        file_blob, key = split_row_id(document)
        cache = {"tip": tip, "row": document, "path": registry.path,
                 "rows": [registry.rows.key_text(), registry.prefix, list(registry.former), list(registry.peers),
                          registry.slugs],
                 "view": self.shallow.digest}
        cached = self.index.get("timelines", cache)
        if cached is not None:
            return [Change(commit, tuple(before) if before else None, tuple(after)) for commit, before, after in cached]
        log = self.log(tip, (registry.path,))
        changes: list[Change] = []
        current = row_id(file_blob, key)
        number = registry.id_number(key)
        for position in log.touching.get(registry.path, ()):
            status, old_mode, _, old_blob, _ = log.records[position][registry.path]
            older = row_key(old_blob, registry, key, number) if status in ("M", "T") and old_mode in _REGULAR else None
            previous = row_id(old_blob, older) if older is not None else None
            before_bytes = content(previous, registry) if previous is not None else None
            if before_bytes is not None and before_bytes == content(current, registry):
                current = previous
                continue
            before = (registry.path, previous) if before_bytes is not None else None
            changes.append(Change(log.commits[position], before, (registry.path, current)))
            if before is None:
                break
            current = previous
        self.index.put("timelines", cache, [[change.commit, list(change.before) if change.before else None,
                                             list(change.after)] for change in changes])
        return changes

    def entry_point(self, tip: str, commit: str) -> str | None:
        """The oldest first-parent commit of `tip` that has `commit` as an ancestor; None when `commit` is no ancestor
        of `tip`."""
        return self._entry_points_of(tip).get(commit)

    def _entry_points_of(self, tip: str) -> dict[str, str]:
        """Every commit `tip` reaches, by its entry point: one `git rev-list --parents` walk per tip and request, then
        the first-parent chain from its oldest commit, each chain commit claiming the commits it reaches that no older
        chain commit reached, never one ancestry subprocess per commit asked about."""
        if tip not in self._entry_points:
            parents = self._parents_of(tip)
            points: dict[str, str] = {}
            for chain_commit in reversed(self.first_parent(tip)):
                pending = [chain_commit]
                while pending:
                    commit = pending.pop()
                    if commit not in points:
                        points[commit] = chain_commit
                        pending.extend(parents[commit])
            self._entry_points[tip] = points
        return self._entry_points[tip]

    def _parents_of(self, tip: str) -> dict[str, list[str]]:
        """Every commit `tip` reaches, by its parents: one `git rev-list --parents` walk per tip and request, which the
        entry points and the descent from an adoption commit share."""
        with self._walk_lock:
            if tip not in self._parents:
                wider = next((parents for parents in self._parents.values() if tip in parents), None)
                if wider is not None:
                    self._parents[tip] = wider
                    return wider
                parents: dict[str, list[str]] = {}
                for line in self.git.check("rev-list", "--parents", tip).text.splitlines():
                    commit, *rest = line.split()
                    parents[commit] = rest
                self._parents[tip] = parents
            return self._parents[tip]

    def descends_from(self, ancestor: str, commit: str, tip: str) -> bool:
        """Whether `commit` is `ancestor` or one of its descendants: by their positions when both are on `tip`'s
        first-parent chain, else from the walk `_parents_of` reads, each commit's answer kept for the request; a
        commit `tip` does not reach, one a merge in progress brings, is asked of `git merge-base` once per request."""
        positions = self.positions(tip)
        if commit in positions and ancestor in positions:
            return positions[commit] <= positions[ancestor]
        parents = self._parents_of(tip)
        if commit not in parents:
            if (ancestor, commit) not in self._descends:
                self._descends[(ancestor, commit)] = self.git.is_ancestor(ancestor, commit)
            return self._descends[(ancestor, commit)]
        with self._walk_lock:
            known = self._descent.setdefault((ancestor, tip), {ancestor: True})
            pending = [commit]
            while pending:
                current = pending[-1]
                if current in known:
                    pending.pop()
                    continue
                above = [parent for parent in parents.get(current, []) if parent not in known]
                if above:
                    pending.extend(above)
                    continue
                known[current] = any(known[parent] for parent in parents.get(current, []))
                pending.pop()
            return known[commit]

    def behind(self, commit: str, floor: str, tip: str) -> bool:
        """Whether `commit` is `floor` or one of its ancestors, by the positions of both on `tip`'s first-parent chain, else
        by one walk back from `floor`."""
        positions = self.positions(tip)
        if commit in positions and floor in positions:
            return positions[commit] >= positions[floor]
        if floor not in self._behind:
            parents = self._parents_of(tip)
            found, pending = {floor}, [floor]
            while pending:
                for parent in parents.get(pending.pop(), ()):
                    if parent not in found:
                        found.add(parent)
                        pending.append(parent)
            self._behind[floor] = found
        return commit in self._behind[floor]

    def moves_at(self, tip: str, commit: str) -> str | None:
        """The blob of the moves file in `commit`, one of `tip`'s first-parent chain; None where it holds none."""
        log, positions = self.log(tip, (moving.MOVES_FILE,)), self.positions(tip)
        at = bisect.bisect_left([positions[changed] for changed in log.commits], positions[commit])
        if at == len(log.commits):
            return None
        *_, blob = log.records[at][moving.MOVES_FILE]
        return blob if blob.strip("0") else None

    def parents(self, tip: str, commit: str) -> tuple[str, ...]:
        """The parents of `commit`, one that `tip` reaches."""
        return tuple(self._parents_of(tip)[commit])

    def author(self, commit: str) -> str:
        """The author name of `commit`, a finding's step names (UGD-8.3): asked of git once per commit and engine, since
        a commit never changes (`_authors`, the last `KEPT_COMMITS`)."""
        with _kept_lock:
            found = _authors.get(commit)
        if found is None:
            found = self.git.check("show", "-s", "--format=%an", commit).text.strip()
            _keep(_authors, commit, found)
        return found

    def listing(self, commit: str, path: str) -> dict[str, str]:
        """Every path `git ls-tree -r` lists under `path` in `commit`, by its object id: asked of git once per commit,
        path and engine, since a commit's tree never changes (`_listings`, the last `KEPT_COMMITS`)."""
        key = (str(self.git.worktree), commit, path)
        with _kept_lock:
            found = _listings.get(key)
        if found is None:
            found = {}
            for item in self.git.check("ls-tree", "-r", "-z", commit, "--", path).stdout.split(b"\0"):
                if item:
                    meta, _, name = item.partition(b"\t")
                    found[name.decode("utf-8", "surrogateescape")] = meta.split()[2].decode("ascii")
            _keep(_listings, key, found)
        return dict(found)


# -- nodes and lineage (UGD-8.3) ----------------------------------------------------------------------------

@dataclass(frozen=True)
class NodeFacts:
    """A node's address, `""` for a heading that its form gives none, slot, title and body hash as written (the `<body>` of an answer), for a title holding a link destination
    its masked title (ADR-6.2), the title the same node has in the document's masked form (`markdown.masked_form`), and where its
    first line starts in the document, which says that two Document forms read one node."""

    address: str
    slot: str
    title: str
    body: str
    masked: str | None
    start: int

    @property
    def identity(self) -> str:
        """The title a step compares (UGD-8.3): the masked title when the title holds a destination, else the title as
        written."""
        return self.title if self.masked is None else self.masked


@dataclass(frozen=True)
class _Step:
    """A version of an Entry's page: what a message names it by, a commit or `CHANGE`; its document id, None where nothing tells the
    page where a line was written, one of `_NO_TEXT` where no document is read; and the declaration that document is read under."""

    label: str
    document: str | None
    reader: Registry

    @property
    def form(self) -> str:
        """The Document form that the version is read in."""
        return form_key(self.reader.form, self.reader.slugs)

    @property
    def page(self) -> tuple[str | None, str]:
        """What the version reads, whatever commit holds it: the text and the forms."""
        return self.document, _form_tag(self.reader)


_NO_PAGE, _NOT_TOLD = ("", "no document"), ("", "not told")
"""The entry's (path, document id) in a commit that is proven to hold no document of it, and in one where nothing tells."""
_NO_TEXT = (_NO_PAGE[1], _NOT_TOLD[1])


@dataclass(frozen=True)
class _Route:
    """The versions of an Entry's page that a Citation written in `introduced` is read through: `apart`, those that the Entry's
    chain does not hold, then the chain's, `chain`, with what they are read from (`CitationJudge._steps_from`): `origin`, None
    where the judged tree alone is read, and `after`. `boundary`: for a line older than what this build reads, the commit from
    which it does, `TREE` for the judged tree; `starts`, that the Entry's chain starts there. `verified`: whether the identity
    baseline vouches for the line."""

    introduced: str
    apart: tuple[_Step, ...]
    chain: tuple[_Step, ...]
    origin: tuple[str, str, Registry, Registry] | None = None
    after: tuple[tuple[str, tuple[str, str], Registry], ...] = ()
    boundary: str | None = None
    starts: bool = False
    verified: bool = False

    @cached_property
    def pages(self) -> tuple[_Step, ...]:
        """The versions, less each one whose page is that of the one before it."""
        read = [(step.page, step) for step in (*self.apart, *self.chain)]
        return tuple(step for place, (page, step) in enumerate(read) if not place or read[place - 1][0] != page)

    @cached_property
    def digest(self) -> str:
        """What `pages` read, for the key of a record: the texts and the forms, whatever commits hold them."""
        return hashlib.sha256(canonical_json([step.page for step in self.pages])).hexdigest()


def _follows(entry: _Entry, steps: Sequence[_Step], at: int, answered: bool) -> tuple[str, ...]:
    """The paths of the judged tree whose change a rewrite of `entry`'s Citation follows (`Rewrite.follows`): where the step to
    `steps[at]`, the tree's own change, moved the section, the entry's document at its path in the judged tree and before that
    change, so that staging both stages the move, and the configuration file when that change declares another form; and the
    moves file when a line of it answered."""
    follows: list[str] = []
    if steps[at].label == CHANGE and entry.timeline.extra:
        before, after = entry.timeline.extra[-1]
        follows += sorted({after[0]} | ({before[0]} if before is not None else set()))
        if steps[at - 1].form != steps[at].form:
            follows.append(REGISTRIES_FILE)
    if answered:
        follows.append(moving.MOVES_FILE)
    return tuple(follows)


class Granted:
    """A title read through the Ledgers' `map` (ADR-6.2): each Provisional id it writes that a map grants read as
    its final id, a former prefix read as the declared one (`declared`), so the rewrite a grant makes of a Citation
    in a title changes no title, as a grant orphans no line of the moves file. `finals()`, the declared registries'
    grants in their declared prefixes (`drafts.granted_all`), is read once, and only once a Provisional id is read;
    `seen` keeps each Provisional id read and the final id it was read as (None: no map grants it), what a lineage
    read so is valid for."""

    def __init__(self, finals: Callable[[], dict[str, str]], declared: Callable[[str], str]) -> None:
        self._finals = finals
        self._declared = declared
        self._read: dict[str, str] | None = None
        self.seen: dict[str, str | None] = {}

    def __call__(self, title: str) -> str:
        return grammar.PROVISIONAL_TOKEN.sub(self._final, title)

    def _final(self, match: re.Match[str]) -> str:
        if self._read is None:
            self._read = self._finals()
        token = match.group()
        final = self._read.get(self._declared(token))
        self.seen[token] = final
        return token if final is None else final

    def holds(self, seen: dict[str, str | None]) -> bool:
        """Whether every Provisional id of `seen` reads as `seen` says it read, a lineage cached with it valid."""
        if not seen:
            return True
        if self._read is None:
            self._read = self._finals()
        return all(self._read.get(self._declared(token)) == final for token, final in seen.items())


LABEL = re.compile(r"\d+(\.\d+)*[.)]\s+")
"""The label that a form leaves in a title: a number that a dot or a parenthesis ends (ADR-6.2, *What a title is*)."""


def _unlabelled(title: str) -> str:
    return title[found.end():] if (found := LABEL.match(title)) is not None else title


def _masked(title: str) -> str:
    """A title that a line of the moves file writes, its link destinations masked as a section's are."""
    form = masked_form(title.encode("utf-8")) if "](" in title else None
    return title if form is None else next(iter(split_lines(form))).text


def body_identity(git: Git, body: bytes) -> str:
    """A node's body hash (ADR-6.2's body identity): the blob id of the body's canonical form, what tells two sections of
    one title apart and a `section` or `confirm` line's `<body>` records."""
    return git.object_oid("blob", canonical_body(body))


def held_once(nodes: Iterable[Any]) -> list:
    """The nodes whose Address no other one has (ADR-8.2, RUL-167.3): a Citation names one of these."""
    nodes = [node for node in nodes if node.address]
    held = Counter(node.address for node in nodes)
    return [node for node in nodes if held[node.address] == 1]


def node_facts(git: Git, data: bytes, entry_id: str, registry: Registry) -> list[NodeFacts] | None:
    """Every node of a document under the registry's form as the desired state declares it. A document whose form is
    refused keeps the nodes its form still reads (ADR-8.2, RUL-167.3): a title is counted over all of them, two that share an
    Address and a heading with none included."""
    table = None if registry.is_file else heading_table(data, entry_id, registry.form)
    if table is None:
        table = node_table(data, entry_id, registry.form, registry.slugs, row=registry.is_file)
    nodes = table.titled()
    masked = _masked_titles(data, entry_id, registry, nodes)
    return [NodeFacts(node.address, node.slot, node.title, body_identity(git, data[min(node.body_start, node.end):node.end]),
                      masked[place], node.start)
            for place, node in enumerate(nodes)]


def _masked_titles(data: bytes, entry_id: str, registry: Registry, nodes: list) -> list[str | None]:
    """For each of `nodes` whose title holds `](`, its title as the same node reads in the document's masked form, its
    destinations read from the parse `move`, C5 and the walk share (UGD-8.3): masking a destination changes neither block
    structure nor plain text, so the masked document holds the same nodes at the same addresses. None for any other node, and
    for a document with no masked form (not UTF-8, or holding a NUL), whose titles then compare as written."""
    none: list[str | None] = [None] * len(nodes)
    if not any("](" in node.title for node in nodes):
        return none
    form = masked_form(data)
    if form is None:
        return none
    other = node_table(form, entry_id, registry.form, registry.slugs, row=registry.is_file).titled()
    if [node.address for node in other] != [node.address for node in nodes]:
        raise fail("E-ENGINE-INTERNAL", entry_id, "masking a document's link destinations changed its nodes",
                   "the same addresses in the masked form", ", ".join(node.address for node in other),
                   "report this document to the Tessera maintainers")
    return [masked.title if "](" in node.title else None for node, masked in zip(nodes, other)]


# -- verdicts ---------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Verdict:
    citation: Citation
    kind: str
    meaning: str | None = None
    effective: str | None = None
    target: str | None = None
    diagnostic: Diagnostic | None = None
    broken_at: str | None = None
    broken_from: str | None = None
    broken_to: str | None = None
    broken_body: str | None = None
    """The body hash of the node before the breaking step: the `<body>` of a `section` or `confirm` line covering it."""
    uncommitted: bool = False
    """For `OUTSIDE`: the Citation's line is the judged tree's own, not committed yet, so no introducing commit was
    read (ADR-6.2): `E-CITE-SECTION` says so in place of `and did not where the line was written`."""
    answered: tuple[tuple[str, str], ...] = ()
    """The Address and the title of each section that a line of the moves file answered for on the way."""
    namesakes: tuple[str, ...] = ()
    """The Addresses of the other sections of the judged tree that have the title of the one now at `broken_at`, `""` for a heading
    that has none: an answer counts for none."""
    copies: Callable[[SectionMove | Confirmation], int] | None = field(default=None, compare=False)
    """For a refusal that a line answers: how many times that line is added to the moves file."""
    question: tuple[str, ...] = ()
    """For a step that does not tell: that step, its document, and the version that it is asked from, where the page's chain does
    not hold it. For a history that does not tell: the commit that wrote the line. One answer serves one question (ADR-6.2)."""
    absent: meaning.Absent | None = None
    """For `OUTSIDE`, and for it alone: the proof that the section was not there (ADR-6.2)."""

    def __post_init__(self) -> None:
        if (self.kind == OUTSIDE) != isinstance(self.absent, meaning.Absent):
            raise TypeError("a verdict is OUTSIDE by the proof of an absent section, and by nothing else")


def _unsure(verdict: Verdict, entry: _Entry) -> Verdict:
    """`verdict` where a version that could have changed it was not read (`leftout`): the finding stands, and the rewrite
    that `tessr fix` would make is the reader's choice."""
    if verdict.kind != STALE:
        return verdict
    address, now = verdict.citation.address, entry.nodes.get(verdict.citation.address)
    choice = pending.either(address, None if now is None else now.title, verdict.meaning or "", verdict.target)
    return replace(verdict, kind=ASKED, diagnostic=replace(
        verdict.diagnostic, rewrites=(), next=f"a version that could change this was not read, so no command rewrites it: {choice}"))


@dataclass
class Report:
    verdicts: list[Verdict]
    errors: list[Diagnostic]
    readings: pending.Readings = field(default_factory=dict)
    """The Citations that the rule of a pending change read, blame's credit standing for every other."""


@dataclass
class _Entry:
    registry: Registry
    entry_id: str
    timeline: Timeline
    tree_nodes: list[NodeFacts] | None
    tree_blob: str
    index_state: tuple[str, str] | None = None
    """The entry's (path, document id) in the index, for a staged or working tree: where a commit of a merged branch
    meets the judged tree, the commit the index becomes."""
    index_owner: Registry | None = None
    """The declaration `index_state` is read under: the index's own."""
    relinked: RelinkedEntry = field(kw_only=True)
    routes: dict[tuple[Any, ...], _Route] = field(default_factory=dict)
    """The versions already read from each commit and document id to the judged tree, by the first of them: a commit of an
    old tip enters by each rewritten commit that brought a line of its (`CitationJudge._chained`)."""

    @cached_property
    def nodes(self) -> dict[str, NodeFacts]:
        """`tree_nodes` by Address, those that no other shares."""
        return {fact.address: fact for fact in held_once(self.tree_nodes or [])}


@dataclass(frozen=True)
class _Origin:
    """Where a citing line's commit meets an entry's timeline (UGD-8.3): the entry's (path, document id)
    there, the declaration it is read under (`owner`), and the steps (label, (path, document id) after, its
    declaration) from there to the judged tree. With `diff`, the commit is off the timeline's commits and `state` is
    the entry's where the commit enters the judged tree's history; the entry's state in the commit itself is read at
    the same path (`at`), else proved by that raw diff (`_introduced_state`), under `owner`, whose storage holds it."""
    state: tuple[str, str] | None
    steps: list[tuple[str, tuple[str, str], Registry]]
    diff: tuple[str, ...] | None = None
    at: str | None = None
    owner: Registry | None = None
    introduced: str = field(kw_only=True)
    """The introducing commit."""
    entering: str = ""
    """What a message calls the first step, where an old tip holds the introducing commit: the rewrite that made it."""
    made: bool = False
    """Whether that rewrite is made: a squash not committed is not."""

    def enters_by(self, label: str) -> bool:
        """Whether `label` is the step by which an old tip's line enters the timeline."""
        return bool(self.entering and self.steps) and label == self.steps[0][0]


def _is_commit(attribution: str) -> bool:
    """Whether an attribution names the commit that introduced a line, not the judged tree (`TREE`) nor a shallow
    boundary (`SHALLOW_MARK`): a line credited to an identity baseline (`BASELINE_MARK`) or to an adoption commit
    (`ADOPTED_MARK`) is introduced there."""
    return attribution != TREE and not attribution.startswith(SHALLOW_MARK)


def introducing(attribution: str) -> str:
    """The commit an attribution names (`_is_commit`), a floor's mark removed."""
    for mark in (BASELINE_MARK, ADOPTED_MARK):
        if attribution.startswith(mark):
            return attribution[len(mark):]
    return attribution


BARE = "the heading with no address"


def another_title(addresses: Sequence[str]) -> str:
    """What gives the section asked about a title of its own: the sections at `addresses`, `""` for none, have it too."""
    addressed = [address for address in addresses if address]
    listed = [listed_in_next(addressed, "section")] if addressed else []
    return f"give {' and '.join([*listed, *([BARE] if len(addressed) < len(addresses) else [])])} another title"


def _record(found: meaning.Stands | meaning.Asks | meaning.Absent) -> list[Any]:
    """What the titles alone tell, as the `lineage` record holds it."""
    match found:
        case meaning.Stands():
            return ["stands", found.place, found.moved]
        case meaning.Asks():
            return ["asks", found.version, found.place, found.address]
    return ["absent", found.proof]


def _recorded(record: Sequence[Any]) -> meaning.Stands | meaning.Asks | meaning.Absent:
    match record[0]:
        case "stands":
            return meaning.Stands(*record[1:])
        case "asks":
            return meaning.Asks(*record[1:])
    return meaning.Absent(record[1])


def _is_position(node: NodeFacts) -> bool:
    """Whether a node holds its Address by its place in a list: an item with no Anchor and no label."""
    return node.slot.startswith("i:") and node.slot.rsplit("/", 1)[-1] == node.address.rsplit(".", 1)[-1]


def _in_bytes(paths: set[str]) -> list[str]:
    return sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape"))


def _quote(title: str | None) -> str:
    return literal(str(title))


class CitationJudge:
    """The identity judgement of one judged tree."""

    def __init__(self, git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
                 judge_tree: Callable[[Registry, Tree], Judgement],
                 located: dict[tuple[str, str | None], baselines.Baseline | None] | None = None,
                 rewriting: Rewriting | None = None):
        """`located`: the identity baselines already located (`baseline.locate`), by the kind and commit of the tree
        each was located for, so that a request locates each once. `rewriting`: the old tips of a work git rewrote,
        each line of theirs then read where they wrote it (ADR-6.2, `rewritten`)."""
        self.rewriting = rewriting
        self.git = git
        self.index = index
        self.state = state
        self.heads = heads
        self.judge_tree = judge_tree
        self.shallow = Shallow.read(git)
        self.history = History(git, index, self.shallow)
        self.prefixes = {registry.prefix: registry for registry in state.registries.values()}
        self._bytes: dict[str, bytes] = {}
        self._by_address: dict[int, tuple[list[NodeFacts], dict[str, NodeFacts]]] = {}
        """The nodes of each list `read_facts` keeps, by Address."""
        self._pages: dict[tuple[str, str, str, str | None], tuple[meaning.Page, dict[str, str | None]]] = {}
        """The page of each document `read_facts` keeps, and what each Provisional id that a title writes was read as."""
        self._answers: dict[bytes | None, dict[str, tuple[meaning.Answer, ...]]] = {}
        """The answers of each moves file read, by the Entry whose section each is for."""
        self._written: dict[str, tuple[Tree, str]] = {}
        """The working tree and the path that each blob id `_tree_blob` gave for it names."""
        self._facts: dict[tuple[str, str, str, str | None], list[NodeFacts] | None] = {}
        self._unread: dict[tuple[str, str, str, str | None], leftout.Unread] = {}
        self._probed: dict[bytes, Any] = {}
        self._locator_sets: dict[tuple[str, str, str], Locators] = {}
        self._relinks: dict[bytes | None, list[tuple[moving.Line, str, str]]] = {}
        self._beneath: dict[tuple[str, str], Tree] = {}
        self._past: dict[tuple[Registry, Tree], Judgement] = {}
        """The judgement of each older tree told no default branch (`_state_then`)."""
        self._declarations: dict[Tree, dict[str, Registry] | None] = {}
        self._configured: dict[str, dict[str, Registry] | None] = {}
        """The registries each commit this judgement reads a configuration at declares (`_registries_at`), kept for
        the judgement: its introducing commits are read in one batch, and more of them than `registries_at`'s memo
        holds evicted one another, each read and validated again one by one."""
        self._merged: dict[str, bool] = {}
        self._merging: tuple[str, ...] = ()
        """The `MERGE_HEAD` commits of the tree judged during a merge: a step of the judged tree is then the merge's
        (ADR-6.2)."""
        self._at_commit: dict[str, tuple[str, bytes] | None] = {}
        self._tips: tuple[str, ...] = ()
        """The commits whose history the judgement reads: the judged tree's, those of a merge, and the old tips."""
        self._staged: dict[str, str] = {}
        """The path of each document read in the index beneath a working tree, by its blob."""
        self._located: dict[tuple[str, str | None], baselines.Baseline | None] = {}
        self._uncovered = False
        """Whether the judged tree's read point is a commit whose configuration this build does not read (RUL-213.8):
        a line the identity baseline holds is then read as any other, never verified unread."""
        self._earlier: list[list[str]] = []
        self._floors: dict[tuple[str, str | None, str], str | None] = {}
        self._adoptions: dict[str, str | None] = {}
        self._ancestry: dict[tuple[str, str], bool] = {}
        for slot, found in (located or {}).items():
            self._locate(slot, found)

    def baseline(self, tree: Tree) -> baselines.Baseline | None:
        """The identity baseline `tree` is judged under (`baseline.locate`), located once per judged tree."""
        slot = (tree.kind, tree.commit)
        if slot not in self._located:
            self._locate(slot, baselines.locate(self.git, self.state, tree))
        return self._located[slot]

    def _locate(self, slot: tuple[str, str | None], found: baselines.Baseline | None) -> None:
        """`found` as the identity baseline of the tree `slot` names, and the listing its location read kept for the
        ancestry of the effective identity baseline (`History.keep`)."""
        self._located[slot] = found
        if found is not None and found.descent is not None:
            self.history.keep(found.descent)

    def floor(self, tree: Tree, registry: Registry) -> str | None:
        """F, the floor every Citation of `registry`'s Entries in `tree` is judged with (ADR-6.2, RUL-162.2): the
        newest, in the default branch's first-parent order, of the horizon S, the effective identity baseline C and
        A_K, the Registry's adoption commit (`adoption`), so an A_K behind S is S; None when none stands, so history is
        read to its root. A tree that does not contain A_K, a declaring commit not yet landed or a branch forked before
        K was declared, stands for A_K itself: `TREE`, every Citation judged at the tree. One answer per tree and
        Registry."""
        slot = (tree.kind, tree.commit, registry.key)
        if slot not in self._floors:
            located = self.baseline(tree)
            effective = self._newest(located.effective if located is not None else None, self.state.horizon)
            adopted = self.adoption(registry.key)
            if adopted == UNKNOWN:
                self._floors[slot] = effective
            elif adopted is None or tree.commit is None or not self._contains(tree.commit, adopted):
                self._floors[slot] = TREE
            else:
                self._floors[slot] = self._newest(adopted, effective)
        return self._floors[slot]

    def _newest(self, one: str | None, other: str | None) -> str | None:
        """The newer of two first-parent commits of the default branch, in its first-parent order; either when the
        other is None or they are one."""
        if one is None or other is None or one == other:
            return one if other is None else other
        order = self.history.positions(self.state.coordinate)
        if one in order and other in order:
            return one if order[one] < order[other] else other
        return one if self._holds(other, one) else other

    def adoption(self, key: str) -> str | None:
        """A_K (`adoption_commit`) of the Desired state's commit, once per judge."""
        if key not in self._adoptions:
            self._adoptions[key] = (adoption_commit(self.git, self.index, self.state.coordinate, key, self.shallow)
                                    if self.state.coordinate is not None else None)
        return self._adoptions[key]

    def _contains(self, commit: str, adopted: str) -> bool:
        return adopted == commit or adopted in self.history.positions(commit) or self._holds(adopted, commit)

    def _holds(self, ancestor: str, commit: str) -> bool:
        """`git merge-base --is-ancestor`, asked once per pair and judge."""
        if (ancestor, commit) not in self._ancestry:
            self._ancestry[(ancestor, commit)] = self.git.is_ancestor(ancestor, commit)
        return self._ancestry[(ancestor, commit)]

    def _floor_of(self, tree: Tree, citation: Citation) -> str | None:
        """The floor of `citation` (`floor`): its cited Registry's; the effective identity baseline's for a prefix no
        Registry declares, which this judge never gives a verdict."""
        parsed = grammar.parse(citation.address)
        registry = self.prefixes.get(parsed.prefix) if parsed is not None else None
        if registry is not None:
            return self.floor(tree, registry)
        located = self.baseline(tree)
        return self._newest(located.effective if located is not None else None, self.state.horizon)

    def _bound(self, tree: Tree, floor: str | None) -> Bound | None:
        """The bound of every attribution under `floor` (ADR-6.2): `^F`, whether F is an adoption commit rather than the
        effective identity baseline, and the earlier identity baselines a line credited to another boundary is
        attributed under; None for no floor."""
        if floor is None:
            return None
        located = self.baseline(tree)
        return Bound(floor, self._earlier_baselines, located is None or located.effective != floor)

    def _earlier_baselines(self) -> list[str]:
        """`baseline.declared_baselines` of the Desired state's commit, read once per judge and only when a line is
        credited to a boundary commit other than the identity baseline."""
        if not self._earlier:
            coordinate = self.state.coordinate
            self._earlier.append(baselines.declared_baselines(self.git, coordinate) if coordinate is not None
                                 else [self.state.baseline])
        return self._earlier[0]

    # -- inputs -------------------------------------------------------------------------------------

    def table(self, tree: Tree) -> CitationTable:
        tree.prepare(self.state.registries.values())
        judgements = {key: self.judge_tree(registry, tree) for key, registry in self.state.registries.items()}
        return citation_table(self.git, tree, self.state, self.index, judgements)

    def candidates(self, tree: Tree, table: CitationTable) -> tuple[list[Citation], dict[str, Judgement]]:
        """The citations this judge speaks about: with segments, of an entry bound or followed in `tree`."""
        tree.prepare(self.state.registries.values())
        judgements = {key: self.judge_tree(registry, tree) for key, registry in self.state.registries.items()}
        out = []
        for citation in table.citations:
            parsed = grammar.parse(citation.address)
            registry = self.prefixes.get(parsed.prefix) if parsed is not None else None
            if registry is None or not parsed.segments:
                continue
            entry = judgements[registry.key].entries.get(parsed.number)
            table_rows = registry.is_file and registry.rows.on == TABLE
            if entry is not None and entry.resolves and not table_rows:
                out.append(citation)
        return out, judgements

    def _reading(self, registry: Registry) -> Registry:
        """`registry`, a declaration of the Registry, perhaps read from history, which names its own prefix alone,
        reading every other prefix the judged state knows for the Registry's key as a former one: a row id written in
        any prefix of the Registry is the Registry's."""
        judged = self.state.registries.get(registry.key)
        prefixes = tuple(dict.fromkeys(prefix for prefix in (*registry.former, *(judged.prefixes if judged else ()))
                                       if prefix != registry.prefix))
        return registry.reading(prefixes)

    def _content(self, blob: str, registry: Registry) -> bytes | None:
        """The bytes a document id stands for: a blob, or a heading row of a file registry (`row_id`), its rows read
        as `_reading` reads them."""
        if not registry.is_file:
            self._read([blob])
            return self._bytes[blob]
        file_blob, key = split_row_id(blob)
        self._read([file_blob])
        row = self._rows(file_blob, registry).find(key)
        return None if row is None else self._bytes[file_blob][row.start:row.end]

    def _rows(self, file_blob: str, registry: Registry) -> rowform.RowTable:
        """The rows of a version of a File registry's file, read as `_reading` reads them; raised as `read_facts` raises."""
        data = self._bytes[file_blob]
        with leftout.refusing(registry.path, data, partial(self.holding, file_blob, registry.path)):
            return self.index.read_rows(data, self._reading(registry))

    def holding(self, blob: str, path: str) -> tuple[str, str]:
        """The path and the commit of an older version by its blob: those of a commit that wrote it, found from each tip
        the judgement reads, one that no branch holds among them; else it stands in the index alone. `path` is where the
        file is looked for first."""
        return holder(self.git, blob, path, *self._tips) or holder(self.git, blob, ".", *self._tips) \
            or (self._staged.get(blob, path), INDEX)

    def _row_key(self, file_blob: str, registry: Registry, key: str, number: int | None) -> str | None:
        """The key of the Entry's row in the file `file_blob` read under `registry`'s Row form: `key` when a row holds
        it, else the key of the one row stating the Entry's `number`, its id written in another prefix; None when
        none or several do. A row is the Entry's by its number, never by its key's text alone (rows read as
        `_reading` reads them)."""
        self._read([file_blob])
        rows = self._rows(file_blob, registry)
        if rows.find(key) is not None:
            return key
        numbered = [row for row in rows.rows if number is not None and row.number == number]
        return numbered[0].key if len(numbered) == 1 else None

    def _read(self, oids: list[str]) -> None:
        """The bytes of each of `oids`, kept."""
        self._bytes.update(self.texts([oid for oid in oids if oid not in self._bytes]))

    def texts(self, oids: list[str]) -> dict[str, bytes]:
        """The bytes of each of `oids`: those kept, those of a text of the working tree (`_tree_blob`), which the tree reads as
        git would commit them, and git's."""
        found = {oid: self._bytes[oid] for oid in oids if oid in self._bytes}
        for oid in {oid for oid in oids if oid not in found and oid in self._written}:
            tree, path = self._written[oid]
            if (data := tree.read(path)) is not None:
                found[oid] = data
        missing = sorted({oid for oid in oids if oid not in found})
        return {**found, **{oid: data for oid, (_, data) in (self.git.read_objects(missing) if missing else {}).items()}}

    @staticmethod
    def _facts_key(blob: str, entry_id: str, registry: Registry) -> dict[str, Any]:
        key = {"blob": blob, "entry": entry_id,
               "form": form_key(registry.form, registry.slugs, row=registry.is_file)}
        if registry.is_file:
            key["rows"] = [registry.rows.key_text(), registry.prefix, list(registry.peers)]
        return key

    def _prefetch(self, tree: Tree, cited: list[Citation], judgements: dict[str, Judgement]) -> None:
        """The bytes of every cited entry's document in `tree` that no `node-facts` record covers, read by one
        `git cat-file --batch` (AC-195), and the records found kept for `facts`, which reads none twice."""
        wanted: dict[str, tuple[Registry, EntryState]] = {}
        for citation in cited:
            parsed = grammar.parse(citation.address)
            registry = self.prefixes[parsed.prefix]
            wanted.setdefault(parsed.entry_id, (registry, judgements[registry.key].entries[parsed.number]))
        if tree.kind == "worktree":
            paths = sorted({current.path for _, current in wanted.values()})
            blobs = tree.blobs(paths)
            contents = tree.read_many(paths)
            for path in paths:
                self._bytes.setdefault(blobs[path], contents[path])
        missing = []
        for entry_id, (registry, current) in wanted.items():
            blob = self._tree_blob(registry, current, tree)
            document = row_id(blob, current.key) if registry.is_file else blob
            key = self._facts_key(document, entry_id, registry)
            cached = self.index.get("node-facts", key)
            if cached is None:
                missing.append(blob)
            else:
                self._probed[canonical_json(key)] = cached
        self._read(missing)

    def _computed_facts(self, data: bytes, entry_id: str, registry: Registry) -> dict[str, Any]:
        """The `node-facts` value of a document's bytes. A heading row's is kept by the row's
        bytes as well (`row-facts`): its document id names the file it was read from, so the same row in another
        version of the file, or in the file once its grants are written, has another id and the same facts. The key
        holds every input `node_facts` reads: the bytes, the entry and the form."""
        content = None
        if registry.is_file:
            content = {"row": hashlib.sha256(data).hexdigest(), "entry": entry_id,
                       "form": form_key(registry.form, registry.slugs, row=True)}
            held = self.index.get("row-facts", content)
            if held is not None:
                return held
        found = node_facts(self.git, data, entry_id, registry)
        cached = {"nodes": None if found is None else [[fact.address, fact.slot, fact.title, fact.body, fact.masked, fact.start]
                                                       for fact in found]}
        if content is not None:
            self.index.put("row-facts", content, cached)
        return cached

    @staticmethod
    def _facts_slot(blob: str, entry_id: str, registry: Registry) -> tuple[str, str, str, str | None]:
        return (blob, entry_id, form_key(registry.form, registry.slugs, row=registry.is_file),
                registry.rows.key_text() if registry.rows is not None else None)

    def read_facts(self, blob: str, entry_id: str, registry: Registry, path: str | None = None
                   ) -> list[NodeFacts] | None:
        """The nodes of a document id read under `registry`'s Document form and Row form. Raised `leftout.Unread` where a
        reader fails on it, for whoever asks to conclude nothing: at the file at `path` for the judged tree's, else at the
        commit that wrote it (`holding`)."""
        slot = self._facts_slot(blob, entry_id, registry)
        if path is None and slot in self._unread:
            raise leftout.again(self._unread[slot])
        if slot not in self._facts:
            key = self._facts_key(blob, entry_id, registry)
            cached = self._probed.pop(canonical_json(key), None)
            if cached is None:
                cached = self.index.get("node-facts", key)
            if cached is None:
                data = self._content(blob, registry)
                if data is None:
                    self._facts[slot] = None
                    return None
                try:
                    with leftout.refusing(path or entry_id, data, None if path is not None else partial(
                            self.holding, split_row_id(blob)[0] if registry.is_file else blob, registry.path)):
                        cached = self._computed_facts(data, entry_id, registry)
                except leftout.Unread as exc:
                    if path is None:
                        self._unread[slot] = exc
                    raise
                self.index.put("node-facts", key, cached)
            nodes = cached["nodes"]
            self._facts[slot] = None if nodes is None else [NodeFacts(*row) for row in nodes]
        return self._facts[slot]

    def titles(self, blobs: list[str], entry_id: str, registry: Registry) -> list[dict[str, str]]:
        """The title that each Address of an Entry holds in each version `blobs` of its document: from its facts where they
        were read, else from the headings alone where its form reads no more (`heading_table`); none of one not read."""
        out: dict[str, dict[str, str]] = {}
        for blob in blobs:
            if (slot := self._facts_slot(blob, entry_id, registry)) in self._facts:
                out[blob] = {fact.address: fact.title for fact in held_once(self._facts[slot] or [])}
            elif (held := self.index.get("section-titles", self._facts_key(blob, entry_id, registry))) is not None:
                out[blob] = held
        unread = [blob for blob in blobs if blob not in out]
        for at in range(0, len(unread), pending.BATCH):
            for blob, data in self.texts(unread[at:at + pending.BATCH]).items():
                with leftout.passing():
                    with leftout.refusing(entry_id, data, partial(self.holding, blob, registry.path)):
                        table = heading_table(data, entry_id, registry.form)
                    if table is None:
                        out[blob] = {fact.address: fact.title for fact in held_once(self.read_facts(blob, entry_id, registry) or [])}
                    else:
                        out[blob] = {node.address: node.title for node in held_once(table.nodes)}
                        self.index.put("section-titles", self._facts_key(blob, entry_id, registry), out[blob])
        return [out[blob] for blob in blobs if blob in out]

    # -- the judgement ---------------------------------------------------------------------------------

    def judge(self, tree: Tree, table: CitationTable | None = None) -> Report:
        """The verdict of every cited section of `tree`. The `MERGE_HEAD` commits of a merge in progress are read as entering the
        staged or working tree there (`_origin`)."""
        table = table if table is not None else self.table(tree)
        cited, judgements = self.candidates(tree, table)
        if not cited:
            return Report([], [])
        check_git_version(self.git)
        refusal = history_refusal(self.git)
        if refusal is not None:
            return Report([], [refusal])
        head_table = None
        if tree.kind in ("index", "worktree") and tree.commit is not None:
            head_table = self.table(self._beneath_tree(CommitTree, tree.commit))
        merging = merge_heads(self.git) if tree.kind in ("index", "worktree") else ()
        self._merging = merging
        told = self.rewriting.told.tips if self.rewriting is not None else ()
        self._tips = tuple(commit for commit in (tree.commit, *merging, *told) if commit is not None)
        self._uncovered = self._unread_point(tree)
        floors = {citation: self._floor_of(tree, citation) for citation in cited}
        attributions: dict[str | None, dict[str, dict[int, str]]] = {}
        attributors: dict[str | None, Attributor] = {}
        for floor in sorted(set(floors.values()) - {TREE}, key=lambda floor: floor or ""):
            attributor = Attributor(self.git, self.index, self.state.prefixes(), self.shallow, self._bound(tree, floor),
                                    self.history.descends_from)
            attributions[floor] = attributor.at_tree(tree, table, head_table, (tree.commit, *merging),
                                                      partial(self._floored, tree, floor))
            attributors[floor] = attributor
        self._prefetch(tree, cited, judgements)
        entries: dict[str, _Entry] = {}
        attributed: list[tuple[Citation, str, _Entry]] = []
        origins: dict[tuple[str, str], _Origin] = {}
        for citation in cited:
            parsed = grammar.parse(citation.address)
            registry = self.prefixes[parsed.prefix]
            floor = floors[citation]
            attribution = (TREE if floor == TREE else
                           attributions[floor][citation.path][table.git_line[(citation.path, citation.line)]])
            with leftout.passing():
                if parsed.entry_id not in entries:
                    entries[parsed.entry_id] = self._entry(registry, parsed.number, tree, judgements)
                entry = entries[parsed.entry_id]
                meeting = (entry.entry_id, attribution)
                if _is_commit(attribution) and meeting not in origins:
                    origins[meeting] = self._origin(entry, introducing(attribution), merging)
                attributed.append((citation, attribution, entry))
        rewriting = self.rewriting
        sections = _Sections(self, tree, judgements, entries, attributors, merging,
                             head_table.blobs if head_table is not None else ())
        old = self._old_lines(tree, cited, rewriting) if rewriting is not None else OldLines()
        if any(len(line.versions) > 1 for line in old.lines.values()):
            self._settle(old, tree, table, judgements, entries, rewriting, sections)
        entered: dict[tuple[str, OldLine], _Origin] = {}
        for citation, _, entry in attributed:
            line = old.lines.get((citation.path, citation.line))
            if line is not None and self._reaches(tree, floors[citation], line.wrote):
                with leftout.passing():
                    entered[(entry.entry_id, line)] = self._entered_from(entry, line, rewriting.told)
        missed = leftout.older_paths() if rewriting is not None else set()
        self._read_origins([*origins.values(), *entered.values()])
        read: list[tuple[tuple[Citation, str, _Entry], Verdict]] = []
        for one in attributed:
            citation, attribution, entry = one
            with leftout.passing():
                read.append((one, self._verdict(citation, attribution, entry, origins.get((entry.entry_id, attribution)), sections)))
        attributed = [one for one, _ in read]
        attributed, verdicts, readings = self._placed(sections, table, floors, attributed, [verdict for _, verdict in read])
        for at, (citation, _, entry) in enumerate(attributed):
            line = old.lines.get((citation.path, citation.line))
            origin = entered.get((entry.entry_id, line)) if line is not None else None
            if origin is not None:
                plain, verdicts[at] = verdicts[at], _unsure(verdicts[at], entry)
                with leftout.passing():
                    verdicts[at] = self._chosen(plain, self._verdict(citation, line.wrote, entry, origin, sections), entry,
                                                line, rewriting)
            elif not missed.isdisjoint(old.names.get(citation.path, {citation.path})):
                verdicts[at] = _unsure(verdicts[at], entry)
        if rewriting is not None and rewriting.told.squash:
            self._ask_repaired(verdicts, entries, tree, judgements, rewriting, old, sections)
        if old.alike:
            self._say_alike(old.alike, judgements, entries, rewriting)
        return Report(self._mergeable(verdicts, [entry for *_, entry in attributed], judgements), [], readings)

    def _mergeable(self, verdicts: list[Verdict], entries: list[_Entry], judgements: dict[str, Judgement]) -> list[Verdict]:
        """`verdicts`, each refusal of a Citation of an Entry whose path holds the document of another until the default branch is merged
        (`ChangedNames.behind`) put as that merge, with no rewrite: it was read in the other document."""
        names: dict[str, ChangedNames] = {}
        out = []
        for verdict, entry in zip(verdicts, entries, strict=True):
            key, number = entry.registry.key, entry.relinked.number
            refused = verdict.diagnostic is not None or verdict.kind == OUTSIDE and verdict.citation.address not in entry.nodes
            if refused and key not in names:
                names[key] = changed_names(self.git, self.index, judgements[key], self.state.coordinate, self.state.default_ref)
            if not refused or not names[key].behind(number):
                out.append(verdict)
                continue
            citation, ref = verdict.citation, self.state.default_ref
            out.append(Verdict(citation, ASKED, diagnostic=Diagnostic(
                "E-CITE-STALE", citation.location, f"{citation.address} cannot be read in this branch: {ref} gave the document "
                f"of {entry.entry_id} another name since the branch forked", f"the document of {entry.entry_id}",
                f"another document at {judgements[key].entries[number].path}", names[key].merge_next, path=citation.path)))
        return out

    def _placed(self, sections: "_Sections", table: CitationTable, floors: dict[Citation, str | None],
                attributed: list[tuple[Citation, str, _Entry]], verdicts: list[Verdict]
                ) -> tuple[list[tuple[Citation, str, _Entry]], list[Verdict], pending.Readings]:
        """`verdicts`, blame's, each Citation of a line in which Addresses alone changed, or of one alike to another that
        blame refuses or can give to its neighbour (`_neighbours`), read by `pending` instead (ADR-6.2); and what it
        read. Where a version that this takes was not read (`leftout`), what is found is `_unsure`; with no reading, blame's
        finding stands, and a Citation that it finds nothing of is left out, of `attributed` too: nobody knows."""
        tree = sections.tree
        if tree.commit is None:
            return attributed, verdicts, {}
        uncommitted = {(citation.path, citation.line) for citation, attribution, _ in attributed
                       if attribution == TREE and floors[citation] != TREE}
        refused = {(verdict.citation.path, verdict.citation.line) for verdict in verdicts if verdict.diagnostic is not None}
        with leftout.passing():
            refused |= self._neighbours(sections, table, attributed)
        if not uncommitted and not refused:
            return attributed, verdicts, {}
        unread: set[tuple[str, int]] = set()
        found = pending.read(self.git, sections, tree, table.blobs, uncommitted, refused, unread)
        judged, out = [], []
        for one, verdict in zip(attributed, verdicts):
            citation, attribution, entry = one
            reading, sure = found.get((citation.path, citation.line, citation.start)), (citation.path, citation.line) not in unread
            read = None
            with leftout.passing():
                if reading is None:
                    read = verdict if sure else None
                elif reading.question is not None:
                    read = Verdict(citation, ASKED, diagnostic=reading.question(citation))
                elif (credit := sections.introduced(citation.address, reading.credit, TREE)) != attribution:
                    origin = sections.origin(entry, credit, TREE) if _is_commit(credit) else None
                    read, sure = self._verdict(citation, credit, entry, origin, sections), sure and reading.sure
                else:
                    read = verdict
            if read is None and verdict.kind != RESOLVES:
                read, sure = verdict, False
            if read is not None:
                out.append(read if sure else _unsure(read, entry))
                judged.append(one)
        return judged, out, found

    def _neighbours(self, sections: "_Sections", table: CitationTable, attributed: list[tuple[Citation, str, _Entry]]
                    ) -> set[tuple[str, int]]:
        """The lines that blame can give to a row beside them (`neighbours`)."""
        cited = [(citation.path, citation.line, self.state.as_declared(citation.address), introducing(attribution), entry)
                 for citation, attribution, entry in attributed if _is_commit(attribution)]
        if not cited:
            return set()
        entries = {entry.entry_id: entry for *_, entry in cited}
        reader = [(entry_id, self._facts_key("", entry_id, entry.registry)) for entry_id, entry in sorted(entries.items())]
        files = {entry_id: sections.files(entry) for entry_id, entry in entries.items()}
        former = {path: name for path in {path for path, *_ in cited} for commit in (*reversed(sections.merging), sections.tree.commit)
                  if (name := sections.named(path, commit)) != path}

        def committed(paths: list[str]) -> dict[str, bytes]:
            """The bytes of files of a commit, which its tree does not keep."""
            read = self.texts([table.blobs[path] for path in paths])
            return {path: read[table.blobs[path]] for path in paths}

        return sections.neighbours.among([(path, line, address, credit, files[entry.entry_id])
                                          for path, line, address, credit, entry in cited], table.blobs, former,
                                         committed if sections.tree.kind == "commit" else sections.tree.read_many, reader)

    def kept(self, tree: Tree, table: CitationTable, attributor: Attributor, uncommitted: list[Citation]
             ) -> dict[Citation, str]:
        """The attribution under no floor of each of `uncommitted`, Citations of `tree` on lines blame credits to no commit,
        that stands as it was on a line of `HEAD` in which Addresses alone changed (`pending`)."""
        if tree.commit is None or not uncommitted:
            return {}
        _, judgements = self.candidates(tree, table)
        merging = merge_heads(self.git) if tree.kind in ("index", "worktree") else ()
        sections = _Sections(self, tree, judgements, {}, {None: attributor}, merging, floored=False)
        found = pending.read(self.git, sections, tree, table.blobs, {(item.path, item.line) for item in uncommitted}, set(), set())
        lines = {(path, line): reading.line for (path, line, _), reading in found.items()}
        out = {}
        for citation in uncommitted:
            reading = found.get((citation.path, citation.line, citation.start))
            credit = reading.credit if reading is not None else lines.get((citation.path, citation.line), "")
            if credit not in ("", TREE):
                out[citation] = credit
        return out

    def _read_origins(self, met: list[_Origin]) -> None:
        """What `_start` reads of each of `met`: the document at its introducing commit, and that commit's
        configuration."""
        self._read_at_commits([origin.at for origin in met if origin.at is not None])
        self._configure(origin.introduced for origin in met if origin.diff is not None)

    def _old_lines(self, tree: Tree, cited: list[Citation], rewriting: Rewriting) -> OldLines:
        """The lines `cited` stand on that are lines of an old tip unchanged (`rewritten.old_lines`)."""
        if not rewriting.told.tips or tree.commit is None:
            return OldLines()
        return old_lines(self.git, Attributor(self.git, self.index, self.state.prefixes(), self.shallow), tree,
                         rewriting.table, rewriting.told, self.state.coordinate,
                         {citation.path for citation in cited}, self._table_within, self._credited_by_rule)

    def _credited_by_rule(self, tree: Tree, table: CitationTable, lines: dict[str, set[int]]
                          ) -> dict[tuple[str, int], frozenset[str]]:
        """Of `lines` of an old tip's `tree`, by path, those whose commit the rule of a pending change tells (`_placed`),
        each with the commits it credits its Citations to: none where it asks about the line."""
        texts, alike = tree.read_many(sorted(lines)), set()
        for path, numbers in lines.items():
            for held in pending.shaped(texts[path] or b"", [item for item in table.citations if item.path == path]).values():
                if not numbers.isdisjoint(number for number, _ in held):
                    alike |= {(path, number) for number, _ in held}
        with leftout.of(tree):
            report = CitationJudge(self.git, self.index, self.state, self.heads, self.judge_tree).judge(
                tree, table.restricted(lambda citation: (citation.path, citation.line) in alike))
        out: dict[tuple[str, int], frozenset[str]] = {}
        asked = {(path, line) for (path, line, _), reading in report.readings.items() if reading.question is not None}
        for (path, line, _), reading in report.readings.items():
            if (path, line) not in asked and _is_commit(reading.credit):
                out[(path, line)] = out.get((path, line), frozenset()) | {introducing(reading.credit)}
        return {**out, **dict.fromkeys(asked, frozenset())}

    def _settle(self, old: OldLines, tree: Tree, table: CitationTable, judgements: dict[str, Judgement],
                entries: dict[str, _Entry], rewriting: Rewriting, sections: _Sections) -> None:
        """Takes out of `old` each line whose old work cites more than one section on it (ADR-6.2): its versions, each
        read as the line would be, lead to more than one Address, or one of several to none proven. Such a line keeps the
        verdict of the rewritten work, and joins `old.alike`."""
        placed = {place: line for place, line in old.lines.items() if len(line.versions) > 1}
        held: dict[tuple[str, int], list[Citation]] = {place: [] for place in placed}
        for citation in table.citations:
            if (citation.path, citation.line) in held and has_segments(citation):
                held[(citation.path, citation.line)].append(citation)
        read: dict[tuple[tuple[str, int], Version], list[tuple[Citation, _Entry, _Origin] | None]] = {}
        for place, line in placed.items():
            for version in line.versions:
                read[(place, version)] = [
                    self._version_read(replace(citation, address=address), replace(line, wrote=version.wrote), tree,
                                       judgements, entries, rewriting.told)
                    for citation, address in zip(sorted(held[place], key=lambda citation: citation.start),
                                                 version.addresses, strict=True)]
        self._read_origins([found[2] for citations in read.values() for found in citations if found is not None])
        for place, line in placed.items():
            leads = {tuple(None if found is None else self._lead(*found, version.wrote, sections)
                           for found in read[(place, version)]) for version in line.versions}
            if len(leads) == 1 and None not in next(iter(leads)):
                continue
            del old.lines[place]
            old.alike.append(Alike(place[0], (place[1],), tuple(held[place]), (line.tip,), tuple(old.names[place[0]]),
                                   frozenset(version.wrote for version in line.versions), several=True))

    def _ask_repaired(self, verdicts: list[Verdict], entries: dict[str, _Entry], tree: Tree, judgements: dict[str, Judgement],
                      rewriting: Rewriting, old: OldLines, sections: _Sections) -> None:
        """Asks, in `verdicts`, about each Citation that a repair would move from the Address where the squash's old tip has it:
        the line is the other side's, or the tip's own, repaired since the squash, and nothing in the tree tells (ADR-6.2)."""
        due: dict[tuple[str, int], list[int]] = {}
        for at, verdict in enumerate(verdicts):
            place = (verdict.citation.path, verdict.citation.line)
            if verdict.kind == STALE and place not in old.lines:
                due.setdefault(place, []).append(at)
        if not due:
            return
        whole = leftout.whole()
        lines: dict[str, set[int]] = {}
        for path, line in due:
            lines.setdefault(path, set()).add(line)
        held = squashed_over(self.git, Attributor(self.git, self.index, self.state.prefixes(), self.shallow), tree,
                             rewriting.table, rewriting.told, lines, self._table_within)
        cited: dict[tuple[str, int], list[Citation]] = {place: [] for place in held}
        for citation in rewriting.table.citations:
            if (citation.path, citation.line) in cited and has_segments(citation):
                cited[(citation.path, citation.line)].append(citation)
        read = []
        for place, versions in held.items():
            order = sorted(cited[place], key=lambda citation: citation.start)
            for at in due[place]:
                position = order.index(verdicts[at].citation)
                read += [(at, line.wrote, found) for line, version in versions if (found := self._version_read(
                    replace(verdicts[at].citation, address=version.addresses[position]), line, tree, judgements, entries,
                    rewriting.told)) is not None]
        self._read_origins([origin for *_, (_, _, origin) in read])
        for at, wrote, (was, entry, origin) in read:
            verdict = verdicts[at]
            if verdict.kind == STALE and self._lead(was, entry, origin, wrote, sections) == verdict.citation.address:
                now = entry.nodes[verdict.citation.address].title
                verdicts[at] = Verdict(verdict.citation, ASKED, diagnostic=pending.lone_question(
                    verdict.citation, now, verdict.meaning or "", verdict.target))
        for ats in due.values() if not whole() else ():  # what the old tip holds was not read whole
            for at in ats:
                verdicts[at] = _unsure(verdicts[at], entries[grammar.parse(verdicts[at].citation.address).entry_id])

    def _version_read(self, citation: Citation, line: OldLine, tree: Tree, judgements: dict[str, Judgement],
                      entries: dict[str, _Entry], told: Told) -> tuple[Citation, _Entry, _Origin] | None:
        """What `_verdict` reads `citation`, a text the old work gave `line`, with; None where the judged tree holds no
        Entry of it, or no section of one."""
        parsed = grammar.parse(citation.address)
        registry = self.prefixes.get(parsed.prefix) if parsed is not None else None
        if registry is None or registry.is_file and registry.rows.on == TABLE:
            return None
        current = judgements[registry.key].entries.get(parsed.number)
        if current is None or not current.resolves or not self._reaches(tree, self.floor(tree, registry), line.wrote):
            return None
        with leftout.passing():
            if parsed.entry_id not in entries:
                entries[parsed.entry_id] = self._entry(registry, parsed.number, tree, judgements)
            entry = entries[parsed.entry_id]
            return citation, entry, self._entered_from(entry, line, told)
        return None

    def _lead(self, citation: Citation, entry: _Entry, origin: _Origin, wrote: str, sections: _Sections) -> str | None:
        """The Address the section that `citation` named in the commit `wrote` has in the judged tree, None where none is
        proven."""
        with leftout.passing():
            verdict = self._verdict(citation, wrote, entry, origin, sections)
            return {RESOLVES: citation.address, STALE: verdict.target}.get(verdict.kind)
        return None

    def _table_within(self, tree: Tree, paths: set[str]) -> CitationTable:
        """The Citations of `paths` alone in `tree`; in texts of several commits (`BlobTree`) no Entry declares."""
        if tree.kind == BlobTree.kind:
            return citation_table(self.git, tree, self.state, self.index, {}, within=paths)
        tree.prepare(self.state.registries.values())
        judgements = {key: self.judge_tree(registry, tree) for key, registry in self.state.registries.items()}
        return citation_table(self.git, tree, self.state, self.index, judgements, within=paths)

    def _reaches(self, tree: Tree, floor: str | None, wrote: str) -> bool:
        """Whether a line an old tip's commit `wrote` is read there under `floor`: not where every Citation is judged at
        the tree (`TREE`), nor for a commit before a Registry's adoption, whose line is introduced where it enters, as a
        merged branch's is (`Attributor._entered`)."""
        if floor == TREE:
            return False
        bound = self._bound(tree, floor)
        return bound is None or not bound.adopted or self._holds(bound.commit, wrote)

    def _chosen(self, plain: Verdict, told: Verdict, entry: _Entry, line: OldLine, rewriting: Rewriting) -> Verdict:
        """The verdict of a Citation on an old line: `told`, read at the commit that wrote it; `plain`, the verdict of the
        rewritten work read alone, where the two find the same, or where the author of a squash keeps the line as
        written. A finding only the old commit gives asks which section he meant."""
        found, citation = told.diagnostic, told.citation
        if told.kind == RESOLVES and plain.diagnostic is not None and plain.diagnostic.code in CHOSEN \
                and not rewriting.told.squash:
            rewriting.right.append({"location": citation.location, "address": citation.address, "title": told.meaning,
                                    "was": line.tip, "word": rewriting.told.word,
                                    **({"asked": True} if plain.kind == ASKED else {})})
        if found is None or found == plain.diagnostic or found.code not in CHOSEN:
            return told
        now = entry.nodes.get(citation.address)
        if rewriting.told.kept and now is not None:
            rewriting.kept.setdefault(line.tip, set()).add((citation.path, citation.line))
            return plain
        if told.kind == ASKED:  # its rewrite withheld (`_unsure`): its own `next:` says what to do
            return told
        held = entry.nodes.get(told.target)
        return replace(told, diagnostic=rewriting.ask(Question(
            found, citation.path, citation.line, citation.address, told.broken_at or citation.address, line.tip, told.meaning or "",
            None if now is None else plain.meaning if plain.diagnostic is not None and plain.kind != ASKED else now.title,
            pending.OWN_WORD if plain.kind == ASKED else None if plain.diagnostic is None else plain.diagnostic.next,
            held.address if held is not None and _is_position(held) else None)))

    def _say_alike(self, alike: list[Alike], judgements: dict[str, Judgement], entries: dict[str, _Entry],
                   rewriting: Rewriting) -> None:
        """Adds to `rewriting` each citing file with lines not judged of which one can be wrong (ADR-6.2): an Address
        they hold has another title in the judged tree, `entries`, or none, than in an old tip or in a commit that wrote
        one of them. `lines`, those lines; `was`, the tips; `files`, the citing file then each document the lines cite,
        under every name; `squash`, what brought them; `several`, that the old work cites several sections on each;
        `back`, that an earlier commit of the old work wrote one that no order places. And
        `rewriting.unproved`, the Addresses they cite that hold by a position in a list."""
        granted = Granted(self._finals, self.state.as_declared)
        said: dict[tuple[str, tuple[str, ...], bool, bool], tuple[set[int], set[str], set[str]]] = {}
        for item in alike:
            differs, documents, positions = False, set(), set()
            for address in sorted({citation.address for citation in item.citations}):
                parsed = grammar.parse(address)
                registry = self.prefixes.get(parsed.prefix) if parsed is not None else None
                if registry is None or registry.is_file and registry.rows.on == TABLE:
                    continue
                entry, now = entries.get(parsed.entry_id), None
                if entry is not None:
                    documents.add(judgements[registry.key].entries[parsed.number].path)
                    now = entry.nodes.get(address)
                    if now is not None and _is_position(now):
                        positions.add(address)
                for tip in item.tips:
                    path, was = self._title_in(registry, parsed.number, self._tip_tree(tip), address)
                    documents.update({path} - {None})
                    titles = {was, *(self._titles_before(registry, parsed.number, address, tip, path, item.wrote)
                                     if now is None or was is None or granted(was) == granted(now.title) else ())}
                    differs = differs or any(title is not None and (now is None or granted(title) != granted(now.title))
                                             for title in titles)
            if differs:
                lines, names, cited = said.setdefault((item.path, item.tips, item.several, item.back), (set(), set(), set()))
                lines.update(item.lines)
                names.update(set(item.names) - {item.path})
                cited.update(documents)
                rewriting.unproved |= positions
        rewriting.alike += [
            {"path": path, "lines": sorted(lines), "was": list(tips), "squash": rewriting.told.squash,
             **({"several": True} if several else {}), **({"back": True} if back else {}),
             "files": [path, *_in_bytes(names), *_in_bytes(cited - names - {path})]}
            for (path, tips, several, back), (lines, names, cited) in sorted(said.items())]

    def _titles_before(self, registry: Registry, number: int, address: str, tip: str, path: str | None,
                       commits: frozenset[str]) -> set[str | None]:
        """The titles the section `address` held in each of `commits`, read beside `tip`, where the Entry stands at
        `path`: from the same path under the same configuration, one batch for all of them, else from the commit's own
        tree."""
        specs = {commit: (f"{commit}:{path}", f"{commit}:{REGISTRIES_FILE}") for commit in sorted({tip, *commits})}
        if path is not None:
            self._read_at_commits([spec for pair in specs.values() for spec in pair])
        titles = set()
        for commit in commits - {tip}:
            document, configuration = (self._at_commit.get(spec) for spec in specs[commit])
            if path is None or document is None or configuration != self._at_commit[specs[tip][1]] or registry.is_file:
                titles.add(self._title_in(registry, number, self._tip_tree(commit), address)[1])
            elif document != self._at_commit[specs[tip][0]]:
                _, owner = self._state_in(registry, number, self._tip_tree(tip))
                titles.add(self._title_of(document[0], registry.entry_id(number), owner, address, (path, commit)))
        return titles

    def _tip_tree(self, tip: str) -> Tree:
        """An old tip's tree, one per judge (`_beneath_tree`)."""
        return self._beneath_tree(CommitTree, tip)

    def _title_in(self, registry: Registry, number: int, tree: Tree, address: str) -> tuple[str | None, str | None]:
        """Where the Entry stands in `tree`, and the title its section `address` holds there; None for neither."""
        state, owner = self._state_in(registry, number, tree)
        if state is None:
            return None, None
        return state[0], self._title_of(state[1], registry.entry_id(number), owner, address, (state[0], tree.commit))

    def _title_of(self, document: str, entry_id: str, owner: Registry, address: str, place: tuple[str, str]
                  ) -> str | None:
        path, commit = place
        with leftout.passing(), leftout.older(commit):
            return next((fact.title for fact in held_once(self.read_facts(document, entry_id, owner, path) or [])
                         if fact.address == address), None)
        return None

    def _unread_point(self, tree: Tree) -> bool:
        """Whether `tree`'s read point (`baseline.read_point`) is a commit whose configuration this build does not read,
        one of a schema no release carried that the advance carries to no tree this build reads (RUL-213.8, ADR-6.2)."""
        located = self.baseline(tree)
        if located is None or located.read_at in (baselines.STAGED, baselines.WORKTREE) \
                or located.read_at == tree.commit:
            return False
        return readable_at(self.git, [located.read_at])[located.read_at] is False

    def _floored(self, tree: Tree, floor: str | None, citation: Citation) -> bool:
        """Whether `citation` has segments and is attributed under `floor` (`_floor_of`): the lines one floor's
        attribution reads."""
        return has_segments(citation) and self._floor_of(tree, citation) == floor

    def _read_at_commits(self, specs: list[str]) -> None:
        """The `<commit>:<path>` objects every introducing commit off its entry's timeline is asked for, read by one
        `git cat-file --batch`, never one process per citation; each blob's bytes kept for `_content`."""
        missing = sorted({spec for spec in specs if spec not in self._at_commit})
        if missing:
            for spec, found in self.git.read_objects(missing).items():
                self._at_commit[spec] = found
                if found is not None:
                    self._bytes.setdefault(found[0], found[1])

    def _entry(self, registry: Registry, number: int, tree: Tree, judgements: dict[str, Judgement]) -> _Entry:
        entry_id = registry.entry_id(number)
        relinked = self._relinked(registry, number, tree, judgements[registry.key])
        current = judgements[registry.key].entries[number]
        path = current.path
        tree_blob = self._tree_blob(registry, current, tree)
        if registry.is_file:
            tree_blob = row_id(tree_blob, current.key)
        extra: list[tuple[tuple[str, str] | None, tuple[str, str]]] = []
        extra_owners: list[Registry] = []
        tip_state: tuple[str, str] | None = (path, tree_blob)
        tip_owner: Registry | None = registry
        index_state, index_owner = None, None
        if tree.kind in ("index", "worktree"):
            states: list[tuple[tuple[str, str] | None, Registry | None]] = [(tip_state, registry)]
            index_state, index_owner = tip_state, registry
            if tree.kind == "worktree":
                index_state, index_owner = self._state_in(registry, number, self._beneath_tree(IndexTree, tree.commit))
                states.insert(0, (index_state, index_owner))
            committed = (self._state_in(registry, number, self._beneath_tree(CommitTree, tree.commit))
                         if tree.commit is not None else (None, None))
            states.insert(0, committed)
            for (before, _), (after, owner) in zip(states, states[1:]):
                if after is not None:
                    extra.append((before, after))
                    extra_owners.append(owner)
            tip_state, tip_owner = committed
        tip = tree.commit
        changes: list[Change] = []
        owners: list[Registry] = []
        position: dict[str, int] = {}
        if tip is not None:
            position = self.history.positions(tip)
            if tip_state is not None:
                changes, owners = self._timeline(tip, tip_owner, tip_state, registry, relinked)
        timeline = Timeline(tip, position, changes, tip_state, extra, owners, tip_owner, extra_owners)
        return _Entry(registry, entry_id, timeline, self.read_facts(tree_blob, entry_id, registry, path), tree_blob,
                      index_state, index_owner, relinked=relinked)

    def _relinked(self, registry: Registry, number: int, tree: Tree, judgement: Judgement) -> RelinkedEntry:
        return RelinkedEntry(number, frozenset(
            to for _, named, to in self._relink_lines(tree) if registry.id_number(named) == number), judgement.recorded)

    def _beneath_tree(self, kind: type[CommitTree] | type[IndexTree], commit: str) -> Tree:
        """The `HEAD` commit's tree or the index beneath a judged tree whose `HEAD` is `commit`, or an older
        commit's: one per judge, so that
        each of its listings, reads and judgements is made once for every entry it is asked about."""
        slot = (kind.kind, commit)
        if slot not in self._beneath:
            self._beneath[slot] = beneath = kind(self.git, "staged" if kind is IndexTree else "HEAD", commit)
            beneath.older = beneath.older or INDEX
            if kind is not PastTree:
                beneath.prepare(self.state.registries.values())
        return self._beneath[slot]

    def _tree_blob(self, registry: Registry, current: EntryState, tree: Tree) -> str:
        """The blob of the file an entry resolves to in `tree`; the working tree's as git would store it."""
        if tree.kind == "worktree":
            blob = tree.blobs([current.path])[current.path]
            self._written[blob] = (tree, current.path)
            return blob
        return tree.files(registry.path)[current.path]

    def _declared(self, tree: Tree, registry: Registry) -> Registry:
        """The registry as `tree`'s own configuration declares it when that places its storage elsewhere (a relocation
        between `HEAD`, the index and the working tree); else `registry`."""
        if tree not in self._declarations:
            self._declarations[tree] = (self._registries_at(tree.commit) if tree.kind == "commit"
                                        else declared_registries(self.git, tree.read_many([REGISTRIES_FILE])))
        declared = self._declarations[tree]
        found = declared.get(registry.key) if declared is not None else None
        if found is not None and redeclared(found, registry):
            return found
        return registry

    def _state_in(self, registry: Registry, number: int, tree: Tree
                  ) -> tuple[tuple[str, str] | None, Registry | None]:
        """The entry's (path, document id) in `tree`, and that tree's own declaration of the registry it is read
        under, its storage and its Document form (`_reader`); (None, None) when the tree holds no such entry."""
        def judged(declared: Registry) -> Judgement:
            return (self.judge_tree(registry, tree) if declared is registry
                    else judge(self.git, declared, self.heads[registry.key], tree, self.index, self.state.coordinate))
        return self._found_state(registry, number, tree, self.state.coordinate, judged)

    def _state_then(self, registry: Registry, number: int, tree: Tree
                    ) -> tuple[tuple[str, str] | None, Registry | None]:
        """`_state_in` an older commit's tree, told no default branch: the same however far that branch goes on, so what
        rests on it is kept by the commit (`_Sections.kept`)."""
        def judged(declared: Registry) -> Judgement:
            if (declared, tree) not in self._past:
                self._past[(declared, tree)] = judge(self.git, declared, self.heads[registry.key], tree, self.index)
            return self._past[(declared, tree)]
        return self._found_state(registry, number, tree, None, judged)

    def _found_state(self, registry: Registry, number: int, tree: Tree, default: str | None,
                     judged: Callable[[Registry], Judgement]) -> tuple[tuple[str, str] | None, Registry | None]:
        declared = self._declared(tree, registry)
        path, key = recorded_file(self.git, self.index, declared, self.heads[registry.key], number, tree, default), None
        if path is None:
            entry = judged(declared).entries.get(number)
            if entry is None or not entry.resolves:
                return None, None
            path, key = entry.path, entry.key
        owner = declared if declared is not registry else self._reader(registry, self._declarations[tree])
        if tree.kind == IndexTree.kind:
            self._staged[tree.files(declared.path)[path]] = path
        return (path, self._doc_id(declared, tree.files(declared.path)[path], key)), owner

    def _relink_lines(self, tree: Tree) -> list[tuple[moving.Line, str, str]]:
        """The `relink` lines of `tree`'s moves file, parsed once for its bytes."""
        data = tree.read(moving.MOVES_FILE)
        if data not in self._relinks:
            self._relinks[data] = moving.parse(data).relink_lines
        return self._relinks[data]

    def _locators(self, ledger: Registry, declaration: Registry) -> Locators:
        """The repository paths, under `declaration`, of every live row locator of `ledger`'s ledger (a row member
        excepted): built once per ledger and declaration in a judgement, never once per cited entry. A path depends
        on the declaration's storage path and kind alone, which key it with the ledger."""
        memo = (ledger.key, declaration.path, declaration.kind)
        if memo not in self._locator_sets:
            head = self.heads[ledger.key]
            rows = head.rows if head is not None else ()
            self._locator_sets[memo] = Locators.of(
                declaration.repo_path(row.locator) for row in rows
                if row.state not in VACATED and not row.locator.startswith(LOCATOR_MARK))
        return self._locator_sets[memo]

    def _timeline(self, tip: str, registry: Registry, state: tuple[str, str], ledger: Registry,
                  entry: RelinkedEntry) -> tuple[list[Change], list[Registry]]:
        """The entry's steps on the tip's first-parent chain, newest first, `ledger` the registry whose ledger
        holds the entry, `registry` the declaration `state` is read under; and beside each step the declaration its
        state after is read under. A chain that starts at a commit relocating the registry (UGD-7.1) continues below
        the former storage, at the same locator, or across a change of kind at the file or row stating the entry's
        number, its states read under that former declaration."""
        if registry.is_file:
            changes = list(self.history.row_changes(tip, self._reading(registry), state[1], self._content,
                                                    self._row_key))
        else:
            changes = list(self.history.changes(tip, registry, state[0], state[1], replace(
                self._locators(ledger, registry), entry=entry)))
        owners = [registry for _ in changes]
        if not changes or changes[-1].before is not None:
            return changes, owners
        crossed = self._cross(tip, changes[-1].commit, registry, changes[-1].after, entry.number)
        if crossed is None:
            return changes, owners
        parent, before, former = crossed
        changes[-1] = Change(changes[-1].commit, before, changes[-1].after)
        below, below_owners = self._timeline(parent, former, before, ledger, entry)
        return changes + below, owners + below_owners

    def _cross(self, tip: str, commit: str, registry: Registry, after: tuple[str, str], number: int
               ) -> tuple[str, tuple[str, str], Registry] | None:
        """The entry's (path, document id) in the first parent of `commit`, a commit of `tip`'s first-parent chain,
        with that parent's declaration, when it declares the registry's storage elsewhere, under any prefix (the
        registry is its key; a prefix change is no other registry): the same locator below a former directory under
        the same template, the row keyed by its id in a former file, or the one file a former template numbers with
        its number (a change of kind or of template). The parent and its declaration come from the tip's chain and its
        configuration log, read once per tip (AC-196), never per entry."""
        parent = self.history.parent(tip, commit)
        declared = self.history.declared_at(tip, parent) if parent is not None else None
        former = declared.get(registry.key) if declared is not None else None
        if former is None or not redeclared(former, registry):
            return None
        before = self._found_in(parent, former, registry, after, number)
        return None if before is None else (parent, before, former)

    def _found_in(self, commit: str, former: Registry, registry: Registry, after: tuple[str, str], number: int
                 ) -> tuple[str, str] | None:
        """The entry's (path, document id) in `commit`, whose declaration `former` places the registry's storage
        elsewhere than `registry`, under which the entry is `after`: the same locator below a former directory under
        the same template, the one row of a former file that `former`'s Row form numbers with the Entry's number, its
        key whatever text it has (a prefix or Row form change), or the one file a former template numbers with its
        number (a change of kind or of template); None when `commit` holds no such one."""
        files = CommitTree(self.git, "located", commit).files(former.path)
        if former.is_file:
            if former.path not in files:
                return None
            self._read([files[former.path]])
            rows = [row for row in self._rows(files[former.path], former).rows
                    if row.number == number]
            if len(rows) != 1:
                return None
            before = (former.path, row_id(files[former.path], rows[0].key))
        else:
            if registry.is_file or former.template.source != registry.template.source:
                paths = _numbered(former, files, number)
            else:
                paths = [former.repo_path(registry.locator(after[0]))]
            if len(paths) != 1 or paths[0] not in files:
                return None
            before = (paths[0], files[paths[0]])
        return before

    @staticmethod
    def _doc_id(registry: Registry, blob: str, key: str | None) -> str:
        return row_id(blob, key) if registry.is_file else blob

    def _origin(self, entry: _Entry, introduced: str, merging: tuple[str, ...]) -> _Origin:
        """Where the introducing commit meets the entry's timeline, and the steps (label, blob after) to the judged
        tree: along the tip's first-parent chain, then a staged or working tree's own steps (your change). During a
        merge (`merging`, the `MERGE_HEAD` commits), a commit of a merged branch, an ancestor of none of the chain's
        commits, enters it at the index: its steps are the index, read under the index's own declaration, then the
        judged tree, each labelled your change (UGD-8.3), so a form the index declares and a relocation the
        working tree declares are two steps, each judged as itself."""
        timeline = entry.timeline
        tail = timeline.extra_steps()
        if introduced in timeline.position:
            state, owner = timeline.owned_at(introduced)
            steps = [(change.commit, change.after, after) for change, after in timeline.steps_after(introduced)]
            return _Origin(state, steps + tail, owner=owner, introduced=introduced)
        point = self.history.entry_point(timeline.tip, introduced) if timeline.tip is not None else None
        if point is not None:
            return self._entered_at(entry, introduced, point)
        if introduced not in self._merged:
            self._merged[introduced] = any(self.git.is_ancestor(introduced, head) for head in merging)
        if not self._merged[introduced]:
            raise fail("E-ENGINE-INTERNAL", introduced, "blame attributed a line to a commit outside the tip's history",
                       f"an ancestor of {timeline.tip}" + "".join(f" or of {head}" for head in merging), introduced,
                       "report this history shape to the Tessera maintainers")
        return self._entered_uncommitted(entry, introduced)

    @staticmethod
    def _entered_at(entry: _Entry, introduced: str, point: str) -> _Origin:
        """A commit off the first-parent chain that enters it at `point`: the two compared as one step, then the
        chain's."""
        timeline = entry.timeline
        state, owner = timeline.owned_at(point)
        later = [*((change.commit, change.after, after) for change, after in timeline.steps_after(point)), *timeline.extra_steps()]
        if state is None:
            return _Origin(None, later, introduced=introduced)
        return _Origin(state, [(point, state, owner), *later], ("diff-tree", introduced, point),
                       f"{introduced}:{state[0]}", owner, introduced=introduced)

    @staticmethod
    def _entered_uncommitted(entry: _Entry, introduced: str) -> _Origin:
        """A commit that enters the history at the commit the index becomes."""
        later = entry.timeline.extra_steps()[-1:]
        if entry.index_state is None:
            return _Origin(None, later, introduced=introduced)
        return _Origin(entry.index_state, [(CHANGE, entry.index_state, entry.index_owner), *later],
                       ("diff-index", "--cached", introduced), f"{introduced}:{entry.index_state[0]}",
                       entry.index_owner, introduced=introduced)

    def _entered_from(self, entry: _Entry, line: OldLine, told: Told) -> _Origin:
        """Where the commit of an old tip that wrote `line` enters the entry's timeline (ADR-6.2): the rewritten commit
        that brought the line, or where that one enters the chain; the uncommitted tree for a line not committed yet.
        `told`, what names the rewrite and says whether it is made."""
        if line.entered is None:
            origin = self._entered_uncommitted(entry, line.wrote)
            first = (CHANGE, _NOT_TOLD, entry.registry)
        else:
            tip = entry.timeline.tip
            point = line.entered if line.entered in entry.timeline.position \
                else self.history.entry_point(tip, line.entered)
            origin = self._entered_at(entry, line.wrote, point)
            first = (point, *self._page_at(entry, point))
        if origin.state is None:
            origin = replace(origin, steps=[first, *origin.steps])
        return replace(origin, entering=told.step(line.tip), made=not told.squash)

    def _entering(self, entry: _Entry, origin: _Origin, address: str) -> _Origin:
        """`origin`, of a line of an old tip, from the step on that its section enters by (`meaning.enters`)."""
        tip, introduced = entry.timeline.tip, origin.introduced
        route = self._route(entry, introduced, origin, address)
        fork = self.history.fork(tip, introduced) if isinstance(route, _Route) else None
        if fork is None:
            return origin
        parted, labels = self.history.first_parent(tip)[fork], {label for label, *_ in origin.steps}
        state, owner = self._page_at(entry, parted)
        base = _Step(parted, state[1], self._reader(owner, self._declared_by(entry, parted)))
        written, *chain = (*route.apart, *route.chain)
        steps = [step for step in chain if step.label in labels][:len(origin.steps)]
        page, *after = [self._version_beside(entry, step, written) for step in (base, *steps)]
        at = meaning.enters(self._version(entry, written, (base, *steps)), page, after, address)
        return replace(origin, steps=origin.steps[at:]) if at else origin

    def _version_beside(self, entry: _Entry, step: _Step, written: _Step) -> meaning.Version:
        """The version that `step` makes, beside `written`; not told where nothing tells its page, or a reader fails on it."""
        with leftout.passing():
            if step.document != _NOT_TOLD[1]:
                return self._version(entry, step, (written,))
        return meaning.Version(meaning.Untold())

    def _page_at(self, entry: _Entry, commit: str) -> tuple[tuple[str, str], Registry]:
        """The entry's (path, document id) at `commit` of the chain, and its declaration: below the oldest change that the
        timeline knows, by the search of the page (`_stood`)."""
        state, owner = entry.timeline.owned_at(commit)
        if state is not None:
            return state, owner
        return (_NOT_TOLD, entry.registry) if self._declared_by(entry, commit) is None else self._stood(entry, commit)

    def _stood(self, entry: _Entry, commit: str) -> tuple[tuple[str, str], Registry]:
        """The entry's (path, document id) in the tree of `commit`, which its timeline does not hold, and the declaration it is read
        under, that commit's (`meaning.page`). The Ledger's record of the texts tells whose a file is, then the number that its name
        states, a draft's once granted, then the record of the titles."""
        declared, number, documents = self._declared_by(entry, commit), entry.relinked.number, entry.relinked.documents
        registry = entry.registry if declared is None else declared.get(entry.registry.key, entry.registry)
        held = self.history.listing(commit, registry.path)

        def grants(draft: str | None) -> bool:
            return draft is not None and self._granted_ids.get(entry.registry.declared_form(draft)) == entry.entry_id
        if registry.is_file:
            key = self._row_key(held[registry.path], registry, split_row_id(entry.tree_blob)[1], number) \
                if registry.path in held else None
            if key is None and registry.path in held:
                key = next((row.key for row in self._rows(held[registry.path], registry).rows
                            if grants((drafts.row_draft(registry, row) or (None,))[0])), None)
            return _NO_PAGE if key is None else (registry.path, row_id(held[registry.path], key)), registry

        def whose(path: str) -> str:
            known = documents.of_text(held[path]) if documents is not None else None
            if known is None and registry.is_candidate(path):
                known = registry.bears(registry.locator(path))
            if known is not None or (draft := registry.draft_of(path)) is not None:
                return meaning.OURS if known == number or known is None and grants(draft) else meaning.ANOTHERS
            if entry.relinked.owned(commit, path, held[path]):
                return meaning.OURS
            return meaning.ANOTHERS if documents is not None and documents.of_another(number, held[path]) else "nobody's"
        files = {path: whose(path) for path in held if registry.follows(path) or registry.draft_of(path) is not None}
        match meaning.page(files):
            case meaning.Found(path):
                return (path, held[path]), registry
            case meaning.Absent():
                return _NO_PAGE, registry
        return _NOT_TOLD, registry

    def _start(self, entry: _Entry, origin: _Origin, address: str
               ) -> tuple[tuple[str, str] | None, list[tuple[str, tuple[str, str], Registry]], Registry]:
        """The entry's (path, document id) in the introducing commit, the steps (label, state after, its declaration)
        to the judged tree, from where that commit meets the entry's timeline, and the declaration the introducing
        commit's document id is read under: that of the entry's state where that commit meets its timeline
        (`_Origin.owner`), or, off the timeline, the introducing commit's own when it places the storage elsewhere
        (`_introduced_state`). A document that a reader fails on is passed over (`_before_unread`)."""
        state, owner = origin.state, origin.owner if origin.owner is not None else entry.registry
        if origin.diff is not None:
            state, owner = self._introduced_state(entry, origin, owner)
        if state is None or self._reads(entry, origin.introduced, state, owner):
            return state, origin.steps, owner
        state, owner = self._before_unread(entry, origin, state, owner, address)
        return state, origin.steps, owner

    def _before_unread(self, entry: _Entry, origin: _Origin, state: tuple[str, str], owner: Registry, address: str
                       ) -> tuple[tuple[str, str], Registry]:
        """The newest state before `state`, one that a reader fails on, that reads: what the entry was in the introducing
        commit without it (ADR-40.2.5); `state` itself where the timeline holds none. Of a line written in
        the commit of `state`, only where the next state that reads gives `address` the same section: else nothing tells."""
        timeline, at, own = entry.timeline, origin.introduced, False
        found, held = (state, owner), timeline.position.get(origin.introduced, 0)
        for place, change in enumerate(timeline.changes):
            if timeline.position[change.commit] < held or change.after != found[0]:
                continue
            own = own or change.commit == at
            if place + 1 == len(timeline.changes) or change.before is None:
                return state, owner
            found = change.before, timeline.owners[place + 1]
            if self._reads(entry, at, *found):
                break
        else:
            return state, owner
        if own:
            after = next((step for _, *step in origin.steps if self._reads(entry, at, *step)), None)
            titles = [None if one is None else self._node_at(
                _Step(at, one[0][1], self._reader(one[1], self._declared_by(entry, at))), entry, address)
                      for one in (found, after)]
            if None in titles or titles[0].title != titles[1].title:
                return state, owner
        return found

    def _reads(self, entry: _Entry, commit: str, state: tuple[str, str], owner: Registry) -> bool:
        with leftout.passing():
            self.read_facts(state[1], entry.entry_id, self._reader(owner, self._declared_by(entry, commit)))
            return True
        return False

    def _introduced_state(self, entry: _Entry, origin: _Origin, owner: Registry
                          ) -> tuple[tuple[str, str] | None, Registry]:
        """The entry's (path, document id) in the introducing commit, from its state where that commit enters the
        judged tree's history, under `owner`, that state's declaration, and the declaration it is read under: when the
        introducing commit declares the storage elsewhere (a relocation it precedes, UGD-7.1), under any prefix, its
        document is the one
        its own storage holds at the entry's locator or number (`_found_in`), read under that declaration; else, under
        `owner`, at the same path (`origin.at`, read with every other by `_read_at_commits`), or the one path the raw
        diff (the commit against that point) proves it came from."""
        state = origin.state
        declared = self._registries_at(origin.introduced)
        former = declared.get(owner.key) if declared is not None else None
        if former is not None and redeclared(former, owner):
            number = entry.registry.id_number(entry.entry_id)
            return self._found_in(origin.introduced, former, owner, state, number), former
        return self._introduced_at(entry, origin, owner), owner

    def _introduced_at(self, entry: _Entry, origin: _Origin, owner: Registry) -> tuple[str, str] | None:
        """`_introduced_state` in the storage `owner` declares."""
        state, diff = origin.state, origin.diff
        found = self._at_commit[origin.at]
        if owner.is_file:
            if found is None:
                return None
            _, key = split_row_id(state[1])
            older = self._row_key(found[0], owner, key, entry.registry.id_number(entry.entry_id))
            return None if older is None else (state[0], row_id(found[0], older))
        if found is not None:
            return self._held_before(entry, origin, owner) or (state[0], found[0])
        out = self.git.check(*diff[:1], "-r", "--raw", "--no-renames", "--no-abbrev", "-z", *diff[1:], "--",
                             owner.path).stdout
        records = {record.path: (record.status, record.old_mode, record.new_mode, record.old_blob, record.new_blob)
                   for record in parse_raw(out)}
        with leftout.older(origin.introduced):
            before = back_step(records, state[0], self._locators(entry.registry, owner).paths - {state[0]},
                               owner.follows, self.history.forms)
        return before if before else None

    def _as_forked(self, entry: _Entry, forked: tuple[str, str], path: str, commit: str, earlier: dict[str, str]) -> bool:
        """Whether the introducing commit `commit`, whose listing is `earlier`, holds the entry's document at the name of `forked`,
        its state where the two histories part, and not at `path`: that state's text, or the entry's document by the
        record."""
        name, blob = forked
        return name != path and name in earlier and (earlier[name] == blob or entry.relinked.owned(commit, name, earlier[name]))

    def _held_before(self, entry: _Entry, origin: _Origin, owner: Registry) -> tuple[str, str] | None:
        """Where the introducing commit held the document of `origin`'s state, when names changed hands between the two
        (`_changed_hands`), told from their listings, which start no process for a commit; None when they did not, where
        the entry's steps between the two say that its number stayed, and nothing is listed for an entry whose path never
        changed by then. Where a text was edited too, so that no comparison of the two listings tells it, the entry's own
        steps do (`_as_forked`)."""
        path, blob = origin.state
        timeline = entry.timeline
        point = origin.diff[2] if origin.diff[0] == "diff-tree" else None
        if not timeline.renamed_by(point):
            return None
        fork = self.history.fork(timeline.tip, origin.introduced)
        steps = [change.before for change in timeline.changes if change.before is not None
                 and (fork is None or timeline.position[change.commit] < fork)
                 and (point is None or timeline.position[change.commit] >= timeline.position[point])]
        steps = steps[::-1] + ([before for before, _ in timeline.extra if before is not None] if point is None else [])
        earlier = CommitTree(self.git, "introduced", origin.introduced).listed(owner.path)
        if earlier.get(path) == blob:
            return None
        if point is not None:
            later = CommitTree(self.git, "entered", point).listed(owner.path)
        else:
            later = self._beneath_tree(IndexTree, entry.timeline.tip).files(owner.path)
        none = "0" * len(blob)
        records = {name: ("M" if name in earlier and name in later else "D" if name in earlier else "A",
                          _REGULAR[0], _REGULAR[0], earlier.get(name, none), later.get(name, none))
                   for name in earlier.keys() | later.keys() if earlier.get(name) != later.get(name)}
        held = _changed_hands(records, path, owner.follows, self.history.forms)
        if held is None and steps and self._as_forked(entry, steps[0], path, origin.introduced, earlier):
            return steps[0][0], earlier[steps[0][0]]
        return None if held is None or path in earlier and held != next((name for name, _ in steps), None) \
            else (held, earlier[held])

    def _verdict(self, citation: Citation, attribution: str, entry: _Entry, origin: _Origin | None, sections: _Sections) -> Verdict:
        """`origin`: where the citing line's commit meets the entry's timeline (`_origin`), None for a line of the
        judged tree's own or one past the shallow boundary; `sections`, what the judgement knows of the judged tree."""
        address = citation.address
        if attribution.startswith(SHALLOW_MARK):
            boundary = attribution[len(SHALLOW_MARK):]
            return Verdict(citation, SHALLOW, diagnostic=Diagnostic(
                "E-RESOLVE-SHALLOW", citation.location,
                f"{address}: the citation's line was introduced before this clone's shallow boundary (commit "
                f"{boundary[:12]}), so its meaning cannot be known", "the full history", "a shallow clone",
                SHALLOW_NEXT, path=citation.path))
        now = entry.nodes.get(address)
        if attribution == TREE:
            return Verdict(citation, RESOLVES, now.title, now.title) if now is not None else Verdict(
                citation, OUTSIDE, uncommitted=True, absent=meaning.Absent("the line is the judged tree's own"))
        verified = attribution.startswith(BASELINE_MARK) and not self._uncovered
        if introducing(attribution) != attribution and self.state.in_history(citation.path):
            return Verdict(citation, OUTSIDE, absent=meaning.Absent("the floor of a history file is where its history starts"))
        whole = leftout.whole()
        if origin is not None and origin.entering:
            origin = self._entering(entry, origin, address)
        route = self._route(entry, introducing(attribution), origin, address, verified)
        if isinstance(route, meaning.Absent):
            return Verdict(citation, OUTSIDE, absent=route)
        steps, found = self._read_through(entry, route, address, sections)
        if isinstance(found, meaning.Absent):
            return Verdict(citation, OUTSIDE, absent=found)
        if isinstance(found, meaning.Asks):
            return self._told_nothing(citation, entry, route, steps, sections) if found.place is None \
                else self._asked(citation, entry, route, steps, found, origin, sections)
        answered = tuple((asked.address, self._nodes_of(entry, steps[asked.version])[asked.place].title)
                         for asked in (one.asked for one in found.answered) if asked.place is not None)
        if isinstance(found, meaning.Stands):
            stood = self._nodes_of(entry, steps[-1])[found.place]
            target, title, moved = stood.address, stood.title, found.moved
        else:
            target, title, moved = found.to, answered[-1][1], found.answered[-1].version
        written = self._node_at(steps[0], entry, address)
        cited = written.title if written is not None else title
        if target == address:
            return Verdict(citation, RESOLVES, cited, title, answered=answered)
        asked = next((one.asked for one in found.answered if one.version == moved), None)
        at = moved if asked is None else asked.version + 1
        label = steps[at].label
        step, under_way = self._step_name(label, origin), label == CHANGE and not (origin.made and origin.enters_by(label))
        moves = f"{'moves' if under_way else 'moved'} to {target}"
        another = sections.replaced(found, TREE) if isinstance(found, meaning.Left) else None
        if target == DROPPED_TARGET or another is not None:
            node = self._nodes_of(entry, steps[asked.version])[asked.place]
            lost = ("drops" if under_way else "dropped") if another is None else f"{moves}, which holds {_quote(another)} now"
            diagnostic = Diagnostic("E-CITE-DROPPED", citation.location,
                                    f"{address} cites {_quote(node.title)}, which {step} {lost}",
                                    f"a section that holds {_quote(node.title)}", "none" if another is None else _quote(another),
                                    "cite the address that now holds what you meant, or remove the citation",
                                    path=citation.path)
            return Verdict(citation, DROPPED, cited, node.title, None, diagnostic, asked.address, node.title,
                           broken_body=node.body, answered=answered)
        why = ", as the moves file records" if asked is not None else ""
        diagnostic = Diagnostic("E-CITE-STALE", citation.location,
                                f"{address} cites {_quote(cited)}, which {step} {moves}{why}", target, address, STALE_NEXT,
                                rewrites=(citation.rewritten(target, _follows(entry, steps, at, bool(found.answered))),), path=citation.path)
        stale = Verdict(citation, STALE, cited, title, target, diagnostic, answered=answered)
        return stale if whole() else _unsure(stale, entry)

    def _asked(self, citation: Citation, entry: _Entry, route: _Route, steps: Sequence[_Step], asked: meaning.Asks,
               origin: _Origin | None, sections: _Sections) -> Verdict:
        """`E-CITE-IDENTITY`: the step after `asked` does not tell where the section is, and no line of the moves file does; or no
        Address of the judged tree leads to it alone."""
        address, at, node = citation.address, asked.address, self._nodes_of(entry, steps[asked.version])[asked.place]
        first = self._node_at(steps[0], entry, address)
        cited = first.title if first is not None else node.title
        if asked.version + 1 == len(steps) and not node.address:
            return Verdict(citation, IDENTITY, cited, node.title, diagnostic=Diagnostic(
                "E-CITE-IDENTITY", citation.location, f"{address} cites {_quote(node.title)}, a heading with no label now, so no "
                "address leads to it", f"the label of {_quote(node.title)}", "none", "put back the label of "
                f"{title_in_next(node.title, 'the heading named above')}, or take this citation out", path=citation.path))
        if asked.version + 1 == len(steps):
            return Verdict(citation, IDENTITY, cited, node.title, diagnostic=Diagnostic(
                "E-CITE-IDENTITY", citation.location, f"{address} cites {_quote(node.title)}; two sections hold {at} "
                "now, so Tessera cannot tell them apart", f"one section at {at}", "two",
                f"repair the form at {place_in_next(sections.refused_form(entry))}, then check again: tessr check", path=citation.path))
        broke = steps[asked.version + 1]
        step, there = self._step_name(broke.label, origin), self._node_at(broke, entry, at)
        if there is not None:
            changed = [f"the title {_quote(there.title)}"] if there.title != node.title else []
            if there.body != node.body:
                changed.append("a different body")
            what = (f"{step} gives {at} {' and '.join(changed) or 'a section another section copies'}, so Tessera "
                    "cannot prove it is the same section")
            held = _quote(there.title)
        else:
            what = f"{step} removes it and no section is proven to be it"
            held = f"no section at {at}"
        now, namesakes = self._now(entry, at)
        choice = f"if the section moved: tessr fix renumber --plan {operand(at)}=<its new address>"
        if now is not None:
            choice += f"; if it is the same section renamed: tessr fix confirm --plan {operand(at)}"
        choice += "; if it was taken out: take this citation out"
        if namesakes:
            choice = f"{another_title(namesakes)} first; then, {choice}"
        diagnostic = Diagnostic("E-CITE-IDENTITY", citation.location, f"{address} cites {_quote(node.title)}; {what}",
                                _quote(node.title), held, choice, path=citation.path)
        written, entered, *_ = (*route.apart, *route.chain)
        off_chain = route.apart or route.introduced not in self.history.positions(entry.timeline.tip)
        apart = not asked.version and off_chain and written.page != entered.page
        return Verdict(citation, IDENTITY, cited, node.title, None, diagnostic, at, node.title,
                       now.title if now is not None else None, node.body, namesakes=namesakes,
                       copies=partial(self._copies, entry, route, address, sections),
                       question=(broke.label, broke.document, route.introduced if apart else ""))

    def _told_nothing(self, citation: Citation, entry: _Entry, route: _Route, steps: Sequence[_Step],
                      sections: _Sections) -> Verdict:
        """`E-CITE-HISTORY`: nothing tells the page that the line cites, for a line older than the readable boundary (ADR-6.2), or
        where no file is told to be the document, or two sections held its Address there."""
        address, cited = citation.address, operand(citation.address)
        now, namesakes = self._now(entry, address)
        choice = (f"if it meant {title_in_next(now.title, f'what {cited} holds there')}: tessr fix confirm {cited}; else cite "
                  "the section it meant" if now is not None else "cite the section it meant")
        if namesakes:
            choice = f"{another_title(namesakes)} first; then, {choice}"
        written, found = f"{address} was written at commit {route.introduced[:12]}", "a line older than the readable history"
        if steps[0].document is not None:
            message, found = f"{written}, where two sections held {address}, so nothing tells which one it meant", "two sections"
        else:
            held = self._node_at(steps[1], entry, address)
            holds = f"{address} holds {_quote(held.title)}" if held is not None else f"{address} holds no section"
            if route.boundary is None:
                message = f"{written}, where nothing tells which file was {entry.entry_id}; at {self._step_name(steps[1].label)}, {holds}"
                found = "no file known to be the document"
            elif route.boundary == TREE:
                message = f"{written}; this build reads no configuration older than your change; in your change, {holds}"
            else:
                which = (f"where the history Tessera follows for {entry.entry_id} starts" if route.starts
                         else "the oldest whose configuration this build reads")
                message = f"{written}, before commit {route.boundary[:12]}, {which}; at {route.boundary[:12]}, {holds}"
        diagnostic = Diagnostic("E-CITE-HISTORY", citation.location, message, "a citation whose meaning its history gives", found,
                                choice, path=citation.path)
        title, body = (now.title, now.body) if now is not None else (None, None)
        return Verdict(citation, HISTORY, title, None, None, diagnostic, address, title, title, body, namesakes=namesakes,
                       copies=partial(self._copies, entry, route, address, sections), question=(route.introduced,))

    def _now(self, entry: _Entry, address: str) -> tuple[NodeFacts | None, tuple[str, ...]]:
        """The section at `address` in the judged tree, None for none, and the Addresses of the others that have its title."""
        now = entry.nodes.get(address)
        if now is None:
            return None, ()
        page = self._page(entry, _Step(TREE, entry.tree_blob, entry.registry))
        title = next(section.title for section in page if section.address == address)
        return now, tuple(section.address for section in page if section.title == title and section.address != address)

    def _copies(self, entry: _Entry, route: _Route, address: str, sections: _Sections, line: SectionMove | Confirmation) -> int:
        """How many times `line` is added to the judged tree's moves file to answer what the Citation of `address` asks."""
        _, versions = self._answered(entry, route, address, sections)
        answer = self._answer(line)
        return meaning.copies(versions, meaning.follow(versions, address).version, answer) - versions[-1].answers.count(answer)

    def _route(self, entry: _Entry, introduced: str, origin: _Origin, address: str, verified: bool = False
               ) -> _Route | meaning.Absent:
        """The versions between the commit `introduced`, which wrote a line that cites `address`, and the judged tree, the first of
        them not told where nothing tells which file was the Entry's page; `Absent` where that did not stand there."""
        tip, history = entry.timeline.tip, self.history
        boundary = history.readable_boundary(tip) if tip is not None and not verified else None
        if boundary is not None and (boundary == TREE or history.before(tip, boundary, introduced)) \
                and not history.readable(tip, introduced):
            return self._route_past(entry, introduced, boundary, address)
        state, after, owner = self._start(entry, origin, address)
        if state is not None:
            reader = self._reader(owner, self._declared_by(entry, introduced))
            return self._chained(entry, introduced, (introduced, state[1], owner, reader), after, verified=verified)
        page, owner = self._stood(entry, introduced)
        if page == _NO_PAGE or not origin.steps:
            return meaning.Absent(f"{introduced[:12]} holds no page of {entry.entry_id}")
        written = _Step(introduced, None if page == _NOT_TOLD else page[1], self._reader(owner, self._declared_by(entry, introduced)))
        (label, state, owner), *after = origin.steps
        reader = owner if label == CHANGE else self._reader(owner, self._declared_by(entry, label))
        return self._chained(entry, introduced, (label, state[1], owner, reader), after, apart=(written,), verified=verified)

    def _route_past(self, entry: _Entry, introduced: str, boundary: str, address: str) -> _Route:
        """The versions of a line older than `boundary`, its readable boundary (ADR-6.2): nothing tells the page where it was
        written, since that would be read in a configuration this build does not read. The boundary is a commit of the Entry's
        chain, read at the Entry's file on the chain there: when the chain starts after the readable boundary (a move and an edit
        relinked in one step, say), it is the chain's oldest step."""
        untold, starts, changes = (_Step(introduced, None, entry.registry),), False, entry.timeline.changes
        if boundary != TREE:
            if entry.timeline.state_at(boundary) is None and changes and changes[-1].before is None:
                boundary, starts = changes[-1].commit, True
            chain = self._chain_from(entry, boundary, address)
            if chain is not None:
                return self._chained(entry, introduced, *chain, apart=untold, boundary=boundary, starts=starts)
        judged = _Step(CHANGE if entry.timeline.extra else entry.timeline.tip, entry.tree_blob, entry.registry)
        return _Route(introduced, untold, (judged,), boundary=boundary)

    def _chain_from(self, entry: _Entry, commit: str, address: str
                    ) -> tuple[tuple[str, str, Registry, Registry], list[tuple[str, tuple[str, str], Registry]]] | None:
        """What the versions of the Entry's page are read from (`_chained`), from `commit`, one of its chain; None where it holds
        no page."""
        state, after, owner = self._start(entry, self._origin(entry, commit, ()), address)
        return None if state is None else (
            (commit, state[1], owner, self._reader(owner, self._declared_by(entry, commit))), after)

    def _chained(self, entry: _Entry, introduced: str, origin: tuple[str, str, Registry, Registry],
                 after: Sequence[tuple[str, tuple[str, str], Registry]], apart: tuple[_Step, ...] = (), **how: Any) -> _Route:
        """The route from the document `origin` names, through the steps `after` it, read once for every Citation of the Entry that
        one commit introduced and one step brings."""
        slot = (introduced, *origin[:2], after[0][0] if after else "", *apart, *how.values())
        if slot not in entry.routes:
            entry.routes[slot] = _Route(introduced, apart, self._steps_from(entry, origin, after), origin, tuple(after), **how)
        return entry.routes[slot]

    # -- what the versions say (`meaning`)

    def _read_through(self, entry: _Entry, route: _Route, address: str, sections: _Sections
                      ) -> tuple[Sequence[_Step], meaning.Stands | meaning.Asks | meaning.Left | meaning.Absent]:
        """What a Citation of `address` means at the end of `route`, and the versions that say it. The moves files of older versions
        are read only where a title does not tell and the last one holds a line for it."""
        steps, found = self._by_titles(entry, route, address)
        if not isinstance(found, meaning.Asks) or found.version + 1 == len(steps):
            return steps, found
        held = self._answers_in(entry, route.chain[-1] if entry.timeline.extra else _Step(entry.timeline.tip, None, entry.registry),
                                True, sections)
        asked = None if found.place is None else self._page(entry, steps[found.version])[found.place].title
        if not any(line.address == found.address and (line.title == asked if asked is not None
                                                      else (line.to, line.now) == (address, line.title)) for line in held):
            return steps, found
        steps, versions = self._answered(entry, route, address, sections)
        return steps, meaning.follow(versions, address)

    def _by_titles(self, entry: _Entry, route: _Route, address: str
                   ) -> tuple[Sequence[_Step], meaning.Stands | meaning.Asks | meaning.Absent]:
        """What the titles alone tell, no line read: recorded by the texts and the forms of the versions, and read again once a
        Provisional id that a title writes is granted."""
        steps = route.pages
        if steps[0].document is None:
            return steps, meaning.Asks(0, None, address)
        key = {"entry": entry.entry_id, "address": address, "versions": route.digest}
        cached = self.index.get("lineage", key)
        if cached is not None and Granted(self._finals, self.state.as_declared).holds(cached["seen"]):
            return steps, _recorded(cached["found"])
        whole = leftout.whole()
        read = self._readable(entry, steps)
        found = meaning.follow(self._versions(entry, read), address)
        if whole():
            seen = {token: final for step in read for token, final in self._read_page(entry, step)[1].items()}
            self.index.put("lineage", key, {"found": _record(found), "seen": seen})
        return read, found

    def _answered(self, entry: _Entry, route: _Route, address: str, sections: _Sections) -> tuple[Sequence[_Step], list[meaning.Version]]:
        """Every version of `route`, those that change the moves file alone among them, each with the lines it holds and, at a merge,
        whether an answer counts there."""
        chain = route.chain if route.origin is None else self._steps_from(entry, route.origin, route.after, moves=True)
        steps = self._readable(entry, (*route.apart, *chain))
        versions = self._versions(entry, steps)
        merged = [(), *(self._parents(entry, step, sections) for step in steps[1:])]
        on_chain = self.history.positions(entry.timeline.tip)
        self._read_at_commits([_moves_of(parent) for parents in merged for parent in parents if parent not in on_chain])
        return steps, [replace(version, answers=self._answers_in(entry, step, place + 1 == len(steps), sections),
                               vouched=partial(self._vouched, entry, step, parents, route, address, sections) if parents else None,
                               beneath=[self._answers_in(entry, _Step(parent, None, entry.registry), False, sections)
                                        for parent in parents])
                       for place, (step, version, parents) in enumerate(zip(steps, versions, merged))]

    def _readable(self, entry: _Entry, steps: Iterable[_Step]) -> list[_Step]:
        """`steps` less the later versions a reader fails on: such a one is no version, and the next is compared with the one before.
        The first is where the line was written: where it is not read, nothing is answered (ADR-40.2.5)."""
        out: list[_Step] = []
        for step in steps:
            with leftout.passing() if out else contextlib.nullcontext():
                if step.document is not None:
                    self._read_page(entry, step)
                out.append(step)
        return out

    def _versions(self, entry: _Entry, steps: Sequence[_Step]) -> list[meaning.Version]:
        return [self._version(entry, step, steps[max(place - 1, 0):place + 2]) for place, step in enumerate(steps)]

    def _version(self, entry: _Entry, step: _Step, beside: Iterable[_Step]) -> meaning.Version:
        """The version that `step` makes, its titles under the form of each of `beside` that declares another one."""
        if step.document is None:
            return meaning.Version(meaning.Untold())
        others = {other.form: other for other in beside if other.document is not None}
        return meaning.Version(self._page(entry, step), form=step.form, titles={
            form: self._titles_beside(entry, step, other.reader) for form, other in others.items() if form != step.form})

    def _nodes_of(self, entry: _Entry, step: _Step) -> list[NodeFacts]:
        return _NO_NODES if step.document in _NO_TEXT else self.read_facts(step.document, entry.entry_id, step.reader) or _NO_NODES

    def _page(self, entry: _Entry, step: _Step) -> meaning.Page:
        return self._read_page(entry, step)[0]

    def _read_page(self, entry: _Entry, step: _Step) -> tuple[meaning.Page, dict[str, str | None]]:
        """The sections of a version, each title as a step compares it, and what each Provisional id among them was read as."""
        slot = self._facts_slot(step.document, entry.entry_id, step.reader)
        if slot not in self._pages:
            granted = Granted(self._finals, self.state.as_declared)
            self._pages[slot] = tuple(meaning.Section(node.address, _unlabelled(granted(node.identity)), node.body)
                                      for node in self._nodes_of(entry, step)), granted.seen
        return self._pages[slot]

    def _titles_beside(self, entry: _Entry, step: _Step, other: Registry) -> tuple[str, ...]:
        """The titles of a version without what its own form or that of `other`, a neighbour's, reads as a label."""
        titles = tuple(section.title for section in self._page(entry, step))
        with leftout.passing():
            read = replace(step, reader=replace(step.reader, form=other.form, slugs=other.slugs))
            there = {node.start: section.title for node, section in zip(self._nodes_of(entry, read), self._page(entry, read))}
            return tuple(min(title, there.get(node.start, title), key=len)
                         for node, title in zip(self._nodes_of(entry, step), titles))
        return titles

    @cached_property
    def _granted_ids(self) -> dict[str, str]:
        return drafts.granted_all(self.state, self.heads)

    def _finals(self) -> dict[str, str]:
        return self._granted_ids

    # -- the answers

    def _compared(self, title: str) -> str:
        """A title as the rule compares it, as a section's is."""
        return _unlabelled(Granted(self._finals, self.state.as_declared)(_masked(title)))

    def _answer(self, line: SectionMove | Confirmation) -> meaning.Answer:
        """A line of the moves file as the rule reads it."""
        compared = self._compared
        if isinstance(line, Confirmation):
            return meaning.Answer(line.address, compared(line.source_title), line.address, compared(line.target_title),
                                  line.source_body)
        return meaning.Answer(line.source, compared(line.source_title), line.target, compared(line.target_title),
                              line.source_body or "")

    def _answers_in(self, entry: _Entry, step: _Step, last: bool, sections: _Sections) -> tuple[meaning.Answer, ...]:
        """The lines that the moves file of a version holds for the sections of `entry`: the judged tree's for the `last` step of
        your change, the index's for one before it."""
        if step.label == CHANGE:
            tree = sections.tree if last else self._beneath_tree(IndexTree, sections.tree.commit)
            data = tree.read(moving.MOVES_FILE)
        else:
            data = self._moves_at(entry.timeline.tip, step.label)
        if data not in self._answers:
            found: dict[str, list[meaning.Answer]] = {}
            for line in self._stated(moving.parse(data).reading(self.state.as_declared).through(self._finals).answers, sections.tree):
                answer = self._answer(line)
                found.setdefault(answer.address.partition(".")[0], []).append(answer)
            self._answers[data] = {entry_id: tuple(lines) for entry_id, lines in found.items()}
        return self._answers[data].get(entry.entry_id, ())

    def _moves_at(self, tip: str, commit: str) -> bytes | None:
        """The moves file of `commit`, read on `tip`'s chain for one of its commits."""
        if commit in self.history.positions(tip):
            blob = self.history.moves_at(tip, commit)
            return None if blob is None else self.texts([blob])[blob]
        spec = _moves_of(commit)
        self._read_at_commits([spec])
        return None if self._at_commit[spec] is None else self._at_commit[spec][1]

    def _stated(self, lines: tuple[SectionMove | Confirmation, ...], tree: Tree) -> list[SectionMove | Confirmation]:
        """`lines` less each whose target names a draft that no Ledger granted and `tree` does not state: it leads nowhere there
        (ADR-6.2)."""
        drafted = {line.target.split(".", 1)[0] for line in lines if isinstance(line, SectionMove)
                   and grammar.provisional_prefix(line.target.split(".", 1)[0]) is not None}
        unstated = drafted - {draft.entry_id for draft in drafts.stated(self.state, tree, self.index.rows)} if drafted else drafted
        return [line for line in lines if isinstance(line, Confirmation) or line.target.split(".", 1)[0] not in unstated]

    def _parents(self, entry: _Entry, step: _Step, sections: _Sections) -> tuple[str, ...]:
        """The parents of the merge that `step` is, none for no merge."""
        parents = (sections.tree.commit, *self._merging) if step.label == CHANGE \
            else self.history.parents(entry.timeline.tip, step.label)
        return parents if len(parents) > 1 else ()

    def _vouched(self, entry: _Entry, step: _Step, parents: tuple[str, ...], route: _Route, address: str, sections: _Sections
                 ) -> bool:
        """Whether an answer that a branch gave counts at the merge of `parents` that `step` is (`meaning.vouched`)."""
        read = []
        for parent in parents:
            if self.history.descends_from(route.introduced, parent, entry.timeline.tip):
                there = sections.entry(entry.entry_id, parent)
                page = None if there is None else self._page(there, _Step(parent, there.tree_blob, there.registry))
                read.append((page, partial(self._asks, there, route, address, sections)))
        return meaning.vouched(self._page(entry, step), read)

    def _asks(self, there: _Entry | None, route: _Route, address: str, sections: _Sections) -> bool:
        """Whether the Citation read through `route` is asked about in the parent of a merge where the Entry is `there`: always where
        its number leads to no page."""
        if there is None:
            return True
        origin = sections.origin(there, route.introduced, there.timeline.tip)
        own = self._route(there, route.introduced, origin, address, route.verified)
        return isinstance(own, meaning.Absent) or isinstance(self._read_through(there, own, address, sections)[1], meaning.Asks)

    def _node_at(self, step: _Step, entry: _Entry, address: str) -> NodeFacts | None:
        if step.document is None:
            return None
        facts = self._nodes_of(entry, step)
        if id(facts) not in self._by_address:
            self._by_address[id(facts)] = (facts, {fact.address: fact for fact in held_once(facts)})
        return self._by_address[id(facts)][1].get(address)

    def _declared_by(self, entry: _Entry, commit: str) -> dict[str, Registry] | None:
        """The registries `commit` declares: read on the tip's chain for one of its commits, else at the commit."""
        tip = entry.timeline.tip
        if tip is not None and commit in self.history.positions(tip):
            return self.history.declared_at(tip, commit)
        return self._registries_at(commit)

    def _registries_at(self, commit: str) -> dict[str, Registry] | None:
        """`registries_at(commit)`, kept for this judgement (`_configured`)."""
        self._configure([commit])
        return self._configured[commit]

    def _configure(self, commits: Iterable[str]) -> None:
        """What each of `commits` declares kept in `_configured`, those not kept yet read in one batch."""
        if missing := sorted(set(commits) - self._configured.keys()):
            self._configured.update(registries_at_many(self.git, missing, self.history.formats))

    @staticmethod
    def _reader(registry: Registry, declared: dict[str, Registry] | None) -> Registry:
        """`registry` read in the Document form `declared` gives it, its slug policy included (ADR-6.2: each commit is
        read in the form it declares), when that declaration, the same Registry by its key whatever prefix it holds,
        keeps its storage; else `registry` itself, whose own declaration, or a relocation's former one
        (`Timeline.owners`), reads the commits it does not. A heading row is still
        found by `registry`'s Row form, the form whose key its document id names (`row_id`): the entry's timeline
        follows the row under that key, so a row a Row form re-keys, its heading line and body unchanged, is the same
        row in every commit, and a Row form alone changes no node (ADR-8.2)."""
        found = declared.get(registry.key) if declared is not None else None
        if found is None or relocated(found, registry):
            return registry
        if (found.form, found.slugs) == (registry.form, registry.slugs):
            return registry
        return replace(registry, form=found.form, slugs=found.slugs)

    def _steps_from(self, entry: _Entry, origin: tuple[str, str, Registry, Registry],
                    steps: Sequence[tuple[str, tuple[str, str], Registry]], moves: bool = False) -> tuple[_Step, ...]:
        """The versions of the Entry's page from `origin`, the commit it is first read in, its document id there, the declaration that
        document id is read under (`_start`) and that declaration in the form the commit declares: that one, then the state after
        each of `steps`, a commit's in the form that commit declares (ADR-6.2, ADR-8.2), a step of your change in the judged
        tree's; and, between them, each commit of the tip's chain that changes the configuration, or, with `moves`, the moves
        file, with the document id it leaves unchanged. A commit tree judged in a form its tip does not declare ends with the
        tip read in the judged form."""
        introduced, document, owner, reader = origin
        tip = entry.timeline.tip
        chain = self.history.first_parent(tip) if tip is not None else ()
        positions = self.history.positions(tip) if tip is not None else {}
        between = set(self.history.configured(tip)) if tip is not None else set()
        if moves and tip is not None:
            between |= {positions[commit] for commit in self.history.log(tip, (moving.MOVES_FILE,)).commits}
        marks = sorted(between, reverse=True)
        last = positions.get(introduced)
        out = [_Step(introduced, document, reader)]

        def unchanged(newer: int) -> None:
            for position in marks:
                if newer < position < last:
                    commit = chain[position]
                    out.append(_Step(commit, document, self._reader(owner, self.history.declared_at(tip, commit))))

        for label, after, after_owner in steps:
            if label == CHANGE:
                if last is not None:
                    unchanged(-1)
                    last = None
                out.append(_Step(CHANGE, after[1], after_owner))
            else:
                where = positions[label]
                if last is not None:
                    unchanged(where)
                out.append(_Step(label, after[1], self._reader(after_owner, self.history.declared_at(tip, label))))
                last = where
            document, owner = after[1], after_owner
        if last is not None:
            unchanged(-1)
        judged = entry.registry
        if tip is not None and not entry.timeline.extra and _form_tag(out[-1].reader) != _form_tag(judged):
            out.append(_Step(tip, entry.tree_blob, judged))
        return tuple(out)

    def _step_name(self, label: str, origin: _Origin | None = None) -> str:
        """A step as a message names it: a commit by its id and author; the judged tree's own step `your change`, or
        during a merge `your merge of <MERGE_HEAD sha12>`, since the merge makes it (ADR-6.2, RUL-167.2); the step an
        old line of `origin` enters by, the rewrite that made it (`_Origin.entering`)."""
        if origin is not None and origin.enters_by(label):
            return origin.entering
        if label == CHANGE:
            return f"your merge of {self._merging[0][:12]}" if self._merging else "your change"
        return f"commit {label[:12]} ({self.history.author(label)})"


@dataclass(frozen=True)
class _Gone:
    """A section that no proof leads to any more: the step that lost it, its Address before that step, and the one that a line of
    the moves file gives it, where another section stands."""

    step: str
    address: str
    astray: str | None = None


@dataclass(frozen=True)
class _Leads:
    """Where the section an Address named at a credit is in the version `at` (`pending.Leads`)."""

    sections: "_Sections"
    at: str

    def __call__(self, address: str, credit: str) -> str | None:
        led = self.sections.led(address, credit, self.at)
        return led if isinstance(led, str) else None

    def holds(self, address: str) -> bool:
        return self.sections.title(address, self.at) is not None

    def enters(self, address: str, credit: str) -> bool:
        return self.sections.introduced(address, credit, self.at) == self.at

    def gone(self, address: str, credit: str) -> object:
        """Its Entry and the title it had where it was cited: the step that took it out is another one on each side of a
        merge."""
        led = self.sections.led(address, credit, self.at)
        if isinstance(led, _Gone) and (title := self.sections.title(address, introducing(credit))) is not None:
            return pending.entry_of(address), title
        return led


class _Sections:
    """Where the sections a line cites are, in the judged tree (`TREE`) and in each older version `pending` reads: what one
    judgement knows, asked by a credit, the commit that wrote the line in the words of `Attributor`."""

    def __init__(self, judge_: CitationJudge, tree: Tree, judgements: dict[str, Judgement], entries: dict[str, _Entry],
                 attributors: dict[str | None, Attributor],
                 merging: tuple[str, ...], committed: Collection[str] = (), floored: bool = True) -> None:
        """`committed`: files that `HEAD` holds beneath the judged tree, those known already. `floored`: whether a line is attributed under the floor of the Registry it cites (`CitationJudge.floor`)."""
        self.floored, self.committed = floored, committed
        self.judge, self.tree, self.judgements, self.merging = judge_, tree, judgements, merging
        self.uncommitted = TREE
        self._judged = entries
        self._entries: dict[tuple[str, str], _Entry | None] = {}
        self._attributors = attributors
        self._leads: dict[tuple[str, str, str], str | _Gone | pending.Unread] = {}
        self._hidden: set[tuple[str, str, str]] = set()
        self.unknown = 0
        self._floors: dict[str, str | None] = {}
        self._decided: dict[frozenset[str], str] = {}
        self._renamed: dict[str, dict[str, str]] = {}
        self._there: dict[tuple[str, str], bool] = {}
        self.neighbours = neighbours.Neighbours(judge_.git, judge_.index, (tree.commit, *merging), judge_.history.listing_of,
                                                REGISTRIES_FILE, judge_.shallow.digest, judge_.texts, self._reformed, self._held)

    # -- files

    def beneath(self, commit: str) -> Tree:
        return self.judge._beneath_tree(CommitTree if commit == self.tree.commit else PastTree, commit)

    def texts(self, blobs: list[str]) -> dict[str, bytes]:
        return self.judge.texts(blobs)

    def named(self, path: str, commit: str) -> str:
        """The name `commit`, one beneath the judged tree, knows the file `path` by: another where the judged tree renames
        the whole file, as git finds a rename between two commits, or holds the document of a draft file there (ADR-2.2)."""
        if self.tree.kind == "commit":
            return path
        if (commit, path) not in self._there:
            self._there[(commit, path)] = commit == self.tree.commit and path in self.committed \
                or self.beneath(commit).read(path) is not None
        if self._there[(commit, path)]:
            return path
        holders = [other for other in (self.tree.commit, *self.merging) if other != commit
                   and self.beneath(other).read(path) is not None] if self.merging else []
        if holders and (former := self.graph(path).former(holders, commit)) is not None:
            return former
        for key, registry in self.judge.state.registries.items():
            final = next((entry.entry_id for entry in self.judgements[key].entries.values() if entry.path == path), None) \
                if registry.contains(path) else None
            if final is not None and (drafted := next((name for name in self.judge.history.listing(commit, registry.path)
                                                       if self._final(registry.draft_of(name) or "") == final), None)) is not None:
                return drafted
        if commit == self.tree.commit and not all(one.taken_out for one in self._attributors.values()):
            return path
        if commit not in self._renamed:
            cached = ["--cached"] if self.tree.kind == "index" else []
            fields = self.judge.git.check("diff-index", *cached, *pending.RENAMES, commit).stdout.split(b"\0")
            names = [name.decode("utf-8", "surrogateescape") for name in fields]
            self._renamed[commit] = {names[at + 2]: names[at + 1] for at in range(0, len(names) - 2, 3)}
        return self._renamed[commit].get(path, path)

    def graph(self, path: str) -> neighbours.Graph:
        return self.neighbours.graph(path)

    def tokens(self, path: str, oid: str, data: Callable[[], bytes]) -> tuple[list[Citation], dict[int, int]]:
        """The Citations of a version of a file, each of a draft that a Ledger granted read as its final id's (ADR-2.2)."""
        with leftout.refusing(path, data(), partial(self.judge.holding, oid, path)):
            tokens, lines = tokens_of(self.judge.index, self.judge.state, path, oid, data)
        return [replace(token, address=self._final(token.address)) if grammar.provisional_prefix(token.address.split(".", 1)[0])
                is not None else token for token in tokens], lines

    def _final(self, address: str) -> str:
        draft, dot, segments = address.partition(".")
        return self.judge._granted_ids.get(self.judge.state.as_declared(draft), draft) + dot + segments

    def kept(self, kind: str, commit: str, path: str, shape: pending.Shape, addresses: Iterable[str]) -> pending.Kept:
        return pending.Kept(self.judge.index, kind, {
            "commit": commit, "path": path, "shape": hashlib.sha256(canonical_json(list(shape))).hexdigest(),
            "by": self._decides(frozenset(address.split("-", 1)[0] for address in addresses))})

    def _decides(self, prefixes: frozenset[str]) -> str:
        """What the credit of a line that cites `prefixes` depends on beside its commit: the declarations, the floors, the
        moves file's lines, those that take a cited Entry to a name included, the Ledgers of the Registries cited with the
        numbers given on a branch that has not landed, and what every Ledger granted a Provisional id."""
        if prefixes not in self._decided:
            judge_, state = self.judge, self.judge.state
            cited = {self.judge.prefixes[prefix].key for prefix in {
                state.as_declared(f"{prefix}-1").split("-", 1)[0] for prefix in prefixes} & judge_.prefixes.keys()}
            floors = []
            for prefix in sorted(prefixes):
                floor = self._floor(f"{prefix}-1")
                bound = judge_._bound(self.tree, floor) if floor not in (None, TREE) else None
                floors.append([prefix, floor, bound is not None and bound.adopted])
            self._decided[prefixes] = hashlib.sha256(canonical_json([
                floors, [_declaration(registry) for _, registry in sorted(state.registries.items())], state.slugs, state.scope,
                state.relaxed(), judge_.shallow.digest, hashlib.sha256(self.tree.read(moving.MOVES_FILE) or b"").hexdigest(),
                sorted(drafts.granted_all(state, judge_.heads).items()),
                [[_ledger(judge_.heads.get(key)), sorted(self.judgements[key].elsewhere)] for key in sorted(cited)],
                sorted([entry_id, to] for _, entry_id, to in judge_._relink_lines(self.tree)
                       if any(state.registries[key].id_number(entry_id) is not None for key in cited))])).hexdigest()
        return self._decided[prefixes]

    # -- credits

    def _floor(self, address: str) -> str | None:
        if not self.floored:
            return None
        prefix = address.split("-", 1)[0]
        if prefix not in self._floors:
            self._floors[prefix] = self.judge._floor_of(
                self.tree, Citation("", 0, 0, 0, self.judge.state.as_declared(address)))
        return self._floors[prefix]

    def blamed(self, commit: str, path: str, lines: list[tuple[int, tuple[str, ...]]]) -> list[tuple[str, ...]]:
        """The credit blame gives each Address of `lines` of `path` in `commit`, each its git line and Addresses."""
        numbers = sorted({number for number, _ in lines})
        slot = "head" if commit == self.tree.commit else "merged"
        found: dict[str | None, dict[int, str]] = {TREE: dict.fromkeys(numbers, TREE)}
        for floor in {self._floor(address) for _, addresses in lines for address in addresses} - {TREE}:
            if floor not in self._attributors:
                self._attributors[floor] = Attributor(
                    self.judge.git, self.judge.index, self.judge.state.prefixes(), self.judge.shallow,
                    self.judge._bound(self.tree, floor), self.judge.history.descends_from)
            found[floor] = self._attributors[floor].at_commit(commit, {path: numbers}, slot)[path]
        return [tuple(found[self._floor(address)][number] for address in addresses) for number, addresses in lines]

    def behind(self, commit: str, address: str) -> bool:
        """Whether `commit` stands at or behind the floor of `address`, or at the shallow boundary."""
        floor = self._floor(address)
        return commit in self.judge.shallow.commits or floor == TREE or floor is not None and self.judge.history.behind(
            commit, floor, self.tree.commit)

    def within(self, credit: str, commit: str) -> bool:
        """Whether `commit` holds the commit that `credit` names."""
        return _is_commit(credit) and self.neighbours.written.behind(introducing(credit), commit)

    def wrote(self, commit: str, address: str, held: Callable[[str], bool]) -> str:
        """The credit of `address` on a line `commit` wrote, as `Attributor.read` gives it: its floor for a commit behind it
        where the floor's own file holds the line (`held`)."""
        floor = self._floor(address)
        if floor == TREE:
            return TREE
        if commit in self.judge.shallow.commits:
            return SHALLOW_MARK + commit
        if floor is not None and self.judge.history.behind(commit, floor, self.tree.commit) and held(floor):
            return self.judge._bound(self.tree, floor).mark + floor
        return commit

    def introduced(self, address: str, credit: str, at: str) -> str:
        """`credit`; under an adoption commit (ADR-6.2), that commit or the one that brought the line into the first-parent
        history of `at` for a line written before the adoption (`Attributor._entered`)."""
        floor = self._floor(address)
        if floor in (None, TREE) or not _is_commit(credit) or introducing(credit) != credit:
            return TREE if floor == TREE else credit
        bound, history = self.judge._bound(self.tree, floor), self.judge.history
        tip = self.tree.commit if at == TREE else at
        if not bound.adopted or history.descends_from(floor, credit, tip):
            return credit
        point = history.entry_point(tip, credit)
        if point is None:
            return TREE if at == TREE and self.merging else credit
        return bound.mark + floor if history.behind(point, floor, self.tree.commit) else point

    # -- sections

    def leads(self, at: str) -> pending.Leads:
        return _Leads(self, at)

    def led(self, address: str, credit: str, at: str) -> str | _Gone | pending.Unread:
        slot = (address, credit, at)
        if slot not in self._leads:
            self._leads[slot] = pending.Unread(credit, address)
            self._hidden.add(slot)
            with leftout.passing():
                self._leads[slot] = self._lead(address, credit, at) or self._leads[slot]
                self._hidden.remove(slot)
        self.unknown += slot in self._hidden
        return self._leads[slot]

    def _lead(self, address: str, credit: str, at: str) -> "str | _Gone | None":
        credit = self.introduced(address, credit, at)
        if credit == TREE or credit == at:
            return address
        if not _is_commit(credit):
            return None
        address, commit = self.judge.state.as_declared(address), introducing(credit)
        parsed = grammar.parse(address)
        if parsed is None or commit != credit and at != TREE and not self.within(credit, at):
            return address  # a side that parted before an adoption: nothing written there is counted from it
        entry = self.entry(parsed.entry_id, at)
        if entry is None or not self._read(entry, commit):
            return None
        route = self.judge._route(entry, commit, self.origin(entry, credit, at), address)
        if isinstance(route, meaning.Absent):
            return None
        steps, found = self.judge._read_through(entry, route, address, self)
        match found:
            case meaning.Absent():
                return None
            case meaning.Stands():
                return self.judge._nodes_of(entry, steps[-1])[found.place].address
            case meaning.Left(to) if to != DROPPED_TARGET and self.replaced(found, at) is None:
                return to
        asked, astray = (found.answered[-1].asked, found.to) if isinstance(found, meaning.Left) else (found, None)
        return _Gone(steps[min(asked.version + 1, len(steps) - 1)].label, asked.address, astray)

    def replaced(self, left: meaning.Left, at: str) -> str | None:
        """The title of the section that stands, in the version `at`, where a line of the moves file says that another one went."""
        title = self.title(left.to, at) if "." in left.to else None
        return None if title is None or self.judge._compared(title) == left.title else title

    def lost(self, address: str, credit: str, now: str) -> bool:
        """Whether the section that `address` named at `credit` stood in `HEAD` and is not told now, and `now`, of its Entry, does not
        hold its title and its text, or is where a line of the moves file says that it went."""
        led = self.led(address, credit, self.uncommitted)
        if not isinstance(led, _Gone) or led.astray == now:
            return isinstance(led, _Gone)
        stood = self.led(address, credit, self.tree.commit)
        return isinstance(stood, str) and pending.entry_of(address) == pending.entry_of(now) and (
            self._title_and_text(stood, self.tree.commit) != self._title_and_text(now, self.uncommitted))

    def _title_and_text(self, address: str, at: str) -> tuple[str, str] | None:
        """The title and the text of the section at `address` in the version `at`, as the rule compares them."""
        entry, address = self.entry(pending.entry_of(address), at), self.judge.state.as_declared(address)
        node = None if entry is None else entry.nodes.get(address)
        return None if node is None else (self.judge._compared(node.title), node.body)

    # -- neighbours

    @staticmethod
    def files(entry: _Entry) -> frozenset[str]:
        """The paths of the document of `entry`, along its timeline."""
        states = [state for change in entry.timeline.changes for state in (change.before, change.after)]
        return frozenset(state[0] for state in (*states, entry.timeline.tip_state) if state is not None)

    def stood(self, path: str, shape: pending.Shape, address: str, credit: str, at: str) -> bool:
        """Whether a credit of blame in the version `at` is the row's own, never its neighbour's (`neighbours`)."""
        credit = self.introduced(address, credit, at)
        if not _is_commit(credit):
            return True
        address = self.judge.state.as_declared(address)
        entry = self.entry(pending.entry_of(address), at)
        return entry is None or not self.neighbours.can_be(neighbours.Row(
            path, neighbours.shape_between(shape), address, introducing(credit), self.files(entry)))

    def _reformed(self, address: str, commits: set[str]) -> bool:
        entry = self.entry(pending.entry_of(address), TREE)
        if entry is None or not commits:
            return False
        self.judge._configure(commits)
        readers = [self.judge._reader(entry.registry, self.judge._configured[commit]) for commit in commits]
        return len({form_key(reader.form, reader.slugs, row=reader.is_file) for reader in (entry.registry, *readers)}) > 1

    def _held(self, row: neighbours.Row, blobs: set[tuple[str, str]], commits: set[str]
              ) -> list[dict[str, str]]:
        cited = pending.entry_of(row.address)
        entry = self.entry(cited, TREE) or self.entry(cited, self.tree.commit)
        if entry is None:
            return []
        entry_id = entry.entry_id
        owners = [owner for owner in (*entry.timeline.owners, entry.registry) if owner is not None]
        out, kept = [], set(self.judge._bytes)
        by_owner: dict[Registry, list[str]] = {}
        for path, blob in sorted(blobs):
            owner = next((owner for owner in owners if path == owner.path or path.startswith(f"{owner.path}/")), entry.registry)
            by_owner.setdefault(owner, []).append(blob)
        for owner, held in by_owner.items():
            readers = {form_key(reader.form, reader.slugs, row=reader.is_file): reader for reader in (
                self.judge._reader(owner, self.judge._declared_by(entry, commit)) for commit in sorted(commits))}
            if not owner.is_file:
                for reader in readers.values():
                    out += self.judge.titles(held, entry_id, reader)
                continue
            for blob in held:
                with leftout.passing():
                    key = self.judge._row_key(blob, owner, split_row_id(entry.tree_blob)[1], entry.registry.id_number(entry_id))
                    out += [{fact.address: fact.title for fact in held_once(self.judge.read_facts(row_id(blob, key), entry_id, reader) or [])}
                            for reader in readers.values() if key is not None]
                if blob not in kept:
                    self.judge._bytes.pop(blob, None)
        return out

    def refused_form(self, entry: _Entry) -> str:
        """Where the form of `entry`'s page in the judged tree is refused: `<path>:<line>:<column>`."""
        current = self.judgements[entry.registry.key].entries[entry.relinked.number]
        with leftout.of(self.tree):
            table = self.judge.index.entry_addresses(entry.registry, current.path, self.tree.read(current.path), entry.entry_id,
                                                     current.key)
        first = table["errors"][0]
        return f"{current.path}:{first['line']}:{first['column']}"

    def _read(self, entry: _Entry, commit: str) -> bool:
        """Whether this build reads the configuration of `commit`, in which a line's meaning is read."""
        tip, history = entry.timeline.tip, self.judge.history
        boundary = history.readable_boundary(tip)
        return boundary is None or boundary != TREE and not history.before(tip, boundary, commit) \
            or history.readable(tip, commit)

    def origin(self, entry: _Entry, credit: str, at: str) -> _Origin:
        origin = self.judge._origin(entry, introducing(credit), self.merging if at == TREE else ())
        if origin.at is not None:
            self.judge._read_at_commits([origin.at])
        return origin

    def title(self, address: str, at: str) -> str | None:
        """The title of the section at `address` in the version `at`, None where it holds none."""
        address = self.judge.state.as_declared(address)
        entry = self.entry(pending.entry_of(address), at)
        found = None if entry is None else entry.nodes.get(address)
        return None if found is None else found.title

    def step(self, commit: str) -> str:
        return self.judge._step_name(commit)

    def since(self, address: str) -> str:
        """The newest commit that gave `address` the title it has in the judged tree's history."""
        address = self.judge.state.as_declared(address)
        entry = self.entry(pending.entry_of(address), TREE)
        for change, owner in zip(entry.timeline.changes, entry.timeline.owners) if entry is not None else ():
            with leftout.passing():
                before, after = (None if state is None else self.judge._node_at(_Step(change.commit, state[1], owner), entry, address)
                                 for state in (change.before, change.after))
                if (before.title if before is not None else None) != (after.title if after is not None else None):
                    return change.commit
        return self.tree.commit

    def entry(self, entry_id: str, at: str) -> _Entry | None:
        """The Entry `entry_id` in the version `at`, None where that holds none."""
        if at == TREE and entry_id in self._judged:
            return self._judged[entry_id]
        if (entry_id, at) not in self._entries:
            parsed = grammar.parse(entry_id)
            registry = self.judge.prefixes.get(parsed.prefix) if parsed is not None else None
            if registry is None or registry.is_file and registry.rows.on == TABLE:
                found = None
            elif at == TREE:
                current = self.judgements[registry.key].entries.get(parsed.number)
                found = self.judge._entry(registry, parsed.number, self.tree, self.judgements) \
                    if current is not None and current.resolves else None
            else:
                found = self._entry_then(registry, parsed.number, at)
            self._entries[(entry_id, at)] = found
        return self._entries[(entry_id, at)]

    def _entry_then(self, registry: Registry, number: int, commit: str) -> _Entry | None:
        """The Entry as the commit `commit` holds it, under the declaration it is read by there: from the judged tree's own
        timeline for a commit of its chain."""
        history, entry_id = self.judge.history, registry.entry_id(number)
        positions = history.positions(self.tree.commit)
        judged = self.entry(entry_id, TREE)
        if commit in positions and judged is not None and judged.timeline.tip_state is not None:
            relinked = judged.relinked
            held = judged.timeline
            state, owner = held.owned_at(commit)
            steps = [(change, after) for change, after in zip(held.changes, held.owners)
                     if positions[change.commit] >= positions[commit]]
        else:
            history.listing_of(self.neighbours.tips)
            relinked = self.judge._relinked(registry, number, self.beneath(commit), self.judgements[registry.key])
            state, owner = self.judge._state_then(registry, number, self.beneath(commit))
            if state is None or not relinked.owned(commit, state[0], state[1]):
                state, owner = self._state_off(judged, commit) or (state, owner)
            steps = [] if state is None else list(zip(*self.judge._timeline(commit, owner, state, registry, relinked)))
        while state is not None and not self._reads(state, entry_id, owner):  # a version not read is not there
            change, _ = steps.pop(0) if steps else (None, None)
            state, owner = (None, owner) if change is None else (change.before, steps[0][1] if steps else owner)
        if state is None:
            return None
        timeline = Timeline(commit, history.positions(commit), [change for change, _ in steps], state, [],
                            [after for _, after in steps], owner)
        return _Entry(self.judge._reading(owner), entry_id, timeline, self.judge.read_facts(state[1], entry_id, owner), state[1],
                      relinked=relinked)

    def _state_off(self, judged: _Entry | None, commit: str) -> tuple[tuple[str, str], Registry] | None:
        """The state of the judged Entry in `commit`, off the chain, where its name was held already and it changed names
        since: by its own steps, as blame's credit reads it (`CitationJudge._introduced_state`), where nothing in `commit` and
        the Ledger tells it. The Ledger records the name it has now, at which `commit` can hold the document of another."""
        if judged is None or judged.registry.is_file or not judged.timeline.renamed_by(None):
            return None
        origin = self.origin(judged, commit, TREE)
        if origin.at is None or self.judge._at_commit[origin.at] is None:
            return None
        state, owner = origin.state, origin.owner if origin.owner is not None else judged.registry
        if origin.diff is not None:
            state, owner = self.judge._introduced_state(judged, origin, owner)
        return None if state is None else (state, owner)

    def _reads(self, state: tuple[str, str], entry_id: str, owner: Registry) -> bool:
        with leftout.passing():
            self.judge.read_facts(state[1], entry_id, owner)
            return True
        return False


def _declaration(registry: Registry) -> list[Any]:
    """What a declaration says of where its Entries are and of how their documents are read."""
    return [registry.key, registry.prefix, registry.former, registry.peers, registry.kind, registry.path,
            registry.template.source, registry.exclude, registry.include, registry.candidates, registry.reused, registry.horizon,
            form_key(registry.form, registry.slugs, row=registry.is_file),
            registry.rows.key_text() if registry.rows is not None else None]


def _ledger(head: LedgerHead | None) -> list[Any] | None:
    """What a Ledger says of its Entries: each number's state and place."""
    return None if head is None else [head.commit, head.projected, sorted(head.shielded),
                                      [[row.number, row.state, row.locator, row.blob] for row in head.rows]]


def _numbered(registry: Registry, paths: Iterable[str], number: int) -> list[str]:
    """The files of `paths` that `registry` takes as its documents and numbers `number` (RUL-77)."""
    return [path for path in paths if registry.is_candidate(path) and registry.bears(registry.locator(path)) == number]


def redeclared(former: Registry, registry: Registry) -> bool:
    """Whether a declaration places the registry's Entries where `registry` does not read them: another storage
    (`relocated`, UGD-7.1), or, for a File registry kept in its file, another Row form, whose rows `registry`'s Row
    form does not find (a heading row's `level`, its syntax), or another prefix, in which its rows' ids, their keys,
    are written. An Entry's state under such a declaration is read under it, and its timeline crosses the commit that
    changes it, by the Entry's number (`_found_in`), as it crosses a relocation: a Row form or a prefix alone changes
    no node (ADR-8.2)."""
    return relocated(former, registry) or (former.is_file and registry.is_file
                                           and (former.rows != registry.rows or former.prefix != registry.prefix))


def _moves_of(commit: str) -> str:
    """git's name of the moves file of `commit`."""
    return f"{commit}:{moving.MOVES_FILE}"


def _form_tag(registry: Registry) -> str:
    """What reading a document under `registry` depends on besides its bytes, for the key of the `lineage` record: its Document
    form and its Row form."""
    rows = registry.rows.key_text() if registry.rows is not None else ""
    return f"{form_key(registry.form, registry.slugs, row=registry.is_file)}|{rows}"


def sort_key(diagnostic: Diagnostic) -> tuple:
    path, _, rest = diagnostic.location.partition(":")
    line, _, column = rest.partition(":")
    return (path.encode("utf-8", "surrogateescape"), number_of(line) or 0,
            number_of(column) or 0, diagnostic.code)
