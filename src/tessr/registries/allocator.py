"""The git-ref allocator: counters live in `refs/tessera/alloc/<registry>`, never in a branch.

Remote mode: fetch, check the high-water mark, build a child commit per Ledger a step writes, push them in one push,
each as an exact compare-and-swap on the head it was built on (`lease`), and count each ref as won only when the
remote ref read back is the commit built here or descends from it (ADR-2.2, *One push for several ledgers*).
Local mode: the same protocol with one atomic compare-and-swap `git update-ref` per Ledger instead of the push.
One mint cycle grants every number of a group in one ledger commit per Registry.
"""

from __future__ import annotations

import os
import random
import secrets
import time
from collections.abc import Collection, Iterable, Iterator, Sequence
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from functools import partial
from itertools import islice
from typing import Any, Callable, TypeVar

from ..config.config import ASK_SECONDS, DesiredState, GlobalRegistry, Registry, describe, head_ref, set_head_next, source_ref
from ..config.declare import KEY
from ..foundation import acted, deal
from ..foundation.errors import NOWHERE, TesseraError, branch_in_next, fail, in_next, operand, visible
from ..foundation.gitio import Completed, Git, push_refusal, reads_overlaid
from ..foundation.runtime import Runtime, said
from ..foundation.settings import DEFAULT_RETRY_SECONDS, RETRY_ENV
from ..foundation.wire import FETCH_NEXT, level_next
from . import fetchlines, ledger, moves
from .deciding import (ENDED, GONE, HELD, PATH, READ, TEXT, Files, Grant, Recorded, decide, first_lost, following, held_by_name,
                       stands as grants_stand, taken as taken_numbers)
from .states import shallow_error
from .granting import Given, LandedAbove, LandedNumbers, Landings, Places, Taken
from .held_head import Asked, Choice, Held, Holder, Known, Named, Stepped, before_each, beyond
from .ledger import FETCHED_FLOOR_PREFIX, FETCHED_RESET_PREFIX, FLOOR_PREFIX, RESET_PREFIX
from .returning import Absent, asking_command, gone_next, held_elsewhere, question

T = TypeVar("T")

CONTENTION_ATTEMPTS = 8
"""How many attempts of one Ledger write must have lost before it is refused `E-ALLOC-CONTENTION`, the retry budget
having passed as well (ADR-2.2, *The bound*): a floor on the races the refusal speaks of, never the limit. A constant
with no setting; it changes by a measurement (RUL-201)."""


OFFLINE = "if you work offline: run the command again with --provisional"
MARK_NEXT = "fix the cause, then write the mark: tessr system fetch"
"""The `next:` of a mark that could not be written after a push (ADR-2.2), but for a sync's and a validation's."""
MARK_AGAIN: ContextVar[str] = ContextVar("mark_again", default=MARK_NEXT)
"""The `next:` of that refusal in the running request, which each request starts at `MARK_NEXT`."""
DRAFTS: ContextVar[bool] = ContextVar("drafts", default=False)
"""Whether the command that runs takes `--provisional`, which the refusal of a remote that does not answer then names."""


def nobody_told() -> None:
    """What a lost attempt tells where no client waits on the write (`Allocator`'s `lost`): nothing."""


class ConvergenceRefusal(TesseraError):
    """A refusal of convergence about one registry, `registry` its key, so a side effect converging every registry
    first (ADR-1) can say which one refused."""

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


class NotReadBack(TesseraError):
    """The refusal of a push that could not be read back: the clone does not know whether it landed. `given`, by key, the commit
    pushed and what it would give, which nothing names as landed (ADR-2.2, *A refusal stops the command*)."""

    def __init__(self, refused: TesseraError):
        super().__init__(refused.diagnostics if refused.is_list else refused.diagnostics[0])
        self.given: dict[str, tuple[str, Any]] = {}

    def of_mint(self, ids: Sequence[str], commit: str, again: str) -> TesseraError:
        """This refusal as a mint gives it: `ids`, which `commit` may have taken, and the same mint, `again`, which takes new
        ones."""
        tail = f"; {', '.join(ids)} may be taken, by commit {commit[:12]}"
        then = f"if this clone should reach the remote, once it answers: {again}; {OFFLINE}"
        said = [replace(diagnostic, message=diagnostic.message + tail,
                        next=then if diagnostic.code == "E-ALLOC-REMOTE" else diagnostic.next) for diagnostic in self.diagnostics]
        return TesseraError(said if self.is_list else said[0])


class Gone(ConvergenceRefusal):
    """The refusal of the ledgers `absent`, which this clone saw and which are gone with nothing recording their end:
    one refusal, the first one's, and `question`, what a terminal is asked in its place (ADR-2.2, `returning`)."""

    def __init__(self, refused: TesseraError, absent: tuple[Absent, ...], question: str | None = None):
        super().__init__(refused, absent[0].registry)
        self.absent, self.question = absent, question

    @property
    def words(self) -> tuple[str, ...]:
        return () if self.question is None else (self.question,)

    def asked(self) -> dict[str, list[str]]:
        """What the question's answer sends back: a `y` speaks for each Ledger at the head it named."""
        return {"returned": [item.word for item in self.absent]}

    def answered(self, word: Any) -> Any:
        """`word` with a `y` to this question."""
        return replace(word, returned=word.returned | {item.word for item in self.absent})


def restoring_command(state: DesiredState, registry: str, seen: str, old: str | None) -> str:
    """The command that puts `registry`'s ledger back at its last-seen head `seen` when the ref is absent (`old` None)
    or holds `old`, an ancestor of `seen` (UGD-18): in local mode `git update-ref` with the ref's value, else
    a plain push to the remote; a creation or a fast-forward git itself refuses if the ref moved since. Never a forced
    write (ADR-2.2): a head carrying another history gets `joining` instead."""
    ref = ledger.ledger_ref(registry)
    if state.local_mode:
        return f"git update-ref {ref} {seen}" + (f" {old}" if old is not None else "")
    return f"git push {operand(state.remote)} {seen}:{ref}"


def restoring(state: DesiredState, registry: str, seen: str, old: str | None) -> str:
    return f"restore it with: {restoring_command(state, registry, seen, old)}"


def joining(registry: str) -> str:
    """The `next` of a ledger whose head carries commits the last-seen head lacks (ADR-2.2): the reset's plan,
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


def owned(lost: str, repairs: str, command: str, taken: str) -> str:
    """The `next:` of a Ledger the remote holds without all this clone saw (ADR-2.2, *A head taken back on purpose is the
    owner's to say*): the repair of a loss, or nothing."""
    return (f"if the ledger lost {lost}, its owner {repairs}, and an agent stops and asks its user: {command}; if its owner "
            f"took {taken} back on purpose: run nothing, and take a fresh clone")


REGRESSED = "the ledger regressed: it is not the last-seen head or a descendant of it"
"""What every refusal of a Ledger by its mark says first (ADR-2.2, rule 1)."""

STUCK = ("if you may not push, ask the repository's owner to repair it, and take a fresh clone if they leave it as it is")
"""What the refusal a fetch gives says next: the one way out of a clone whose grants a repair dropped (ADR-2.2)."""

JOINING = "the reset's plan joins both histories; never force-push a ledger"
"""What the refusal of a ledger carrying another history says of its `next:` (`joining`)."""


@dataclass(frozen=True)
class Advance:
    """One mark a command moves (ADR-2.2, rule 2): the Ledger `registry`, the `mark` that `head` was judged by (None for
    none), and that `head`, which descends from it, with its `counter`."""

    registry: str
    mark: str | None
    head: str
    counter: int


def advance(runtime: Runtime, moves: list[Advance]) -> list[str]:
    """Write `moves` to the High-water file, each only while its mark is still the one its head was judged by: one that
    arrives after a fetch, or another command, took the mark elsewhere changes nothing, and `Allocator.follow` judges its
    head again. It reads no object. Answers the keys moved."""
    if runtime.high_water_read() is None:
        return []
    return [move.registry for move in moves
            if runtime.move_high_water(move.registry, move.mark, move.head, move.counter)]


Seen = dict[tuple[str, str], str | None]
"""The Ledger heads that a command read, each a key and a head, with the mark that it was read by, None for none."""


class MarkMoved(Exception):
    """A mark moved while the fetch that its head would refuse ran (ADR-2.2): that fetch may have begun before the head of
    the mark, so it shows no regression (`Allocator.fetched`)."""


def mint_taken(registry: Registry, found: Taken) -> TesseraError:
    """`E-MINT-EXISTS` of a title whose place another Entry holds (ADR-2.2, *A place holds one Entry*)."""
    holder = registry.entry_id(found.holder.number)
    if found.beside:
        return fail("E-MINT-EXISTS", registry.repo_path(found.row.locator),
                    "another title of this mint takes this place", f"a place no entry of {registry.key} holds",
                    f"the place of {holder}, minted with it", "take another title")
    return fail("E-MINT-EXISTS", registry.repo_path(found.row.locator),
                f"{holder} holds this place in the ledger, on this branch or another",
                f"a place no entry of {registry.key} holds", holder, "take another title")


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
    passed: tuple[Stepped, ...] = ()
    """The runs of numbers that the grant stepped over just before this one (ADR-2.2)."""


@dataclass(frozen=True)
class Act:
    """What one commit gives: `given`, its numbers and their places; `grants`, those `decide` made, on the names `files` and
    on what is `recorded` of the removed numbers it claims."""

    given: Given
    grants: tuple[Grant, ...]
    files: Files
    recorded: Recorded


@dataclass(frozen=True)
class Wanting:
    """What a mint asks of one Registry (`Allocator.mint`): its `titles`, in grant order; `render` and `refuse`, as
    `mint` reads them; `batches`, the batch of each title (RUL-193.4), a title refused leaving its whole batch out and
    the rest granted, or None, where the first refusal raises `TitleRefused`."""

    registry: Registry
    titles: list[str]
    render: Callable[[int, str, str], tuple[str, bytes]] | None = None
    refuse: Callable[[int, str], TesseraError | None] | None = None
    batches: list[int] | None = None


@dataclass(frozen=True)
class Granted:
    """What a mint granted in one Registry: `minted`, one per title granted, in order; `positions`, the index of each
    of those titles in `Wanting.titles`; `refused`, the refusal of each title left out, by index."""

    minted: list[Minted]
    positions: list[int]
    refused: dict[int, TesseraError]


@dataclass(frozen=True)
class First:
    """What a mint's first push did (`Allocator.mint_first`): `won`, what it granted in each Registry whose commit
    landed, by key, a Registry that lost absent; `heads`, every Ledger head its read-back brought; `started`, the clock
    when the push's cycle began, from which a lost Registry's retries count their budget; `landing`, what the push
    landed, which the retries' refusals name; `below`, the refusal of each Registry whose grant landed in the Ledger and
    is given to nobody (`Allocator._overtaken`)."""

    won: dict[str, Granted]
    heads: dict[str, str]
    started: float
    landing: Landing
    below: dict[str, LandedAbove]


WON, LOST, REFUSED = "won", "lost", "refused"
"""A ref's verdict after one push and its read-back (`Allocator._verdicts`)."""


@dataclass(frozen=True)
class Settled:
    """One attempt's outcome (`Allocator._attempt`): each ref's verdict, by key; every Ledger head the read-back
    brought; and what git answered for each key's write."""

    verdicts: dict[str, str]
    heads: dict[str, str]
    written: dict[str, Completed]


def _places(rows: Iterable[ledger.Row], files: Files | None) -> dict[int, str]:
    """The place of each of `rows`, by number, as `decide` reads them; `files`, None where nothing tells which file is gone."""
    return {row.number: ENDED if row.state in ledger.VACATED else row.locator if files is None or row.locator in files
            else GONE for row in rows}


def _unread(held: tuple[str, int] | None) -> tuple[str, int] | None:
    """What the name of a document that an act numbers by the counter holds, whichever file it is."""
    return None if held is None else held if held[0] == READ else (HELD, held[1])


def in_key_order(keys: Iterable[str]) -> list[str]:
    """`keys` in key order, by their bytes."""
    return sorted(keys, key=lambda key: key.encode("utf-8", "surrogateescape"))


def nobody_landed(*_: object) -> None:
    """What a write tells of a Ledger done where no caller writes files after it (`Allocator.write`'s and `mint`'s
    `landed`): nothing."""


def no_ids(key: str, result: object) -> Sequence[str]:
    return ()


@dataclass
class Landing:
    """What the pushes of one write landed so far (ADR-2.2, *One push for several ledgers*): `landed`, the ids each
    Ledger that landed was granted or recorded, by key; `several`, whether the write's first push carried more than
    one Ledger, so that a refusal names what landed."""

    landed: dict[str, list[str]] = field(default_factory=dict)
    several: bool | None = None

    def land(self, key: str, given: Sequence[str]) -> None:
        """The Ledger of `key` landed with what it was `given`, for this write and for the command (`acted.land`)."""
        self.landed[key] = list(given)
        acted.land(key, given)

    def pushed(self, count: int) -> None:
        """Record a push of `count` ledgers: the first push says whether the write carries several."""
        if self.several is None:
            self.several = count > 1

    def refuse(self, refused: TesseraError, missing: Sequence[str]) -> TesseraError:
        """`refused`, once a push of several ledgers was made, its every message ending `; already landed: <key> (<id>,
        <id>…)[; <key> (…)]…; not landed: <key>[, <key>]…`, `missing` the ledgers not landed, each list in key order,
        either part left out when it is empty (ADR-2.2, *A refusal stops the command*). A `ConvergenceRefusal` stays
        one, about the same Registry: for a write of one Ledger that landed, it names that one. Unchanged before any push, and
        for any other refusal of a write of one Ledger."""
        parts = []
        if self.landed:
            parts.append(f"already landed: {acted.listed(self.landed)}")
        if missing:
            parts.append(f"not landed: {', '.join(in_key_order(missing))}")
        if not parts or not self.several and not (self.landed and isinstance(refused, ConvergenceRefusal)):
            return refused
        tail = "".join(f"; {part}" for part in parts)
        diagnostics = [replace(diag, message=diag.message + tail) for diag in refused.diagnostics]
        error = TesseraError(diagnostics if refused.is_list else diagnostics[0])
        return ConvergenceRefusal(error, refused.registry) if isinstance(refused, ConvergenceRefusal) else error


@dataclass(frozen=True)
class Fetched:
    """A lazy fetch that ran (ADR-26.2.8): `view`, every ref of the view after it, as a judgement reads it
    (`Trusted.refs`), which a run compares with the view its judgement read to know whether the fetch moved anything;
    `scopes`, each declared foreign scope's store coordinate after it (`scopes.coordinate`, ADR-33.2.3), None for one
    never fetched, compared the same way; `refused`, by key, the refusal of each Ledger the fetch brought behind its
    mark or on another history, which the run ends on where it reads that Ledger no more (ADR-2.2, rule 1)."""

    view: dict[str, str]
    scopes: dict[str, str | None] = field(default_factory=dict)
    refused: dict[str, ConvergenceRefusal] = field(default_factory=dict)


class LedgerLost(ConvergenceRefusal):
    """A read refused because this clone's view of a Ledger holds neither its mark nor a head after it, nor one it can
    read at the mark (ADR-2.2, rule 1). Its `next:` is the fetch, or the repair itself in Local mode."""


@dataclass(frozen=True)
class Behind:
    """One Ledger read at its `mark` because the head of this clone's `view` is an ancestor of it (ADR-2.2, rule 1)."""

    registry: str
    view: str
    mark: str

    def to_json(self) -> dict[str, str]:
        return {"registry": self.registry, "view": self.view, "mark": self.mark}


@dataclass(frozen=True)
class Trusted:
    """A listing of the view as rule 1 of the High-water mark lets a command read it (ADR-2.2): `refs`, every ref of
    it, a Ledger behind its mark at the mark, and one that lost a grant this clone saw left out; `behind`, each of the
    first; `lost`, by key, the refusal each of the second gives its reader."""

    refs: dict[str, str]
    behind: tuple[Behind, ...] = ()
    lost: dict[str, LedgerLost] = field(default_factory=dict)
    copies: dict[str, ledger.Copy] = field(default_factory=dict)
    """Each copy of a Ledger that the view holds, by its ref's key, which no judgement reads (ADR-1.2)."""
    heads: dict[str, str] = field(default_factory=dict)
    """Each Ledger head as it stands in the view, by key, whatever its mark."""

    def first_lost(self) -> LedgerLost | None:
        """The refusal of the first lost Ledger, in key order; None when none is."""
        return next((self.lost[key] for key in in_key_order(self.lost)), None)

    def whole(self) -> dict[str, str]:
        """`refs`, refused at the first Ledger that lost a grant."""
        lost = self.first_lost()
        if lost is not None:
            raise lost
        return self.refs


LEVEL, BEHIND, OTHER, ABSENT, PRUNED = "level", "behind", "other", "absent", "pruned"
"""Where a Ledger head stands to its mark (`Allocator._standing`): at or after it; an ancestor of it; on another
history; no head; or unknown, git having pruned the mark's commit."""


@dataclass(frozen=True)
class Marked:
    """One Ledger's mark, `seen` at `counter`, and the `head` found for it, None for none, with where that head stands to
    the mark (`LEVEL` to `PRUNED`)."""

    registry: str
    seen: str
    counter: int
    head: str | None
    standing: str


def _listed_deleted(registry: str, cleared: ledger.Cleared | None) -> bool:
    return cleared is not None and any(name == ledger.ledger_ref(registry) for name, _ in cleared.deleted)


class Allocator:
    def __init__(self, git: Git, runtime: Runtime, state: DesiredState,
                 retry_seconds: float = DEFAULT_RETRY_SECONDS, pace: dict[str, Pace] | None = None,
                 rng: random.Random | None = None, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic, today: Callable[[], str] = ledger.today,
                 seen: Seen | None = None, lost: Callable[[], None] = nobody_told,
                 landings: Landings | None = None, known: Known | None = None):
        """`seen`, where the heads the current command read are recorded (`trusted`), None when no command records what
        it reads. `lost`, called once each attempt of a write has lost and
        the write goes on, so the engine tells the clients waiting on it (ADR-3.3.4). `landings`, what landed on the
        default branch, which every grant is judged against (`child`). `known`, what the engine knows of the Ledger
        commits of its clone."""
        self.asks = False
        """Whether the command asks a person before it puts a Ledger back, and so looks for the newest head of it that git
        holds (`_absent`)."""
        self.git = git
        self.lost = lost
        self.landings = landings
        self.seen = seen
        self.unmarked: OSError | None = None
        """Why the read-back of a push could not write a High-water mark (`read_back`)."""
        self.regressed: ConvergenceRefusal | None = None
        """The Ledger that the read-back of a push found gone to another history (`_settle`): what landed is told, and its files
        written, before the command is refused for it (ADR-2.2, *A refusal stops the command*)."""
        self.runtime = runtime
        self.state = state
        self.retry_seconds = retry_seconds
        self.pace = {} if pace is None else pace
        self._heads: dict[str, ledger.LedgerHead] = {}
        self._given: dict[str, Act] = {}
        self._unsettled: dict[str, list[tuple[str, str | None]]] = {}
        self._kept: dict[str, dict[str, int]] = {}
        self._releasing: dict[str, tuple[list[int], str]] = {}
        self._listing: dict[str, str] | None = None
        self._tip: str | None = None
        self._lacked = True
        self._holder = Holder(git, runtime, state.remote, Known() if known is None else known, self._every)
        self._held: dict[tuple[str, str | None, int | None], Held] = {}
        self.before: dict[str, str] = {}
        """The Ledger heads of the view as a plan found them, before its own fetch pruned any (`_absent`): an act has moved
        its marks to them, and a plan moves none."""
        self._began: dict[str, Any] | None = None
        """The marks as the fetch at work began (`fetched`); None while none is."""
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
        """Where this clone holds its view: the ledgers, the reset refs and the floors, as last
        fetched, or this clone's own in local mode."""
        if self.state.local_mode:
            return ledger.REF_PREFIX, RESET_PREFIX, FLOOR_PREFIX
        return (f"refs/tessera/fetched/{self.remote}/", f"{FETCHED_RESET_PREFIX}{self.remote}/",
                f"{FETCHED_FLOOR_PREFIX}{self.remote}/")

    def fetched_refs(self) -> dict[str, str]:
        """Every ref of the view (`_view_prefixes`) by full name, as it stands, in one `git for-each-ref`: what a
        fetch of Tessera's checks against the marks, and what the commands that repair a Ledger or a mark read (ADR-2.2).
        No answer rests on it: a command that answers reads `trusted`."""
        return self.git.refs(*self._view_prefixes(), ledger.cleared_ref(self.remote), *self._elsewhere())

    def _elsewhere(self) -> tuple[str, ...]:
        """In Local mode, where this clone holds its view of the floors and the witness of any remote (`counter`)."""
        return (FETCHED_FLOOR_PREFIX, ledger.FETCHED_CLEARED_PREFIX) if self.state.local_mode else ()

    def view_refs(self) -> dict[str, str]:
        """Every ref of the view as a judgement reads it (`trusted`), refused where a Ledger of it lost a grant this
        clone saw: what a judgement reads the ledgers and the floors from (`local_view`, `floors`)."""
        return self.trusted().whole()

    def local_view(self, refs: dict[str, str] | None = None) -> dict[str, str]:
        """Ledger heads by key as a judgement reads them, without touching the network: from `refs`, a listing of the
        view (`view_refs`, `Trusted.refs`), when given."""
        return self._ledgers_of(self.view_refs() if refs is None else refs)

    def fetched_view(self) -> dict[str, str]:
        """Ledger heads as the view holds them now, by key (`fetched_refs`)."""
        self._listing = self.fetched_refs()
        return self._ledgers_of(self._listing)

    def listed(self) -> dict[str, str]:
        """The view as this allocator last listed it, after its last fetch where it made one (`fetched_refs`): what a grant
        reads the floors and the clear's witness from, with no git process of its own."""
        if self._listing is None:
            self._listing = self.fetched_refs()
        return self._listing

    @deal.ensure(lambda self, registry, head, result: result >= (
        head.counter if head is not None else registry.counter_start - 1),
        message="a grant counts from no less than the Ledger's own counter")
    def counter(self, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None) -> int:
        """The counter a grant of `registry` counts from on `head`, None for a Ledger with no commit yet (ADR-2.2, *A grant
        counts from the greatest counter on record*): the Ledger's own, its prefix's floor or the clear's witness's,
        each as the horizon reads it; in Local mode, its own and those its view of any remote holds (ADR-13.2)."""
        own = head.counter if head is not None else registry.counter_start - 1
        listed, behind = self.listed(), ledger.behind(self.git, self.state.horizon)
        floor = self.floor_refs(listed).held.get(registry.prefix)
        if floor is not None and floor.counter > own:
            floor = floor.in_force(behind)
        witness = listed.get(ledger.cleared_ref(self.remote))
        cleared = ledger.read_cleared(self.git, witness) if witness is not None else None
        recorded = cleared.in_force(registry.prefix, behind) if cleared is not None else None
        elsewhere = ledger.fetched_counters(self.git, listed, registry.prefix, behind) if self.state.local_mode else ()
        return max(own, floor.counter if floor is not None else own, recorded if recorded is not None else own, *elsewhere)

    def numbers(self, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None, claimed: Collection[int] = (),
                start: int | None = None) -> Iterator[int]:
        """The numbers a grant of `registry` on `head` gives documents that state none, in order: above `start`, the counter
        and those the act claims (`claimed`) when None, over each that `decide` gives to none of them."""
        self.whole(registry.key)
        return following(max(self.counter(registry, head), *claimed, 0) if start is None else start,
                         self._taken_by(registry, head) | frozenset(claimed))

    def drafts_start(self, registry: Registry, head: ledger.LedgerHead, claimed: Collection[int]) -> int:
        """The number that the drafts of a validation follow, `claimed` those it takes of itself: the counter, or the greatest
        number that landed above it where the validation claims it, since it claims it first (ADR-2.2)."""
        counter, landed = self.counter(registry, head), self._landed(registry.key)
        above = landed.above(counter) if landed is not None else None
        return above if above in claimed else counter

    def _taken_by(self, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None) -> frozenset[int]:
        landed = self._landed(registry.key)
        return taken_numbers(self._names(registry.key), head.by_number() if head is not None else (), {
            *registry.reused_numbers, *((*landed.removed, *landed.gone) if landed is not None else ())}, self.held(registry, head).by_number)

    def _names(self, key: str) -> Files:
        """What the names hold in the storage of the Registry `key`, on the default branch and in the working tree."""
        return self.landings.files(key) if self.landings is not None else {}

    def whole(self, key: str) -> None:
        """Refuses `E-RESOLVE-SHALLOW` an act that gives numbers of the Registry `key` in a clone that lacks a part of the
        default branch's history, where a removed number may lie (ADR-2.2, *What was removed stays known*)."""
        landed = self._landed(key)
        reason = self.landings.cut() if landed is not None else None
        if reason is not None:
            raise TesseraError(shallow_error(ledger.ledger_ref(key), f"a number of {key}", reason))

    def _landed(self, key: str) -> LandedNumbers | None:
        return self.landings.of(key) if self.landings is not None else None

    def gives(self) -> None:
        """This run gives a number: it writes what it finds of the held heads (ADR-2.2). A plan, which reads refs that this
        clone does not hold, writes nothing."""
        if not self._holder.writes and not reads_overlaid():
            self._holder.writes = True
            self._held.clear()

    def held(self, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None, whole: bool = False) -> Held:
        """The Ledger heads that git still holds in this clone and that count beside `head` (ADR-2.2, *A Ledger head that git
        holds is on record too*): those that recorded a number above the counter, or every one when `whole`, for an act that
        reads what they gave to a draft or to a document that states its number."""
        key = registry.key
        above = None if whole else self.counter(registry, head)
        commit = head.commit if head is not None else None
        found = self._held.get((key, commit, None))
        if found is None:
            found = self._held.get((key, commit, above))
        if found is None:
            found = self._held[key, commit, above] = self.beside(key, head, self.listed(), above)
        return found

    def beside(self, key: str, head: ledger.LedgerHead | None, listed: dict[str, str], above: int | None = None) -> Held:
        """The heads of the Ledger `key` that git still holds beside `head`, None where it is gone, its records and its view
        read from `listed`; in Local mode, where git's own fetch writes no Ledger, none but the copies. A copy that names
        `key` counts by its ref, whatever git's log says of it, and is written nowhere (ADR-2.2, *A copy counts by its ref*)."""
        held = Held() if self.state.local_mode else self._holder.held(self._asked(key, head, listed), above)
        left = [copy.commit for copy in self.left_of(key, listed) if above is None or copy.counter > above]
        if not left:
            return held
        recorded, read = head.by_number() if head is not None else {}, ledger.read_heads(self.git, left)
        return held.beside(found for commit in read if (found := beyond(commit, read[commit], recorded)) is not None)

    def _asked(self, key: str, head: ledger.LedgerHead | None, listed: dict[str, str]) -> Asked:
        ref, viewed = self.view_ref(key), self.before.get(key)
        mark = {name: held for name, held in (self.runtime.high_water_read() or {}).items() if name == key}
        return Asked(key, head, ref, listed.get(ref), ledger.ledger_marks(self.git, mark).get(key, {}).get("ledger"),
                     partial(self._ended, key, listed), frozenset() if viewed is None else frozenset({viewed}))

    def _every(self) -> list[Asked]:
        """What each Ledger that the view holds is judged by, at the head it stands at."""
        listed = self.listed()
        read = ledger.read_heads(self.git, list(self._ledgers_of(listed).values()))
        return [self._asked(key, head, listed) for key, commit in self._ledgers_of(listed).items()
                if (head := read[commit]) is not None and head.registry == key]

    def _ended(self, key: str, listed: dict[str, str], commit: str, counter: int) -> bool:
        """Whether a purge or a clear recorded the end of the head `commit`, judged as a mark is (`_covered`)."""
        return self._covered(Marked(key, commit, counter, None, ABSENT), *self._covering(listed))

    def passed(self, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None, given: Collection[int],
               start: int | None = None) -> frozenset[int]:
        """The numbers that an act steps over because a Ledger head git holds records them or a name holds them, `given` those
        the counter gave it, counted from `start`, the counter on record when None."""
        start, last = self.counter(registry, head) if start is None else start, max(given, default=0)
        named = frozenset(number for number in held_by_name(self._names(registry.key)) if start < number < last)
        return self.held(registry, head).passed(start, given) | named - frozenset(given)

    def runs(self, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None, passed: Collection[int]
             ) -> tuple[Stepped, ...]:
        """`passed`, as the run says them, in order."""
        if not passed:
            return ()
        held = self.held(registry, head)
        recorded = [number for number in passed if number in held.by_number]
        places: dict[int, list[str]] = {}
        for place, name in self._names(registry.key).items():
            if name is not None and name[1] in passed and name[1] not in held.by_number:
                places.setdefault(name[1], []).append(registry.repo_path(place))
        return tuple(sorted((*held.runs(recorded), *(Named(number, tuple(sorted(paths, key=os.fsencode))) for number, paths in places.items())), key=lambda run: run.first))

    def _ledgers_of(self, refs: dict[str, str]) -> dict[str, str]:
        """The Ledger heads of `refs`, by key: no copy is among them (ADR-1.2)."""
        held = self._held_in(refs)
        copied = ledger.copies(self.git, held)
        return {key: oid for key, oid in held.items() if key not in copied} if copied else held

    def _held_in(self, refs: dict[str, str]) -> dict[str, str]:
        prefix = self._view_prefix()
        return {name[len(prefix):]: oid for name, oid in refs.items() if name.startswith(prefix)}

    # -- the copies of a Ledger under another name (ADR-1.2) ----------------------------------------------------

    def copies(self, refs: dict[str, str] | None = None) -> dict[str, ledger.Copy]:
        """Each copy among `refs`, a listing of the view (`listed` when None), by its ref's key."""
        return ledger.copies(self.git, self._held_in(self.listed() if refs is None else refs))

    def left_of(self, key: str | None, refs: dict[str, str] | None = None) -> list[ledger.Copy]:
        """The copies of `refs` (`copies`) that name `key`, or every one when None, the greatest counter first, then in ref
        order: none whose end is recorded (`_copy_ended`), which counts for nothing."""
        listed = self.listed() if refs is None else refs
        found = [copy for copy in self.copies(listed).values() if key is None or copy.of == key]
        if not found:
            return []
        ended = self._copy_ended(listed)
        return sorted((copy for copy in found if not ended(copy)),
                      key=lambda copy: (-copy.counter, copy.ref.encode("utf-8", "surrogateescape")))

    def _copy_ended(self, listed: dict[str, str]) -> Callable[[ledger.Copy], bool]:
        """Whether a purge or a clear of `listed` recorded the end of the Ledger that a copy names at the copy's counter or
        above, for each prefix it records (ADR-13.2), as the horizon reads it: past it, the key may have a later Ledger at a
        lower counter, whose copy that end says nothing of."""
        floors, cleared = self.floors(listed), self._covering(listed)[1]
        behind = ledger.behind(self.git, self.state.horizon)

        def recorded(copy: ledger.Copy, prefix: str) -> bool:
            floor = floors.get(prefix)
            if floor is not None and self._purged(copy.of, copy.counter, [floor]):
                return True
            return cleared is not None and copy.counter <= (cleared.in_force(prefix, behind) or 0) and (
                _listed_deleted(copy.of, cleared) or any(head == copy.value for _, head in cleared.deleted))

        return lambda copy: bool(copy.prefixes) and all(recorded(copy, prefix) for prefix in copy.prefixes)

    def copy_refusal(self, copy: ledger.Copy, own: bool = False, listed: dict[str, str] | None = None) -> TesseraError:
        """`E-ALLOC-REGRESSION` at the ref of `copy`, its `next:` the one way out of it (ADR-1.2): the deletion alone where
        nothing is lost with the copy, else the choice of whoever owns the numbers. `listed`, the view as the run fetched
        it; when None, the remote is asked now for the Ledger that the copy names. `own`, a ref of this clone's that waits
        to be published."""
        if listed is None:
            listed = self._asked_remote(copy.of)
        head = self._ledgers_of(listed).get(copy.of)
        ref, of = copy.ref, visible(copy.of) or "no key"
        deletion = self._deletion(ref, copy.value, own)
        why = ""
        if not KEY.match(copy.of) or ledger.contained(self.git, head, [copy.commit]) or self._copy_ended(listed)(copy):
            then = f"delete that copy: {deletion}"
        else:
            if head is None:
                why = (f"; {of} has no ledger, and a clone that saw it puts it back: {asking_command(self.git, self.state)}")
            floor = " --floor <a number above the last one given>" if head is None else ""
            ours = (f"tessr ledger reset {operand(copy.of)} --include {operand(copy.commit)}{floor} --plan"
                    if self.state.declares_ledger(copy.of) else f"declare {in_next(copy.of, 'the registry named above')} again and land it")
            then = f"if those numbers are this repository's: {ours}; if they are not: {deletion}"
        return fail("E-ALLOC-REGRESSION", ref, f"the ref holds a copy of the ledger of {of}, under another name{why}",
                    f"a ledger commit whose `registry` file names {copy.key}, or no ref",
                    f"{copy.commit}, the ledger of {of} at counter {copy.counter}", then)

    def _deletion(self, ref: str, value: str, own: bool = False) -> str:
        """The command that deletes `ref` while it holds `value`: on the remote, or in this clone, in Local mode or for one
        of its `own`."""
        return ledger.deletion(self.git, "" if own or self.state.local_mode else self.remote, ref, value)

    def _asked_remote(self, key: str) -> dict[str, str]:
        """The Ledger ref of `key`, the floors and the clear's witness as the remote holds them now, named as the view names
        them, their objects brought and no ref written; in Local mode, the view."""
        if self.state.local_mode:
            return self.fetched_refs()
        ref = ledger.ledger_ref(key) if KEY.match(key) else None
        listed = self.git.run("ls-remote", "--refs", self.remote, *([ref] if ref is not None else []),
                              f"{FLOOR_PREFIX}*", ledger.CLEARED_REF)
        if listed.returncode != 0:
            raise self._remote_error("listing the ledger and the floors failed", listed.stderr)
        found = {name: oid for oid, _, name in (line.partition("\t") for line in listed.lines)
                 if name in (ref, ledger.CLEARED_REF) or name.startswith(FLOOR_PREFIX)}
        missing = ledger.unheld(self.git, found)
        if missing:
            brought = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", self.remote, *missing)
            if brought.returncode != 0:
                raise self._remote_error("fetching the ledger and the floors failed", brought.stderr)
        return {self.view_ref(key) if name == ref else self.view_of(name): oid for name, oid in found.items()}

    def prefix_refusal(self, key: str, prefix: str, table: str, head: ledger.LedgerHead | None) -> TesseraError | None:
        """`E-CONVERGE-PREFIX` of the Registry `key`, declared in `table`, that would take `prefix` while a copy of another
        Registry's Ledger records it (ADR-1.2); None where its own Ledger, `head`, records it."""
        if head is not None and prefix in head.prefixes:
            return None
        copy = next((copy for copy in self.left_of(None) if copy.of != key and prefix in copy.prefixes), None)
        return None if copy is None else fail(
            "E-CONVERGE-PREFIX", f"{table}.prefix", f"the prefix {prefix} is recorded by {copy.ref}, a copy of the ledger of "
            f"{visible(copy.of)}", "a prefix no other ledger records", f'prefix = "{prefix}" under {table}',
            "choose another prefix", path=NOWHERE)

    def own_ledgers(self, own: dict[str, str]) -> tuple[dict[str, str], dict[str, ledger.Copy]]:
        """The ledgers of `own`, this clone's own refs (`own_refs`), by key, and the copies among them, never published."""
        held = {name[len(ledger.REF_PREFIX):]: oid for name, oid in own.items() if name.startswith(ledger.REF_PREFIX)}
        copied = ledger.copies(self.git, held)
        return {key: oid for key, oid in held.items() if key not in copied}, copied

    def trusted(self) -> Trusted:
        """The view as a judgement may read it: the one place that decides whether a Ledger is read (ADR-2.2, rule 1 of
        the High-water mark, AC-628), by the standing (`_marked`) the check of a fetch reads too
        (`refusals`). A head at or after its mark is read; one behind it is read at the mark; else the Ledger is lost,
        and only a caller that names what it does without it reads `refs`, every other one `whole`. A mark a floor or
        the clear's witness covers, and one that awaits publication, judge nothing (`_uncovered`), nor does any while
        the High-water file does not read: the head is then read as it stands. Rule 2's record: each head read, one read at its
        mark included, is added to `seen` with the mark that it was judged by, for the engine to settle before the command
        answers (`settle`)."""
        listed = self._listing = self.fetched_refs()
        marks = self.runtime.high_water_read()
        heads, copied = self._ledgers_of(listed), self.copies(listed)
        if marks is None:
            return Trusted(listed, copies=copied, heads=heads)
        refs, behind, lost = dict(listed), [], {}
        for mark in self._uncovered(marks, heads, listed):
            name = f"{self._view_prefix()}{mark.registry}"
            if mark.standing == BEHIND:
                refs[name] = mark.seen
                behind.append(Behind(mark.registry, mark.head, mark.seen))
            else:
                refs.pop(name, None)
                lost[mark.registry] = self._lost(mark, listed)
        if self.seen is not None:
            self.seen.update({(key, head): marks.get(key, {}).get("ledger") for key, head in self._ledgers_of(refs).items()})
        return Trusted(refs, tuple(behind), lost, copied, heads)

    def _lost(self, mark: Marked, listed: dict[str, str]) -> LedgerLost:
        """What a reader of a lost Ledger is refused with (ADR-2.2, rule 1): the fetch as its `next:`, since the Ledger
        may be repaired by now; in Local mode, which fetches nothing, the refusal that repairs it (`_regression`)."""
        if self.state.local_mode:
            return LedgerLost(self._regression(mark, listed), mark.registry)
        return LedgerLost(fail("E-ALLOC-REGRESSION", ledger.ledger_ref(mark.registry), REGRESSED,
                               f"{mark.seen} or a descendant", mark.head or "no ref", FETCH_NEXT), mark.registry)

    def level(self, behind: Behind) -> str:
        """The `next:` that ends the reading of `behind` at its mark: the fetch, or in Local mode the update that puts
        the mark back."""
        return level_next(behind.to_json(), self.state.local_mode)

    def _marked(self, marks: dict, heads: dict[str, str]) -> list[Marked]:
        """Where the head in `heads` of each Ledger of `marks` stands to its mark, in key order; a mark on a copy is none."""
        apart = {key: mark for key, mark in marks.items() if heads.get(key) != mark["ledger"]}
        copied = apart.keys() - ledger.ledger_marks(self.git, apart).keys() if apart else ()
        marks = {key: mark for key, mark in marks.items() if key not in copied}
        differing = [heads[key] for key, mark in marks.items() if key in heads and heads[key] != mark["ledger"]]
        read = ledger.read_heads(self.git, differing) if differing else {}
        return [Marked(key, marks[key]["ledger"], marks[key]["counter"], heads.get(key),
                       self._standing(marks[key], heads.get(key), read)) for key in sorted(marks)]

    def _standing(self, mark: dict, head: str | None, read: dict[str, ledger.LedgerHead | None]) -> str:
        """Where `head` stands to `mark`. A Ledger's counter never falls along its history, so a head whose counter is
        the greater is asked only whether it descends, and one whose counter is the lesser only whether it leads up."""
        seen = mark["ledger"]
        if head == seen:
            return LEVEL
        if not self.git.has_commit(seen):
            return PRUNED
        if head is None:
            return ABSENT
        found = read.get(head)
        counter = mark["counter"] if found is None else found.counter
        if counter >= mark["counter"] and ledger.descends(self.git, head, seen):
            return LEVEL
        if counter <= mark["counter"] and ledger.descends(self.git, seen, head):
            return BEHIND
        return OTHER

    def _uncovered(self, marks: dict, heads: dict[str, str], listed: dict[str, str]) -> list[Marked]:
        """Each mark the heads of the view are not at or after, in key order, but one that no longer counts
        (`_covered`) and one whose Ledger this clone has yet to publish (`_awaiting_publication`), judged by its
        publication."""
        short = [mark for mark in self._marked(marks, heads) if mark.standing != LEVEL]
        if not short:
            return []
        awaiting = self._awaiting_publication(marks, heads)
        covering = self._covering(listed)
        return [mark for mark in short if mark.registry not in awaiting and not self._covered(mark, *covering)]

    def _covering(self, listed: dict[str, str]) -> tuple[list[ledger.Floor], ledger.Cleared | None]:
        """What can cover a mark, read from `listed`: every floor, each purge read, and the clear's witness."""
        witness = listed.get(ledger.cleared_ref(self.remote))
        return (list(self.floors(listed, whole=True).values()),
                ledger.read_cleared(self.git, witness) if witness is not None else None)

    def _covered(self, mark: Marked, floors: list[ledger.Floor], cleared: ledger.Cleared | None) -> bool:
        return (self._purged(mark.registry, mark.counter, floors)
                or self._cleared(mark.registry, mark.seen, mark.counter, cleared))

    def own_refs(self) -> dict[str, str]:
        """This repository's own ledgers, floors and clear's witness, by full name, in one `git for-each-ref`: in a clone of
        a remote, what Local mode left."""
        return self.git.refs(ledger.REF_PREFIX, FLOOR_PREFIX, ledger.CLEARED_REF)

    def _own_records(self, own: dict[str, str]) -> list[tuple[str, ledger.Floor | ledger.Cleared | None,
                                                               ledger.Floor | ledger.Cleared | None, str | None]]:
        """Each floor and the clear's witness of `own`, this clone's own refs, made in Local mode (ADR-13.2): its ref, what it
        records, None where it does not read, the remote's record of that ref in the view, None where there is none or it does
        not read, and where the view holds the ref."""
        if self.state.local_mode or all(name.startswith(ledger.REF_PREFIX) for name in own):
            return []
        listed = self.listed()
        theirs, at = self.floor_refs(listed).held, listed.get(self.view_of(ledger.CLEARED_REF))
        mine = ledger.read_floors(self.git, own, FLOOR_PREFIX)
        out = [(ref := ledger.floor_ref(prefix), mine.held.get(prefix), theirs.get(prefix), listed.get(self.view_of(ref)))
               for prefix in sorted({*mine.held, *mine.unread})]
        return out if ledger.CLEARED_REF not in own else [
            *out, (ledger.CLEARED_REF, ledger.read_cleared(self.git, own[ledger.CLEARED_REF]),
                   ledger.read_cleared(self.git, at) if at is not None else None, at)]

    def unpublished(self, own: dict[str, str] | None = None) -> dict[str, tuple[ledger.BuiltCommit | str, str | None]]:
        """The records of `own` (`_own_records`; `own_refs` when None) that the remote's do not hold, by ref: what publishes
        each, its commit, or the one that joins it to the remote's, and where the view holds that ref. Refused where one of
        the two does not read."""
        out: dict[str, tuple[ledger.BuiltCommit | str, str | None]] = {}
        own = self.own_refs() if own is None else own
        for ref, mine, held, at in self._own_records(own):
            if mine is None or at is not None and held is None:
                raise ledger.unread_record(ref, own[ref] if mine is None else at)
            if held is None or not held.holds(mine):
                out[ref] = mine.commit if held is None else held.joined(self.git, mine), at
        return out

    def view_of(self, ref: str) -> str:
        """Where this clone holds its view of the remote's `ref`, a floor or the clear's witness."""
        return ledger.cleared_ref(self.remote) if ref == ledger.CLEARED_REF else \
            f"{self._view_prefixes()[2]}{ref[len(FLOOR_PREFIX):]}"

    def carried(self, own: dict[str, str] | None = None) -> dict[str, tuple[str, str | None]]:
        """`unpublished`, each commit in the object database, for the push that carries it."""
        out = {}
        for ref, (made, stood) in self.unpublished(own).items():
            if isinstance(made, ledger.BuiltCommit):
                made.write(self.git)
                made = made.commit
            out[ref] = made, stood
        return out

    def local_ledgers(self) -> dict[str, str]:
        """Ledgers living in this repository's own `refs/tessera/alloc/*` (local mode, or awaiting publishing)."""
        return self.own_ledgers(self.git.refs(ledger.REF_PREFIX))[0]

    def floors(self, refs: dict[str, str] | None = None, whole: bool = False, read: ledger.Floors | None = None
               ) -> dict[str, ledger.Floor]:
        """Every floor a purge left, as last fetched (or local), by prefix, as the horizon reads it
        (`Floor.in_force`, ADR-6.2): a purge whose commit lies at or behind the Desired state's horizon is not read, and
        a floor none of whose purges is left is none; every purge read when `whole`. From `refs`, a listing of the view
        (`view_refs`), when given. A ref whose name is no prefix (`declare.PREFIX`) is no floor, and is not read; nor
        is a ref at a prefix's name holding no floor commit of it, which `floor_refs` names (ADR-13.2). From `read`,
        the view's floor refs `floor_refs` read, when given."""
        start, lies_behind = self.state.horizon, ledger.behind(self.git, self.state.horizon)
        found = {}
        for prefix, floor in (self.floor_refs(refs) if read is None else read).held.items():
            read = floor if whole or start is None else floor.in_force(lies_behind)
            if read is not None:
                found[prefix] = read
        return found

    def floor_refs(self, refs: dict[str, str] | None = None) -> ledger.Floors:
        """The floor refs of the view, as last fetched (or local), read (`ledger.read_floors`, ADR-13.2): each floor,
        every purge read, and each ref at a prefix's name holding no floor commit of it. From `refs`, a listing of the
        view (`view_refs`), when given."""
        prefix = self._view_prefixes()[2]
        return ledger.read_floors(self.git, self.git.refs(prefix) if refs is None else refs, prefix)

    def floor_refusal(self, key: str, prefix: str, *views: dict[str, str], read: ledger.Floors | None = None
                      ) -> TesseraError | None:
        """The refusal of a write under the Registry `key` of prefix `prefix` (ADR-13.2, *A floor ref holding no floor
        commit*): `E-ALLOC-REGRESSION` at the first floor ref of the view, in ref order, holding no floor commit of
        `prefix` or of a prefix the Ledger head of `key` records in one of `views`, Ledger heads by key (the view's,
        `local_view`, when none is given); None when none does. No Ledger head is read while the view holds no such
        ref. From `read`, the view's floor refs `floor_refs` read, when given."""
        floors = self.floor_refs() if read is None else read
        if not floors.unread:
            return None
        commits = [view[key] for view in (views or (self.local_view(),)) if key in view]
        recorded = [name for commit in commits if (head := ledger.read_head(self.git, commit)) is not None
                    for name in head.prefixes]
        return floors.refusal([prefix, *recorded])

    def floor_counter(self, prefix: str) -> int | None:
        floor = self.floors().get(prefix)
        return floor.counter if floor is not None else None

    def fetch(self) -> dict[str, str]:
        """Refresh the view of every ledger head, of every reset ref and of every floor, and the default branch beside
        them, which a grant is judged against (`landed_refusal`), and refuse a regression. A High-water file that does not read is refused first, before any fetch
        (`E-ALLOC-MARK`, ADR-34.2.7), and each mark the command read a head ahead of moves first (`move_marks`)."""
        self.runtime.high_water()
        self.move_marks()
        own = None if self.state.local_mode else self.settle_published()
        address = None if self.state.local_mode else self._begun()

        def brought() -> dict[str, str]:
            if not self.state.local_mode:
                result = self.git.run("fetch", "--quiet", "--no-tags", "--prune", "--no-write-fetch-head",
                                      "--no-auto-maintenance", "--no-write-commit-graph", self.remote,
                                      *ledger.branch_refspecs(self.remote, self.state.default_branch),
                                      *ledger.fetch_refspecs(self.remote))
                if result.returncode != 0:
                    raise self._remote_error("fetching the counter refs failed", result.stderr)
            listed = self.reread()
            self.accept(listed, own)
            if not self.state.local_mode:
                self.runtime.fetch_answered(self.remote, address, self._tip, self._ledgers_of(listed))
            return listed

        heads = self._ledgers_of(self.fetched(brought))
        self.observe(heads)
        return heads

    def fetched(self, bring: Callable[[], T]) -> T:
        """What `bring` answers, a fetch and what judges the heads it brought: judged by the marks that stand as it begins,
        and run again each time one of them moved meanwhile to a head that it did not bring (`MarkMoved`, ADR-2.2). It ends:
        each turn but the last needs a head newer than the turn before."""
        outer = self._began
        try:
            while True:
                self._began = self.runtime.high_water()
                try:
                    return bring()
                except MarkMoved:
                    continue
        finally:
            self._began = outer

    def _still(self, marks: dict[str, Any], registries: Iterable[str]) -> None:
        """Raise `MarkMoved` where the mark of one of `registries` is not in `marks` what it was as the fetch began."""
        if self._began is not None and any(marks.get(key) != self._began.get(key) for key in registries):
            raise MarkMoved

    def reread(self) -> dict[str, str]:
        """`fetched_refs` just after a fetch, this allocator's or a convergence's, in one listing with the default branch it
        brought: what a grant is judged on from then (`listed`, `landings`)."""
        branch = source_ref(self.state.default_branch, self.state.remote)
        listed = self.git.refs(*self._view_prefixes(), ledger.cleared_ref(self.remote), *self._elsewhere(), branch)
        self._tip = listed.pop(branch, None)
        self._listing = listed
        if self.landings is not None:
            self.landings.moved(self._tip)
        return listed

    def move_marks(self) -> None:
        """Rule 2 of the High-water mark before a fetch (ADR-2.2, *The next command moves the mark before it fetches*):
        each mark behind a head the command read (`seen`) moves now, so one a push could not write stands before the
        remote is read again. The `OSError` of a mark that cannot be written is raised."""
        if self.seen:
            self.settle(self.seen)
            self.seen.clear()

    def settle(self, seen: Seen) -> list[str]:
        """Rule 2 for the heads that a command read (`seen`), before it answers: `follow`, refused at a head that neither
        leads up to its mark nor descends from it, where that mark is no more the one the head was read by."""
        return self.follow(seen, self._refuse_unheld)

    def raise_marks(self, heads: dict[str, str]) -> list[str]:
        """Rule 2 for `heads`, Ledger heads of the view by key that an act finds before its fetch, which can prune them:
        `follow`, a head of another history than its mark left to what that fetch judges."""
        marks = self.runtime.high_water_read() or {}
        return self.follow({(key, head): marks.get(key, {}).get("ledger") for key, head in heads.items()})

    def follow(self, heads: Seen, refuse: Callable[[Marked], None] = lambda _: None) -> list[str]:
        """Move the mark of each Ledger of `heads` to its head where that descends from it, or where there is none (ADR-2.2,
        rule 2): judged by the mark that the High-water file holds, and again each time that mark moved before the write.
        A mark that is gone since the head was read is left so: its Ledger was ended. `refuse` is told each head of another
        history than a mark that moved since. None moves while the file does not read, nor while a line of Tessera's stands
        under another remote or names another remote's view (`fetchlines.foreign`): the view may then hold what that remote
        served. Answers the keys moved. It ends: each turn but the last needs a mark that moved during the one before."""
        moved: list[str] = []
        left = sorted(heads.items(), key=lambda item: item[0])
        while left:
            turn: dict[str, tuple[str, str | None]] = {}
            waiting = [((registry, head), judged) for (registry, head), judged in left
                       if turn.setdefault(registry, (head, judged)) != (head, judged)]
            moves = self._following(turn, refuse)
            written = advance(self.runtime, moves)
            moved += written
            left = sorted([*waiting, *(((move.registry, move.head), turn[move.registry][1]) for move in moves
                                       if move.registry not in written)], key=lambda item: item[0])
        return moved

    def reset_mark(self, registry: str, commit: str, counter: int, planned: str | None) -> None:
        """The mark of `registry` after the clone's own reset landed as `commit` (ADR-2.2, rule 2): moved to it from `planned`,
        the mark that its plan read, whatever history that one is of; from one that moved since, as a command that read
        `commit` moves it, and refused as that one is (`settle`)."""
        if not self.runtime.move_high_water(registry, planned, commit, counter):
            self.settle({(registry, commit): planned})

    def purge_mark(self, registry: str, planned: str | None, ended: str | None) -> None:
        """No mark of `registry` after the clone's own purge landed: ended where it is still `planned`, the one that the
        purge's plan read, or is at or before `ended`, the head it deleted, whose numbers its floor holds. One that a read
        moved past them since stays: the floor holds no number that this read told."""
        while (mark := self.runtime.high_water().get(registry)) is not None:
            at = mark["ledger"]
            if at not in (planned, ended) and not (
                    ended is not None and self.git.has_commit(at) and self.git.is_ancestor(at, ended)):
                return
            if self.runtime.end_high_water(registry, at):
                return

    def _following(self, heads: dict[str, tuple[str, str | None]], refuse: Callable[[Marked], None]) -> list[Advance]:
        """The moves of the marks that `heads` takes further, each by the mark that stands now: by key, a head and the mark
        that it was read by. The heads are read together, whatever their number."""
        marks = self.runtime.high_water_read()
        if marks is None:
            return []
        reached = {key: head for key, (head, judged) in heads.items()
                   if (marks[key]["ledger"] != head if key in marks else judged is None)}
        for stands in self._marked({key: marks[key] for key in reached if key in marks}, reached):  # none for a mark on a copy
            if stands.standing != LEVEL:
                if stands.standing != BEHIND and stands.seen != heads[stands.registry][1]:
                    refuse(stands)
                del reached[stands.registry]
        if not reached or not self.state.local_mode and fetchlines.foreign(self.git, self.remote):
            return []
        read = ledger.read_heads(self.git, list(reached.values()))
        return [Advance(key, marks[key]["ledger"] if key in marks else None, head, found.counter)
                for key, head in reached.items() if (found := read[head]) is not None and found.registry == key]

    def _refuse_unheld(self, mark: Marked) -> None:
        """Refuse a read whose head is of another history than `mark`, which moved since, as rule 1 refuses one: no mark holds
        the numbers that it tells. None where that mark judges nothing (`_uncovered`), nor where a floor or the clear's
        witness holds those numbers, the Ledger that gave them having ended (`_covered`)."""
        listed = self.fetched_refs()
        marks = {mark.registry: {"ledger": mark.seen, "counter": mark.counter}}
        if not self._uncovered(marks, {mark.registry: mark.head}, listed):
            return
        found = ledger.read_head(self.git, mark.head)
        if found is not None and self._covered(replace(mark, seen=mark.head, counter=found.counter), *self._covering(listed)):
            return
        raise self._lost(mark, listed)

    def mark_refusal(self, given: str) -> TesseraError:
        """`E-ALLOC-MARK` of a push whose read-back could not write a mark (`unmarked`, ADR-2.2): `given`, what
        landed."""
        return fail("E-ALLOC-MARK", self.runtime.high_water_location(), f"{given}, and this clone's high-water mark is not "
                    "written", "the mark of each ledger at the head this clone saw", said(self.unmarked), MARK_AGAIN.get())

    def _stop(self, landing: Landing, missing: Sequence[str]) -> Exception | None:
        """What ends a write once the files of what landed are written: a Ledger that regressed meanwhile, then a mark that
        could not be written; None where the write goes on."""
        if self.regressed is not None:
            return landing.refuse(self.regressed, missing)
        return None if self.unmarked is None else self._unmarked(landing, missing)

    def _unmarked(self, landing: Landing, missing: Sequence[str]) -> Exception:
        """What stops a write whose mark could not be written, once the files of what landed are: `mark_refusal`, naming
        each number that landed, those of a commit that a counter on record held in part too (`_landed_in_part`), and each
        Ledger of `missing` that did not; where nothing landed, the `OSError`."""
        stands, taken = self._landed_in_part()
        if not landing.landed and not stands and not taken:
            return self.unmarked
        given = [", ".join(landing.landed[key]) or f"the ledger of {key}" for key in in_key_order(landing.landed)]
        said_of = [f"{', '.join(given)} landed"] if given else []
        if stands:
            said_of.append(f"{', '.join(stands)} landed with no file written")
        if taken:
            said_of.append(f"{', '.join(taken)} landed, not yours: recorded before by a purge or a clear")
        return landing.refuse(self.mark_refusal("; ".join(said_of)), [key for key in missing if key not in self._unsettled])

    def _landed_in_part(self) -> tuple[list[str], list[str]]:
        """The ids that the commits of `_unsettled` gave, which no act was told: those that stand, then those a counter on
        record holds (`_taken`), which are another document's."""
        stands: list[str] = []
        held: list[str] = []
        for key in in_key_order(self._unsettled):
            registry = self.state.registries.get(key) or self.state.names
            for commit, parent in self._unsettled[key]:
                taken = self._taken(key, commit, parent)
                for number in sorted(self._given[commit].given.places):
                    (held if number in taken else stands).append(registry.entry_id(number))
        return stands, held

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
        one the run started with. Once fetched, every head is checked against this clone's high-water mark: the marks move
        where none refuses (`accept`), else none does, and the answer holds each refusal (`Fetched.refused`): the fetch
        ran, and the run reads what rule 1 of ADR-2.2 lets it read. It answers for the default branch as `state` located it
        before the fetch, which brings none (`Runtime.fetch_answered`). A mark that cannot be written fails no read. In local
        mode there is nothing to fetch, and with no time left git is not started: None."""
        if self.state.local_mode or seconds <= 0:
            return None
        self.runtime.high_water()
        deadline = time.monotonic() + seconds
        own = self.settle_published()
        address = self._begun()

        def brought() -> tuple[dict[str, str], dict[str, ConvergenceRefusal]] | None:
            left = deadline - time.monotonic()
            result = None if left <= 0 else self.git.run_within(
                left, "fetch", "--atomic", "--quiet", "--no-tags", "--prune", "--no-write-fetch-head",
                "--no-auto-maintenance", "--no-write-commit-graph", self.remote, *ledger.fetch_refspecs(self.remote))
            if result is None or result.returncode != 0:
                return None
            listed = self.fetched_refs()
            self.runtime.fetch_answered(self.remote, address, self.state.coordinate, self._ledgers_of(listed))
            refused = self.refusals(listed, self.runtime.high_water())
            if not refused:
                try:
                    self.accept(listed, own)
                except OSError as failed:
                    self._mark_failed(failed)
            return listed, refused

        found = self.fetched(brought)
        if found is None:
            return None
        listed, refused = found
        self.observe(self._ledgers_of(listed))
        return Fetched(self.trusted().refs, refused=refused)

    def confirm_default_branch(self) -> None:
        """Ask the remote which branch its HEAD names, and refuse unless it is a branch the remote holds and the one the
        clone records, which the desired state was located by: convergence calls it before it writes a ledger
        ref, so a stale record never publishes ledgers for a declaration the remote's default branch does not hold."""
        listed = self.git.run("ls-remote", "--symref", self.remote, "HEAD")
        if listed.returncode != 0:
            raise self._remote_error("asking the remote for its HEAD failed", listed.stderr)
        self.refuse_other_default(listed.lines, self.remote, self.state.default_branch, set_head_next(self.remote))

    @staticmethod
    def refuse_other_default(listed: list[str], remote: str, branch: str, repoint: str) -> None:
        """Refuse `E-CONFIG-SOURCE` unless `listed`, the lines `git ls-remote --symref <remote> HEAD` printed, says that the
        remote's HEAD names `branch`, the one the clone records, and that the remote holds it; `repoint` is the `next:`
        where it names another branch."""
        records = [line.split("\t") for line in listed]
        target = next((fields[0].removeprefix("ref: ") for fields in records
                       if len(fields) == 2 and fields[1] == "HEAD" and fields[0].startswith("ref: ")), None)
        resolved = any(len(fields) == 2 and fields[1] == "HEAD" and not fields[0].startswith("ref: ")
                       for fields in records)
        ref = head_ref(remote)
        expected = f"{describe(branch)}, the branch {ref} names"
        if target is None or not resolved or not target.startswith("refs/heads/"):
            found = ("a HEAD naming no branch the remote holds" if target is None else
                     f"a HEAD naming {target}, which the remote does not hold" if not resolved else
                     f"a HEAD naming {target}, which is no branch")
            raise fail("E-CONFIG-SOURCE", ref, f"the remote {remote} names no branch it holds as its default branch",
                       expected, found, f"if the remote is on a hosting service: make {branch_in_next(branch)} its default branch in the service's "
                       f"settings; if it is a bare repository: git -C <its path> symbolic-ref HEAD "
                       f"refs/heads/{operand(branch)}")
        named = target.removeprefix("refs/heads/")
        if named != branch:
            raise fail("E-CONFIG-SOURCE", ref, f"the remote {remote}'s HEAD names another branch than the clone "
                       "records", expected, f"{describe(named)}, the branch the remote's HEAD names",
                       repoint)

    def held_remotely(self, keys: list[str]) -> frozenset[str]:
        """Those of `keys` whose Ledger the remote holds, asked of it by one bounded `ls-remote`, for a plan, which
        fetches nothing, in a clone whose view holds none of them; every one of them when it does not answer, since
        nothing then shows one missing."""
        refs = {ledger.ledger_ref(key): key for key in keys}
        listed = self.git.run_within(ASK_SECONDS, "ls-remote", self.remote, *refs)
        if listed is None or listed.returncode != 0:
            return frozenset(keys)
        return frozenset(refs[line.partition("\t")[2]] for line in listed.lines
                         if line.partition("\t")[2] in refs)

    def landed_refusal(self, key: str, head: ledger.LedgerHead, given: Given) -> LandedAbove | None:
        """`E-ALLOC-LANDED` of an act that gives `given` on `head`, the Ledger of `key` (ADR-2.2, AC-621);
        None where it may (`LandedNumbers.stops`)."""
        found = self._landed(key)
        if found is None:
            return None
        counter = self.counter(self.state.registries[key], head)
        stopped = found.beside(row.locator for row in head.rows).stops(given, counter)
        return None if stopped is None else LandedAbove(self.landings.refusal(key, counter, stopped))

    def taken_refusal(self, head: ledger.LedgerHead, new: Iterable[ledger.Row],
                      taken: Callable[[Taken], Exception] | None) -> Exception | None:
        """What `taken` refuses of the rows `new` added to `head`, where another Entry holds the place of one (ADR-2.2,
        AC-626); None where every place is free. A row recorded removed takes no place, one of `new` that returns has its own,
        and the Global registry's rows are held by their names."""
        if head.registry not in self.state.registries:
            return None
        added = [row for row in new if row.state != ledger.REMOVED]
        returning = {row.number for row in added}
        found = Places(row for row in head.rows if row.number not in returning).taken(added)
        if found is None:
            return None
        if taken is None:
            raise ValueError(f"an act that adds rows to {head.registry} names the refusal of a place that is taken")
        return taken(found)

    def next_landed(self, key: str, head: ledger.LedgerHead) -> LandedAbove | None:
        """`landed_refusal` of the next number of `head`, given to a document that states none."""
        registry = self.state.registries.get(key)
        return None if registry is None else self.landed_refusal(key, head, Given({
            next(following(self.counter(registry, head), registry.reused_numbers)): ""}))

    def next_refused(self, keys: Iterable[str], heads: dict[str, str]) -> tuple[dict[str, str], dict[str, LandedAbove]]:
        """The heads a grant of the next number of each Ledger of `keys` goes on from, and the refusal of each it may not
        give one of (`next_landed`), judged on `heads`, then on a second fetch before any is refused."""

        def refused(heads: dict[str, str]) -> dict[str, LandedAbove]:
            judged = {key: self.head(key, heads) for key in keys}
            found = {key: self.next_landed(key, head) for key, head in judged.items() if head is not None}
            return {key: refusal for key, refusal in found.items() if refusal is not None}

        if not refused(heads):
            return heads, {}
        heads = self.fetch()
        return heads, refused(heads)

    def _overtaken(self, commits: dict[str, tuple[str, str]], heads: dict[str, str]) -> dict[str, LandedAbove]:
        """The refusal of each grant that its read-back `heads` shows given to nobody (ADR-2.2, *Every grant compares again
        on its read-back*): of `commits`, by key, the commit that landed with the head it was built on, those that gave a
        number (`child`) and that a name or a number of the default branch overtakes (`stands`). A remote lists its
        branches before the refs of Tessera, so the Ledger that read-back brings holds each number its default branch
        shows, where nothing was lost."""
        below: dict[str, LandedAbove] = {}
        for key, (commit, parent) in commits.items():
            act = self._given.pop(commit, None)
            landed = self._landed(key) if act is not None else None
            if landed is None:
                continue
            registry, head = self.state.registries[key], self._read_head(key, heads[key])
            counter, rows = self.counter(registry, head), _places(head.rows, landed.names)
            kept = landed.gone | registry.reused_numbers
            removed = landed.removed.keys() | kept
            if grants_stand(act.grants, act.files, landed.names, rows, counter, removed, kept, act.recorded):
                continue
            lost = first_lost(act.grants, act.files, landed.names, removed, act.recorded)
            number = landed.above(counter) if lost is None else lost.number
            below[key] = LandedAbove(self.landings.refusal(key, self.counter(registry, self._read_head(key, parent)), number,
                                                           act.given.places.get(number)), settled=True)
        return below

    def _remote_error(self, message: str, stderr: bytes):
        return fail("E-ALLOC-REMOTE", self.remote, message, "a reachable remote that accepts refs/tessera/*",
                    stderr.decode("utf-8", "replace").strip() or "no output from git",
                    f"if this clone should reach the remote: git ls-remote {operand(self.remote)}; {OFFLINE}" if DRAFTS.get() else
                    f"check that this clone reaches the remote: git ls-remote {operand(self.remote)}; once it answers, run "
                    "the command again")

    def accept(self, listed: dict[str, str], own: dict[str, str] | None = None) -> None:
        """Refuse any ledger of `listed`, the view as a fetch left it (`fetched_refs`), that is not the last-seen head or
        a descendant of it (`verify`), then record the new heads. A last-seen head that a floor records as purged, or an
        ancestor of one, is dropped instead: the floor holds every number it granted; so is one the clear's witness
        lists as deleted (ADR-13): a reinstall reads the numbers again from history.
        The High-water file is there from then on, whatever the remote holds (`Runtime.record_fetch`). What this clone kept
        of its own while it waited to be published, and the remote now holds, is deleted: `own`, those refs (`own_refs`),
        where the caller has read them."""
        marks, heads = dict(self.runtime.high_water()), self._ledgers_of(listed)
        self.verify(listed, marks)
        refs = {} if self.state.local_mode else self.own_refs() if own is None else own
        waiting = self.own_ledgers(refs)[0]
        awaiting = self._awaiting_publication(marks, heads, waiting)
        stands = self._marked(marks, heads)
        ended = [mark.registry for mark in stands if mark.standing != LEVEL and mark.registry not in awaiting]
        for registry in (*ended, *sorted(marks.keys() - {mark.registry for mark in stands})):  # the last, marks on a copy
            if not self.runtime.end_high_water(registry, marks.pop(registry)["ledger"]):
                raise MarkMoved
        for registry in sorted(heads):
            head = heads[registry]
            judged = marks.get(registry, {}).get("ledger")
            if registry in awaiting or judged == head:
                continue
            found = ledger.read_head(self.git, head)
            if found is not None and not self.runtime.move_high_water(registry, judged, head, found.counter):
                raise MarkMoved
        if not self.state.local_mode:
            self._drop(refs, [ledger.ledger_ref(registry) for registry in self._published(waiting, heads)])
            self._drop(refs, [ref for ref, mine, held, _ in self._own_records(refs)
                              if None not in (mine, held) and held.holds(mine)])
            self.runtime.record_fetch()

    def _drop(self, own: dict[str, str], names: Iterable[str]) -> None:
        """Delete each of `names`, refs of this clone's own at the commits of `own`, which the remote holds."""
        for name in names:
            self.git.run("update-ref", "-d", name, own[name])

    def settle_published(self) -> dict[str, str]:
        """This clone's own refs (`own_refs`) before a fetch prunes the view, each Ledger ref deleted that the view shows was
        published, as an older build left it, its mark moved to that view first but by a plan (ADR-2.2, *A Ledger that was
        published waits no more*)."""
        found = self.git.refs(ledger.REF_PREFIX, FLOOR_PREFIX, ledger.CLEARED_REF, self._view_prefix())
        own = {name: commit for name, commit in found.items() if not name.startswith(self._view_prefix())}
        waiting = self.own_ledgers(own)[0]
        view = self._ledgers_of(found)
        declared = self.state.ledger_keys()
        self._lacked = not declared or not view.keys() >= set(declared)
        published = [] if not waiting or fetchlines.foreign(self.git, self.remote) else self._published(waiting, view)
        gone = [ledger.ledger_ref(registry) for registry in published]
        if published and self.seen is not None:
            self.raise_marks({key: view[key] for key in published})
        self._drop(own, gone)
        return {name: commit for name, commit in own.items() if name not in gone}

    def _begun(self) -> str | None:
        """The address the fetch about to begin reads (`Git.fetch_address`), told to the memory of what the last one
        answered (`Runtime.fetch_begins`); None, with no git started (AC-625), where the view it follows
        (`settle_published`) lacked no declared Ledger: there is none to answer for, and one this fetch finds gone is
        asked again."""
        address = self.git.fetch_address(self.remote) if self._lacked else None
        self.runtime.fetch_begins(self.remote, address)
        return address

    def _published(self, own: dict[str, str], heads: dict[str, str]) -> list[str]:
        """The keys of the Ledger refs of this clone's own (`own`) that `heads`, those of the remote, hold: a Ledger that
        waited to be published waits no more once the remote was seen to hold it, so its own ref goes, and one deleted there
        since is gone, not waiting (ADR-2.2, *Missing*). A head that is no Ledger commit of its key shows nothing."""
        return [registry for registry, commit in own.items() if (head := heads.get(registry)) is not None
                and (head == commit or self.git.is_ancestor(commit, head)
                     and (found := ledger.read_head(self.git, head)) is not None and found.registry == registry)]

    def verify(self, listed: dict[str, str], marks: dict[str, Any] | None = None) -> None:
        """Refuse the first ledger `accept` refuses, recording nothing: a plan that read the remote's heads without
        fetching them is refused as its command is (ADR-26.2.24.3). The ledgers a person may put back are refused together
        (`Gone`), and after any other: nothing is asked in a run that is refused anyway."""
        refused = self.refusals(listed, self.runtime.high_water() if marks is None else marks)
        for refusal in refused.values():
            if not isinstance(refusal, Gone):
                raise refusal
        if refused:
            gone = [refusal for refusal in refused.values() if isinstance(refusal, Gone)]
            absent = tuple(item for refusal in gone for item in refusal.absent)
            raise Gone(TesseraError(gone[0].diagnostics[0]), absent, question(self.git, self.state, absent))

    def refusals(self, listed: dict[str, str], marks: dict[str, Any]) -> dict[str, ConvergenceRefusal]:
        """What a fetch refuses by `marks` of `listed`, the view it left, by key in order: each ledger that is not the last-seen
        head or a descendant of it, none for a mark that no longer counts (`_uncovered`). A mark it would refuse is
        refused instead at the first floor ref, in ref order, holding no floor commit of its prefix, where the view
        holds one (ADR-13.2): that floor may be the one that recorded the mark's purge."""
        uncovered = self._uncovered(marks, self._ledgers_of(listed), listed)
        if not uncovered:
            return {}
        self._still(marks, [mark.registry for mark in uncovered])
        floors = self.floor_refs(listed)
        unread = floors.refusal(floors.unread)
        if unread is not None:
            return {mark.registry: ConvergenceRefusal(unread, mark.registry) for mark in uncovered}
        out: dict[str, ConvergenceRefusal] = {}
        copied = self.copies(listed)
        for mark in uncovered:
            if mark.registry in copied:
                out[mark.registry] = ConvergenceRefusal(self.copy_refusal(copied[mark.registry], listed=listed), mark.registry)
                continue
            refused, absent = self._regression(mark, listed), self._absent(mark, listed)
            if isinstance(absent, Choice):
                refused, absent = self._undecided(absent), None
            out[mark.registry] = ConvergenceRefusal(refused, mark.registry) if absent is None else Gone(refused, (absent,))
        return out

    @staticmethod
    def _undecided(choice: Choice) -> TesseraError:
        """The refusal of a Ledger that is gone and that no one head puts back whole (ADR-2.2)."""
        return fail("E-ALLOC-REGRESSION", ledger.ledger_ref(choice.registry), "the ledger is gone, and no one head of it that "
                    f"this clone holds records every number given{choice.mixed}", "one head that records every number given",
                    choice.found, choice.next("<a number above the last one given>"))

    def _absent(self, mark: Marked, listed: dict[str, str]) -> Absent | Choice | None:
        """The Ledger of `mark` where a person may put it back: no head in `listed`, nothing recording its end
        (`_recorded_end`), the mark's commit in this clone, and in Local mode no view of a remote that holds it. Its head is
        the newest this clone holds of those that descend from the mark (ADR-2.2), else the mark; the choice of a reset where
        another head the clone holds records a number which that one does not. A command that asks nobody (`asks`) reads the
        mark alone."""
        if mark.head is not None or mark.standing == PRUNED or self._recorded_end(mark.registry, listed) \
                or held_elsewhere(self.git, self.state, mark.registry) is not None:
            return None
        held = [head for head in self.beside(mark.registry, None, listed).heads if head.rows] if self.asks else []
        seen = ledger.read_head(self.git, mark.seen) if held else None
        if seen is None:
            return Absent(mark.registry, mark.seen, mark.counter)
        given = seen.by_number().keys()
        newer = next((head for head in held if ledger.descends(self.git, head.commit, mark.seen)), None)
        whole = given if newer is None else newer.numbers
        if any(head.numbers - whole for head in held):
            return Choice(mark.registry, self._prefix(mark.registry, seen), tuple(
                (head.commit, left) for head in held if (left := head.numbers - given)))
        return Absent(mark.registry, mark.seen, mark.counter) if newer is None else Absent(
            mark.registry, newer.commit, newer.counter)

    def _prefix(self, key: str, head: ledger.LedgerHead) -> str:
        """The prefix a refusal writes the numbers of the Ledger `key` with: the declared one, else the last that `head`
        records."""
        declared = self.state.registries.get(key) or (
            self.state.names if self.state.names is not None and self.state.names.key == key else None)
        return declared.prefix if declared is not None else head.prefixes[-1] if head.prefixes else key

    def _recorded_end(self, registry: str, listed: dict[str, str]) -> bool:
        """Whether a floor of `listed` records a purge of the Ledger of `registry`, or the clear's witness lists it
        deleted."""
        floors, cleared = self._covering(listed)
        return (any(key == registry for floor in floors for key, _, _, _ in floor.purged)
                or _listed_deleted(registry, cleared))

    def put_back(self, absent: tuple[Absent, ...], read: Callable[[], T]) -> T:
        """Write each Ledger of `absent` at the head a person answered for, only where its ref is still absent, then
        `read`, the fetch that judges what landed: a Ledger that arrived meanwhile is kept, and one still gone was refused
        by the remote, whose words are given."""
        written = self._write_refs({item.registry: (item.head, None) for item in absent})
        try:
            return read()
        except Gone as still:
            for item in still.absent:
                if item.registry in written:
                    raise self._refusal(item.registry, written[item.registry]) from still
            raise

    def gone(self, listed: dict[str, str], word: frozenset[str]) -> tuple[Absent, ...]:
        """The ledgers gone from `listed` that `word`, the heads somebody answered `y` for, speaks for; refused as `verify`
        refuses while it does not speak for every one."""
        try:
            self.verify(listed)
        except Gone as refused:
            if any(item.word not in word for item in refused.absent):
                raise
            return refused.absent
        return ()

    def view_ref(self, registry: str) -> str:
        return f"{self._view_prefix()}{registry}"

    @staticmethod
    def _purged(registry: str, counter: int, floors: list[ledger.Floor]) -> bool:
        """Whether a floor covers the mark of `registry` at `counter` (ADR-13.2, *A stale mark is judged by its
        counter*, rule 1): some floor carries a `purged` line of `registry` whose counter is `counter` or more. The
        line's head, the mark's, and whether this clone holds either play no part: every number the mark's head
        granted is at or below that floor. The line's counter, never the floor's: the purge of another Registry can
        raise one prefix's floor alone."""
        return any(key == registry and counter <= purged_at
                   for floor in floors for key, _, purged_at, _ in floor.purged)

    def _cleared(self, registry: str, seen: str, counter: int, cleared: ledger.Cleared | None) -> bool:
        """Whether the clear's witness covers the mark of `registry` at the head `seen`, `counter` its counter (ADR-13.2,
        rule 2): the witness lists the Registry's Ledger ref deleted at `seen` or at a head descending from it, or
        lists it deleted and records, for every prefix `seen`'s Ledger records, a counter of `counter` or more
        (`_witnessed`). The witness records counters by prefix, so `seen`'s prefixes are read from `seen`."""
        if cleared is None:
            return False
        ref = ledger.ledger_ref(registry)
        heads = [head for name, head in cleared.deleted if name == ref]
        if not heads:
            return False
        held = self.git.has_commit(seen)
        if any(head == seen or (held and self.git.has_commit(head) and self.git.is_ancestor(seen, head))
               for head in heads):
            return True
        return self._witnessed(seen, counter, cleared)

    def _witnessed(self, seen: str, counter: int, cleared: ledger.Cleared) -> bool:
        """Whether the witness records, for every prefix `seen`'s Ledger records (none when this clone does not hold
        `seen`, or it records none), a counter at or above `counter`."""
        found = ledger.read_head(self.git, seen) if self.git.has_commit(seen) else None
        if found is None or not found.prefixes:
            return False
        return all((recorded := cleared.counter(prefix)) is not None and counter <= recorded[0]
                   for prefix in found.prefixes)

    def _awaiting_publication(self, marks: dict, heads: dict[str, str], own: dict[str, str] | None = None) -> set[str]:
        """Registries whose last-seen head is a local ledger (or its ancestor) that the remote does not
        hold yet: their remote state is judged by publishing, not by the high-water mark. `own`, the local ledgers, where
        the caller has read them."""
        if self.state.local_mode:
            return set()
        awaiting = set()
        for registry, local_head in (self.local_ledgers() if own is None else own).items():
            seen = marks.get(registry, {}).get("ledger")
            head = heads.get(registry) or self.before.get(registry)
            if seen is None or not (seen == local_head or (self.git.has_commit(seen)
                                                           and self.git.is_ancestor(seen, local_head))):
                continue
            if head is not None and (head == local_head or self.git.is_ancestor(local_head, head)):
                continue
            awaiting.add(registry)
        return awaiting

    def _regression(self, mark: Marked, listed: dict[str, str]) -> TesseraError:
        """The refusal of `mark`, whose Ledger's head in `listed` is not at or after it, covered by no floor and no
        witness (ADR-13.2, *A stale mark is judged by its counter*, rules 3 to 5). Its `next`: when the head carries
        another history, the reset's plan that joins both (`joining`); when git pruned the mark from this clone, which can
        push it no more, the reset's plan; when a floor records the Registry's purge, every `purged` line below the mark,
        the purge that raises the floor to the mark (rule 3), the message naming the floor whose line is the highest;
        when only the witness lists the Ledger deleted, the reset's plan (rule 4); when the Ledger is gone and nothing
        records its end, the command that asks a person (`returning.gone_next`); else the push that restores the mark over
        an ancestor of it (`restoring`, rule 5). Where the remote holds a Ledger, the push and the reset are each the first
        of two routes, since its owner may have taken the grants back on purpose (`owned`). No `next` writes a
        Ledger ref a floor or the witness records as deleted, nor one that is gone. In remote mode the message says the way
        out of whoever may not push (`STUCK`)."""
        registry, (floors, cleared) = mark.registry, self._covering(listed)
        found, why = mark.head or "no ref", ""
        lines = sorted(((purged_at, ledger.floor_ref(floor.prefix)) for floor in floors
                        for key, _, purged_at, _ in floor.purged if key == registry), key=lambda line: (-line[0], line[1]))
        deleted = _listed_deleted(registry, cleared)
        if mark.standing == OTHER:
            found, then, why = f"{mark.head}, which carries another history", self._joined(mark), f"; {JOINING}"
        elif lines:
            highest, ref = lines[0]
            why = f"; the floor {ref} records its purge at counter {highest}, below this clone's mark at {mark.counter}"
            then = f"raise the floor to this clone's mark: tessr ledger purge {operand(registry)} --plan"
        elif mark.head is None and not deleted:
            then = gone_next(self.git, self.state, registry, f"{joining(registry)} --floor <a number above the last one given>"
                            if mark.standing == PRUNED else None)
        elif mark.standing == PRUNED or deleted:
            then = self._joined(mark)
        elif self.state.local_mode:
            then = restoring(self.state, registry, mark.seen, mark.head)
        else:
            then = owned("this head", "restores it", restoring_command(self.state, registry, mark.seen, mark.head), "it")
        return fail("E-ALLOC-REGRESSION", ledger.ledger_ref(registry),
                    f"{REGRESSED}{'' if self.state.local_mode else f'; {STUCK}'}{why}",
                    f"{mark.seen} or a descendant", found, then)

    def _joined(self, mark: Marked) -> str:
        """The `next:` of a Ledger that the reset's plan joins to what this clone saw (`joining`)."""
        command = joining(mark.registry)
        return command if self.state.local_mode or mark.head is None else owned("these numbers", "joins them", command, "them")

    def ended(self, registry: str, listed: dict[str, str] | None = None) -> bool:
        """Whether a floor records a purge of the Ledger of `registry`, or the clear's witness lists it deleted: in the view, or
        in `listed`, refs named as the view names them."""
        return self._recorded_end(registry, self.fetched_refs() if listed is None else listed)

    # -- writing the ledgers -------------------------------------------------------

    def push(self, writes: dict[str, tuple[str, str | None]]) -> Completed:
        """Push the Ledger commit of each key of `writes`, `(commit, expected)`, `commit` a child of `expected` or a
        first commit where `expected` is None, in one `git push --porcelain` (ADR-2.2, *One push for several ledgers*):
        one exact compare-and-swap per ref (`lease`), so each lands only where the remote holds its `expected`, and a
        ref forced back, deleted or pointed elsewhere keeps its value where a plain push would land on it; no
        `--atomic`, so each ref lands or not on its own. Each `commit` descends from its `expected`, so a ref that lands
        is fast-forwarded. The outcome is never read from git's words or its exit status: the caller decides each ref by
        reading it back. Refused `E-DRAFT-SHARED` in a drafting tree (`moves.guard_shared`), as every write of a Ledger
        is."""
        order = in_key_order(writes)
        refs = {key: ledger.ledger_ref(key) for key in order}
        for ref in refs.values():
            moves.guard_shared(self.git, ref, self.state)
        return self.git.run("push", "--porcelain", *(lease(refs[key], writes[key][1]) for key in order), self.remote,
                            *(f"{writes[key][0]}:{refs[key]}" for key in order))

    def read_back(self) -> dict[str, str]:
        """Read every ledger head back from where the counters live. In remote mode this is a fetch:
        it returns the head and brings its objects, so a loser retries from it without another round trip. A mark it
        cannot write is kept in `unmarked`: the push is judged all the same (ADR-2.2)."""
        try:
            return self.fetch()
        except OSError as failed:
            self._mark_failed(failed)
            return self.fetched_view()

    def _mark_failed(self, failed: OSError) -> None:
        """Keep `failed` in `unmarked` where it is of the High-water file; any other is raised."""
        if failed.filename != str(self.runtime.high_water_path):
            raise failed
        self.unmarked = failed

    def _write_refs(self, writes: dict[str, tuple[str, str | None]]) -> dict[str, Completed]:
        """Write the refs of `writes` (`push`), each key with what git answered for it: in local mode one atomic
        `git update-ref` per Ledger with its old value, which costs no round trip; else the one push, its answer every
        key's."""
        if not self.state.local_mode:
            pushed = self.push(writes)
            return {key: pushed for key in writes}
        written = {}
        for key in in_key_order(writes):
            commit, expected = writes[key]
            moves.guard_shared(self.git, ledger.ledger_ref(key), self.state)
            written[key] = self.git.run("update-ref", ledger.ledger_ref(key), commit, expected or "")
        return written

    def _verdicts(self, writes: dict[str, tuple[str, str | None]], heads: dict[str, str],
                  written: dict[str, Completed]) -> dict[str, str]:
        """Each ref of `writes` judged alone on `heads`, a read-back, never on git's exit status, which is non-zero for
        a push of several refs when any one of them is refused (ADR-2.2, *Never twice*, *Each Ledger is judged alone*):
        `WON` where it reads back as its commit or as a descendant of it, since the commit holds a nonce drawn for this
        write, so another clone builds on it only after the remote held it; `REFUSED` where the write failed and the
        ref reads back at the head it was built on, so no other minter moved it; `LOST` where it moved elsewhere."""
        verdicts = {}
        for key, (commit, expected) in writes.items():
            head = heads.get(key)
            if head == commit or (head is not None and self.git.is_ancestor(commit, head)):
                verdicts[key] = WON
            elif written[key].returncode != 0 and head == expected:
                verdicts[key] = REFUSED
            else:
                verdicts[key] = LOST
        return verdicts

    def _attempt(self, writes: dict[str, tuple[str, str | None]], landing: Landing) -> Settled:
        """One attempt: the refs of `writes` written (`_write_refs`), then read back once, and each judged
        (`_verdicts`). A ref judged `REFUSED` is pushed once more at once, the same commit on the same lease, and
        every ref of `writes` judged again on that second read-back, its words for a ref pushed twice the second
        push's (ADR-2.2, *Each Ledger is judged alone*). That second push is made only by a clone that pushes (not in
        local mode), for each refused ref whose words name no refusal that can never pass (`PushRefusal.permanent`),
        whatever time the write has taken, unless a mark could not be written or a Ledger regressed: both pushes are one attempt, the first having lost no race, so a write that
        the second loses has lost one attempt, and retries as after any other."""
        landing.pushed(len(writes))
        written = self._write_refs(writes)
        settled = self._settle(writes, written, landing)
        again = {} if self.state.local_mode else {
            key: writes[key] for key in in_key_order(writes)
            if settled.verdicts[key] == REFUSED and not push_refusal(
                settled.written[key], self.remote, ledger.ledger_ref(key)).permanent}
        if not again or self.unmarked is not None or self.regressed is not None:
            return settled
        return self._settle(writes, {**written, **self._write_refs(again)}, landing)

    def _settle(self, writes: dict[str, tuple[str, str | None]], written: dict[str, Completed], landing: Landing) -> Settled:
        """The refs of `writes`, written as `written` says, read back once and each judged (`_verdicts`). A read-back
        that finds a regression judges them on the view it left, and the write stops once it told what landed
        (`regressed`, `_stop`); a read-back that fails refuses naming none of them, since the clone does not know which
        landed (`Landing.refuse`). A ref that landed with a number at or below a counter on record that the read-back
        brought (`_taken`) is `LOST`, told to nobody: the write goes on from the head read back, where it counts from that
        counter, and its next commit releases each number that is taken (`_freed`)."""
        try:
            heads = self.read_back()
        except ConvergenceRefusal as regressed:
            self.regressed, heads = regressed, self.fetched_view()
        except TesseraError as failed:
            raise NotReadBack(landing.refuse(failed, [])) from failed
        verdicts = self._verdicts(writes, heads, written)
        for key in [key for key in in_key_order(writes) if verdicts[key] == WON]:
            if not self._taken(key, *writes[key]):
                self._unsettled.pop(key, None)
                continue
            verdicts[key] = LOST
            if writes[key] not in self._unsettled.setdefault(key, []):
                self._unsettled[key].append(writes[key])
            self._heads.pop(heads[key], None)
        return Settled(verdicts, heads, written)

    def _taken(self, key: str, commit: str, parent: str | None) -> list[int]:
        """The numbers that `commit`, which landed on `parent`, gave and that a counter on record holds, as the read-back shows
        the records (ADR-2.2, *A grant counts from the greatest counter on record*): a floor or a clear's witness may have
        come since the view it was built on, which a mint that pushes first never fetched. A number the counter gave is
        taken at or below either; one a document states, at or below the floor alone, as an adoption refuses it. None is
        where a Ledger that was ended holds `commit`: the record holds the number for the document this commit gave it to."""
        act = self._given.get(commit)
        registry = self.state.registries.get(key) or self.state.names
        if act is None or parent is None or registry is None or registry.key != key:
            return []
        counter = self.counter(registry, self._read_head(key, parent))
        if any(self.git.has_commit(head) and ledger.descends(self.git, head, commit) for head in ledger.deleted_heads(
                key, *self._covering(self.listed()))):
            return []
        given = act.given
        floor = self.floors(self.listed()).get(registry.prefix) if given.claimed else None
        return [number for number in given.places
                if (number <= counter if number not in given.claimed else floor is not None and number <= floor.counter)]

    def _freed(self, key: str, head: ledger.LedgerHead) -> ledger.LedgerHead:
        """`head` as the next commit writes it after the grants of `key` that a counter on record held in part (`_unsettled`):
        each number taken released, holding no place, the row of a document that states it taken out for the floor to refuse
        it, and the names and the line of the `map` that grant gave it taken back, so that its document is free to be given
        another. Every other number of those commits stands (`kept`): another clone may have read it since."""
        freed: dict[int, bool] = {}
        kept: dict[str, int] = {}
        names = head.names
        for commit, parent in self._unsettled.get(key, ()):
            given, taken = self._given[commit].given, self._taken(key, commit, parent)
            for row in head.rows:
                if row.state == ledger.ACTIVE and given.places.get(row.number) == row.locator:
                    if row.number in taken:
                        freed[row.number] = row.number in given.claimed
                    else:
                        kept[row.locator] = row.number
            lost = {name.name for name in names if name.number in freed}
            names = ledger.with_names(tuple(name for name in names if name.name not in lost), [
                name for name in self._read_head(key, parent).names if name.name in lost and name.number not in freed])
        self._kept[head.commit] = kept
        if not freed:
            return head
        self._releasing[head.commit] = sorted(freed), "".join(f"release {number}\n" for number in sorted(freed)) + "".join(
            f"unbind-name {name.number} {name.name}\n" for name in head.names if name.number in freed)
        return replace(head, names=names, rows=tuple(
            ledger.Row(row.number, ledger.RELEASED, "", "") if row.number in freed else row for row in head.rows
            if not freed.get(row.number)), drafts=tuple(
                line for line in head.drafts if ledger.number_given(line[1]) not in freed))

    def kept(self, head: ledger.LedgerHead) -> dict[str, int]:
        """The numbers that this write gave in a commit whose other numbers were taken, by place: they stand on `head`, so the
        documents there are given no other (`_freed`)."""
        return self._kept.get(head.commit, {})

    def release(self) -> None:
        """Write alone what the next commit of each Ledger of `_unsettled` was to write (`_freed`), where no act wrote one: a
        refusal came first, or there was nothing left to give. Nothing is written once a mark could not be (`unmarked`):
        no push is made until it stands, and what is not released is told apart until it is (ADR-2.2)."""
        if not self._unsettled or self.unmarked is not None or self.regressed is not None:
            return

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, None]:
            if head.commit not in self._releasing:
                return None, None
            return self.child(head, head.counter, [], "",
                              f"Release in {head.registry}\n"), None

        self._write(dict.fromkeys(self._unsettled, compute), self._ledgers_of(self.listed()))
        self._unsettled.clear()

    def _refusal(self, registry: str, result: Completed):
        """A refused ledger write that left its ref where it was: the ref below it, `<ref>/<name>`, that keeps git from
        creating it (ADR-1.2), else git's words for that ref."""
        ref = ledger.ledger_ref(registry)
        for key, value in sorted(self._held_in(self.listed()).items()):
            if key.startswith(f"{registry}/"):
                below, copy = ledger.ledger_ref(key), self.copies().get(key)
                then = (f"delete that ref: {self._deletion(below, value)}" if copy is None
                        else self.copy_refusal(copy, listed=self.listed()).diagnostics[0].next)
                return fail("E-GIT" if self.state.local_mode else "E-ALLOC-REMOTE", ref,
                            "a ref below its name keeps git from creating it", f"no ref below {ref}/",
                            f"{visible(below)} at {value}", then)
        refusal = push_refusal(result, None if self.state.local_mode else self.remote, ref)
        message = {"E-GIT": "the local ledger ref could not be updated",
                   "E-ALLOC-REMOTE-RULESET": "a push ruleset on the remote refuses the ledger update",
                   "E-ALLOC-REMOTE-ARCHIVED": "the remote repository is archived and read-only"}
        later = "" if self.state.local_mode else "; until then mint with --provisional"
        return fail(refusal.code, ref, message.get(refusal.code, f"pushing {ref} was refused"), "the ref updated",
                    refusal.words, refusal.next + later)

    def initialise(self, registry: str, built: ledger.BuiltCommit) -> str:
        """Create the ledger; if another clone created it first, the ledger found is accepted as is."""
        built.write(self.git)
        settled = self._attempt({registry: (built.commit, None)}, Landing())
        head = settled.heads.get(registry)
        if self.regressed is not None:
            landing = Landing()
            if settled.verdicts[registry] == WON:
                landing.land(registry, [])
            raise self._stop(landing, [])
        if settled.verdicts[registry] == REFUSED:
            raise self._refusal(registry, settled.written[registry])
        if head is None:
            raise fail("E-ALLOC-REMOTE", ledger.ledger_ref(registry), "the ledger could not be created",
                       "the ref present after the write", "no ref",
                       "check that the remote accepts refs/tessera/")
        if self.unmarked is not None:
            raise self._unmarked(Landing({registry: []}), [])
        acted.land(registry)
        return head

    def publish_records(self) -> None:
        """Publish alone the floors and the witness of `unpublished`, in one atomic push, where no Ledger that waits carries
        them; judged by its read-back, as a Ledger's publication is."""
        carried = self.carried()
        moves.guard_shared(self.git, next(iter(carried)), self.state)
        result = self.git.run("push", "--atomic", "--porcelain", *(lease(ref, stood) for ref, (_, stood) in carried.items()),
                              self.remote, *(f"{commit}:{ref}" for ref, (commit, _) in carried.items()))
        self.read_back()
        left = next(iter(self.unpublished()), None)
        if left is None:
            if self.unmarked is not None:
                raise self.unmarked
            return
        at, stood = self._viewed([left])[left], carried.get(left, (None, None))[1]
        if at == stood:
            refusal = push_refusal(result, self.remote, left)
            raise fail(refusal.code, left, f"pushing {left} was refused", "the ref updated", refusal.words, refusal.next)
        raise fail("E-ALLOC-PUBLISH", left, "the remote's floors or its clear's witness moved while this clone's were being "
                   "published", f"{left} at {stood or 'no ref'}", at or "no ref", "converge again: tessr setup converge")

    def publish(self, registry: str, local_head: str, remote_head: str | None, resets: dict[str, str]) -> str | None:
        """Publish a local ledger and, in the same atomic push, the registry's local reset refs (UGD-18)
        less each name the fetched view of the remote holds at another commit, and the floors and the clear's witness the
        remote lacks (`carried`); returns the ledger head read back.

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
        list of reset refs is in ref order (`ledger.in_ref_order`).

        A push whose read-back finds nothing landed and nothing moved is made once more at once, the same `--atomic`
        push on the same leases, and its own read-back judged as the first was, unless git's words for the ledger name a
        refusal that can never pass (`PushRefusal.permanent`); its words are then the ones quoted (ADR-2.2, *Each
        Ledger is judged alone*, the second amendment)."""
        ledger_ref = ledger.ledger_ref(registry)
        prefix = f"{RESET_PREFIX}{registry}/"
        mine = {ledger_ref: local_head, **{name: resets[name] for name in ledger.in_ref_order(prefix, resets)}}
        carried = self.carried()
        mine.update({name: commit for name, (commit, _) in carried.items()})
        stood = {ledger_ref: remote_head, **self._remote_resets(resets), **{name: at for name, (_, at) in carried.items()}}
        held = [name for name in mine if name in resets and stood[name] is not None and stood[name] != resets[name]]
        pushed = {name: oid for name, oid in mine.items() if name not in held}
        moves.guard_shared(self.git, ledger_ref, self.state)
        changed = [name for name, oid in pushed.items() if stood[name] != oid]
        push = ("push", "--atomic", "--porcelain", *(lease(name, stood[name]) for name in pushed), self.remote,
                *(f"{oid}:{name}" for name, oid in pushed.items()))
        result = self.git.run(*push)
        try:
            heads = self.read_back()
        except ConvergenceRefusal:
            stands = self.fetched_view().get(registry)
            if ledger_ref in changed and stands is not None and self.git.is_ancestor(pushed[ledger_ref], stands):
                acted.land(registry)
            raise
        read = {ledger_ref: heads.get(registry), **self._remote_resets(resets), **self._viewed(carried)}
        if changed and all(read[name] == stood[name] for name in changed) \
                and not push_refusal(result, self.remote, ledger_ref).permanent:
            result = self.git.run(*push)
            heads = self.read_back()
            read = {ledger_ref: heads.get(registry), **self._remote_resets(resets), **self._viewed(carried)}

        def landed(name: str) -> bool:
            oid = read[name]
            return oid == pushed[name] or (name not in resets and oid is not None
                                          and self.git.is_ancestor(pushed[name], oid))

        missing = [name for name in changed if not landed(name)]
        others = {} if ledger_ref in missing else self._other_history(registry, local_head, resets)
        shown = {**read, **others}
        found = "; ".join(f"{name} at {shown[name]}" if shown[name] is not None else f"{name} no ref"
                          for name in [ledger_ref, *ledger.in_ref_order(prefix, [*resets, *others]), *carried])
        if not missing:
            if not held and not others:
                if self.unmarked is not None:
                    raise self._unmarked(Landing({registry: []}), [])
                acted.land(registry)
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

    def _viewed(self, carried: Iterable[str]) -> dict[str, str | None]:
        """Where each floor and the witness of `carried` stands in this clone's view of the remote, None for no ref."""
        listed = self.listed()
        return {ref: listed.get(self.view_of(ref)) for ref in carried}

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
        pushes = [f"git push {operand(self.remote)} {operand(f'{mine[name]}:{name}')}" for name in mine if name in missing and read[name] is None]
        if pushes:
            parts.append("; to publish its reset refs too, run " + "; ".join(pushes))
        items: dict[str, tuple[str, str]] = {}
        for name in mine:
            if not name.startswith(prefix):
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

    def mint(self, wanted: dict[str, Wanting], prefetched: dict[str, str] | None = None, started: float | None = None,
             landing: Landing | None = None, landed: Callable[[str, Granted], None] = nobody_landed
             ) -> dict[str, Granted]:
        """Grant each Registry of `wanted` one number per title, consecutive and in the order given, in one Ledger
        commit per Registry, the commits written together (`write`); each grant records the locator and the blob of
        what the mint writes, as `render(number, title, day)` gives them (`day` the grant day the commit records, which
        a shape's `granted` field holds): by default a directory registry's entry file (`Registry.entry_bytes`);
        a file registry's row depends on the file's bytes, so its caller always passes `render`. `refuse(number,
        title)` judges each title against the number it would be granted, before the commit is built: with no
        `batches`, its first refusal raises `TitleRefused` and no number is allocated; with them, the refused title's
        batch is left out and the rest judged again on the same head (`Granted.refused`). `started`, when a first push
        lost (`mint_first`): the retries go on from `prefetched`, its read-back, at once and within the budget counted
        from that push, and `landing` is what that push landed. `landed` is told each Registry's grants once its
        commit landed, in key order (`write`).

        note: the blob is computed in-process on the bytes written, so a clean filter configured on the
        entry's path would make git store another blob; the row's blob is a witness, never the binding."""
        self.gives()
        computes = {key: self._granting(want) for key, want in wanted.items()}
        written = self.write(computes, prefetched, started, landing=landing,
                             landed=lambda key, granted, attempts: landed(key, self._attempts(granted, attempts)),
                             ids=lambda key, granted: [minted.entry_id for minted in granted.minted])
        return {key: self._attempts(granted, attempts) for key, (granted, attempts) in written.items()}

    def mint_first(self, wanted: dict[str, Wanting], heads: dict[str, str],
                   landed: Callable[[str, Granted], None] = nobody_landed) -> First | None:
        """`mint`'s one cycle on `heads`, the Ledger view the clone holds, with no fetch before its push (ADR-2.2,
        *When a mint pushes first*): every Registry's grants built on the view's head, pushed together naming each
        (`push`), then read back once. None where a grant refuses a title, or its rendering, on that head: a refusal a
        fetch could lift is never given by a mint that has not fetched, so the caller fetches first. Else what the
        cycle did (`First`): `landed` told each Registry whose commit landed, in key order; a Registry the remote
        refused, once more where `_attempt` pushed it twice, refuses the mint (`Landing.refuse`); a lost one wrote nothing, and the read-back is the fetch the mint
        goes on from."""
        order = in_key_order(wanted)
        self.gives()
        computes = {key: self._granting(wanted[key]) for key in order}
        started = self._clock()
        built: dict[str, tuple[ledger.BuiltCommit, Granted]] = {}
        parents = {key: self._read_head(key, heads[key]) for key in order}
        for key in order:
            try:
                commit, granted = computes[key](parents[key])
            except (TitleRefused, TesseraError):
                return None
            if commit is None or granted.refused:
                return None
            built[key] = (commit, granted)
        for commit, _ in built.values():
            commit.write(self.git)
        landing = Landing()
        try:
            settled = self._attempt({key: (commit.commit, heads[key]) for key, (commit, _) in built.items()}, landing)
        except NotReadBack as unknown:
            unknown.given = {key: (commit.commit, granted) for key, (commit, granted) in built.items()}
            raise
        now = self._clock()
        for key in order:
            pace = self.pace.setdefault(key, Pace())
            pace.cycle, pace.ended = now - started, now
        won = {key: built[key][1] for key in order if settled.verdicts[key] == WON}
        below = self._overtaken({key: (built[key][0].commit, heads[key]) for key in won}, settled.heads)
        won = {key: granted for key, granted in won.items() if key not in below}
        for key in won:
            landing.land(key, [minted.entry_id for minted in won[key].minted])
        for key in won:
            landed(key, won[key])
        refused = [key for key in order if settled.verdicts[key] == REFUSED]
        missing = [key for key in order if key not in won and key not in below]
        stopped = self._stop(landing, missing)
        if stopped is not None:
            raise stopped
        if refused:
            raise landing.refuse(self._refusal(refused[0], settled.written[refused[0]]), missing)
        if missing:
            self.lost()
        return First(won, settled.heads, started, landing, below)

    @staticmethod
    def _attempts(granted: Granted, attempts: int) -> Granted:
        return replace(granted, minted=[replace(minted, attempts=attempts) for minted in granted.minted])

    def idle(self, key: str) -> bool:
        """Whether this engine's last write of the Ledger `key` ended at least as long ago as that write took, or it
        has written none since it started (ADR-2.2, *When a mint pushes first*, condition 4): a clone never pushes
        sooner after its own read-back than a mint that fetches first does, so another clone has the time to fetch
        and push between two of its writes."""
        pace = self.pace.get(key)
        return pace is None or pace.ended is None or self._clock() - pace.ended >= (pace.cycle or 0.0)

    def _granting(self, want: Wanting) -> Callable[[ledger.LedgerHead], tuple[ledger.BuiltCommit | None, Granted]]:
        """What `mint` computes on a head for one Registry (`Wanting`): the commit granting the next numbers to its
        titles, each refused title's batch left out (`Wanting.batches`), and what it grants (`Granted`); no commit
        where every title is refused."""
        registry, render = want.registry, want.render
        if render is None:
            if registry.is_file:
                raise ValueError(f"minting into file registry {registry.key} needs its row rendering")

            def render(number: int, title: str, day: str) -> tuple[str, bytes]:
                return registry.locator(registry.entry_path(number, title)), registry.entry_bytes(number, title, day)

        day = self.today()

        def build(head: ledger.LedgerHead, positions: list[int]) -> tuple[ledger.BuiltCommit, list[Minted]]:
            titles = [want.titles[position] for position in positions]
            numbers = list(islice(self.numbers(registry, head), len(titles)))
            for at, (number, title) in enumerate(zip(numbers, titles)):
                refusal = want.refuse(number, title) if want.refuse is not None else None
                if refusal is not None:
                    raise TitleRefused(positions[at], refusal)
            rendered = [render(number, title, day) for number, title in zip(numbers, titles)]
            rows = [ledger.Row(number, ledger.ACTIVE, locator, self.git.object_oid("blob", data))
                    for number, (locator, data) in zip(numbers, rendered)]
            op = "".join(f"mint {number} {ledger.title_line(title)}\n" for number, title in zip(numbers, titles))
            first, last = registry.entry_id(numbers[0]), registry.entry_id(numbers[-1])
            message = f"Mint {first}\n" if len(titles) == 1 else f"Mint {first} to {last}\n"
            passed = self.passed(registry, head, numbers)
            before = before_each(self.runs(registry, head, passed), numbers)
            built = self.child(head, numbers[-1], ledger.with_rows(head, rows), op, message,
                               dates={number: day for number in numbers},
                               taken=lambda found: TitleRefused(positions[numbers.index(found.row.number)],
                                                                mint_taken(registry, found)))
            return built, [Minted(number, registry.entry_id(number), built.commit, 1, day, before.get(number, ()))
                           for number in numbers]

        def standing(head: ledger.LedgerHead) -> dict[int, Minted]:
            """The titles, by position, whose number an earlier commit of this write gave and stands (`kept`)."""
            left, rows, found = dict(self.kept(head)), head.by_number(), {}
            for position, title in enumerate(want.titles if left else ()):
                for place, number in left.items():
                    locator, data = render(number, title, day)
                    if locator == place and self.git.object_oid("blob", data) == rows[number].blob:
                        found[position] = Minted(number, registry.entry_id(number), head.commit, 1, day)
                        del left[place]
                        break
            return found

        def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, Granted]:
            stands = standing(head)
            positions = [position for position in range(len(want.titles)) if position not in stands]
            refused: dict[int, TesseraError] = {}
            while positions:
                try:
                    built, minted = build(head, positions)
                except TitleRefused as title:
                    if want.batches is None:
                        raise
                    batch = want.batches[title.position]
                    for position in positions:
                        if want.batches[position] == batch:
                            refused[position] = title.error
                    positions = [position for position in positions if want.batches[position] != batch]
                    continue
                given = {**stands, **dict(zip(positions, minted))}
                return built, Granted([given[position] for position in sorted(given)], sorted(given), refused)
            return None, Granted([stands[position] for position in sorted(stands)], sorted(stands), refused)

        return compute

    def child(self, head: ledger.LedgerHead, counter: int, rows: list[ledger.Row], op: str,
              message: str, prefixes: tuple[str, ...] | None = None, dates: dict[int, str] | None = None,
              superseded: ledger.Superseded | None = None, names: tuple[ledger.NameBinding, ...] | None = None,
              author: bytes = ledger.IDENTITY, drafts: tuple[ledger.DraftPair, ...] | None = None,
              start: str | None = None, acts: tuple[ledger.Recorded, ...] | None = None,
              claimed: frozenset[int] = frozenset(), taken: Callable[[Taken], Exception] | None = None,
              recording: bool = False, start_of_drafts: int | None = None) -> ledger.BuiltCommit:
        """The next commit of the Ledger `head`, the one way a number is granted on a Ledger that stands: each row it adds is
        one that `decide` gives (`_decided`), judged again once it is read back (`_overtaken`); `claimed`, the numbers the
        documents an adoption records state, none for a number the counter gives; `start_of_drafts`, what a validation counts its
        others from (`drafts_start`). Refused where another Entry holds the place
        of a row it adds (`taken_refusal`), `taken` giving the act's own refusal: an act that adds rows to a declared
        registry names one. A number that the commit releases (`_freed`) has its row, whatever `rows` holds. A commit that gives
        a number, or one that is `recording`, records each removed number that no row holds (`unrecorded`)."""
        held = head.by_number()
        new = [row for row in rows if row.state != ledger.RELEASED and (
            row.number not in held or held[row.number].state == ledger.REMOVED and row.state == ledger.ACTIVE)]
        act = self._decided(head, new, claimed, taken, start_of_drafts) if new else None
        freed, releasing = self._releasing.get(head.commit, ((), ""))
        rows = [*rows, *(ledger.Row(number, ledger.RELEASED, "", "") for number in freed if number not in held)]
        op = releasing + op
        if act is not None or recording:
            gone = self.unrecorded(head, counter, {row.number for row in rows})
            rows, op = [*rows, *gone], op + "".join(map(ledger.remove_op, gone))
            dates = {**(dates or {}), **{row.number: self.today() for row in gone}}
        built = ledger.build_child(self.git, head, counter, rows, op, self.runtime.clone_id(), secrets.token_hex(8),
                                   message, prefixes, dates, superseded, names, author, drafts, start, acts,
                                   act.grants if act is not None else ())
        if act is not None:
            self._given[built.commit] = act
        return built

    def unrecorded(self, head: ledger.LedgerHead, counter: int, given: Collection[int] = ()) -> list[ledger.Row]:
        """A removed row for each number up to `counter` that the default branch's history shows borne and gone, and that no row
        of `head`, no `reused` line, no floor and none of `given` holds (ADR-2.2, *What was removed stays known*)."""
        landed, registry = self._landed(head.registry), self.state.registries.get(head.registry)
        if landed is None or registry is None or self.landings.cut() is not None:
            return []
        numbers = [number for number in sorted({*landed.removed, *landed.gone}) if number <= counter
                   and head.row(number) is None and number not in registry.reused_numbers and number not in given]
        if not numbers:
            return []
        floor = self.floor_counter(registry.prefix) or 0
        numbers = [number for number in numbers if number > floor]
        found = self.landings.removals(head.registry, numbers) if numbers else {}
        return [ledger.Row(number, ledger.REMOVED, found[number].locator, found[number].blob, removed_by=found[number].commit)
                for number in numbers if number in found]

    def _decided(self, head: ledger.LedgerHead, new: list[ledger.Row], claimed: frozenset[int],
                 taken: Callable[[Taken], Exception] | None, start_of_drafts: int | None) -> Act:
        """What `decide` gives the documents of `new`, rows that no row of `head` holds, those of `claimed` at the number each
        bears; a validation's claims first, then its others on the Ledger that these leave, from `start_of_drafts`; refused where a number that landed stops them (`landed_refusal`), then where a place is taken
        (`taken_refusal`)."""
        key = head.registry
        self.whole(key)
        registry = self.state.registries.get(key) or self.state.names
        counter, landed, names = self.counter(registry, head), self._landed(key), self._names(key)
        gone = frozenset(row.number for row in new if row.state == ledger.REMOVED)
        active = sorted((row for row in new if row.state != ledger.REMOVED), key=lambda row: row.number)
        counted = [row.number for row in active if row.number not in claimed]
        elsewhere = self.held(registry, head).by_number if counted else ()
        last = max(counted, default=0)
        start = max(counter, *claimed, 0) if start_of_drafts is None else start_of_drafts
        stepped = frozenset(number for number in self._taken_by(registry, head) if start < number < last)
        given = Given({row.number: row.locator for row in new}, claimed, gone, stepped - {row.number for row in new})
        refused = self.landed_refusal(key, head, given)
        if refused is not None:
            raise refused
        occupied = self.taken_refusal(head, new, taken)
        if occupied is not None:
            raise occupied
        files = {**names, **{row.locator: (READ, row.number) if row.number in claimed else _unread(names.get(row.locator))
                             for row in active}}
        rows = {**_places(head.rows, names if landed is not None else None), **dict.fromkeys(gone, ENDED)}
        kept = ((landed.gone if landed is not None else frozenset()) | registry.reused_numbers) - rows.keys()
        removed = (landed.removed.keys() if landed is not None else frozenset()) - rows.keys() | kept
        recorded = {row.number: (found.locator, {row.locator: TEXT} if row.blob == found.blob else {})
                    for row in active if row.number in claimed and self.landings is not None
                    and (found := self.landings.removal(key, head, row.number)) is not None}
        bearing = {row.number: row.locator for row in active if row.number in claimed}
        acts = [(rows, counter, active)] if start_of_drafts is None else [
            (rows, counter, [row for row in active if row.number in claimed]),
            ({**rows, **bearing}, start_of_drafts, [row for row in active if row.number not in claimed])]
        decisions = [decide(files, on, above, (PATH, *(row.locator for row in asked)), removed - on.keys(), kept - on.keys(),
                            recorded, True, elsewhere) for on, above, asked in acts if asked]
        for number in (number for decision in decisions for number in decision.refused):
            if landed is not None and (number in landed.stated or number in landed.removed):
                raise LandedAbove(self.landings.refusal(key, counter, number))
        return Act(given, tuple(grant for decision in decisions for grant in decision.grants), files, recorded)

    def write(self, computes: dict[str, Callable[[ledger.LedgerHead], tuple[ledger.BuiltCommit | None, T]]],
              prefetched: dict[str, str] | None = None, started: float | None = None, landing: Landing | None = None,
              landed: Callable[[str, T, int], None] = nobody_landed,
              ids: Callable[[str, T], Sequence[str]] = no_ids) -> dict[str, tuple[T, int]]:
        """`_write`, then `release`, whether the write went through or was refused."""
        try:
            done = self._write(computes, prefetched, started, landing, landed, ids)
        except Exception:
            with suppress(TesseraError):
                self.release()
            raise
        self.release()
        return done

    def _write(self, computes: dict[str, Callable[[ledger.LedgerHead], tuple[ledger.BuiltCommit | None, T]]],
               prefetched: dict[str, str] | None = None, started: float | None = None, landing: Landing | None = None,
               landed: Callable[[str, T, int], None] = nobody_landed,
               ids: Callable[[str, T], Sequence[str]] = no_ids) -> dict[str, tuple[T, int]]:
        """Write one Ledger commit per key of `computes`, each computed from its Ledger's head by its compute, with the
        protocol of ADR-2.2 (how a mint wins; *One push for several ledgers*): build every child on the heads read,
        push them together, each naming its parent (`push`), read back once, and judge each ref alone (`_verdicts`).
        One key is the case of one Ledger, written by the same steps.

        Each Ledger that landed, and each whose compute found nothing to write (no commit), is done: `landed` is told
        it with what its compute returned and the attempts it took, in key order, after the read-back and before anything is built again. The
        grant that a number of the default branch overtook is refused there, and told to nobody (`_overtaken`). The
        ledgers that lost are built again on the heads the read-back brought and pushed together, at once, with no
        turn taken (ADR-2.2, *The bound*). An attempt is one push and its read-back, with what is built before them;
        each Ledger still to write has lost every attempt so far. A write that has just lost an attempt is refused
        `E-ALLOC-CONTENTION`, at the first Ledger still to write, once both hold: `retry_seconds` have passed since its
        first attempt began, and `CONTENTION_ATTEMPTS` attempts have lost. Each lost attempt the write goes on from is
        told to `lost`. Before a compute's `E-ALLOC-LANDED` is given (`child`), the ledgers are read once more, and every one
        still to write is built again on that read.

        A refusal stops the write with no further push: a compute's (raised against the head it is given, never
        retried), a ref the remote refused (`_refusal`), once more where `_attempt` pushed it twice, `E-ALLOC-CONTENTION`, a regression or a failed read-back
        (`_attempt`). Once a push carried several ledgers, its message ends with what landed, by `ids`, and what did
        not (`Landing.refuse`). So does a mark that could not be written, once `landed` is told what landed (`_unmarked`).
        `started`, a first push that lost (`mint_first`), whose read-back `prefetched` is, and
        `landing` what it landed: the retries then go on from it at once, since the clone that lost never waits, and
        that push is the first attempt, the budget and the count both starting at it. Returns, by key, what its compute
        returned on the head it was done on, and the number of attempts it took.

        The random wait of at most one measured cycle is taken by the clone that granted the current head
        while another clone is known to be writing (`_yield_turn`), never by the loser: a loser that waits
        builds on heads the winner's next push has already replaced. Measured on a local remote, two clones
        minting back to back: with the wait on the loser, half of the 1 000-mint runs had one mint lose for
        the whole 30 s; with the wait on the winner, the longest mint took about 1 s and both clones won alike."""
        pending = in_key_order(computes)
        landing = Landing() if landing is None else landing
        if started is None:
            heads, attempt = self._yield_turn(pending, prefetched), 0
            started = self._clock()
        else:
            heads, attempt = prefetched, 1
        done: dict[str, tuple[T, int]] = {}
        settled_landed = False
        while True:
            attempt += 1
            cycle_started = self._clock()
            if heads is None:
                heads = self.fetch()
            built: dict[str, tuple[ledger.BuiltCommit, str, T]] = {}
            finished = []
            for key in pending:
                try:
                    parent = heads.get(key)
                    if parent is None:
                        raise fail("E-ALLOC-REGRESSION", ledger.ledger_ref(key), "the ledger ref is absent",
                                   "an initialised ledger", "no ref", "tessr setup converge")
                    commit, result = computes[key](self._read_head(key, parent))
                except LandedAbove as refused:
                    if settled_landed:
                        raise landing.refuse(LandedAbove(refused, settled=True),
                                             [key for key in pending if key not in done]) from refused
                    settled_landed = True
                    break
                except TesseraError as refused:
                    raise landing.refuse(refused, [key for key in pending if key not in done]) from refused
                if commit is None:
                    done[key] = (result, attempt)
                    finished.append(key)
                else:
                    built[key] = (commit, parent, result)
            else:
                settled_landed = False
            if settled_landed:
                for key in finished:
                    del done[key]
                heads, attempt = self.fetch(), attempt - 1
                continue
            if not built:
                self._hand(finished, done, landed, landing, pending)
                return done
            for commit, _, _ in built.values():
                commit.write(self.git)
            try:
                settled = self._attempt({key: (commit.commit, parent) for key, (commit, parent, _) in built.items()}, landing)
            except NotReadBack as unknown:
                unknown.given = {key: (commit.commit, result) for key, (commit, _, result) in built.items()}
                raise
            now = self._clock()
            for key in built:
                pace = self.pace.setdefault(key, Pace())
                pace.cycle, pace.ended = now - cycle_started, now
            overtaken = self._overtaken({key: (built[key][0].commit, built[key][1]) for key in built
                                         if settled.verdicts[key] == WON}, settled.heads)
            for key in built:
                if settled.verdicts[key] == WON and key not in overtaken:
                    done[key] = (built[key][2], attempt)
                    landing.land(key, ids(key, built[key][2]))
            missing = [key for key in pending if key not in done]
            try:
                self._hand(in_key_order([*finished, *(key for key in built if key in done)]), done, landed, landing,
                           pending)
            except TesseraError as failed:
                stopped = self._stop(landing, missing)
                if stopped is None:
                    raise
                raise TesseraError([*failed.diagnostics, *stopped.diagnostics]) from failed
            pending = missing
            stopped = self._stop(landing, pending)
            if stopped is not None:
                raise stopped
            if overtaken:
                raise landing.refuse(overtaken[in_key_order(overtaken)[0]], pending)
            refused = [key for key in pending if settled.verdicts[key] == REFUSED]
            if refused:
                raise landing.refuse(self._refusal(refused[0], settled.written[refused[0]]), pending)
            if not pending:
                return done
            heads = settled.heads
            if now - started >= self.retry_seconds and attempt >= CONTENTION_ATTEMPTS:
                raise landing.refuse(fail(
                    "E-ALLOC-CONTENTION", ledger.ledger_ref(pending[0]),
                    f"every attempt lost the race for the ledger for {now - started:.1f} s",
                    f"a won push within the retry budget of {self.retry_seconds:g} s or within "
                    f"{CONTENTION_ATTEMPTS} attempts", f"{attempt} lost attempts",
                    f"retry the command, or raise {RETRY_ENV} for this user"), pending)
            self.lost()

    @staticmethod
    def _hand(keys: Iterable[str], done: dict[str, tuple[T, int]], landed: Callable[[str, T, int], None],
              landing: Landing, pending: Sequence[str]) -> None:
        """Hand each of `keys`, landed, to `landed`, in their order; a refusal raised there, a file the caller could not
        write, names each Ledger that landed and each of `pending` that did not (`Landing.refuse`)."""
        for key in keys:
            try:
                landed(key, *done[key])
            except TesseraError as failed:
                raise landing.refuse(failed, [key for key in pending if key not in done]) from failed

    def head(self, key: str, heads: dict[str, str]) -> ledger.LedgerHead | None:
        """The ledger head of `key` among `heads`, read and checked; None when the registry has no ledger."""
        commit = heads.get(key)
        return None if commit is None else self._read_head(key, commit)

    def heads(self, keys: Iterable[str], heads: dict[str, str]) -> dict[str, ledger.LedgerHead | None]:
        """The ledger head of each of `keys` among `heads` (`head`), the heads not read yet read by one
        `git cat-file --batch`."""
        keys = list(keys)
        unread = {key: heads[key] for key in keys if heads.get(key) is not None and heads[key] not in self._heads}
        for key, head in ledger.require_heads(self.git, unread, self.remote).items():
            self._heads[unread[key]] = self._freed(key, head)
        return {key: None if heads.get(key) is None else self._read_head(key, heads[key]) for key in keys}

    def _read_head(self, registry: str, commit: str) -> ledger.LedgerHead:
        if commit not in self._heads:
            self._heads[commit] = self._freed(registry, ledger.require_head(self.git, registry, commit, self.remote))
        return self._heads[commit]

    def _yield_turn(self, keys: list[str], heads: dict[str, str] | None) -> dict[str, str] | None:
        """Before a write: when this clone granted the current head of one of `keys` and a read of the remote brought
        the evidence that another clone is writing it (`observe`) within the retry budget, wait once a random time of
        at most the longest last measured cycle among those ledgers, then return None so the cycle fetches afresh
        (ADR-2.2, *One push for several ledgers*). A clone that wins keeps the objects of every head it builds on, so
        its fetches are shorter than a loser's and its next push lands first unless it leaves a gap."""
        if heads is None:
            heads = self.fetch()
        clone_id = self.runtime.clone_id()
        now = self._clock()
        cycles = []
        for key in keys:
            parent, pace = heads.get(key), self.pace.get(key)
            if parent is None or pace is None or not pace.cycle:
                continue
            contended = pace.foreign_at is not None and now - pace.foreign_at < self.retry_seconds
            if contended and self._read_head(key, parent).minter_clone == clone_id:
                cycles.append(pace.cycle)
        if cycles:
            self._sleep(self._rng.uniform(0, max(cycles)))
            return None
        return heads
