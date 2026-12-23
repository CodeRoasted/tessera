"""Entry states, derived per judged tree: for each ledger row, in this order,
retired, released (a reset released the number: it resolves to nothing, and its former file is a candidate
like any other), bound (the locator exists), bound followed (an exact move chain to a path in the tree),
bound (other kind) (a locator of the other storage kind, followed by the number it states), pending (the locator never
existed in the tree's history), or unbound; every candidate no row resolves
to is unregistered. A retired entry does not follow a move: an unregistered candidate git proves to be an exact move of
its file is named as that entry's file (ADR-5.2), walked only when the registry holds an unregistered candidate. In a
temporary registry an entry whose locator existed in the tree's history and is
gone is removed, never unbound, and a row `sync` recorded as removed resolves to nothing, in every tree, its former
row or file a candidate like any other, as a released one. A row whose state needs history a shallow clone (or a repository holding
`info/grafts`) lacks is `shallow`: never a guessed state.

A file registry (UGD-9) judges rows the same way, its members being `<file>#<key>`: a row is bound
while its key is in the file, whatever it contains; there is no move following inside a file (the key is
the identity); an absent row is pending until its key has existed in the file on the judged tree's
first-parent history, then unbound.

Across a change of storage kind a row recorded as a file binds to the one row keyed by its id, when the
file name stated its number under the last directory declaration of the registry on the judged tree's first-parent
history; a row recorded as `#<id>` binds to the one file the template numbers with it. Nothing is written: `sync`
records the new locator."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable

from ..config.config import REGISTRIES_FILE, UNREGISTERED, Registry, registries_at, registries_at_many, relocated
from ..config.template import NUMBERED, REFUSED, BoundTemplate
from ..documents.rows import ID_KEY, LOCATOR_MARK, TABLE, FileRow, RowForm, RowTable, row_keys
from ..foundation import wire
from ..foundation.errors import Diagnostic, fail, operand
from ..foundation.gitio import Git, remembered
from . import history
from .index import IN_FLIGHT, DerivedIndex
from .ledger import ACTIVE, REMOVED, RETIRED, VACATED, LedgerHead, Row, former_of, with_rows
from .ledger import recorded_locators as ledger_history
from .ledger import recorded_removals as ledger_removals
from .ledger import RELEASED as RELEASED  # re-exported: the citations package reads every entry state from here
from . import moves as moving
from .drafts import row_draft
from .trees import (DEFAULT, CommitTree, IndexTree, Tree, WorktreeTree, history_cut, index_beneath,
                    parse_raw)

BOUND = "bound"
FOLLOWED = "followed"
RELINKED = "relinked"
OTHER_KIND = "other-kind"
RESOLVING = (BOUND, FOLLOWED, RELINKED, OTHER_KIND)
"""The states of an Entry that resolves: its file or row is in the judged tree and declares its id."""
PENDING = "pending"
UNBOUND = "unbound"
DRAFT = "draft"
"""The state `resolve` and `brief` answer for a Provisional id a draft of the judged tree states: no ledger
row records it."""
SHALLOW = "shallow"


@dataclass(frozen=True)
class EntryState:
    """One ledger row's state in a judged tree: `path` is the file it resolves to (for a file registry, the
    registry's file), `key` the row key of a file registry's entry, and `followed_from` the path a followed entry
    was followed from: its locator below the declaration whose history holds it, a former one across a move. A draft
    `brief` answers (state `DRAFT`) has no ledger row: its `row` is None."""

    row: Row | None
    entry_id: str
    state: str
    path: str | None
    key: str | None = None
    followed_from: str | None = None

    @property
    def resolves(self) -> bool:
        return self.state in RESOLVING

    @property
    def declares(self) -> bool:
        """Whether the judged tree holds the entry's file or row, which then declares its own id (UGD-8.2): a
        bound or followed entry, or a retired one whose recorded file or row is still there (retire leaves the
        file untouched)."""
        return self.resolves or (self.state == RETIRED and self.path is not None)

    @property
    def member(self) -> str | None:
        """What the entry resolves to: its file, or `<file>#<key>` for a row."""
        if self.path is None:
            return None
        return self.path if self.key is None else f"{self.path}{LOCATOR_MARK}{self.key}"


@dataclass(frozen=True)
class Reformed:
    """Why a changed Row form leaves an Entry unbound (ADR-draft-4b6ca5-10.2): the row that bears its key under
    `former`, the form declared before, stands at `line` of the judged file, and `row`, what the new form reads there,
    does not state the Entry's number (None where it reads no row)."""

    former: RowForm
    line: int
    row: FileRow | None


@dataclass
class Judgement:
    """A registry judged in one tree: every row's state, its candidates (files, or a file registry's row
    members `<file>#<key>` in file order), the unregistered ones, and a file registry's row table."""

    registry: Registry
    head: LedgerHead | None
    tree: Tree
    entries: dict[int, EntryState] = field(default_factory=dict)
    unregistered: list[str] = field(default_factory=list)
    candidates: list[str] = field(default_factory=list)
    drafts: dict[str, str] = field(default_factory=dict)
    """Each draft file of a directory registry, by its path, with the Provisional id it is named after in the
    declared prefix: no candidate, yet a file of the registry, so a line it holds lies in the registry's place."""
    shallow_reason: str | None = None
    rows: RowTable | None = None
    reformed: dict[int, Reformed] = field(default_factory=dict)
    """Each Entry a changed Row form would give another row, by number: unbound (`_reformed`, `_rekeyed`)."""
    data: bytes | None = None
    retired_moves: dict[str, EntryState] = field(default_factory=dict)
    earlier_files: dict[str, EntryState] = field(default_factory=dict)
    stated_pending: dict[str, EntryState] = field(default_factory=dict)
    """Each unregistered candidate that states a pending entry's id, by the number its name gives or the id of its
    first line, `# <id> — <title>` as `tessr mint` writes it: that entry's file, which a relink binds (ADR-26.2.24.7)."""
    """Each unregistered candidate at a path the ledger once recorded for an entry pending in the judged tree: that
    entry's earlier file, which an earlier build's relink moved its row away from (ADR-5.2)."""
    """Each unregistered candidate git proves to be an exact move of a retired entry's file, with that entry
    (ADR-5.2); read only where the registry holds an unregistered candidate."""
    staged_moves: dict[int, str] = field(default_factory=dict)
    """Each entry unbound in the working tree whose file the index alone moves exactly, by number, with the path the
    move lands on: the commit of the index alone binds it (ADR-8.2), which its `E-ENTRY-UNBOUND` names."""
    unproven: str | None = None
    """Why those moves cannot be proven (`shallow` or `grafts`), when the registry holds an unregistered candidate and
    a retired entry whose recorded file the judged tree lacks."""

    def owner_of(self, member: str) -> EntryState | None:
        """The entry a member resolves to in this tree: a bound or followed entry, or a retired entry's file
        or row."""
        return next((entry for entry in self.entries.values() if entry.member == member), None)


def _index_step(git: Git, tree: Tree, prefixes: tuple[str, ...]) -> history.Step:
    """HEAD -> index: the staged deletions and additions under `prefixes`."""
    if tree.commit is None:
        staged = IndexTree(git, "staged", None)
        return history.Step({}, {path: blob for prefix in prefixes for path, blob in staged.files(prefix).items()})
    records = parse_raw(git.check("diff-index", "--cached", "--raw", "--no-renames", "--no-abbrev", "-z",
                                  tree.commit, "--", *prefixes).stdout)
    return _step(records)


def _step(records) -> history.Step:
    deleted: dict[str, str] = {}
    added: dict[str, str] = {}
    for record in records:
        if record.status in ("D", "T") and record.old_mode.startswith("100"):
            deleted[record.path] = record.old_blob
        if record.status in ("A", "T") and record.new_mode.startswith("100"):
            added[record.path] = record.new_blob
    return history.Step(deleted, added)


def _worktree_step(git: Git, tree: WorktreeTree, prefixes: tuple[str, ...], need_blobs: bool,
                   staged: history.Step) -> history.Step:
    """`HEAD` -> working tree, in one step, as `git commit -a` records it with the untracked candidates added
    (ADR-8.2): the index's step `staged` with the disk's changes folded in. A path `HEAD` holds is deleted when the
    index or the disk deletes it; a path the index adds is added with the blob of its bytes on the disk, so a move
    the index holds and an edit it does not are one step, never two; each untracked candidate is added."""
    records = parse_raw(git.check("diff-files", "--raw", "--no-renames", "--no-abbrev", "-z", "--", *prefixes).stdout)
    gone = {record.path: record.old_blob for record in records
            if record.status == "D" and record.old_mode.startswith("100")}
    edited = sorted(record.path for record in records if record.status == "M" and record.path in staged.added)
    deleted = {**staged.deleted, **{path: blob for path, blob in gone.items() if path not in staged.added}}
    added = {path: blob for path, blob in staged.added.items() if path not in gone}
    added.update(tree.blobs(edited) if edited else {})
    if deleted and need_blobs:
        added.update(tree.blobs(sorted({path for prefix in prefixes for path in tree.untracked(prefix)})))
    return history.Step(deleted, added)


def _untracked_bytes(tree: WorktreeTree, step: history.Step) -> Callable[[list[str]], dict[str, bytes]]:
    """The bytes git would commit for the step's added files whose blobs the object store does not hold, by blob
    id: the untracked candidates are hashed, never written."""
    def read(blobs: list[str]) -> dict[str, bytes]:
        wanted = set(blobs)
        paths = sorted(path for path, blob in step.added.items() if blob in wanted)
        found = tree.read_many(paths)
        return {step.added[path]: data for path, data in found.items() if data is not None}
    return read


def judge(git: Git, registry: Registry, head: LedgerHead | None, tree: Tree, index: DerivedIndex) -> Judgement:
    """The registry judged in `tree` against `head`, its former prefixes read from that head's `prefixes` record
    but for those it is inert for (ADR-1.2, `Registry.inert`): the judgement's registry reads them as it numbers."""
    if head is not None:
        registry = registry.reading(former_of(registry.prefix, head.prefixes, registry.inert))
    if registry.is_file:
        return _judge_file(git, registry, head, tree, index)
    files = tree.files(registry.path)
    judgement = Judgement(registry, head, tree)
    judgement.candidates = sorted((path for path in files if registry.is_candidate(path)),
                                  key=lambda path: path.encode("utf-8", "surrogateescape"))
    judgement.drafts = {path: entry_id for path in files if (entry_id := registry.draft_of(path)) is not None}
    rows = tuple(row for row in head.rows if row.state not in VACATED) if head is not None else ()
    _vacated(git, registry, head, judgement, index)
    absent: list[Row] = []
    retired: list[Row] = []
    numbered = _numbered_files(registry, judgement.candidates)
    for row in rows:
        path = registry.repo_path(row.locator)
        entry_id = registry.entry_id(row.number)
        if row.number in head.shielded:
            judgement.entries[row.number] = _shielded(row, entry_id)
        elif row.locator.startswith(LOCATOR_MARK):
            stated = registry.id_number(row.locator[len(LOCATOR_MARK):]) == row.number
            found = numbered.get(row.number, []) if stated else []
            bound = found[0] if len(found) == 1 else None
            state = RETIRED if row.state == RETIRED else (OTHER_KIND if bound is not None else UNBOUND)
            judgement.entries[row.number] = EntryState(row, entry_id, state, bound if state != UNBOUND else None)
        elif row.state == RETIRED:
            judgement.entries[row.number] = EntryState(row, entry_id, RETIRED, path if path in files else None)
            if path not in files:
                retired.append(row)
        elif path in files:
            judgement.entries[row.number] = EntryState(row, entry_id, BOUND, path)
        else:
            absent.append(row)
    relinked = relinks(registry, tree, head)
    if relinked and absent:
        taken = {entry.path for entry in judgement.entries.values() if entry.path is not None}
        for row in list(absent):
            path = relinked.get(row.number)
            if path is not None and path in judgement.candidates and path not in taken:
                judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), RELINKED, path)
                taken.add(path)
                absent.remove(row)
    if absent:
        reason = history_gap(git, tree.commit, registry.horizon)
        if reason is not None:
            judgement.shallow_reason = reason
            for row in absent:
                judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), SHALLOW, None)
        else:
            _follow(git, registry, rows, absent, tree, index, judgement)
    resolved = {entry.path for entry in judgement.entries.values() if entry.path is not None}
    judgement.unregistered = [path for path in judgement.candidates if path not in resolved]
    if judgement.unregistered and retired:
        _retired_moves(git, registry, rows, retired, tree, index, judgement)
    _earlier_files(git, registry, head, judgement)
    _stated_pending(registry, judgement)
    return judgement


def _earlier_files(git: Git, registry: Registry, head: LedgerHead | None, judgement: Judgement) -> None:
    """Name each unregistered candidate the ledger once recorded, at another locator, for an entry pending in the
    judged tree (`Judgement.earlier_files`): read from the ledger's history only when the tree holds both. A projected
    head is a ledger's creation, written nowhere: it has no history, and records each entry at the one
    locator its row holds, so it names no earlier file."""
    pending = {number: entry for number, entry in judgement.entries.items() if entry.state == PENDING}
    if not pending or not judgement.unregistered or head is None or head.projected:
        return
    unregistered = set(judgement.unregistered)
    for number, locators in ledger_history(git, head.commit, set(pending)).items():
        for locator in sorted(locators - {pending[number].row.locator}):
            member = registry.repo_path(locator)
            if member in unregistered and member not in judgement.earlier_files:
                judgement.earlier_files[member] = pending[number]


def _stated_pending(registry: Registry, judgement: Judgement) -> None:
    """Name each unregistered candidate that states a pending entry's id (`Judgement.stated_pending`): the number the
    template reads in its name, else, for a directory registry's file, the id its first line writes, `# <id>` alone or
    followed by ` — <title>`, in the registry's prefix or a former one."""
    pending = {number: entry for number, entry in judgement.entries.items() if entry.state == PENDING}
    if not pending or not judgement.unregistered:
        return
    for member in judgement.unregistered:
        outcome = registry.template.parse(registry.locator(member))
        number = outcome.number if outcome.kind == NUMBERED else None
        if number not in pending and not registry.is_file:
            number = first_line_number(registry, judgement.tree.read(member))
        if number in pending:
            judgement.stated_pending[member] = pending[number]


def first_line_number(registry: Registry, data: bytes | None) -> int | None:
    """The number of `registry`'s id the first line of `data` writes, `# <id>` alone or followed by ` — <title>`,
    as `tessr mint` writes it (`config.entry_text`); None for any other first line: `Registry.id_number` reads no id
    with a blank in it."""
    if not data:
        return None
    first = data.split(b"\n", 1)[0].rstrip(b"\r").decode("utf-8", "replace")
    if not first.startswith("# "):
        return None
    return registry.id_number(first[2:].partition(" — ")[0])


def relinks(registry: Registry, tree: Tree, head: LedgerHead | None) -> dict[int, str]:
    """The `relink` lines of `tree`'s moves file that name an entry of `registry` (ADR-5.2), each id read with a
    former prefix of the registry as its declared one: number -> path (`<file>#<key>` for a row). An id two lines
    relink to different paths is left out, and so is a line naming the entry's recorded locator in `head`, which
    `sync` has recorded and which is inert (`moves.Moves.relinks`). A line binds its entry only while the entry's
    recorded locator is absent and the path a candidate no other entry holds, read after the recorded locator and
    before the moves git proves."""
    out: dict[int, str] = {}
    for entry_id, path in moving.read(tree, registry.declared_form).relinks(recorded_at(registry, head)).items():
        number = registry.id_number(entry_id) if entry_id.startswith(f"{registry.prefix}-") else None
        if number is not None:
            out[number] = path
    return out


def recorded_at(registry: Registry, head: LedgerHead | None) -> Callable[[str], str | None]:
    """What a `relink` line names for an id of `registry` when it names the entry's recorded locator in `head`: its
    repository path, `<file>#<key>` for a row; None for an id of another registry or an entry `head` does not hold."""
    def recorded(entry_id: str) -> str | None:
        number = registry.id_number(entry_id) if entry_id.startswith(f"{registry.prefix}-") else None
        row = head.row(number) if head is not None and number is not None else None
        return None if row is None else relink_path(registry, row.locator)
    return recorded


def relink_path(registry: Registry, locator: str) -> str:
    """What a `relink` line names for a ledger locator of `registry`: its repository path, `<file>#<key>` for a row."""
    if locator.startswith(LOCATOR_MARK):
        return f"{registry.path}{locator}"
    return registry.repo_path(locator)


def stated_number(git: Git, index: DerivedIndex, registry: Registry, oid: str, kind: str) -> int | None:
    """The greatest number the registry's storage object `oid` (of `kind`, as `object_ids` names it) states
    (`stated_numbers`); None when it states none (UGD-18's W4)."""
    return max(stated_numbers(git, index, registry, oid, kind), default=None)


def stated_numbers(git: Git, index: DerivedIndex, registry: Registry, oid: str, kind: str) -> set[int]:
    """Every number the registry's storage object `oid` (of `kind`, as `object_ids` names it) states, read from that
    object alone, no history: ids of numbered rows (file registry), file names the template numbers (directory
    registry); none when it is not the kind of object the registry stores in."""
    if registry.is_file:
        if kind != "blob":
            return set()
        rows = index.rows(git.read_paths([oid])[oid], registry).rows
        return {row.number for row in rows if row.number is not None}
    if kind != "tree":
        return set()
    out = git.check("ls-tree", "-r", "-z", "--name-only", oid).stdout
    numbers = set()
    for name in out.split(b"\0"):
        path = registry.repo_path(name.decode('utf-8', 'surrogateescape')) if name else ""
        if path and registry.is_candidate(path):
            outcome = registry.template.parse(registry.locator(path))
            if outcome.kind == NUMBERED:
                numbers.add(outcome.number)
    return numbers


def _numbered_files(registry: Registry, candidates: list[str]) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for path in candidates:
        outcome = registry.template.parse(registry.locator(path))
        if outcome.kind == NUMBERED:
            out.setdefault(outcome.number, []).append(path)
    return out


def former_declarations(git: Git, registry: Registry, tree: Tree) -> list[Registry]:
    """The registry's earlier declarations on the first-parent history of the judged tree's commit, newest first,
    that placed its storage elsewhere (another path or kind) under its prefix or a former one (ADR-1.2): where its
    entries lived before a relocation (UGD-7.1). Each reads the registry's every other prefix as a former one, so a
    locator a prefix the declaration does not hold named, a file `CRIT-n.md` under a declaration of `REQ`, still
    parses as its number."""
    if tree.commit is None:
        return []
    out: list[Registry] = []
    commits = git.first_parent_changes(tree.commit, REGISTRIES_FILE)
    for commit, declared in registries_at_many(git, commits).items():
        former = declared.get(registry.key) if declared is not None else None
        if (former is not None and former.prefix in registry.prefixes and relocated(former, registry)
                and all(relocated(former, seen) for seen in out)):
            out.append(former.reading(tuple(prefix for prefix in registry.prefixes if prefix != former.prefix)))
    return out


def reformed_declarations(git: Git, registry: Registry, tree: Tree) -> list[Registry]:
    """The file registry's earlier declarations on the first-parent history of the judged tree's commit, newest first,
    that keep its storage and prefix and declare another Row form (ADR-8.2, the form change), one per form."""
    if tree.commit is None:
        return []
    out: list[Registry] = []
    commits = git.first_parent_changes(tree.commit, REGISTRIES_FILE)
    for declared in registries_at_many(git, commits).values():
        former = declared.get(registry.key) if declared is not None else None
        if (former is not None and former.is_file and former.prefix in registry.prefixes
                and not relocated(former, registry) and former.rows != registry.rows
                and all(former.rows != seen.rows for seen in out)):
            out.append(former)
    return out


def former_template(git: Git, registry: Registry, tree: Tree) -> BoundTemplate | None:
    """The file-name template of the last directory declaration of the registry on the first-parent history of the
    judged tree's commit: the template that numbered the locators a file registry's ledger still records as files
    ("bound (other kind)")."""
    return next((former.template for former in former_declarations(git, registry, tree) if not former.is_file), None)


def _vacated(git: Git, registry: Registry, head: LedgerHead | None, judgement: Judgement,
             index: DerivedIndex) -> None:
    """A released row or a recorded removed row (ADR-5.2) resolves to nothing and holds no file: its
    former file or row is a candidate no row resolves to. A durable registry's removed row carries the commit that
    removed it, which its ledger's initial commit records (`recorded_removals`), so no history is walked for it."""
    removals: dict[int, str] | None = None
    for row in head.rows if head is not None else ():
        if row.state not in VACATED:
            continue
        if row.state == REMOVED and not registry.is_temporary and row.removed_by is None and not head.projected:
            if removals is None:
                removals = recorded_removals(git, head.commit, index)
            row = replace(row, removed_by=removals.get(row.number))
        judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), row.state, None)


RECORDED_REMOVALS = "recorded-removals"
"""The derived index's record of the removing commits a ledger head's initial commit records (`recorded_removals`),
keyed by the head: what a commit holds never changes."""


def recorded_removals(git: Git, head: str, index: DerivedIndex) -> dict[int, str]:
    """The removing commit of each number the initial commit of the ledger at `head` records removed (ADR-5.2,
    `ledger.recorded_removals`), read once per head and kept in the derived index."""
    key = {"head": head}
    stored = index.get(RECORDED_REMOVALS, key)
    if stored is not None:
        return {int(number): commit for number, commit in stored.items()}
    found = ledger_removals(git, head)
    index.put(RECORDED_REMOVALS, key, {str(number): commit for number, commit in sorted(found.items())})
    return found


def _shielded(row: Row, entry_id: str) -> EntryState:
    """An Entry whose file or row a drafted grant of the judged tree holds in conflict (`LedgerHead.shielded`,
    ADR-34.2.9): retired as recorded, else pending, and resolving to no file of the tree."""
    return EntryState(row, entry_id, RETIRED if row.state == RETIRED else PENDING, None)


def _follow(git: Git, registry: Registry, rows: tuple[Row, ...], absent: list[Row], tree: Tree,
            index: DerivedIndex, judgement: Judgement) -> None:
    """Each absent row followed by exact moves from its locator below the storage, or, across a relocation
    (UGD-7.1), from its locator below each former directory declaration, newest first: the first of those paths the
    judged tree's history holds decides the row."""
    declarations, tracks = _tracks(git, registry, rows, absent, tree, index)
    files = tree.files(registry.path)
    for row in absent:
        entry_id = registry.entry_id(row.number)
        found = next(((declaration, tracks[declaration.repo_path(row.locator)]) for declaration in declarations
                      if tracks[declaration.repo_path(row.locator)].seen), None)
        origin = None
        if found is None:
            state, path = PENDING, None
        elif found[1].current is not None and found[1].current in files:
            state, path, origin = FOLLOWED, found[1].current, found[0].repo_path(row.locator)
        else:
            left_behind = found[0] is not registry
            state, path = (REMOVED if registry.is_temporary and not left_behind else UNBOUND), None
        judgement.entries[row.number] = EntryState(row, entry_id, state, path, followed_from=origin)
    unbound = [row for row in absent if judgement.entries[row.number].state == UNBOUND]
    if unbound and isinstance(tree, WorktreeTree):
        judgement.staged_moves = _staged_moves(git, registry, rows, unbound, tree, index)


def _retired_moves(git: Git, registry: Registry, rows: tuple[Row, ...], retired: list[Row], tree: Tree,
                   index: DerivedIndex, judgement: Judgement) -> None:
    """Each unregistered candidate git proves to be an exact move of a retired entry's file whose recorded
    path the judged tree lacks (ADR-5.2): a retired entry does not follow a move, so the candidate stays unregistered,
    named as that entry's file. In a shallow clone the moves cannot be proven: `unproven` is set instead."""
    reason = history_gap(git, tree.commit, registry.horizon)
    if reason is not None:
        judgement.unproven = reason
        return
    _, tracks = _tracks(git, registry, rows, retired, tree, index)
    unregistered = set(judgement.unregistered)
    for row in retired:
        current = tracks[registry.repo_path(row.locator)].current
        if current is not None and current in unregistered and current not in judgement.retired_moves:
            judgement.retired_moves[current] = judgement.entries[row.number]


def proven_path(git: Git, registry: Registry, rows: tuple[Row, ...], row: Row, tree: Tree, index: DerivedIndex,
                free: str | None = None) -> str | None:
    """The file of `tree` git proves to be the file `row` records, at its recorded path or moved (a
    released row's document); `rows` are the ledger's other rows, whose locators are no move
    target, save `free`, the file another row was adopted as. None when no file is, for a file registry's row, or
    where the clone lacks the history that proof reads."""
    if registry.is_file or not row.locator or row.locator.startswith(LOCATOR_MARK) \
            or history_gap(git, tree.commit, registry.horizon) is not None:
        return None
    others = tuple(other for other in rows if other.state not in VACATED and other.number != row.number
                   and registry.repo_path(other.locator) != free)
    _, tracks = _tracks(git, registry, others + (row,), [row], tree, index)
    return tracks[registry.repo_path(row.locator)].current


def _tracks(git: Git, registry: Registry, rows: tuple[Row, ...], wanted: list[Row], tree: Tree,
            index: DerivedIndex) -> tuple[list[Registry], dict[str, history.Track]]:
    """The declarations whose storage the rows' locators are read below (the registry, then each former directory
    declaration, newest first) and every plain locator's track in the judged tree, by repository path; the untracked
    candidates of a working tree are hashed only when a track of `wanted` reaches the index."""
    formers = [former for former in former_declarations(git, registry, tree) if not former.is_file]
    declarations = [registry, *formers]
    storage_paths = tuple(dict.fromkeys(declaration.path for declaration in declarations))
    plain = [row for row in rows if not row.locator.startswith(LOCATOR_MARK)]
    locators = sorted({declaration.repo_path(row.locator) for declaration in declarations for row in plain})

    def is_candidate(path: str) -> bool:
        return any(declaration.follows(path) for declaration in declarations)

    tracks = {locator: history.Track() for locator in locators}
    forms = history.BlobForms(git)
    if tree.commit is not None:
        slot = "commit" if tree.kind == "commit" else "head"
        walk_key = "\n".join(storage_paths)
        start = index.walk_start(walk_key, locators, slot)
        tracks = history.walk(git, tree.commit, storage_paths, locators, is_candidate, forms, start)
        if start is None or start[0] != tree.commit:
            # A record whose tip is the judged commit already holds these tracks: the key holds no tip, so writing
            # it again would only rewrite the same bytes.
            index.save_walk(walk_key, locators, slot, tree.commit, tracks)
    staged = _index_step(git, tree, storage_paths) if tree.kind in ("index", "worktree") else None
    if isinstance(tree, WorktreeTree):
        need = any(tracks[declaration.repo_path(row.locator)].current is not None
                   for declaration in declarations for row in wanted)
        step = _worktree_step(git, tree, storage_paths, need, staged)
        history.apply_step(tracks, step, is_candidate, forms.reading(_untracked_bytes(tree, step)))
    elif staged is not None:
        history.apply_step(tracks, staged, is_candidate, forms)
    return declarations, tracks


def _staged_moves(git: Git, registry: Registry, rows: tuple[Row, ...], unbound: list[Row], tree: WorktreeTree,
                  index: DerivedIndex) -> dict[int, str]:
    """Each row of `unbound`, unbound in the working tree, whose file the index alone moves exactly, by
    number, with the path the move lands on: the staged tree judged with the same rows, as `git commit` of the index
    alone records it (ADR-8.2)."""
    _, tracks = _tracks(git, registry, rows, unbound, IndexTree(git, "staged", tree.commit), index)
    out = {}
    for row in unbound:
        moved = tracks[registry.repo_path(row.locator)].current
        if moved is not None and moved != registry.repo_path(row.locator):
            out[row.number] = moved
    return out


def history_gap(git: Git, tip: str | None = None, start: str | None = None) -> str | None:
    """Why the clone's history may stop short of what a state needs (`grafts` or `shallow`), None for a full clone:
    from `tip` down to the horizon `start` when both are given (`history_cut`, ADR-6.2), else the whole history."""
    return history_cut(git, tip, start)


def _judge_file(git: Git, registry: Registry, head: LedgerHead | None, tree: Tree, index: DerivedIndex) -> Judgement:
    """A file registry judged in `tree`. A locator of the other storage kind binds by the number the former directory
    declaration's template reads in it (bound, other kind); a clone whose history does not reach that
    declaration cannot read it, and the Entry is `shallow`, never unbound (ADR-8.2, AC-40)."""
    files = tree.files(registry.path)
    judgement = Judgement(registry, head, tree)
    judgement.data = tree.read(registry.path) if registry.path in files else None
    judgement.rows = index.rows(judgement.data, registry)
    keys = _row_keys(registry, table_keys(judgement.rows))
    judgement.candidates = [registry.repo_path(row.locator) for row in judgement.rows.rows
                            if row_draft(registry, row) is None]
    rows = tuple(row for row in head.rows if row.state not in VACATED) if head is not None else ()
    _vacated(git, registry, head, judgement, index)
    absent: list[tuple[Row, str]] = []
    template: list[BoundTemplate | None] = []
    for row in rows:
        entry_id = registry.entry_id(row.number)
        if row.number in head.shielded:
            judgement.entries[row.number] = _shielded(row, entry_id)
            continue
        if not row.locator.startswith(LOCATOR_MARK):
            if not template:
                template.append(former_template(git, registry, tree))
            if template[0] is None and row.state != RETIRED:
                reason = history_gap(git, tree.commit, registry.horizon)
                if reason is not None:
                    judgement.shallow_reason = reason
                    judgement.entries[row.number] = EntryState(row, entry_id, SHALLOW, None)
                    continue
            outcome = template[0].parse(row.locator) if template[0] is not None else None
            stated = outcome is not None and outcome.kind == NUMBERED and outcome.number == row.number
            written = keys.get(entry_id) if stated else None
            bound = registry.path if written is not None else None
            state = RETIRED if row.state == RETIRED else (OTHER_KIND if bound is not None else UNBOUND)
            judgement.entries[row.number] = EntryState(row, entry_id, state, bound if state != UNBOUND else None,
                                                       written)
            continue
        key = row.locator[len(LOCATOR_MARK):]
        written = keys.get(key)
        present = registry.path if written is not None else None
        if row.state == RETIRED:
            judgement.entries[row.number] = EntryState(row, entry_id, RETIRED, present, written or key)
        elif present is not None:
            judgement.entries[row.number] = EntryState(row, entry_id, BOUND, present, written)
        else:
            absent.append((row, key))
    _reformed(git, registry, tree, judgement, index)
    reformed = _rekeyed(git, registry, tree, judgement, index, absent) if absent else set()
    relinked = relinks(registry, tree, head)
    if relinked and absent:
        taken = {entry.member for entry in judgement.entries.values() if entry.member is not None}
        for row, key in list(absent):
            member = relinked.get(row.number)
            if member is not None and member in judgement.candidates and member not in taken:
                written = member[len(registry.path) + len(LOCATOR_MARK):]
                judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), RELINKED,
                                                           registry.path, written)
                taken.add(member)
                absent.remove((row, key))
    if absent:
        reason = history_gap(git, tree.commit, registry.horizon)
        wanted = {key for _, key in absent}
        seen = set() if reason is not None else _row_keys_seen(git, registry, tree, index, wanted)
        if reason is None:
            for former in former_declarations(git, registry, tree):
                if former.is_file:
                    seen |= _row_keys_seen(git, former, tree, index, wanted)
        gone = REMOVED if registry.is_temporary else UNBOUND
        for row, key in absent:
            entry_id = registry.entry_id(row.number)
            if reason is not None:
                judgement.shallow_reason = reason
                judgement.entries[row.number] = EntryState(row, entry_id, SHALLOW, None, key)
            else:
                was = key in seen or key in reformed or any(alias in seen for alias in _id_forms(registry, key))
                judgement.entries[row.number] = EntryState(row, entry_id, gone if was else PENDING, None, key)
    resolved = {entry.member for entry in judgement.entries.values() if entry.member is not None}
    withheld = {registry.repo_path(row.locator) for row in judgement.rows.duplicates}
    withheld.update(registry.repo_path(item.row.locator) for item in judgement.reformed.values() if item.row is not None)
    judgement.unregistered = [member for member in judgement.candidates
                              if member not in resolved and member not in withheld]
    return judgement


def _id_forms(registry: Registry, key: str) -> list[str]:
    """The ids that write the same number as the row key `key` when it is an id of the registry: one per prefix it
    may be written in, the declared one and each former one (ADR-1.2); none for a text key."""
    number = registry.id_number(key)
    return [] if number is None else [f"{prefix}-{number}" for prefix in registry.prefixes]


def _row_keys(registry: Registry, keys: Iterable[tuple[str, int | None]]) -> dict[str, str]:
    """Each key a ledger locator may record, with the key of the row of the file it names, of the rows `keys` gives
    (each row's key and the number it states): every row's own key, and, for a row keyed by its id, that id written in
    each other prefix of the registry (ADR-1.2), so a row recorded as `#RUL-9` is the row `RL-9` once its prefix
    changed and its id is rewritten. A row's own key wins."""
    keys = list(keys)
    out: dict[str, str] = {}
    for key, number in keys:
        if number is not None and registry.id_number(key) == number:
            for alias in _id_forms(registry, key):
                out.setdefault(alias, key)
    out.update({key: key for key, _ in keys})
    return out


def table_keys(table: RowTable) -> list[tuple[str, int | None]]:
    """Each row of `table` as its key and the number it states, what `row_keys` gives of the same version."""
    return [(row.key, row.number) for row in table.rows]


VersionKeys = Callable[[list[str]], dict[str, tuple[tuple[str, int | None], ...]]]
"""What reads the keys of versions of a file registry's file: each blob's rows as `row_keys` gives them."""


def version_keys(git: Git, registry: Registry) -> VersionKeys:
    """The keys of each version, by blob, read on this thread: every blob in one batch, each version's keys by
    `row_keys`, the reading `read_rows` builds its rows from; no `rows` record is written for a version a walk reads."""
    def read(blobs: list[str]) -> dict[str, tuple[tuple[str, int | None], ...]]:
        found = git.read_objects(blobs) if blobs else {}
        return {blob: row_keys(found[blob][1], registry.rows, registry.prefix, list(registry.peers), registry.slugs,
                               registry.former)
                for blob in blobs if found.get(blob)}
    return read


def _rekeyed(git: Git, registry: Registry, tree: Tree, judgement: Judgement, index: DerivedIndex,
             absent: list[tuple[Row, str]]) -> set[str]:
    """The absent row locators' keys a former Row form of the registry gives a row of the judged file (ADR-8.2): a row
    the new form keys differently. Each binds where that same row states the Entry's number, as a locator of the other
    storage kind does (`OTHER_KIND`), and leaves `absent`; where it states another, the Entry is unbound and leaves it
    too (`Judgement.reformed`), since the change of form would give the id another row; the keys of those that state
    none are returned, unbound until relinked. From a table to headings, or back, no line of the file is a row of both:
    the row that states the number is then the Entry's."""
    formers = reformed_declarations(git, registry, tree)
    if not formers or judgement.data is None:
        return set()
    keyed: dict[str, tuple[RowForm, FileRow]] = {}
    for former in formers:
        for row in index.rows(judgement.data, former).rows:
            keyed.setdefault(row.key, (former.rows, row))
    at_line = {row.line: row for row in judgement.rows.rows}
    stating = {row.number: row.key for row in judgement.rows.rows
               if row.number is not None and row_draft(registry, row) is None}
    taken = {entry.key for entry in judgement.entries.values() if entry.key is not None and entry.path is not None}
    out = set()
    for row, key in list(absent):
        if key not in keyed:
            continue
        form, was = keyed[key]
        now = at_line.get(was.line)
        if form.on == registry.rows.on and now is not None and now.number is not None and now.number != row.number:
            judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), UNBOUND, None, key)
            judgement.reformed[row.number] = Reformed(form, was.line, now)
            absent.remove((row, key))
            continue
        written = stating.get(row.number)
        if form.on == registry.rows.on and (now is None or now.key != written):
            written = None
        if written is None or written in taken:
            out.add(key)
            continue
        judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), OTHER_KIND, registry.path,
                                                   written)
        taken.add(written)
        absent.remove((row, key))
    return out


def _form_base(git: Git, registry: Registry, tree: Tree) -> str | None:
    """The commit whose Row form a tree's is compared with (ADR-draft-4b6ca5-10.2): the merge base of the tree's commit
    with the Default branch, or, for that branch's own commit, its first parent; None where there is none."""
    if registry.landed is None or tree.commit is None:
        return None
    if tree.commit != registry.landed:
        return remembered(("form-base", str(git.worktree), tree.commit, registry.landed), lambda: git.run(
            "merge-base", tree.commit, registry.landed).text.strip() or None)
    return git.resolve(f"{tree.commit}^") if isinstance(tree, CommitTree) else tree.commit


def _reformed(git: Git, registry: Registry, tree: Tree, judgement: Judgement, index: DerivedIndex) -> None:
    """Unbind each Entry recorded by its id that a changed `rows.column` would give another row (ADR-draft-4b6ca5-10.2,
    `Judgement.reformed`): the row that bears the id under the column declared before (`_form_base`), read in the
    judged file, is not the row that bears it now. Where that column names no row of the Entry, as when its header was
    renamed with the declaration, the Entry is bound by its number."""
    form = registry.rows
    if form.on != TABLE or form.key != ID_KEY or judgement.data is None:
        return
    base = _form_base(git, registry, tree)
    former = (registries_at(git, base) or {}).get(registry.key) if base is not None else None
    if (former is None or not former.is_file or relocated(former, registry) or former.rows.on != TABLE
            or former.rows.key != ID_KEY or former.rows.column == form.column):
        return
    former = former.reading(tuple(prefix for prefix in registry.prefixes if prefix != former.prefix))
    before = {row.number: row for row in index.rows(judgement.data, former).rows if row.number is not None}
    at_line = {row.line: row for row in judgement.rows.rows}
    for number, entry in judgement.entries.items():
        was = before.get(number)
        if entry.state != BOUND or was is None:
            continue
        now = at_line.get(was.line)
        if now is None or now.number != number:
            judgement.entries[number] = replace(entry, state=UNBOUND, path=None)
            judgement.reformed[number] = Reformed(former.rows, was.line, now)


def _row_keys_seen(git: Git, registry: Registry, tree: Tree, index: DerivedIndex, wanted: set[str]) -> set[str]:
    """The row keys of `wanted`, among others, the registry's file held on the judged tree's first-parent history, plus
    those of the staged file beneath a working tree: an id by its number (`numbers_held`), any other key by the fold of
    every version (`keys_seen`), which then answers for the ids too."""
    numbers = {key: number for key in wanted if (number := registry.id_number(key)) is not None}
    by_number = len(numbers) == len(wanted)
    seen: set[str] = set()
    if tree.commit is not None and by_number:
        held = numbers_held(git, registry, tree.commit, index, set(numbers.values()))
        seen.update(key for key, number in numbers.items() if number in held)
    elif tree.commit is not None:
        seen.update(keys_seen(git, registry, tree.commit, index))
    if isinstance(tree, WorktreeTree):
        staged = index_beneath(git, tree)
        data = staged.read(registry.path) if registry.path in staged.files(registry.path) else None
        if data is not None and (not by_number or _stating(data, set(numbers.values()))):
            seen.update(index.rows(data, registry).keys())
    return seen


def _stating(data: bytes, numbers: Iterable[int]) -> set[int]:
    """Those of `numbers` whose digits `data` holds, no digit beside them: the only ones a row of it can state."""
    return {number for number in numbers if (digits := b"%d" % number) in data
            and re.search(rb"(?<![0-9])%s(?![0-9])" % digits, data)}


VERSIONS_READ = 64
"""How many versions of a file `numbers_held` reads at once, newest first: it stops at the batch that answers it."""


def numbers_held(git: Git, registry: Registry, tip: str, index: DerivedIndex, numbers: set[int]) -> set[int]:
    """Those of `numbers` a row of the registry's file stated on the first-parent history of `tip`. A version is parsed
    only for a number whose digits its bytes hold (`_stating`) and that no newer version answered, so a number granted
    on another branch, which no version held, costs the reading of the versions and no parse. The answers are kept in
    the derived index, by number, at the newest commit that changed the file and at `tip`, as the `keys_seen` fold is
    kept, so a later tip reads the versions since."""
    cut = history_digest(git)

    def key(commit: str) -> dict[str, Any]:
        return {**index.row_history_key(commit, registry.path, registry, cut), "by": "number"}

    known = dict(index.get("row-history", key(tip)) or {})
    asked = {number for number in numbers if str(number) not in known}
    if not asked:
        return {number for number in numbers if known[str(number)]}
    out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root",
                    "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", tip, "--", registry.path).stdout
    changes = changes_by_commit(out, registry.path)
    found: dict[int, bool] = {}
    versions: dict[str, set[int]] = {}
    left = set(asked)
    newest: dict[str, bool] = {}
    for at, (commit, blob) in enumerate(changes):
        record = index.get("row-history", key(commit)) or {}
        newest = dict(record) if at == 0 else newest
        found.update({number: record[str(number)] for number in left if str(number) in record})
        left -= found.keys()
        if not left:
            break
        if blob is not None:
            versions.setdefault(blob, set()).update(left)
    blobs = list(versions)
    for start in range(0, len(blobs), VERSIONS_READ):
        batch = [blob for blob in blobs[start:start + VERSIONS_READ] if any(not found.get(n) for n in versions[blob])]
        for blob, read in (git.read_objects(batch) if batch else {}).items():
            stating = _stating(read[1], {n for n in versions[blob] if not found.get(n)}) if read is not None else set()
            if stating:
                stated = {number for _, number in row_keys(read[1], registry.rows, registry.prefix, list(registry.peers),
                                                           registry.slugs, registry.former)}
                found.update({number: True for number in stating & stated})
    answers = {str(number): found.get(number, False) for number in asked}
    if changes and changes[0][0] != tip:
        index.put("row-history", key(changes[0][0]), dict(sorted({**newest, **answers}.items())))
    known.update(answers)
    index.put("row-history", key(tip), dict(sorted(known.items())))
    return {number for number in numbers if known[str(number)]}


def keys_seen(git: Git, registry: Registry, tip: str, index: DerivedIndex, read: VersionKeys | None = None
              ) -> list[str]:
    """Every row key the registry's file held on the first-parent history of `tip` (`--root`, so a user's
    `log.showRoot = false` hides nothing), sorted: a fold over the chain, `keys_seen(c) = keys(file at c) ∪
    keys_seen(first parent of c)`, so the record of the nearest commit of the chain that changed the file and has one
    (`DerivedIndex.row_history`) is that commit's whole answer, and only the versions after it are read; the record is
    then kept at the newest commit that changed the file, whose answer is `tip`'s, and at `tip`, whose record answers
    without the walk. A version's keys are those its row table would hold, read by `read` (`version_keys` when None),
    which builds no table (ADR-3.2). The records are keyed by the clone's shallow and grafts files too
    (`history_digest`), which cut the history the fold reads. A fold another caller is making of the same record is
    waited for, never made twice (`index.IN_FLIGHT`)."""
    cut = history_digest(git)
    key = index.row_history_key(tip, registry.path, registry, cut)
    while True:
        held = index.row_history(tip, registry.path, registry, cut)
        if held is not None:
            return list(held)
        own, others = IN_FLIGHT.claim("row-history", [key])
        if own:
            break
        for running in others:
            running.wait()
    try:
        out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root",
                        "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", tip, "--",
                        registry.path).stdout
        found = keys_folded(git, registry, changes_by_commit(out, registry.path), cut, index, read)
        index.save_row_history(tip, registry.path, registry, cut, found)
    finally:
        IN_FLIGHT.release("row-history", [key])
    return found



def keys_folded(git: Git, registry: Registry, changes: list[tuple[str, str | None]], cut: str,
                index: DerivedIndex, read: VersionKeys | None = None) -> list[str]:
    """`keys_seen` over `changes`, the commits of a first-parent chain that changed the registry's file, newest first,
    each with the blob it left there (`changes_by_commit`), as the clone reads the chain (`cut`), each version's keys
    read by `read` (`version_keys` when None), the blobs in the chain's order, newest first."""
    if not changes:
        return []
    found: set[str] = set()
    newer = changes
    for at, (commit, _) in enumerate(changes):
        held = index.row_history(commit, registry.path, registry, cut)
        if held is not None:
            found.update(held)
            newer = changes[:at]
            break
    blobs = list(dict.fromkeys(blob for _, blob in newer if blob is not None))
    for keys in (read or version_keys(git, registry))(blobs).values():
        found.update(key for key, _ in keys)
    if newer:
        index.save_row_history(changes[0][0], registry.path, registry, cut, sorted(found))
    return sorted(found)


def changes_by_commit(out: bytes, path: str) -> list[tuple[str, str | None]]:
    """The commits of a `git log --format=%x01%H --raw -z` of `path`, newest first, each with the blob of the regular
    file it left at `path` (an add, a change or a type change to one), None where it left none."""
    changes: list[tuple[str, str | None]] = []
    tokens = out.split(b"\0")
    index = 0
    while index < len(tokens):
        token = tokens[index].lstrip(b"\n")
        if token.startswith(b"\x01"):
            changes.append((token[1:].decode("ascii"), None))
            index += 1
            continue
        if token.startswith(b":") and index + 1 < len(tokens) and changes:
            _, new_mode, _, new_blob, status = token[1:].decode("ascii").split()[:5]
            if tokens[index + 1].decode("utf-8", "surrogateescape") == path and status in ("A", "M", "T") \
                    and new_mode.startswith("100"):
                changes[-1] = (changes[-1][0], new_blob)
            index += 2
            continue
        index += 1
    return changes


def history_digest(git: Git) -> str:
    """The SHA-256 of the clone's shallow file and of its grafts file, each empty when absent: what cuts the history a
    `git log` reads."""
    digest = hashlib.sha256()
    for name in ("shallow", "info/grafts"):
        path = git.git_path(name)
        data = path.read_bytes() if path.is_file() else b""
        digest.update(len(data).to_bytes(8, "big") + data)
    return digest.hexdigest()


def places(judgements: dict[str, Judgement]) -> Callable[[str, int], str | None]:
    """The place a line of the judged tree lies in, as a cite-from policy names it: the key of the registry
    whose entry holds it (a candidate file of a directory registry or a draft's file, or a row of a file registry,
    registered, drafted or neither), None outside every entry (source code, a file of no registry, a file registry's
    preamble). A draft is judged as the entry of its final id will be (ADR-34.2.11.1)."""
    files: dict[str, str] = {}
    rows: dict[str, tuple[str, list[tuple[int, int]]]] = {}
    for judgement in judgements.values():
        key = judgement.registry.key
        if judgement.registry.is_file:
            table = judgement.rows.rows if judgement.rows is not None else []
            rows[judgement.registry.path] = (key, [(row.line, row.last_line) for row in table])
        else:
            files.update((path, key) for path in [*judgement.candidates, *judgement.drafts])

    def place(path: str, line: int) -> str | None:
        if path in files:
            return files[path]
        key, ranges = rows.get(path, (None, ()))
        return key if any(first <= line <= last for first, last in ranges) else None

    return place


def citers(judgements: dict[str, Judgement]) -> Callable[[str, int], str]:
    """Who holds a line of the judged tree, as `E-CITE-FROM` names its subject: the entry whose file or row
    holds it, by its id (the entry a ledger row resolves to, else the number its file name or row states, else the
    Provisional id a draft's file name or row writes, in the declared prefix), else `the preamble of <file>` for a
    file registry's text outside every row, else the file's path."""
    files: dict[str, str] = {}
    rows: dict[str, list[tuple[int, int, str | None]]] = {}
    for judgement in judgements.values():
        registry = judgement.registry
        if registry.is_file:
            held: list[tuple[int, int, str | None]] = []
            for row in judgement.rows.rows if judgement.rows is not None else ():
                owner = judgement.owner_of(registry.repo_path(row.locator))
                drafted = row_draft(registry, row)
                name = (owner.entry_id if owner is not None else
                        registry.entry_id(row.number) if row.number is not None else
                        registry.declared_form(drafted[0]) if drafted is not None else None)
                held.append((row.line, row.last_line, name))
            rows[registry.path] = held
            continue
        for path in judgement.candidates:
            owner = judgement.owner_of(path)
            outcome = registry.template.parse(registry.locator(path)) if owner is None else None
            files[path] = (owner.entry_id if owner is not None else
                           registry.entry_id(outcome.number) if outcome.kind == NUMBERED else path)
        files.update(judgement.drafts)

    def citer(path: str, line: int) -> str:
        if path in files:
            return files[path]
        if path not in rows:
            return path
        held = next(((name,) for first, last, name in rows[path] if first <= line <= last), None)
        if held is None:
            return f"the preamble of {path}"
        return held[0] if held[0] is not None else path

    return citer


def removal_admitted(registry: Registry, place: str | None, registries: dict[str, Registry]) -> bool:
    """Whether a citation of a removed entry of `registry` located in `place` (`places`) resolves (ADR-5.2):
    a temporary registry's as its cite-from policy admits it (`admitted`); a durable registry's only in a place its
    declared `shape.cited_from` lists, and absent that policy, nowhere."""
    if registry.is_temporary:
        return admitted(registry, place, registries)
    policy = registry.shape.cited_from if registry.shape is not None else None
    return policy is not None and (place if place is not None else UNREGISTERED) in policy


def admitted(registry: Registry, place: str | None, registries: dict[str, Registry]) -> bool:
    """Whether the cite-from policy of `registry` admits a citation of its entries located in `place`
    (`places`): its own entries always; under `shape.cited_from`, the places it lists (`"unregistered"` for None);
    absent, anywhere for a durable registry, and only the entries of a temporary registry for a temporary one, which
    is rooting."""
    if place == registry.key:
        return True
    policy = registry.shape.cited_from if registry.shape is not None else None
    if policy is None:
        return not registry.is_temporary or (place is not None and registries[place].is_temporary)
    return (place if place is not None else UNREGISTERED) in policy


def removing_commit(git: Git, registry: Registry, row: Row, tree: str | None, default: str | None,
                    index: DerivedIndex) -> str | None:
    """The first-parent commit that removed a temporary registry's entry: on the default branch's commit
    `default`, the first after which its row key or file, having existed, is absent (`final_removals`: a removal there
    is final, whatever later commits hold); else on the judged tree's commit `tree`, the last after which it is absent
    up to that commit (a deletion on a branch that has not landed, which restoring the row undoes); None when neither
    history removes it (a removal not yet committed). A durable registry's row its initial commit records removed
    names its removing commit (`Row.removed_by`, ADR-5.2), read, never walked."""
    if row.removed_by is not None:
        return row.removed_by
    if default is not None:
        found = final_removals(git, registry, (row,), default, index).get(row.number)
        if found is not None:
            return found
    if tree is None:
        return None
    return (_row_removal(git, registry, row, tree, index) if registry.is_file
            else _file_removal(git, registry, row, tree))


def final_removals(git: Git, registry: Registry, rows: tuple[Row, ...], tip: str,
                   index: DerivedIndex) -> dict[int, str]:
    """For each of a temporary registry's `rows` whose locator `tip`'s first-parent history held and then lost, the
    first commit after which it is absent (ADR-16.2): a removal is final once its commit is on the default
    branch, so a later commit that holds the row again does not undo it; a removal at or behind the Registry's horizon
    is known only from the Ledger, which the move of the horizon caught up (ADR-6.2). A file registry's row is held while the file
    holds its key, or its id in another prefix of the registry; a file follows exact moves. The walk is kept
    in the derived index with the tip it reached and resumed from there (`_absences`), so a default branch that moved
    by a commit costs the log of that commit."""
    plain = sorted((row for row in rows if row.locator.startswith(LOCATOR_MARK) == registry.is_file),
                   key=lambda row: row.number)
    if not plain:
        return {}
    locators = {(row.locator[len(LOCATOR_MARK):] if registry.is_file else registry.repo_path(row.locator)): row.number
                for row in plain}
    walked = _absences(git, registry, tip, index, None if registry.is_file else sorted(locators))
    start = registry.horizon
    return {locators[locator]: commit for locator, commit in walked.items() if locator in locators
            and (start is None or commit != start and not git.is_ancestor(commit, start))}


def _absences(git: Git, registry: Registry, tip: str, index: DerivedIndex,
              locators: list[str] | None) -> dict[str, str]:
    """The first commit of `tip`'s first-parent history after which each locator, held before it, is absent: for a
    file registry every row key its file ever held (`locators` None), for a directory registry each of `locators`.
    The record keeps the walk's state at the tip it reached; a tip that commit reaches by first parents resumes from
    it, walking only the commits since, and any other tip (a default branch force-pushed or reset) walks the whole
    history. Both give the same answer, the walk being a fold over the first-parent steps."""
    key: dict[str, Any] = {"path": registry.path, "file": registry.is_file, "prefixes": list(registry.prefixes)}
    if registry.is_file:
        key.update(rows=registry.rows.key_text(), peers=list(registry.peers))
    else:
        key["locators"] = locators
    stored = index.get("final-removals", key)
    since = None
    if stored is not None and (stored["tip"] == tip or history.first_parent_reaches(git, stored["tip"], tip)):
        since = stored["tip"]
    state = _thawed(stored, registry) if since is not None else _fresh(registry, locators)
    if since != tip:
        revisions = f"{since}..{tip}" if since is not None else tip
        if registry.is_file:
            _fold_rows(git, registry, revisions, state)
        else:
            _fold_files(git, registry, revisions, state)
        state["tip"] = tip
        index.put("final-removals", key, state)
    return dict(state["removed"])


def _fresh(registry: Registry, locators: list[str] | None) -> dict[str, Any]:
    if registry.is_file:
        return {"tip": None, "present": [], "removed": {}}
    return {"tip": None, "tracks": {locator: [False, None] for locator in locators}, "removed": {}}


def _thawed(stored: Any, registry: Registry) -> dict[str, Any]:
    """A mutable copy of a stored record (the index hands it out frozen)."""
    out: dict[str, Any] = {"tip": stored["tip"], "removed": dict(stored["removed"])}
    if registry.is_file:
        out["present"] = list(stored["present"])
    else:
        out["tracks"] = {locator: list(track) for locator, track in stored["tracks"].items()}
    return out


def _fold_rows(git: Git, registry: Registry, revisions: str, state: dict[str, Any]) -> None:
    out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root",
                    "--reverse", "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", revisions, "--",
                    registry.path).stdout
    versions = _file_versions(out, registry.path)
    keys = version_keys(git, registry)(list(dict.fromkeys(blob for _, blob in versions if blob is not None)))
    present = set(state["present"])
    removed = state["removed"]
    for commit, blob in versions:
        now = set(_row_keys(registry, keys[blob])) if blob in keys else set()
        for gone in sorted(present - now):
            removed.setdefault(gone, commit)
        present = now
    state["present"] = sorted(present)


def _fold_files(git: Git, registry: Registry, revisions: str, state: dict[str, Any]) -> None:
    tracks = {locator: history.Track(seen, current) for locator, (seen, current) in state["tracks"].items()}
    forms = history.BlobForms(git)
    removed = state["removed"]
    for commit, _, step in history.log_steps(git, revisions, (registry.path,)):
        before = {locator: track.current for locator, track in tracks.items()}
        history.apply_step(tracks, step, registry.follows, forms)
        for locator, track in tracks.items():
            if before[locator] is not None and track.current is None:
                removed.setdefault(locator, commit)
    state["tracks"] = {locator: [track.seen, track.current] for locator, track in sorted(tracks.items())}


def landed_removals(git: Git, registry: Registry, head: LedgerHead | None, default: str | None,
                    index: DerivedIndex) -> LedgerHead | None:
    """`head` as every judgement reads it (ADR-16.2): each active row of a temporary registry whose removal
    is on the default branch's first-parent history at `default` reads `removed`, recorded by `sync` or not, so a
    tree that holds or brings back its row or file reads it as a candidate whose number is taken, the verdict `sync`'s
    record gives. A durable registry's head, and a head with no such row, is returned as it is."""
    if head is None or default is None or not registry.is_temporary:
        return head
    active = tuple(row for row in head.rows if row.state == ACTIVE)
    gone = final_removals(git, registry, active, default, index)
    if not gone:
        return head
    return replace(head, rows=tuple(with_rows(head, [replace(row, state=REMOVED) for row in active
                                                       if row.number in gone])))


def last_absence(git: Git, registry: Registry, row: Row, tip: str, index: DerivedIndex) -> str | None:
    """The newest first-parent commit of `tip` that deleted `row`'s locator, a commit whose tree lacks it while its
    first parent's holds it, whatever later commits hold there (ADR-10.2): a retired entry's locator, once deleted, is
    no longer its own, a term minted again under the same key or another entry's file moved onto the path, and its
    own document last stood in that commit's first parent; None when no commit deleted it."""
    return (_row_removal(git, registry, row, tip, index, restored=True) if registry.is_file
            else _file_removal(git, registry, row, tip, restored=True))


def _row_removal(git: Git, registry: Registry, row: Row, tip: str, index: DerivedIndex,
                 restored: bool = False) -> str | None:
    """The removal on `tip`'s first-parent history of the file registry's row keyed by `row`'s locator: the last
    commit after which it is absent up to `tip`, or, `restored`, the last after which it is absent though a later
    commit holds it again; read from the file's one walk (`_row_removals`)."""
    walked = _row_removals(git, registry, tip, index).get(row.locator[len(LOCATOR_MARK):])
    if walked is None:
        return None
    present, last_absent, removal = walked
    return last_absent if restored else (None if present else removal)


def _row_removals(git: Git, registry: Registry, tip: str, index: DerivedIndex) -> dict[str, list]:
    """Every row key the file registry's file held on `tip`'s first-parent history, with whether the tip holds it, the
    last commit after which it was absent, and that commit unless a later one holds it again (`_row_removal`): one
    walk of the file's versions for all its keys, kept in the derived index (`row-removals`) under the tip, the file
    and its row form, so a read that asks for many rows walks the history once. The log names its output format,
    `--raw`: under `--diff-merges=first-parent` git prints a merge's patch against its first parent unless told
    otherwise, and those lines are not commits."""
    key = {"path": registry.path, "rows": registry.rows.key_text(), "prefix": registry.prefix,
           "peers": list(registry.peers), "slugs": registry.slugs, "tip": tip}
    stored = index.get("row-removals", key)
    if stored is not None:
        return stored["keys"]
    out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root",
                    "--reverse", "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", tip, "--",
                    registry.path).stdout
    versions = _file_versions(out, registry.path)
    keys = version_keys(git, registry)(list(dict.fromkeys(blob for _, blob in versions if blob is not None)))
    walked: dict[str, list] = {}
    present: set[str] = set()
    for commit, blob in versions:
        now = {key for key, _ in keys[blob]} if blob in keys else set()
        for gone in present - now:
            walked[gone][1] = walked[gone][2] = commit
        for held in now:
            if held in walked:
                walked[held][2] = None
            else:
                walked[held] = [True, None, None]
        present = now
    for held, track in walked.items():
        track[0] = held in present
    index.put("row-removals", key, {"keys": walked})
    return walked


def _file_versions(out: bytes, path: str) -> list[tuple[str, str | None]]:
    """Each commit of a `log --raw -z --no-renames --no-abbrev --format=%x01%H` output on `path`, oldest first, with
    the object `path` holds after it: the record's new object, None once deleted."""
    versions: list[tuple[str, str | None]] = []
    tokens = out.split(b"\0")
    index, current = 0, None
    while index < len(tokens):
        token = tokens[index].lstrip(b"\n")
        index += 1
        if token.startswith(b"\x01"):
            versions.append((token[1:].decode("ascii"), current))
        elif token.startswith(b":"):
            fields = token[1:].decode("ascii").split()
            if versions and tokens[index].decode("utf-8", "surrogateescape") == path:
                current = None if fields[4] == "D" else fields[3]
                versions[-1] = (versions[-1][0], current)
            index += 1
    return versions


def _file_removal(git: Git, registry: Registry, row: Row, tip: str, restored: bool = False) -> str | None:
    """`_row_removal` for a directory registry's file, followed through exact moves."""
    locator = registry.repo_path(row.locator)
    tracks = {locator: history.Track()}
    forms = history.BlobForms(git)
    removal = None
    for commit, _, step in history.log_steps(git, tip, (registry.path,)):
        before = tracks[locator].current
        history.apply_step(tracks, step, registry.follows, forms)
        after = tracks[locator].current
        if before is not None and after is None:
            removal = commit
        elif after is not None and not restored:
            removal = None
    return None if tracks[locator].current is not None and not restored else removal


def landed_pending(git: Git, index: DerivedIndex, registry: Registry, row: Row, coordinate: str | None) -> bool:
    """Whether the default branch's tree at `coordinate`, as this clone last fetched it, binds the entry of `row` by the
    rule `judge` binds by: its recorded file in the registry's directory, or its recorded key among the rows of the
    registry's file. For an entry pending in the judged tree, that tree, which never held it, is then behind the
    default branch; for one unbound there, the default branch still holds its file (`unbound_error`). False
    with no coordinate."""
    if coordinate is None:
        return False
    tree = CommitTree(git, DEFAULT, coordinate)
    if registry.is_file:
        data = tree.read(registry.path)
        return data is not None and row.locator[len(LOCATOR_MARK):] in _row_keys(registry, table_keys(index.rows(data, registry)))
    return registry.repo_path(row.locator) in tree.files(registry.path)


def pending_next(registry: Registry, entry_id: str, default_ref: str, landed: bool, local: bool) -> str:
    """The `next:` of a pending entry's refusal, `E-RESOLVE-PENDING` and `E-CITE-PENDING` alike.
    `landed` (`landed_pending`): the default branch `default_ref` binds it, and the merge of that branch is the whole
    `next:`. Else, outside local mode, fetch the default branch first, on which the entry may have landed since the
    last fetch, then, if it has not landed there, merge the branch that holds its document (ADR-26.2.24.7: a merge
    chosen before the fetch merges a branch whose landing the clone has not seen); in local mode, merge that branch;
    else relink it to its document in this tree (a row, in a file registry). Never `tessr retire`: from this tree, a branch not landed yet, or landed since the last fetch, reads as
    one abandoned, and a retirement is returned only by `tessr ledger restore`: drafted like the retirement, or at once
    with `--now`, a red button (ADR-34.2.3)."""
    if landed:
        return f"git merge {operand(default_ref)}"
    held = "row" if registry.is_file else "file"
    relink = f"if this tree holds the document under another name: tessr relink {entry_id} <its {held} in this tree>"
    if local:
        return f"merge the branch that holds its document first; {relink}"
    return (f"fetch {operand(default_ref)}, on which it may have landed since this clone last fetched it: "
            f"{wire.FETCH_NEXT}; if it has not landed there, merge the branch that holds its document; {relink}")


def landed_clause(default_ref: str) -> str:
    """What a pending entry's refusal says of the judged tree when the default branch binds the entry
    (`landed_pending`)."""
    return f"{default_ref} holds it, so this tree is behind the default branch"


def shallow_error(location: str, subject: str, reason: str, path: str | None = None) -> Diagnostic:
    if reason == "grafts":
        return Diagnostic("E-RESOLVE-SHALLOW", location,
                          f"{subject} needs history, and this repository holds info/grafts, which no flag neutralises",
                          "a repository without grafts", "a non-empty info/grafts",
                          "git replace --convert-graft-file", path=path)
    return Diagnostic("E-RESOLVE-SHALLOW", location, f"{subject} needs history this shallow clone lacks",
                      "the full history", "a shallow clone", "git fetch --unshallow", path=path)


def released_error(code: str, location: str, registry: Registry, entry: EntryState, epoch: int | None,
                   path: str | None = None) -> Diagnostic:
    """A citation (`E-CITE-RELEASED`) or a resolution (`E-RESOLVE-RELEASED`) of a released id: the
    reset's epoch and the released row's last locator; `path`, the file `location` is in (`Diagnostic.path`)."""
    former = (f"its document was {registry.repo_path(entry.row.locator)}" if entry.row.locator
              else "no document was recorded for it")
    by = f"reset {epoch}" if epoch is not None else "a reset"
    return Diagnostic(code, location, f"{entry.entry_id} was released by {by} of registry {registry.key} ({former})",
                      "an id that resolves", "a released id",
                      "cite the document's new id, which its adoption printed, or remove the citation", path=path)


def removed_error(code: str, location: str, registry: Registry, entry: EntryState, commit: str | None,
                  tree_label: str, path: str | None = None) -> Diagnostic:
    """A citation (`E-CITE-REMOVED`) or a resolution (`E-RESOLVE-REMOVED`) of an entry removed from a temporary
    registry, or of a number a durable registry's history removed before its ledger existed (ADR-5.2), naming
    the commit that removed it by its first 12 hexadecimal digits, as the Coordinate stamp names a commit, so its text
    is one `git show` away; a durable registry's citation's `next:` also offers to list the citing file `path` as a
    record of history; `path`, the file `location` is in (`Diagnostic.path`)."""
    member = registry.repo_path(entry.row.locator)
    where = registry.path if registry.is_file else member
    if commit is None:
        what = f"{entry.entry_id} was removed from registry {registry.key} in the {tree_label} tree, not yet committed"
        found, show = f"{entry.entry_id} removed in the {tree_label} tree", f"git show {operand(f'HEAD:{where}')}"
    else:
        named = commit[:12]
        what = f"{entry.entry_id} was removed from registry {registry.key} by commit {named}"
        found, show = f"{entry.entry_id} removed by {named}", f"git show {operand(f'{named}^:{where}')}"
    if code == "E-CITE-REMOVED" and not registry.is_temporary:
        return Diagnostic(code, location, what, "an id that resolves", found,
                          f"cite what {entry.entry_id} produced, remove the citation, or, if {path} records history, "
                          "list it in citations.history", path=path)
    if code == "E-CITE-REMOVED":
        return Diagnostic(code, location, what, "an id that resolves", found,
                          "remove the citation, or cite the durable record of what the entry produced", path=path)
    return Diagnostic(code, location, what, "an entry that resolves", found, f"read its last text: {show}",
                      path=path)


def sole_candidate(registry: Registry, judgement: Judgement, entry: EntryState) -> str | None:
    """The one unregistered candidate of the judged tree that could be the unbound `entry`, by the rule
    `E-ENTRY-UNREGISTERED`'s `next:` names an entry with (AC-30): its name or row states the entry's number, or states
    none while the entry is its registry's only unbound one; None when no candidate or several could be. A candidate
    the tree names as another entry's file (a retired entry's move, a pending entry's earlier file) is none."""
    alone = sum(1 for other in judgement.entries.values() if other.state == UNBOUND) == 1
    found = []
    for member in judgement.unregistered:
        if member in judgement.retired_moves or member in judgement.earlier_files:
            continue
        if registry.is_file:
            row = judgement.rows.find(registry.locator(member)[len(LOCATOR_MARK):])
            stated = row.number if row is not None else None
        else:
            outcome = registry.template.parse(registry.locator(member))
            if outcome.kind == REFUSED:
                continue
            stated = outcome.number if outcome.kind == NUMBERED else None
        if stated == entry.row.number or (stated is None and alone):
            found.append(member)
    return found[0] if len(found) == 1 else None


def _ending(entry_id: str) -> str:
    """The retirement an unbound Entry's `next:` offers last (ADR-34.2.9): drafted, a line the branch carries for
    review; with `--by` or `--force`, which `E-RETIRE-BOUND` asks of an Entry the default branch binds (ADR-5.2)."""
    return (f"to end it, drafted, if it is superseded: tessr retire {entry_id} --by <its successor>; if it is withdrawn "
            f"for good: tessr retire {entry_id} --force")


def reformed_error(registry: Registry, entry: EntryState, tree_label: str, reformed: Reformed) -> Diagnostic:
    """`E-ENTRY-UNBOUND` of an Entry a changed Row form would give another row (`Judgement.reformed`): the row that
    bore its key, with what the new form reads there; its `next:` is first to keep the form declared before."""
    now = reformed.row
    says = "no key" if now is None else registry.entry_id(now.number) if now.number is not None else f"the key {now.key}"
    former = reformed.former
    declared = f'on = "{former.on}"' + (f', column = "{former.column}", key = "{former.key}"' if former.on == TABLE else
                                        f", level = {former.level}, syntax = \"{former.syntax}\"")
    where = f"{registry.path}:{reformed.line}"
    return Diagnostic("E-ENTRY-UNBOUND", where,
                      f"{entry.entry_id} is unbound in the {tree_label} tree: registries.{registry.key}.rows changed, and "
                      f"the row that was {entry.entry_id} states {says} under the new form",
                      f"a form under which that row states {entry.entry_id}", says,
                      f"keep the declared form, registries.{registry.key}.rows with {declared}; or, if the new one is "
                      f"right, write {entry.entry_id} in the key of that row", path=registry.path)


def shared_errors(registry: Registry, judgement: Judgement) -> list[Diagnostic]:
    """`E-ENTRY-SHARED` (ADR-draft-4b6ca5-10.2), one for each row of a File registry two active Entries or more are
    bound to: a Ledger an earlier build wrote, or a restore. The first number is the row's, and the `next:` retires
    each later one by it."""
    holders: dict[str, list[EntryState]] = {}
    for number in sorted(judgement.entries):
        entry = judgement.entries[number]
        if entry.resolves and entry.key is not None:
            holders.setdefault(entry.key, []).append(entry)
    out = []
    for key, entries in holders.items():
        if len(entries) < 2:
            continue
        row = judgement.rows.find(key)
        first, later = entries[0].entry_id, [entry.entry_id for entry in entries[1:]]
        out.append(Diagnostic("E-ENTRY-SHARED", f"{registry.path}:{row.key_line}:{row.key_column}",
                              f"the row {key} is {first} and {' and '.join(later)}: the ledger holds an active entry for "
                              "each at its key", "one active entry for one row", f"{len(entries)} active entries",
                              " && ".join(f"tessr retire {entry_id} --by {first}" for entry_id in later),
                              path=registry.path))
    return out


def unbound_error(registry: Registry, entry: EntryState, tree_label: str, candidate: str | None = None,
                  landed: str | None = None, staged: str | None = None):
    """`E-ENTRY-UNBOUND` for `entry`, its `next:` naming `candidate` when the judged tree holds exactly one file or row
    that could be it (`sole_candidate`), else a placeholder for it. `landed`: the default branch's ref when that branch,
    as last fetched, binds a directory registry's entry at its recorded file (`landed_pending`); its `next:` is then the
    file's restore from that ref, or its relink, or its retirement with `--by` or `--force`, which `E-RETIRE-BOUND`
    asks of an Entry the default branch binds (ADR-5.2), drafted: a line reviewed with the branch, deleted to undo it
    (ADR-34.2.9). `staged`: the path the index alone moves the working tree's unbound entry to, exactly; its
    `next:` is then the order that passes, that move committed alone, then the edit, or the relink (ADR-8.2). A File
    registry's row names none either way, and its retirement is offered with `--by` or `--force`, which every
    retirement of an Entry accepts whether or not the default branch binds it."""
    if registry.is_file != entry.row.locator.startswith(LOCATOR_MARK):
        recorded = entry.row.locator
        wanted = f"a row keyed {entry.entry_id}" if registry.is_file else f"one file the template numbers {entry.row.number}"
        return fail("E-ENTRY-UNBOUND", registry.path,
                    f"{entry.entry_id} is unbound in the {tree_label} tree: the ledger records it as {recorded}, a "
                    "locator of the other storage kind, and no candidate states its number", wanted,
                    "no such candidate" if recorded.startswith(LOCATOR_MARK) or registry.is_file else "none",
                    f"bind it to its {'row' if registry.is_file else 'file'}: tessr relink {entry.entry_id} "
                    f"<its {'row' if registry.is_file else 'file'}>", path=registry.path)
    path = registry.repo_path(entry.row.locator)
    if registry.is_file:
        return fail("E-ENTRY-UNBOUND", path,
                    f"{entry.entry_id} is unbound in the {tree_label} tree: its row key is gone from {registry.path} "
                    "(a renamed row heading or key cell, or a removed row)", f"a row keyed {entry.row.locator[1:]}",
                    "no such row", f"to restore it, put its row back in {registry.path}; to bind it to its new key: "
                    f"tessr relink {entry.entry_id} "
                    f"{operand(candidate) if candidate else operand(registry.path) + '#<its new key>'}; "
                    f"{_ending(entry.entry_id)}",
                    path=registry.path)
    relink = f"tessr relink {entry.entry_id} {operand(candidate) if candidate else '<its file>'}"
    if staged is not None:
        remedy = (f"to keep the move git proves, commit it alone, then the edit: git commit -m "
                  f"{operand(f'Move {entry.entry_id}')}; to bind it to the new path instead: tessr relink "
                  f"{entry.entry_id} {operand(staged)}")
        return fail("E-ENTRY-UNBOUND", path,
                    f"{entry.entry_id} is unbound in the {tree_label} tree: its file is gone, or was moved and edited "
                    "in one step", f"the file {path}, or an exact move of it", "no file git proves to be it", remedy,
                    path=path)
    remedy = (f"{landed} binds {entry.entry_id} at {path}: git checkout {operand(landed)} -- {operand(path)}; to bind "
              f"it to another file: {relink}; {_ending(entry.entry_id)}"
              if landed is not None else f"to restore it: put {path} back; to bind it to another file: {relink}; "
              f"{_ending(entry.entry_id)}")
    return fail("E-ENTRY-UNBOUND", path,
                f"{entry.entry_id} is unbound in the {tree_label} tree: its file is gone, or was moved and edited "
                "in one step", f"the file {path}, or an exact move of it", "no file git proves to be it", remedy,
                path=path)
