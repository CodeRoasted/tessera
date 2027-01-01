"""The allocation ledger: the commit chain behind `refs/tessera/alloc/<registry>`.

Tree of every ledger commit (UGD-17); every commit is self-contained, so the head alone
answers every question:
  registry  the registry key, LF-terminated
  counter   the highest number ever allocated, decimal, LF-terminated
  entries   one line per allocated number, sorted by number, UTF-8, LF:
            `<n>\\t<active|retired|released|removed>\\t<locator>\\t<blob>`; present once the registry holds a
            row; a released row keeps its last locator and blob as information (both empty for a number released
            under `--unknown released`), and no resolution reads them; so does a removed row, an
            entry of a temporary registry whose locator `sync` saw vanish from the default branch, or a
            number a directory registry's history stated and removed before its ledger existed, recorded by the
            initial commit (ADR-5.2): its last locator and its blob in the first parent of the removing commit
  epoch     the decimal epoch, LF-terminated; absent means 0, and every commit after a reset carries it
  prefixes  every prefix the registry was declared under, one per line, in the order first seen (UGD-17); written
            on the initial commit, carried by every later commit, and stamped on an existing head that lacks the
            declared prefix by a commit whose op is `prefix <P>`
  superseded one line per retired row that names its successor (UGD-17), sorted by number: `<n>\t<address>`;
            present once a row names one, carried by every later commit; a head without it names none
  map       the grants of drafts (RUL-153): one `draft\t<Provisional id>\t<final id>` line per draft a sync
            granted its number, sorted by UTF-8 bytes, present once a draft is synced and carried by every later
            commit; a section move is no grant, and lives in the tree's moves file
  names     the global registry's names record: one line per name ever bound, sorted by its UTF-8 bytes,
            `<name>\t<n>\t<active|retired|released>\t<successor>`, the successor empty when none is recorded, then
            `\t<retired|released>` on the line of an active name a restore returned while the default branch's tree
            did not declare it: the state it was restored from, which a tree that declares it no more, while the
            default branch's tree does not either, reads it in (ADR-34.2.3); present once a name is bound, carried by
            every later commit
  acts      the acts recorded on each Entry and each name, in the order recorded (ADR-34.2.9), one line each:
            `<kind>\t<key>\t<successor>`, `<kind>` `retire` or `restore` with `<key>` an Entry's number, or
            `retire-name`, `release-name` or `restore-name` with `<key>` a name, `<successor>` the successor the act
            recorded (an address, or a name), empty when none; derived from the commit's `op` (`recorded_acts`) and
            appended by every later commit, so the generation of an Entry or a name, the count of its lines, is a
            function of the head; absent while no act is recorded. A drafted act's line of the Moves file names the
            generation it was written against (`drafted.py`)
  op        what this commit did: `mint <n> <title>` (one line per number a group commit grants),
            `adopt <n>…`, `relink <n>`, `retire <n>[ <reason>]`, `supersede <n> <address>`, `record-move <n>…`,
            `remove <n>…`, `remove <n> <commit>` (one line per number an initial commit records removed by the
            history it reads, ascending, after its `adopt` line: the commit that removed it, ADR-5.2),
            `bind <n> <name>` (one line per name a declaration binds, after its `mint <n> <name>` when
            it grants the number), `retire-name <n> <name>` (one line per name a retirement retires, after the
            `retire <n>` of a global entry's retirement, before the `bind` of a successor it binds),
            `release-name <n> <name>` (the release of a retired name, after the lines of the retirement that
            retires it in the same act), `restore <n>` (an ended entry returned to active, ADR-34.2.3), and
            `restore-name <n> <name>` (one line per name a restore returns, after the `restore <n>` of the entry
            it returns with it),
            `confirm <address>`, `prefix <P>`,
            `reset <k>` then one `release <n>` line per number the reset released, ascending, then, for the Global
            registry, one `unbind-name <n> <name>` line per binding of a name two histories bound twice it voids
            (ADR-34.2.4); absent on an
            initial commit that adopted and removed nothing
  minter    `<clone-id> <nonce>`; absent on the initial commit
  granted   one line per row, sorted by number: `<n>\t<YYYY-MM-DD>`, the UTC calendar day the row was granted
            (UGD-17): a mint's and an `adopt`'s from the writing clone's clock, the rows a ledger's creation adopts
            from the committer day of the default-branch commit it reads; carried by every other write; empty while
            the registry holds no row. A head with rows and no `granted` file is no ledger head (ADR-1.2)

A locator is relative to the registry's storage path. Bound, pending, unbound and unregistered are
never stored: they are derived per judged tree (`entries.py`).

Tree of every floor commit, behind `refs/tessera/floor/<PREFIX>`, which a purge leaves:
  prefix    the prefix, LF-terminated
  counter   the highest number ever granted under it, decimal, LF-terminated
  purged    one line per purge of a ledger that recorded the prefix, in the order made, carried by every later
            floor commit: `<registry>\t<deleted head>\t<counter>`
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from collections.abc import Callable, Collection, Iterable
from functools import wraps
from typing import TYPE_CHECKING, ParamSpec, TypeVar

from ..config.declare import PREFIX as _PREFIX
from ..documents.address import parse as parse_address
from ..foundation import deal
from ..foundation.errors import TesseraError, fail, literal, operand, plain
from ..foundation.gitio import END_OF_OPTIONS, Git, failed, kept_property, named_lines, recorded_parents, remembered
from ..foundation.numbers import number_of
from ..foundation.wire import (FETCHED_CLEARED_PREFIX, FETCHED_FLOOR_PREFIX, FETCHED_IDENTITY_PREFIX, FETCHED_PREFIX,
                               FETCHED_RESET_PREFIX, LEDGER_PREFIX)
from .deciding import Grant
from .states import shallow_error

if TYPE_CHECKING:
    from ..config.config import DesiredState

T = TypeVar("T")
P = ParamSpec("P")
REF_PREFIX = LEDGER_PREFIX
RESET_PREFIX = "refs/tessera/reset/"
FLOOR_PREFIX = "refs/tessera/floor/"
CLEARED_REF = "refs/tessera/cleared"
"""The witness `tessr setup clear` leaves (ADR-13): the refs it deleted, and the horizon in force when it ran."""
IDENTITY_REF = "refs/tessera/identity"
"""The repository's fingerprint (ADR-30.2.1): a commit with no parent whose tree holds one file of random bytes, made
once by `tessr system identity`; the commit's id is the fingerprint. No other command writes, moves or deletes it."""
IDENTITY_FILE = "identity"
"""The one file of the fingerprint commit's tree: 32 random bytes written as 64 hexadecimal digits, then a newline."""
IDENTITY_MESSAGE = "Tessera identity\n"
IDENTITY = b"Tessera <tessera@invalid> 0 +0000"
_EPOCH = re.compile(r"[1-9][0-9]*")
_GENERATION = re.compile(r"0|[1-9][0-9]*")
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_IDENTITY_TOKEN = re.compile(rb"[0-9a-f]{64}\n")
ACTIVE = "active"
RETIRED = "retired"
RELEASED = "released"
REMOVED = "removed"
VACATED = (RELEASED, REMOVED)
_GRANTED_LINE = re.compile(r"[1-9][0-9]*\t[0-9]{4}-[0-9]{2}-[0-9]{2}")
_SUPERSEDED_LINE = re.compile(r"[1-9][0-9]*\t[^\t\n ]+")
_NAME_STATES = (ACTIVE, RETIRED, RELEASED)
_ENDED_NAME_STATES = (RETIRED, RELEASED)


def _or_none(read: Callable[P, T | None]) -> Callable[P, T | None]:
    """`read`, None where it meets bytes that are no UTF-8, or a number of more digits than Python reads: whoever may push
    chooses each byte of a file."""
    @wraps(read)
    def reading(*args: P.args, **kwargs: P.kwargs) -> T | None:
        try:
            return read(*args, **kwargs)
        except ValueError:
            return None
    return reading


def counted(data: bytes | None) -> int | None:
    """The number that a file states, None for none (`number_of`)."""
    return number_of(data.strip()) if data is not None else None


def ledger_ref(registry: str) -> str:
    return f"{REF_PREFIX}{registry}"


def ref_epoch(prefix: str, name: str) -> int | None:
    """The epoch a reset ref under `prefix` names, or None when the name is not `<prefix><k>`, k >= 1."""
    tail = name[len(prefix):] if name.startswith(prefix) else ""
    return number_of(tail) if _EPOCH.fullmatch(tail) else None


def in_ref_order(prefix: str, names: Iterable[str]) -> list[str]:
    """The reset refs `names` under `prefix` in ref order (UGD-18, *Ref order*): by epoch, ascending as a number, so
    `/2` before `/10`; a name whose tail is no epoch after every epoch, in byte order."""
    def key(name: str) -> tuple[bool, int, bytes]:
        epoch = ref_epoch(prefix, name)
        return epoch is None, epoch or 0, name.encode("utf-8", "surrogateescape")
    return sorted(names, key=key)


def fetch_refspecs(remote: str) -> tuple[str, str, str, str]:
    """The refspecs of the one fetch of the ledgers from `remote`: every ledger, every reset ref, every
    floor and the clear's witness (ADR-13), each into this clone's view of that remote. The witness's
    refspec is a pattern whose `*` matches the empty tail, so a remote that holds no witness fails no fetch and a
    pruning fetch drops the view of one deleted. `Allocator.fetch` runs them, and `tessr system fetch` runs them with
    the default branch (`fetch_argv`)."""
    return (f"+{REF_PREFIX}*:{FETCHED_PREFIX}{remote}/*", f"+{RESET_PREFIX}*:{FETCHED_RESET_PREFIX}{remote}/*",
            f"+{FLOOR_PREFIX}*:{FETCHED_FLOOR_PREFIX}{remote}/*", f"+{CLEARED_REF}*:{cleared_ref(remote)}*")


def cleared_ref(remote: str) -> str:
    """Where this clone holds the clear's witness: its view of `remote`'s, or `refs/tessera/cleared` itself in Local
    mode (`remote` empty)."""
    return f"{FETCHED_CLEARED_PREFIX}{remote}" if remote else CLEARED_REF


def identity_ref(remote: str) -> str:
    """Where this clone holds the repository's fingerprint: its view of `remote`'s, or `refs/tessera/identity` itself
    in Local mode (`remote` empty)."""
    return f"{FETCHED_IDENTITY_PREFIX}{remote}" if remote else IDENTITY_REF


def identity_refspec(remote: str) -> str:
    """The refspec that brings `remote`'s fingerprint into this clone's view of it (ADR-30.2.1): a pattern whose `*`
    matches the empty tail, as the clear's witness's is (`fetch_refspecs`), so a remote that holds none fails no fetch
    and a pruning fetch drops the view of one the remote no longer holds, as after its URL is set to a copy that
    carries no ref of Tessera's."""
    return f"+{IDENTITY_REF}*:{identity_ref(remote)}*"


def branch_refspecs(remote: str, branch: str) -> tuple[str, ...]:
    """The refspec of the default branch `branch` of `remote` into its remote-tracking ref; none for an empty name."""
    return (f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}",) if branch else ()


def fetch_argv(remote: str, branch: str) -> tuple[str, ...]:
    """The arguments of `tessr system fetch`'s one `git fetch` (ADR-2.2): `--prune`, `--no-auto-maintenance`,
    `--no-write-fetch-head`, since git writes that file through a link, `remote`,
    the default branch `branch` into its remote-tracking ref, the refspecs `tessr mint` fetches (`fetch_refspecs`), then the
    fingerprint's (`identity_refspec`, ADR-30.2.1), in that order. `branch` empty, a clone that cannot locate the
    default branch (ADR-1.2, as amended on 2026-12-17): no branch is fetched, the ledgers are."""
    return ("fetch", "--prune", "--no-auto-maintenance", "--no-write-fetch-head", remote, *branch_refspecs(remote, branch), *fetch_refspecs(remote), identity_refspec(remote))


def build_identity(git: Git, random: bytes) -> BuiltCommit:
    """The fingerprint commit of `random`, 32 bytes of the system's randomness (ADR-30.2.1): no parent, a tree of the
    one file `IDENTITY_FILE` holding them in hexadecimal, the Ledger's own author line. Its id is a function of
    `random` alone, so no clock and no name of its maker enters it."""
    return _build(git, {IDENTITY_FILE: random.hex().encode("ascii") + b"\n"}, (), IDENTITY_MESSAGE)


def read_identity(git: Git, ref: str) -> str | None:
    """The fingerprint the ref `ref` names, the id of its commit; None when the clone holds no such ref, or the ref
    names no fingerprint commit: an object that is no commit, a commit with a parent, or a tree that is not the one
    file `IDENTITY_FILE` of 64 hexadecimal digits. A ref written by hand to a commit of the history names no
    repository, and is read as none."""
    commit = git.refs(ref).get(ref)
    if commit is None:
        return None
    held, tree, token = git.objects([commit, f"{commit}^{{tree}}", f"{commit}:{IDENTITY_FILE}"])
    if held is None or held[1] != "commit" or tree is None or token is None or token[1] != "blob":
        return None
    if any(line.startswith(b"parent ") for line in held[2].partition(b"\n\n")[0].split(b"\n")):
        return None
    if _IDENTITY_TOKEN.fullmatch(token[2]) is None or tree[2] != _tree_bytes({IDENTITY_FILE: token[0]}):
        return None
    return commit


def fetch_command(remote: str, branch: str) -> str:
    """`fetch_argv` as `tessr system fetch --plan` prints it (AC-216): `git fetch --prune --no-auto-maintenance
    --no-write-fetch-head`, `--end-of-options` as the run writes it before its repository operand (ADR-29.2.4), the remote as an operand, and each
    refspec between single quotes, a shell reading back every argument as written."""
    _, prune, unkept, unwritten, named, *specs = fetch_argv(remote, branch)
    return " ".join(["git fetch", prune, unkept, unwritten, END_OF_OPTIONS, operand(named),
                     *("'" + spec.replace("'", "'\"'\"'") + "'" if plain(spec) else operand(spec) for spec in specs)])


@dataclass(frozen=True)
class Row:
    number: int
    state: str
    locator: str
    blob: str
    removed_by: str | None = field(default=None, compare=False)
    """For a row a commit records removed (ADR-5.2, ADR-2.2), the commit that removed it, which that commit's `op` line `remove <n> <commit>` records (`recorded_removals`); no column of `entries`. None for any
    other row, and for a removal the judged tree makes that no commit holds yet."""

    def line(self) -> str:
        return f"{self.number}\t{self.state}\t{self.locator}\t{self.blob}\n"


@dataclass(frozen=True)
class NameBinding:
    """One row of the names record: a name, the number it is bound to for ever, its state, the name that
    succeeds it, empty when none is recorded, and for an active name a restore returned while the default branch's
    tree did not declare it, the state it was restored from, `retired` or `released`, empty otherwise (ADR-34.2.3)."""

    name: str
    number: int
    state: str
    successor: str = ""
    restored_from: str = ""

    def line(self) -> str:
        restored = f"\t{self.restored_from}" if self.restored_from else ""
        return f"{self.name}\t{self.number}\t{self.state}\t{self.successor}{restored}\n"


RETIRE_ACT = "retire"
RESTORE_ACT = "restore"
RETIRE_NAME_ACT = "retire-name"
RELEASE_NAME_ACT = "release-name"
RESTORE_NAME_ACT = "restore-name"
JOIN_ACT = "join"
JOIN_NAME_ACT = "join-name"
ENTRY_ACTS = (RETIRE_ACT, RESTORE_ACT)
NAME_ACTS = (RETIRE_NAME_ACT, RELEASE_NAME_ACT, RESTORE_NAME_ACT)
ENTRY_KINDS = (*ENTRY_ACTS, JOIN_ACT)
NAME_KINDS = (*NAME_ACTS, JOIN_NAME_ACT)
Generation = frozenset[tuple[str, str]]
"""The acts recorded at one generation of an Entry or a name, each its kind and successor: one, or after a reset that
joined histories which differ on it, every act one of them recorded there, and none at the join's own generation
(ADR-34.2.4)."""


@dataclass(frozen=True)
class Recorded:
    """One line of the `acts` file (ADR-34.2.9): an act the Ledger recorded on an Entry (`key` its number, in decimal)
    or a name (`key` the name), and the successor it recorded, empty when none. Two acts are the same act when their
    kind and successor are: the reason of a retirement is no part of it. A line states the next generation of its
    Entry or name, or, with `generation`, the one it names, which a reset writes where the histories it joins differ:
    each act a history recorded at that generation, then the join itself, a `join` (an Entry's) or `join-name` (a
    name's) line, which states no act (ADR-34.2.4)."""

    kind: str
    key: str
    successor: str = ""
    generation: int | None = None

    def line(self) -> str:
        stated = "" if self.generation is None else f"\t{self.generation}"
        return f"{self.kind}\t{self.key}\t{self.successor}{stated}\n"

    @property
    def act(self) -> tuple[str, str]:
        return self.kind, self.successor

    @property
    def scope(self) -> str:
        return "entry" if self.kind in ENTRY_KINDS else "name"

    @property
    def joined(self) -> bool:
        return self.kind in (JOIN_ACT, JOIN_NAME_ACT)


def generations(acts: Iterable[Recorded], scope: str, key: str) -> list[Generation]:
    """The generations of the Entry numbered `key` (`scope` `entry`) or of the name `key` the acts `acts` record, in
    order: its generation is their count (ADR-34.2.9)."""
    out: list[set[tuple[str, str]]] = []
    for recorded in acts:
        if recorded.key != key or recorded.scope != scope:
            continue
        at = len(out) if recorded.generation is None else recorded.generation
        if at == len(out):
            out.append(set())
        if not recorded.joined:
            out[at].add(recorded.act)
    return [frozenset(acts) for acts in out]


DraftPair = tuple[str, str]
"""A `draft` line of the map: the Provisional id, then the final id a sync granted it."""
DRAFT = "draft"
Granted = tuple[tuple[int, str], ...]
Superseded = tuple[tuple[int, str], ...]


def utc_day(timestamp: int) -> str:
    """The UTC calendar day of a unix timestamp in whole seconds, `YYYY-MM-DD`."""
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).date().isoformat()


LAST_SECOND = 253_402_300_799
"""The last second of the calendar, at the end of the year 9999."""


def committed_at(stamp: str) -> int:
    """The unix timestamp of a commit's date as git prints it, 0 for one that is no day of the calendar, which a person can
    write by hand: git shows the first day too for a date it cannot hold."""
    seconds = number_of(stamp)
    return seconds if seconds is not None and seconds <= LAST_SECOND else 0


def today() -> str:
    """The clock's UTC calendar day: the one wall-clock read of a ledger write (ADR-2.2), a recorded fact."""
    return utc_day(int(time.time()))


@dataclass(frozen=True)
class DraftState:
    """A draft that a judged tree states under a Provisional id the `map` holds, `member` what its `draft` line names, None
    for one that writes its own id: `final`, the number given to it, None where each line of that id is another document's
    (`mapped.with_drafts`)."""

    draft: str
    member: str | None
    final: str | None
    taken: tuple[int, ...] = ()
    """The numbers that lines of that id gave this draft though a floor or the clear's witness held them."""
    lacking: tuple[str, ...] = ()
    """The deleted Ledger heads that this clone lacks and that alone tell whether `final` was given before the purge or the
    clear that recorded it: no act gives or releases a number for this draft until one is here."""


@dataclass(frozen=True)
class LedgerHead:
    commit: str
    counter: int
    registry: str
    rows: tuple[Row, ...]
    minter_clone: str | None
    epoch: int = 0
    prefixes: tuple[str, ...] = ()
    granted: Granted = ()
    superseded: Superseded = ()
    projected: bool = False
    decided: bool = False
    """A projection of a Registry the judged tree declares and the Desired state does not (ADR-8.2): no Ledger of its
    key can have granted a number since this clone's fetch, so a number it does not hold is a wrong id, never one a
    fetch could bring."""
    names: tuple[NameBinding, ...] = ()
    drafts: tuple[DraftPair, ...] = ()
    start: str | None = None
    """The horizon in force when the commit was written (ADR-6.2): its `start` file, None when it holds none."""
    acts: tuple[Recorded, ...] = ()
    """The acts recorded on each Entry and name, in order (the `acts` file, ADR-34.2.9)."""
    drafted_reasons: tuple[tuple[int, str], ...] = field(default=(), compare=False)
    """The reason of each retirement a tree's drafted acts made over this head, by number, in the order made, empty for
    one given none (`drafted.apply`): no file, since no commit records it yet (`reasons_of`)."""
    shielded: frozenset[int] = frozenset()
    """The numbers whose file or row a drafted grant of the judged tree holds in conflict (ADR-34.2.9,
    `check.shield_drafts`): each such Entry is pending in that tree, its recorded locator read as no file there."""
    stated: tuple[DraftState, ...] = ()
    """The drafts of the judged tree whose Provisional id a line of `drafts` holds (ADR-2.2)."""

    @kept_property
    def giving(self) -> tuple[DraftPair, ...]:
        """The lines of `drafts` that give a number: each but those whose number the Ledger released, which names no document
        (ADR-13.2), and those whose second field is no id, which a push can hold and `parse_map` lets pass."""
        without = {None, *(row.number for row in self.rows if row.state == RELEASED)}
        return tuple(pair for pair in self.drafts if number_given(pair[1]) not in without)

    @property
    def binds_names(self) -> bool:
        """Whether the head holds a names record, which only the global registry's ledger writes: every
        number it grants binds a name, so a global ledger that owns a number holds one."""
        return bool(self.names)

    @kept_property
    def _numbered(self) -> dict[int, Row]:
        return {row.number: row for row in reversed(self.rows)}

    def row(self, number: int | None) -> Row | None:
        return self._numbered.get(number)

    def by_number(self) -> dict[int, Row]:
        return {row.number: row for row in self.rows}

    def successor(self, number: int) -> str | None:
        return next((address for recorded, address in self.superseded if recorded == number), None)

    def binding(self, name: str) -> NameBinding | None:
        """The names record's row of `name`, None when no ledger act bound it."""
        return next((bound for bound in self.names if bound.name == name), None)

    def acts_of(self, scope: str, key: str) -> list[Generation]:
        """The generations of the Entry numbered `key` (`scope` `entry`) or of the name `key` (`scope` `name`), in
        order, each the acts recorded at it: its generation is their count (ADR-34.2.9, `generations`)."""
        return generations(self.acts, scope, key)


@dataclass(frozen=True)
class BuiltCommit:
    """A ledger commit whose objects are computed; `write` stores them in the object database."""

    commit: str
    objects: tuple[tuple[str, bytes], ...]

    def write(self, git: Git) -> None:
        for kind, data in self.objects:
            git.write_object(kind, data)


def _tree_bytes(files: dict[str, str]) -> bytes:
    return b"".join(
        b"100644 " + name.encode("utf-8") + b"\0" + bytes.fromhex(files[name]) for name in sorted(files)
    )


def _commit_bytes(tree: str, parents: tuple[str, ...], message: str, author: bytes = IDENTITY) -> bytes:
    lines = [f"tree {tree}".encode("ascii")]
    lines.extend(f"parent {parent}".encode("ascii") for parent in parents)
    lines.append(b"author " + author)
    lines.append(b"committer " + IDENTITY)
    return b"\n".join(lines) + b"\n\n" + message.encode("utf-8")


def _build(git: Git, files: dict[str, bytes], parents: tuple[str, ...], message: str,
           author: bytes = IDENTITY) -> BuiltCommit:
    objects: list[tuple[str, bytes]] = []
    oids = {}
    for name, data in files.items():
        oids[name] = git.object_oid("blob", data)
        objects.append(("blob", data))
    tree = _tree_bytes(oids)
    tree_oid = git.object_oid("tree", tree)
    objects.append(("tree", tree))
    commit = _commit_bytes(tree_oid, parents, message, author)
    objects.append(("commit", commit))
    return BuiltCommit(git.object_oid("commit", commit), tuple(objects))


@deal.ensure(lambda rows, result: parse_entries(result) == tuple(sorted(rows, key=lambda row: row.number)),
             message="the rows of a Ledger read back as they were written")
def entries_text(rows: list[Row] | tuple[Row, ...]) -> bytes:
    return "".join(row.line() for row in sorted(rows, key=lambda row: row.number)).encode("utf-8")


@deal.ensure(lambda drafts, result: (read := parse_map(result)) is not None and set(read) == set(drafts),
             message="the map of a Ledger reads back as it was written")
def map_text(drafts: tuple[DraftPair, ...]) -> bytes:
    """The `map` file: one `draft` line per grant, sorted by UTF-8 bytes, a grant recorded twice written once."""
    lines = {f"{DRAFT}\t{draft}\t{final}\n" for draft, final in drafts}
    return "".join(sorted(lines, key=lambda line: line.encode("utf-8"))).encode("utf-8")


def parse_map(data: bytes) -> tuple[DraftPair, ...] | None:
    """The grants of a `map` file, in the file's order, or None when a line is not `draft\t<id>\t<id>`, the second id
    ending in a number, or the file is not UTF-8."""
    try:
        lines = data.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return None
    if lines[-1] != "":
        return None
    drafts: list[DraftPair] = []
    for line in lines[:-1]:
        parts = line.split("\t")
        if parts[0] != DRAFT or len(parts) != 3 or not parts[1] or number_of(parts[2].rpartition("-")[2]) is None:
            return None
        drafts.append((parts[1], parts[2]))
    return tuple(drafts)


def number_given(final: str) -> int | None:
    """The number of the id `final`, a `map` line's second field; None where it is no id."""
    parsed = parse_address(final)
    return parsed.number if parsed is not None and not parsed.segments else None


def superseded_text(records: Superseded) -> bytes:
    return "".join(f"{number}\t{address}\n" for number, address in sorted(records)).encode("utf-8")


def parse_superseded(data: bytes) -> Superseded | None:
    """The successors of a `superseded` file, or None when a line is not `<n>\\t<address>` or a number repeats."""
    lines = data.decode("utf-8", "replace").split("\n")
    if lines[-1] != "" or not all(_SUPERSEDED_LINE.fullmatch(line) for line in lines[:-1]):
        return None
    records = tuple((number_of(number), address) for number, address in (line.split("\t") for line in lines[:-1]))
    numbers = {number for number, _ in records}
    return records if len(numbers) == len(records) and None not in numbers else None


def with_successor(records: Superseded, number: int, address: str) -> Superseded:
    """`records` with `address` the successor of `number`: a correction replaces its row's line, and the
    commits before it keep the earlier one."""
    return tuple(sorted((*(record for record in records if record[0] != number), (number, address))))


def supersede_op(number: int, address: str) -> str:
    return f"supersede {number} {address}\n"


@deal.ensure(lambda bindings, result: (read := parse_names(result)) is not None and set(read) == set(bindings),
             message="the names of a Ledger read back as they were written")
def names_text(bindings: tuple[NameBinding, ...] | list[NameBinding]) -> bytes:
    return "".join(bound.line() for bound in sorted(bindings, key=lambda bound: bound.name.encode("utf-8"))
                   ).encode("utf-8")


def parse_names(data: bytes) -> tuple[NameBinding, ...] | None:
    """The names record of a `names` file, or None when a line is not `<name>\\t<n>\\t<state>\\t<successor>` with a
    known state, then for an active name the state it was restored from, `retired` or `released`, or a name
    repeats."""
    try:
        lines = data.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return None
    if lines[-1] != "":
        return None
    out: list[NameBinding] = []
    for line in lines[:-1]:
        parts = line.split("\t")
        number = number_of(parts[1]) if len(parts) in (4, 5) else None
        if (number is None or not parts[0] or parts[1].startswith("0") or parts[2] not in _NAME_STATES
                or (len(parts) == 5 and (parts[2] != ACTIVE or parts[4] not in _ENDED_NAME_STATES))):
            return None
        out.append(NameBinding(parts[0], number, parts[2], parts[3], parts[4] if len(parts) == 5 else ""))
    return tuple(out) if len({bound.name for bound in out}) == len(out) else None


def with_names(bindings: tuple[NameBinding, ...], changed: list[NameBinding]) -> tuple[NameBinding, ...]:
    """The names record `bindings` with `changed` added, or replacing the row of the same name."""
    table = {bound.name: bound for bound in bindings}
    table.update((bound.name, bound) for bound in changed)
    return tuple(table[name] for name in sorted(table, key=lambda name: name.encode("utf-8")))


def bind_op(number: int, names: list[str]) -> str:
    return "".join(f"bind {number} {name}\n" for name in names)


def retire_name_op(number: int, names: list[str]) -> str:
    """One `retire-name <n> <name>` line per name a ledger act retires (ADR-23.2.4): the name runs to the end of the
    line, so no reader of `retire <n> <reason>` lines meets one."""
    return "".join(f"retire-name {number} {name}\n" for name in names)


def restore_op(number: int) -> str:
    """The `restore <n>` line of an ended entry returned to active (ADR-34.2.3)."""
    return f"restore {number}\n"


def restore_name_op(number: int, names: list[str]) -> str:
    """One `restore-name <n> <name>` line per name a restore returns (ADR-34.2.3): the name runs to the end of the
    line."""
    return "".join(f"restore-name {number} {name}\n" for name in names)


def without_successor(records: Superseded, number: int) -> Superseded:
    """`records` with no successor for `number`: a restored entry is active, and an active entry has none
    (ADR-34.2.3)."""
    return tuple(record for record in records if record[0] != number)


def release_name_op(number: int, name: str) -> str:
    """The `release-name <n> <name>` line of a release (ADR-23.2.4): the name runs to the end of the line."""
    return f"release-name {number} {name}\n"


@deal.ensure(lambda acts, result: parse_acts(result) == tuple(acts),
             message="the acts of a Ledger read back as they were written")
def acts_text(acts: tuple[Recorded, ...] | list[Recorded]) -> bytes:
    return "".join(recorded.line() for recorded in acts).encode("utf-8")


def parse_acts(data: bytes) -> tuple[Recorded, ...] | None:
    """The acts of an `acts` file, in its order, or None when a line is not `<kind>\t<key>\t<successor>`, then
    optionally `\t<generation>`, of a known kind, an Entry's key a number, a join's successor empty, and a generation
    one its Entry or name has reached or the next; or when the file is not UTF-8."""
    try:
        lines = data.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return None
    if lines[-1] != "":
        return None
    out: list[Recorded] = []
    reached: dict[tuple[str, str], int] = {}
    for line in lines[:-1]:
        parts = line.split("\t")
        if (len(parts) not in (3, 4) or parts[0] not in (*ENTRY_KINDS, *NAME_KINDS) or not parts[1]
                or (parts[0] in ENTRY_KINDS and (not _EPOCH.fullmatch(parts[1]) or number_of(parts[1]) is None))
                or (parts[0] in (JOIN_ACT, JOIN_NAME_ACT) and parts[2])):
            return None
        recorded = Recorded(*parts[:3])
        count = reached.get((recorded.scope, recorded.key), 0)
        if len(parts) == 4:
            stated = number_of(parts[3]) if _GENERATION.fullmatch(parts[3]) else None
            if stated is None or stated > count:
                return None
            recorded = replace(recorded, generation=stated)
        reached[(recorded.scope, recorded.key)] = max(count, 1 + (count if recorded.generation is None
                                                                  else recorded.generation))
        out.append(recorded)
    return tuple(out)


_OP_ENTRY = re.compile(r"(retire|restore|supersede) ([1-9][0-9]*)(?: (.*))?")
_OP_NAME = re.compile(r"(retire-name|release-name|restore-name) [1-9][0-9]* (.+)")


def recorded_acts(op: str, superseded: Superseded, names: tuple[NameBinding, ...]) -> list[Recorded]:
    """The acts a commit whose `op` is `op` records (ADR-34.2.9), in the order of its lines, read against the
    successors and the names record the commit holds: `retire <n>` an Entry's retirement, with the successor the
    commit records for it when the same `op` holds `supersede <n>`, and `supersede <n> <address>` alone the correction
    of a retired Entry's successor, each the act `retire`; `restore <n>`; and each `retire-name`, `release-name` and
    `restore-name` line, a name's retirement carrying the successor its row records. Every other line, a grant, a
    move, a reset's, records no act."""
    lines = op.splitlines()
    retiring = {found[2] for line in lines if (found := _OP_ENTRY.fullmatch(line)) and found[1] == RETIRE_ACT}
    successors = dict(superseded)
    rows = {bound.name: bound for bound in names}
    out: list[Recorded] = []
    for line in lines:
        if (found := _OP_NAME.fullmatch(line)) is not None:
            kind, name = found[1], found[2]
            bound = rows.get(name)
            out.append(Recorded(kind, name, bound.successor if kind == RETIRE_NAME_ACT and bound is not None else ""))
        elif (found := _OP_ENTRY.fullmatch(line)) is not None and (number := number_of(found[2])) is not None:
            kind = found[1]
            if kind == RETIRE_ACT:
                out.append(Recorded(RETIRE_ACT, str(number), successors.get(number, "")))
            elif kind == RESTORE_ACT:
                out.append(Recorded(RESTORE_ACT, str(number)))
            elif found[2] not in retiring:
                out.append(Recorded(RETIRE_ACT, str(number), found[3] or ""))
    return out


def granted_text(dates: dict[int, str]) -> bytes:
    return "".join(f"{number}\t{dates[number]}\n" for number in sorted(dates)).encode("ascii")


def parse_granted(data: bytes) -> Granted | None:
    """The grant days of a `granted` file, or None when a line is not `<n>\\t<YYYY-MM-DD>`."""
    lines = data.decode("ascii", "replace").split("\n")
    if lines[-1] != "" or not all(_GRANTED_LINE.fullmatch(line) for line in lines[:-1]):
        return None
    dates = tuple((number_of(number), day) for number, day in (line.split("\t") for line in lines[:-1]))
    return dates if all(number is not None for number, _ in dates) else None


def carried_dates(head: LedgerHead, rows: list[Row] | tuple[Row, ...], dates: dict[int, str]) -> dict[int, str]:
    """The grant days of a commit after `head` holding `rows`: `dates` (the rows this commit grants), each other row's
    day carried from `head`."""
    known = {**dict(head.granted), **dates}
    undated = [row.number for row in rows if row.number not in known]
    if undated:
        raise ValueError(f"the commit after {head.commit} of {head.registry} dates no grant of {undated}")
    return {row.number: known[row.number] for row in rows}


def prefixes_text(prefixes: tuple[str, ...]) -> bytes:
    return "".join(f"{prefix}\n" for prefix in prefixes).encode("utf-8")


def with_prefix(prefixes: tuple[str, ...], prefix: str) -> tuple[str, ...]:
    """`prefixes` with `prefix` appended when it is not recorded yet: the order first seen."""
    return prefixes if prefix in prefixes else (*prefixes, prefix)


def _files(registry: str, counter: int, rows: list[Row] | tuple[Row, ...], granted: dict[int, str],
           epoch: int = 0, prefixes: tuple[str, ...] = (), superseded: Superseded = (),
           names: tuple[NameBinding, ...] = (), drafts: tuple[DraftPair, ...] = (),
           start: str | None = None, acts: tuple[Recorded, ...] = ()) -> dict[str, bytes]:
    files = {"counter": f"{counter}\n".encode("ascii"), "registry": f"{registry}\n".encode("utf-8"),
             "granted": granted_text(granted)}
    if start is not None:
        files["start"] = f"{start}\n".encode("ascii")
    if prefixes:
        files["prefixes"] = prefixes_text(prefixes)
    if epoch:
        files["epoch"] = f"{epoch}\n".encode("ascii")
    if rows:
        files["entries"] = entries_text(rows)
    if superseded:
        files["superseded"] = superseded_text(superseded)
    if names:
        files["names"] = names_text(names)
    if drafts:
        files["map"] = map_text(drafts)
    if acts:
        files["acts"] = acts_text(acts)
    return files


_BLANKS = re.compile(r"[\s\x00-\x1f\x7f-\x9f]+")


def title_line(title: str) -> str:
    """`title` on one line of an `op`, and as two titles are compared (ADR-5.2): each run of blanks, control characters
    and line separators as one space. An older build splits an `op` at each of those separators too."""
    return _BLANKS.sub(" ", title).strip()


def adopt_op(numbers: list[int], titles: dict[int, str | None] | None = None, head: LedgerHead | None = None) -> str:
    """The `op` lines of an adoption on `head`: its numbers, those whose removed row returns apart (`return_op`), then the
    title of each document that has one, by number (ADR-5.2)."""
    lines = {number: title_line(title or "") for number, title in sorted((titles or {}).items())}
    back = {number for number in numbers if head is not None and head.row(number) is not None}
    new = sorted(set(numbers) - back)
    return (f"adopt {' '.join(map(str, new))}\n" if new else "") + "".join(map(return_op, sorted(back))) + "".join(
        f"title {number} {title}\n" for number, title in lines.items() if title)


def remove_op(row: Row) -> str:
    """The `op` line of a number a commit records removed (ADR-5.2, ADR-2.2): `remove <n> <commit>`, the commit that
    removed it; `remove <n>` for a removal no commit holds yet, which only a projection of a tree that deletes the
    number's file computes and convergence never writes."""
    return f"remove {row.number}" + (f" {row.removed_by}" if row.removed_by is not None else "") + "\n"


def return_op(number: int) -> str:
    """The `op` line of a removed number whose document came back (ADR-5.2)."""
    return f"return {number}\n"


def parse_removals(data: bytes) -> dict[int, str]:
    """The removing commit of each number a commit's `op` records removed, by its `remove <n> <commit>` lines; any other
    line is not one."""
    out: dict[int, str] = {}
    for line in data.decode("utf-8", "replace").splitlines():
        fields = line.split(" ")
        if len(fields) == 3 and fields[0] == "remove" and _EPOCH.fullmatch(fields[1]) and _COMMIT.fullmatch(fields[2]) \
                and (number := number_of(fields[1])) is not None:
            out[number] = fields[2]
    return out


def recorded_removals(git: Git, head: str) -> dict[int, str]:
    """The removing commit of each number that the ledger at `head` records removed (ADR-5.2, ADR-2.2), read from the `op` of
    every commit of its history: two processes, their listing and one batch read."""
    commits = git.check("rev-list", head).text.split()
    found = git.read_paths([f"{commit}:op" for commit in commits])
    out: dict[int, str] = {}
    for commit in reversed(commits):
        out.update(parse_removals(found[f"{commit}:op"] or b""))
    return out


def recorded_returns(git: Git, head: str) -> frozenset[int]:
    """The removed numbers whose document came back in the history of the ledger at `head` (`return_op`)."""
    commits = git.check("rev-list", head).text.split()
    ops = git.read_paths([f"{commit}:op" for commit in commits])
    lines = (line.split(" ") for op in ops.values() for line in (op or b"").decode("utf-8", "replace").splitlines())
    return frozenset(number for fields in lines if len(fields) == 2 and fields[0] == "return"
                     and (number := number_of(fields[1])) is not None)


def _once_within(rows: Collection[Row], counter: int) -> bool:
    """Whether `rows` give each number once, and none above `counter`."""
    return len({row.number for row in rows}) == len(rows) and all(row.number <= counter for row in rows)


def _granted(registry: str, rows: Iterable[Row], held: Iterable[Row], grants: Collection[Grant]) -> None:
    """Refuses a row of `rows` that gives its number to a document, new beside `held` or removed there, and that none of
    `grants` names with its place (ADR-2.2, *One pure function gives numbers*)."""
    before = {row.number: row.state for row in held}
    named = {(grant.number, grant.place) for grant in grants}
    for row in rows:
        if row.state not in VACATED and before.get(row.number, REMOVED) in VACATED and (row.number, row.locator) not in named:
            raise ValueError(f"no Grant names the row of {registry} that gives {row.number} to {row.locator}")


@deal.pre(lambda _: _once_within([*_.adopted, *(_.removed or ())], _.counter),
          message="a Ledger starts with each number once, and none above its counter")
def build_initial(git: Git, registry: str, prefix: str, counter: int, adopted: list[Row], day: str | None,
                  names: tuple[NameBinding, ...] = (), record: str = "", removed: list[Row] | None = None,
                  start: str | None = None, grants: Collection[Grant] = ()) -> BuiltCommit:
    """The first commit of a Ledger, each adopted row named by one of `grants`. Byte-deterministic: a function of the registry key, its prefix, the counter, the adopted rows, the `removed`
    rows its history removed (ADR-5.2, each with the commit that removed it) and `day`, the committer day of the
    default-branch commit the adoption read, every row's grant day (None only when it records no row); and, for the
    global registry's creation (ADR-23.2.6), the names it binds, one `bind <n> <name>` op line each, in the order
    given, and `record`, its message's lines after a blank line. Its `op` holds `adopt <n>…`, the `bind` lines, then
    one `remove <n> <commit>` line per removed number, ascending. Its `start` file holds the horizon `start` in force,
    none when None (ADR-6.2)."""
    removed = sorted(removed or [], key=lambda row: row.number)
    rows = [*adopted, *removed]
    _granted(registry, rows, (), grants)
    if rows and day is None:
        raise ValueError(f"the initial commit of {registry} records rows and has no grant day")
    files = _files(registry, counter, rows, {row.number: day for row in rows}, prefixes=(prefix,),
                   names=with_names((), list(names)), start=start)
    if rows:
        files["op"] = ((adopt_op([row.number for row in adopted]) if adopted else "")
                       + "".join(bind_op(bound.number, [bound.name]) for bound in names)
                       + "".join(remove_op(row) for row in removed)).encode("utf-8")
    return _build(git, files, (), f"Initialise ledger {registry}\n" + (f"\n{record}" if record else ""))


@deal.pre(lambda _: _.counter >= _.head.counter and _once_within(_.rows, _.counter),
          message="the counter of a Ledger never goes down, and a commit gives each number once, none above the counter")
def build_child(git: Git, head: LedgerHead, counter: int, rows: list[Row] | tuple[Row, ...], op: str,
                clone_id: str, nonce: str, message: str, prefixes: tuple[str, ...] | None = None, dates: dict[int, str] | None = None,
                superseded: Superseded | None = None, names: tuple[NameBinding, ...] | None = None,
                author: bytes = IDENTITY, drafts: tuple[DraftPair, ...] | None = None,
                start: str | None = None, acts: tuple[Recorded, ...] | None = None,
                grants: Collection[Grant] = ()) -> BuiltCommit:
    """A ledger commit after `head`: its table with `rows` added or changed, each new one and each removed one that is active
    again named by one of `grants`, each other row kept, the prefixes, the successors, the names record, the map's grants of
    drafts and the horizon in force, `start` (`head`'s unless given; ADR-6.2), `op` (one or more lines), the acts, `head`'s
    with `acts` appended, or unless given those its `op` records (`recorded_acts`, ADR-34.2.9), which a commit of several
    acts on one name or Entry gives, the minter, `head`'s epoch, and the grant days:
    `dates` for the rows this commit grants, `head`'s for the others (`carried_dates`); `author` is Tessera's identity
    unless the commit is a signed act, a name's binding. Byte-deterministic: a function of its arguments
    only."""
    rows = with_rows(head, rows)
    _granted(head.registry, rows, head.rows, grants)
    superseded = head.superseded if superseded is None else superseded
    names = head.names if names is None else names
    files = _files(head.registry, counter, rows, carried_dates(head, rows, dates or {}), head.epoch,
                   head.prefixes if prefixes is None else prefixes, superseded, names,
                   head.drafts if drafts is None else drafts, head.start if start is None else start,
                   (*head.acts, *(recorded_acts(op, superseded, names) if acts is None else acts)))
    files["op"] = op.encode("utf-8")
    files["minter"] = f"{clone_id} {nonce}\n".encode("ascii")
    return _build(git, files, (head.commit,), message, author)


@deal.pre(lambda _: _once_within(_.rows, _.counter),
          message="a reset gives each number once, and none above its counter")
def build_reset(git: Git, registry: str, parents: tuple[str, ...], counter: int, epoch: int, rows: list[Row],
                prefixes: tuple[str, ...], granted: dict[int, str],
                superseded: Superseded, released: list[int], clone_id: str, nonce: str,
                drafts: tuple[DraftPair, ...] = (), start: str | None = None, names: tuple[NameBinding, ...] = (),
                unbound: tuple[tuple[int, str], ...] = (), acts: tuple[Recorded, ...] = ()) -> BuiltCommit:
    """A reset commit E of epoch `epoch`: its parents in order, the whole table `rows` with each row's
    grant day in `granted`, each retired row's successor in `superseded`, the map's grants `drafts`, the horizon in force
    `start` (ADR-6.2), the op `reset <k>` then one `release <n>` per number in `released`; for the Global registry, its
    names record `names` and one `unbind-name <n> <name>` line per binding of `unbound` voided (ADR-34.2.4); and the
    acts it records (`joined_acts`, ADR-34.2.4). Byte-deterministic but for the minter's nonce."""
    if sorted(granted) != sorted(row.number for row in rows):
        raise ValueError(f"the reset commit of {registry} dates {sorted(granted)}, its rows are "
                         f"{sorted(row.number for row in rows)}")
    files = _files(registry, counter, rows, granted, epoch, prefixes, superseded, names, drafts=drafts, start=start,
                   acts=acts)
    files["op"] = (f"reset {epoch}\n" + "".join(f"release {number}\n" for number in sorted(released))
                   + "".join(f"unbind-name {number} {name}\n" for number, name in unbound)).encode("utf-8")
    files["minter"] = f"{clone_id} {nonce}\n".encode("ascii")
    return _build(git, files, parents, f"Reset ledger {registry} to epoch {epoch}\n")


def joined_acts(heads: list[LedgerHead], rows: Iterable[Row], names: Iterable[NameBinding],
                entry_of: Callable[[LedgerHead, Row], int | None]) -> tuple[Recorded, ...]:
    """The acts a reset of `heads` records (ADR-34.2.4), for each Entry of its rows `rows` and each name of its names
    record `names`; `entry_of`, the number in the reset of a head's row, None for a row it keeps no Entry of (a Global
    registry's join renumbers its entries by their locators). An Entry or a name on which every head that holds it
    recorded the same generations, and whose state the reset keeps, keeps its acts as recorded; any other states, at
    each generation, every act a head recorded there, then one generation more, the join, which states no act. Nothing
    reads the order of `heads`: they are read in the order of their commits, and the joins in the order of the
    entries' numbers, then of the names' bytes."""
    ordered = sorted(heads, key=lambda head: head.commit)
    kept = {**{("entry", str(row.number)): row.state for row in rows},
            **{("name", bound.name): bound.state for bound in names}}
    targets: list[dict[tuple[str, str], tuple[str, str]]] = []
    held: dict[tuple[str, str], list[tuple[tuple[Generation, ...], str]]] = {}
    for head in ordered:
        own: dict[tuple[str, str], tuple[str, str]] = {}
        for row in head.rows:
            number = entry_of(head, row)
            if number is not None and ("entry", str(number)) in kept:
                own[("entry", str(row.number))] = ("entry", str(number))
                held.setdefault(("entry", str(number)), []).append(
                    (tuple(head.acts_of("entry", str(row.number))), row.state))
        for bound in head.names:
            if ("name", bound.name) in kept:
                own[("name", bound.name)] = ("name", bound.name)
                held.setdefault(("name", bound.name), []).append((tuple(head.acts_of("name", bound.name)), bound.state))
        targets.append(own)
    agreed = {target for target, records in held.items()
              if len({acts for acts, _ in records}) == 1 and all(state == kept[target] for _, state in records)}
    out: list[Recorded] = []
    copied: dict[tuple[str, str], str] = {}
    written: set[tuple[tuple[str, str], int, tuple[str, str] | None]] = set()
    for head, own in zip(ordered, targets):
        reached: dict[tuple[str, str], int] = {}
        for recorded in head.acts:
            subject = (recorded.scope, recorded.key)
            at = reached.get(subject, 0) if recorded.generation is None else recorded.generation
            reached[subject] = max(reached.get(subject, 0), at + 1)
            target = own.get(subject)
            if target is None:
                continue
            if target in agreed:
                if copied.setdefault(target, head.commit) == head.commit:
                    out.append(replace(recorded, key=target[1]))
                continue
            stated = (target, at, None if recorded.joined else recorded.act)
            if stated not in written:
                written.add(stated)
                out.append(Recorded(recorded.kind, target[1], recorded.successor, at))
    joins = sorted((target for target in held if target not in agreed),
                   key=lambda target: (target[0] == "name", int(target[1]) if target[0] == "entry" else 0,
                                       target[1].encode("utf-8", "surrogateescape")))
    for target in joins:
        out.append(Recorded(JOIN_ACT if target[0] == "entry" else JOIN_NAME_ACT, target[1], "",
                            max(len(acts) for acts, _ in held[target])))
    return tuple(out)


def with_rows(head: LedgerHead, changed: Iterable[Row]) -> list[Row]:
    """The table of `head` with `changed` rows added, or replacing the row of the same number."""
    table = head.by_number()
    for row in changed:
        table[row.number] = row
    return [table[number] for number in sorted(table)]


_ENTRY_STATES = (ACTIVE, RETIRED, RELEASED, REMOVED)
_NUMBER = re.compile(r"[1-9][0-9]*")
_BLOB = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


@_or_none
def parse_entries(data: bytes) -> tuple[Row, ...] | None:
    """The rows of an `entries` file, or None when it is not UTF-8 or a line is not a number, one of the four states, a
    locator and a blob id, tab-separated (ADR-34.2.5): a released row's locator and blob may both be empty, as a
    number released under `--unknown released` holds them."""
    try:
        lines = data.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return None
    if lines[-1] != "":
        return None
    rows = []
    for line in lines[:-1]:
        parts = line.split("\t")
        number = number_of(parts[0]) if len(parts) == 4 and _NUMBER.fullmatch(parts[0]) else None
        if number is None or parts[1] not in _ENTRY_STATES:
            return None
        if not (parts[1] == RELEASED and parts[2] == parts[3] == "") and (not parts[2] or not _BLOB.fullmatch(parts[3])):
            return None
        rows.append(Row(number, parts[1], parts[2], parts[3]))
    return tuple(rows)


HEAD_FILES = ("counter", "registry", "entries", "minter", "epoch", "prefixes", "granted", "superseded", "names", "map",
              "start", "acts", "op")


def read_head(git: Git, commit: str) -> LedgerHead | None:
    """The ledger head at `commit`, or None when `commit` is not a Tessera ledger commit."""
    return read_heads(git, [commit])[commit]


def first_parent(git: Git, commit: str) -> str | None:
    """The first parent of `commit`, read from its object; None for a first commit, or an object that is no commit."""
    found = git.objects([f"{commit}^{{commit}}"])[0]
    if found is None:
        return None
    for line in found[2].split(b"\n\n", 1)[0].split(b"\n"):
        if line.startswith(b"parent "):
            return line[len(b"parent "):].decode("ascii")
    return None


WALKED = 256
"""How many commits `descends` reads through the request's object reader before it asks git."""


def descends(git: Git, commit: str, ancestor: str) -> bool:
    """Whether `commit`, or a commit it descends from, is `ancestor`, both held by this clone: its history read from
    the objects, level by level, which starts no git process, up to `WALKED` commits; past them, git's own answer. A view is a few commits from its mark, and the answer about two object ids never
    changes, so a request asks it once."""
    def walked() -> bool:
        level, read = [commit], {commit}
        while level:
            if ancestor in read:
                return True
            if len(read) > WALKED:
                return git.is_ancestor(ancestor, commit)
            parents = []
            for found in git.objects([f"{oid}^{{commit}}" for oid in level]):
                parents += git.parents(found) if found is not None else []
            level = [oid for oid in dict.fromkeys(parents) if oid not in read]
            read.update(level)
        return False

    return remembered((git.reader_key, "descends", commit, ancestor), walked)


def behind(git: Git, start: str | None) -> Callable[[str], bool]:
    """Whether a Default branch commit lies at or behind the horizon `start`, what a floor and a clear's witness are read
    by (`Floor.in_force`, `Cleared.in_force`); never without a horizon, or for a commit this clone lacks. It starts no git
    process where `descends` starts none."""
    return lambda commit: start is not None and (commit == start or git.has_commit(commit)
                                                 and descends(git, start, commit))


def read_heads(git: Git, commits: list[str]) -> dict[str, LedgerHead | None]:
    """The ledger head at each of `commits` (`read_head`), their files read by one `git cat-file --batch`; None too for
    a commit signed on no day of the calendar (`_signature`)."""
    asked = list(dict.fromkeys(commits))
    names = [f"{commit}^{{commit}}:{name}" for commit in asked for name in HEAD_FILES]
    held = git.objects([*names, *(f"{commit}^{{commit}}" for commit in asked)])
    found = {name: item[::2] if item is not None and item[1] == "blob" else None for name, item in zip(names, held)}
    dated = {commit for commit, item in zip(asked, held[len(names):])
             if item is not None and _signature(item[2]) is not None}
    return {commit: _parsed_head(commit, [found[f"{commit}^{{commit}}:{name}"] for name in HEAD_FILES]) if commit in dated else None
            for commit in commits}


_AUTHOR = re.compile(r"(.*) ([0-9]+) [+-][0-9]{4}")


def _signature(raw: bytes) -> tuple[str | None, str | None] | None:
    """The author (`<name> <email>`) of the commit whose object is `raw` and the UTC day it was signed, both None for
    Tessera's identity and for an author line of another form; None for a date that is no day of the calendar, which a
    person can write by hand."""
    author = next((line[len(b"author "):] for line in raw.partition(b"\n\n")[0].split(b"\n")
                   if line.startswith(b"author ")), IDENTITY)
    parsed = _AUTHOR.fullmatch(author.decode("utf-8", "replace")) if author != IDENTITY else None
    if parsed is None:
        return None, None
    try:
        return parsed[1], utc_day(number_of(parsed[2]))
    except (TypeError, ValueError, OverflowError, OSError):
        return None


@_or_none
def _parsed_head(commit: str, files: list[tuple[str, bytes] | None]) -> LedgerHead | None:
    """The one reader of what a Ledger commit is (ADR-2.2, ADR-34.2.5): None when any file it reads does not parse,
    or when it holds rows and no `granted` file; a ref holding such a commit is refused by name, never answered
    `E-ENGINE-INTERNAL`."""
    counter, registry, entries, minter, epoch, prefixes, granted, superseded, names, mapped, start, acted, op = files
    given = number_of(counter[1].strip()) if counter is not None else None
    if given is None or registry is None:
        return None
    if start is not None and not _COMMIT.fullmatch(start[1].decode("ascii", "replace").rstrip("\n")):
        return None
    reset = number_of(epoch[1].strip()) if epoch is not None else 0
    if reset is None:
        return None
    rows = parse_entries(entries[1]) if entries else ()
    if rows is None:
        return None
    dates = parse_granted(granted[1]) if granted is not None else (None if rows else ())
    if dates is None or sorted(number for number, _ in dates) != sorted(row.number for row in rows):
        return None
    successors = parse_superseded(superseded[1]) if superseded is not None else ()
    if successors is None:
        return None
    bindings = parse_names(names[1]) if names is not None else ()
    if bindings is None:
        return None
    pairs = parse_map(mapped[1]) if mapped is not None else ()
    if pairs is None:
        return None
    acts = parse_acts(acted[1]) if acted is not None else ()
    if acts is None:
        return None
    try:
        key = registry[1].decode("utf-8").strip()
        recorded = tuple(line for line in prefixes[1].decode("utf-8").splitlines() if line) if prefixes else ()
        _ = op[1].decode("utf-8") if op else ""
    except UnicodeDecodeError:
        return None
    return LedgerHead(commit, given, key, rows,
                      minter[1].decode("ascii", "replace").split(" ", 1)[0] if minter else None,
                      reset, recorded, dates, successors, names=bindings, drafts=pairs,
                      start=start[1].decode("ascii").rstrip("\n") if start is not None else None, acts=acts)


def former_of(prefix: str, recorded: tuple[str, ...], inert: tuple[str, ...] = ()) -> tuple[str, ...]:
    """The former prefixes of a ledger whose `prefixes` record is `recorded` and whose registry is declared under
    `prefix` (ADR-1.2): every recorded prefix but that one and those in `inert`, the prefixes it records and does not
    own while another ledger records them too (`prefix_owners`); in the order first seen."""
    return tuple(other for other in recorded if other != prefix and other not in inert)


def named(git: Git, state: "DesiredState", refs: dict[str, str]) -> "DesiredState":
    """`state` with every prefix that names each declared ledger (ADR-1.2): the declared one, and those of the `prefixes`
    record of its head in `refs`. Where two ledgers record a prefix, it names those that granted numbers under it, and
    a registry that declares it."""
    declared = {held.key: held.prefix for held in state.ledgers()}
    recorded = recorded_prefixes(git, refs)
    owners = prefix_owners(git, refs, recorded)
    taken = set(declared.values())
    former: dict[str, tuple[str, ...]] = {}
    inert: dict[str, tuple[str, ...]] = {}
    for key in declared.keys() & recorded.keys():
        inert[key] = tuple(prefix for prefix in recorded[key]
                           if prefix in owners and (key not in owners[prefix] or prefix in taken))
        former[key] = former_of(declared[key], recorded[key], inert[key])
    formers = {prefix for prefixes in former.values() for prefix in prefixes}
    undeclared = {prefix: tuple(key for key in keys if key not in declared) for prefix, keys in owners.items()
                  if prefix in formers}
    return state.reading(former, inert, {prefix: keys for prefix, keys in undeclared.items() if keys})


def prefix_owners(git: Git, commits: dict[str, str],
                  recorded: dict[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    """For each prefix two or more of the ledgers record (key -> head commit in `commits`, key -> `prefixes` record
    in `recorded`), the keys of the ledgers that own it, in key order (ADR-1.2, `owned_prefixes`); a prefix one ledger
    alone records is absent: ownership is computed only where two ledgers record a prefix."""
    recorders: dict[str, list[str]] = {}
    for key in sorted(recorded):
        for prefix in recorded[key]:
            recorders.setdefault(prefix, []).append(key)
    return {prefix: tuple(key for key in keys if prefix in owned_prefixes(git, commits[key]))
            for prefix, keys in recorders.items() if len(keys) >= 2}


_RECORDED: dict[str, tuple[str, ...]] = {}
_RECORDED_KEPT = 4096


def recorded_prefixes(git: Git, commits: dict[str, str]) -> dict[str, tuple[str, ...]]:
    """The `prefixes` record of the ledger head at each commit of `commits` (key -> commit), by key, read by one `git
    cat-file --batch` for the commits not read before: a commit's bytes never change, so each is read once per
    process."""
    read = {commit: _RECORDED[commit] for commit in commits.values() if commit in _RECORDED}
    missing = sorted(set(commits.values()) - set(read))
    if missing:
        found = git.read_paths([f"{commit}^{{commit}}:prefixes" for commit in missing])
        for commit in missing:
            data = found[f"{commit}^{{commit}}:prefixes"] or b""
            read[commit] = tuple(line for line in data.decode("utf-8", "replace").splitlines() if line)
        if not failed():
            if len(_RECORDED) + len(missing) > _RECORDED_KEPT:
                _RECORDED.clear()
            _RECORDED.update((commit, read[commit]) for commit in missing)
    return {key: read[commit] for key, commit in commits.items()}


@dataclass(frozen=True)
class Copy:
    """A ref under `refs/tessera/alloc/` whose head is a Ledger head that names another key than the ref's (ADR-1.2)."""

    key: str
    """The ref's own key, which need not be one a Registry can have."""
    value: str
    """What the ref holds: `commit`, or a tag of it."""
    commit: str
    of: str
    """The key that the head names."""
    counter: int
    prefixes: tuple[str, ...]

    @property
    def ref(self) -> str:
        return ledger_ref(self.key)


_NAMED: dict[str, str | None] = {}
_COPIED: dict[str, Copy | None] = {}


def copies(git: Git, refs: dict[str, str]) -> dict[str, Copy]:
    """The copies among `refs` (key -> what its ref holds), by key: the one place that says whether a ref holds a Ledger or a
    copy of one. The `registry` files are read by one batch and the heads that name another key by a second, each commit
    once per process (`recorded_prefixes`)."""
    named = _read_once(_NAMED, refs.values(), lambda missing: {
        value: data.decode("utf-8", "replace").strip() if data is not None else None
        for value, data in zip(missing, git.read_paths([f"{value}^{{commit}}:registry" for value in missing]).values())})
    others = {key: value for key, value in refs.items() if named[value] not in (None, key)}
    if not others:
        return {}

    def read(missing: list[str]) -> dict[str, Copy | None]:
        heads = read_heads(git, missing)
        commits = git.object_ids([f"{value}^{{commit}}" for value in missing])
        return {value: Copy("", value, commits[f"{value}^{{commit}}"][0], head.registry, head.counter, head.prefixes)
                if (head := heads[value]) is not None else None for value in missing}

    held = _read_once(_COPIED, others.values(), read)
    return {key: replace(found, key=key) for key, value in others.items()
            if (found := held[value]) is not None and found.of != key}


def _read_once(kept: dict[str, T], commits: Iterable[str], read: Callable[[list[str]], dict[str, T]]) -> dict[str, T]:
    """What `read` says of each of `commits`, kept in `kept` for the process: a commit's bytes never change."""
    asked, held = set(commits), dict(kept)  # another request may clear `kept` meanwhile
    found = {commit: held[commit] for commit in asked if commit in held}
    missing = sorted(asked - found.keys())
    if missing:
        fresh = read(missing)
        found.update(fresh)
        if not failed():
            if len(kept) + len(missing) > _RECORDED_KEPT:
                kept.clear()
            kept.update(fresh)
    return found


def unheld(git: Git, listed: dict[str, str]) -> list[str]:
    """The names of the refs `listed` whose object this clone lacks, of any kind: a ref need not hold a commit."""
    held = git.stored(list(listed.values()))
    return sorted(name for name, oid in listed.items() if oid not in held)


def ledger_marks(git: Git, marks: dict[str, dict]) -> dict[str, dict]:
    """`marks` less each one on a head that names another key, which an earlier build left for a copy (ADR-1.2). One whose
    commit git pruned counts: nothing says what it names."""
    held = git.stored([f"{mark['ledger']}^{{commit}}" for mark in marks.values()])
    copied = copies(git, {key: mark["ledger"] for key, mark in marks.items() if f"{mark['ledger']}^{{commit}}" in held})
    return {key: mark for key, mark in marks.items() if key not in copied}


def contained(git: Git, head: str | None, commits: Iterable[str]) -> set[str]:
    """Those of `commits` that `head`, a Ledger's, is or descends from as far as this clone holds its history; none for no
    Ledger. One git process at most."""
    asked = set(commits)
    if head is None or not git.has_commit(head) or asked <= {head}:
        return asked & {head}
    return asked & {head, *git.check("rev-list", head).text.split()}


_OWNED: dict[tuple[str, str], frozenset[str]] = {}


def owned_prefixes(git: Git, head: str) -> frozenset[str]:
    """The prefixes the ledger whose head is `head` owns (ADR-1.2): each that is the last line of its `prefixes` file
    at a commit of its first-parent chain whose `op` first records a number, minted or adopted; a number recorded
    before the ledger records any prefix counts under the first prefix it records. Ownership is history: a head's
    answer in one object view never changes, so each is walked once per process."""
    slot = (git.view().digest, head)
    if slot in _OWNED:
        return _OWNED[slot]
    commits = git.check("rev-list", "--first-parent", "--reverse", head).text.split()
    found = git.read_paths([f"{commit}:{name}" for commit in commits for name in ("prefixes", "op")])
    seen: set[str] = set()
    owned: set[str] = set()
    first: str | None = None
    early = False
    for commit in commits:
        prefixes = [line for line in (found[f"{commit}:prefixes"] or b"").decode("utf-8", "replace").splitlines() if line]
        if prefixes and first is None:
            first = prefixes[0]
        recorded = set()
        for line in (found[f"{commit}:op"] or b"").decode("utf-8", "replace").splitlines():
            verb, _, rest = line.partition(" ")
            if verb == "mint":
                recorded.add(rest.partition(" ")[0])
            elif verb == "adopt":
                recorded.update(rest.split())
        if recorded - seen:
            if prefixes:
                owned.add(prefixes[-1])
            else:
                early = True
        seen |= recorded
    if early and first is not None:
        owned.add(first)
    answer = frozenset(owned)
    if not failed():
        if len(_OWNED) >= _RECORDED_KEPT:
            _OWNED.clear()
        _OWNED[slot] = answer
    return answer


def require_head(git: Git, registry: str, commit: str, remote: str = "") -> LedgerHead:
    """The ledger head of `registry` at `commit`; refused, naming the ref, when the ref holds something else."""
    return require_heads(git, {registry: commit}, remote)[registry]


def require_heads(git: Git, commits: dict[str, str], remote: str = "") -> dict[str, LedgerHead]:
    """The ledger head of each registry of `commits` (registry -> commit) at its commit (`require_head`), every head
    read by one `git cat-file --batch`; the first registry, in the order given, whose ref holds something else is
    refused."""
    read = read_heads(git, list(commits.values()))
    for registry, commit in commits.items():
        refused = foreign_head(git, remote, registry, commit, read[commit])
        if refused is not None:
            raise refused
    return {registry: read[commit] for registry, commit in commits.items()}


def commitless(git: Git, value: str) -> bool:
    """Whether `value`, what a ref holds, is proved to lead to no commit: an object missing on the way is fetched, or refused
    `E-GIT` (`Git.objects`, ADR-29.2.5)."""
    return git.objects([f"{value}^{{commit}}"])[0] is None


def deletion(git: Git, remote: str, ref: str, value: str) -> str:
    """The command that deletes `ref` while it holds `value`: on `remote`, or in this clone where that is empty. None is given
    for a ref that this clone cannot read to its commit, whatever an earlier request read of it (`commitless`)."""
    commitless(git, value)
    if not remote:
        return f"git update-ref -d {operand(ref)} {operand(value)}"
    return f"git push {operand(f'--force-with-lease={ref}:{value}')} {operand(remote)} {operand(f':{ref}')}"


def foreign_head(git: Git, remote: str, registry: str, commit: str, head: LedgerHead | None) -> TesseraError | None:
    """None when `head`, read at `commit` (`read_head`), is the ledger head of `registry`; else the refusal naming its
    ref (`E-ALLOC-REGRESSION`): a commit that is no Tessera ledger commit, any of whose files does not parse
    or that holds rows and no `granted` file (ADR-1.2, ADR-34.2.5), names the reset's plan, which takes it as a parent
    it reads no row from, so nothing is forced. What leads to no commit can be no parent: the ref is deleted. Another registry's ledger is a
    copy, which no caller is given (`copies`)."""
    if head is not None and head.registry == registry:
        return None
    if commitless(git, commit):
        ref = ledger_ref(registry)
        return fail("E-ALLOC-REGRESSION", ref, "the counter ref leads to no commit",
                    f"a ledger commit whose `registry` file names {registry}, or no ref", f"{commit}, which leads to no commit",
                    f"delete that ref: {deletion(git, remote, ref, commit)}")
    return fail("E-ALLOC-REGRESSION", ledger_ref(registry), "the counter ref holds a commit that is not a Tessera ledger commit",
                f"a ledger commit whose `registry` file names {registry}",
                f"{commit}, which is not a Tessera ledger commit", f"tessr ledger reset {operand(registry)} --plan")


def successors(head: LedgerHead | None, declared: Callable[[str], str]) -> dict[int, str]:
    """The successor each retired row of `head` names, read through `declared`, which reads a former prefix as
    the declared one (`DesiredState.as_declared`, ADR-1.2), so a prefix change orphans no chain; empty without a
    ledger."""
    return {number: declared(address) for number, address in head.superseded} if head is not None else {}


@dataclass(frozen=True)
class GrantedUnder:
    """What one Ledger commit states of a number it gave: the `title` of a mint, None for an adoption; the `place` its row
    records; the clone that gave it, None for an initialisation; the commit; and the title an adoption records of its
    document, `adopted`, which proves no draft: a file drafted for adoption is told by its place alone (ADR-2.2)."""

    title: str | None
    place: str | None
    clone: str | None
    commit: str
    adopted: str | None = None

    @property
    def named(self) -> str | None:
        """The title the number was given under, None where the Ledger records none."""
        return self.title if self.title is not None else self.adopted


def granted_under(git: Git, head: str, numbers: set[int]) -> dict[int, list[GrantedUnder]]:
    """How each of `numbers` was given in the history of the Ledger at `head`, every history a reset joined included,
    newest first; none for a number no reachable commit states. One walk of the Ledger's commits."""
    commits = git.check("rev-list", head).text.split()
    ops = git.read_paths([f"{commit}:op" for commit in commits])
    given: list[tuple[str, int, str | None]] = []
    adopted: dict[tuple[str, int], str] = {}
    for commit in commits:
        for line in (ops[f"{commit}:op"] or b"").decode("utf-8", "replace").split("\n"):
            verb, _, rest = line.partition(" ")
            if verb in ("mint", "title"):
                number, _, title = rest.partition(" ")
                if (read := number_of(number)) in numbers:
                    if verb == "title":
                        adopted[commit, read] = title
                    else:
                        given.append((commit, read, title))
            elif verb == "adopt":
                given += [(commit, read, None) for number in rest.split(" ") if (read := number_of(number)) in numbers]
    read = read_heads(git, list(dict.fromkeys(commit for commit, _, _ in given)))
    out: dict[int, list[GrantedUnder]] = {}
    for commit, number, title in given:
        at = read[commit]
        row = at.row(number) if at is not None else None
        out.setdefault(number, []).append(GrantedUnder(title, row.locator if row is not None else None,
                                                       at.minter_clone if at is not None else None, commit,
                                                       adopted.get((commit, number))))
    return out


def ordered(git: Git, registry: str, head: str, kept: str | None = None) -> tuple[list[str], bool]:
    """The commits of the Ledger of `registry` whose head is `head`, a join's every parent followed, by the longest path from
    one with no parent, then by commit id, so no parent order and no date changes the order; and whether they continue the
    head `kept`: then only those after it. No git process is started for them.
    On a line of commits each stands after every one before it, so `kept` is continued only when no join lies between."""
    parents: dict[str, tuple[str, ...]] = {}
    hidden: set[str] = set()
    line = [head]
    while line[-1] != kept:
        parents.update(_parents(git, registry, line[-1:], hidden))
        above = parents[line[-1]]
        if len(above) != 1:
            break
        line.append(above[0])
    if line[-1] == kept:
        return line[-2::-1], True
    asked = [parent for parent in dict.fromkeys(parents[line[-1]])]
    while asked:
        parents.update(_parents(git, registry, asked, hidden))
        asked = [parent for parent in dict.fromkeys(parent for commit in asked for parent in parents[commit])
                 if parent not in parents]
    depths = _depths(parents)
    return sorted(depths, key=lambda commit: (depths[commit], commit)), False


def _depths(parents: dict[str, tuple[str, ...]]) -> dict[str, int]:
    """The length of the longest path to each commit from one with no parent."""
    children: dict[str, list[str]] = {}
    waiting = {commit: len(set(above)) for commit, above in parents.items()}
    for commit, above in parents.items():
        for parent in set(above):
            children.setdefault(parent, []).append(commit)
    depths = {commit: 0 for commit in parents}
    ready = [commit for commit, count in waiting.items() if not count]
    while ready:
        commit = ready.pop()
        for child in children.get(commit, ()):
            depths[child] = max(depths[child], depths[commit] + 1)
            waiting[child] -= 1
            if not waiting[child]:
                ready.append(child)
    return depths


def _parents(git: Git, registry: str, commits: list[str], hidden: set[str]) -> dict[str, tuple[str, ...]]:
    """The parents of each of `commits`, read from its object; `hidden` gains those that the clone's shallow boundary
    hides. Refused when one of `commits` is hidden: an order drawn from a part of the Ledger could give another document."""
    if not hidden.isdisjoint(commits):
        raise TesseraError(shallow_error(ledger_ref(registry), f"what the Ledger of {registry} recorded", "shallow"))
    boundary = git.view().cut()
    out = {}
    for commit, found in zip(commits, git.objects([f"{commit}^{{commit}}" for commit in commits])):
        out[commit] = tuple(recorded_parents(found))
        if commit in boundary:
            hidden.update(out[commit])
    return out


def granted_titles(git: Git, registry: str, head: str) -> dict[int, list[str]]:
    """The titles each number was given under in the history of the Ledger of `registry` at `head` (`GrantedUnder.named`), newest
    first; a number given under none is left out."""
    commits = ordered(git, registry, head)[0]
    ops = git.read_paths([f"{commit}:op" for commit in commits])
    out: dict[int, list[str]] = {}
    for commit in reversed(commits):
        for line in (ops[f"{commit}:op"] or b"").decode("utf-8", "replace").split("\n"):
            verb, _, rest = line.partition(" ")
            number, _, title = rest.partition(" ")
            if verb in ("mint", "title") and title and (read := number_of(number)) is not None:
                out.setdefault(read, []).append(title)
    return out


def retirement_reasons(git: Git, head: str) -> dict[int, str]:
    """The reason recorded by each `retire` op on the chain ending at `head` (empty when none was given)."""
    commits = git.check("rev-list", head).text.split()
    blobs = git.read_paths([f"{commit}:op" for commit in commits])
    reasons: dict[int, str] = {}
    for commit in commits:
        data = blobs[f"{commit}:op"]
        if data is None:
            continue
        for line in data.decode("utf-8", "replace").splitlines():
            verb, _, rest = line.partition(" ")
            if verb == "retire":
                number, _, reason = rest.partition(" ")
                if (read := number_of(number)) is not None:
                    reasons.setdefault(read, reason)
    return reasons


def reasons_of(git: Git, head: LedgerHead) -> dict[int, str]:
    """The reason of each retired number of `head` (`retirement_reasons`), a retirement a tree's drafted acts made
    over it giving its own (ADR-34.2.9), as its record will once `tessr sync` makes it."""
    return {**retirement_reasons(git, head.commit), **dict(head.drafted_reasons)}


@dataclass(frozen=True)
class Act:
    """A ledger commit that recorded an act (`last_act`): its commit, its message's first line, its op lines, and, for
    a signed act, its author (`<name> <email>`) and the UTC day it was signed; both None for Tessera's identity."""

    commit: str
    headline: str
    op: tuple[str, ...]
    signer: str | None
    day: str | None


def last_act(git: Git, head: str, wanted: Callable[[str], bool]) -> Act | None:
    """The newest commit of the chain ending at `head`, a child before its parents, whose op holds a line `wanted`
    accepts; None when none does."""
    commits = git.check("rev-list", "--topo-order", head).text.split()
    blobs = git.read_paths([f"{commit}:op" for commit in commits])
    for commit in commits:
        data = blobs[f"{commit}:op"]
        lines = tuple(data.decode("utf-8", "replace").splitlines()) if data is not None else ()
        if any(wanted(line) for line in lines):
            raw = git.check("cat-file", "commit", commit).stdout
            message = raw.partition(b"\n\n")[2]
            return Act(commit, message.decode("utf-8", "replace").split("\n", 1)[0], lines,
                       *(_signature(raw) or (None, None)))
    return None


def release_epochs(git: Git, head: str) -> dict[int, int]:
    """The epoch of the reset that released each number, read from the `reset`/`release` ops of the history
    ending at `head` (a number released once is never released again)."""
    commits = git.check("rev-list", head).text.split()
    blobs = git.read_paths([f"{commit}:op" for commit in commits])
    epochs: dict[int, int] = {}
    for commit in commits:
        data = blobs[f"{commit}:op"]
        lines = data.decode("utf-8", "replace").splitlines() if data is not None else []
        if not lines or not lines[0].startswith("reset "):
            continue
        epoch = number_of(lines[0].split(" ", 1)[1])
        if epoch is None:
            continue
        for line in lines[1:]:
            verb, _, number = line.partition(" ")
            if verb == "release" and (read := number_of(number)) is not None:
                epochs[read] = epoch
    return epochs


Purged = tuple[str, str, int, str]
"""One `purged` line of a floor: the registry key, the Ledger head deleted, its counter, and the default-branch commit
the purge read (ADR-13)."""


@dataclass(frozen=True)
class Floor:
    """A floor commit: the prefix, the highest number granted under it, and every purge that raised it."""

    commit: str
    prefix: str
    counter: int
    purged: tuple[Purged, ...]

    def holds(self, other: "Floor") -> bool:
        """Whether this floor records every purge that `other`, of the same prefix, does."""
        return set(other.purged) <= set(self.purged)

    def joined(self, git: Git, other: "Floor") -> BuiltCommit:
        """The floor after this one that records the purges of both, at the greater counter (ADR-13.2)."""
        return build_floor(git, self.prefix, max(self.counter, other.counter), tuple(dict.fromkeys(self.purged + other.purged)),
                           self.commit)

    def records(self, registry: str, head: str) -> bool:
        return any(key == registry and deleted == head for key, deleted, _, _ in self.purged)

    def in_force(self, behind: Callable[[str], bool]) -> "Floor | None":
        """This floor as the horizon reads it (ADR-6.2, ADR-13): a purge whose default-branch commit `behind` says lies
        at or behind the horizon is not read, so the floor holds the greatest counter of the other purges, and is None
        when none is left."""
        kept = tuple(line for line in self.purged if not behind(line[3]))
        if len(kept) == len(self.purged):
            return self
        return replace(self, counter=max(line[2] for line in kept), purged=kept) if kept else None


def held_purge(git: Git, floors: dict[str, Floor], prefix: str, key: str, cleared: int | None) -> str | None:
    """The way back from the purge of `key`'s Ledger that the floor of `prefix` records, while this clone holds the
    deleted head (ADR-34.2.6): the reset's plan joining it (`way_back`), for the last such purge; None when the floor
    records none, or this clone holds no head it deleted. `floors` and `cleared`, the counter the clear's witness
    records for `prefix`, are those the horizon in force reads: with them the counter that purge printed."""
    floor = floors.get(prefix)
    heads = [deleted for registry, deleted, _, _ in floor.purged if registry == key] if floor is not None else []
    kept = held_heads(git, heads)
    if not kept:
        return None
    held = kept[-1]
    recorded = [found.counter for found in floors.values() if found.records(key, held)]
    return way_back(key, held, max([cleared or 0, *recorded]))


def way_back(key: str, head: str, counter: int) -> str:
    """The command that puts back the Ledger of `key` a purge or a clear deleted, its head `head` (ADR-34.2.6): the
    reset's plan joining that head, which with no Ledger on the remote ends on the plain push that restores it. Run once
    `key` is declared again. `counter` is the greatest that still holds a number (ADR-13.2): the head can stand below
    it, where the remote was rewound first, and pushed back alone it would give a number twice."""
    return f"tessr ledger reset {operand(key)} --plan --include {head} --floor {counter}"


def undo_first(key: str, undo: str | None, otherwise: str) -> str:
    """A refusal's `next:` naming the way back from a purge of `key` made by mistake first (ADR-34.2.6), then
    `otherwise`, the refusal's own `next:`; `otherwise` alone when `undo` is None."""
    return f"if the purge of {key} was a mistake, put its ledger back: {undo}; else {otherwise}" if undo else otherwise


def floor_ref(prefix: str) -> str:
    return f"{FLOOR_PREFIX}{prefix}"


def build_floor(git: Git, prefix: str, counter: int, purged: tuple[Purged, ...], parent: str | None) -> BuiltCommit:
    """A floor commit, the child of `parent` when a floor is already held. Byte-deterministic."""
    files = {"prefix": f"{prefix}\n".encode("utf-8"), "counter": f"{counter}\n".encode("ascii"),
             "purged": "".join(f"{key}\t{head}\t{number}\t{read}\n" for key, head, number, read in purged
                               ).encode("utf-8")}
    return _build(git, files, (parent,) if parent else (), f"Floor {prefix} at {counter}\n")


@_or_none
def read_floor(git: Git, commit: str) -> Floor | None:
    """The floor at `commit`, or None when `commit` is not a floor commit. A floor whose `purged` line is not
    `<registry>\t<deleted head>\t<counter>\t<commit>` is malformed, a line without the commit its purge read
    included (only a pre-release build wrote one, and no reader for it is kept, ADR-13): refused `E-ALLOC-REGRESSION`
    at its ref, never read as a floor with no commit."""
    specs = [f"{commit}:prefix", f"{commit}:counter", f"{commit}:purged"]
    found = git.read_objects(specs)
    prefix, counter, purged = (found[spec] for spec in specs)
    given = number_of(counter[1].strip()) if counter is not None else None
    if prefix is None or given is None:
        return None
    try:
        named, lines = prefix[1].decode("utf-8").strip(), purged[1].decode("utf-8").splitlines() if purged else []
    except UnicodeDecodeError:
        return None
    records = []
    for line in lines:
        parts = line.split("\t")
        number = number_of(parts[2]) if len(parts) == 4 else None
        if number is None or not _COMMIT.fullmatch(parts[3]):
            ref = floor_ref(named)
            raise fail("E-ALLOC-REGRESSION", ref, "the floor is malformed: a purged line names no commit the purge read",
                       "purged lines of four fields, <registry>, <deleted head>, <counter> and <commit>",
                       f"{literal(line)} in {commit}",
                       f"restore {ref} to a floor commit this build wrote, by a push, or purge again")
        records.append((parts[0], parts[1], number, parts[3]))
    return Floor(commit, named, given, tuple(records))


@dataclass(frozen=True)
class Floors:
    """The floor refs of one listing, read (ADR-13.2): `held`, each floor by its prefix; `unread`, the commit of each
    ref whose name is a prefix and which holds no floor commit of that prefix, by prefix. A ref whose name is no prefix
    is in neither."""

    held: dict[str, Floor]
    unread: dict[str, str]

    def refusal(self, prefixes: Iterable[str]) -> TesseraError | None:
        """The refusal of a command that writes under `prefixes` (ADR-13.2, *A floor ref holding no floor commit*):
        `E-ALLOC-REGRESSION` at the first ref, in ref order, of a prefix among them that `unread` holds; None when
        none is."""
        blocked = sorted({prefix for prefix in prefixes if prefix in self.unread}, key=lambda name: name.encode("utf-8"))
        return unread_floor_refusal(blocked[0], self.unread[blocked[0]]) if blocked else None

    def notices(self, written: Iterable[str] = ()) -> list[dict[str, str]]:
        """The floor notice of each ref of `unread` whose prefix is not among `written`, in ref order (ADR-13.2): what
        a command that writes nothing under that prefix prints after its answer."""
        skipped = set(written)
        return [{"ref": floor_ref(prefix), "prefix": prefix, "commit": commit}
                for prefix, commit in sorted(self.unread.items(), key=lambda item: item[0].encode("utf-8"))
                if prefix not in skipped]


def read_floors(git: Git, listed: dict[str, str], base: str) -> Floors:
    """Every ref of `listed` under `base` whose name is a prefix (`declare.PREFIX`), read as a floor: held when its
    commit is a floor commit (`read_floor`) whose `prefix` file names that prefix, else unread (ADR-13.2). The one
    reading of the floor refs, by every command that reads them."""
    held: dict[str, Floor] = {}
    unread: dict[str, str] = {}
    for name, oid in sorted(listed.items()):
        named = name[len(base):]
        if not name.startswith(base) or not _PREFIX.fullmatch(named):
            continue
        floor = read_floor(git, oid)
        if floor is not None and floor.prefix == named:
            held[named] = floor
        else:
            unread[named] = oid
    return Floors(held, unread)


def floor_notices(floors: Floors, written: Iterable[str] = ()) -> dict[str, list[dict[str, str]]]:
    """The `floor_notices` field of an answer (ADR-13.2): `Floors.notices`, absent when there is none, so that an
    answer read with no such ref is the one read without it."""
    notices = floors.notices(written)
    return {"floor_notices": notices} if notices else {}


def unread_record(ref: str, commit: str) -> TesseraError:
    """The refusal of publishing what Local mode recorded where `ref`, the clone's own or the remote's, holds at `commit` neither
    a floor nor a clear's witness."""
    if ref != CLEARED_REF:
        return unread_floor_refusal(ref[len(FLOOR_PREFIX):], commit)
    return fail("E-ALLOC-REGRESSION", ref, "the ref does not hold the witness of a clear", "a witness commit", commit,
                f"restore {ref} to the last witness commit, by a push")


def unread_floor_refusal(prefix: str, commit: str) -> TesseraError:
    """`E-ALLOC-REGRESSION` at `refs/tessera/floor/<prefix>`, which holds `commit`, no floor commit of `prefix`
    (ADR-13.2): the refusal of every command that writes under `prefix`."""
    ref = floor_ref(prefix)
    return fail("E-ALLOC-REGRESSION", ref, "the floor ref does not hold a floor commit",
                f"a floor commit whose `prefix` file names {prefix}", commit,
                f"restore {ref} to the last floor commit of its prefix, by a push")


@dataclass(frozen=True)
class Cleared:
    """The witness of the clears (ADR-13): every ref a clear deleted, with its head, carried by every later witness
    commit, the horizon in force at the last clear, None when none was declared, and for each prefix a cleared Ledger
    recorded, the greatest counter it reached and the Default branch commit the clear that recorded it read
    (ADR-13.2), carried by every later witness, a later clear's line replacing it."""

    commit: str
    deleted: tuple[tuple[str, str], ...]
    start: str | None
    counters: tuple[tuple[str, int, str], ...] = ()

    def holds(self, other: "Cleared") -> bool:
        """Whether this witness records every deleted head that `other` does."""
        return set(other.deleted) <= set(self.deleted)

    def joined(self, git: Git, other: "Cleared") -> BuiltCommit:
        """The witness after this one that records the deleted heads of both, the newer start, and for each prefix the greater
        counter with the newer commit (ADR-13.2). A commit this clone lacks is on no default branch it fetched, so no horizon
        passes it: it stands, with this one's."""
        def newer(mine: str, its: str) -> str:
            return its if git.has_commit(mine) and git.has_commit(its) and descends(git, its, mine) else mine

        lines = {line[0]: line for line in other.counters}
        for prefix, counter, read in self.counters:
            _, reached, its = lines.get(prefix, (prefix, counter, read))
            lines[prefix] = prefix, max(counter, reached), newer(read, its)
        start = newer(self.start, other.start) if self.start and other.start else self.start or other.start
        return build_cleared(git, (*self.deleted, *other.deleted), start, self.commit, tuple(lines.values()))

    def records(self, ref: str, head: str) -> bool:
        return (ref, head) in self.deleted

    def counter(self, prefix: str) -> tuple[int, str] | None:
        """The counter the witness records for `prefix` and the commit the clear that recorded it read, None when it
        records none."""
        return next(((counter, read) for named, counter, read in self.counters if named == prefix), None)

    def in_force(self, prefix: str, behind: Callable[[str], bool]) -> int | None:
        """The counter recorded for `prefix` as the horizon reads it (ADR-13.2, RUL-158): None when there is none, or when
        `behind` says that the commit its clear read lies at or behind the horizon."""
        line = self.counter(prefix)
        return None if line is None or behind(line[1]) else line[0]


def build_cleared(git: Git, deleted: tuple[tuple[str, str], ...], start: str | None, parent: str | None,
                  counters: tuple[tuple[str, int, str], ...] = ()) -> BuiltCommit:
    """A witness commit, the child of `parent` after an earlier clear: its `cleared` file lists each deleted ref and its
    head, in byte order of the ref, its `start` file the horizon in force, present only when one is declared, and its
    `counters` file each prefix's line, `<PREFIX>\\t<counter>\\t<commit>`, in byte order of the prefix, present only
    when it records one (ADR-13.2). Byte-deterministic."""
    files = {"cleared": "".join(f"{ref}\t{head}\n" for ref, head in sorted(set(deleted))).encode("utf-8", "surrogateescape")}
    if start is not None:
        files["start"] = f"{start}\n".encode("ascii")
    if counters:
        files["counters"] = "".join(f"{prefix}\t{counter}\t{read}\n" for prefix, counter, read in
                                    sorted(counters, key=lambda line: line[0].encode("utf-8"))).encode("utf-8")
    return _build(git, files, (parent,) if parent else (), "Clear Tessera\n")


def merged_counters(earlier: Cleared | None, recorded: dict[str, int], read: str) -> tuple[tuple[str, int, str], ...]:
    """The `counters` lines of a new witness (ADR-13.2): each line of `earlier` carried, and each prefix of `recorded`
    rewritten with the commit `read` and a counter that never decreases below the line it replaces."""
    lines = {prefix: (counter, commit) for prefix, counter, commit in (earlier.counters if earlier is not None else ())}
    for prefix, counter in recorded.items():
        kept = lines.get(prefix, (0, read))[0]
        lines[prefix] = (max(kept, counter), read)
    return tuple((prefix, counter, commit) for prefix, (counter, commit) in lines.items())


@_or_none
def read_cleared(git: Git, commit: str) -> Cleared | None:
    """The witness at `commit`, or None when `commit` is not a witness commit: a malformed line of its `cleared`,
    `start` or `counters` file makes it none."""
    specs = [f"{commit}:cleared", f"{commit}:start", f"{commit}:counters"]
    found = git.read_objects(specs)
    listed, start, counted = (found[spec] for spec in specs)
    if listed is None:
        return None
    deleted = []
    for line in named_lines(listed[1]):
        ref, tab, head = line.partition("\t")
        if not tab or not ref.startswith("refs/tessera/") or not _COMMIT.fullmatch(head):
            return None
        deleted.append((ref, head))
    text = start[1].decode("ascii", "replace").rstrip("\n") if start is not None else None
    if text is not None and not _COMMIT.fullmatch(text):
        return None
    counters = []
    for line in (counted[1].decode("utf-8", "replace").splitlines() if counted is not None else ()):
        fields = line.split("\t")
        number = number_of(fields[1]) if len(fields) == 3 else None
        if number is None or not _PREFIX.fullmatch(fields[0]) or not _COMMIT.fullmatch(fields[2]):
            return None
        counters.append((fields[0], number, fields[2]))
    return Cleared(commit, tuple(deleted), text, tuple(counters))


def cleared_at(git: Git, remote: str) -> Cleared | None:
    """The witness as this clone last saw it (`cleared_ref`), None when it holds none or the ref holds no witness."""
    commit = git.resolve(cleared_ref(remote))
    return read_cleared(git, commit) if commit is not None else None


def held_heads(git: Git, heads: list[str]) -> list[str]:
    """Those of `heads`, which a floor or the clear's witness lists as deleted, that this clone holds: it may have pruned
    any of them."""
    held = git.stored([f"{head}^{{commit}}" for head in heads])
    return [head for head in heads if f"{head}^{{commit}}" in held]


def deleted_heads(key: str, floors: Iterable[Floor], cleared: Cleared | None) -> list[str]:
    """Every head of the Ledger `key` that a purge recorded by one of `floors`, or the clear's witness, lists as deleted."""
    return [*(head for floor in floors for registry, head, _, _ in floor.purged if registry == key),
            *(head for name, head in (cleared.deleted if cleared is not None else ()) if name == ledger_ref(key))]


def fetched_counters(git: Git, listed: dict[str, str], prefix: str, behind: Callable[[str], bool]) -> list[int]:
    """The counters that the floors of `prefix` and the witnesses in this clone's view of each remote record, of the refs
    `listed`, as the horizon reads them: what a clone in Local mode counts from beside its own (ADR-13.2)."""
    out: list[int] = []
    for name, commit in listed.items():
        if name.startswith(FETCHED_FLOOR_PREFIX) and name.endswith(f"/{prefix}"):
            floor = read_floor(git, commit)
            floor = floor.in_force(behind) if floor is not None and floor.prefix == prefix else None
            out += [floor.counter] if floor is not None else []
        elif name.startswith(FETCHED_CLEARED_PREFIX):
            cleared = read_cleared(git, commit)
            counter = cleared.in_force(prefix, behind) if cleared is not None else None
            out += [counter] if counter is not None else []
    return out


def cleared_start(git: Git, remote: str) -> str | None:
    """The horizon the witness records, as this clone last saw it (ADR-6.2: a source of the current horizon, and where
    a reinstall starts); None when there is no witness, or the last clear ran with no horizon declared."""
    cleared = cleared_at(git, remote)
    return cleared.start if cleared is not None else None


def retired(row: Row) -> Row:
    return replace(row, state=RETIRED)
