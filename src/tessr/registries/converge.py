"""Convergence: reach the declared state by creating, never by deleting.

Planning performs every check and computes every commit; applying only executes the plan, so a
refused convergence leaves the working tree and every ref unchanged."""

from __future__ import annotations

import posixpath
from functools import partial
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Collection, Iterable, Mapping

from ..config import exclusion
from ..config.config import (CANDIDATES_NUMBERED, GLOBAL_KEY, REGISTRIES_FILE, DesiredState, Registry, check_storage_path, format_context,
                             validate_documents)
from ..config.template import NUMBERED, REFUSED, Outcome, oversized_component
from ..documents.markdown import canonical_body, masked_form
from ..documents.rows import LOCATOR_MARK, read_rows
from ..foundation import clonefiles, leftout, ownfiles, toml
from ..foundation.errors import (NOWHERE, Blank, Diagnostic, TesseraError, branch_in_next, command, fail, file_in_next, flagged,
                                 in_next, key_in_next, operand, renaming, toml_in_next, unrepeated, visible)
from ..foundation.gitio import Git, Pathspec, overlaid, stripped
from ..foundation.opened import repair
from ..foundation.runtime import no_room
from . import ledger
from .adoption import AdoptionPlan, floor_error, portability_error, refused_name_error
from .allocator import Allocator, ConvergenceRefusal, converging
from .deciding import ENDED, PATH, READ, Files, decide
from .entries import (borne, files_held, first_line_number, history_digest, judge, keys_seen, shallow_error, stated_numbers,
                      stated_places)
from .forks import forked_next, holder_next
from .granted import committer_day, next_commit_day
from .granting import LandedNumbers, Removal
from .index import DerivedIndex
from .names import Creation
from .trees import DEFAULT, CommitTree, Tree, history_cut, holder, holds_start


RECORDS = "publish-floors"
"""The action that publishes a floor or the clear's witness that Local mode wrote (ADR-13.2)."""


@dataclass
class Action:
    kind: str
    registry: str
    detail: dict[str, Any] = field(default_factory=dict)
    built: ledger.BuiltCommit | None = None
    first: "Initial | None" = None
    """The initial commit an `init-ledger` action writes, or the projection an `adopt-ledger` action writes as the
    Ledger's next commit (`never_granted`, ADR-8.2)."""

    def to_json(self) -> dict[str, Any]:
        return {"action": self.kind, "registry": self.registry, **self.detail}


def judge_files(registry: Registry, paths: list[str]) -> list[tuple[str, Outcome]]:
    """Each file's outcome under the registry's template: a function of its own locator alone."""
    return [(path, registry.read(registry.locator(path))) for path in paths]


def form_name_error(registry: Registry, config: str, path: str, outcome: Outcome) -> Diagnostic:
    """`E-FORM-NAME` of a file whose name the template refuses (`refused_name_error`), located at its path."""
    return refused_name_error(registry, config, path, outcome, path)


def scan_adoption(tree: Tree, registry: Registry, config: str, floor: int | None = None, undo: str | None = None) -> list[ledger.Row]:
    """The rows a ledger's initial commit adopts from `tree`: every candidate the template
    numbers, under its number, with `tree`'s blob; a name the template refuses, a name that is not portable (UGD-16.1),
    a number found twice and a number at or below the prefix's `floor` refuse. An unnumbered candidate is simply
    unregistered (`tessr adopt`
    adopts it). A draft the tree holds, whichever clone minted it, is no candidate (`Registry.draft_of`):
    neither adopted nor refused, sync grants it its number. A file registry's initial commit adopts its numbered rows the same way (UGD-9); two
    rows with one id refuse."""
    rows = _scan_rows(tree, registry) if registry.is_file else _scan_files(tree, registry, config)
    below = [floor_error(registry, registry.repo_path(row.locator), row.number, floor, undo) for row in rows
             if floor is not None and row.number <= floor]
    if below:
        raise TesseraError(below if len(below) > 1 else below[0])
    return rows


def _scan_files(tree: Tree, registry: Registry, config: str) -> list[ledger.Row]:
    numbered: dict[int, list[str]] = {}
    errors: list[Diagnostic] = []
    files = tree.files(registry.path)
    paths = sorted((path for path in files if registry.is_candidate(path)),
                   key=lambda path: path.encode("utf-8", "surrogateescape"))
    folded = tree.folded(registry.path)
    for path, outcome in judge_files(registry, paths):
        portable = portability_error(registry, path, folded)
        if portable is not None:
            errors.append(portable)
        if outcome.kind == NUMBERED:
            numbered.setdefault(outcome.number, []).append(path)
        elif outcome.kind == REFUSED:
            errors.append(form_name_error(registry, config, path, outcome))
    duplicates = {number: paths for number, paths in numbered.items() if len(paths) > 1}
    if duplicates:
        found = "; ".join(f"{registry.entry_id(number)} in " + " and ".join(paths)
                          for number, paths in sorted(duplicates.items()))
        pair = sorted(duplicates.items())[0][1][:2]
        errors.append(Diagnostic("E-CONVERGE-DUPLICATE", registry.key, "two files carry the same number",
                                 "one file per number", found,
                                 "if both are records, rename one to a name stating no number: "
                                 f"{renaming(True, [pair[1], Blank('<new path>')])}; " + "; ".join(
                                     f"if {file_in_next(path)} is no record: {exclusion.words_alone(config, registry, path)}"
                                     for path in pair)))
    if errors:
        raise TesseraError(errors if len(errors) > 1 else errors[0])
    paths = [paths[0] for _, paths in sorted(numbered.items())]
    blobs = tree.blobs(paths)
    return [ledger.Row(number, ledger.ACTIVE, registry.locator(path), blobs[path])
            for (number, _), path in zip(sorted(numbered.items()), paths)]


def _scan_rows(tree: Tree, registry: Registry) -> list[ledger.Row]:
    data = tree.read(registry.path)
    if data is None:
        return []
    with leftout.of(tree), leftout.refusing(registry.path, data):
        table = read_rows(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)
    repeated = sorted({row.number for row in table.duplicates if row.number is not None})
    if repeated:
        found = "; ".join(f"{registry.entry_id(number)} at lines " + ", ".join(
            str(row.line) for row in [*table.rows, *table.duplicates] if row.number == number) for number in repeated)
        raise fail("E-CONVERGE-DUPLICATE", registry.key, "two rows carry the same id", "one row per id", found,
                   "renumber or remove one row of each pair")
    return [ledger.Row(row.number, ledger.ACTIVE, row.locator, tree.git.object_oid("blob", data[row.start:row.end]))
            for row in sorted((row for row in table.rows if row.number is not None), key=lambda row: row.number)]


@dataclass(frozen=True)
class Initial:
    """The initial ledger commit of a registry: its adopted rows, the rows of the numbers its history removed
    (ADR-5.2), their grant day, its counter and the commit, computed and written nowhere until convergence writes
    it."""

    registry: Registry
    counter: int
    rows: tuple[ledger.Row, ...]
    day: str | None
    built: ledger.BuiltCommit
    start: str | None = None
    """The horizon its `start` file records (ADR-6.2), None when none was in force."""
    base: int = 0
    """The counter the Ledger stands at before its first row: the greatest of `counter_start - 1`, the prefix's floor
    and the clear's counter (`initial`); a number above it that no row holds is one the creation skips."""

    @property
    def skipped(self) -> list[tuple[int, int]]:
        """The numbers this creation moves the counter past with no row holding them (ADR-5.2), as `skipped_runs`."""
        return skipped_runs(self.base, (row.number for row in self.rows))

    @property
    def adopted(self) -> list[str]:
        return [self.registry.entry_id(row.number) for row in self.rows if row.state == ledger.ACTIVE]

    @property
    def removed(self) -> list[str]:
        return [self.registry.entry_id(row.number) for row in self.rows if row.state == ledger.REMOVED]

    def head(self) -> ledger.LedgerHead:
        """The ledger head this commit will be, read as a ledger is read."""
        return ledger.LedgerHead(self.built.commit, self.counter, self.registry.key, self.rows, None,
                                 prefixes=(self.registry.prefix,),
                                 granted=tuple((row.number, self.day) for row in self.rows if self.day is not None),
                                 projected=True, start=self.start)


def cleared_counter(git: Git, state: DesiredState, prefix: str) -> int | None:
    """The counter the clear's witness, as this clone last saw it, records for `prefix` (ADR-13.2), read where the start
    in force reads it: None when it records none, or when the Default branch commit its clear read is at or behind
    `state.horizon`, since a horizon moved past a clear frees its numbers (RUL-158)."""
    witness = ledger.cleared_at(git, state.remote)
    return witness.in_force(prefix, ledger.behind(git, state.horizon)) if witness is not None else None


def records(git: Git, state: DesiredState, registry: Registry) -> tuple[int, list[str]]:
    """The greatest counter that the floor of `registry`'s prefix and the clear's witness record, as this clone last saw them
    and as the horizon reads them, 0 for none, and every head of its Ledger that a floor or the witness lists as deleted."""
    base = ledger.FLOOR_PREFIX if state.local_mode else f"{ledger.FETCHED_FLOOR_PREFIX}{state.remote}/"
    witness = ledger.cleared_ref(state.remote)
    listed = git.refs(base, witness)
    floors, lies_behind = ledger.read_floors(git, listed, base).held, ledger.behind(git, state.horizon)
    cleared = ledger.read_cleared(git, listed[witness]) if witness in listed else None
    floor = floors[registry.prefix].in_force(lies_behind) if registry.prefix in floors else None
    recorded = cleared.in_force(registry.prefix, lies_behind) if cleared is not None else None
    return (max(floor.counter if floor is not None else 0, recorded or 0),
            ledger.deleted_heads(registry.key, floors.values(), cleared))


def initial(git: Git, index: DerivedIndex, registry: Registry, config: str, tree: Tree, floor: int | None,
            base: str | None, start: str | None = None, undo: str | None = None,
            cleared: int | None = None, branch: str = "the default branch") -> Initial:
    """The one function of a tree, and of `config`, its configuration's text, that computes a registry's initial ledger
    commit, for convergence and for the projection of an absent ledger: the adoption scan of `tree`; for a directory registry, a removed row for
    each number above the prefix's `floor` the first-parent history of `base` down to the horizon `start` (the root
    when None) stated and `tree` states in no file (`removed_rows`, ADR-5.2: the floor already refuses a number at or
    below it, and the purge that wrote it forgot its rows on purpose); the
    counter the greatest of `counter_start - 1`, the prefix's `floor`, `cleared`, the counter the clear's witness records
    for the prefix (`cleared_counter`, ADR-13.2), which refuses no adoption, the highest adopted number and the highest
    removed one; the prefix recorded; and every row's grant day, the committer day of `base`, the default-branch
    commit the adoption reads from (UGD-17), or, while that branch has no commit, the day of the commit being made. A
    history this clone lacks refuses `E-RESOLVE-SHALLOW`, never read as one that removed nothing; a number that history
    gave two documents refuses `E-HISTORY-NUMBER` (RUL-159.4). `undo`, the way back from a purge of the registry this
    clone can put back (ADR-34.2.6), is named first by a refusal of the floor."""
    adopted = scan_adoption(tree, registry, config, floor, undo)
    removed = [row for row in (removed_rows(git, index, registry, base, {row.number for row in adopted}, start, floor,
                                                       branch)
                               if base is not None else []) if floor is None or row.number > floor]
    rows = [*adopted, *removed]
    below = max([registry.counter_start - 1, *(held for held in (floor, cleared) if held is not None)])
    counter = max([below, *(row.number for row in rows)])
    day = None if not rows else committer_day(git, base) if base is not None else next_commit_day(git)
    grants = decide({row.locator: (READ, row.number) for row in adopted}, {row.number: ENDED for row in removed}, below,
                    (PATH, *(row.locator for row in adopted))).grants
    built = ledger.build_initial(git, registry.key, registry.prefix, counter, adopted, day, removed=removed,
                                 start=start, grants=grants)
    return Initial(registry, counter, tuple(sorted(rows, key=lambda row: row.number)), day, built, start, below)


def skipped_runs(base: int, held: Iterable[int]) -> list[tuple[int, int]]:
    """The numbers an act moves a counter standing at `base` past with no row holding them (ADR-5.2): each number above
    `base` and below the greatest of `held` that `held` does not hold, `tessr mint` never granting it, as runs of
    consecutive numbers, `(first, last)`, ascending. Read from one held number to the next, never number by number: a
    file's name may state a time, twelve digits long."""
    numbers = [base, *sorted({number for number in held if number > base})]
    return [(before + 1, after - 1) for before, after in zip(numbers, numbers[1:]) if after - before > 1]


def skipped_json(registry: Registry, runs: Iterable[tuple[int, int]]) -> list[dict[str, str]]:
    """`skipped_runs` as `--json` lists them under `skipped` (ADR-5.2): `{"from", "to"}`, two ids, equal for one
    number."""
    return [{"from": registry.entry_id(first), "to": registry.entry_id(last)} for first, last in runs]


def adoption_base(git: Git, coordinate: str | None, commit: str | None) -> str | None:
    """The commit an absent ledger's projection reads the history of (ADR-5.2, ADR-8.2): the newest commit of the
    default branch's first-parent chain at `coordinate` that the judged tree's commit `commit` contains, `coordinate`
    itself when `commit` is it or contains it. A judged tree that contains no commit of that chain (no commit of its
    own, or an unrelated history) reads `coordinate`'s, the history convergence reads once the declaration lands."""
    if coordinate is None or commit is None or commit == coordinate:
        return coordinate
    out = git.check("rev-list", "--first-parent", "--boundary", coordinate, f"^{commit}").lines
    lines = [line for line in out if line]
    if not lines:
        return coordinate
    return next((line[1:] for line in lines if line.startswith("-")), coordinate)


REMOVED_KIND = "removed-numbers"
"""The derived index's record of a directory registry's history read (`stated_history`), keyed by the commit it
reads from and the storage table that numbers it."""


def removed_rows(git: Git, index: DerivedIndex, registry: Registry, base: str, held: set[int],
                 start: str | None = None, floor: int | None = None, branch: str = "") -> list[ledger.Row]:
    """The rows a directory registry's initial commit records removed (ADR-5.2): each number a file of `base`'s
    first-parent history down to the horizon `start` (`stated_history`) stated under the storage path, by the declaring
    template and `exclude`, and `held`, the numbers the adopted tree states, does not hold. Its locator is the last path
    that stated it, its blob that path's in the first parent of the removing commit, the commit recorded
    (`Row.removed_by`). A number `base` itself still states is removed by the adopted tree, a removal no commit holds
    yet: its locator and blob are `base`'s. A file registry records none: its history's rows would need every past
    version of its file parsed. In a clone whose history down to the horizon is shallow, or cut by info/grafts,
    refuses `E-RESOLVE-SHALLOW`. A number above `floor` that history gave two documents across a gap
    refuses `E-HISTORY-NUMBER`, whatever the adopted tree holds (RUL-159.4); one at or below it the floor already
    refuses."""
    if registry.is_file:
        return []
    reason = history_cut(git, base, start)
    if reason is not None:
        raise TesseraError(shallow_error(ledger.ledger_ref(registry.key),
                                         f"the initialisation of the ledger of registry {registry.key}, which reads "
                                         f"the numbers the history of {registry.path} removed,", reason))
    stated = stated_history(git, index, registry, base, start)
    _all_read(git, base, stated.get("unread", []), branch)
    waived = [reused_error(registry, number, commit, stated["conflicts"].get(number))
              for number, commit in sorted(stated["unwaived"].items())]
    if waived:
        raise TesseraError(waived if len(waived) > 1 else waived[0])
    found = {number: held for number, held in sorted(stated["conflicts"].items()) if floor is None or number > floor}
    if found:
        raise history_refusal(git, registry, base, found, start)
    rows = [ledger.Row(number, ledger.REMOVED, registry.locator(path), blob, removed_by=commit)
            for number, (commit, path, blob) in sorted(stated["removed"].items()) if number not in held]
    pending = {number: path for number, path in sorted(stated["present"].items()) if number not in held}
    if pending:
        found = git.object_ids([f"{base}:{path}" for path in pending.values()])
        rows.extend(ledger.Row(number, ledger.REMOVED, registry.locator(path), found[f"{base}:{path}"][0])
                    for number, path in pending.items())
    return sorted(rows, key=lambda row: row.number)


def _all_read(git: Git, tip: str, versions: list[leftout.Place], branch: str) -> None:
    """Refuses a command that gives numbers by `versions`, of the first-parent history of `tip`, the tip of `branch`, at
    the newest that a reader failed on (`leftout.needed`): its `next` is the commit that replaced or deleted it."""
    def following(place: leftout.Place) -> tuple[str, str]:
        after = git.check("rev-list", "--first-parent", "--reverse", f"{place.commit}..{tip}", "--",
                          place.path).text.split()
        return ("; to keep the numbers that it states, raise counter_start above them",
                f"move the horizon past it: tessr setup horizon {after[0]}") if after else leftout.reads_on(place, branch)

    if len(versions) > 1:
        order = git.check("rev-list", "--first-parent", "--reverse", tip).text.split()
        versions = sorted(versions, key=lambda place: order.index(place.commit) if place.commit in order else -1)
    leftout.needed(versions, following)


def stated_history(git: Git, index: DerivedIndex, registry: Registry, base: str,
                   start: str | None = None, cut: str | None = None) -> dict[str, dict[int, Any]]:
    """What `base`'s first-parent history, down to the horizon `start` and never behind it (the root when None),
    stated under a directory registry's storage path, by its template and `exclude`: `removed`, each number no file of
    `base` states, with its removing commit, its last path and that path's blob in the removing commit's first parent;
    `present`, each number `base` states, with the first such path in byte order; `conflicts`, each number held by a
    document after a gap that is not the document it held before it (RUL-159.4), with the last path stating it before
    the gap, the commit that ended it, the first path stating it after, and the commit that began it, the last such gap
    when there are several; `unwaived`, each number `registry.reused` names with a commit that is no first-parent
    commit of `base`'s history after the horizon deleting a file that states it, with that commit, an entry at or behind
    the horizon being read by nothing and refused by nothing (ADR-5.2); `documents`, as `removed`, the first document of
    each number that no file of `base` states, under a name that `exclude` covers too.

    A number `registry.reused` names with the commit D that deleted its earlier document is read from D on (RUL-199):
    no commit at or behind D is looked at for it, its history starting after D as every number's does after the
    horizon, from the files D's tree holds stating it.

    A number has a gap where a first-parent commit's tree holds no file stating it between two commits whose trees
    hold one. Across a gap, the document after it is the same document when the blob of the first path stating it
    after the gap equals the blob of the last path stating it before, under the forms an exact move compares (the
    canonical form, then, for a `.md` path, the masked form); a rename or a replacement with no gap is one
    document.

    Two git processes with no horizon, whatever the history's length: one path-limited `git log` of the additions and
    deletions, oldest first, then one batch read of the removed numbers' blobs and of the two blobs of each gap (none
    when nothing was removed and no number returned); with a horizon, one more, the listing of the horizon's tree
    under the storage path, its files stated from the start; one more batch read only when two blobs across a gap
    differ, their bytes compared under the forms. A horizon `base` does not descend from is behind nothing it reads:
    the history is empty. Kept in the derived index under `base`, the horizon and the storage table, so a later read
    at the same `base` starts none; `cut`, the digest of what cuts the history of a caller that reads it all the same
    (`landed`), is part of that key."""
    key = _history_key(registry, base, start, cut)
    stored = _kept(index, key)
    if stored is not None:
        return stored
    held: dict[int, set[str]] = {}
    cuts: dict[str, list[int]] = {}
    for number, commit in registry.reused:
        cuts.setdefault(commit, []).append(number)
    unwaived: dict[int, str] = {}
    walk = ["log", "--first-parent", "--diff-merges=first-parent", "--root", "--reverse", "--no-renames",
            "--diff-filter=AD", "--name-status", "-z", "--format=%x01%H", base]
    began_with: list[str] = []
    if start is not None:
        if start != base and not git.is_ancestor(start, base):
            return _stored(index, key, {}, {}, {}, {}, {})
        listed = git.check("ls-tree", "-r", "-z", "--name-only", start, "--", registry.path).stdout
        began_with = [name.decode("utf-8", "surrogateescape") for name in listed.split(b"\0") if name]
        for path in began_with:
            number = _numbered(registry, path)
            if number is not None:
                held.setdefault(number, set()).add(path)
        walk.append(f"^{start}")
    out = _name_status(git.check(*walk, "--", registry.path).stdout)
    bearing = replace(registry, exclude=())
    first = _first_to_go(bearing, began_with, out, cuts)
    last: dict[int, tuple[str, str]] = {}
    returns: list[tuple[int, str, str, str, str]] = []
    for commit, changes in out:
        deleted: dict[int, list[str]] = {}
        added: dict[int, list[str]] = {}
        stating = {number: bool(held.get(number)) for number in {_numbered(registry, path) for _, path in changes}
                   if number is not None}
        for status, path in changes:
            number = _numbered(registry, path)
            if number is None:
                continue
            if status == "D":
                held.setdefault(number, set()).discard(path)
                deleted.setdefault(number, []).append(path)
            else:
                held.setdefault(number, set()).add(path)
                added.setdefault(number, []).append(path)
        for number, before in stating.items():
            if not before and held[number] and number in last:
                gone, path = last[number]
                returns.append((number, path, gone, min(added[number], key=_path_bytes), commit))
        last.update((number, (commit, min(paths, key=_path_bytes))) for number, paths in deleted.items()
                    if not held[number])
        for number in cuts.pop(commit, ()):
            if number not in deleted and not any(status == "D" and _numbered(bearing, path) == number
                                                 for status, path in changes):
                unwaived[number] = commit
                continue
            last.pop(number, None)
            returns = [found for found in returns if found[0] != number]
    for commit, numbers in cuts.items():
        if start is None or not (commit == start or git.is_ancestor(commit, start)):
            unwaived.update((number, commit) for number in numbers)
    # A number no file of `base` states was emptied by its newest deletion: any later one would have emptied it again.
    gone = {number: found for number, found in last.items() if not held[number]}
    kept = {number: first.get(number, found) for number, found in gone.items()}
    kept.update((number, found) for number, found in first.items() if not held.get(number))
    specs = [*(f"{commit}^1:{path}" for commit, path in (*gone.values(), *kept.values())),
             *(spec for _, before, ended, after, began in returns for spec in (f"{ended}^1:{before}", f"{began}:{after}"))]
    blobs = git.object_ids(specs) if specs else {}
    removed = {number: (commit, path, blobs[f"{commit}^1:{path}"][0]) for number, (commit, path) in gone.items()}
    documents = {number: (commit, path, blobs[f"{commit}^1:{path}"][0]) for number, (commit, path) in kept.items()}
    present = {number: min(paths, key=_path_bytes) for number, paths in held.items() if paths}
    pairs = [(found, blobs[f"{found[2]}^1:{found[1]}"][0], blobs[f"{found[4]}:{found[3]}"][0]) for found in returns]
    differ = [(found, left, right) for found, left, right in pairs if left != right]
    contents = git.read_objects(sorted({f"{blob}" for _, left, right in differ for blob in (left, right)})) \
        if differ else {}
    conflicts: dict[int, tuple[str, str, str, str]] = {}
    unread: list[leftout.Place] = []
    for (number, before, ended, after, began), left, right in differ:
        whole = leftout.whole()
        sides = [(before, contents[left][1], partial(holder, git, left, before)),
                 (after, contents[right][1], partial(holder, git, right, after))]
        same = _same_document(*sides)
        if not whole():
            unread += [leftout.Place(*held) for _, _, found in sides if (held := found()) is not None]
        elif not same:
            conflicts[number] = (before, ended, after, began)
    if unread:
        return {"removed": removed, "present": present, "conflicts": conflicts, "unwaived": unwaived,
                "documents": documents, "unread": unread}
    return _stored(index, key, removed, present, conflicts, unwaived, documents)


def _first_to_go(registry: Registry, files: Iterable[str], history: list[tuple[str, list[tuple[str, str]]]],
                 cuts: Mapping[str, list[int]]) -> dict[int, tuple[str, str]]:
    """The first document of each number that `registry` reads in `history`, begun with `files`, and that no file states at
    its end: the commit that left it with none, and its path there. `cuts`, the numbers whose history starts after a commit
    (`registries.<key>.reused`)."""
    held: dict[int, set[str]] = {}
    for path in files:
        if (number := _numbered(registry, path)) is not None:
            held.setdefault(number, set()).add(path)
    first: dict[int, tuple[str, str]] = {}
    for commit, changes in history:
        deleted: dict[int, list[str]] = {}
        for status, path in changes:
            number = _numbered(registry, path)
            if number is None:
                continue
            if status == "D":
                held.setdefault(number, set()).discard(path)
                deleted.setdefault(number, []).append(path)
            else:
                held.setdefault(number, set()).add(path)
        for number, paths in deleted.items():
            if not held[number]:
                first.setdefault(number, (commit, min(paths, key=_path_bytes)))
        for number in cuts.get(commit, ()):
            if number in deleted:
                first.pop(number, None)
    return {number: found for number, found in first.items() if not held[number]}


def landed(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, tip: str) -> LandedNumbers:
    """What `tip` shows of `registry`. Each read is kept in the derived index, the tree's by its object, the history's by
    `tip`, and by what cuts it in a shallow or grafted clone, where it shows what it holds: so a grant pays the reads once
    per commit that lands. A history read whole is asked for first, since `tip` names it whatever the clone holds now."""
    names = names_at(git, index, registry, tip, inner_storages(state, registry))
    if registry.is_file:
        leftout.needed([leftout.Place(registry.path, tip)],
                       lambda place: leftout.reads_on(place, state.default_branch))
        return LandedNumbers(tip, borne(names), names=names, gone=_rows_gone(git, index, registry, tip, _held_start(git, state)) - borne(names).keys())
    start = _held_start(git, state)
    history = _kept(index, _history_key(registry, tip, start))
    if history is None:
        cut = history_digest(git) if history_cut(git, tip, state.horizon) is not None else None
        history = stated_history(git, index, registry, tip, start, cut)
    stated, removed = borne(names), {number: commit for number, (commit, _, _) in history["removed"].items()}
    documents = {number: Removal(commit, registry.locator(path), blob)
                 for number, (commit, path, blob) in history["documents"].items()}
    return LandedNumbers(tip, stated, removed, names, frozenset(documents.keys() - removed.keys() - stated.keys()), documents)


def _rows_gone(git: Git, index: DerivedIndex, registry: Registry, tip: str, start: str | None) -> frozenset[int]:
    """The number of each row that the file of `registry` held in the history of `tip`, those left out that it had lost before
    the Horizon `start`."""
    def seen(commit: str) -> frozenset[int]:
        return frozenset(number for key in keys_seen(git, registry, commit, index)
                         if (number := registry.id_number(key)) is not None)

    if start is None:
        return seen(tip)
    spec = f"{start}:{registry.path}"
    with leftout.older(start):
        standing = {row.number for row in index.rows(git.read_paths([spec])[spec] or b"", registry).rows}
    return seen(tip) - (seen(start) - standing)


def documents_gone(git: Git, index: DerivedIndex, registry: Registry, tip: str, start: str | None
                   ) -> list[tuple[int, str, Removal | None]]:
    """Each number that the history of `tip` down to `start` shows borne, and that no file of `tip` bears: the commit of its
    last removal, and the first document that bore it; None for a row, whose number no `reused` line can name."""
    if registry.is_file:
        spec = f"{tip}:{registry.path}"
        with leftout.older(tip):
            standing = {row.number for row in index.rows(git.read_paths([spec])[spec] or b"", registry).rows}
        return [(number, "", None) for number in sorted(_rows_gone(git, index, registry, tip, start) - standing)]
    history = stated_history(git, index, registry, tip, start)
    return [(number, history["removed"].get(number, found)[0], Removal(found[0], registry.locator(found[1]), found[2]))
            for number, found in sorted(history["documents"].items())]


def removed_rows_of(git: Git, index: DerivedIndex, registry: Registry, tip: str, numbers: Collection[int]
                    ) -> dict[int, Removal]:
    """The first row of the file of `registry` that a first-parent commit of `tip` removed for each of `numbers`: one git log
    of the commits that touch their ids, then the versions on both sides of each."""
    if not numbers:
        return {}
    ids = f"({'|'.join(registry.prefixes)})-({'|'.join(map(str, sorted(numbers)))})([^0-9]|$)"
    commits = git.check("log", "--no-patch", "--first-parent", "--diff-merges=first-parent", "--reverse", "--no-ext-diff", "--no-textconv",
                        "--text", "--format=%H", f"-G{ids}", tip, "--", registry.path).text.split()
    found: dict[int, Removal] = {}
    for commit in commits:
        sides = [f"{commit}^1:{registry.path}", f"{commit}:{registry.path}"]
        texts = git.read_paths(sides)
        with leftout.older(commit):
            before, after = (index.rows(texts[side] or b"", registry) for side in sides)
        left = {row.number for row in after.rows}
        for row in before.rows:
            if row.number in numbers and row.number not in left and row.number not in found:
                found[row.number] = Removal(commit, f"{LOCATOR_MARK}{row.key}",
                                            git.object_oid("blob", texts[sides[0]][row.start:row.end]))
    return found


def reused_document(git: Git, registry: Registry, number: int, commit: str) -> Removal | None:
    """The document that stated `number` and that `commit`, which `registries.<key>.reused` names for it, deleted; None
    where this clone lacks that commit."""
    out = git.run("diff-tree", "-r", "-z", "--no-renames", "--diff-filter=D", "--name-only", f"{commit}^1", commit, "--",
                  registry.path)
    bearing = replace(registry, exclude=())
    paths = [path for name in out.stdout.split(b"\0") if name
             and _numbered(bearing, path := name.decode("utf-8", "surrogateescape")) == number] if out.returncode == 0 else []
    if not paths:
        return None
    path = min(paths, key=_path_bytes)
    spec = f"{commit}^1:{path}"
    return Removal(commit, registry.locator(path), git.object_ids([spec])[spec][0])


NAMES_KIND = "held-by-names"
"""The derived index's record of a directory registry's storage tree (`names_at`), keyed by its object and by what the
declaration numbers its files with."""


def names_at(git: Git, index: DerivedIndex, registry: Registry, commit: str, inner: tuple[str, ...] = ()) -> Files:
    """What each file name of `registry`'s storage holds in the tree of `commit` (`files_held`), kept in the derived index;
    for a file registry, the number that each row states."""
    spec = f"{commit}:{registry.object_path}"
    found = git.object_ids([spec])[spec]
    if found is None:
        return {}
    if registry.is_file:
        return {place: (READ, number) for number, places in stated_places(git, index, registry, commit, *found).items()
                for place in places}
    key = {"tree": found[0], "path": registry.path, "template": registry.template.source,
           "prefixes": list(registry.prefixes), "exclude": list(registry.exclude), "include": list(registry.include),
           "candidates": registry.candidates, **({"inner": list(inner)} if inner else {})}
    stored = index.get(NAMES_KIND, key)
    if stored is None:
        stored = files_held(git, registry, *found, inner)
        index.put(NAMES_KIND, key, {"files": [[place, *held] for place, held in stored.items()]})
        return stored
    return {place: (kind, number) for place, kind, number in stored["files"]}


def inner_storages(state: DesiredState, registry: Registry) -> tuple[str, ...]:
    """The storages of the other registries that lie inside `registry`'s: no file there is a document of it."""
    return tuple(sorted(other.path for other in state.registries.values() if other.key != registry.key
                        and not registry.is_file and registry.contains(other.path)))


def stated_at(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, commit: str) -> dict[int, tuple[str, ...]]:
    """Every number the tree of `commit` states in `registry`'s storage, with the locators that state it."""
    return borne(names_at(git, index, registry, commit, inner_storages(state, registry)))


def landed_instead(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, row: ledger.Row,
                   member: str) -> bool:
    """Whether the default branch's tree states the number of `row` in the document `member` and not at the place the Ledger
    records (ADR-2.2, *The number then goes to the document that landed*): what lets `tessr relink --now` give a number
    that this tree binds back to `member`. The recorded document states it in its name, its row or its first line."""
    if state.coordinate is None:
        return False
    places = stated_at(git, index, state, registry, state.coordinate).get(row.number, ())
    if registry.locator(member) not in places or row.locator in places:
        return False
    recorded = f"{state.coordinate}:{registry.repo_path(row.locator)}"
    return registry.is_file or first_line_number(registry, git.read_paths([recorded])[recorded]) != row.number


def added_by(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, number: int, tip: str) -> str:
    """The oldest first-parent commit of `tip`, after the start in force, whose storage states `number`; `tip` when none
    does, a number the start's own tree states."""
    return additions(git, index, registry, _held_start(git, state), tip, state.default_branch).get(number, tip)


def _held_start(git: Git, state: DesiredState) -> str | None:
    """The start in force where this clone holds it; None in a shallow clone cut above it, whose boundary ends each read
    before it would."""
    return state.horizon if holds_start(git, state.horizon) else None


def _history_key(registry: Registry, base: str, start: str | None, cut: str | None = None) -> dict[str, Any]:
    """The key of `stated_history`'s record."""
    return {"base": base, "path": registry.path, "template": registry.template.source,
            "prefixes": list(registry.prefixes), "exclude": list(registry.exclude),
            **({"candidates": registry.candidates} if registry.candidates == CANDIDATES_NUMBERED else {}),
            **({"start": start} if start is not None else {}), **({"cut": cut} if cut is not None else {}),
            **({"reused": [[number, commit] for number, commit in registry.reused]} if registry.reused else {})}


def _kept(index: DerivedIndex, key: dict[str, Any]) -> dict[str, dict[int, Any]] | None:
    """`stated_history`'s answer as the derived index keeps it under `key` (`_stored`), None when it keeps none."""
    stored = index.get(REMOVED_KIND, key)
    if stored is None or "documents" not in stored:
        return None
    return {"documents": {int(number): tuple(found) for number, found in stored["documents"].items()},
            "removed": {int(number): tuple(found) for number, found in stored["removed"].items()},
            "present": {int(number): path for number, path in stored["present"].items()},
            "conflicts": {int(number): tuple(found) for number, found in stored.get("conflicts", {}).items()},
            "unwaived": {int(number): commit for number, commit in stored.get("unwaived", {}).items()}}


def _stored(index: DerivedIndex, key: dict[str, Any], removed: dict[int, tuple[str, str, str]],
            present: dict[int, str], conflicts: dict[int, tuple[str, str, str, str]],
            unwaived: dict[int, str], documents: dict[int, tuple[str, str, str]]) -> dict[str, dict[int, Any]]:
    """`stated_history`'s answer, kept in the derived index under `key`."""
    index.put(REMOVED_KIND, key, {"removed": {str(number): list(found) for number, found in sorted(removed.items())},
                                  "present": {str(number): path for number, path in sorted(present.items())},
                                  "conflicts": {str(number): list(found) for number, found in sorted(conflicts.items())},
                                  "unwaived": {str(number): commit for number, commit in sorted(unwaived.items())},
                                  "documents": {str(number): list(found) for number, found in sorted(documents.items())}})
    return {"removed": removed, "present": present, "conflicts": conflicts, "unwaived": unwaived, "documents": documents}


def _numbered(registry: Registry, path: str) -> int | None:
    """The number a candidate path of a directory registry states under its template, None for any other path."""
    if not registry.is_candidate(path):
        return None
    outcome = registry.read(registry.locator(path))
    return outcome.number if outcome.kind == NUMBERED else None


def _same_document(*sides: tuple[str, bytes, Callable[[], tuple[str, str] | None]]) -> bool:
    """Whether two blobs across a gap, each with its path and what finds its commit, are one document (RUL-159.4,
    ADR-5.2): equal under the canonical form, else, for two `.md` paths, under the masked form, the forms an exact move
    compares. A side that could not be read is said (`leftout.reading`), and equals none."""
    def equal(form: Callable[[bytes], bytes | None]) -> bool:
        read = []
        for path, data, found in sides:
            with leftout.reading(path, data, found):
                read.append(form(data))
        return len(read) == 2 and read[0] is not None and read[0] == read[1]

    return equal(canonical_body) or all(path.endswith(".md") for path, _, _ in sides) and equal(masked_form)


def history_number_error(registry: Registry, number: int, found: tuple[str, str, str, str],
                         start: str | None, days: dict[str, str]) -> Diagnostic:
    """`E-HISTORY-NUMBER` (RUL-159.4, ADR-5.2): `number` was stated by one document until a commit deleted it, and by
    another from a later commit, each commit with its committer's UTC day in `days`; its next step moves the horizon
    past the deletion."""
    before, ended, after, began = found
    entry_id = registry.entry_id(number)
    since = f"from {start[:12]}" if start is not None else "from the root"
    return Diagnostic("E-HISTORY-NUMBER", entry_id,
                      f"{before} stated {number} until commit {ended[:12]} of {days[ended]} deleted it, and {after}, "
                      f"another document, states it from commit {began[:12]} of {days[began]}",
                      f"one document per number in the history {since}", "two",
                      f"move the horizon past the deletion: tessr setup horizon {ended}")


@dataclass(frozen=True)
class HistoryReport:
    """What a history read found given to two documents (ADR-5.2, RUL-199): each number with its two paths, the commit
    that deleted the first and the one that added the second, and each commit's committer day in UTC; the horizon that
    clears them all, the newest of those deletions; `read`, the first-parent commits of the read's base after it, and
    `commits`, the base's first-parent commits."""

    registry: Registry
    numbers: tuple[tuple[int, tuple[str, str, str, str]], ...]
    days: dict[str, str]
    horizon: str
    read: int
    commits: int

    def line(self) -> str:
        """The `history:` line printed after the findings (ADR-5.2)."""
        count = len(self.numbers)
        said = "1 number of {key} was" if count == 1 else f"{count} numbers of {{key}} were"
        return (f"history: {said.format(key=self.registry.key)} given to two documents; the horizon that clears "
                f"{'it' if count == 1 else 'them all'} is {self.horizon[:12]}, which leaves {self.read} of "
                f"{self.commits} commits read: tessr setup horizon {self.horizon}")

    def to_json(self) -> dict[str, Any]:
        """The report as `--json` holds it under `history`."""
        return {"numbers": [{"id": self.registry.entry_id(number), "paths": [before, after],
                             "commits": [ended, began], "days": [self.days[ended], self.days[began]]}
                            for number, (before, ended, after, began) in self.numbers],
                "horizon": self.horizon, "read": self.read, "commits": self.commits}


def history_report(git: Git, registry: Registry, base: str,
                   conflicts: dict[int, tuple[str, str, str, str]]) -> HistoryReport:
    """The report of `conflicts`, the numbers a history read of `base` found given to two documents (ADR-5.2): one git
    process for the commits' days, then one count of `base`'s first-parent commits and one per deleting commit after
    it, the horizon being the deletion with the fewest after it."""
    commits = sorted({commit for _, ended, _, began in conflicts.values() for commit in (ended, began)})
    stamps = git.check("show", "-s", "--format=%H %ct", *commits).text.split()
    days = {stamps[at]: ledger.utc_day(ledger.committed_at(stamps[at + 1])) for at in range(0, len(stamps), 2)}
    total = _first_parent_count(git, base)
    after = {ended: _first_parent_count(git, f"{ended}..{base}") for ended in {found[1] for found in conflicts.values()}}
    horizon = min(sorted(after), key=lambda commit: after[commit])
    return HistoryReport(registry, tuple(sorted(conflicts.items())), days, horizon, after[horizon], total)


def _first_parent_count(git: Git, revisions: str) -> int:
    return int(git.check("rev-list", "--first-parent", "--count", revisions).text.strip())


def history_refusal(git: Git, registry: Registry, base: str, conflicts: dict[int, tuple[str, str, str, str]],
                    start: str | None) -> TesseraError:
    """The refusal of a history read that found `conflicts` (ADR-5.2): one `E-HISTORY-NUMBER` per number, ascending,
    the last followed by the `history:` line; the report under `history` beside the error."""
    report = history_report(git, registry, base, conflicts)
    findings = [history_number_error(registry, number, found, start, report.days) for number, found in report.numbers]
    findings[-1] = replace(findings[-1], after=report.line())
    return TesseraError(findings if len(findings) > 1 else findings[0], {"history": report.to_json()})


def reused_error(registry: Registry, number: int, commit: str, found: tuple[str, str, str, str] | None) -> Diagnostic:
    """`E-HISTORY-REUSED` (ADR-5.2): the reused table names for `number` a commit that is no first-parent commit
    deleting a file that states it; its next names the deletion the read finds, `found`'s, else the entry's removal."""
    where = f"registries.{registry.key}.reused.{number}"
    remedy = (f'set {where} = "{found[1]}", the commit that deleted its earlier document' if found is not None else
              f"remove {where}: the history read gives {number} to one document")
    return Diagnostic("E-HISTORY-REUSED", f"{REGISTRIES_FILE}#{where}",
                      f"{registry.entry_id(number)}: commit {commit[:12]} deletes no file that states {number}",
                      "the commit that deleted the number's earlier document", commit[:12], remedy,
                      path=REGISTRIES_FILE)


def _path_bytes(path: str) -> bytes:
    return path.encode("utf-8", "surrogateescape")


def _name_status(out: bytes) -> list[tuple[str, list[tuple[str, str]]]]:
    """Each commit of a `log --name-status -z --format=%x01%H` output, in its order, with its (status, path) pairs."""
    commits: list[tuple[str, list[tuple[str, str]]]] = []
    tokens = out.split(b"\0")
    position = 0
    while position < len(tokens):
        token = tokens[position].lstrip(b"\n")
        position += 1
        if token.startswith(b"\x01"):
            commits.append((token[1:].decode("ascii"), []))
        elif token and commits:
            commits[-1][1].append((token.decode("ascii"), tokens[position].decode("utf-8", "surrogateescape")))
            position += 1
    return commits


UNDECLARED = "undeclared"
EMPTY = "empty"
UNACCEPTED = "refused"


def withdrawal(git: Git, head: ledger.LedgerHead) -> str:
    """What convergence makes of an undeclared ledger: `empty` when it owns no number, `refused` while it
    holds an active row or records no prefix to guard, else `undeclared`: no longer declared, its prefixes
    guarded."""
    if not git.has_parent(head.commit) and not head.rows:
        return EMPTY
    if any(row.state == ledger.ACTIVE for row in head.rows) or not head.prefixes:
        return UNACCEPTED
    return UNDECLARED


def declaring_table(key: str, head: ledger.LedgerHead) -> str:
    """The table of the configuration file that declares the ledger `key` whose head is `head`:
    `[global]`, with its `key` unless the default, for the global registry's ledger, else `[registries.<key>]`, which
    holds the registry's storage."""
    if head.binds_names:
        return "[global]" + ("" if key == GLOBAL_KEY else f" with key = {toml_in_next(key, 'the key named above')}")
    return f"[registries.{key_in_next(key)}]"


def taken_over(state: DesiredState, key: str, head: ledger.LedgerHead) -> str | None:
    """The table of `state` that declares `key` for the other kind of registry than the one `head` was written by, the
    global registry's Ledger, which binds names, or a Registry's, which binds none: that declaration drops the Registry
    the Ledger numbers as its removal does (ADR-1.2), and would write one Ledger over the other's. None where the kinds
    agree, where `state` declares no such key, and for a Ledger of neither kind yet: one with no row, or whose every
    row is a number released as unknown, the one row with no locator, which names no document and no name."""
    if not any(row.locator for row in head.rows):
        return None
    if not state.declares_ledger(key) or head.binds_names == (key not in state.registries):
        return None
    return "[global]" if key not in state.registries else f"[registries.{key_in_next(key)}]"


def taken_message(key: str, head: ledger.LedgerHead) -> str:
    """What `E-CONVERGE-REMOVED` says of a key given to the other kind of registry (`taken_over`) once no row of its
    Ledger is active (ADR-1.2, *A key keeps its kind*)."""
    return (f"the key {key} names the ledger of {declaring_table(key, head)}, whose numbers would read as those of "
            "another kind of registry")


def taken_next(taker: str) -> str:
    return f"give {taker} another key"


def removal_next(key: str, head: ledger.LedgerHead, active: str, taker: str | None = None) -> str:
    """The `next:` of a Registry whose declaration is removed while its Ledger holds the active Entry `active`
    (ADR-23.2.6, `E-CONVERGE-REMOVED`): the declaration restored, which keeps every Entry; else the rows ended first,
    on a branch that still declares the Registry, landed and recorded before the removal, since a drafted line names
    no Registry the removing tree declares (ADR-34.2.9) and the gate reads the shared Ledger. Where `taker`, a table,
    was given the key (`taken_over`), the restore gives it another."""
    table = declaring_table(key, head)
    freed = f", and give {taker} another key" if taker is not None else ""
    kept, named = (in_next(active, "the Entry named above"), active) if head.prefixes else (active, Blank(active))
    return (f"restore {table} in {REGISTRIES_FILE}, which keeps {kept}{freed}; to remove {in_next(key, 'it')} instead, first end each "
            f"active Entry on a branch that still declares it: {command('tessr retire', [named], '--force')}; land that branch, then "
            f"record it: tessr sync; once it is recorded, remove {table}")


def granted_nothing(git: Git, state: DesiredState, key: str, head: ledger.LedgerHead) -> bool:
    """Whether the ledger `key`, whose head is `head`, granted no number by the facts held in refs by which `tessr
    purge` leaves no floor: no commit beyond its first, no row, and no reset ref, this clone's
    `refs/tessera/reset/<key>/*` or, from a remote, its view of the remote's."""
    if git.has_parent(head.commit) or head.rows:
        return False
    prefixes = [f"{ledger.RESET_PREFIX}{key}/"]
    if not state.local_mode:
        prefixes.append(f"{ledger.FETCHED_RESET_PREFIX}{state.remote}/{key}/")
    return not any(ledger.ref_epoch(prefix, name) is not None for prefix in prefixes for name in git.refs(prefix))


def never_granted(git: Git, state: DesiredState, registry: Registry, head: ledger.LedgerHead) -> bool:
    """Whether the Ledger of `registry`, whose head is `head`, has granted no number (ADR-8.2): no row, its counter at
    `counter_start - 1`, and no epoch of it recorded, this clone's `refs/tessera/reset/<key>/*` or its view of the
    remote's. Its commits may record a prefix or a horizon: those grant nothing."""
    if head.rows or head.counter != registry.counter_start - 1:
        return False
    prefixes = [f"{ledger.RESET_PREFIX}{registry.key}/"]
    if not state.local_mode:
        prefixes.append(f"{ledger.FETCHED_RESET_PREFIX}{state.remote}/{registry.key}/")
    return not any(ledger.ref_epoch(prefix, name) is not None for prefix in prefixes for name in git.refs(prefix))


def grantless_projection(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, tree: Tree,
                         floor: int | None, base: str | None, cleared: int | None) -> Initial | None:
    """The projection of a Ledger that has granted no number over `tree` (ADR-8.2): the initial commit convergence
    would write for it (`initial`), when it decides every number that a candidate of the storage states, each adopted at
    that number, one with none left as it is; None when it does not, a File registry's row unnumbered, refused or repeated,
    or when computing it refuses, a number stated twice among them: the Ledger is then read as it stands."""
    try:
        first = initial(git, index, registry, state.text, tree, floor, base, state.horizon, cleared=cleared)
    except TesseraError:
        return None
    adopted = {registry.repo_path(row.locator) for row in first.rows if row.state == ledger.ACTIVE}
    judged = judge(git, registry, None, tree, index)
    if not adopted or any(
            member not in adopted and (registry.is_file or registry.read(registry.locator(member)).kind == NUMBERED)
            for member in judged.candidates) or (
            judged.rows is not None and (judged.rows.errors or judged.rows.duplicates)):
        return None
    return first


@dataclass(frozen=True)
class Guard:
    """A ledger that records a prefix: its key, whether it is undeclared, whether it is undeclared and granted no
    number (`granted_nothing`), the table that declares it again when it is undeclared (else None), and, where
    another ledger records the prefix too, whether it owns it (`ledger.owned_prefixes`); None where it alone records
    it."""

    owner: str
    undeclared: bool
    empty: bool
    table: str | None
    owns: bool | None = None


def prefix_guards(git: Git, state: DesiredState, heads: dict[str, str]) -> dict[str, tuple[Guard, ...]]:
    """Every prefix a ledger records, with every ledger that records it, in key order: a declared ledger's prefixes,
    its former ones included, and every undeclared ledger's, one that owns no number included. Where two
    ledgers record a prefix, each says whether it owns it (ADR-1.2). The `prefixes` records are those `check` reads
    (`ledger.recorded_prefixes`); only the whole head of a ledger that records another prefix than the one its key is
    declared under is read, by one batch, and a ref that holds no ledger records none."""
    declared = _prefixes(state)
    recorded = {key: prefixes for key, prefixes in ledger.recorded_prefixes(git, heads).items() if prefixes}
    others = [key for key in sorted(recorded) if recorded[key] != (declared.get(key),)]
    read = ledger.read_heads(git, [heads[key] for key in others]) if others else {}
    recorded = {key: prefixes for key, prefixes in recorded.items() if key not in others or read[heads[key]] is not None}
    owners = ledger.prefix_owners(git, heads, recorded)
    guarded: dict[str, list[Guard]] = {}
    for key in sorted(recorded):
        head = read[heads[key]] if not state.declares_ledger(key) else None
        empty = head is not None and granted_nothing(git, state, key, head)
        table = declaring_table(key, head) if head is not None else None
        for prefix in recorded[key]:
            owns = key in owners[prefix] if prefix in owners else None
            guarded.setdefault(prefix, []).append(Guard(key, head is not None, empty, table, owns))
    return {prefix: tuple(guards) for prefix, guards in guarded.items()}


def prefix_error(key: str, prefix: str, guarded: dict[str, tuple[Guard, ...]],
                 table: str | None = None) -> TesseraError | None:
    """`E-CONVERGE-PREFIX` when the ledger `key` may not take the prefix `prefix`, else None; `table` is the declaring
    table, `registries.<key>` unless named (`global` for the global registry). A prefix one ledger alone records is
    that ledger's, its own or another's; where two record it, only an owner counts, and one that only records it is
    inert (ADR-1.2): a registry may keep or take again a prefix its own ledger records unless another ledger owns it,
    and a prefix two ledgers own refuses the registry that declares it, naming them. An undeclared ledger's prefix is
    freed by purging that ledger."""
    guards = guarded.get(prefix, ())
    table = table or f"registries.{key}"
    if len(guards) >= 2:
        owning = [guard for guard in guards if guard.owns]
        if len(owning) >= 2:
            refs = [ledger.ledger_ref(guard.owner) for guard in owning]
            return fail("E-CONVERGE-PREFIX", f"{table}.prefix",
                        f"the prefix {prefix} names numbers granted by {count_word(len(refs))} ledgers, {listed(refs)}",
                        "a prefix one ledger granted numbers under", f'prefix = "{prefix}" under {table}',
                        f"declare {key} under another prefix, then rewrite each {prefix} token to the id it means",
                        path=NOWHERE)
        blocking = [guard for guard in owning if guard.owner != key]
    else:
        blocking = [guard for guard in guards if guard.owner != key]
    if not blocking:
        return None
    guard = blocking[0]
    owner = guard.owner
    if guard.undeclared:
        recorded = (f"the undeclared registry {owner}, whose ledger {ledger.ledger_ref(owner)} granted no number"
                    if guard.empty else
                    f"the registry {owner}, no longer declared, whose ledger {ledger.ledger_ref(owner)} granted its ids")
        return fail("E-CONVERGE-PREFIX", f"{table}.prefix", f"the prefix {prefix} is recorded by {recorded}",
                    "a prefix no other ledger records", f'prefix = "{prefix}" under {table}',
                    f"if it is that registry: declare it again in {guard.table}; if nothing cites that ledger's ids: "
                    f"tessr ledger purge {operand(owner)} --plan; if something does: choose another prefix", path=NOWHERE)
    return fail("E-CONVERGE-PREFIX", f"{table}.prefix",
                f"the prefix {prefix} is recorded by the registry {owner}, whose ledger "
                f"{ledger.ledger_ref(owner)} granted its ids under it",
                "a prefix no other ledger records", f'prefix = "{prefix}" under {table}',
                "choose another prefix", path=NOWHERE)


def count_word(number: int) -> str:
    """`number` as a word when it is small, as prose writes a count."""
    words = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    return words[number] if number < len(words) else str(number)


def listed(items: list[str]) -> str:
    """`items` in prose: `a`, `a and b`, `a, b and c`."""
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def declarations(state: DesiredState) -> list[tuple[str, str, str]]:
    """Each declared Ledger's key, prefix and table, the registries' in key order and then the Global registry's."""
    return [*((key, registry.prefix, f"registries.{key}") for key, registry in sorted(state.registries.items())),
            *([(state.names.key, state.names.prefix, "global")] if state.names is not None else [])]


def prefix_refusals(git: Git, state: DesiredState, heads: dict[str, str],
                    keys: frozenset[str] | None = None) -> list[tuple[str, TesseraError]]:
    """Every declared ledger's `E-CONVERGE-PREFIX` (`prefix_error`), by key, the registries' in key order and then the
    global registry's, against the ledger heads `heads`; only those of `keys` when given. Convergence refuses the
    first, and `check` reports each one of a ledger it holds, from the same facts (ADR-1.2)."""
    guarded = prefix_guards(git, state, heads)
    out = []
    for key, prefix, table in declarations(state):
        if keys is not None and key not in keys:
            continue
        refusal = prefix_error(key, prefix, guarded, table)
        if refusal is not None:
            out.append((key, refusal))
    return out


def copy_refusals(allocator: Allocator, state: DesiredState, heads: dict[str, str], own: dict[str, str],
                  starting: Iterable[str], fetched: bool = True) -> dict[str, TesseraError]:
    """What a copy of a Ledger under another name refuses, by the declared Registry it stops, and no other (ADR-1.2): the one
    whose ref, or whose own ref that waits to be published, is a copy; one of `starting` that has no Ledger while a copy
    names its key; and one that would take a prefix only a copy records. `heads`, the Ledger heads by key, `own`, this
    clone's own refs; `fetched`, whether this run read the view from the remote."""
    listed = allocator.listed()
    waiting, unpublished = allocator.own_ledgers(own)
    held = allocator.copies(listed)
    if not held and not unpublished:
        return {}
    out: dict[str, TesseraError] = {}
    for key, prefix, table in declarations(state):
        head = heads.get(key) or waiting.get(key)
        left = allocator.left_of(key, listed) if head is None and key in starting else []
        if key in held or left:
            out[key] = allocator.copy_refusal(held.get(key) or left[0], listed=listed if fetched else None)
        elif key in unpublished:
            out[key] = allocator.copy_refusal(unpublished[key], own=True, listed=listed if fetched else None)
        elif head is not None or key in starting:
            read = ledger.read_head(allocator.git, head) if head is not None else None
            refused = allocator.prefix_refusal(key, prefix, table, read) if head is None or read is not None else None
            if refused is not None:
                out[key] = refused
    return out


def _check_undeclared(git: Git, state: DesiredState, heads: dict[str, str]) -> None:
    """Refuse an undeclared ledger convergence cannot accept, and a declared prefix `prefix_error` refuses (ADR-1.2)."""
    for registry in sorted(heads):
        with converging(registry):
            check_unaccepted(git, state, registry, heads[registry])
    refusals = prefix_refusals(git, state, heads)
    if refusals:
        key, refusal = refusals[0]
        raise ConvergenceRefusal(refusal, key)


def check_unaccepted(git: Git, state: DesiredState, registry: str, commit: str) -> None:
    """Refuse an undeclared ledger convergence cannot accept, one whose key the other kind of registry took included
    (`taken_over`)."""
    head = ledger.read_head(git, commit)
    taker = taken_over(state, registry, head) if head is not None else None
    if head is None or state.declares_ledger(registry) and taker is None:
        return
    ref = ledger.ledger_ref(registry)
    active = [row for row in head.rows if row.state == ledger.ACTIVE]
    if active:
        names = [f"{head.prefixes[-1]}-{row.number}" if head.prefixes else f"number {row.number}" for row in active]
        table = declaring_table(registry, head)
        raise fail("E-CONVERGE-REMOVED", ref, "an undeclared registry still holds an active row",
                   f"{table} declared, or every row retired",
                   f"{', '.join(names)} active" + (f", and the key {registry} given to {taker}" if taker else ""),
                   removal_next(registry, head, names[0], taker))
    if taker is not None:
        raise fail("E-CONVERGE-REMOVED", ref, taken_message(registry, head), "a key whose Ledger holds no row",
                   f"the key {registry} given to {taker}", taken_next(taker))
    if withdrawal(git, head) == UNACCEPTED:
        raise fail("E-CONVERGE-REMOVED", ref,
                   "an undeclared registry's ledger records no prefix, so no longer declaring it could not guard it",
                   "a ledger head with a prefixes record", f"a ledger at counter {head.counter} without one",
                   f"restore {declaring_table(registry, head)} on the default branch and converge once, which "
                   "records its prefix, then remove its declaration")


def _floor_binding(key: str, prefix: str, counter_start: int, head: ledger.LedgerHead, held: ledger.Floor | None,
                   table: str) -> int | None:
    """The counter a ledger switching onto `prefix` takes under its floor (ADR-13.2): None when no floor
    holds the prefix, the floor when the ledger has granted no number; any other ledger is refused. `table` is the
    declaring table. The refusal's way out is another prefix, or the move of the horizon to the commit the floor's last
    purge read, the one act that frees the floor's numbers (ADR-6.2); a floor whose purges a build before the horizon
    wrote names no such commit, and its way out is another prefix."""
    if held is None:
        return None
    floor = held.counter
    if head.counter == counter_start - 1 and not head.rows:
        return max(head.counter, floor)
    ref = f"{ledger.FLOOR_PREFIX}{prefix}"
    raise fail("E-CONVERGE-PREFIX", f"{table}.prefix",
               f"the prefix {prefix} is held by the floor {ref} at {floor}, and the ledger "
               f"{ledger.ledger_ref(key)} has granted numbers up to {head.counter}, which would read as ids "
               "the purged registry granted",
               "a prefix no floor holds, or a ledger that has granted no number",
               f'prefix = "{prefix}" under {table}, floor {ref} at {floor}',
               _floor_way_out(held))


def _floor_way_out(held: ledger.Floor) -> str:
    """`E-CONVERGE-PREFIX`'s `next:`: another prefix, or the horizon moved to the commit the floor's last purge read."""
    read = held.purged[-1][3] if held.purged else None
    if read is None:
        return "choose another prefix"
    return f"if nothing cites the purged ids: tessr setup horizon {read}; if something does: choose another prefix"


@dataclass(frozen=True)
class Evidence:
    """A number a Ledger granted that no Ledger this clone can read holds (ADR-2.2): `number`, the greatest a commit
    after the Registry's declaration `declared` added to its storage above every counter a record keeps, and `added`,
    the commit that added it."""

    number: int
    added: str
    declared: str


def _registry_tables(git: Git, commits: list[str]) -> dict[str, frozenset[str] | None]:
    """The key of each table `[registries.<key>]` in the configuration of each of `commits`, none where it holds no
    configuration; None where the file is no TOML."""
    found = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in commits])
    read = {data: _tables_of(data) for data in set(found.values())}
    return {commit: read[found[f"{commit}:{REGISTRIES_FILE}"]] for commit in commits}


def _tables_of(data: bytes | None) -> frozenset[str] | None:
    if data is None:
        return frozenset()
    try:
        tables = toml.loads(data.decode("utf-8")).get("registries")
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return None
    return frozenset(key for key, table in tables.items() if isinstance(table, dict)) if isinstance(tables, dict) \
        else frozenset()


def declared_at(git: Git, state: DesiredState, key: str) -> str | None:
    """D of ADR-2.2: the newest first-parent commit of the Default branch, from the start in force, whose configuration
    declares `key` while its first parent's does not; the start, or the root with none, when every commit down to it
    declares it. A commit declares `key` where its configuration holds the table, whatever its schema and whether or not
    this build reads the rest; one that is no TOML says neither and is passed over. None where no commit declares `key`,
    as a branch that declares it finds before it lands, and while the Default branch has no commit."""
    if state.coordinate is None:
        return None
    walked = git.check("rev-list", "--first-parent", state.coordinate).text.split()
    if state.horizon is not None and state.horizon in walked:
        walked = walked[:walked.index(state.horizon) + 1]
    tables = _registry_tables(git, walked)
    said = [commit for commit in walked if tables[commit] is not None]
    for commit, before in zip(said, said[1:]):
        if key in tables[commit] and key not in tables[before]:
            return commit
    return walked[-1] if not said or key in tables[said[-1]] else None


def absent_evidence(git: Git, index: DerivedIndex, state: DesiredState, registry: Registry, floor: int | None,
                    cleared: int | None) -> Evidence | None:
    """ADR-2.2's evidence for `registry`, which has no Ledger: the greatest number a first-parent commit of the Default
    branch after D (`declared_at`) adds to the Registry's storage, that D's tree does not state, above the prefix's
    `floor` and the counter the clear's witness records (`cleared`, as read where the start in force reads it), with
    the oldest such commit; None when there is none."""
    declared = declared_at(git, state, registry.key)
    if declared is None:
        return None
    above = max(held for held in (floor, cleared, 0) if held is not None)
    added = additions(git, index, registry, declared, state.coordinate, state.default_branch)
    above_all = [number for number in added if number > above]
    if not above_all:
        return None
    number = max(above_all)
    return Evidence(number, added[number], declared)


def additions(git: Git, index: DerivedIndex, registry: Registry, since: str | None, tip: str, branch: str
              ) -> dict[int, str]:
    """Each number a first-parent commit of `tip` after `since`, or after nothing when None, adds to the storage of
    `registry` and `since`'s tree does not state, with the oldest such commit. Refused to a command that gives numbers
    while a version of a File registry's file is not read (`leftout.needed`); `tip` is that of `branch`."""

    def stated(commit: str) -> set[int]:
        spec = f"{commit}:{registry.object_path}"
        found = git.object_ids([spec])[spec]
        return stated_numbers(git, index, registry, commit, *found) if found is not None else set()

    seen = stated(since) if since is not None else set()
    added: dict[int, str] = {}
    later = git.check("rev-list", "--first-parent", "--reverse", f"{since}..{tip}" if since is not None else tip, "--",
                      registry.path).text.split()
    for commit in later:
        for number in stated(commit) - seen:
            added.setdefault(number, commit)
        seen |= set(added)
    if registry.is_file:
        _all_read(git, tip, [leftout.Place(registry.path, commit) for commit in (since, *later) if commit], branch)
    return added


ABSENT_EXPLAINED = "tessr explain E-ALLOC-ABSENT gives the other ways out"


def absent_refusal(git: Git, state: DesiredState, registry: Registry, evidence: Evidence) -> TesseraError:
    """`E-ALLOC-ABSENT` (ADR-2.2): no Ledger of `registry` on the remote, or in Local mode in the clone, though the
    history shows one granted `evidence`'s number. Its `next:` brings the ledgers first (`forks.holder_next`), else the rename
    of the fork and the addition of the repository forked, fetched and its HEAD recorded by git, which records a remote's
    refs itself (ADR-26.2.3); in Local mode, the clone that holds them."""
    entry_id = registry.entry_id(evidence.number)
    ref = ledger.ledger_ref(registry.key)
    history = (f"the default branch added {entry_id} at {evidence.added[:12]} after declaring the registry at "
               f"{evidence.declared[:12]}")
    if state.local_mode:
        return fail("E-ALLOC-ABSENT", ref, f"this clone holds no ledger of registry {registry.key}, though {history}: "
                    "a new ledger would grant again every number granted there and never landed; if no clone holds them, "
                    f"{ABSENT_EXPLAINED}",
                    f"the ledger that granted {entry_id}", f"no ref of registry {registry.key} in this clone",
                    "work in the clone that holds this repository's ledgers")
    remote = state.remote
    return fail("E-ALLOC-ABSENT", ref, f"{remote} holds no ledger of registry {registry.key}, though {history}: a "
                "ledger granted it on another remote, as a fork's upstream holds its ledgers, and a new ledger would "
                f"grant again every number granted there and never landed; if {remote} is no fork, {ABSENT_EXPLAINED}",
                f"the ledger that granted {entry_id}",
                f"no ref of registry {registry.key} on {remote}", holder_next(git, state, ref) or forked_next(remote))


@dataclass(frozen=True)
class Word:
    """What whoever owns the numbers said (ADR-2.2, AC-627), each word of the Ledger it names alone:
    `answered`, the ledgers named by the question somebody answered `y`; `typed`, those `--new-ledger` names, which alone
    starts one where the clone sees that its numbers are taken; `returned`, the ledgers that are gone and that somebody
    answered `y` to put back, each with the head the question spoke of (`returning.Absent.word`), which starts none."""

    answered: frozenset[str] = frozenset()
    typed: frozenset[str] = frozenset()
    returned: frozenset[str] = frozenset()


NO_WORD = Word()


@dataclass(frozen=True)
class Starting:
    """The ledgers a command starts where they are missing: `keys`, those it would write in, every other one left to
    wait; `word`, what was said of them; `asks`, the command that asks for it at a terminal, computed for a refusal
    alone."""

    keys: frozenset[str]
    word: Word
    asks: Callable[[], str]


class Waiting(TesseraError):
    """The missing ledgers `keys` a command would start and may not (ADR-2.2), none of them started: the refusal of every
    command that would write in one; `question`, what a terminal is asked in its place, None where the clone sees that
    their numbers are taken; `history`, the lines that come before it, on each
    number that the history alone bears and that the first one follows (`_said_first`)."""

    def __init__(self, refused: TesseraError, keys: list[str], question: str | None = None, history: tuple[str, ...] = ()):
        super().__init__(refused.diagnostics if refused.is_list else refused.diagnostics[0], refused.extra, refused.listing)
        self.keys, self.question, self.history = keys, question, history

    @property
    def words(self) -> tuple[str, ...]:
        """What a plan shows of the question, line by line."""
        return *self.history, *((self.question,) if self.question is not None else ())

    def asked(self) -> dict[str, list[str]]:
        return {"ledgers": self.keys, **({"history": list(self.history)} if self.history else {})}

    def answered(self, word: Word) -> Word:
        return replace(word, answered=word.answered | set(self.keys))


def _said_first(registry: Registry, first: Initial) -> tuple[Registry, ledger.Row] | None:
    """The row of the number that the first of `registry` follows, where the history alone bears it (ADR-26.2.21); None where
    a file, a floor or `counter_start` gives it."""
    last = max(first.rows, key=lambda row: row.number, default=None)
    if last is None or last.state != ledger.REMOVED or last.removed_by is None or last.number != first.counter \
            or last.number <= first.base:
        return None
    return registry, last


def _follows(registry: Registry, last: ledger.Row) -> str:
    """The line on `last`, which the first number of `registry` follows."""
    return (f"the next number of {registry.key} will be {last.number + 1}: {registry.repo_path(last.locator)} stated "
            f"{last.number} until commit {last.removed_by[:12]}")


def _way_out(registry: Registry, last: ledger.Row) -> str:
    """The way out where the number of `last` was written by mistake."""
    return (f"if {last.number} was a mistake, land [registries.{key_in_next(registry.key)}.reused] {last.number} = "
            f"{toml_in_next(last.removed_by, 'the commit named above')} in {REGISTRIES_FILE} first")


def _unworded(git: Git, state: DesiredState, keys: list[str], asks: str, said: list[tuple[Registry, ledger.Row]]) -> Waiting:
    """`E-ALLOC-ABSENT` for the missing ledgers `keys`, located at the first, and its question, unless another remote of
    the clone holds one, whose `next:` then brings the ledgers and leaves nothing to ask. `said`, each number that the
    history alone bears (`_said_first`): its line comes before the question, with its way out, and the refusal carries both."""
    where = "this clone" if state.local_mode else state.remote
    named = ", ".join(keys)
    refs = [ledger.ledger_ref(key) for key in keys]
    held = None if state.local_mode else holder_next(git, state, *refs)
    refused = fail("E-ALLOC-ABSENT", refs[0], f"{where} holds no ledger of {named}, and nothing here shows that these "
                   "numbers are new: ask the repository's owner", f"a ledger of {named} on {where}",
                   "; ".join([f"no ref of {named} on {where}", *(_follows(registry, last) for registry, last in said)]),
                   held or "".join(f"{_way_out(registry, last)}; " for registry, last in said) + f"if a ledger ever gave numbers of {named}: tessr explain E-ALLOC-ABSENT; if none did, the "
                           f"owner of these numbers starts one at a terminal: {asks}")
    if held is not None:
        return Waiting(refused, keys)
    url = "" if state.local_mode else f" ({stripped(git.check('remote', 'get-url', '--', state.remote).text.strip())})"
    there = "here" if state.local_mode else "there"
    return Waiting(refused, keys, visible(f"{where}{url} holds no ledger of {named}. Start their numbers {there}? Answer no in a "
                    "fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner "
                    "of these numbers answers: an agent stops and asks its user. [y/N]"),
                   tuple(visible(line) for registry, last in said
                         for line in (_follows(registry, last), f"next: {_way_out(registry, last)}")))


def _prefixes(state: DesiredState) -> dict[str, str]:
    return {**{key: registry.prefix for key, registry in state.registries.items()},
            **({state.names.key: state.names.prefix} if state.names is not None else {})}


def require_word(git: Git, index: DerivedIndex, state: DesiredState, allocator: Allocator, missing: list[str],
                 starting: Starting) -> dict[str, Evidence | None]:
    """The one gate every Ledger is started through (ADR-2.2, AC-627): `missing`, those a command would start.
    A floor ref that refuses one (`Allocator.floor_refusal`) comes first, since no word lifts it; then
    `E-RESOLVE-SHALLOW` in a clone that lacks history down to the start in force, where a landed number may lie. Refused `E-ALLOC-ABSENT` where the history shows that another Ledger granted a number of one (`absent_evidence`) and
    nobody typed its word, before anybody is asked; so is a clone whose record of the remote's default branch is stale
    (`Allocator.confirm_default_branch`); then those nobody gave a word for, what their initialisation would be refused for
    first (`initial`), since a word that leads to a refusal is not worth asking for. Each refusal is `Waiting`. Returned, the evidence of
    each, for the notice of a word typed over it."""
    floor_refs = allocator.floor_refs()
    prefixes = _prefixes(state)
    for key in missing:
        blocked = allocator.floor_refusal(key, prefixes[key], read=floor_refs)
        if blocked is not None:
            raise blocked
    cut = history_cut(git, state.coordinate, state.horizon)
    if cut is not None:
        raise Waiting(TesseraError(shallow_error(ledger.ledger_ref(missing[0]),
                                                 f"whether the numbers of {', '.join(missing)} are taken", cut)), missing)
    floors = allocator.floors(read=floor_refs)
    evidences: dict[str, Evidence | None] = {}
    for key in missing:
        registry = state.registries.get(key)
        floor = floors.get(registry.prefix) if registry is not None else None
        try:
            with leftout.giving():
                evidences[key] = None if registry is None else absent_evidence(
                    git, index, state, registry, floor.counter if floor is not None else None,
                    cleared_counter(git, state, registry.prefix))
        except leftout.Unread as refused:
            raise Waiting(refused, missing) from refused
        if evidences[key] is not None and key not in starting.word.typed:
            raise Waiting(absent_refusal(git, state, registry, evidences[key]), missing)
    waiting = [key for key in missing if key not in starting.word.typed | starting.word.answered]
    if waiting:
        committed, said = CommitTree(git, DEFAULT, state.coordinate), []
        for registry in [state.registries[key] for key in waiting if key in state.registries]:
            floor = floors.get(registry.prefix)
            try:
                cleared = cleared_counter(git, state, registry.prefix)
                with leftout.giving():
                    first = initial(git, index, registry, state.text, committed, floor.counter if floor is not None else None,
                                    state.coordinate, state.horizon,
                                    ledger.held_purge(git, floors, registry.prefix, registry.key, cleared), cleared,
                                    state.default_branch)
            except TesseraError as refused:
                raise Waiting(refused, missing) from refused
            if (found := _said_first(registry, first)) is not None:
                said.append(found)
        if not state.local_mode:
            allocator.confirm_default_branch()
        raise _unworded(git, state, waiting, starting.asks(), said)
    return evidences


def allow_storage(git: Git, state: DesiredState | None, key: str, path: str, is_file: bool,
                  then: Callable[[str], str] | None = None) -> None:
    """Refuse a command that would write a document of the Registry `key` at `path`, its folder or a file of its rows,
    before it takes a number, where a link leads there (ADR-40.2.6): out of the clone, as `ownfiles` says;
    inside it, `E-CONVERGE-PATH`, its `next:` what `then` says of the true path, else that path declared, or, where the
    configuration takes no such path, the link undone."""
    kind = "file" if is_file else "folder"
    met = _linked(git, key, path, kind)
    if met is None:
        return
    true, unnamed = met.true, ""
    if met.nested or not _declarable(git, state, key, true):
        action, unnamed = _unlinked(met, kind if met.link == path else "folder"), _by(met, path)
    elif then is not None:
        action = then(true)
    else:
        assert state is not None
        there = f"the {kind} that the link leads to"
        to, files, branch = toml_in_next(true, there), in_next(true, there), branch_in_next(state.default_branch)
        declared = (f"put {to} in place of {toml_in_next(path, 'the path of the link')} in the files of [{GLOBAL_KEY}]"
                    if state.names is not None and key == state.names.key
                    else f"set path = {to} in [registries.{key_in_next(key)}.storage]")
        action = (f"{declared} of {REGISTRIES_FILE}, commit it with {files if is_file else f'every file of {files}'}, land "
                  f"that change on {branch}, then run the command again")
        unnamed = unrepeated(state.default_branch, "; the default branch is")
    raise fail("E-CONVERGE-PATH", key, f"a link leads to the {kind} that holds the registry's documents, and git lists no "
               "file through one", f"a {kind} that no link leads to", f"{visible(path)} leads to {visible(true) or '.'}{unnamed}", action)


def allow_row(git: Git, state: DesiredState | None, key: str, path: str) -> None:
    """`allow_storage` for a file that takes a row, and refused too where git records it as a link that it wrote as a plain
    file (`core.symlinks` false, as on Windows): git keeps it a link, so no reader would find the row. Elsewhere a plain
    file in the place of a link is a change that `check` reads and git takes."""
    allow_storage(git, state, key, path, True)
    if git.run("config", "--bool", "core.symlinks").stdout.strip() != b"false":
        return
    listed = git.check("ls-files", "-s", "-z", "--", Pathspec(f":(literal){path}")).stdout
    if listed.startswith(b"120000 "):
        out = command("git rm --cached", [path])
        raise fail("E-CONVERGE-PATH", key, "git records the file that holds the registry's rows as a link, and reads no row in "
                   "it", "a file, not a link", f"{visible(path)}, a link in git's index",
                   repair(f"{out}, put the rows in {file_in_next(path)} itself, then run the command again"))


def allow_documents(git: Git, key: str, paths: Iterable[str]) -> None:
    """`allow_storage` for the folder of each of `paths`, documents of the Registry `key` that a command will write or move,
    whose template can make one below the storage. No `path` declares that folder, so the link is to be undone. A name too
    long for the system stands nowhere: the title's own refusal tells."""
    for folder in dict.fromkeys(posixpath.dirname(path) for path in paths):
        met = None if oversized_component(folder) else _linked(git, key, folder, "folder")
        if met is not None:
            raise fail("E-CONVERGE-PATH", key, "a link leads to the folder of a document of the registry, and git lists no "
                       "file through one", "a folder that no link leads to",
                       f"{visible(folder)} leads to {visible(met.true) or '.'}{_by(met, folder)}", _unlinked(met, "folder"))


def _linked(git: Git, key: str, path: str, kind: str) -> ownfiles.Linked | None:
    try:
        return ownfiles.linked(git.worktree, path, kind)
    except OSError as refusal:
        raise fail("E-CONVERGE-PATH", key, f"the system does not say what stands at the {kind} of the registry's documents",
                   f"a path that this account may look at, for {visible(path)}", refusal.strerror or str(refusal),
                   "fix the permissions or change the storage path") from refusal


def _unlinked(met: ownfiles.Linked, kind: str) -> str:
    return repair(f"make {in_next(met.link, f'the {kind} named above')} a {kind} of the clone, not a link, then run the command again")


def _by(met: ownfiles.Linked, path: str) -> str:
    """What `found` adds where `_unlinked` cannot repeat the link, one above `path`."""
    return "" if met.link == path else unrepeated(met.link, " through the folder")


def _declarable(git: Git, state: DesiredState | None, key: str, path: str) -> bool:
    """Whether the configuration takes `path` as where the Registry `key` keeps its documents: a path that it can hold and,
    in the one of `state`, that no other Registry has."""
    from ..config.detect import PATH_KEY, set_storage_key

    if check_storage_path(path) is not None:
        return False
    if state is None or state.source is None or key not in state.registries:
        return True
    text = set_storage_key(state.source.decode("utf-8"), key, PATH_KEY, path)
    return not validate_documents({REGISTRIES_FILE: text.encode("utf-8")}, format_context(git))[1]


def plan(git: Git, index: DerivedIndex, state: DesiredState, allocator: Allocator, heads: dict[str, str],
         create_global: Callable[[int | None], Creation] | None, starting: Starting, confirm: bool = True
         ) -> tuple[list[Action], dict[str, TesseraError]]:
    """The actions convergence takes, and the refusal of each declared registry whose ref holds no ledger head
    of it (`ledger.foreign_head`, ADR-1.2): that registry is planned nothing, every other one converges, so the refusal
    is scoped to that registry, never to the verb. In remote mode, a plan that writes a ledger ref first asks the
    remote for its default branch, unless `confirm` is false: a mint's probe of the clone (ADR-2.2, *When a mint
    pushes first*) reads no network, and takes any action planned as a reason to fetch first. `create_global` computes
    the global ledger's creation on the default branch's commit from the prefix's floor (ADR-23.2.6); None when the
    configuration declares no global registry. A Registry a floor ref holding no floor commit of its prefix, or of a
    prefix its Ledger records, refuses (ADR-13.2) is refused the same way, every other one converging. Of the
    missing ledgers, those of `starting` alone are started, through `require_word`: where it refuses, none is, and its
    refusal (`Waiting`) is that of each. A Registry whose Ledger waits is planned nothing. A word typed for a Ledger that
    is not missing is refused `E-CLI-USAGE`; a probe asks nobody. The floors and the clear's witness this clone made in Local
    mode are read with the remote's, and published first (`Allocator.unpublished`)."""
    own = allocator.own_refs() if not state.local_mode else {}
    carried = allocator.carried(own)
    records = [Action(RECORDS, "", {"ref": ref, "prefix": floor.prefix, "counter": floor.counter})
               if (floor := ledger.read_floor(git, commit)) is not None else Action(RECORDS, "", {"ref": ref})
               for ref, (commit, _) in carried.items()]
    with overlaid({allocator.view_of(ref): commit for ref, (commit, _) in carried.items()}):
        actions, refused = _planned(git, index, state, allocator, heads, create_global, starting, confirm,
                                    own)
    if records and confirm and all(action.kind == "create-directory" for action in actions):
        allocator.confirm_default_branch()
    return records + actions, refused


def _planned(git: Git, index: DerivedIndex, state: DesiredState, allocator: Allocator, heads: dict[str, str],
             create_global: Callable[[int | None], Creation] | None, starting: Starting, confirm: bool,
             own: dict[str, str]) -> tuple[list[Action], dict[str, TesseraError]]:
    """`plan` on the refs it reads, `own` this clone's own refs where it has a remote."""
    local_ledgers = allocator.own_ledgers(own)[0]
    _check_undeclared(git, state, heads)
    witness = ledger.cleared_start(git, state.remote)
    if witness is not None and witness != state.horizon and (state.horizon is None
                                                             or not git.is_ancestor(witness, state.horizon)):
        found = (f"{state.horizon[:12]}, which does not descend from it" if state.horizon is not None
                 else "no [horizon] start in the configuration")
        raise fail("E-CONVERGE-START", ledger.cleared_ref(state.remote),
                   f"the witness of the last clear records the horizon {witness[:12]}, and the default branch's "
                   "configuration declares an older one, or none: a horizon never moves back",
                   f"[horizon] start at {witness[:12]} or a commit that descends from it", found, "tessr fix")
    floor_refs = allocator.floor_refs()
    held = allocator.floors(read=floor_refs)
    floors = {prefix: floor.counter for prefix, floor in held.items()}
    held_already = sorted(key for key in starting.word.typed if key in heads or key in local_ledgers)
    if held_already:
        again = " ".join(flagged("--new-ledger", key) for key in held_already)
        raise fail("E-CLI-USAGE", "--new-ledger", f"{', '.join(held_already)} already has its ledger, and --new-ledger "
                   "starts a missing one", "a registry with no ledger", ", ".join(held_already),
                   f"run it again without {again}")
    prefixes = _prefixes(state)
    copied = copy_refusals(allocator, state, heads, own, starting.keys)
    absent = [key for key in state.ledger_keys() if key not in heads and key not in local_ledgers]
    missing = [key for key in absent if key in starting.keys and key not in copied
               and allocator.floor_refusal(key, prefixes[key], heads, local_ledgers, read=floor_refs) is None]
    refused: dict[str, TesseraError] = {}
    evidences: dict[str, Evidence | None] = {}
    if confirm and missing:
        try:
            evidences = require_word(git, index, state, allocator, missing, starting)
        except Waiting as waiting:
            refused.update((key, waiting) for key in missing)
            missing = []
    committed = CommitTree(git, DEFAULT, state.coordinate)
    actions: list[Action] = []

    def blocked(key: str, prefix: str) -> bool:
        """Whether a floor ref holding no floor commit refuses the Registry `key` (`Allocator.floor_refusal`,
        ADR-13.2), its refusal recorded in `refused`, as for a ref holding no ledger head of it; or a copy does."""
        if key in copied:
            return True
        refusal = allocator.floor_refusal(key, prefix, heads, local_ledgers, read=floor_refs)
        if refusal is not None:
            refused[key] = refusal
        return refusal is not None

    for key, registry in state.registries.items():
        if blocked(key, registry.prefix):
            continue
        with converging(key):
            directory = Path(git.worktree) / registry.path
            above = [parent for parent in directory.parents if parent.is_relative_to(git.worktree)]
            for folder in (*above[:-1], *(() if registry.is_file else (directory,))):
                clonefiles.refuse_link(folder, "folder")
            if registry.is_file:
                blocker = next((parent for parent in above
                                if clonefiles.exists(parent) and not clonefiles.is_folder(parent)), None)
                if clonefiles.is_folder(directory) or blocker is not None:
                    raise fail("E-CONVERGE-PATH", key, "the file registry's file cannot be created at its storage path",
                               f"a file at {registry.path}, or nothing yet",
                               "a directory" if blocker is None else f"a file at {blocker.relative_to(git.worktree).as_posix()}",
                               "move that path away or change the storage path")
            else:
                blocker = next((parent for parent in [directory, *above]
                                if clonefiles.exists(parent) and not clonefiles.is_folder(parent)), None)
                if blocker is not None:
                    raise fail("E-CONVERGE-PATH", key, "the storage path cannot be a directory",
                               f"a directory at {registry.path}", f"a file at {blocker.relative_to(git.worktree).as_posix()}",
                               "move that file away or change the storage path")
                if not clonefiles.exists(directory) and (key in missing or key not in absent):
                    allow_storage(git, state, key, registry.path, False)
                    actions.append(Action("create-directory", key, {"path": registry.path}))
            def initialised() -> Action:
                cleared = cleared_counter(git, state, registry.prefix)
                evidence = evidences.get(key)
                with leftout.giving():
                    first = initial(git, index, registry, state.text, committed, floors.get(registry.prefix), state.coordinate,
                                    state.horizon, ledger.held_purge(git, held, registry.prefix, key, cleared), cleared,
                                    state.default_branch)
                detail = {"ref": ledger.ledger_ref(key), "commit": first.built.commit, "counter": first.counter,
                          "adopted": [{"id": registry.entry_id(row.number), "path": registry.repo_path(row.locator),
                                       "blob": row.blob} for row in first.rows if row.state == ledger.ACTIVE]}
                removed = [{"id": registry.entry_id(row.number), "path": registry.repo_path(row.locator),
                            "blob": row.blob, "removed_by": row.removed_by}
                           for row in first.rows if row.state == ledger.REMOVED]
                if removed:
                    detail["removed"] = removed
                if first.skipped:
                    detail["skipped"] = skipped_json(registry, first.skipped)
                if cleared is not None and cleared > max([registry.counter_start - 1, floors.get(registry.prefix) or 0,
                                                          *(row.number for row in first.rows)]):
                    detail["cleared"] = ledger.CLEARED_REF
                if evidence is not None:
                    detail["notice"] = (f"{key}: a new ledger, though {registry.entry_id(evidence.number)} was granted "
                                        "elsewhere: a number granted there and never landed may be granted again")
                return Action("init-ledger", key, detail, first.built, first)

            head = _ledger_actions(git, state.remote, actions, refused, key, heads, local_ledgers,
                                   initialised if key in missing else None)
            if head is not None and never_granted(git, state, registry, head):
                first = grantless_projection(git, index, state, registry, committed, floors.get(registry.prefix),
                                             state.coordinate, cleared_counter(git, state, registry.prefix))
                if first is not None:
                    actions.append(Action("adopt-ledger", key, {
                        "ref": ledger.ledger_ref(key), "counter": first.counter,
                        "adopted": [{"id": registry.entry_id(row.number), "path": registry.repo_path(row.locator),
                                     "blob": row.blob} for row in first.rows if row.state == ledger.ACTIVE],
                        **({"skipped": skipped_json(registry, first.skipped)} if first.skipped else {})},
                        first=first))
            if head is not None and registry.prefix not in head.prefixes:
                raised = _floor_binding(key, registry.prefix, registry.counter_start, head,
                                        held.get(registry.prefix), f"registries.{key}")
                detail = {"ref": ledger.ledger_ref(key), "prefix": registry.prefix,
                          **({"counter": raised} if raised is not None else {})}
                actions.append(Action("record-prefix", key, detail))
            _start_stamp(git, actions, key, head, state.horizon)
    if state.names is not None and not blocked(state.names.key, state.names.prefix):
        names = state.names
        with converging(names.key):
            def created() -> Action:
                first = create_global(floors.get(names.prefix))
                adopted = [{"id": names.entry_id(row.number), "path": row.locator, "blob": row.blob}
                           for row in first.rows]
                return Action("init-ledger", names.key, {"ref": ledger.ledger_ref(names.key), "commit": first.built.commit,
                                                         "counter": first.counter, "adopted": adopted,
                                                         "names": first.bound()}, first.built)

            head = _ledger_actions(git, state.remote, actions, refused, names.key, heads, local_ledgers,
                                   created if names.key in missing else None)
            if head is not None and names.prefix not in head.prefixes:
                raised = _floor_binding(names.key, names.prefix, 1, head, held.get(names.prefix), "global")
                detail = {"ref": ledger.ledger_ref(names.key), "prefix": names.prefix,
                          **({"counter": raised} if raised is not None else {})}
                actions.append(Action("record-prefix", names.key, detail))
            _start_stamp(git, actions, names.key, head, state.horizon)
    actions = [action for action in actions if action.registry not in refused]
    # After a missing Ledger that waits: its question is still asked, for it alone.
    refused.update((key, Waiting(refusal, [key]) if key in starting.keys else refusal) for key, refusal in copied.items())
    if confirm and not state.local_mode and any(action.kind != "create-directory" for action in actions):
        allocator.confirm_default_branch()
    return actions, refused


def _start_stamp(git: Git, actions: list[Action], key: str, head: ledger.LedgerHead | None, start: str | None) -> None:
    """Plan the stamp of the horizon `start` the Desired state declares on the ledger `key` whose head is `head`
    (ADR-6.2): one commit whose op is `start <sha>` when the head records another start that `start` descends from, or
    none; nothing when it records `start`, or when no head is judged. A `start` that does not descend from the one the
    head records, or no start beside a recorded one, would move the horizon back: refused `E-CONVERGE-START`."""
    if head is None or head.start == start:
        return
    if head.start is not None and (start is None or not git.is_ancestor(head.start, start)):
        found = (f"{start[:12]}, which does not descend from it" if start is not None
                 else "no [horizon] start in the configuration")
        raise fail("E-CONVERGE-START", ledger.ledger_ref(key),
                   f"the Ledger records the horizon {head.start[:12]}, and the default branch's configuration declares "
                   "an older one, or none: a horizon never moves back",
                   f"[horizon] start at {head.start[:12]} or a commit that descends from it", found,
                   "tessr fix")
    actions.append(Action("record-start", key, {"ref": ledger.ledger_ref(key), "start": start}))


def _ledger_actions(git: Git, remote: str, actions: list[Action], refused: dict[str, TesseraError], key: str,
                    heads: dict[str, str], local_ledgers: dict[str, str],
                    initialised: Callable[[], Action] | None) -> ledger.LedgerHead | None:
    """Plan the ledger `key`'s publication (a local ledger the remote does not hold yet) or its creation
    (`initialised()`, when no head exists; None for a Ledger that waits for a word), appending to `actions`; returns the head the later stamps judge, None when
    this plan writes the ledger or no head exists. A ref that holds no ledger head of `key`, a head with rows and no
    `granted` file among them (ADR-1.2), records its refusal in `refused` (`ledger.foreign_head`) and returns None."""
    ref = ledger.ledger_ref(key)
    remote_head = heads.get(key)
    local_head = local_ledgers.get(key)
    if local_head is not None:
        if remote_head is None or (remote_head != local_head and git.is_ancestor(remote_head, local_head)):
            resets = git.refs(f"{ledger.RESET_PREFIX}{key}/")
            actions.append(Action("publish-ledger", key, {"ref": ref, "commit": local_head,
                                                          "replaces": remote_head, "resets": resets}))
        elif remote_head != local_head and not git.is_ancestor(local_head, remote_head):
            raise fail("E-ALLOC-PUBLISH", ref,
                       "the remote holds a different history of this registry's ledger",
                       f"the local ledger {local_head} or a descendant of it", f"remote ledger {remote_head}",
                       f"the reset's plan joins both histories: tessr ledger reset {key} --plan --include {local_head}")
    elif remote_head is None and initialised is not None:
        actions.append(initialised())
    writes = any(action.registry == key and action.kind in ("init-ledger", "publish-ledger") for action in actions)
    if remote_head is None or writes:
        return None
    head = ledger.read_head(git, remote_head)
    refusal = ledger.foreign_head(git, remote, key, remote_head, head)
    if refusal is not None:
        refused[key] = refusal
        return None
    return head


def apply(git: Git, allocator: Allocator, actions: list[Action], heads: dict[str, str]) -> dict[str, str]:
    """`heads` after `actions`, each written in order; with floors or a witness to publish, the ledgers that wait go first,
    the first one's push carrying them, and with none they have a push of their own, before any Ledger starts."""
    if any(action.kind == RECORDS for action in actions):
        waiting = [action for action in actions if action.kind == "publish-ledger"]
        if not waiting:
            allocator.publish_records()
        actions = waiting + [action for action in actions if action.kind not in ("publish-ledger", RECORDS)]
    for action in actions:
        with converging(action.registry):
            heads = _apply_one(git, allocator, action, heads)
    return heads


def make_storage(worktree: Path, key: str, path: str) -> None:
    """Post: the storage folder `path` of the Registry `key` is there; or `E-CONVERGE-PATH`; a disk with no room
    is raised, the engine's to answer (`no_room`)."""
    try:
        ownfiles.entered(worktree, path, make=True).close()
    except OSError as exc:
        if no_room(exc):
            raise
        raise fail("E-CONVERGE-PATH", key, "the storage directory cannot be created", f"a directory at {path}", str(exc),
                   "fix the permissions or change the storage path") from exc


def _apply_one(git: Git, allocator: Allocator, action: Action, heads: dict[str, str]) -> dict[str, str]:
    if action.kind == "create-directory":
        make_storage(Path(git.worktree), action.registry, action.detail["path"])
    elif action.kind == "init-ledger":
        heads[action.registry] = allocator.initialise(action.registry, action.built)
    elif action.kind == "adopt-ledger":
        heads = _adopt_projection(allocator, action.registry, action.first, heads)
    elif action.kind == "record-prefix":
        heads = _record_prefix(allocator, action.registry, action.detail["prefix"], action.detail.get("counter"),
                               heads)
    elif action.kind == "record-start":
        heads = _record_start(allocator, action.registry, action.detail["start"], heads)
    elif action.kind == "record-removed":
        heads = _record_removed(allocator, action.registry, heads)
    elif action.kind == "publish-ledger":
        heads[action.registry] = allocator.publish(action.registry, action.detail["commit"], action.detail["replaces"],
                                                   action.detail["resets"])
    return heads


def _adopt_projection(allocator: Allocator, key: str, first: Initial, heads: dict[str, str]) -> dict[str, str]:
    """Write the projection `first` of a Ledger that has granted no number as its next commit (ADR-8.2): every row it
    adopts, each stated number, its counter and their grant day, op `adopt <n>…`, by compare-and-swap (ADR-2.2). A
    head that has granted a number since, as another clone's mint grants one, is left as it stands: each candidate is
    then an unregistered file, adopted by `tessr adopt`, which refuses a number taken."""

    def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, str]:
        if head.rows or head.counter != first.registry.counter_start - 1:
            return None, head.commit
        numbers = [row.number for row in first.rows if row.state == ledger.ACTIVE]
        built = allocator.child(head, first.counter, list(first.rows), ledger.adopt_op(numbers),
                                f"Adopt {', '.join(first.adopted)} into {key}\n",
                                dates={row.number: first.day for row in first.rows if first.day is not None},
                                claimed=frozenset(row.number for row in first.rows),
                                taken=partial(AdoptionPlan(first.registry, []).refused_place, head))
        return built, built.commit

    commit, _ = allocator.write({key: compute}, heads)[key]
    return {**heads, key: commit}


def _record_start(allocator: Allocator, key: str, start: str, heads: dict[str, str]) -> dict[str, str]:
    """Stamp the horizon `start` on a ledger head that records another (ADR-6.2): one commit, op `start <sha>`, whose
    `start` file holds it; nothing on a head that already records it."""

    def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, str]:
        if head.start == start:
            return None, head.commit
        built = allocator.child(head, head.counter, list(head.rows), f"start {start}\n",
                                f"Record horizon {start[:12]} of {key}\n", start=start)
        return built, built.commit

    commit, _ = allocator.write({key: compute}, heads)[key]
    return {**heads, key: commit}


def removed_actions(git: Git, state: DesiredState, allocator: Allocator, heads: Mapping[str, str]) -> list[Action]:
    """For each registry whose Ledger is one of `heads`, the record of the numbers that the default branch's history shows
    borne and gone and that no row holds (`Allocator.unrecorded`), each with the commit that removed it."""
    out = []
    for key, registry in sorted(state.registries.items()):
        head = ledger.read_head(git, heads[key]) if key in heads else None
        rows = allocator.unrecorded(head, head.counter) if head is not None else []
        if rows:
            out.append(Action("record-removed", key, {"ref": ledger.ledger_ref(key), "removed": [
                {"id": registry.entry_id(row.number), "path": registry.repo_path(row.locator), "blob": row.blob,
                 "removed_by": row.removed_by} for row in rows]}))
    return out


def _record_removed(allocator: Allocator, key: str, heads: dict[str, str]) -> dict[str, str]:
    """Record the removed numbers of the Ledger `key` that no row holds, in one commit; nothing on a head that holds them."""

    def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, str]:
        numbers = [row.number for row in allocator.unrecorded(head, head.counter)]
        if not numbers:
            return None, head.commit
        built = allocator.child(head, head.counter, list(head.rows), "",
                                f"Record {len(numbers)} removed in {key}\n", recording=True)
        return built, built.commit

    commit, _ = allocator.write({key: compute}, heads)[key]
    return {**heads, key: commit}


def _record_prefix(allocator: Allocator, key: str, prefix: str, raised: int | None,
                   heads: dict[str, str]) -> dict[str, str]:
    """Stamp the declared prefix on a ledger head that lacks it: one commit, op `prefix <P>` (UGD-17), which also
    raises an ungranted ledger's counter to the prefix's floor (`raised`)."""

    def compute(head: ledger.LedgerHead) -> tuple[ledger.BuiltCommit | None, str]:
        if prefix in head.prefixes:
            return None, head.commit
        counter = head.counter
        if raised is not None:
            if head.rows or head.counter > raised:
                raise fail("E-CONVERGE-PREFIX", ledger.ledger_ref(key),
                           f"the ledger granted a number while its switch onto the floored prefix {prefix} was planned",
                           "a ledger that has granted no number", f"a ledger at counter {head.counter}",
                           "converge again, which judges the ledger as it now stands: tessr setup converge")
            counter = raised
        built = allocator.child(head, counter, list(head.rows), f"prefix {prefix}\n",
                                f"Record prefix {prefix} of {key}\n", prefixes=ledger.with_prefix(head.prefixes, prefix))
        return built, built.commit

    commit, _ = allocator.write({key: compute}, heads)[key]
    return {**heads, key: commit}
