"""Foreign scopes (ADR-33.2.3 to ADR-33.2.6, RUL-171): the store each scope the configuration declares is fetched into,
a bare repository of its own under the clone's git directory, never the clone's object store; the foreign repository
read from it at its fetched tip, with its own configuration and Ledgers; and the verdict of each foreign Citation
there, verified, refused or unverified. Nothing here judges the foreign repository's documents, citations or findings:
only whether an Address this repository writes resolves at that coordinate."""

from __future__ import annotations

import re
import threading
import time
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable

from ..config.config import (REGISTRIES_FILE, SCHEMA_VERSION, STRICT, DesiredState, FormatContext, Registry,
                             current_spelling, reads_schema, state_from, unreadable, validate_documents)
from ..documents import address as grammar
from ..foundation.errors import Diagnostic, Rewrite, TesseraError, fail, from_folder, in_next, literal, name_in_next
from ..foundation import environment as environments
from ..foundation import clonefiles, gitio, objectview
from ..foundation.gitio import ITSELF, Git, scope_repository, stripped
from ..foundation.runtime import read_bytes, remove, remove_tree, write_atomic
from ..foundation.opened import Misplaced, is_root, make_folder
from ..foundation.slug import casefold
from ..foundation.wire import SCOPE_TOO_LONG, ledger_digest
from ..registries import drafted, drafts, ledger, moves as moving
from ..registries.entries import (BOUND, PENDING, RELEASED, REMOVED, RETIRED, SHALLOW, UNBOUND, EntryState,
                                  Judgement, judge)
from ..registries.index import DerivedIndex
from ..registries.names import NamesJudgement, default_declared, judge_names
from ..registries.trees import CommitTree
from . import identity, naming
from .resolution import SKIPPED, skipped, unknown_expected
from .directives import NAME
from ..foundation.scope import SCOPE
from .citations import (BINARY_PROBE, UNMATCHED, CitationTable, ForeignCitation, ForeignName,
                        NameCitation, markdown_scope, scope_key)

TIP_REF = "refs/tessera/tip"
"""Where a scope's store holds the foreign default branch's tip, fetched at depth 1 (ADR-33.2.3)."""
INCOMING = "refs/incoming/"
"""Where a fetch lands the foreign refs before they become the store's (ADR-33.2.3): each ref of the store under its
own name after this prefix, `refs/` dropped, moved into place only when the foreign configuration at the new tip is one
this build reads, and deleted after every fetch."""
STORES = ("tessera", "scopes")
"""The store's directory under the clone's git directory: `$GIT_DIR/tessera/scopes/<scope>.git`."""
FAILED = "failed scope"
"""What an environment remembers of a scope's last fetch that failed (`Failure`, ADR-33.2.3), in memory alone, until one
succeeds. Never an input of a verdict: `check`'s notice reads it, and the lazy fetch skips the scope while it is younger
than `RETRY_SECONDS`."""
FORMER_FAILED = ".failed"
"""Beside a store, the record of a failed fetch that an earlier build wrote, git's line in it (`forget_failures`)."""
UNREAD = ".unread"
"""Beside a store, the foreign tip the last fetch brought and kept out (ADR-33.2.3): its commit and the schema its
configuration states, which the build that fetched it did not read; deleted by the next fetch that brings a readable
tip. It holds only while this build does not read that schema (`last_unread`); after that it is a reason to fetch
(`outlived`)."""
UNREAD_RECORD = re.compile(rb"([0-9a-f]{40}|[0-9a-f]{64}) (-?[0-9]{1,4300})\n")
"""The one form of a record `UNREAD`: the id of the tip and the schema it states."""
RETRY_SECONDS = 600
"""How long after a failed fetch of a scope the lazy fetch attempts none (ADR-33.2.3): ten minutes. `tessr system fetch`
and `tessr sync` always try."""
ANSWER_SECONDS = 5.0
"""How long a git fetch of a scope waits for the remote's first answer, the connection and its first byte
(ADR-33.2.3)."""
IDLE_SECONDS = 30.0
"""How long a git fetch of a scope waits for a next byte once bytes flow (ADR-33.2.3): never a bound on the transfer."""
LAZY_SECONDS = 60.0
"""How long the lazy fetch of a command-line `check`, `brief` or `resolve` fetches scopes in all (ADR-33.2.3); `tessr
system fetch` and `tessr sync` have no total bound."""
INTERIM_SECONDS = 10.0
"""How often at most a request is sent an interim answer while the engine progresses on it (`Pulse`, ADR-3.4): a scope
fetch with no total bound, `tessr system fetch` and `tessr sync`, receiving bytes (ADR-33.2.3), a Ledger write that
retries (ADR-2.2), or a judgement that writes Derived-index records the index did not hold."""
LOCK_LOOK_SECONDS = 1.0
"""How often a fetch waiting for its scope's lock (`Slot`) looks whether the fetch holding it received bytes."""
NAMED_SECONDS = 0.05
"""How long a lazy fetch looks for the environment of the fetch that has just taken its scope's lock (`Slot.another_s`)."""
NO_ANSWER = f"the remote did not answer within {ANSWER_SECONDS:g} s"
STALLED = f"the remote sent nothing for {IDLE_SECONDS:g} s"
TOO_LONG = SCOPE_TOO_LONG
TRACE_PACKET, TRACE_PACK = "fetch.packet", "fetch.pack"
"""The files in a store a git fetch traces its pkt-lines and its pack to (`GIT_TRACE_PACKET`, `GIT_TRACE_PACKFILE`),
read while it runs to see the remote answer and its bytes flow (`Watch`), deleted after it."""
_RECEIVED = re.compile(rb"packet:\s+\S+< ")
LEDGER_PREFIXES = (ledger.REF_PREFIX, ledger.RESET_PREFIX, ledger.FLOOR_PREFIX)
"""The foreign refs fetched whole, under their own names: the Ledgers, the reset refs and the floors (ADR-33.2.3)."""
HELD = (*LEDGER_PREFIXES, TIP_REF, ledger.IDENTITY_REF)
"""Every ref a store holds of its scope: the foreign Ledgers, reset refs and floors, the tip, and the foreign
repository's fingerprint (ADR-30.2.1), fetched whole with the Ledgers."""
PREVIOUS = "refs/tessera/previous/"
"""Where a fetch that moves a store's refs keeps the ones it moved from (ADR-33.2.3): each ref of `HELD` the store
held before it, under its own name after this prefix, `refs/` dropped; the generation before is dropped then, so the
store's pruning keeps exactly the current and the previous tip and Ledger heads, and a read that began before the
fetch reads on."""
FETCH_NEXT = "tessr system fetch"
"""What brings a foreign scope's newer tip (ADR-33.2.3): `tessr system fetch`, which fetches every declared scope after
the remote's Ledgers and records nothing. `tessr sync` fetches them too, but in a drafting tree that holds a finding it
refuses before any fetch (`E-DRAFT-FINDINGS`), and a foreign refusal is such a finding."""
UNVERIFIED = "unverified"
VERIFIED = "verified"
REFUSED = "refused"
TIP_HEX = 12
"""The hex digits of a foreign tip the stamp's line for its scope writes (ADR-33.2.4)."""


def store(git: Git, scope: str) -> Path:
    """The store of `scope` (ADR-33.2.3): `$GIT_DIR/tessera/scopes/<scope>.git`."""
    return git.git_dir().joinpath(*STORES, f"{scope}.git")


def beside(git: Git, scope: str, suffix: str) -> Path:
    """The runtime record `suffix` (`UNREAD`) beside the store of `scope`."""
    path = store(git, scope)
    return path.with_name(path.name + suffix)


def forget_failures(git_dir: Path) -> None:
    """Delete each record of a failed fetch that an earlier build left beside a store: no file holds one (ADR-3.2.2)."""
    root = git_dir.joinpath(*STORES)
    for name in clonefiles.names(root):
        record = root / name
        if name.endswith(f".git{FORMER_FAILED}") and (not clonefiles.is_folder(record) or clonefiles.is_link(record)):
            remove(record)


def store_git(path: Path, tip: str | None = None) -> Git:
    """The store at `path` as git reads it: its own git directory named, whatever the environment says. `tip`, an
    object id the store holds, tells its object format, which git is then not asked."""
    return Git.bare(path, None if tip is None else "sha256" if len(tip) == 64 else "sha1")


def first_error(stderr: bytes) -> str:
    """Git's first line of error, credentials removed; `git failed` when it wrote none."""
    lines = [line.strip() for line in stderr.decode("utf-8", "replace").splitlines() if line.strip()]
    return stripped(lines[0]) if lines else "git failed"


@dataclass(frozen=True)
class Fetch:
    """One scope's fetch: its scope, and git's first line of error, credentials removed, when it failed; `unread`, the
    tip it kept out for its schema, and `kept`, the store's tip it kept then, None when the store holds none."""

    scope: str
    error: str | None = None
    unread: Unread | None = None
    kept: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {"scope": self.scope, "fetched": self.error is None, "error": self.error,
                "unread": self.unread.to_json(self.scope) if self.unread is not None else None,
                "kept": self.kept}


class Pulse:
    """What a request tells its client while the engine progresses on it (ADR-3.4): `send`, the request's interim
    answer, at most every `INTERIM_SECONDS` and only once progress was made since the last one, asked at each look
    (`tick`). The first is due `INTERIM_SECONDS` after the pulse is made, when the request's go-ahead was written.
    Progress is the bytes a scope fetch with no total bound receives, `tessr system fetch` or `tessr sync` (ADR-33.2.3),
    each lost attempt of a Ledger write that goes on, for every request the write serves or that waits behind it on the
    engine's queue (`Engine.lost`, ADR-2.2), and each record a judgement writes that the Derived index did not hold
    (`derived`, `index.deriving`), for the request whose judgement wrote it and each request waiting behind its side
    effect on the engine's queue (`Engine._derived`), and each operation that ends there, for every request behind it
    (`ended`, `Engine._ended`). A record written or an operation ended before the next interim answer is due is told
    when it falls due (`_due`), so the client's silence is the judgement's own: the derivation of one record, or a
    stretch that derives none. A hung fetch or push, and a judgement that writes no new record, make no progress and
    send nothing. Nothing is sent once the request's operation has returned (`close`), so no interim answer is written
    to a connection whose final answer is being written; the lock keeps two from being written at once."""

    def __init__(self, send: Callable[[], None]):
        self.send = send
        self.sent = time.monotonic()
        self.fresh = False
        self.closed = False
        self.timer: threading.Timer | None = None
        self.lock = threading.Lock()

    def received(self) -> None:
        with self.lock:
            self.fresh = True

    def tick(self) -> None:
        with self.lock:
            self._look(timed=False)

    def derived(self) -> None:
        """A record the request wrote that the Derived index did not hold: sent now when an interim answer is due,
        else when it falls due."""
        self._progressed()

    def ended(self) -> None:
        """An operation ahead of the request on the engine's queue ended: told as a record is."""
        self._progressed()

    def _progressed(self) -> None:
        with self.lock:
            self.fresh = True
            self._look(timed=True)

    def close(self) -> None:
        """The request's operation returned: nothing is sent from now on."""
        with self.lock:
            self.closed = True
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None

    def _due(self) -> None:
        with self.lock:
            self.timer = None
            self._look(timed=True)

    def _look(self, timed: bool) -> None:
        """The interim answer sent when progress was made and it is due; when it is not yet due and `timed`, a timer
        set to look again at that instant. Called with the lock held."""
        if self.closed or not self.fresh:
            return
        left = self.sent + INTERIM_SECONDS - time.monotonic()
        if left <= 0:
            self.fresh = False
            self.sent = time.monotonic()
            self.send()
        elif timed and self.timer is None:
            self.timer = threading.Timer(left, self._due)
            self.timer.daemon = True
            self.timer.start()


class Slot:
    """A store's place in the engine (ADR-33.2.3): its `lock`, which lets one fetch of the scope run at a time, beside
    the serial queue, and `received`, the `time.monotonic()` instant its fetch last received bytes, which a fetch
    waiting for the lock reads as its own (`fetch`)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.received = float("-inf")
        self.holder: bytes | None = None
        """The environment whose fetch holds `lock`; None while no fetch does, and until the one that took it is named."""

    def another_s(self, mine: bytes) -> bool:
        """Whether a fetch of another environment than `mine` holds the lock, found held: one that has just taken it is
        given `NAMED_SECONDS` to be named. A store being deleted is held by no fetch (`undeclared_stores`)."""
        until = time.monotonic() + NAMED_SECONDS
        while (holder := self.holder) is None and time.monotonic() < until:
            time.sleep(NAMED_SECONDS / 10)
        return holder not in (None, mine)


_SLOTS: dict[Path, Slot] = {}
_SLOTS_LOCK = threading.Lock()


def slot(path: Path) -> Slot:
    """The `Slot` of the store at `path`, one per store for the process."""
    with _SLOTS_LOCK:
        return _SLOTS.setdefault(path, Slot())


class Watch:
    """What a git fetch of a scope may wait for (ADR-33.2.3), asked while it runs (`Git.run_watched`): the remote's
    first answer, a pkt-line received in the packet trace, within `ANSWER_SECONDS` of the start; once it has answered,
    a next byte of either trace within `IDLE_SECONDS`; and, for a lazy fetch, the instant `until`. Each the reason the
    fetch ends with, None while it may go on. Each byte either trace gains is recorded in the store's `held` slot and
    told to `pulse`, which is asked at every look."""

    def __init__(self, packet: Path, pack: Path, until: float | None, held: Slot, pulse: Pulse | None):
        self.packet, self.pack, self.until = packet, pack, until
        self.held, self.pulse = held, pulse
        self.started = self.last = time.monotonic()
        self.answered = False
        self.read = 0
        self.sizes = (0, 0)

    def __call__(self) -> str | None:
        now = time.monotonic()
        if self.until is not None and now >= self.until:
            return TOO_LONG
        sizes = (_size(self.packet), _size(self.pack))
        if sizes != self.sizes:
            self.sizes, self.last = sizes, now
            self.held.received = now
            if self.pulse is not None:
                self.pulse.received()
            if not self.answered:
                with self.packet.open("rb") as traced:
                    traced.seek(self.read)
                    lines = traced.read(sizes[0] - self.read)
                whole = lines.rfind(b"\n") + 1
                self.read += whole
                self.answered = _RECEIVED.search(lines[:whole]) is not None
        if self.pulse is not None:
            self.pulse.tick()
        if not self.answered:
            return NO_ANSWER if now - self.started > ANSWER_SECONDS else None
        return STALLED if now - self.last > IDLE_SECONDS else None


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


@dataclass(frozen=True)
class Failure:
    """A scope's last failed fetch in one environment, in the engine's memory alone (ADR-33.2.3): when it failed, in
    seconds since the epoch, and git's first line of error."""

    at: float
    error: str

    @property
    def retry(self) -> float:
        """The instant from which the lazy fetch tries the scope again."""
        return self.at + RETRY_SECONDS

    def retry_text(self) -> str:
        """`retry` as the notice writes it: UTC, to the second, ISO 8601."""
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.retry))


def fetch(git: Git, scope: str, url: str, until: float | None = None, lazy: bool = False,
          pulse: Pulse | None = None) -> Fetch | None:
    """Fetch `scope` from `url` into its store (ADR-33.2.3), creating the store when it is absent: the foreign Ledgers,
    reset refs and floors whole and with them the foreign fingerprint (`ledger.IDENTITY_REF`, ADR-30.2.1: asked by a
    pattern, so a repository that holds none fails no fetch, and a ref the pattern brings under another name is
    dropped), then the foreign default branch's tip at depth 1, each landed under `INCOMING` and
    moved into place only when the configuration at the new tip states no schema this build does not read
    (`unread_schema`); a tip that states one keeps the store as it was, recorded beside it (`UNREAD`). A fetch that
    moved the store's refs, or kept a tip out, prunes at once the objects no ref reaches, the previous refs it keeps under `PREVIOUS`
    included. The clone's own object store and its `$GIT_DIR/shallow` are never written. Each git fetch waits for
    the remote as `Watch` says: its first answer within `ANSWER_SECONDS`, a next byte within `IDLE_SECONDS`, and
    nothing past `until`, the end of a lazy fetch (`TOO_LONG`), which a scope reached after it is not attempted for. A
    failure leaves the store as it was, is remembered for its environment (`Failure`) and is answered,
    never raised: an access failure is never an error. `lazy`: a scope whose last failure is younger than
    `RETRY_SECONDS` is not attempted, and answered with that failure.

    One fetch of a scope runs at a time, under its store's lock (`Slot`), beside the engine's serial queue: a lazy
    fetch that finds it held, and by no other environment's fetch, is not attempted and answers None, the scope then judged at its
    store as it stands; held by another's, it waits until `until`, then fetches; any other waits for it, each byte the fetch holding it receives told to `pulse` as if its own (`_acquired`)."""
    if lazy:
        pause = environments.PAUSES.held(_pause_of(git, scope), time.monotonic())
        if pause is not None:
            return Fetch(scope, pause[1].error)
    held_slot = slot(store(git, scope))
    mine = environments.current().identity
    if not held_slot.lock.acquire(blocking=False):
        if lazy and not held_slot.another_s(mine):
            return None
        if not _acquired(held_slot, pulse, until):
            return _failed(git, scope, TOO_LONG)
    held_slot.holder = mine
    try:
        return _fetch(git, scope, url, until, held_slot, pulse)
    finally:
        held_slot.holder = None
        held_slot.lock.release()


def _pause_of(git: Git, scope: str) -> tuple[str, Path]:
    return FAILED, store(git, scope)


def _acquired(held: Slot, pulse: Pulse | None, until: float | None) -> bool:
    """Whether the store's lock was taken before `until`, waited for as long as the fetch holding it runs: each `LOCK_LOOK_SECONDS`, the bytes
    that fetch received since the last look are told to `pulse`, which is asked whether its interim answer is due."""
    seen = held.received
    while not held.lock.acquire(timeout=LOCK_LOOK_SECONDS):
        if pulse is not None:
            if held.received > seen:
                seen = held.received
                pulse.received()
            pulse.tick()
        if until is not None and time.monotonic() >= until:
            return False
    return True


def _fetch(git: Git, scope: str, url: str, until: float | None, held_slot: Slot, pulse: Pulse | None) -> Fetch:
    """`fetch`'s work, its store's lock held."""
    path = store(git, scope)
    if until is not None and time.monotonic() >= until:
        return _failed(git, scope, TOO_LONG)
    if not clonefiles.is_file(path / "HEAD"):
        make_folder(path.parent)
        if is_root():
            _empty_store(path)
    if not clonefiles.is_file(path / "HEAD"):
        make_folder(path)
        made = Git(path, extra_env=ITSELF).run("init", "--bare", "-q")
        if made.returncode != 0:
            return _failed(git, scope, first_error(made.stderr))
    held = store_git(path)
    _drop_incoming(held)
    with gitio.scratch_directory() as scratch:
        failed = _brought(git, scope, url, until, held_slot, pulse, held, Path(scratch))
    if failed is not None:
        return failed
    environments.PAUSES.end(_pause_of(git, scope))
    environments.current().kept.pop(_pause_of(git, scope), None)
    incoming = held.refs(INCOMING)
    tip = incoming.get(_incoming(TIP_REF))
    schema = unread_schema(store_git(path, tip), tip) if tip is not None else None
    unread = beside(git, scope, UNREAD)
    before = held.refs(*HELD)
    moved = False
    kept_out = Unread(tip, schema) if schema is not None else None
    if schema is not None:
        write_atomic(unread, f"{tip} {schema}\n".encode("utf-8"))
    else:
        remove(unread)
        after = {name: oid for name, oid in (("refs/" + name[len(INCOMING):], oid) for name, oid in incoming.items())
                 if name == ledger.IDENTITY_REF or not name.startswith(ledger.IDENTITY_REF)}
        moves = [f"update {name} {oid}" for name, oid in sorted(after.items()) if before.get(name) != oid]
        moves += [f"delete {name}" for name in sorted(before) if name not in after]
        if moves:
            kept = {_previous(name): oid for name, oid in before.items()}
            earlier = held.refs(PREVIOUS)
            moves = ([f"update {name} {oid}" for name, oid in sorted(kept.items()) if earlier.get(name) != oid]
                     + [f"delete {name}" for name in sorted(earlier) if name not in kept] + moves)
            held.check("update-ref", "--stdin", input_bytes="".join(line + "\n" for line in moves).encode("utf-8"))
        moved = bool(moves)
    _drop_incoming(held)
    gitio.forget(_held_key(path))
    if moved or schema is not None:
        held.check("gc", "--quiet", "--prune=now")
    if kept_out is None:
        return Fetch(scope)
    return Fetch(scope, unread=kept_out, kept=held_refs(path).get(TIP_REF))


def _brought(git: Git, scope: str, url: str, until: float | None, held_slot: Slot, pulse: Pulse | None, held: Git,
             traces: Path) -> Fetch | None:
    """The refs of `scope` fetched under `INCOMING`, git's traces written in `traces`; None, or the failure. A trace is a
    scratch file: git opens it by its path, with no check of who owns the folder it is in (ADR-3.2.2)."""
    path = store(git, scope)
    packet, pack = traces / TRACE_PACKET, traces / TRACE_PACK
    traced = held.tracing({"GIT_TRACE_PACKET": str(packet), "GIT_TRACE_PACKFILE": str(pack)})
    quiet = ("--quiet", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance", "--no-write-commit-graph")
    repository = scope_repository(url)
    for argv in (("fetch", *quiet, repository, *(f"+{prefix}*:{_incoming(prefix)}*" for prefix in LEDGER_PREFIXES),
                  f"+{ledger.IDENTITY_REF}*:{_incoming(ledger.IDENTITY_REF)}*"),
                 ("fetch", *quiet, "--depth=1", repository, f"+HEAD:{_incoming(TIP_REF)}")):
        for trace in (packet, pack):
            trace.unlink(missing_ok=True)
        try:
            result, reason = traced.run_watched(Watch(packet, pack, until, held_slot, pulse), *argv)
        finally:
            for trace in (packet, pack):
                trace.unlink(missing_ok=True)
        if result is None:
            _unlocked(path)
        if result is None or result.returncode != 0:
            _drop_incoming(held)
            return _failed(git, scope, reason if result is None else first_error(result.stderr))
    return None


def _empty_store(path: Path) -> None:
    """An empty store at `path`, written by root's `tessr` as it writes an object view: `git init` would make one by its
    path, whatever stands there by then."""
    gitio.trust_store(path)
    remove_tree(path, quiet=True)
    sha256 = environments.current().variables.get("GIT_DEFAULT_HASH") == "sha256"
    config = f"[core]\n\trepositoryformatversion = {int(sha256)}\n\tfilemode = true\n\tbare = true\n"
    objectview.write(path, {"HEAD": b"ref: refs/heads/main\n",
                            "config": (config + ("[extensions]\n\tobjectFormat = sha256\n" if sha256 else "")).encode("ascii")},
                     ("objects", "refs"))


def _previous(ref: str) -> str:
    """Where a fetch that moves the store keeps its `ref` as it was: under `PREVIOUS`, its `refs/` dropped."""
    return PREVIOUS + ref[len("refs/"):]


def _held_key(path: Path) -> tuple:
    return ("scope refs", str(path))


@dataclass(frozen=True)
class Generation:
    """What a store holds as a request reads it first: its refs of `HELD`, by full name, without a tip this build does
    not read, which counts as none (ADR-33.2.3); that tip, `unread`; and the bytes of the configuration at the tip."""

    refs: dict[str, str]
    unread: Unread | None
    configuration: bytes | None


def _generation(path: Path) -> Generation:
    """The store at `path`, read once per request (`gitio.remembered`, ADR-33.2.3): a fetch beside the request may move
    its refs, and every read of the request, its tip, its Ledger heads, its coordinate, is of one generation; a fetch
    the request itself makes reads them again after it."""
    def read() -> Generation:
        held = store_git(path)
        refs = held.refs(*HELD)
        tip = refs.get(TIP_REF)
        if tip is None:
            return Generation(refs, None, None)
        data = _configuration(store_git(path, tip), tip)
        schema = _schema_unread(data)
        if schema is None:
            return Generation(refs, None, data)
        return Generation({name: oid for name, oid in refs.items() if name != TIP_REF}, Unread(tip, schema), None)

    return gitio.remembered(_held_key(path), read)


def held_refs(path: Path) -> dict[str, str]:
    """The refs of `HELD` the store at `path` holds, a tip this build does not read left out (`_generation`)."""
    return dict(_generation(path).refs)


def _incoming(ref: str) -> str:
    """Where a fetch lands the store's `ref`: under `INCOMING`, its `refs/` dropped."""
    return INCOMING + ref[len("refs/"):]


def _unlocked(path: Path) -> None:
    """The lock files a git fetch ended by its watch (`Watch`) leaves in the store at `path` deleted: its shallow
    file's, its packed refs' and its refs': the store is this clone's own, and its fetches run one at a time (`Slot`), so a lock
    no git holds would refuse every later fetch. Its partial pack is pruned with the next fetch that moves the store."""
    locks = [below / name for below, _, names in clonefiles.walk(path / "refs") for name in names if name.endswith(".lock")]
    for lock in (path / "shallow.lock", path / "packed-refs.lock", *locks):
        remove(lock)


def _drop_incoming(held: Git) -> None:
    """Every ref under `INCOMING` deleted: a fetch's landing place holds nothing between fetches."""
    names = sorted(held.refs(INCOMING))
    if names:
        held.check("update-ref", "--stdin", input_bytes="".join(f"delete {name}\n" for name in names).encode("utf-8"))


def unread_schema(held: Git, tip: str) -> int | None:
    """The schema the foreign configuration at `tip` states when it is one this build does not read (ADR-33.2.3): newer
    than its own, or older and carried by no release (`reads_schema`); None when this build reads it, or none can be
    read from it, which `opened` then reports."""
    return _schema_unread(_configuration(held, tip))


def _configuration(held: Git, tip: str) -> bytes | None:
    spec = f"{tip}:{REGISTRIES_FILE}"
    return held.read_paths([spec])[spec]


def _schema_unread(data: bytes | None) -> int | None:
    """`unread_schema` of a configuration's bytes."""
    try:
        plain = tomllib.loads(data.decode("utf-8")) if data is not None else {}
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    schema = plain.get("schema")
    return schema if type(schema) is int and not reads_schema(schema) else None


def _failed(git: Git, scope: str, error: str) -> Fetch:
    now, failure = time.monotonic(), Failure(time.time(), error)
    environments.PAUSES.begin(_pause_of(git, scope), now, now + RETRY_SECONDS, failure)
    environments.current().kept[_pause_of(git, scope)] = failure
    return Fetch(scope, error)


def last_failure(git: Git, scope: str) -> Failure | None:
    """The last fetch of `scope` that failed in this environment, with none of it succeeding since; None otherwise."""
    kept = environments.current().kept.get(_pause_of(git, scope))
    pause = environments.PAUSES.held(_pause_of(git, scope), time.monotonic()) if kept is None else None
    return kept if pause is None else pause[1]


@dataclass(frozen=True)
class Unread:
    """A foreign tip this build does not read: its commit and the schema its configuration states."""

    tip: str
    schema: int

    def next(self, scope: str) -> str:
        """What brings a verdict on `scope`'s citations (ADR-33.2.3), a fetch alone bringing the same tip again: for a
        newer schema the upgrade of this build, whose own `check` names this project's bump, then fetches the scope; for
        an older one no release carried, the scope's own move."""
        if self.schema > SCHEMA_VERSION:
            return (f"upgrade tessr to a build that reads schema {self.schema}; then see whether this project needs a "
                    "schema bump too: tessr check")
        return (f"move {scope}'s configuration to schema {SCHEMA_VERSION} in its own repository, then fetch it: "
                f"{FETCH_NEXT}")

    def to_json(self, scope: str) -> dict[str, Any]:
        return {"tip": self.tip, "schema": self.schema, "next": self.next(scope)}


def last_unread(git: Git, scope: str) -> Unread | None:
    """The tip of `scope` this build does not read (ADR-33.2.3): the one its last fetch kept out, while this build does
    not read its schema; with no record, the one its store holds, as another build fetched it. None when there is
    none."""
    record = _unread_record(git, scope)
    if record is not None:
        return None if reads_schema(record.schema) else record
    path = store(git, scope)
    return _generation(path).unread if clonefiles.is_file(path / "HEAD") else None


def outlived(git: Git, scope: str) -> bool:
    """Whether the record of a tip kept out of `scope`'s store names a schema this build reads (ADR-33.2.3): written
    before an upgrade, it is told by no command, and asks the lazy fetch for the scope, whatever its store holds."""
    record = _unread_record(git, scope)
    return record is not None and reads_schema(record.schema)


def _unread_record(git: Git, scope: str) -> Unread | None:
    """The record `UNREAD` of `scope` as it was written; None when there is none, or a file in any other form. An answer
    shows what it holds, so for root it is read as any file of the clone, never as one whose text stays inside."""
    try:
        data = read_bytes(beside(git, scope, UNREAD))
    except FileNotFoundError:
        return None
    record = UNREAD_RECORD.fullmatch(data)
    return None if record is None else Unread(record[1].decode("ascii"), int(record[2]))


def fetch_all(git: Git, declared: dict[str, str], lazy: bool = False, pulse: Pulse | None = None) -> list[Fetch]:
    """Every scope `declared` names fetched from its URL, in scope order (ADR-33.2.3), `pulse` told of the bytes each
    receives;
    `lazy`, the lazy fetch of a command-line read, all within `LAZY_SECONDS` together, each scope after the ones before
    it, none retried within `RETRY_SECONDS` of its last failure, and none whose store another fetch holds, which is
    left out of the answer (`fetch`)."""
    until = time.monotonic() + LAZY_SECONDS if lazy else None
    return [fetched for scope in sorted(declared)
            if (fetched := fetch(git, scope, declared[scope], until, lazy, pulse)) is not None]


def undeclared_stores(git: Git, state: DesiredState) -> list[str]:
    """Each store of a scope `state` declares no table for deleted, with its records, under its lock (ADR-33.2.3), and no failure of its fetch remembered:
    deleting one loses nothing a fetch does not bring back. The scopes whose store was deleted, in order."""
    root = git.git_dir().joinpath(*STORES)
    declared = {_pause_of(git, scope) for scope in state.scopes}

    def undeclared(what: Any) -> bool:
        return what[0] == FAILED and what[1].parent == root and what not in declared

    environments.PAUSES.forget(undeclared)
    for what in [what for what in environments.current().kept if isinstance(what, tuple) and undeclared(what)]:
        environments.current().kept.pop(what)
    if not clonefiles.is_folder(root):
        return []
    gone = sorted(name[:-len(".git")] for name in clonefiles.names(root)
                  if name.endswith(".git") and clonefiles.is_folder(root / name) and name[:-len(".git")] not in state.scopes)
    for scope in gone:
        with slot(store(git, scope)).lock:
            remove_tree(store(git, scope))
            for suffix in (UNREAD,):
                remove(beside(git, scope, suffix))
    return gone


def coordinate(git: Git, scope: str) -> str | None:
    """The coordinate a scope's store holds (ADR-33.2.4), as the request read it first (`held_refs`): `<tip> <ledger
    digest>`, None when it was never fetched.
    Two equal coordinates judge alike; a lazy fetch that leaves it equal moved nothing a judgement read of it."""
    path = store(git, scope)
    if not clonefiles.is_file(path / "HEAD"):
        return None
    refs = held_refs(path)
    tip = refs.get(TIP_REF)
    if tip is None:
        return None
    return f"{tip} {ledger_digest(_ledgers(refs))}"


@dataclass
class Foreign:
    """A foreign scope read from its store at its fetched tip (ADR-33.2.4): the store's git, the tip, each Ledger head
    by key and their digest, the scope's own configuration at the tip and its tree; `problem`, why the configuration
    cannot be read there, every Citation of the scope then unverified."""

    scope: str
    git: Git
    tip: str
    refs: dict[str, str]
    digest: str
    index: DerivedIndex
    identity: str | None = None
    """The foreign repository's fingerprint as the scope's last fetch brought it (ADR-30.2.1), None where it brought
    none."""
    state: DesiredState | None = None
    problem: str | None = None
    clone: Path | None = None
    """The local clone the git setting `tessera.scope.<scope>.clone` names (ADR-33.2.5), never committed: opened for
    navigation, and read by a refusal's `found` alone, never for a verdict."""
    _judged: dict[str, Judgement] = field(default_factory=dict, repr=False)
    _names: list[NamesJudgement] = field(default_factory=list, repr=False)
    _moves: list[moving.Moves] = field(default_factory=list, repr=False)
    _heads: list[dict[str, ledger.LedgerHead | None]] = field(default_factory=list, repr=False)
    _trail: list[Trail] = field(default_factory=list, repr=False)

    @property
    def tree(self) -> CommitTree:
        return CommitTree(self.git, self.scope, self.tip)

    @property
    def line(self) -> str:
        """The stamp's line for this scope (ADR-33.2.4)."""
        return f"scope {self.scope} at {self.tip[:TIP_HEX]}, ledgers {self.digest}"

    def to_json(self) -> dict[str, Any]:
        return {"tip": self.tip, "ledgers": self.digest}

    def recorded(self, key: str) -> ledger.LedgerHead | None:
        """`key`'s Ledger head as the scope's Ledger records it, None when the store holds none of it."""
        commit = self.refs.get(key)
        found = ledger.read_head(self.git, commit) if commit is not None else None
        return found if found is not None and found.registry == key else None

    def head(self, key: str) -> ledger.LedgerHead | None:
        """`key`'s Ledger head as the scope's own judgement of its Default branch reads it at the tip (ADR-33.2.4,
        RUL-209): the drafted retirements and restorations of its Moves file applied to its recorded heads
        (`drafted.apply`), so an ending that landed reads as made before a validation records it. A line the scope's
        own judgement refuses is left unapplied. Its relinks are read by the judgement of the tip (`judge`)."""
        if self.state is None:
            return self.recorded(key)
        if not self._heads:
            recorded = {declared: self.recorded(declared) for declared in self.state.ledger_keys()}
            self._heads.append(drafted.apply(recorded, self.moves(), self._reading()).heads)
        return self._heads[0].get(key)

    def _reading(self) -> drafted.Reading:
        """What the tip's drafted acts are applied against (`drafted.Reading`), as the scope's own judgement of its
        Default branch reads them: the names the tip declares; a Temporary registry's Entry removed where the tip
        deletes its row or file. The store holds the tip alone, so no removal is read from its history."""
        names = self.state.names

        def removed(registry: Registry, head: ledger.LedgerHead, number: int) -> bool:
            tree = self.tree
            tree.prepare([registry])
            return judge(self.git, registry, head, tree, self.index).entries[number].state == REMOVED

        return drafted.reading_of(self.git, self.state,
                                  lambda: default_declared(self.git, self.state, names) if names is not None
                                  else frozenset(), removed)

    def judgement(self, registry: Registry) -> Judgement:
        if registry.key not in self._judged:
            tree = self.tree
            tree.prepare([registry])
            self._judged[registry.key] = judge(self.git, registry, self.head(registry.key), tree, self.index)
        return self._judged[registry.key]

    def names(self) -> NamesJudgement | None:
        """The scope's Global registry judged at its tip against its Ledger; None when it declares none."""
        if self.state is None or self.state.names is None:
            return None
        if not self._names:
            self._names.append(judge_names(self.git, self.state, self.head(self.state.names.key), self.tree,
                                           self.index))
        return self._names[0]

    def moves(self) -> moving.Moves:
        """The scope's moves file at its tip: its drafted acts read into its heads (`head`), its section moves only to
        propose a rewrite (`trail`, ADR-33.2.4, ADR-33.2.6)."""
        if not self._moves:
            self._moves.append(moving.read(self.tree, self.state.as_declared))
        return self._moves[0]

    def trail(self) -> Trail:
        """The section moves of the scope's moves file, its ids and titles read through the Ledgers' `map` as the
        scope's own judgement reads them (ADR-6.2)."""
        if not self._trail:
            def finals() -> dict[str, str]:
                return drafts.granted_all(self.state, {key: self.head(key) for key in self.state.registries})

            self._trail.append(Trail(self, self.moves().through(finals), identity.Granted(finals, self.state.as_declared)))
        return self._trail[0]

    def registry_of(self, prefix: str) -> Registry | None:
        return next((registry for registry in self.state.registries.values() if registry.prefix == prefix), None)

    def nodes(self, registry: Registry, entry_id: str, path: str, key: str | None) -> dict[str, str] | None:
        """The titles of the Entry `entry_id`'s nodes at the tip by Address, its own included; None when its document
        holds a form error, which no Address into it resolves past."""
        judgement = self.judgement(registry)
        data = judgement.data if registry.is_file else self.tree.read(path)
        if data is None:
            return None
        table = self.index.entry_addresses(registry, data, entry_id, key)
        if table["errors"]:
            return None
        return {entry_id: table["root"][6], **{node[0]: node[6] for node in table["nodes"]}}

    def entry(self, address: str) -> tuple[Registry, EntryState] | None:
        """The Entry of `address` where a section of it can resolve at the tip: one whose document the tip holds."""
        parsed = grammar.parse(address)
        registry = self.registry_of(parsed.prefix) if parsed is not None else None
        entry = self.judgement(registry).entries.get(parsed.number) if registry is not None else None
        return (registry, entry) if entry is not None and entry.declares else None

    def body(self, address: str) -> str | None:
        """The body hash of the node `address` at the tip, as a `section` line records one (`identity.body_identity`);
        None for no node of a document."""
        held = self.entry(address)
        if held is None:
            return None
        registry, entry = held
        data = self.judgement(registry).data if registry.is_file else self.tree.read(entry.path)
        if data is not None and entry.key is not None:
            row = self.index.rows(data, registry).find(entry.key)
            data = data[row.start:row.end]
        facts = identity.node_facts(self.git, data, entry.entry_id, registry) if data is not None else None
        return next((node.body for node in facts or () if node.address == address), None)


@dataclass(frozen=True)
class End:
    """Where the recorded moves of a section lead: an `address`, or None where they are lost, and `why`."""

    address: str | None
    why: str


@dataclass(frozen=True)
class Step:
    """One `section` or `confirm` line: the node at `source` titled `source_title`, with the body `body` (None: not
    recorded), is the node at `target` titled `target_title` after it; `target` is None for a dropped section.
    `clashing`: another line of the file gives the same section another target."""

    source: str
    source_title: str
    body: str | None
    target: str | None
    target_title: str
    clashing: bool

    @property
    def leaves(self) -> bool:
        """Whether the section leaves its Entry."""
        return self.target is None or self.target.split(".", 1)[0] != self.source.split(".", 1)[0]


class Trail:
    """What the moves file of the scope `view` says of its sections, followed from line to line (ADR-33.2.6). A section
    is its Address and its title, as R1 to R3 follow it (ADR-6.2): the line after one that gives it `(address, title)`
    is a later line that starts there. A section renamed or moved with no line breaks the trail, and a trail that breaks
    or forks proves no Address."""

    def __init__(self, view: Foreign, moves: moving.Moves, granted: identity.Granted) -> None:
        self.view = view
        self.granted = granted
        clashing = {line.number for line, _, _ in moves.conflicts()}
        self.steps = [self._step(move, line.number in clashing) for line, move in moves.keyed_lines()]
        self._starting: dict[tuple[str, str], list[int]] = {}
        for index, step in enumerate(self.steps):
            self._starting.setdefault((step.source, step.source_title), []).append(index)

    def _step(self, move: moving.SectionMove | moving.Confirmation, clashing: bool) -> Step:
        if isinstance(move, moving.Confirmation):
            source, target = move.address, move.address
        else:
            source, target = move.source, None if move.target == moving.DROPPED else move.target
        return Step(source, self.granted(move.source_title), move.source_body, target, self.granted(move.target_title),
                    clashing)

    def ends(self, address: str, standing: str | None) -> frozenset[End]:
        """Every End a section cited at `address` can have reached, `standing` its title at the tip, None when none
        stands there. A Citation does not say which section it meant, so for one that is gone each line that starts or
        ends at the Address counts; one that stands has moved only where its Entry is retired and a line gives it to
        another (AC-431). None when no line says so."""
        if standing is None:
            starts = [index for index, step in enumerate(self.steps) if address in (step.source, step.target)]
        else:
            starts = self._given_away(address, standing, 0)
        return self._reached(starts)

    def dropped(self, address: str) -> bool:
        """Whether every line that starts at `address` drops its section."""
        return all(step.target is None for step in self.steps if step.source == address)

    def rests(self, address: str) -> bool:
        """Whether a Citation of `address` is verified and no line moves it on, so a rewrite to it is the last."""
        held = self.view.entry(address)
        titles = self.view.nodes(held[0], held[1].entry_id, held[1].path, held[1].key) if held is not None else None
        return titles is not None and address in titles and not self._given_away(address, titles[address], 0)

    def _given_away(self, address: str, title: str, after: int) -> list[int]:
        """The lines from `after` on that give another Entry the section `title` of the retired Entry of `address`."""
        held = self.view.entry(address)
        if held is None or held[1].state != RETIRED:
            return []
        return [index for index in self._starting.get((address, self.granted(title)), ())
                if index >= after and self.steps[index].leaves]

    def _onward(self, index: int) -> list[int]:
        step = self.steps[index]
        return [] if step.target is None else [later for later in self._starting.get((step.target, step.target_title), ())
                                               if later > index]

    def _reached(self, starts: list[int]) -> frozenset[End]:
        """The Ends of the lines `starts`: each line's is read after those of every line it leads to, all of them later
        in the file, so a cycle of moves ends."""
        reachable: set[int] = set()
        pending = list(starts)
        while pending:
            index = pending.pop()
            if index not in reachable:
                reachable.add(index)
                pending += self._onward(index)
        ends: dict[int, frozenset[End]] = {}
        for index in sorted(reachable, reverse=True):
            ends[index] = self._end(index, frozenset().union(*(ends[later] for later in self._onward(index))))
        return frozenset().union(*(ends[index] for index in starts))

    def _end(self, index: int, onward: frozenset[End]) -> frozenset[End]:
        """The Ends past the line `index`, `onward` those of the lines that move its section again. The section is where
        the line puts it when the tip holds its title there, unless a later line took a section of that title away: the
        one that stands there may be another, and only its body tells, or, where the line records none, that every
        section taken away stands too."""
        step = self.steps[index]
        if step.clashing:
            return frozenset({End(None, f"two lines give {step.source} {literal(step.source_title)} different targets")})
        if step.target is None:
            return frozenset({End(None, f"{step.source} {literal(step.source_title)} was dropped")})
        found = self._found(step)
        if found is not None:
            return onward or frozenset({End(None, f"{step.source} {literal(step.source_title)} moved to {step.target} "
                                                  f"{literal(step.target_title)}, and the tip holds {found} there")})
        if self._given_away(step.target, step.target_title, index + 1):
            return onward
        here = frozenset({End(step.target, f"{step.source} {literal(step.source_title)} moved to {step.target}")})
        told = (self.view.body(step.target) == step.body if step.body is not None
                else all(end.address is not None for end in onward))
        return here if not onward or told else here | onward

    def _found(self, step: Step) -> str | None:
        """What the tip holds at the target of `step` in place of the section the line put there; None when it holds
        that section, or the Entry the line names alone."""
        held = self.view.entry(step.target)
        if held is None:
            return "no document"
        registry, entry = held
        titles = self.view.nodes(registry, entry.entry_id, entry.path, entry.key)
        if titles is None:
            return "a document with a form error"
        if step.target not in titles:
            return "no section"
        title = self.granted(titles[step.target])
        return None if step.target == entry.entry_id or title == step.target_title else literal(title)


CLONE_SETTING = "tessera.scope.{scope}.clone"
"""The git setting naming a scope's local clone (ADR-33.2.5), in the clone's `.git/config` or the user's own."""


def clone_command(scope: str) -> str:
    """The command that names `scope`'s local clone (ADR-33.2.5), `<path>` standing for the clone's: what the hover
    card of a foreign Address names while no setting names one, since definition then opens nothing."""
    return f"git config {CLONE_SETTING.format(scope=scope)} <path>"


def local_clone(git: Git, scope: str) -> Path | None:
    """The clone the git setting names for `scope`, read from git's configuration alone; None without one."""
    found = git.run("config", "--get", CLONE_SETTING.format(scope=scope))
    value = found.text.strip() if found.returncode == 0 else ""
    return environments.expanded(value) if value else None


def _ledgers(refs: dict[str, str]) -> dict[str, str]:
    """The foreign Ledger heads among a store's `refs`, by full name."""
    return {name: oid for name, oid in refs.items() if name.startswith(ledger.REF_PREFIX)}


def opened(git: Git, index: DerivedIndex, scope: str) -> Foreign | None:
    """The scope's store read at its fetched tip (`Foreign`), the tip and Ledger heads the request read first
    (`_generation`), its configuration one of a released schema through its reader (ADR-33.2.3); None when it was never
    fetched, or holds no tip this build reads."""
    path = store(git, scope)
    if not clonefiles.is_file(path / "HEAD"):
        return None
    generation = _generation(path)
    read = generation.refs
    tip = read.get(TIP_REF)
    if tip is None:
        return None
    held = store_git(path, tip)
    ledgers = _ledgers(read)
    refs = {name[len(ledger.REF_PREFIX):]: oid for name, oid in ledgers.items()}
    found = Foreign(scope, held, tip, refs, ledger_digest(ledgers), index.read_through(held), clone=local_clone(git, scope),
                    identity=ledger.read_identity(held, ledger.IDENTITY_REF)
                    if ledger.IDENTITY_REF in read else None)
    data = generation.configuration
    if data is None:
        found.problem = f"{scope} holds no {REGISTRIES_FILE} at its tip"
        return found
    try:
        plain = current_spelling(tomllib.loads(data.decode("utf-8")))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        found.problem = f"{scope}'s {REGISTRIES_FILE} does not parse at its tip"
        return found
    remote = plain.get("allocator", {}).get("remote", "") if isinstance(plain.get("allocator"), dict) else ""
    context = FormatContext(held, (remote,) if isinstance(remote, str) and remote else (), released=True)
    documents, diagnostics = validate_documents({REGISTRIES_FILE: data}, context)
    if unreadable(diagnostics):
        found.problem = (f"{scope}'s configuration at its tip is one this build does not read "
                         f"({diagnostics[0].code}: {diagnostics[0].message})")
        return found
    found.state = state_from(documents, tip, data, plain.get("project", {}).get("default_branch") or "HEAD")
    return found


ACTIVE_NAME = "active"
PENDING_NAME = "pending"
RETIRED_NAME = "retired"
RELEASED_NAME = "released"


@dataclass(frozen=True)
class NameStatus:
    """What a foreign scope's Ledger and declaring files at its tip say of one of its names (ADR-33.2.11): `active`,
    declared and bound; `pending`, declared and bound to no Entry yet; `retired`, with the primary name of its
    successor when the Ledger names one; `released`."""

    status: str
    successor: str | None = None


def name_statuses(view: Foreign) -> dict[str, NameStatus]:
    """Every name a foreign name may end at, with its status (ADR-33.2.11): the names and aliases the scope's declaring
    files declare at its tip, and the retired and released names its Global registry's Ledger records; none when the
    scope declares no Global registry."""
    names = view.names()
    if names is None:
        return {}
    bindings = names.bindings()
    declared = names.declared()
    primary = {named.name: row.names[0].name for row in names.rows for named in row.names}
    out: dict[str, NameStatus] = {}
    for name in declared:
        bound = bindings.get(name)
        out[name] = NameStatus(PENDING_NAME) if bound is None else _bound_status(bound, bindings, primary)
    for name, bound in bindings.items():
        if name not in out and bound.state in (ledger.RETIRED, ledger.RELEASED):
            out[name] = _bound_status(bound, bindings, primary)
        elif name not in out:
            out[name] = NameStatus(PENDING_NAME)
    return out


def _bound_status(bound: ledger.NameBinding, bindings: dict[str, ledger.NameBinding],
                  primary: dict[str, str]) -> NameStatus:
    if bound.state == ledger.RELEASED:
        return NameStatus(RELEASED_NAME)
    if bound.state != ledger.RETIRED:
        return NameStatus(ACTIVE_NAME)
    successor, seen = bound.successor or None, {bound.name}
    while successor is not None and successor in bindings and bindings[successor].state == ledger.RETIRED \
            and successor not in seen:
        seen.add(successor)
        successor = bindings[successor].successor or None
    return NameStatus(RETIRED_NAME, primary.get(successor, successor) if successor is not None else None)


def declaring_scopes(git: Git, index: DerivedIndex, state: DesiredState, argument: str) -> list[str]:
    """The scopes `state` declares whose fetched names hold `argument` as a name or an alias, case folded, active
    (ADR-33.2.11): what a bare `brief` of a name this repository does not declare names as `tessr brief
    <scope>::<name>`, so the scope's friction is met once, at the refusal."""
    out = []
    for scope in sorted(state.scopes):
        view = opened(git, index, scope)
        if view is None or view.state is None:
            continue
        statuses = name_statuses(view)
        folded = casefold(argument)
        if any(casefold(name) == folded and status.status == ACTIVE_NAME for name, status in statuses.items()):
            out.append(scope)
    return out


def with_foreign_names(git: Git, index: DerivedIndex, state: DesiredState, table: CitationTable) -> CitationTable:
    """`table` with its foreign names (ADR-33.2.11): each markdown file holding a head after a scope `state` declares
    scanned (`naming.foreign_scan`) against that scope's names as its store holds them, or for its head alone when it
    was never fetched; and the coordinate of each fetched scope, which keys the name records."""
    if not state.scopes:
        return table
    held = sorted({head[3] for record in table.sources.records.values() for head in record.get("heads", ())
                   if head[3] in state.scopes})
    if not held:
        return table
    views = {scope: opened(git, index, scope) for scope in held}
    tables = {scope: naming.ForeignNames(tuple(sorted(name_statuses(view))))
              if view is not None and view.state is not None else None for scope, view in views.items()}
    keys = tuple(f"{scope} {view.tip} {view.digest}" for scope, view in sorted(views.items()) if view is not None)
    sources = table.sources
    paths = sorted((path for path, record in sources.records.items() if path.endswith(".md")
                    and any(head[3] in tables for head in record.get("heads", ()))),
                   key=lambda path: path.encode("utf-8", "surrogateescape"))
    unread = sorted({table.blobs[path] for path in paths if path not in sources.data and path in table.blobs})
    found = git.read_objects(unread) if unread else {}
    out: list[ForeignName] = []
    taken: list[ForeignName] = []
    for path in paths:
        data = sources.data.get(path)
        if data is None and path in table.blobs and found.get(table.blobs[path]):
            data = found[table.blobs[path]][1]
        if data is None or b"\0" in data[:BINARY_PROBE]:
            continue
        oid = table.blobs.get(path)
        record = (sources.scopes.get(oid) or index.get("scope", scope_key(oid))) if oid is not None else None
        if record is None:
            record = markdown_scope(data)
        addresses = {(line, start) for line, _, start, *_ in sources.records[path]["foreign"]}
        scope = naming.NameScope.of(record)
        out += naming.foreign_scan(path, data, scope, sources.records[path]["heads"], addresses, tables)
        if scope.unread:
            taken += [named for named in naming.foreign_scan(path, data, scope.as_if_read(),
                                                             sources.records[path]["heads"], addresses, tables)
                      if any(line in scope.unread for line, _, _ in named.pieces)]
    return replace(table, foreign_names=out, scope_keys=keys, unread_foreign_names=taken,
                   directives=[naming.taking(directive, NAME, taken) for directive in table.directives])


def name_verdict(named: ForeignName, view: Foreign, statuses: dict[str, NameStatus]) -> Diagnostic | None:
    """The finding of a foreign name Citation of a fetched scope (ADR-33.2.11, RUL-171.4): None for a name declared at
    the tip and bound; `E-CITE-NAME-RETIRED` for a retired or released one, its `next:` the rewrite to the successor's
    primary name with the scope, which `tessr fix` writes, else the words to write; `E-CITE-PENDING` for a name its
    Ledger binds to no Entry yet; `E-CITE-UNKNOWN` at the head for one no name matches, its `did you mean:` the names
    within an edit distance of 2, or the two that tie after folding."""
    scope = named.scope
    if named.kind == UNMATCHED:
        near = list(named.ties) or naming.near_names(named.span, statuses)
        return Diagnostic("E-CITE-UNKNOWN", named.location,
                          f"{named.span}: no name of {scope} ends there"
                          + (", only after case folding, and more than one does" if named.ties else "")
                          + f", in scope {scope} at {view.tip[:TIP_HEX]}", f"a name {scope} declares", named.span,
                          "write a name of the scope as it declares it, or the words you mean",
                          suggestions=tuple({"address": f"{scope}::{name}", "title": None, "why": "near"}
                                            for name in near), path=named.path)
    status = statuses[named.name]
    if status.status == ACTIVE_NAME:
        return None
    if status.status == PENDING_NAME:
        return Diagnostic("E-CITE-PENDING", named.location,
                          f"{named.written} is declared at {scope}'s tip and its Ledger binds it to no Entry yet, in "
                          f"scope {scope} at {view.tip[:TIP_HEX]}", "a name bound to an Entry", "no Entry",
                          f"cite it once {scope} binds it to an Entry, then fetch it: {FETCH_NEXT}", path=named.path)
    if status.successor is not None:
        new = f"{scope}::{status.successor}"
        one_line = "\n" not in named.span
        return Diagnostic("E-CITE-NAME-RETIRED", named.location,
                          f"{named.written} is a retired name of {scope}, succeeded by {status.successor}, in scope "
                          f"{scope} at {view.tip[:TIP_HEX]}", new, named.span, f"rewrite it to {in_next(new, 'the successor named above')}"
                          + (": tessr fix" if one_line else ""),
                          rewrites=(Rewrite(named.path, named.line, named.start, named.start + len(named.span),
                                            named.span, new),) if one_line else (), path=named.path)
    return Diagnostic("E-CITE-NAME-RETIRED", named.location,
                      f"{named.written} is a {status.status} name of {scope}, in scope {scope} at "
                      f"{view.tip[:TIP_HEX]}", f"a name {scope} declares", named.span,
                      "write the words you mean", path=named.path)


def local_location(citation: ForeignCitation | ForeignName) -> str:
    """Where a foreign Citation is written in this clone, as an answer locates it: from the folder of the request
    served (ADR-37.2.3, `from_folder`)."""
    return from_folder(citation.location)


@dataclass(frozen=True)
class Verdict:
    """One foreign Citation's verdict (ADR-33.2.4): `verified`, `refused` with its finding, or `unverified`."""

    citation: ForeignCitation | ForeignName
    verdict: str
    finding: Diagnostic | None = None

    def to_json(self) -> dict[str, Any]:
        return {"location": local_location(self.citation), "token": self.citation.written, "verdict": self.verdict}


def _refusal(code: str, citation: ForeignCitation, view: Foreign, why: str, expected: str, found: str,
             next_action: str, rewrites: tuple[Rewrite, ...] = ()) -> Diagnostic:
    return Diagnostic(code, citation.location, f"{citation.written}: {why}, in scope {citation.scope} at "
                      f"{view.tip[:TIP_HEX]}", expected, found, next_action, rewrites=rewrites, path=citation.path)


def _newer(citation: ForeignCitation, view: Foreign, fetched: bool, otherwise: str) -> str:
    """The `next:` of an Address the fetched tip does not hold: before this run fetched the scope, the fetch first,
    since the Address may be newer than the fetch; after, `otherwise` alone."""
    if fetched:
        return otherwise
    return (f"if {citation.written} was written in {citation.scope} after this clone's fetch at "
            f"{view.tip[:TIP_HEX]}: {FETCH_NEXT}; if it was not: {otherwise}")


def verdict(citation: ForeignCitation, view: Foreign, fetched: bool) -> Diagnostic | None:
    """The finding of `citation` against its scope read at its fetched tip (ADR-33.2.4, ADR-33.2.6, ADR-33.2.11), as a
    local Address is resolved: None when it resolves, a retired Entry's Citation included; a name's number
    `E-CITE-NAME-NUMBER` in place of every other verdict; an Address the scope never allocated `E-CITE-UNKNOWN`; an
    allocated Entry the tip does not hold `E-CITE-PENDING`, a released or removed one as locally; a section the tip
    does not hold `E-CITE-SECTION`, or `E-CITE-STALE` with the rewrite, the scope written, where the scope's moves file
    records where it went (`section_move`). `fetched`: this run fetched the scope, so an Address it does not hold is not one a fetch
    could bring."""
    state = view.state
    parsed = grammar.parse(citation.address)
    names = view.names()
    named = names is not None and parsed.prefix in (state.names.prefix, *names_former(names))
    owner = state.names if named else view.registry_of(parsed.prefix)
    if citation.zeros and owner is not None and owner.cite_policy == STRICT:
        return padded(citation, view, owner.key)
    if named:
        return name_number(citation, view, names, parsed)
    registry = view.registry_of(parsed.prefix)
    if registry is None:
        declared = ", ".join(sorted(registry.prefix for registry in state.registries.values()))
        return _refusal("E-CITE-UNKNOWN", citation, view, f"{citation.scope} declares no prefix {parsed.prefix}",
                        f"an address of a prefix {citation.scope} declares ({declared})", citation.written,
                        _newer(citation, view, fetched, f"correct it to a prefix {citation.scope} declares"))
    judgement = view.judgement(registry)
    entry = judgement.entries.get(parsed.number)
    head = judgement.head
    if entry is None:
        counter = head.counter if head is not None else registry.counter_start - 1
        return _refusal("E-CITE-UNKNOWN", citation, view,
                        f"{parsed.entry_id} was never allocated in {citation.scope}'s registry {registry.key}"
                        + (SKIPPED if skipped(registry, counter, parsed.number) else ""),
                        unknown_expected(registry, counter, parsed.number), citation.written,
                        _newer(citation, view, fetched, f"correct it to an address {citation.scope} allocated"))
    moved = section_move(citation, view, parsed, registry, entry, fetched)
    if moved is not None:
        return moved
    if entry.state in (RELEASED, REMOVED):
        code = "E-CITE-RELEASED" if entry.state == RELEASED else "E-CITE-REMOVED"
        return _refusal(code, citation, view, f"{parsed.entry_id} is {entry.state} in {citation.scope}",
                        "an active or retired Entry", f"{entry.state} {parsed.entry_id}",
                        f"rewrite it to the address {citation.scope} now gives what it cited, or remove it")
    if entry.state in (PENDING, SHALLOW, UNBOUND) or entry.path is None and entry.state != RETIRED:
        return _refusal("E-CITE-PENDING", citation, view,
                        f"{parsed.entry_id} is allocated, and {citation.scope}'s tip holds no document of it",
                        f"{parsed.entry_id}'s document at {citation.scope}'s tip", "no document",
                        _newer(citation, view, fetched, f"cite it once its document has landed in {citation.scope}"))
    if not parsed.segments:
        return None
    if entry.state == RETIRED and entry.path is None:
        successor = head.successor(parsed.number) if head is not None else None
        return _refusal("E-CITE-SECTION", citation, view,
                        f"{parsed.entry_id} is retired and {citation.scope}'s tip holds no document of it",
                        f"a section of a document {citation.scope} holds", citation.written,
                        f"cite {citation.scope}::{successor}, its successor, at the section you mean" if successor
                        else "write the words you mean, or cite the Entry alone")
    nodes = view.nodes(registry, parsed.entry_id, entry.path, entry.key)
    if nodes is not None and str(parsed) in nodes:
        return None
    held = (f"{len(nodes)} addressable nodes in {entry.path}" if nodes is not None
            else f"a document of {entry.path} with no form error")
    if unlanded(view, registry, parsed, entry.path, entry.key):
        return _refusal("E-CITE-SECTION", citation, view, f"{parsed.entry_id} resolves, its section does not",
                        f"an address of {parsed.entry_id} ({held})",
                        f"{parsed} is in {view.clone}'s working tree, not at the fetched tip",
                        f"land it in {citation.scope}, then fetch it: {FETCH_NEXT}")
    return _refusal("E-CITE-SECTION", citation, view, f"{parsed.entry_id} resolves, its section does not",
                    f"an address of {parsed.entry_id} ({held})", citation.written,
                    _newer(citation, view, fetched, f"correct the address, reading the entry first: tessr brief "
                           f"{citation.scope}::{parsed.entry_id}"))


def padded(citation: ForeignCitation, view: Foreign, key: str) -> Diagnostic:
    """`E-CITE-PADDED` of a foreign token written with leading zeros where the scope's Registry `key` reads its prefix
    under the cite policy `strict` (ADR-7.2): it cites nothing; its rewrite, the number without them."""
    unpadded = f"{citation.scope}::{citation.address}"
    return _refusal("E-CITE-PADDED", citation, view, f"it reads as {unpadded} but for the zeros of its number, and "
                    f"registry {key} of {citation.scope} reads its prefix under the strict cite policy, so it cites "
                    "nothing", "an address without leading zeros", citation.written, "tessr fix",
                    rewrites=(Rewrite(citation.path, citation.line, citation.start, citation.end, citation.written,
                                      unpadded),))


def unlanded(view: Foreign, registry: Registry, parsed: grammar.Address, path: str, key: str | None) -> bool:
    """Whether the local clone the git setting names holds `parsed` in its working tree's file of the Entry
    (ADR-33.2.5): read only to say so in a refusal's `found`, never to verify a Citation."""
    if view.clone is None:
        return False
    try:
        data = clonefiles.content_in(view.clone, path)
    except (OSError, Misplaced):
        return False
    table = view.index.entry_addresses(registry, data, parsed.entry_id, key)
    return str(parsed) in {node[0] for node in table["nodes"]}


@dataclass(frozen=True)
class Card:
    """A foreign node's hover card as its store gives it (ADR-33.2.5), and what its definition needs beside the local
    clone's file: the clone the setting names, the node's path and first line at the tip, and the tip's text of that
    line, None where it holds none."""

    card: dict[str, Any]
    clone: Path | None
    path: str
    line: int
    heading: str | None


def card_of(view: Foreign, found: dict[str, Any], card: dict[str, Any]) -> Card:
    """`card` of the node `found` resolves to in `view`, with the tip's line its definition looks for (`definition`),
    read only where the setting names a clone."""
    line = found["lines"][0]
    heading = None
    if view.clone is not None:
        tip = (view.tree.read(found["path"]) or b"").decode("utf-8", "surrogateescape").splitlines()
        heading = tip[line - 1] if 0 < line <= len(tip) else None
    return Card(card, view.clone, found["path"], line, heading)


def definition(found: Card) -> dict[str, Any] | None:
    """Where the language server opens a foreign node (ADR-33.2.5): the local clone's file at the path the fetched tip
    gives, at the node's line, found again in the clone's file by its heading's text when the two differ; None without
    the setting, or when the clone holds no such file."""
    if found.clone is None:
        return None
    target = found.clone / found.path
    try:
        held = clonefiles.content_in(found.clone, found.path).decode("utf-8", "surrogateescape").splitlines()
    except (OSError, Misplaced):
        return None
    line, heading = found.line, found.heading
    if heading is not None and not (0 < line <= len(held) and held[line - 1] == heading) and heading in held:
        line = held.index(heading) + 1
    return {"path": str(target), "line": line, "character": 0}


def names_former(names: NamesJudgement) -> tuple[str, ...]:
    """The former prefixes of a foreign Global registry, from its Ledger's `prefixes` record (ADR-1.2)."""
    head = names.head
    if head is None:
        return ()
    return ledger.former_of(names.registry.prefix, head.prefixes)


def section_move(citation: ForeignCitation, view: Foreign, parsed: grammar.Address, registry: Registry,
                 entry: EntryState, fetched: bool) -> Diagnostic | None:
    """The finding of a section the scope's moves file records as moved (ADR-33.2.6): `E-CITE-STALE` with its rewrite,
    the scope written, which `tessr fix` writes in this repository's text alone, where every line that can speak of it
    leads to one Address that is verified; else `E-CITE-SECTION`, with where the lines are lost and no rewrite. None
    for a section that stands at the tip (ADR-33.2.4), but for the one of a retired Entry given to another (AC-431);
    where the tip's document holds a form error, so that no section of it can be told gone; and where no line speaks
    of the Address, or each says it was dropped."""
    if not parsed.segments:
        return None
    address = str(parsed)
    standing = None
    if entry.path is not None:
        titles = view.nodes(registry, parsed.entry_id, entry.path, entry.key)
        if titles is None:
            return None
        standing = titles.get(address)
    trail = view.trail()
    ends = trail.ends(address, standing)
    reached = {end.address for end in ends}
    target = next(iter(reached)) if len(reached) == 1 else None
    if target is not None and trail.rests(target):
        new = f"{citation.scope}::{target}"
        return _refusal("E-CITE-STALE", citation, view, f"{address} moved to {target}, as {citation.scope}'s "
                        f"{moving.MOVES_FILE} records", new, citation.written, f"rewrite it to {new}: tessr fix",
                        rewrites=(Rewrite(citation.path, citation.line, citation.start, citation.end,
                                          citation.written, new),))
    if standing is not None or not ends or trail.dropped(address):
        return None
    return _refusal("E-CITE-SECTION", citation, view, f"{citation.scope}'s {moving.MOVES_FILE} does not prove where "
                    f"{address} went ({'; '.join(sorted(end.why for end in ends))})",
                    f"an address of {citation.scope} that holds what you cited", citation.written,
                    _newer(citation, view, fetched, f"write the address you mean, reading the entry first: tessr brief "
                           f"{citation.scope}::{parsed.entry_id}"))


def name_number(citation: ForeignCitation, view: Foreign, names: NamesJudgement,
                parsed: grammar.Address) -> Diagnostic:
    """`E-CITE-NAME-NUMBER` (ADR-33.2.11, RUL-172): a number of the scope's Global registry, its `next:` the name with
    its scope, or the successor's address with it, by ADR-23.2.10's cases, at the whole token; no
    rewrite, since a name in place of a number is a sentence's change."""
    name, address = foreign_named_by_number(names, view.state, parsed.number)
    written = f"{citation.scope}::{name or address}" if name is not None or address is not None else None
    return Diagnostic("E-CITE-NAME-NUMBER", citation.location,
                      f"{citation.written} is a number of {citation.scope}'s Global registry {names.registry.key}; a "
                      "name is cited by writing it, never by its number", written or "the words you mean",
                      citation.written, f"write the name {in_next(written, 'above')} in its place" if name is not None
                      else f"cite {written}" if written is not None
                      else "write the words you mean: a name is never cited by a number", path=citation.path)


def foreign_named_by_number(names: NamesJudgement, state: DesiredState, number: int) -> tuple[str | None, str | None]:
    """What a number of a foreign Global registry stands for (ADR-23.2.10), as `(name, address)`: an active Entry's
    primary name; a retired one's successor's, or its address where another Registry holds it; neither otherwise."""
    status = names.entries.get(number)
    if status == RETIRED:
        successor = ledger.successors(names.head, state.as_declared).get(number)
        parsed = grammar.parse(successor) if successor is not None else None
        if parsed is not None and parsed.prefix not in names.registry.prefixes:
            return None, successor
        number = parsed.number if parsed is not None else None
        status = names.entries.get(number) if number is not None else None
    row = names.row_of(number) if status == BOUND else None
    return (row.names[0].name if row is not None else None), None


@dataclass
class Judged:
    """Every foreign Citation of one judgement, judged (ADR-33.2.4): the findings, each Citation's verdict by scope, the
    coordinate of each scope cited (`Foreign`, None for one never fetched or never fetched at a readable tip), each
    scope's problem when its configuration cannot be read, each scope whose last fetch failed with its record, each
    scope with a tip this build does not read (`last_unread`), and the scopes whose record of one this build has
    outlived (`outlived`)."""

    findings: list[Diagnostic] = field(default_factory=list)
    verdicts: dict[str, list[Verdict]] = field(default_factory=dict)
    views: dict[str, Foreign | None] = field(default_factory=dict)
    failures: dict[str, Failure] = field(default_factory=dict)
    unread: dict[str, Unread] = field(default_factory=dict)
    outlived: frozenset[str] = frozenset()

    @property
    def unverified(self) -> list[Verdict]:
        return [item for scope in sorted(self.verdicts) for item in self.verdicts[scope] if item.verdict == UNVERIFIED]

    @property
    def wants_fetch(self) -> bool:
        """Whether a lazy fetch may change a verdict (ADR-33.2.3): a scope cited and never fetched, or whose record of a
        tip kept out names a schema this build reads (`outlived`), or a foreign Citation refused at a fetched
        coordinate, whose Address may be newer than the fetch. A scope fetched only at tips of a schema this build does
        not read is as fetched: a fetch brings it nothing until its tip moves."""
        return (any(view is None and scope not in self.unread for scope, view in self.views.items())
                or bool(self.findings) or bool(self.outlived))

    def recorded(self, git: Git) -> Judged:
        """These verdicts with each scope's records read (`last_failure`, `last_unread`, `outlived`), which `check`'s
        notice and its lazy fetch alone read: `check` reads them after its verdicts, and again after a lazy fetch that
        moved no coordinate, where the verdicts stand and only what the fetch recorded is new (ADR-33.2.3)."""
        failures = {scope: found for scope in self.views if (found := last_failure(git, scope)) is not None}
        unread = {scope: found for scope in self.views if (found := last_unread(git, scope)) is not None}
        return replace(self, failures=failures, unread=unread,
                       outlived=frozenset(scope for scope in self.views if outlived(git, scope)))

    def coordinates(self) -> dict[str, str | None]:
        """Each scope cited, by its coordinate (`coordinate`), which a lazy fetch compares."""
        return {scope: None if view is None else f"{view.tip} {view.digest}" for scope, view in self.views.items()}

    def scopes_json(self) -> dict[str, Any]:
        """`check --json`'s `scopes` (ADR-33.4): per scope cited, its tip and Ledger digest, or both None when it was
        never fetched; git's first line of the last failure of its fetch, and while that failure is younger than
        `RETRY_SECONDS`, `retry`, when the lazy fetch tries it again; the tip this build does not read, its schema and
        what brings a verdict, `unread`; and each of its Citations with its verdict."""
        out = {}
        now = time.time()
        for scope in sorted(self.views):
            view = self.views[scope]
            failure, unread = self.failures.get(scope), self.unread.get(scope)
            out[scope] = {**(view.to_json() if view is not None else {"tip": None, "ledgers": None}),
                          "failed": failure.error if failure is not None else None,
                          "retry": failure.retry_text() if failure is not None and now < failure.retry else None,
                          "unread": unread.to_json(scope) if unread is not None else None,
                          "problem": view.problem if view is not None else None,
                          "citations": [item.to_json() for item in self.verdicts.get(scope, [])]}
        return out


def judged(git: Git, index: DerivedIndex, state: DesiredState, citations: list[ForeignCitation], fetched: bool,
           dependent: Callable[[Callable[[bool], Diagnostic], bool], Diagnostic],
           names: list[ForeignName] = ()) -> Judged:
    """The verdict of every Citation of a scope `state` declares among `citations` and `names` (ADR-33.2.4,
    ADR-33.2.11): unverified where its scope was never fetched or its configuration cannot be read at the tip, else as
    `verdict` or `name_verdict` gives it. `fetched`: this run fetched the scopes just before; `dependent`,
    `check.fetch_dependent`, carries a refusal's text after a fetch that moves nothing (ADR-26.2.8). A Citation of a
    scope `state` does not declare is `E-CITE-SCOPE`'s, judged apart; a head after one is no token. A function of each
    store at its coordinate: no record beside a store is read (`Judged.recorded` adds them), so the language server's
    tokens, which read these verdicts (ADR-25.2.6.1), read only what the warm graph's key holds."""
    out = Judged()
    statuses: dict[str, dict[str, NameStatus]] = {}
    for citation in sorted([*citations, *names], key=lambda item: (item.path.encode("utf-8", "surrogateescape"),
                                                                    item.line, item.start)):
        if citation.scope not in state.scopes:
            continue
        if citation.scope not in out.views:
            out.views[citation.scope] = opened(git, index, citation.scope)
        view = out.views[citation.scope]
        if view is None or view.state is None:
            out.verdicts.setdefault(citation.scope, []).append(Verdict(citation, UNVERIFIED))
            continue
        if isinstance(citation, ForeignName):
            if citation.scope not in statuses:
                statuses[citation.scope] = name_statuses(view)
            finding = name_verdict(citation, view, statuses[citation.scope])
        else:
            finding = verdict(citation, view, fetched)
            if finding is not None:
                finding = dependent(lambda after, citation=citation, view=view: verdict(citation, view, after),
                                    fetched)
        out.verdicts.setdefault(citation.scope, []).append(Verdict(citation, VERIFIED if finding is None else REFUSED,
                                                                   finding))
        if finding is not None:
            out.findings.append(finding)
    return out


UNFETCHED_NEXT = "tessr system fetch"
"""What a read of a scope never fetched names (ADR-33.2.9): the fetch, `FETCH_NEXT`, which the lazy fetch answers."""


def foreign_argument(argument: str, state: DesiredState) -> tuple[str, str] | None:
    """A read's argument split into its scope and what follows `::` (ADR-33.2.9, ADR-33.2.11), the whole argument read
    as one token; None for an argument of no scope, or of this repository's own, which is read as a local one."""
    found = ARGUMENT.fullmatch(argument)
    if found is None or found.group(1) == state.scope:
        return None
    return found.group(1), found.group(2)


ARGUMENT = re.compile(rf"({SCOPE})::(\S.*)", re.DOTALL)


def own_argument(argument: str, state: DesiredState) -> str:
    """A read's argument as this repository reads it (ADR-30.2.6, ADR-33.2.2): written after its own scope, what
    follows `::`, its own Address or name written bare; any other argument as written."""
    found = ARGUMENT.fullmatch(argument)
    return found.group(2) if found is not None and state.scope is not None and found.group(1) == state.scope \
        else argument


def read_view(git: Git, index: DerivedIndex, state: DesiredState, scope: str) -> Foreign:
    """The scope a read names, read from its store (ADR-33.2.9): refused `E-CITE-SCOPE` for a scope `state` declares no
    table for, and `E-SCOPE-UNFETCHED` for one never fetched, its `next:` the fetch, or with no tip this build reads,
    its `next:` what brings one (`Unread.next`)."""
    if scope not in state.scopes:
        raise fail("E-CITE-SCOPE", f"{scope}::", f"scope {scope} is one the configuration declares no table for",
                   f"a scope a [scopes] table declares ({', '.join(sorted(state.scopes)) or 'none'})", scope,
                   f"to read {scope}, declare [scopes.{scope}] with its url in {REGISTRIES_FILE} on the default "
                   f"branch, then fetch it: {UNFETCHED_NEXT}")
    view = opened(git, index, scope)
    unread = last_unread(git, scope) if view is None else None
    if unread is not None:
        raise fail("E-SCOPE-UNFETCHED", f"{scope}::", f"{scope}'s configuration at {unread.tip[:TIP_HEX]} is schema "
                   f"{unread.schema}, which this build does not read, and no readable tip was fetched before it",
                   f"{scope}'s configuration at schema {SCHEMA_VERSION}", f"schema {unread.schema}", unread.next(scope))
    if view is None:
        raise fail("E-SCOPE-UNFETCHED", f"{scope}::", f"scope {scope} was never fetched, so its store holds nothing to "
                   "read", f"{scope}'s store, fetched", "no store", UNFETCHED_NEXT)
    if view.state is None:
        raise fail("E-SCOPE-UNFETCHED", f"{scope}::", view.problem, f"{scope}'s configuration, read at its tip",
                   view.problem, UNFETCHED_NEXT)
    return view


def read_notice(git: Git, view: Foreign) -> dict[str, Any]:
    """What a read of `view`'s scope says of its last fetch beside its answer (ADR-33.2.3), as `check` says it:
    `{"scopes": {<scope>: …}}` in `check --json`'s form (`Judged.scopes_json`), no Citation listed; nothing when that
    fetch left the scope at its tip."""
    found = Judged(views={view.scope: view}).recorded(git)
    return {"scopes": found.scopes_json()} if found.failures or found.unread else {}


def foreign_name(view: Foreign, written: str) -> str | None:
    """The name of the scope a read's argument writes (ADR-33.2.11): the whole argument, its runs of blanks read as one
    space, equal to a name or alias of the scope after case folding, an exact match winning; None when none is."""
    words = " ".join(written.split())
    statuses = name_statuses(view)
    if words in statuses:
        return words
    folded = [name for name in statuses if casefold(name) == casefold(words)]
    return folded[0] if len(folded) == 1 else None


def _scoped(scope: str, view: Foreign, refusal: TesseraError) -> TesseraError:
    """A read's refusal in the scope it read (ADR-33.2.9): each finding located and worded with the scope."""
    return TesseraError([replace(item, location=f"{scope}::{item.location}",
                                 message=f"{item.message}, in scope {scope} at {view.tip[:TIP_HEX]}")
                         for item in refusal.diagnostics] if refusal.is_list else
                        replace(refusal.diagnostics[0], location=f"{scope}::{refusal.diagnostics[0].location}",
                                message=f"{refusal.diagnostics[0].message}, in scope {scope} at "
                                        f"{view.tip[:TIP_HEX]}"))


def addressed(view: Foreign, written: str) -> str:
    """The Address a read of the scope asks for: `written` itself when it parses as an Address, else the Address of the
    global Entry its name is bound to; refused `E-RESOLVE-UNKNOWN` naming the scope when it is neither."""
    if grammar.parse(written) is not None:
        return written
    name = foreign_name(view, written)
    names = view.names()
    bound = names.bindings().get(name) if name is not None and names is not None else None
    if bound is None:
        raise fail("E-RESOLVE-UNKNOWN", f"{view.scope}::{written}", f'no name of scope {view.scope} is {literal(written)}, at '
                   f"{view.tip[:TIP_HEX]}", f"a name or an address of {view.scope}", literal(written),
                   f'if {name_in_next(written)} was declared in {view.scope} after this clone\'s fetch at {view.tip[:TIP_HEX]}: '
                   f"{UNFETCHED_NEXT}; if it was not: ask for a name or an address of {view.scope}")
    return names.registry.entry_id(bound.number)


def resolved(view: Foreign, written: str, fetched: bool) -> dict[str, Any]:
    """`resolve` of an Address or a name of the scope, at its fetched tip, with the scope's own configuration and
    Ledgers, as a local Address is resolved (ADR-33.2.9): the answer with `scope` and the stamp's line for it
    (`scope_stamp`); a refusal worded with the scope. An Address written with leading zeros reads under the scope's
    own cite policy (`relaxed_reading`, ADR-7.2)."""
    from .resolution import relaxed_reading, resolve as resolve_address

    state = view.state
    try:
        address = addressed(view, relaxed_reading(state, written) or written)
        found = resolve_address(
            state, view.tree, address, view.index, judge=view.judgement,
            reasons=lambda registry: ledger.reasons_of(view.git, head)
            if (head := view.head(registry.key)) is not None else {},
            releases=lambda registry: ledger.release_epochs(view.git, head.commit)
            if (head := view.head(registry.key)) is not None else {},
            removal=lambda registry, entry: None,
            successors=lambda registry: ledger.successors(view.head(registry.key), state.as_declared),
            named=view.names, fetched=fetched)
    except TesseraError as refusal:
        raise _scoped(view.scope, view, refusal) from None
    return {**found, "scope": view.scope, "scope_stamp": view.line}


def scoped(scope: str, item: dict[str, Any]) -> dict[str, Any]:
    """A listed item of the scope (ADR-33.2.10: no answer presents a foreign Citation as a local one): its Address, its
    Entry's and its Registry's key written with the scope, `<scope>::ADR-3`, `<scope>::ADR-3` and `<scope>::adr`, and
    `scope`."""
    registry, entry = item.get("registry"), item.get("entry")
    return {**item, "address": f"{scope}::{item['address']}", "entry": f"{scope}::{entry}" if entry else None,
            "registry": f"{scope}::{registry}" if registry is not None else None, "scope": scope}


def cited(local: Any, citations: list[ForeignCitation | ForeignName], verdicts: dict[Any, str | None],
          ranged: bool = False) -> list[tuple[int, int, dict[str, Any]]]:
    """Each foreign Citation of `citations`, which a node of `local` (a `brief.Graph`) holds, as its cites list it
    (ADR-33.2.9): its line, its column and its item, the node it cites described as the scope resolves it at its
    fetched tip, written with the scope (`scoped`), with its range there under `ranged` (`brief.describe`), and its
    `verdict`, the one `verdicts` gives it, as an import's item holds it (ADR-30.2.6). One that does not resolve there
    has the code `tessr resolve` refuses it with, its fields None: `E-CITE-SCOPE` for a scope `local` declares no table
    for, `E-SCOPE-UNFETCHED` for one never fetched at a readable tip, else the refusal of the scope's own
    resolution."""
    from .brief import describe

    views: dict[str, tuple[Foreign | None, Any]] = {}
    out = []
    for citation in citations:
        scope, verdict = citation.scope, verdicts[citation]
        written = citation.written.split("::", 1)[1] if isinstance(citation, ForeignName) else citation.address
        if scope not in local.state.scopes:
            out.append((citation.line, citation.start, _unresolved(scope, written, "E-CITE-SCOPE", verdict)))
            continue
        if scope not in views:
            view = opened(local.git, local.index, scope)
            views[scope] = (view, foreign_graph(view) if view is not None and view.state is not None else None)
        view, graph = views[scope]
        if graph is None:
            out.append((citation.line, citation.start, _unresolved(scope, written, "E-SCOPE-UNFETCHED", verdict)))
            continue
        try:
            address = citation.address if isinstance(citation, ForeignCitation) else addressed(view, written)
        except TesseraError as refusal:
            out.append((citation.line, citation.start,
                        _unresolved(scope, written, refusal.diagnostics[0].code, verdict)))
            continue
        out.append((citation.line, citation.start,
                    {**scoped(scope, describe(graph, address, None, ranged)), "verdict": verdict}))
    return out


def _unresolved(scope: str, written: str, code: str, verdict: str | None) -> dict[str, Any]:
    return {"address": f"{scope}::{written}", "entry": None, "code": code, "title": None, "registry": None,
            "path": None, "line": None, "state": None, "scope": scope, "verdict": verdict}


def local_citations(view: Foreign, local: Any, address: str) -> list[ForeignCitation | ForeignName]:
    """This repository's Citations of the scope's `address` (ADR-33.2.9): of it or an Address under it, and of a name
    bound to it, in `local`'s table (a `brief.Graph`), never the scope's own."""
    names = view.names()
    bound = ({item.name for item in names.bindings().values() if names.registry.entry_id(item.number) == address}
             if names is not None else set())
    return ([item for item in local.table.foreign if item.scope == view.scope
             and (item.address == address or item.address.startswith(address + "."))]
            + [item for item in local.table.foreign_names if item.scope == view.scope and item.name in bound])


def foreign_graph(view: Foreign, fetched: bool = False) -> Any:
    """The scope read at its fetched tip as a brief reads a tree (`brief.Graph`), with its own configuration and
    Ledgers."""
    from .brief import Graph

    return Graph(view.git, view.index, view.state, view.tree,
                 {key: view.head(key) for key in view.state.ledger_keys()}, fetched)


def briefed(view: Foreign, written: str, fetched: bool, short: bool, local: Any) -> dict[str, Any]:
    """`brief` of an Address or a name of the scope (ADR-33.2.9): its node's text and its cites as the scope resolves
    them at its fetched tip, each written with the scope (`scoped`); as its citers, this repository's Citations of it
    and of its sections (`local_citations`, `local` this repository's `brief.Graph`), never the scope's own; its
    `coverage.beyond.citers`, this repository's citations of the brief's neighbours outside the brief, never the
    scope's own; `scope` and the stamp's line for it."""
    from .brief import build, registry_of

    owner = registry_of(local.state)

    def holding(item: ForeignCitation | ForeignName, kind: str) -> dict[str, Any]:
        holder = local.citer(item)
        return {"path": item.path, "line": item.line, "address": holder.address if holder else None,
                "entry": grammar.entry_of(holder.address) if holder else None,
                "title": holder.title if holder else None, "registry": owner(holder.address) if holder else None,
                "kind": kind, "outside_policy": False, "history": False}

    def beyond(address: str, neighbours: list[Any]) -> int:
        shown = [(item, local.citer(item)) for item in local_citations(view, local, address)]
        held = {holder.address for _, holder in shown if holder is not None}
        plain = {(item.path, item.line) for item, holder in shown if holder is None}
        out: set[Any] = set()
        for neighbour in {span.address for span in neighbours}:
            for item in local_citations(view, local, neighbour):
                holder = local.citer(item)
                if holder is None and (item.path, item.line) not in plain:
                    out.add((item.path, item.line))
                elif holder is not None and holder.address not in held:
                    out.add(holder.address)
        return len(out)

    heads = {key: view.head(key) for key in view.state.ledger_keys()}
    name = foreign_name(view, written) if grammar.parse(written) is None else None
    try:
        payload = build(view.git, view.index, view.state, view.tree, heads, name or written, fetched, short,
                        beyond_citers=beyond)
    except TesseraError as refusal:
        raise _scoped(view.scope, view, refusal) from None
    address = payload["resolved"]["address"]
    groups: dict[str, list[dict[str, Any]]] = {}
    entries: dict[str, str] = {}
    for item in local_citations(view, local, address):
        if isinstance(item, ForeignName):
            groups.setdefault(item.written, []).append({**holding(item, "name"), "span": item.span})
            entries[item.written] = f"{view.scope}::{address}"
        else:
            groups.setdefault(item.written, []).append(holding(item, "address"))
            entries[item.written] = f"{view.scope}::{grammar.entry_of(item.address)}"
    cited_by = [{"address": key, "entry": entries[key],
                 "citers": sorted(groups[key], key=lambda item: (item["path"], item["line"]))}
                for key in sorted(groups, key=lambda key: (key != f"{view.scope}::{address}", key))]
    return {**payload, "cites": [scoped(view.scope, item) for item in payload["cites"] if "scope" not in item],
            "cited_by": cited_by,
            "scope": view.scope, "scope_stamp": view.line}


def cites_of(view: Foreign, written: str) -> dict[str, Any]:
    """`POST /v1/cites` of an Address or a name of the scope (ADR-33.2.9): what its node cites as the scope resolves
    them at its fetched tip, each written with the scope (`scoped`), as its brief lists them; `scope` and the stamp's
    line for it."""
    from .brief import node_cites

    try:
        found = node_cites(foreign_graph(view), addressed(view, written))
    except TesseraError as refusal:
        raise _scoped(view.scope, view, refusal) from None
    return {"address": f"{view.scope}::{found['address']}",
            "cites": [scoped(view.scope, item) for item in found["cites"] if "scope" not in item], "scope": view.scope,
            "scope_stamp": view.line}


def citers_of(view: Foreign, written: str, local: Any, units: str) -> dict[str, Any]:
    """`POST /v1/citers` of an Address or a name of the scope (ADR-33.2.9): this repository's Citations of it and of
    every Address under it (`local_citations`), never the scope's own, by path (UTF-8 bytes), line and column, each with
    its `kind`, the Address it cites written with the scope, `scope`, and a name's `span`, at its token's range as
    `/v1/citers` answers a local one; no `declaration`, which is the scope's; `scope` and the stamp's line for it."""
    from .navigation import Lines

    try:
        address = addressed(view, written)
    except TesseraError as refusal:
        raise _scoped(view.scope, view, refusal) from None
    names = view.names()
    lines = Lines(local.tree)
    out = []
    for item in sorted(local_citations(view, local, address),
                       key=lambda item: (item.path.encode("utf-8", "surrogateescape"), item.line, item.start)):
        if isinstance(item, ForeignName):
            token = NameCitation(item.path, item.line, item.start, "", item.span, False)
            cited = names.registry.entry_id(names.bindings()[item.name].number)
            out.append({"path": item.path, "address": f"{view.scope}::{cited}", "entry": f"{view.scope}::{cited}",
                        "kind": "name", "range": lines.token(token, units), "scope": view.scope, "span": item.span})
        else:
            out.append({"path": item.path, "address": item.written,
                        "entry": f"{view.scope}::{grammar.entry_of(item.address)}", "kind": "address",
                        "range": lines.token(item, units), "scope": view.scope})
    return {"address": f"{view.scope}::{address}", "declaration": None, "citers": out, "scope": view.scope,
            "scope_stamp": view.line}
