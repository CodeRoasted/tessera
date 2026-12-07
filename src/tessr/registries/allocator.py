"""The git-ref allocator: counters live in `refs/tessera/alloc/<registry>`, never in a branch.

Remote mode: fetch, check the high-water mark, build a child commit, push it as an exact compare-and-swap on the
head it was built on (`lease`), and count the push as won only when the remote ref read back equals the commit built
here.
Local mode: the same protocol with an atomic compare-and-swap `git update-ref` instead of the push.
One mint cycle grants every number of a group (UG-10.2) in one ledger commit.
"""

from __future__ import annotations

import random
import secrets
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable, TypeVar

from ..config.config import DesiredState, Registry, describe, head_ref, set_head_next
from ..config.declare import PREFIX
from ..foundation.errors import TesseraError, fail, operand
from ..foundation.gitio import Completed, Git, push_refusal
from ..foundation.runtime import Runtime
from ..foundation.settings import DEFAULT_RETRY_SECONDS, RETRY_ENV
from . import fetchlines, ledger, moves
from .ledger import FETCHED_FLOOR_PREFIX, FETCHED_RESET_PREFIX, FLOOR_PREFIX, RESET_PREFIX

T = TypeVar("T")

CONTENTION_ATTEMPTS = 8
"""How many attempts of one Ledger write must have lost before it is refused `E-ALLOC-CONTENTION`, the retry budget
having passed as well (ADR-2.2, *The bound*): a floor on the races the refusal speaks of, never the limit. A constant
with no setting; it changes by a measurement (RUL-201)."""


def nobody_told() -> None:
    """What a lost attempt tells where no client waits on the write (`Allocator`'s `lost`): nothing."""


class ConvergenceRefusal(TesseraError):
    """A refusal of convergence about one registry, `registry` its key, so a side effect converging every registry
    first (ADR-1) can say which one refused (UG-15.1)."""

    def __init__(self, refused: TesseraError, registry: str):
        super().__init__(refused.diagnostics if refused.is_list else refused.diagnostics[0])
        self.registry = registry


@contextmanager
def converging(registry: str) -> Iterator[None]:
    """Attribute every refusal raised inside to `registry`, unless an inner scope already did."""
    try:
        yield
    except ConvergenceRefusal:
        raise
    except TesseraError as refused:
        raise ConvergenceRefusal(refused, registry) from refused


def restoring(state: DesiredState, registry: str, seen: str, old: str | None) -> str:
    """The `next` that puts `registry`'s ledger back at its last-seen head `seen` when the ref is absent (`old` None)
    or holds `old`, an ancestor of `seen` (UG-17.5, UGD-18): in local mode `git update-ref` with the ref's value, else
    a plain push to the remote; a creation or a fast-forward git itself refuses if the ref moved since. Never a forced
    write (ADR-2.2): a head carrying another history gets `joining` instead."""
    ref = ledger.ledger_ref(registry)
    if state.local_mode:
        restore = f"git update-ref {ref} {seen}" + (f" {old}" if old is not None else "")
    else:
        restore = f"git push {operand(state.remote)} {seen}:{ref}"
    return f"restore it with: {restore}"


def joining(registry: str) -> str:
    """The `next` of a ledger whose head carries commits the last-seen head lacks (UG-17.5, ADR-2.2): the reset's plan,
    which joins both histories and lists each number granted twice, alone, runnable as pasted; the refusal's message
    says why (`JOINING`). A push of the last-seen head there would delete the other history's grants, and the next
    mint would grant those numbers again."""
    return f"tessr ledger reset {operand(registry)} --plan"


def lease(ref: str, expected: str | None) -> str:
    """The option that makes a push of `ref` an exact compare-and-swap (ADR-2.2): `--force-with-lease=<ref>:<expected>`,
    `expected` empty where the pusher read no ref. git refuses the push in the clone when the remote advertises another
    value, or none, and the remote refuses it when the ref moved after the advertisement. Every push of a Ledger commit
    names its ref's expected value so, and so does every ref a publication or a reset pushes; none is ever forced."""
    return f"--force-with-lease={ref}:{expected or ''}"


JOINING = "the reset's plan joins both histories; never force-push a ledger"
"""What the refusal of a ledger carrying another history says of its `next:` (`joining`)."""


@dataclass(frozen=True)
class Advance:
    """One mark a command's read moves (ADR-2.2, rule 2): the Ledger `registry`, its `mark` as the read found it (None
    for none), and the `head` the read read, which descends from it, with its `counter`."""

    registry: str
    mark: str | None
    head: str
    counter: int


def advances(git: Git, runtime: Runtime, remote: str, local_mode: bool, heads: dict[str, str]) -> list[Advance]:
    """Rule 2 of the High-water mark (ADR-2.2), read where the command read: each Ledger of `heads`, heads it read in
    the view of `remote` (this clone's own refs in `local_mode`), whose head descends from its mark, or that has no
    mark, with what its mark becomes; never a head that does not descend from it. None while the High-water file does
    not read, nor while a line of Tessera's stands under another remote or names another remote's view
    (`fetchlines.foreign`): the view may then hold what that remote served."""
    marks = runtime.high_water_read()
    if marks is None or not heads or (not local_mode and fetchlines.foreign(git, remote)):
        return []
    out = []
    for registry in sorted(heads):
        head = heads[registry]
        mark = marks.get(registry, {}).get("ledger")
        if head == mark or not git.has_commit(head):
            continue
        if mark is not None and not (git.has_commit(mark) and git.is_ancestor(mark, head)):
            continue
        found = ledger.read_head(git, head)
        if found is not None and found.registry == registry:
            out.append(Advance(registry, mark, head, found.counter))
    return out


def advance(runtime: Runtime, moves: list[Advance]) -> list[str]:
    """Write `moves` (`advances`) to the High-water file, each only while its mark is still the one the read found: a
    move that arrives after a fetch, or another command, took the mark elsewhere changes nothing. It reads no object,
    so it leaves nothing behind it. Answers the keys moved."""
    marks = runtime.high_water_read()
    if marks is None:
        return []
    moved = []
    for move in moves:
        if marks.get(move.registry, {}).get("ledger") == move.mark:
            runtime.set_high_water(move.registry, move.head, move.counter)
            moved.append(move.registry)
    return moved


class TitleRefused(Exception):
    """A mint's title refused against the number it would be granted, before any ledger commit is written: `position`
    is its index in the titles given, `error` the refusal."""

    def __init__(self, position: int, error: TesseraError):
        super().__init__(position, error)
        self.position = position
        self.error = error


@dataclass
class Pace:
    """What one engine has measured on one Ledger, kept for the engine's lifetime, every time on the allocator's
    clock: the duration of its last write cycle (`cycle`) and when that cycle ended (`ended`); the head its last read
    of the remote brought for that Ledger, None for none, and when (`read`); and when a read last brought the evidence
    that another clone is writing it now (`foreign_at`, `Allocator.observe`)."""

    cycle: float | None = None
    ended: float | None = None
    read: tuple[str | None, float] | None = None
    foreign_at: float | None = None


@dataclass(frozen=True)
class Minted:
    number: int
    entry_id: str
    commit: str
    attempts: int
    day: str


@dataclass(frozen=True)
class First:
    """What a mint's first push did (`Allocator.mint_first`): the numbers it granted, None where the push lost;
    `heads`, every Ledger head its read-back brought; `started`, the clock when the push's cycle began, from which a
    lost push's retries count their budget."""

    minted: list[Minted] | None
    heads: dict[str, str]
    started: float


@dataclass(frozen=True)
class Fetched:
    """A lazy fetch that ran (ADR-26.2.8): `view`, every ref of the view after it (`Allocator.view_refs`), which a run
    compares with the view its judgement read to know whether the fetch moved anything; `scopes`, each declared foreign
    scope's store coordinate after it (`scopes.coordinate`, ADR-33.2.3), None for one never fetched, compared the same
    way."""

    view: dict[str, str]
    scopes: dict[str, str | None] = field(default_factory=dict)


class Allocator:
    def __init__(self, git: Git, runtime: Runtime, state: DesiredState,
                 retry_seconds: float = DEFAULT_RETRY_SECONDS, pace: dict[str, Pace] | None = None,
                 rng: random.Random | None = None, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic, today: Callable[[], str] = ledger.today,
                 seen: dict[str, str] | None = None, lost: Callable[[], None] = nobody_told):
        """`seen`, where the heads the current command read are recorded (`marked`), None when no mark moves by what
        it reads (a plan, the MCP door, the language server). `lost`, called once each attempt of a write has lost and
        the write goes on, so the engine tells the clients waiting on it (ADR-3.4)."""
        self.git = git
        self.lost = lost
        self.seen = seen
        self.runtime = runtime
        self.state = state
        self.retry_seconds = retry_seconds
        self.pace = {} if pace is None else pace
        self._heads: dict[str, ledger.LedgerHead] = {}
        self._rng = rng or random.SystemRandom()
        self._sleep = sleep
        self._clock = clock
        self.today = today

    @property
    def remote(self) -> str:
        return self.state.remote

    def _view_prefix(self) -> str:
        return ledger.REF_PREFIX if self.state.local_mode else f"refs/tessera/fetched/{self.remote}/"

    # -- reading the ledgers ------------------------------------------------------

    def _view_prefixes(self) -> tuple[str, str, str]:
        """Where this clone holds its view: the ledgers, the reset refs (UG-18.2) and the floors (UG-18.3), as last
        fetched, or this clone's own in local mode."""
        if self.state.local_mode:
            return ledger.REF_PREFIX, RESET_PREFIX, FLOOR_PREFIX
        return (f"refs/tessera/fetched/{self.remote}/", f"{FETCHED_RESET_PREFIX}{self.remote}/",
                f"{FETCHED_FLOOR_PREFIX}{self.remote}/")

    def fetched_refs(self) -> dict[str, str]:
        """Every ref of the view (`_view_prefixes`) by full name, as it stands, in one `git for-each-ref`: what a
        fetch of Tessera's checks against the marks, and what the commands that repair a Ledger or a mark read (ADR-2.2)."""
        return self.git.refs(*self._view_prefixes(), ledger.cleared_ref(self.remote))

    def view_refs(self) -> dict[str, str]:
        """Every ref of the view as a judgement reads it (`marked`): what a judgement reads the ledgers and the floors
        from (`local_view`, `floors`), and what a lazy fetch compares to say whether it moved anything
        (`fetch_within`)."""
        return self.marked(self.fetched_refs())

    def local_view(self, refs: dict[str, str] | None = None) -> dict[str, str]:
        """Ledger heads as a judgement reads them (`marked`), without touching the network: from `refs`, a listing of
        the view (`view_refs`), when given."""
        prefix = self._view_prefix()
        listed = self.marked(self.git.refs(prefix)) if refs is None else refs
        return {name[len(prefix):]: oid for name, oid in listed.items() if name.startswith(prefix)}

    def fetched_view(self) -> dict[str, str]:
        """Ledger heads as the view holds them, by key (`fetched_refs`)."""
        prefix = self._view_prefix()
        return {name[len(prefix):]: oid for name, oid in self.git.refs(prefix).items()}

    def marked(self, listed: dict[str, str]) -> dict[str, str]:
        """`listed`, a listing of the view, as a judgement reads it (ADR-2.2, the High-water mark's two rules). Rule 1:
        a Ledger head that is an ancestor of its mark, where the clone holds the mark's commit, is read at the mark: a
        fetch git started before a mint of this clone and ended after it wrote the view one commit back. An absent
        head, one that carries another history, and every head while the High-water file does not read, are read as
        they stand. A head whose counter is above its mark's is read as it stands with no ancestry asked of git: a
        Ledger's counter never falls along its history, so such a head is no ancestor of the mark, the case of a head
        `git fetch` brought, which a cold read meets with no git process beyond its object reader. Rule 2's record: each head read that is not its mark is added to `seen`, the heads the current
        command read, which the engine moves the marks to once it has answered (`advance`)."""
        marks = self.runtime.high_water_read()
        if marks is None:
            return listed
        prefix = self._view_prefix()
        differing = {name: head for name, head in listed.items() if name.startswith(prefix)
                     and marks.get(name[len(prefix):], {}).get("ledger") != head}
        behind = [head for name, head in differing.items() if name[len(prefix):] in marks]
        read = ledger.read_heads(self.git, behind) if behind else {}
        out = dict(listed)
        for name, head in differing.items():
            mark = marks.get(name[len(prefix):])
            found = read.get(head)
            ahead = found is not None and mark is not None and found.counter > mark["counter"]
            if mark is not None and not ahead and self.git.has_commit(mark["ledger"]) \
                    and self.git.is_ancestor(head, mark["ledger"]):
                out[name] = mark["ledger"]
            elif self.seen is not None:
                self.seen[name[len(prefix):]] = head
        return out

    def local_ledgers(self) -> dict[str, str]:
        """Ledgers living in this repository's own `refs/tessera/alloc/*` (local mode, or awaiting publishing)."""
        return {name[len(ledger.REF_PREFIX):]: oid for name, oid in self.git.refs(ledger.REF_PREFIX).items()}

    def floors(self, refs: dict[str, str] | None = None, whole: bool = False) -> dict[str, ledger.Floor]:
        """Every floor a purge left (UG-18.3), as last fetched (or local), by prefix, as the horizon reads it
        (`Floor.in_force`, ADR-6.2): a purge whose commit lies at or behind the Desired state's horizon is not read, and
        a floor none of whose purges is left is none; every purge read when `whole`. From `refs`, a listing of the view
        (`view_refs`), when given. A ref whose name is no prefix (`declare.PREFIX`) is no floor, and is not read
        (ADR-13.2)."""
        prefix = self._view_prefixes()[2]
        listed = self.git.refs(prefix) if refs is None else refs
        start = self.state.horizon
        behind: dict[str, bool] = {}

        def lies_behind(commit: str) -> bool:
            if commit not in behind:
                behind[commit] = commit == start or (self.git.has_commit(commit)
                                                     and self.git.is_ancestor(commit, start))
            return behind[commit]
        found = {}
        for name, oid in sorted((name, oid) for name, oid in listed.items()
                                if name.startswith(prefix) and PREFIX.fullmatch(name[len(prefix):])):
            floor = ledger.read_floor(self.git, oid)
            if floor is not None and floor.prefix == name[len(prefix):]:
                read = floor if whole or start is None else floor.in_force(lies_behind)
                if read is not None:
                    found[floor.prefix] = read
        return found

    def floor_counter(self, prefix: str) -> int | None:
        floor = self.floors().get(prefix)
        return floor.counter if floor is not None else None

    def fetch(self) -> dict[str, str]:
        """Refresh the view of every ledger head, of every reset ref (UG-18.2) and of every floor (UG-18.3),
        and refuse a regression. A High-water file that does not read is refused first, before any fetch
        (`E-ALLOC-MARK`, ADR-34.2.7)."""
        self.runtime.high_water()
        if not self.state.local_mode:
            result = self.git.run("fetch", "--quiet", "--no-tags", "--prune", "--no-write-fetch-head",
                                  "--no-auto-maintenance", "--no-write-commit-graph",
                                  self.remote, *ledger.fetch_refspecs(self.remote))
            if result.returncode != 0:
                raise self._remote_error("fetching the counter refs failed", result.stderr)
        heads = self.fetched_view()
        self.accept(heads)
        self.observe(heads)
        return heads

    def observe(self, heads: dict[str, str]) -> None:
        """Record a read of the remote that brought `heads`, the Ledger heads of the view by key, and take from it the
        evidence that another clone is writing a Ledger now (ADR-2.2, *Contention*): a head that another clone
        granted, that the engine's previous read of the remote did not hold, that previous read less than the retry
        budget before. The engine's first read, and a read whose previous one is at least the budget old, bring no
        evidence, whatever they hold: the grant they find may be a week old. In Local mode no other clone writes, and
        nothing is read."""
        if self.state.local_mode:
            return
        now = self._clock()
        new: dict[str, str] = {}
        for key in sorted(set(heads) | {key for key, pace in self.pace.items() if pace.read is not None}):
            pace = self.pace.setdefault(key, Pace())
            head, previous = heads.get(key), pace.read
            pace.read = (head, now)
            if head is not None and previous is not None and previous[0] != head \
                    and now - previous[1] < self.retry_seconds:
                new[key] = head
        if not new:
            return
        clone_id = self.runtime.clone_id()
        read = ledger.read_heads(self.git, list(new.values()))
        for key, head in new.items():
            found = read.get(head)
            if found is not None and found.minter_clone is not None and found.minter_clone != clone_id:
                self.pace[key].foreign_at = now

    def fetch_within(self, seconds: float) -> Fetched | None:
        """The lazy fetch of `check`, `brief` and `resolve` (ADR-26.2.8): the ledgers, the reset refs and the floors,
        as a mint fetches them and never the default branch, in one `git fetch --atomic`, so the view moves whole or
        not at all, under a deadline of `seconds`. None when git fails or the deadline passes: the view is then the
        one the run started with. Once fetched, every head is checked against this clone's high-water mark (`accept`),
        a regressed ledger refused, and the view is the answer (`Fetched`), listed once. In local mode there is
        nothing to fetch, and with no time left git is not started: None."""
        if self.state.local_mode or seconds <= 0:
            return None
        self.runtime.high_water()
        result = self.git.run_within(seconds, "fetch", "--atomic", "--quiet", "--no-tags", "--prune",
                                     "--no-write-fetch-head", "--no-auto-maintenance", "--no-write-commit-graph",
                                     self.remote, *ledger.fetch_refspecs(self.remote))
        if result is None or result.returncode != 0:
            return None
        view = self.fetched_refs()
        self.accept(self.local_view(view))
        prefix = self._view_prefix()
        self.observe({name[len(prefix):]: oid for name, oid in view.items() if name.startswith(prefix)})
        return Fetched(view)

    def confirm_default_branch(self) -> None:
        """Ask the remote which branch its HEAD names, and refuse unless it is a branch the remote holds and the one the
        clone records, which the desired state was located by (UG-15.1): convergence calls it before it writes a ledger
        ref, so a stale record never publishes ledgers for a declaration the remote's default branch does not hold."""
        listed = self.git.run("ls-remote", "--symref", self.remote, "HEAD")
        if listed.returncode != 0:
            raise self._remote_error("asking the remote for its HEAD failed", listed.stderr)
        records = [line.split("\t") for line in listed.text.splitlines()]
        target = next((fields[0].removeprefix("ref: ") for fields in records
                       if len(fields) == 2 and fields[1] == "HEAD" and fields[0].startswith("ref: ")), None)
        resolved = any(len(fields) == 2 and fields[1] == "HEAD" and not fields[0].startswith("ref: ")
                       for fields in records)
        branch = self.state.default_branch
        ref = head_ref(self.remote)
        expected = f"{describe(branch)}, the branch {ref} names"
        if target is None or not resolved or not target.startswith("refs/heads/"):
            found = ("a HEAD naming no branch the remote holds" if target is None else
                     f"a HEAD naming {target}, which the remote does not hold" if not resolved else
                     f"a HEAD naming {target}, which is no branch")
            raise fail("E-CONFIG-SOURCE", ref, f"the remote {self.remote} names no branch it holds as its default branch",
                       expected, found, f"if the remote is on a hosting service: make {branch} its default branch in the service's "
                       f"settings; if it is a bare repository: git -C <its path> symbolic-ref HEAD "
                       f"refs/heads/{operand(branch)}")
        named = target.removeprefix("refs/heads/")
        if named != branch:
            raise fail("E-CONFIG-SOURCE", ref, f"the remote {self.remote}'s HEAD names another branch than the clone "
                       "records", expected, f"{describe(named)}, the branch the remote's HEAD names",
                       set_head_next(self.remote))

    def _remote_error(self, message: str, stderr: bytes):
        return fail("E-ALLOC-REMOTE", self.remote, message, "a reachable remote that accepts refs/tessera/*",
                    stderr.decode("utf-8", "replace").strip() or "no output from git",
                    f"if this clone should reach the remote: git ls-remote {operand(self.remote)}; if you work offline: "
                    "run the command again with --provisional")

    def accept(self, heads: dict[str, str]) -> None:
        """Refuse any ledger that is not the last-seen head or a descendant of it (`verify`), then record the new
        heads. A last-seen head that a floor records as purged, or an ancestor of one, is dropped instead (UG-18.3):
        the floor holds every number it granted; so is one the clear's witness lists as deleted (ADR-13): a reinstall
        reads the numbers again from history."""
        marks = self.runtime.high_water()
        awaiting = self._awaiting_publication(marks, heads)
        for registry in self.verify(heads):
            self.runtime.drop_high_water(registry)
        for registry in sorted(heads):
            head = heads[registry]
            if registry in awaiting or marks.get(registry, {}).get("ledger") == head:
                continue
            found = ledger.read_head(self.git, head)
            if found is not None:
                self.runtime.set_high_water(registry, head, found.counter)

    def verify(self, heads: dict[str, str]) -> list[str]:
        """Refuse any ledger of `heads` that is not the last-seen head or a descendant of it, as `accept` refuses it,
        recording nothing: a plan that read the remote's heads without fetching them is refused as its command is
        (ADR-26.2.24.3). Returns the registries whose last-seen head a floor records as purged or the clear's witness
        lists as deleted, which `accept` drops."""
        marks = self.runtime.high_water()
        awaiting = self._awaiting_publication(marks, heads)
        floors: list[ledger.Floor] | None = None
        cleared: ledger.Cleared | None = None
        looked = False
        purged = []
        for registry in sorted(marks):
            seen = marks[registry]["ledger"]
            head = heads.get(registry)
            if head == seen or registry in awaiting:
                continue
            gone = not self.git.has_commit(seen)
            if not gone and head is not None and self.git.is_ancestor(seen, head):
                continue
            floors = list(self.floors(whole=True).values()) if floors is None else floors
            if not looked:
                cleared, looked = ledger.cleared_at(self.git, self.remote), True
            if self._purged(registry, seen, floors) or self._cleared(registry, seen, cleared):
                purged.append(registry)
                continue
            raise ConvergenceRefusal(self._regression(registry, seen, head, gone), registry)
        return purged

    def _purged(self, registry: str, seen: str, floors: list[ledger.Floor]) -> bool:
        for floor in floors:
            for key, deleted, _, _ in floor.purged:
                if key != registry:
                    continue
                if deleted == seen or (self.git.has_commit(seen) and self.git.has_commit(deleted)
                                       and self.git.is_ancestor(seen, deleted)):
                    return True
        return False

    def _cleared(self, registry: str, seen: str, cleared: ledger.Cleared | None) -> bool:
        """Whether the witness lists the ledger of `registry` deleted at `seen` or at a descendant of it."""
        if cleared is None:
            return False
        ref = ledger.ledger_ref(registry)
        return any(name == ref and (head == seen or (self.git.has_commit(seen) and self.git.has_commit(head)
                                                     and self.git.is_ancestor(seen, head)))
                   for name, head in cleared.deleted)

    def _awaiting_publication(self, marks: dict, heads: dict[str, str]) -> set[str]:
        """Registries whose last-seen head is a local ledger (or its ancestor) that the remote does not
        hold yet: their remote state is judged by publishing (UG-17.4), not by the high-water mark."""
        if self.state.local_mode:
            return set()
        awaiting = set()
        for registry, local_head in self.local_ledgers().items():
            seen = marks.get(registry, {}).get("ledger")
            head = heads.get(registry)
            if seen is None or not (seen == local_head or (self.git.has_commit(seen)
                                                           and self.git.is_ancestor(seen, local_head))):
                continue
            if head is not None and (head == local_head or self.git.is_ancestor(local_head, head)):
                continue
            awaiting.add(registry)
        return awaiting

    def _regression(self, registry: str, seen: str, head: str | None, gone: bool):
        """The refusal of a ledger that is not the last-seen head `seen` or a descendant of it, `head` the one found.
        Its `next` restores `seen` (`restoring`) when the ref is absent or holds an ancestor of `seen`; when `head`
        carries another history it is the reset's plan that joins both (`joining`); when `seen` is `gone` from this
        clone, which can push it no more, it is the reset's plan (UG-18)."""
        found, why = head or "no ref", ""
        if gone:
            then = f"tessr ledger reset {operand(registry)} --plan"
        elif head is None or self.git.is_ancestor(head, seen):
            then = restoring(self.state, registry, seen, head)
        else:
            found, then, why = f"{head}, which carries another history", joining(registry), f"; {JOINING}"
        return fail("E-ALLOC-REGRESSION", ledger.ledger_ref(registry),
                    f"the ledger regressed: it is not the last-seen head or a descendant of it{why}",
                    f"{seen} or a descendant", found, then)

    # -- writing the ledgers -------------------------------------------------------

    def push(self, commit: str, registry: str, expected: str | None) -> Completed:
        """Push `commit`, a child of `expected` or a first commit where `expected` is None, as an exact
        compare-and-swap (ADR-2.2, `lease`): it lands only where the remote holds `expected`, so a ref forced back,
        deleted or pointed elsewhere keeps its value where a plain push would land on it; `commit` descends from
        `expected`, so a push that lands is a fast-forward. The outcome is never read from git's words: the caller
        decides by reading the ref back. Refused `E-DRAFT-SHARED` in a drafting tree (`moves.guard_shared`), as every
        write of a Ledger is."""
        ref = ledger.ledger_ref(registry)
        moves.guard_shared(self.git, ref, self.state)
        return self.git.run("push", "--porcelain", lease(ref, expected), self.remote, f"{commit}:{ref}")

    def read_back(self) -> dict[str, str]:
        """Read every ledger head back from where the counters live. In remote mode this is a fetch:
        it returns the head and brings its objects, so a loser retries from it without another round trip."""
        return self.fetch()

    def _write_ref(self, registry: str, commit: str, expected_old: str | None) -> Completed:
        moves.guard_shared(self.git, ledger.ledger_ref(registry), self.state)
        if self.state.local_mode:
            return self.git.run("update-ref", ledger.ledger_ref(registry), commit, expected_old or "")
        return self.push(commit, registry, expected_old)

    def _settle(self, registry: str, commit: str, expected_old: str | None) -> tuple[bool, dict[str, str]]:
        """Write the ref, then decide by state alone: (won, every head read back).

        Won only when the ref reads back as `commit` or as a descendant of it (ADR-2.2, *Never twice*): `commit` holds
        a nonce drawn for this write, so another clone builds on it only after the remote held it, and a head that
        descends from it is that clone's write made between the push and the read-back. A failed write that left the
        ref where it was is a refusal (no other minter moved it), raised with the remote's own words; a ref that moved
        elsewhere is a loss."""
        written = self._write_ref(registry, commit, expected_old)
        heads = self.read_back()
        head = heads.get(registry)
        if head == commit or (head is not None and self.git.is_ancestor(commit, head)):
            return True, heads
        if written.returncode != 0 and head == expected_old:
            raise self._refusal(registry, written)
        return False, heads

    def _refusal(self, registry: str, result: Completed):
        """A refused ledger write that left every ref where it was, with git's words (UG-18.2, *What a refused push
        quotes*)."""
        ref = ledger.ledger_ref(registry)
        refusal = push_refusal(result, None if self.state.local_mode else self.remote)
        message = {"E-GIT": "the local ledger ref could not be updated",
                   "E-ALLOC-REMOTE-RULESET": "a push ruleset on the remote refuses the ledger update",
                   "E-ALLOC-REMOTE-ARCHIVED": "the remote repository is archived and read-only"}
        later = "" if self.state.local_mode else "; until then mint with --provisional"
        return fail(refusal.code, ref, message.get(refusal.code, f"pushing {ref} was refused"), "the ref updated",
                    refusal.words, refusal.next + later)

    def initialise(self, registry: str, built: ledger.BuiltCommit) -> str:
        """Create the ledger; if another clone created it first, the ledger found is accepted as is."""
        built.write(self.git)
        _, heads = self._settle(registry, built.commit, None)
        head = heads.get(registry)
        if head is None:
            raise fail("E-ALLOC-REMOTE", ledger.ledger_ref(registry), "the ledger could not be created",
                       "the ref present after the write", "no ref",
                       "check that the remote accepts refs under refs/tessera/")
        return head

    def publish(self, registry: str, local_head: str, remote_head: str | None, resets: dict[str, str]) -> str | None:
        """Publish a local ledger (UG-17.4) and, in the same atomic push, the registry's local reset refs (UGD-18)
        less each name the fetched view of the remote holds at another commit; returns the ledger head read back.

        A name held at another commit is left out of the push: git's client refuses a whole `--atomic` push when one of
        its refs is not a fast-forward of the remote's advertisement, so pushed, it would refuse the ledger with it on
        every publish (UGD-18, *A reset ref of another history on the remote*). Nothing more is fetched. Each ref
        pushed names the value the fetched view holds for it, none for no ref (`lease`, ADR-2.2): one the remote forced
        back or deleted since takes nothing, and is read back as a ref that moved.

        The read-back alone decides (UGD-18, AC-246), over the refs the push changes: those not already
        at their pushed commit. A ref landed when it reads back at its pushed commit, the ledger also at a
        descendant of it. Every one landed: published, or `E-ALLOC-REMOTE` naming the names left out and the reset
        names only the remote holds at commits outside the published ledger (UGD-18).
        Some landed: `E-ALLOC-REMOTE`, naming both sides, git's words unquoted, `next` what is left to do. None landed
        and none moved: the remote's refusal, git's words quoted. None landed and one moved: `E-ALLOC-PUBLISH`. Every
        list of reset refs is in ref order (`ledger.in_ref_order`)."""
        ledger_ref = ledger.ledger_ref(registry)
        prefix = f"{RESET_PREFIX}{registry}/"
        mine = {ledger_ref: local_head, **{name: resets[name] for name in ledger.in_ref_order(prefix, resets)}}
        stood = {ledger_ref: remote_head, **self._remote_resets(resets)}
        held = [name for name in mine if name in resets and stood[name] is not None and stood[name] != resets[name]]
        pushed = {name: oid for name, oid in mine.items() if name not in held}
        moves.guard_shared(self.git, ledger_ref, self.state)
        result = self.git.run("push", "--atomic", "--porcelain", *(lease(name, stood[name]) for name in pushed),
                              self.remote, *(f"{oid}:{name}" for name, oid in pushed.items()))
        heads = self.read_back()
        read = {ledger_ref: heads.get(registry), **self._remote_resets(resets)}

        def landed(name: str) -> bool:
            oid = read[name]
            return oid == pushed[name] or (name == ledger_ref and oid is not None
                                          and self.git.is_ancestor(local_head, oid))

        changed = [name for name, oid in pushed.items() if stood[name] != oid]
        missing = [name for name in changed if not landed(name)]
        others = {} if ledger_ref in missing else self._other_history(registry, local_head, resets)
        shown = {**read, **others}
        found = "; ".join(f"{name} at {shown[name]}" if shown[name] is not None else f"{name} no ref"
                          for name in [ledger_ref, *ledger.in_ref_order(prefix, [*resets, *others])])
        if not missing:
            if not held and not others:
                return heads.get(registry)
            parts = []
            if held:
                parts.append(f"the publish left out the reset refs the remote holds at another commit: {', '.join(held)}")
            if others:
                parts.append("the remote holds reset refs this clone does not, at commits outside the published ledger: "
                             + ", ".join(others))
            raise fail("E-ALLOC-REMOTE", ledger_ref, "; ".join(parts),
                       "no reset ref of another history of this registry on the remote, before or after the push", found,
                       self._partial_next(registry, held, mine, stood, read, others))
        arrived = [name for name in changed if name not in missing]
        if arrived:
            raise fail("E-ALLOC-REMOTE", ledger_ref,
                       f"the publish push did not complete as one transaction: {', '.join(arrived)} landed, "
                       f"{', '.join(missing)} did not", "every ref the push changes at its pushed commit", found,
                       self._partial_next(registry, [*missing, *held], mine, stood, read, others))
        if all(read[name] == stood[name] for name in changed):
            raise self._refusal(registry, result)
        raise fail("E-ALLOC-PUBLISH", ledger_ref,
                   "the remote's ledger or reset refs moved while the local ledger was being published; nothing of "
                   "this publish landed", "every ref the push changes where it stood, or at its pushed commit", found,
                   "converge again: tessr setup converge")

    def _remote_resets(self, resets: dict[str, str]) -> dict[str, str | None]:
        """Where each of the local reset refs `resets` stands in this clone's view of the remote, None for no ref."""
        view = self._fetched_resets()
        return {name: view.get(name[len(RESET_PREFIX):]) for name in sorted(resets)}

    def _other_history(self, registry: str, local_head: str, resets: dict[str, str]) -> dict[str, str]:
        """The reset refs of `registry` the read-back finds on the remote under a name this clone holds no ref at, at a
        commit outside the history of the ledger pushed, `local_head` (neither it nor an ancestor of it): resets of
        another history, by name, in ref order (UGD-18, *A reset ref of another history on the remote*)."""
        prefix = f"{RESET_PREFIX}{registry}/"
        view = {f"{RESET_PREFIX}{name}": oid for name, oid in self._fetched_resets().items()}
        only = [name for name in view if name.startswith(prefix) and name not in resets]
        return {name: view[name] for name in ledger.in_ref_order(prefix, only)
                if not self.git.is_ancestor(view[name], local_head)}

    def _partial_next(self, registry: str, missing: list[str], mine: dict[str, str], stood: dict[str, str | None],
                      read: dict[str, str | None], others: dict[str, str]) -> str:
        """What a publish that did not land whole leaves to do (UGD-18). The ledger missing: converge again. Else
        UGD-18's three parts, in order, each only when it has an item: the registry is published; one `git push` per
        reset ref of `missing` (not landed, or left out) that reads back as no ref; and one item per name of another
        history (a reset ref of this clone that reads back at another commit, a name left out that reads back as no ref,
        a name only the remote holds, `others`), then the reset plan that reads those histories, one `--include` per
        distinct commit in reverse ref order. `stood` is the fetched view before the push."""
        ledger_ref = ledger.ledger_ref(registry)
        if ledger_ref in missing:
            return "converge again: tessr setup converge"
        prefix = f"{RESET_PREFIX}{registry}/"
        parts = ["the registry is published"]
        pushes = [f"git push {operand(self.remote)} {mine[name]}:{name}" for name in mine if name in missing and read[name] is None]
        if pushes:
            parts.append("; to publish its reset refs too, run " + "; ".join(pushes))
        items: dict[str, tuple[str, str]] = {}
        for name in mine:
            if name == ledger_ref:
                continue
            if read[name] is not None and read[name] != mine[name]:
                items[name] = (read[name], f"{name} on the remote stays at {read[name]}, not this clone's reset")
            elif read[name] is None and name in missing and stood[name] is not None and stood[name] != mine[name]:
                items[name] = (stood[name], f"{name} on the remote was at {stood[name]} before this publish, not this "
                                            "clone's reset, and reads back as no ref")
        for name, oid in others.items():
            items[name] = (oid, f"{name} on the remote stays at {oid}, not this clone's reset")
        if items:
            order = ledger.in_ref_order(prefix, items)
            stays = "; ".join(items[name][1] for name in order)
            commits = list(dict.fromkeys(items[name][0] for name in reversed(order)))
            includes = " ".join(f"--include {commit}" for commit in commits)
            parts.append(f"; {stays}; read whether the plan releases a number as granted twice before this reset: "
                         f"tessr ledger reset {registry} --plan {includes}")
        return "".join(parts)

    def _fetched_resets(self) -> dict[str, str]:
        """This clone's view of the remote's reset refs, by their name under `refs/tessera/reset/`."""
        fetched = f"{FETCHED_RESET_PREFIX}{self.remote}/"
        return {name[len(fetched):]: oid for name, oid in self.git.refs(fetched).items()}

    def mint(self, registry: Registry, titles: list[str], prefetched: dict[str, str] | None = None,
             render: Callable[[int, str, str], tuple[str, bytes]] | None = None,
             refuse: Callable[[int, str], TesseraError | None] | None = None,
             started: float | None = None) -> list[Minted]:
        """Grant one number per title, consecutive and in the order given, in one ledger commit; each grant
        records the locator and the blob of what the mint writes, as `render(number, title, day)` gives them (`day`
        the grant day the commit records, which a shape's `granted` field holds, UG-14): by
        default a directory registry's entry file (`Registry.entry_bytes`); a file registry's row depends on
        the file's bytes, so its caller always passes `render`. `refuse(number, title)` judges each title against
        the number it would be granted, before the commit is built: its first refusal raises `TitleRefused`, and no
        number is allocated. `started`, when a first push lost (`mint_first`): the retries go on from `prefetched`,
        its read-back, at once and within the budget counted from that push (`write`).

        note: the blob is computed in-process on the bytes written, so a clean filter configured on the
        entry's path would make git store another blob; the row's blob is a witness, never the binding."""
        compute, day = self._granting(registry, titles, render, refuse)
        granted, attempts = self.write(registry.key, compute, prefetched, started)
        return [Minted(number, registry.entry_id(number), commit, attempts, day) for number, commit in granted]

    def mint_first(self, registry: Registry, titles: list[str], heads: dict[str, str],
                   render: Callable[[int, str, str], tuple[str, bytes]] | None = None,
                   refuse: Callable[[int, str], TesseraError | None] | None = None) -> First | None:
        """`mint`'s one cycle on `heads`, the Ledger view the clone holds, with no fetch before its push (ADR-2.2,
        *When a mint pushes first*): the grants built on the view's head, pushed naming it (`push`), then read back.
        None where the grant refuses a title, or its rendering, on that head: a refusal a fetch could lift is never
        given by a mint that has not fetched, so the caller fetches first. Else what the cycle did (`First`): a
        push the remote refused wrote nothing, and its read-back is the fetch the mint goes on from."""
        compute, day = self._granting(registry, titles, render, refuse)
        key = registry.key
        pace = self.pace.setdefault(key, Pace())
        started = self._clock()
        parent = heads[key]
        try:
            built, granted = compute(self._read_head(key, parent))
        except (TitleRefused, TesseraError):
            return None
        built.write(self.git)
        won, read = self._settle(key, built.commit, parent)
        now = self._clock()
        pace.cycle, pace.ended = now - started, now
        if not won:
            self.lost()
        minted = [Minted(number, registry.entry_id(number), commit, 1, day) for number, commit in granted]
        return First(minted if won else None, read, started)

    def idle(self, key: str) -> bool:
        """Whether this engine's last write of the Ledger `key` ended at least as long ago as that write took, or it
        has written none since it started (ADR-2.2, *When a mint pushes first*, condition 4): a clone never pushes
        sooner after its own read-back than a mint that fetches first does, so another clone has the time to fetch
        and push between two of its writes."""
        pace = self.pace.get(key)
        return pace is None or pace.ended is None or self._clock() - pace.ended >= (pace.cycle or 0.0)

    def _granting(self, registry: Registry, titles: list[str],
                  render: Callable[[int, str, str], tuple[str, bytes]] | None,
                  refuse: Callable[[int, str], TesseraError | None] | None
                  ) -> tuple[Callable[[ledger.LedgerHead], tuple[ledger.BuiltCommit, list[tuple[int, str]]]], str]:
        """What `mint` computes on a head, and the grant day it records: the commit granting the next numbers to
        `titles` (`mint`)."""
        if render is None:
            if registry.is_file:
                raise ValueError(f"minting into file registry {registry.key} needs its row rendering")

            def render(number: int, title: str, day: str) -> tuple[str, bytes]:
                return registry.locator(registry.entry_path(number, title)), registry.entry_bytes(number, title, day)

        day = self.today()

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit, list[tuple[int, str]]]:
            numbers = range(head.counter + 1, head.counter + 1 + len(titles))
            for position, (number, title) in enumerate(zip(numbers, titles)):
                refusal = refuse(number, title) if refuse is not None else None
                if refusal is not None:
                    raise TitleRefused(position, refusal)
            rendered = [render(number, title, day) for number, title in zip(numbers, titles)]
            rows = [ledger.Row(number, ledger.ACTIVE, locator, self.git.object_oid("blob", data))
                    for number, (locator, data) in zip(numbers, rendered)]
            op = "".join(f"mint {number} {title}\n" for number, title in zip(numbers, titles))
            first, last = registry.entry_id(numbers[0]), registry.entry_id(numbers[-1])
            message = f"Mint {first}\n" if len(titles) == 1 else f"Mint {first} to {last}\n"
            built = self.child(head, head.counter + len(titles), ledger.with_rows(head, rows), op, message,
                               dates={number: day for number in numbers})
            return built, [(number, built.commit) for number in numbers]

        return compute, day

    def child(self, head: ledger.LedgerHead, counter: int, rows: list[ledger.Row], op: str,
              message: str, prefixes: tuple[str, ...] | None = None, dates: dict[int, str] | None = None,
              superseded: ledger.Superseded | None = None, names: tuple[ledger.NameBinding, ...] | None = None,
              author: bytes = ledger.IDENTITY, drafts: tuple[ledger.DraftPair, ...] | None = None,
              start: str | None = None, acts: tuple[ledger.Recorded, ...] | None = None) -> ledger.BuiltCommit:
        return ledger.build_child(self.git, head, counter, rows, op, self.runtime.clone_id(), secrets.token_hex(8),
                                  message, prefixes, dates, superseded, names, author, drafts, start, acts)

    def write(self, key: str, compute: Callable[[ledger.LedgerHead], tuple[ledger.BuiltCommit | None, T]],
              prefetched: dict[str, str] | None = None, started: float | None = None) -> tuple[T, int]:
        """Write one ledger commit computed from the head by `compute`, with the protocol of ADR-2.2 (how a mint wins):
        build the child, push it naming its parent (`push`), confirm the win by reading back, retry at once on loss
        from the heads the read-back brought (ADR-2.2, *The bound*). An attempt is one push and its read-back, with
        what is built before them. A write that has just lost an attempt is refused E-ALLOC-CONTENTION once both hold:
        `retry_seconds` have passed since its first attempt began, and `CONTENTION_ATTEMPTS` attempts have lost. Each
        lost attempt the write goes on from is told to `lost`. `started`, a first push that lost (`mint_first`), whose
        read-back `prefetched` is: the retries then go on from it at once, with no turn taken, since the clone that
        lost never waits, and that push is the first attempt, the budget and the count both starting at it.
        `compute` may refuse (raise) against the head it is given, or find nothing to write (no commit); a
        refusal is never retried. Returns what `compute` returned for the winning head, and the number of
        attempts it took.

        The random wait of at most one measured cycle is taken by the clone that granted the current head
        while another clone is known to be writing (`_yield_turn`), never by the loser: a loser that waits
        builds on heads the winner's next push has already replaced. Measured on a local remote, two clones
        minting back to back: with the wait on the loser, half of the 1 000-mint runs had one mint lose for
        the whole 30 s; with the wait on the winner, the longest mint took about 1 s and both clones won alike."""
        clone_id = self.runtime.clone_id()
        pace = self.pace.setdefault(key, Pace())
        if started is None:
            heads, attempt = self._yield_turn(key, pace, clone_id, prefetched), 0
            started = self._clock()
        else:
            heads, attempt = prefetched, 1
        while True:
            attempt += 1
            cycle_started = self._clock()
            if heads is None:
                heads = self.fetch()
            parent = heads.get(key)
            if parent is None:
                raise fail("E-ALLOC-REGRESSION", ledger.ledger_ref(key), "the ledger ref is absent",
                           "an initialised ledger", "no ref", "tessr setup converge")
            built, result = compute(self._read_head(key, parent))
            if built is None:
                return result, attempt
            built.write(self.git)
            won, heads = self._settle(key, built.commit, parent)
            now = self._clock()
            pace.cycle, pace.ended = now - cycle_started, now
            if won:
                return result, attempt
            if now - started >= self.retry_seconds and attempt >= CONTENTION_ATTEMPTS:
                raise fail("E-ALLOC-CONTENTION", ledger.ledger_ref(key),
                           f"every attempt lost the race for the ledger for {now - started:.1f} s",
                           f"a won push within the retry budget of {self.retry_seconds:g} s or within "
                           f"{CONTENTION_ATTEMPTS} attempts", f"{attempt} lost attempts",
                           f"retry the command, or raise {RETRY_ENV} for this user")
            self.lost()

    def head(self, key: str, heads: dict[str, str]) -> ledger.LedgerHead | None:
        """The ledger head of `key` among `heads`, read and checked; None when the registry has no ledger."""
        commit = heads.get(key)
        return None if commit is None else self._read_head(key, commit)

    def heads(self, keys: Iterable[str], heads: dict[str, str]) -> dict[str, ledger.LedgerHead | None]:
        """The ledger head of each of `keys` among `heads` (`head`), the heads not read yet read by one
        `git cat-file --batch`."""
        keys = list(keys)
        unread = {key: heads[key] for key in keys if heads.get(key) is not None and heads[key] not in self._heads}
        for key, head in ledger.require_heads(self.git, unread).items():
            self._heads[unread[key]] = head
        return {key: None if heads.get(key) is None else self._read_head(key, heads[key]) for key in keys}

    def _read_head(self, registry: str, commit: str) -> ledger.LedgerHead:
        if commit not in self._heads:
            self._heads[commit] = ledger.require_head(self.git, registry, commit)
        return self._heads[commit]

    def _yield_turn(self, registry: str, pace: Pace, clone_id: str,
                    heads: dict[str, str] | None) -> dict[str, str] | None:
        """Before a mint: when this clone granted the current head and a read of the remote brought the evidence that
        another clone is writing (`observe`) within the retry budget, wait a random time of at most its last measured
        cycle, then return None so the cycle fetches afresh. A clone that wins keeps the objects of every head it builds on,
        so its fetches are shorter than a loser's and its next push lands first unless it leaves a gap."""
        if heads is None:
            heads = self.fetch()
        parent = heads.get(registry)
        if parent is None:
            return heads
        minter = self._read_head(registry, parent).minter_clone
        now = self._clock()
        contended = pace.foreign_at is not None and now - pace.foreign_at < self.retry_seconds
        if minter == clone_id and contended and pace.cycle:
            self._sleep(self._rng.uniform(0, pace.cycle))
            return None
        return heads
