"""Where the baseline's tree held each Entry (ADR-21.2): its place there, whatever `tessr sync` has recorded since.

- **What dates a move.** No Ledger commit names the commit it read. The Default branch does: its first-parent steps
  after the baseline hold every arrival at a place since, and only those. The Ledger gives the order of the places one
  Entry had (`entries.recorded_relocations`).
- **The trace.** Each Entry is traced from the place the Ledger records last, back along the steps from the
  Desired state's commit to the baseline. A step that brought a file or row to that place moved the Entry there from
  the place recorded before it; else, for a file, from the one git proves it moved from. A place no step brought is
  where the Entry stood at the baseline.
- **What the clone must hold.** The steps from the Desired state's commit down to the baseline, which is never behind
  the horizon: every clone `check` judges holds them. What a name was used for before the baseline is never asked."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from ..config.config import REGISTRIES_FILE, Registry
from ..documents.rows import LOCATOR_MARK
from ..foundation.gitio import Git
from ..registries import history
from ..registries.entries import (PENDING, history_digest, history_gap, judge, keys_recorded, proven_path,
                                  recorded_relocations, version_keys)
from ..registries.index import DerivedIndex
from ..registries.ledger import VACATED, LedgerHead, Row, former_of
from ..registries.trees import CommitTree, RawRecord, parse_raw

ORIGINS = "origins"
"""The derived index's record of the entries a baseline's tree held at another place than a ledger head records
(`_origins`): the place by number, null for an Entry it did not hold."""


@dataclass
class _Trace:
    """One Entry on the way back: `places`, what the Ledger recorded for it, oldest first; `at`, the one reached;
    `place`, where it stands; `lost`, whether the tree reached holds nothing of it there, `arrived` when a later step
    brought it there from nowhere that step shows, else because it left unrecorded; `again`, whether it stands there only
    because a file or row stood there earlier."""

    number: int
    places: list[str]
    vacated: bool
    at: int
    place: str
    lost: bool = False
    arrived: bool = False
    again: bool = False

    @property
    def former(self) -> str | None:
        return self.places[self.at - 1] if self.at else None

    def back_to(self, place: str) -> None:
        self.place, self.lost, self.arrived, self.again = place, False, False, False
        at = [at for at, recorded in enumerate(self.places) if recorded == place]
        if at:
            self.at = max((before for before in at if before < self.at), default=at[0])


@dataclass(frozen=True)
class _Step:
    """One first-parent step of the Registry's places: those it emptied and those it filled, each with its blob (None
    for a row), and whether the tree before it held a place."""

    emptied: dict[str, str | None]
    filled: dict[str, str | None]
    held: Callable[[str], bool] = field(compare=False)


def recorded_at_baseline(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead | None, base: str,
                         coordinate: str, placed: Callable[[str], Registry]) -> LedgerHead | None:
    """`head` with each row at the place the tree of `base` held its Entry, `base` a first-parent commit of
    `coordinate`, the Desired state's commit; a row of an Entry that took its place only since is left out. `placed`
    gives the Registry where the configuration of a commit places it. `head` itself where it records no move, or where
    the clone lacks the history, whose judgement is refused elsewhere (`E-CHECK-SHALLOW`)."""
    if head is None or head.projected or not recorded_relocations(git, head.commit, index):
        return head
    if history_gap(git, coordinate, registry.horizon) is not None:
        return head
    key = {"base": base, "coordinate": coordinate, "head": head.commit, "registry": registry.key,
           "prefixes": [registry.prefix, *former_of(registry.prefix, head.prefixes, registry.inert)],
           "cut": history_digest(git)}
    found = index.get(ORIGINS, key)
    if found is None:
        found = _origins(git, index, registry, head, base, coordinate, placed)
        index.put(ORIGINS, key, found)
    rows = (replace(row, locator=found.get(str(row.number), row.locator)) for row in head.rows)
    return replace(head, rows=tuple(row for row in rows if row.locator is not None))


def _origins(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead, base: str, coordinate: str,
             placed: Callable[[str], Registry]) -> dict[str, str | None]:
    places: dict[int, list[str]] = {}
    for move in recorded_relocations(git, head.commit, index):
        places.setdefault(move.number, [move.source]).append(move.target)
    traces = [_Trace(row.number, recorded, row.state in VACATED, len(recorded) - 1, recorded[-1])
              for row in head.rows if row.locator for recorded in [places.get(row.number, [row.locator])]]
    placed_then = _reading(placed(base), registry, head)
    steps, tip, holds = _steps(git, registry, head, base, coordinate, placed)
    if any(trace.at and not tip(trace.place) for trace in traces):
        judged = judge(git, _reading(placed(coordinate), registry, head), head,
                       CommitTree(git, "default", coordinate), index)
        unlanded = {number for number, entry in judged.entries.items() if entry.state == PENDING}
        _behind(traces, unlanded, tip)
    for trace in traces:
        trace.lost = not tip(trace.place)
    forms = history.BlobForms(git)
    emptied: set[str] = set()
    for step in steps:
        emptied |= step.emptied.keys() - _back(traces, step, forms)
    standing = {trace.place for trace in traces if not trace.lost and not trace.again}
    others = tuple(Row(trace.number, "", trace.place, "") for trace in traces if not trace.lost and not trace.again)

    def then(place: str) -> str | None:
        """The place at the baseline of the file or row recorded at `place`, one a later step emptied for no other."""
        found: str | None = place
        if not holds(place):
            path = proven_path(git, placed_then, others, Row(0, "", place, ""), CommitTree(git, "baseline", base), index)
            found = None if path is None else placed_then.locator(path)
        return found if found in emptied and found not in standing else None

    contested = sorted((trace for trace in traces if trace.again or trace.lost and trace.arrived), key=_granted)
    for trace in traces if contested else ():
        if trace.lost and not trace.arrived and (left := then(trace.place)) is not None:
            trace.back_to(left)
            standing.add(left)
    unheld: set[int] = set()
    for trace in contested:
        former, found = trace.former, trace.place if trace.again else then(trace.place)
        if trace.lost and former is not None:
            found = found or then(former) or former
        if found is None or found in standing:
            unheld.add(trace.number)
            continue
        trace.back_to(found)
        standing.add(found)
    return {str(trace.number): None if trace.number in unheld else trace.place for trace in traces
            if trace.number in unheld or trace.place != trace.places[-1]}


def _granted(trace: _Trace) -> tuple[bool, int]:
    """The order entries that one place is recorded for held it in, where no step says: a number the Ledger has ended
    before one that holds it since, then the number granted first."""
    return not trace.vacated, trace.number


def _reading(declaration: Registry, registry: Registry, head: LedgerHead) -> Registry:
    """`declaration`, a former or present one of `registry`, reading the prefixes `head` records as `judge` does."""
    return declaration.reading(former_of(declaration.prefix, head.prefixes, registry.inert))


def _behind(traces: list[_Trace], unlanded: set[int], tip: Callable[[str], bool]) -> None:
    """Each trace of `unlanded`, the entries whose recorded place the Default branch never held as this clone last
    fetched it (a Ledger fetched after the branch), at the last place recorded before that `tip` holds and no other
    Entry is recorded at."""
    owned = {trace.place for trace in traces if not trace.vacated}
    for trace in traces:
        if trace.number in unlanded:
            at = next((at for at in reversed(range(trace.at)) if tip(trace.places[at])), None)
            if at is not None and trace.places[at] not in owned:
                trace.at, trace.place = at, trace.places[at]


def _back(traces: list[_Trace], step: _Step, forms: history.BlobForms) -> set[str]:
    """Each trace one step back. An emptied place is one Entry's: first the one the Ledger says left it, then the one
    git proves moved from it, then the one that stands there again later, a number the Ledger has ended before one that
    took the place after it. The places the Ledger or git gave an Entry."""
    arriving = [trace for trace in traces if not trace.lost and trace.place in step.filled]
    claimed: set[str] = set()

    def recorded(trace: _Trace) -> bool:
        source = next((place for place in reversed(trace.places[:trace.at])
                       if place in step.emptied and place not in claimed), None)
        if source is not None:
            claimed.add(source)
            trace.back_to(source)
        return source is not None

    unproven = [trace for trace in arriving if not recorded(trace)]
    waiting = [trace for trace in traces if trace.lost]
    standing = {trace.place for trace in traces if not trace.lost}
    moved = [trace for trace in unproven if len(trace.places) > 1 and not (trace.again and not trace.at)]
    proven = _proven(step, claimed, forms) if moved else {}
    for trace in unproven:
        source = next((place for place in (proven.get(trace.place), *trace.places)
                       if place in step.emptied and place not in claimed), None) if trace in moved else None
        if source is not None:
            claimed.add(source)
            trace.back_to(source)
        elif trace.former is not None and step.held(trace.former) and trace.former not in standing:
            trace.back_to(trace.former)
        else:
            trace.lost = trace.arrived = True
            trace.again = False
    waiting = [trace for trace in waiting if not (trace.arrived and recorded(trace))]
    taken: set[str] = set()
    for trace in sorted(waiting, key=_granted):
        if trace.place in step.emptied and trace.place not in claimed | taken:
            taken.add(trace.place)
            trace.again = trace.arrived
            trace.lost = trace.arrived = False
    return claimed


def _proven(step: _Step, claimed: set[str], forms: history.BlobForms) -> dict[str, str]:
    """The place each filled place's file moved from, where git proves one alone (`history.follow_targets`)."""
    emptied = {place: (place, blob) for place, blob in step.emptied.items()
               if blob is not None and place not in claimed}
    filled = {place: blob for place, blob in step.filled.items() if blob is not None}
    sources: dict[str, list[str]] = {}
    for source, target in history.follow_targets(emptied, filled, forms).items():
        if target is not None:
            sources.setdefault(target, []).append(source)
    return {target: found[0] for target, found in sources.items() if len(found) == 1}


def _steps(git: Git, registry: Registry, head: LedgerHead, base: str, coordinate: str,
           placed: Callable[[str], Registry]) -> tuple[list[_Step], Callable[[str], bool],
                                                               Callable[[str], bool]]:
    """The first-parent steps from `coordinate` down to `base` that empty or fill a place of the Registry, newest
    first, each side read where its own configuration places the Registry; and whether `coordinate`'s tree, then
    `base`'s, holds a place."""
    def log(paths: set[str]) -> list[tuple[str, list[RawRecord]]]:
        out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root", "--raw",
                        "--no-renames", "--no-abbrev", "-r", "-z", "--format=%x01%H", f"{base}..{coordinate}", "--",
                        REGISTRIES_FILE, *sorted(paths)).stdout
        return [(chunk[:len(base)].decode("ascii"), parse_raw(chunk[len(base):])) for chunk in out.split(b"\x01")[1:]]

    def reading(commit: str) -> Registry:
        return _reading(placed(commit), registry, head)

    declared = {commit: reading(commit) for commit in (base, coordinate)}
    paths = {declaration.path for declaration in declared.values()}
    changes = log(paths)
    configured = [commit for commit, records in changes if any(record.path == REGISTRIES_FILE for record in records)]
    declared.update({commit: reading(commit) for commit in configured if commit not in declared})
    if elsewhere := {declaration.path for declaration in declared.values()} - paths:
        paths |= elsewhere
        changes = log(paths)
    tree = CommitTree(git, "default", coordinate)
    files = {path: blob for storage in sorted(paths) for path, blob in tree.files(storage).items() if blob is not None}
    rows: dict[tuple[str, str], dict[str, str]] = {}

    def places(declaration: Registry, held: dict[str, str]) -> dict[str, str | None]:
        if not declaration.is_file:
            return {declaration.locator(path): blob for path, blob in held.items() if declaration.contains(path)}
        blob = held.get(declaration.path)
        if blob is None:
            return {}
        slot = (blob, repr((declaration.path, declaration.prefixes, declaration.rows)))
        if slot not in rows:
            rows[slot] = keys_recorded(declaration, version_keys(git, declaration)([blob]).get(blob, ()))
        return {f"{LOCATOR_MARK}{key}": None for key in rows[slot]}

    after = declared[coordinate]
    now = tip = places(after, files)
    steps = []
    older = iter([*configured[1:], base])
    for commit, records in changes:
        for record in records:
            files.pop(record.path, None)
            if record.old_mode.startswith("100") and record.path != REGISTRIES_FILE:
                files[record.path] = record.old_blob
        if commit in configured:
            after = declared[next(older)]
        then = places(after, files)
        emptied = {place: blob for place, blob in then.items() if place not in now}
        filled = {place: blob for place, blob in now.items() if place not in then}
        if emptied or filled:
            steps.append(_Step(emptied, filled, then.__contains__))
        now = then
    return steps, tip.__contains__, now.__contains__
