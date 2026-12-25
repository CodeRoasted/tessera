"""Drafted acts (ADR-34.2.9, RUL-180): an act that ends or rebinds what a citation means, written as a line of the
Moves file rather than to the Ledger, and read as made in every tree that holds it.

A draft is a fork of the Ledgers held in the tree: the shared heads with the tree's lines applied over them. Each line
names the generation of its Entry or name it was written against, the count of the acts the Ledger recorded on it
(`LedgerHead.acts_of`), the tree's own lines applied. Read over the shared heads (`apply`), in the order of the file:

- a line **applies** while the generation of its Entry or name, the lines before it applied, is the line's, and its
  act can be made there (`_transition`): the Entry or the name then reads as the act leaves it, and its generation is
  one more, or more for an act the Ledger records as several (a retired global entry's names, a name a retirement
  returns to the state it was restored from);
- below the Ledger's generation, a line is **inert** when an act the Ledger recorded at that generation is the line's:
  it was recorded, or another clone made the same act; a reset that joined histories which differ on the Entry or
  the name records every act of each at a generation, then the join, a generation no line states (ADR-34.2.4);
- any other line is **contradicted**, `E-DRAFT-CONFLICT`, located at its line; two lines of one Entry or name and one
  generation the Ledger has not reached, that state two acts, are `E-MOVES-CONFLICT`, and neither is read.

An Entry of a Temporary registry ends by its removal, never by a retirement (ADR-16.2): a line that retires one the
tree reads removed, by a removal on the Default branch's first-parent history or by the tree's own deletion of its row
or file, is contradicted in every tree that reads it removed, so the staged tree that deletes the row refuses the line
its Default branch would refuse once it lands, and `tessr sync` never records it (`Reading.removed`).

A relink names no generation, and is read as built (`moves.py`). What a tree reads is a function of its lines, the
shared heads, the tree's own removals and the Default branch's commit (`landed`, the names it declares, which decide
the state a returned name's retirement leaves it in, ADR-34.2.3); nothing here writes. `tessr sync` records the lines the Default branch's
tree holds that apply, in their order, one Ledger commit per Registry (`Overlay.recorded`)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from ..config.config import DesiredState, GlobalRegistry, Registry
from ..documents.address import parse as parse_address
from ..foundation.errors import Diagnostic
from ..foundation.gitio import Git
from ..foundation.wire import FETCH_NEXT, above_view
from . import ledger
from . import moves as movesfile
from .ledger import ACTIVE, RELEASED, REMOVED, RETIRED, LedgerHead, NameBinding, Recorded

ENTRY_KINDS = (movesfile.RETIRE, movesfile.RESTORE)
NAME_KINDS = (movesfile.RETIRE_NAME, movesfile.RELEASE_NAME, movesfile.RESTORE_NAME)


@dataclass(frozen=True)
class Drafted:
    """One line of a drafted act: the Moves file's line, its kind, its key (an Entry's id, as declared, or a name), the
    generation it was written against, the successor it names (an address or a name, empty when none) and, for a
    retirement, its reason."""

    line: movesfile.Line
    kind: str
    key: str
    generation: int
    successor: str = ""
    reason: str = ""

    @property
    def scope(self) -> str:
        return "entry" if self.kind in ENTRY_KINDS else "name"

    @property
    def act(self) -> tuple[str, str]:
        """What the line states, as the Ledger's `acts` file records it: its kind and its successor."""
        return self.kind, self.successor

    @property
    def text(self) -> str:
        return line_text(self.kind, self.key, self.generation, self.successor, self.reason).rstrip("\n")


def line_text(kind: str, key: str, generation: int, successor: str = "", reason: str = "") -> str:
    """The Moves file's line of a drafted act (ADR-34.2.9): `<kind>\\t<key>\\t<generation>`, then the successor, then a
    retirement's reason, escaped; a reason with no successor leaves the successor's field empty."""
    tail = (f"\t{successor}" if successor or reason else "") + (f"\t{movesfile.escape(reason)}" if reason else "")
    return f"{kind}\t{key}\t{generation}{tail}\n"


def lines_of(moves: movesfile.Moves) -> list[Drafted]:
    """Each line of a drafted act of a known shape, in file order."""
    out = []
    for line in moves.lines:
        if line.kind not in movesfile.DRAFTED or line.fields is None:
            continue
        fields = line.fields
        out.append(Drafted(line, line.kind, fields[0], int(fields[1]), fields[2] if len(fields) > 2 else "",
                           movesfile.unescape(fields[3]) if len(fields) > 3 else ""))
    return out


@dataclass
class Overlay:
    """A tree's drafted acts applied over the shared heads (`apply`): the heads as the tree reads them; each line
    applied, in the order applied, with its Registry's key and the `op` lines the Ledger would record for it; each
    line inert; each line contradicted, with why and its `next:`; each line of an `E-MOVES-CONFLICT` with the lines it conflicts with;
    each line naming no Entry or name the Ledger holds; and, by contradicted line, the id that it or its successor
    names above the counter of its Registry's head, with that Registry's key and counter (`above`)."""

    heads: dict[str, LedgerHead | None]
    applied: list[tuple[Drafted, str, str, tuple[Recorded, ...]]] = field(default_factory=list)
    inert: list[Drafted] = field(default_factory=list)
    contradicted: list[tuple[Drafted, str, str]] = field(default_factory=list)
    conflicts: list[tuple[Drafted, list[Drafted]]] = field(default_factory=list)
    unknown: list[Drafted] = field(default_factory=list)
    above: dict[Drafted, tuple[str, str, int]] = field(default_factory=dict)

    def recorded(self, key: str) -> tuple[str, tuple[Recorded, ...]]:
        """The `op` and the acts of the one Ledger commit that records, in `key`'s Registry, every line applied to it,
        in the order applied."""
        return ("".join(op for _, registry, op, _ in self.applied if registry == key),
                tuple(act for _, registry, _, acts in self.applied if registry == key for act in acts))

    def refused(self, key_of: Callable[[Drafted], str | None]) -> set[str]:
        """The Registries a finding of these lines stands in, by `key_of`, the Registry of a line: `tessr sync`
        records nothing in them (AC-456)."""
        lines = [*(line for line, _, _ in self.contradicted), *(line for line, _ in self.conflicts), *self.unknown]
        return {key for line in lines if (key := key_of(line)) is not None}

    def errors(self, fetched: bool = True) -> list[Diagnostic]:
        """`E-DRAFT-CONFLICT` at each line contradicted (before a fetch of the ledgers, one whose number is above their
        view is said to be so, never to be never allocated, its `next:` the fetch, then the check again), `E-MOVES-CONFLICT` at each line of a conflict, and
        `E-MOVES-LINE` at each line naming nothing the Ledger holds, in file order."""
        out: list[tuple[int, Diagnostic]] = []
        for line, why, remedy in self.contradicted:
            if not fetched and line in self.above:
                entry_id, key, counter = self.above[line]
                out.append((line.line.number, Diagnostic(
                    "E-DRAFT-CONFLICT", movesfile.located(line.line.number),
                    f"this drafted act of {_named(line)} is not read: {entry_id} is above this clone's view of the {key} "
                    f"ledger, at counter {counter}, so it may have been granted since the last fetch",
                    f"an id of the {key} ledger as last fetched", f"{entry_id} {above_view(counter)}",
                    f"{FETCH_NEXT} && tessr check --fetched", path=movesfile.MOVES_FILE)))
                continue
            out.append((line.line.number, Diagnostic(
                "E-DRAFT-CONFLICT", movesfile.located(line.line.number),
                f"the Ledger contradicts this drafted act of {_named(line)}, so it is not read: {why}",
                f"a {line.kind} the Ledger's acts on {_named(line)} leave to be made at generation {line.generation}",
                f"{line.text.replace(chr(9), ' ')} at line {line.line.number}", remedy, path=movesfile.MOVES_FILE)))
        for line, others in self.conflicts:
            numbers = movesfile.named([other.line.number for other in others])
            out.append((line.line.number, Diagnostic(
                "E-MOVES-CONFLICT", movesfile.located(line.line.number),
                f"{_named(line)} is given two acts at generation {line.generation} by two lines, so neither is read",
                "one act per generation", f"{_act_text(line)} here, another at line {numbers}",
                f"keep the one line that says what becomes of {_named(line)}: {movesfile.MOVES_NEXT}",
                path=movesfile.MOVES_FILE)))
        for line in self.unknown:
            out.append((line.line.number, Diagnostic(
                "E-MOVES-LINE", movesfile.located(line.line.number),
                f"the {line.kind} line names no {'Entry' if line.scope == 'entry' else 'name'} the Ledger holds",
                f"{'an Entry the Ledger granted' if line.scope == 'entry' else 'a name the Ledger binds'}", line.key,
                movesfile.MOVES_NEXT, path=movesfile.MOVES_FILE)))
        return [diagnostic for _, diagnostic in sorted(out, key=lambda pair: pair[0])]


DRAFT_NEXT = (f"edit the line to the act you mean at the generation the Ledger now records, or delete it, in "
              f"{movesfile.MOVES_FILE}; to read the Entry or the name as the Ledger records it: tessr status")
REMOVED_NEXT = (f"delete the line in {movesfile.MOVES_FILE}: deleting its row or file ends an Entry of a temporary "
                f"registry, and a removed Entry needs no retire")


@dataclass(frozen=True)
class Refusal:
    """Why a line's act cannot be made where it is read, with the `next:` its `E-DRAFT-CONFLICT` prints when that
    differs from `DRAFT_NEXT`: a retirement of an Entry its Temporary registry removed, which no edit of the line
    makes; and, for an id that its Registry's head holds no row of, that id (`unheld`)."""

    why: str
    remedy: str
    unheld: str = ""


def _never(entry_id: str, whose: str = "") -> Refusal:
    """Why no act is made on `entry_id`, or with it as a successor, when its Registry's head holds no row of it."""
    return Refusal(f"{whose}{entry_id} was never allocated", DRAFT_NEXT, entry_id)


def _named(line: Drafted) -> str:
    return line.key if line.scope == "entry" else f'"{line.key}"'


def _act_text(line: Drafted) -> str:
    return line.kind + (f" by {line.successor}" if line.successor else "")


class Reading:
    """What a tree's lines are applied against (`apply`): the Desired state's Registries, the Global registry, and
    `landed()`, the names the Default branch's tree declares, read only when a name's line needs it; `retired_names`
    reads, for a global entry the Ledger retired, the names its last retirement retired (`restoring.of_entry`);
    `removed(registry, head, number)`, whether the Entry `number` of a Temporary registry, active in `head`, is removed
    where the lines are read: its removal on the Default branch's first-parent history, final in every tree, or the
    read tree's deletion of its row or file (ADR-16.2), read only when a retirement's line names such an Entry."""

    def __init__(self, registries: dict[str, Registry], names: GlobalRegistry | None,
                 landed: Callable[[], frozenset[str]], retired_names: Callable[[LedgerHead, int], list[str]],
                 removed: Callable[[Registry, LedgerHead, int], bool]):
        self.registries = registries
        self.names = names
        self._landed = landed
        self._landed_read: frozenset[str] | None = None
        self.retired_names = retired_names
        self.removed = removed

    def landed(self) -> frozenset[str]:
        if self._landed_read is None:
            self._landed_read = self._landed()
        return self._landed_read

    def owner(self, entry_id: str) -> tuple[Registry | GlobalRegistry, int] | None:
        """The Registry of `entry_id` and its number, None when no declared Registry holds its prefix."""
        parsed = parse_address(entry_id)
        if parsed is None or parsed.segments:
            return None
        if self.names is not None and parsed.prefix == self.names.prefix:
            return self.names, parsed.number
        return next(((registry, parsed.number) for registry in self.registries.values()
                     if registry.prefix == parsed.prefix), None)

    def key_of(self, line: Drafted) -> str | None:
        if line.scope == "name":
            return self.names.key if self.names is not None else None
        owned = self.owner(line.key)
        return owned[0].key if owned is not None else None


def generation(head: LedgerHead | None, scope: str, key: str) -> int:
    """The generation of the Entry numbered `key` (`scope` `entry`) or of the name `key`, in `head`."""
    return len(head.acts_of(scope, key)) if head is not None else 0


def apply(heads: dict[str, LedgerHead | None], moves: movesfile.Moves, reading: Reading) -> Overlay:
    """The tree's drafted acts applied over `heads` (the module's rules): each line in file order, again after each
    line applied, until none applies; identical lines, and two lines stating one act at one generation, count once."""
    overlay = Overlay(dict(heads))
    lines = lines_of(moves)
    if not lines:
        return overlay
    recorded = dict(heads)
    seen: dict[tuple[str, str, int, tuple[str, str]], Drafted] = {}
    pending: list[Drafted] = []
    for line in lines:
        known = _key(line, reading)
        if known is None:
            overlay.unknown.append(line)
            continue
        same = (line.scope, line.key, line.generation, line.act)
        if same in seen:
            continue
        seen[same] = line
        pending.append(line)
    clashing = _conflicts(pending, recorded, reading)
    overlay.conflicts = [(line, clashing[line]) for line in pending if line in clashing]
    pending = [line for line in pending if line not in clashing]
    subjects = [(key, line.scope, str(number) if line.scope == "entry" else line.key)
                for line in pending for key, number in [_key(line, reading)]]
    now = {subject: generation(recorded.get(subject[0]), *subject[1:]) for subject in dict.fromkeys(subjects)}
    due: dict[tuple[tuple[str, str, str], int], int] = {}
    for at, (line, subject) in enumerate(zip(pending, subjects)):
        due.setdefault((subject, line.generation), at)
    held = {(key, *subject) for key, head in recorded.items() if head is not None
            for subject in (*(("entry", str(row.number)) for row in head.rows), *(("name", bound.name) for bound in head.names))}
    # The one line of each Entry or name that its generation has reached, by place in the file: no act adds an Entry, so
    # these are never more than what the Ledger holds and the names the lines bind, however many lines there are.
    ready = sorted(due[subject, at] for subject, at in now.items() if subject in held and (subject, at) in due)
    reasons: dict[Drafted, str | Refusal] = {}
    applied: set[int] = set()
    progressed = True
    while progressed:
        progressed = False
        for at in ready:
            line, key = pending[at], subjects[at][0]
            made = _transition(line, _key(line, reading)[1], overlay.heads.get(key), overlay.heads, reading)
            if isinstance(made, (str, Refusal)):
                reasons[line] = made
                continue
            overlay.heads[key], op, acts = made
            overlay.applied.append((line, key, op, acts))
            applied.add(at)
            touched = [(key, act.scope, act.key) for act in acts]
            if line.kind == movesfile.RETIRE_NAME and line.successor:
                held.add((key, "name", line.successor))
                touched.append((key, "name", line.successor))
            gone = {due.get((subject, now.get(subject, 0))) for subject in touched}
            for act in acts:
                now[key, act.scope, act.key] = now.get((key, act.scope, act.key), 0) + 1
            reached = {due.get((subject, now.get(subject, 0))) for subject in touched if subject in held}
            ready = sorted(({*ready} - gone | reached) - {None})
            progressed = True
            break
    for at, line in enumerate(pending):
        if at in applied:
            continue
        key, _, subject = subjects[at]
        number = _key(line, reading)[1]
        if subjects[at] not in held:
            reasons[line] = _transition(line, number, overlay.heads.get(key), overlay.heads, reading)
        acts = recorded[key].acts_of(line.scope, subject) if recorded.get(key) is not None else []
        if line.generation < len(acts) and line.act in acts[line.generation]:
            overlay.inert.append(line)
            continue
        reached_now = now[key, line.scope, subject]
        remedy = DRAFT_NEXT
        head = overlay.heads.get(key)
        unheld = line.scope == "entry" and head is not None and head.row(number) is None
        if unheld:
            reasons[line] = _never(line.key)
        if line.generation < len(acts):
            why = _recorded_text(acts[line.generation], line.generation)
        elif unheld or line.generation == reached_now and line in reasons:
            why = reasons[line]
            if isinstance(why, Refusal):
                if why.unheld:
                    owner, above = reading.owner(why.unheld)
                    read = overlay.heads[owner.key]
                    if not read.projected and above > read.counter:
                        overlay.above[line] = (why.unheld, owner.key, read.counter)
                why, remedy = why.why, why.remedy
        else:
            why = f"{_named(line)} is at generation {reached_now}, and the line was written against {line.generation}"
        overlay.contradicted.append((line, why, remedy))
    return overlay


def _recorded_text(acts: ledger.Generation, at: int) -> str:
    """What the Ledger recorded at the generation `at` of a line it contradicts: its act, the acts of the histories a
    reset joined there, or the join itself (ADR-34.2.4)."""
    if not acts:
        return f"a reset joined histories that differ at generation {at}, and no line states a join"
    stated = " or ".join(sorted(kind + (f" by {successor}" if successor else "") for kind, successor in acts))
    return f"the Ledger recorded {stated} at generation {at}"


def _key(line: Drafted, reading: Reading) -> tuple[str, int | None] | None:
    """The Registry key of `line` and, for an Entry's line, its number; None when no declared Registry holds it."""
    if line.scope == "name":
        return (reading.names.key, None) if reading.names is not None else None
    owned = reading.owner(line.key)
    return (owned[0].key, owned[1]) if owned is not None else None


def _conflicts(pending: list[Drafted], heads: dict[str, LedgerHead | None], reading: Reading
               ) -> dict[Drafted, list[Drafted]]:
    """Each line that another line of the same Entry or name and the same generation, not yet recorded by the Ledger,
    gives another act, with those lines (`E-MOVES-CONFLICT`): a generation the Ledger recorded settles which line is
    right, each then inert or contradicted."""
    out: dict[Drafted, list[Drafted]] = {}
    apart = movesfile.Apart[Drafted]()
    for line in pending:
        apart.add((line.scope, line.key, line.generation), line.act, line)
    for line in pending:
        key, number = _key(line, reading)
        subject = str(number) if line.scope == "entry" else line.key
        if line.generation < generation(heads.get(key), line.scope, subject):
            continue
        others = apart.of((line.scope, line.key, line.generation), line.act)
        if others:
            out[line] = others
    return out


def _transition(line: Drafted, number: int | None, head: LedgerHead | None, heads: dict[str, LedgerHead | None],
                reading: Reading) -> tuple[LedgerHead, str, tuple[Recorded, ...]] | str | Refusal:
    """The head once `line`'s act is made on `head`, with its `op` lines and the acts it records; or why it cannot be
    made there, the act the command that drafted it would refuse."""
    if head is None:
        return "its Registry has no Ledger"
    if line.kind == movesfile.RETIRE:
        return _retire(line, number, head, heads, reading)
    if line.kind == movesfile.RESTORE:
        return _restore_entry(line, number, head, reading)
    bound = head.binding(line.key)
    if bound is None:
        return f'no Ledger row binds "{line.key}"'
    if line.kind == movesfile.RETIRE_NAME:
        return _retire_name(line, bound, head, reading)
    if line.kind == movesfile.RELEASE_NAME:
        if bound.state != RETIRED:
            return f'"{line.key}" is {bound.state}, and only a retired name is released'
        names = ledger.with_names(head.names, [replace(bound, state=RELEASED, restored_from="")])
        return _made(head, ledger.release_name_op(bound.number, line.key), names=names)
    if bound.state == ACTIVE:
        return f'"{line.key}" is active: nothing to restore'
    row = head.row(bound.number)
    returning = row is not None and row.state == RETIRED
    rows = ledger.with_rows(head, [replace(row, state=ACTIVE)]) if returning else None
    superseded = ledger.without_successor(head.superseded, bound.number) if returning else None
    was = "" if line.key in reading.landed() else bound.state
    names = ledger.with_names(head.names, [NameBinding(line.key, bound.number, ACTIVE, "", was)])
    op = (ledger.restore_op(bound.number) if returning else "") + ledger.restore_name_op(bound.number, [line.key])
    return _made(head, op, rows=rows, superseded=superseded, names=names)


def _made(head: LedgerHead, op: str, rows: list[ledger.Row] | None = None, superseded: ledger.Superseded | None = None,
          names: tuple[NameBinding, ...] | None = None, acts: tuple[Recorded, ...] | None = None
          ) -> tuple[LedgerHead, str, tuple[Recorded, ...]]:
    """The head once an act is made, its `op` and the acts it records: `acts`, or those its `op` records."""
    superseded = head.superseded if superseded is None else superseded
    names = head.names if names is None else names
    acts = tuple(ledger.recorded_acts(op, superseded, names)) if acts is None else acts
    return (replace(head, rows=tuple(rows) if rows is not None else head.rows, superseded=superseded, names=names,
                    acts=(*head.acts, *acts)), op, acts)


def _retire(line: Drafted, number: int, head: LedgerHead, heads: dict[str, LedgerHead | None],
            reading: Reading) -> tuple[LedgerHead, str, tuple[Recorded, ...]] | str | Refusal:
    """A retirement of the Entry `number`, or the correction of its successor: refused where the Entry was
    never granted, is removed from its Temporary registry (`Reading.removed`), is not active and names no new
    successor, or where the successor is retired or removed."""
    row = head.row(number)
    if row is None:
        return _never(line.key)
    registry = reading.owner(line.key)[0]
    if row.state == REMOVED or (row.state == ACTIVE and isinstance(registry, Registry) and registry.is_temporary
                                and reading.removed(registry, head, number)):
        return Refusal(f"{line.key} is removed", REMOVED_NEXT)
    if line.successor:
        ended = _ended_successor(line.successor, heads, reading)
        if ended is not None:
            return ended
    if row.state == RETIRED and line.successor and line.successor != head.successor(number):
        return _made(head, ledger.supersede_op(number, line.successor),
                     superseded=ledger.with_successor(head.superseded, number, line.successor))
    if row.state != ACTIVE:
        return f"{line.key} is {row.state}" + (f", succeeded by {head.successor(number)}"
                                               if head.successor(number) else "")
    op = f"retire {number}" + (f" {line.reason}" if line.reason else "") + "\n"
    names = None
    acts = [Recorded(ledger.RETIRE_ACT, str(number), line.successor)]
    if reading.names is not None and head.registry == reading.names.key:
        changed, names_op, names_acts = retired_with(head, number, reading.landed())
        op += names_op
        acts += names_acts
        names = ledger.with_names(head.names, changed)
    superseded = None
    if line.successor:
        op += ledger.supersede_op(number, line.successor)
        superseded = ledger.with_successor(head.superseded, number, line.successor)
    made, op, acts = _made(head, op, rows=ledger.with_rows(head, [ledger.retired(row)]), superseded=superseded,
                           names=names, acts=tuple(acts))
    return replace(made, drafted_reasons=(*head.drafted_reasons, (number, line.reason))), op, acts


def retired_with(head: LedgerHead, number: int, landed: frozenset[str]
                 ) -> tuple[list[NameBinding], str, list[Recorded]]:
    """What a global entry's retirement does to its active names (ADR-23.2.4, ADR-34.2.3): each retired, or returned
    to the state a restore that never landed returned it from (`ended_state`), with its `op` lines, `retire-name` then a
    `release-name` for one so returned released, and one act each, its retirement: a name returned released by a
    retirement was released by no act of its own."""
    active = [bound for bound in head.names if bound.number == number and bound.state == ACTIVE]
    changed = [NameBinding(bound.name, number, ended_state(bound, landed)) for bound in active]
    op = ledger.retire_name_op(number, [bound.name for bound in active]) + "".join(
        ledger.release_name_op(number, bound.name) for bound in changed if bound.state == RELEASED)
    return changed, op, [Recorded(ledger.RETIRE_NAME_ACT, bound.name) for bound in active]


def _ended_successor(address: str, heads: dict[str, LedgerHead | None], reading: Reading) -> str | Refusal | None:
    """Why the successor `address` cannot succeed, read in the heads as the lines leave them: its Entry retired,
    removed, or never granted; None when it can."""
    parsed = parse_address(address)
    owned = reading.owner(parsed.entry_id) if parsed is not None else None
    if owned is None:
        return None
    head = heads.get(owned[0].key)
    row = head.row(owned[1]) if head is not None else None
    if head is not None and row is None:
        return _never(parsed.entry_id, "its successor ")
    if row is None:
        return f"its successor {address} is of a Registry with no Ledger"
    if row.state != ACTIVE:
        return f"its successor {parsed.entry_id} is {row.state}"
    if isinstance(owned[0], Registry) and owned[0].is_temporary and reading.removed(owned[0], head, owned[1]):
        return f"its successor {parsed.entry_id} is {REMOVED}"
    return None


def names_retired_with(head: LedgerHead, number: int) -> list[str] | None:
    """The names the last retirement of the global entry `number` retired, read from the head's acts: the
    `retire-name` acts recorded with that retirement, which follow its `retire` act; None when the acts record no
    retirement of it, one made before the Ledger kept its acts, which its commit's `op` alone records."""
    acts = head.acts
    last = next((index for index in range(len(acts) - 1, -1, -1)
                 if acts[index].kind == ledger.RETIRE_ACT and acts[index].key == str(number)), None)
    if last is None:
        return None
    out = []
    for act in acts[last + 1:]:
        if act.kind == ledger.RELEASE_NAME_ACT:
            continue
        if act.kind != ledger.RETIRE_NAME_ACT or (bound := head.binding(act.key)) is None or bound.number != number:
            break
        out.append(act.key)
    return out


def retired_names(git: Git) -> Callable[[LedgerHead, int], list[str]]:
    """The names the last retirement of a global entry retired (`names_retired_with`), read from the `op` of the
    newest commit of the head's chain that retires it where the acts record no retirement of it."""
    def read(head: LedgerHead, number: int) -> list[str]:
        found = names_retired_with(head, number)
        if found is not None:
            return found
        retiring = f"retire {number}"
        act = ledger.last_act(git, head.commit, lambda line: line == retiring or line.startswith(retiring + " "))
        named = f"retire-name {number} "
        return [line[len(named):] for line in (act.op if act is not None else ()) if line.startswith(named)]
    return read


def reading_of(git: Git, state: DesiredState, landed: Callable[[], frozenset[str]],
               removed: Callable[[Registry, LedgerHead, int], bool]) -> Reading:
    """The `Reading` of a tree judged under `state`: `landed`, the names its Default branch's tree declares, and
    `removed`, the tree's reading of a temporary Entry's removal."""
    return Reading(state.registries, state.names, landed, retired_names(git), removed)


def ended_state(bound: NameBinding, landed: frozenset[str]) -> str:
    """The state a retirement leaves an active name in (ADR-34.2.3): retired; or, for a name a restore returned that
    the Default branch's tree does not declare, the state it was restored from."""
    return bound.restored_from if bound.restored_from and bound.name not in landed else RETIRED


def _retire_name(line: Drafted, bound: NameBinding, head: LedgerHead, reading: Reading
                 ) -> tuple[LedgerHead, str, tuple[Recorded, ...]] | str:
    """A name's retirement (ADR-23.2.4): refused where the name is not active, where its successor is not an active
    name of its Entry, or where its Entry would keep no active name. A successor no Ledger row binds is the rename a
    drafting tree drafts (ADR-34.2.9): read as bound to the Entry, by the `bind` its validation writes."""
    if bound.state != ACTIVE:
        return f'"{line.key}" is {bound.state}'
    unbound = bool(line.successor) and head.binding(line.successor) is None
    if line.successor and not unbound:
        successor = head.binding(line.successor)
        if successor.number != bound.number or successor.state != ACTIVE:
            return f'its successor "{line.successor}" is {successor.state}' + (
                "" if successor.number == bound.number else " and bound to another Entry")
    named = (ledger.with_names(head.names, [NameBinding(line.successor, bound.number, ACTIVE)]) if unbound
             else head.names)
    active = [other.name for other in named if other.number == bound.number and other.state == ACTIVE]
    if active == [line.key]:
        return f'"{line.key}" is the one active name of its Entry'
    ended = ended_state(bound, reading.landed())
    op = (ledger.bind_op(bound.number, [line.successor]) if unbound else "") + ledger.retire_name_op(
        bound.number, [line.key]) + (ledger.release_name_op(bound.number, line.key) if ended == RELEASED else "")
    names = ledger.with_names(named, [NameBinding(line.key, bound.number, ended, line.successor)])
    return _made(head, op, names=names, acts=(Recorded(ledger.RETIRE_NAME_ACT, line.key, line.successor),))


def _restore_entry(line: Drafted, number: int, head: LedgerHead, reading: Reading
                   ) -> tuple[LedgerHead, str, tuple[Recorded, ...]] | str | Refusal:
    """A restore of the retired Entry `number` (ADR-34.2.3): active again, its successor removed; a global entry with
    each name its last retirement retired that is retired still. Refused where the Entry is not retired, or is a
    global entry whose retirement retired no name."""
    row = head.row(number)
    if row is None:
        return _never(line.key)
    if row.state != RETIRED:
        return f"{line.key} is {row.state}: nothing to restore"
    names = None
    op = ledger.restore_op(number)
    if reading.names is not None and head.registry == reading.names.key:
        retired = [name for name in reading.retired_names(head, number)
                   if (bound := head.binding(name)) is not None and bound.number == number and bound.state == RETIRED]
        if not retired:
            return f"{line.key} was retired with no name of its own"
        landed = reading.landed()
        names = ledger.with_names(head.names, [NameBinding(name, number, ACTIVE, "", "" if name in landed else RETIRED)
                                               for name in retired])
        op += ledger.restore_name_op(number, retired)
    return _made(head, op, rows=ledger.with_rows(head, [replace(row, state=ACTIVE)]),
                 superseded=ledger.without_successor(head.superseded, number), names=names)
