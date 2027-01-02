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

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Collection, Iterable

from ..config.config import REGISTRIES_FILE, RESERVED_FOLDERS, UNREGISTERED, Registry, registries_at_many, relocated
from ..config.template import NUMBERED, REFUSED, number_in
from ..documents.rows import LOCATOR_MARK, FileRow, RowTable, row_keys
from ..foundation import clonefiles, leftout, wire
from ..foundation.errors import Blank, Diagnostic, branch_in_next, command, fail, file_in_next, is_utf8, operand
from ..foundation.gitio import INDEX_FILE_ENV, Git, kept_property, remembered
from ..foundation.landing import beyond_head, changes, commit_staged, free, named_file
from ..foundation.numbers import number_of
from . import history
from .deciding import HELD, OUT, READ, Files, Reading
from .index import IN_FLIGHT, UNREAD_ROWS, DerivedIndex
from .ledger import ACTIVE, REMOVED, RETIRED, VACATED, DraftPair, LedgerHead, Row, former_of, with_rows
from .ledger import recorded_removals as ledger_removals
from .ledger import RELEASED as RELEASED  # re-exported: the citations package reads every entry state from here
from . import moves as moving
from .drafts import row_draft
from . import moved_storage
from .kept_places import MOST_NAMED, Retitled, SecondDocument, keep, landed_rows, says_number_alone
from .recorded_documents import RecordedDocuments, recorded_documents
from .shown import History, drafted_places
from .states import BOUND, FOLLOWED, OTHER_KIND, PENDING, RELINKED, RESOLVING, SHALLOW, UNBOUND
from .states import DRAFT as DRAFT  # re-exported, as RELEASED is
from .states import shallow_error as shallow_error
from .trees import (DEFAULT, CommitTree, IndexTree, Tree, WorktreeTree, history_cut, index_beneath,
                    parse_raw)

DOCUMENT_ENDINGS = (".md", ".mdx", ".markdown", ".rst", ".adoc", ".txt", ".mediawiki")
"""The endings of the files whose names hold a number that no grant gives (ADR-2.2); an image's is not read."""


@dataclass(frozen=True)
class EntryState:
    """One ledger row's state in a judged tree: `path` is the file it resolves to (for a file registry, the
    registry's file), `key` the row key of a file registry's entry, and `followed_from` the path a followed entry
    was followed from: its locator below the declaration whose history holds it, a former one across a move. `restated`: the row
    of an unbound one that an earlier Row form keyed, where it states another number now. A draft `brief` answers (state
    `DRAFT`) has no ledger row: its `row` is None."""

    row: Row | None
    entry_id: str
    state: str
    path: str | None
    key: str | None = None
    followed_from: str | None = None
    restated: FileRow | None = None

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
class MovedFile:
    """The Entry whose file git proves a candidate to be an exact move of, the path the Ledger records it at,
    and the key of the Entry's registry."""

    entry: EntryState
    recorded: str
    registry: str

    @property
    def retired(self) -> bool:
        return self.entry.state == RETIRED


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
    data: bytes | None = None
    moved_files: dict[str, MovedFile] = field(default_factory=dict)
    """Each unregistered candidate git proves to be an exact move of the file of an Entry that does not follow it
    (ADR-5.2): a retired Entry of this registry, or an unbound or retired Entry of another one (`judge_all`)."""
    earlier_files: dict[str, EntryState] = field(default_factory=dict)
    """Each unregistered candidate at a path the ledger once recorded for an entry pending in the judged tree: that
    entry's earlier file, which an earlier build's relink moved its row away from (ADR-5.2)."""
    stated_pending: dict[str, EntryState] = field(default_factory=dict)
    """Each unregistered candidate that states a pending entry's id, by the number its name gives or the id of its
    first line, `# <id> — <title>` as `tessr mint` writes it: that entry's file, which a relink binds (ADR-26.2.24.7)."""
    staged_moves: dict[int, str] = field(default_factory=dict)
    """Each entry unbound in the working tree whose file the index alone moves exactly, by number, with the path the
    move lands on: the commit of the index alone binds it (ADR-8.2), which its `E-ENTRY-UNBOUND` names."""
    lines: dict[int, str] = field(default_factory=dict)
    """The path each `relink` line of the tree names, by its entry's number (`relinks`), whether it holds or not."""
    seconds: dict[str, SecondDocument] = field(default_factory=dict)
    """Each second document at a place that says only the number of its Entry, by member (ADR-5.2, *A place keeps its
    Entry's document*, `kept_places.keep`): unregistered, and its Entry has the state of an empty place."""
    earlier: dict[int, moved_storage.Earlier] = field(default_factory=dict)
    """Each Entry whose document a new storage path left where the Default branch bound it, by number (`moved_storage`)."""
    retitled: list[Retitled] = field(default_factory=list)
    """Each Entry that keeps its document under a title the branch changed, by number (`kept_places.keep`)."""
    emptied: frozenset[int] = frozenset()
    """The Entries at whose place, which the default branch emptied, the tree holds what may be another document, not judged
    yet (`kept_places.keep`): `judge` first asks whether the names say more."""
    twins: dict[str, list[Diagnostic]] = field(default_factory=dict)
    """The refusal of the rows of one key, by key, where one of them alone has the title of the Entry's document
    (`kept_places.keep`, ADR-9.2)."""
    unproven: str | None = None
    """Why those moves cannot be proven (`shallow` or `grafts`), when the registry holds an unregistered candidate and
    a retired entry whose recorded file the judged tree lacks."""

    index: DerivedIndex | None = None
    """The Derived index that `recorded` is read through; None for a File registry, whose rows their keys name, and where
    no Ledger is."""
    old_lines: dict[int, tuple[int, str]] = field(default_factory=dict)
    """Each old line of the tree's moves file (ADR-5.2, *A line met again*), by its number: its entry and its path."""
    elsewhere: frozenset[int] = frozenset()
    """The active entries given on a branch that has not landed, whose document this tree has not either (ADR-5.2, *A number
    given on a branch that has not landed*): each is pending, and `recorded` says of none whose a document is."""

    @property
    def recorded(self) -> RecordedDocuments | None:
        """What the Ledger says each number names, read once a request and kept no longer; None where `index` is."""
        return None if self.index is None else \
            recorded_documents(self.tree.git, self.index, self.registry, self.head).leaving(self.elsewhere)

    def edited(self, places: dict[int, str]) -> dict[int, str]:
        """Those of `places`, the file of each entry, whose text is not the one of the entry's row, the titles of the two
        texts read together."""
        blobs = self.tree.blobs(list(places.values()))
        changed = {number: path for number, path in places.items() if blobs[path] != self.entries[number].row.blob}
        if changed:
            of = {blobs[path]: path for path in changed.values()}

            def texts(wanted: list[str]) -> dict[str, bytes | None]:
                read = self.tree.read_many([of[blob] for blob in wanted])
                return {blob: read[of[blob]] for blob in wanted}
            with leftout.of(self.tree):
                self.recorded.read_titles(of, texts, of)
            self.recorded.read_titles(blob for number in changed if (blob := self.entries[number].row.blob))
        return changed

    def as_recorded(self, number: int, path: str) -> bool:
        """Whether the file at `path` has the text or the title of the entry's row, told with no read of the Ledger's
        history."""
        blob, last = self.tree.blobs([path])[path], self.entries[number].row.blob
        if blob == last:
            return True
        with leftout.of(self.tree):
            title = self.recorded.title(blob, lambda: self.tree.read(path), path)
        return bool(title) and title == self.recorded.title(last)

    def owner(self, path: str) -> int | None:
        """The entry whose document the file at `path` is by the Ledger's record, None where nothing says it."""
        return None if self.recorded is None else _document_of(self.registry, self.tree, self.recorded, path)

    def holds_another(self, number: int) -> bool:
        """Whether the file that entry `number` is at holds a text recorded for others and not for it."""
        path = self.entries[number].path
        return self.recorded is not None and path in self.tree.files(self.registry.path) \
            and self.recorded.text_of_another(number, self.tree.blobs([path])[path])

    def untold(self, number: int, path: str) -> bool:
        """Whether nothing but its author's word says which is the document of entry `number`: the file at its recorded place,
        or the one at `path`. The Ledger knows the text of neither, and neither has a title."""
        row = self.head.row(number)
        if self.recorded is None or row is None or row.locator.startswith(LOCATOR_MARK):
            return False
        files = self.tree.files(self.registry.path)
        with leftout.of(self.tree):
            return all(place in files and self.recorded.untold(
                self.tree.blobs([place])[place], lambda place=place: self.tree.read(place), place)
                for place in (self.registry.repo_path(row.locator), path))

    @kept_property
    def one_unbound(self) -> bool:
        """Whether one entry alone is unbound."""
        return sum(1 for entry in self.entries.values() if entry.state == UNBOUND) == 1

    @kept_property
    def stating(self) -> dict[int | None, list[str]]:
        """The unregistered candidates that may be an unbound entry's, by the number that each one's name or row states, None
        for none (`sole_candidate`)."""
        out: dict[int | None, list[str]] = defaultdict(list)
        for member in self.unregistered:
            if member in self.earlier_files or member in self.seconds:
                continue
            if self.registry.is_file:
                row = self.rows.find(self.registry.locator(member)[len(LOCATOR_MARK):])
                out[row.number if row is not None else None].append(member)
            elif (outcome := self.registry.read(self.registry.locator(member))).kind != REFUSED:
                out[outcome.number if outcome.kind == NUMBERED else None].append(member)
        return out

    @kept_property
    def places(self) -> frozenset[str]:
        """Every candidate and every place of an entry, as a line of the moves file names it (`declared_place`)."""
        return frozenset(declared_place(self.registry, member) for member in
                         (*self.candidates, *(entry.member for entry in self.entries.values() if entry.member)))

    @kept_property
    def _second_of(self) -> dict[int, SecondDocument]:
        return {second.number: second for second in self.seconds.values()}

    def second_at(self, number: int) -> SecondDocument | None:
        """The second document at the place of entry `number`, None where none stands."""
        return self._second_of.get(number)

    def row_errors(self) -> list[Diagnostic]:
        """The refusals of a File registry's file, in its order: those of `twins` in place of the ones that two rows of
        one key get where nothing says which is the Entry's."""
        told = {(row.key_line, row.key_column) for row in self.rows.duplicates if row.key in self.twins}
        path = self.registry.path
        return [Diagnostic(error.code, f"{path}:{error.line}:{error.column}", error.message, error.expected, error.found,
                           error.next, path=path) for error in self.rows.errors if (error.line, error.column) not in told] \
            + [error for errors in self.twins.values() for error in errors]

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
    records = tree.changes_under(prefixes)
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


@leftout.of_tree(3)
def judge(git: Git, registry: Registry, head: LedgerHead | None, tree: Tree, index: DerivedIndex,
          default: str | None = None) -> Judgement:
    """The registry judged in `tree` against `head`, its former prefixes read from that head's `prefixes` record
    but for those it is inert for (ADR-1.2, `Registry.inert`): the judgement's registry reads them as it numbers. Told
    the `default` branch's commit, it asks whose document stands at each place (`kept_places.keep`); a judge of a tree
    that nobody writes in, that commit's own or an older one's, tells none. A place that the default branch emptied is
    judged where the names ask nothing of its Entry (ADR-5.2, *Two files for one Entry*): one question, never two."""
    judgement = _judge(git, registry, head, tree, index, default)
    if not judgement.emptied:
        return judgement
    from .changed_names import changed_names
    names = changed_names(git, index, judgement, default, "")
    left = frozenset(number for number in judgement.emptied if not names.tells(number))
    return _judge(git, registry, head, tree, index, default, left) if left else judgement


def _judge(git: Git, registry: Registry, head: LedgerHead | None, tree: Tree, index: DerivedIndex, default: str | None,
           emptied: frozenset[int] = frozenset()) -> Judgement:
    """`judge`, the places that the default branch emptied judged for `emptied` alone."""
    if head is not None:
        registry = registry.reading(former_of(registry.prefix, head.prefixes, registry.inert))
    if registry.is_file:
        return _judge_file(git, registry, head, tree, index, default)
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
    if head is not None and not head.projected and head.commit:
        judgement.index = index
        absent += _at_earlier_places(git, index, judgement, default or landing_commit(tree)) if not tree.scope else []
        judgement.elsewhere = _given_elsewhere(git, judgement, default or landing_commit(tree))
        for number in judgement.elsewhere:
            judgement.entries[number] = EntryState(head.row(number), registry.entry_id(number), PENDING, None)
    lines = relinks(git, index, registry, head, tree, judgement.recorded)
    judgement.lines, judgement.old_lines = lines.paths, lines.old
    if judgement.lines:
        for number, path in holding(judgement, judgement.lines).items():
            judgement.entries[number] = EntryState(head.row(number), registry.entry_id(number), RELINKED, path)
    absent = [row for row in absent if row.number not in judgement.entries]
    if absent:
        reason = history_gap(git, tree.commit, registry.horizon)
        if reason is not None:
            judgement.shallow_reason = reason
            for row in absent:
                judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), SHALLOW, None)
        else:
            _follow(git, registry, rows, absent, tree, index, judgement, default)
            if judgement.index is not None:
                for number in _place_of_others(git, judgement, [row for row in absent if row.number not in judgement.earlier],
                                               default or landing_commit(tree)):
                    judgement.entries[number] = EntryState(head.row(number), registry.entry_id(number), PENDING, None)
    if judgement.earlier:
        moved_storage.second_documents(git, judgement, judgement.earlier, default or landing_commit(tree))
    keep(git, index, judgement, default, _keys_reader(git, index), emptied)
    resolved = {entry.path for entry in judgement.entries.values() if entry.path is not None}
    judgement.unregistered = [path for path in judgement.candidates if path not in resolved]
    if judgement.index is not None:
        judgement.elsewhere |= _pending_elsewhere(git, judgement, default or landing_commit(tree))
    if judgement.unregistered and retired:
        _retired_moves(git, registry, rows, retired, tree, index, judgement)
    _earlier_files(registry, judgement)
    _stated_pending(registry, judgement)
    return judgement


def _at_earlier_places(git: Git, index: DerivedIndex, judgement: Judgement, default: str | None) -> list[Row]:
    """The rows of the entries that a new storage path moved away from their document (`moved_storage.earlier`), taken from the
    place that it gives them, but for each whose document stays, which is bound there. A Scope's store holds its tip alone,
    so its history says nothing of one (ADR-33.2.4)."""
    registry, recorded = judgement.registry, judgement.recorded
    judgement.earlier = moved_storage.earlier(
        git, index, judgement, default, lambda row, blob: _its_own(recorded, row, blob),
        lambda path: first_line_number(registry, judgement.tree.shown(path)),
        lambda path, tip: list(_ever_at(git, registry, [path], [tip])[path]))
    gone = []
    for number, was in judgement.earlier.items():
        entry = judgement.entries.pop(number, None)
        row = entry.row if entry is not None else judgement.head.row(number)
        if was.path in judgement.tree.files(registry.path) and not _written_since(git, judgement, row, was.path, default):
            judgement.entries[number] = EntryState(row, registry.entry_id(number), FOLLOWED, was.path, followed_from=was.path)
        elif entry is not None:
            gone.append(row)
    return gone


def _written_since(git: Git, judgement: Judgement, row: Row, path: str, default: str | None) -> bool:
    """Whether the file at `path`, where the document of the active entry of `row` stood, was written once the Default branch
    had deleted that document, and is another by its text and its title (ADR-5.2, *A place keeps its Entry's document*)."""
    if default is None or row.state != ACTIVE or git.object_ids([f"{default}:{path}"])[f"{default}:{path}"] is not None:
        return False
    tree = judgement.tree
    return not _its_own(judgement.recorded, row, tree.blobs([path])[path], lambda: tree.read(path), path) \
        and bool(_ever_at(git, judgement.registry, [path], [default])[path])


def landing_commit(tree: Tree) -> str | None:
    """The commit that says what has landed for a judge told no default branch: the one that `tree` is."""
    return tree.commit if tree.kind == "commit" else None


def _given_elsewhere(git: Git, judgement: Judgement, default: str | None) -> frozenset[int]:
    """The active entries given on a branch that has not landed (ADR-5.2, *A number given on a branch that has not
    landed*), of those that their place alone binds, whose document the tree is not known to hold: the file there may be
    another entry's document, by the record, or because the Ledger or a line has there another whose document no file here
    is known to be, and no history here ever held its own there."""
    registry, tree, recorded = judgement.registry, judgement.tree, judgement.recorded

    def its_own(number: int, blob: str | None, read: Callable[[], bytes | None] | None = None, path: str | None = None) -> bool:
        return _its_own(recorded, judgement.entries[number].row, blob, read, path)

    def shown_own(number: int, path: str) -> bool:
        """Whether the file as the disk holds it is the entry's document, asked with no git process."""
        data = tree.shown(path)
        return data is not None and its_own(number, git.object_oid("blob", data), lambda: data, path)

    bound = {number: entry.path for number, entry in judgement.entries.items() if entry.state == BOUND}
    held = CommitTree(git, "HEAD", tree.commit).listed(registry.path) if tree.commit is not None else {}
    asked = {number: path for number, path in bound.items() if held.get(path) != judgement.entries[number].row.blob
             and first_line_number(registry, tree.shown(path)) != number}
    recorded.read_titles([blob for number, path in asked.items() if path in held  # in one read
                          for blob in (held[path], judgement.entries[number].row.blob)])
    unproven = {number: path for number, path in asked.items() if not its_own(number, held.get(path))
                and not shown_own(number, path)}
    if not unproven:
        return frozenset()
    blobs = tree.blobs(judgement.candidates)
    strange = {number: path for number, path in judgement.edited(unproven).items() if not judgement.as_recorded(number, path)
               and not its_own(number, blobs[path])}
    if not strange:
        return frozenset()
    trees = [tree, *([CommitTree(git, DEFAULT, default)] if default is not None else [])]
    lines = [[(registry.id_number(entry_id), path) for _, entry_id, path
              in moving.read(each, registry.declared_form).relink_lines] for each in trees]
    claims: dict[str, set[int]] = {path: set() for path in strange.values()}
    for number, path in [*(line for said in lines for line in said), *(
            (row.number, registry.repo_path(place)) for row in judgement.head.rows for place in recorded.places(row.number)
            if row.state == ACTIVE and not place.startswith(LOCATOR_MARK))]:
        if path in claims:
            claims[path].add(number)
    others = {number: owner for number, path in strange.items() if (owner := judgement.owner(path)) not in (None, number)
              or judgement.holds_another(number)}
    doubtful = {number: path for number, path in strange.items() if number in others or claims[path] - {number}}
    if not doubtful:
        return frozenset()
    here = {judgement.owner(path) for path in judgement.candidates} | {number for number, path in lines[0] if path in blobs}
    tips = [tip for tip in dict.fromkeys((default, tree.commit)) if tip is not None]
    if any(history_gap(git, tip, registry.horizon) is not None for tip in tips):
        return frozenset()

    ever: dict[str, dict[str, set[str]]] = {}

    def held_ever(number: int) -> dict[str, set[str]]:
        if not ever:
            ever.update(_ever_at(git, registry, list(strange.values()), tips))
        return ever[bound[number]]

    def known(number: int) -> bool:
        """Whether a file of the tree is known for the document of the entry, by the record or by the history of its place."""
        return number in here or number in bound and (number not in strange or any(
            its_own(number, blob) for blob in held_ever(number)) or _unproven(recorded, held_ever(number)))

    def given(number: int, path: str) -> bool:
        return not known(number) and (number in others or not all(map(known, claims[path] - {number})))

    return frozenset(number for number, path in doubtful.items() if given(number, path))


def _place_of_others(git: Git, judgement: Judgement, absent: list[Row], default: str | None) -> frozenset[int]:
    """Those of the `absent` that the history of their place alone calls unbound, or follows to another file, though it
    held there documents of others alone: they were given on a branch that has not landed (ADR-5.2). Whether a file here
    has their text is `_pending_elsewhere`'s to ask."""
    registry, tree, recorded = judgement.registry, judgement.tree, judgement.recorded
    lost = {row.number: registry.repo_path(row.locator) for row in absent
            if judgement.entries[row.number].state in (UNBOUND, FOLLOWED)}
    tips = [tip for tip in dict.fromkeys((default, tree.commit)) if tip is not None]
    if not lost or any(history_gap(git, tip, registry.horizon) is not None for tip in tips):
        return frozenset()
    ever = _ever_at(git, registry, list(lost.values()), tips)
    recorded.read_titles(blob for held in ever.values() for blob in held)
    told = {path: [blob for blob in held if recorded.knows(blob) or recorded.reads(blob)] for path, held in ever.items()}
    return frozenset(number for number, path in lost.items() if told[path] and not _unproven(recorded, ever[path])
                     and all(recorded.of_another(number, blob) for blob in told[path]))


def _unproven(recorded: RecordedDocuments, held: dict[str, set[str]]) -> bool:
    """Whether one of `held`, every text that a place held (`_ever_at`), may be the document of any entry: a reader fails on
    it, the Ledger recorded it for none, and no version before it at that place says whose it is."""
    def told(blob: str) -> bool:
        return recorded.knows(blob) or recorded.reads(blob)

    proven = {blob for blob in held if told(blob)}
    ahead = [blob for blob in held if blob not in proven]
    while found := [blob for blob in ahead if any(old in proven or old not in held and told(old) for old in held[blob])]:
        proven.update(found)
        ahead = [blob for blob in ahead if blob not in proven]
    return bool(ahead)


def _ever_at(git: Git, registry: Registry, paths: list[str], tips: list[str]) -> dict[str, dict[str, set[str]]]:
    """The blob of each text that a commit that one of `tips` reaches put at each of `paths`, files of `registry`, with the
    ones that it replaced there; told by one log, of their folder where they are more than a command line of git names."""
    steps = parse_raw(git.check("log", "--format=", "--raw", "--no-abbrev", "--no-renames", "-m", "-z", *tips, "--",
                                *(paths if len(paths) <= MOST_NAMED else [registry.path])).stdout) if tips else []
    held: dict[str, dict[str, set[str]]] = {path: {} for path in paths}
    for step in steps:
        if step.status != "D" and step.path in held:
            held[step.path].setdefault(step.new_blob, set()).update([step.old_blob] if step.status == "M" else ())
    return held


def _pending_elsewhere(git: Git, judgement: Judgement, default: str | None) -> frozenset[int]:
    """The active entries pending in the tree whose document the default branch has not either, nor any unregistered file
    here."""
    pending = {number for number, entry in judgement.entries.items() if entry.state == PENDING and entry.row.state == ACTIVE
               and not restorable(git, judgement.index, judgement, entry, default)}
    return frozenset(pending - {judgement.owner(path) for path in judgement.unregistered}) if pending else frozenset()


def _keys_reader(git: Git, index: DerivedIndex) -> Callable[[Registry, str], list[str]]:
    """`keys_seen` of a registry and a commit, for the rule of places."""
    return lambda registry, tip: keys_seen(git, registry, tip, index)


def recorded_file(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead | None, number: int, tree: Tree,
                  default: str | None) -> str | None:
    """The file that `judge` binds the Entry `number` of a directory registry to where it stands at its recorded path, told
    with no judgement of the others: the document there is its own, and no line of the tree takes it elsewhere. None anywhere
    else, and where the rule of places (`kept_places.keep`) has to be asked."""
    row = next((row for row in head.rows if row.number == number), None) if head is not None and not registry.is_file else None
    if row is None or row.state in VACATED or row.state == RETIRED or number in head.shielded \
            or row.locator.startswith(LOCATOR_MARK):
        return None
    path = registry.repo_path(row.locator)
    blob = tree.files(registry.path).get(path)
    if blob is None:
        return None
    registry = registry.reading(former_of(registry.prefix, head.prefixes, registry.inert))
    if any(registry.id_number(entry_id) == number and to != path
           for _, entry_id, to in moving.read(tree, registry.declared_form).relink_lines):
        return None
    if blob == row.blob or head.projected or not head.commit:
        return path
    if default is not None and says_number_alone(registry, row):
        return None
    own = first_line_number(registry, tree.read(path)) == number or _its_own(
        recorded_documents(git, index, registry, head), row, blob, lambda: tree.read(path), path)
    return path if own else None


def _its_own(recorded: RecordedDocuments, row: Row, blob: str | None, read: Callable[[], bytes | None] | None = None,
             path: str | None = None) -> bool:
    """Whether the text `blob` is the document of the entry of `row`, by its text or its title. The Ledger's head is asked
    first: its history is read for a text that the head's row does not tell."""
    if blob is None or blob == row.blob:
        return blob is not None
    title = recorded.title(blob, read, path)
    return bool(title) and title == recorded.title(row.blob) or recorded.holds(row.number, blob) \
        or recorded.has_title(row.number, title)


def _earlier_files(registry: Registry, judgement: Judgement) -> None:
    """Name each unregistered candidate the ledger once recorded, at another locator, for an entry pending in the
    judged tree (`Judgement.earlier_files`): read from the ledger's history only when the tree holds both. A projected
    head is a ledger's creation, written nowhere: it has no history, and records each entry at the one
    locator its row holds, so it names no earlier file."""
    pending = {number: entry for number, entry in judgement.entries.items() if entry.state == PENDING}
    if not pending or not judgement.unregistered or judgement.recorded is None:
        return
    unregistered = set(judgement.unregistered)
    for number in sorted(pending):
        for locator in sorted(judgement.recorded.places(number) - {pending[number].row.locator}):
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
        if member in judgement.seconds:
            continue
        outcome = registry.read(registry.locator(member))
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


@dataclass(frozen=True)
class RelinkLines:
    """The `relink` lines of one tree's moves file that name an entry of one registry (ADR-5.2): `paths`, the path
    (`<file>#<key>` for a row) of each entry that a line may bind, by its number; `old`, each old line's entry and path,
    by the line's number."""

    paths: dict[int, str]
    old: dict[int, tuple[int, str]]


def relinks(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead | None, tree: Tree,
            documents: RecordedDocuments | None = None) -> RelinkLines:
    """The `relink` lines of `tree` for `registry`, each id read with a former prefix of the registry as its declared one.
    An id two lines relink to different paths binds by neither, nor does a line naming the entry's recorded locator in
    `head`, which `sync` has recorded and which is inert (`moves.Moves.relinks`), nor an old line. Which of them bind their
    entry, the lines read together say (`holding`), before the moves git proves. `documents`: the registry's record at
    `head`, where the caller holds it."""
    moves = moving.read(tree, registry.declared_form)
    if not moves.relink_lines:
        return RelinkLines({}, {})
    recorded = recorded_at(registry, head)
    named = [(line.number, number, path) for line, entry_id, path in moves.relink_lines
             if (number := registry.id_number(entry_id) if entry_id.startswith(f"{registry.prefix}-") else None) is not None]
    away = [(line, number, path) for line, number, path in named if recorded(registry.entry_id(number)) not in (None, path)
            and head.row(number).state not in VACATED]
    old = _old_lines(index, registry, head, tree, away, documents or recorded_documents(git, index, registry, head)) \
        if away and head.commit and not head.projected else {}
    kept = moves.relinks(recorded, old.keys())
    return RelinkLines({number: kept[entry_id] for _, number, _ in named
                        if (entry_id := registry.entry_id(number)) in kept}, old)


def old_lines(git: Git, index: DerivedIndex, registries: Iterable[Registry], heads: dict[str, LedgerHead | None],
              tree: Tree) -> frozenset[int]:
    """The number of each old line of `tree`'s moves file, whatever the registry of its entry."""
    return frozenset(line for registry in registries
                     for line in relinks(git, index, registry, heads.get(registry.key), tree).old)


def _old_lines(index: DerivedIndex, registry: Registry, head: LedgerHead, tree: Tree, lines: list[tuple[int, int, str]],
               documents: RecordedDocuments) -> dict[int, tuple[int, str]]:
    """Those of `lines`, each a line's number, its entry and a path that is not the recorded one, that say a place the Ledger
    recorded for the entry before, where the files of `tree` do not bear them out (ADR-5.2, *A line met again*)."""
    before = {number: {declared_place(registry, relink_path(registry, place)) for place in documents.places(number)}
              for _, number, _ in lines}
    new = {number for _, number, path in lines if path not in before[number]}

    def counts(number: int, path: str) -> bool:
        row = head.row(number)
        if row.state != ACTIVE:
            return False
        if number in new and not registry.is_file:
            return _document_of(registry, tree, documents, path) == number
        return borne_out(index, registry, tree, documents, row, path)

    return {line: (number, path) for line, number, path in lines if path in before[number] and not counts(number, path)}


def _document_of(registry: Registry, tree: Tree, documents: RecordedDocuments, path: str) -> int | None:
    """The entry whose document the file at `path` is by the record; None where nothing says one, or no file stands."""
    if path not in tree.files(registry.path):
        return None
    with leftout.of(tree):
        return documents.owner(tree.blobs([path])[path], lambda: tree.read(path), path)


def borne_out(index: DerivedIndex, registry: Registry, tree: Tree, documents: RecordedDocuments, row: Row, path: str) -> bool:
    """Whether `tree` says that the active entry of `row` is at `path`, a place it had before: its document is there and not
    at the recorded place, or that place is empty and the file is no other entry's document; for a row, its key stands and
    the recorded one does not."""
    here = relink_path(registry, row.locator)
    if registry.is_file:
        table = index.rows(tree.read(registry.path), registry)
        return table.find(path.partition(LOCATOR_MARK)[2]) is not None \
            and table.find(here.partition(LOCATOR_MARK)[2]) is None
    files = tree.files(registry.path)
    if path not in files:
        return False
    if here in files:
        return _document_of(registry, tree, documents, path) == row.number \
            and _document_of(registry, tree, documents, here) != row.number
    with leftout.of(tree):
        return not documents.of_another(row.number, tree.blobs([path])[path], lambda: tree.read(path), path)


def answered_again(judgement: Judgement) -> dict[int, str]:
    """The entries of each exchange and turn that only lines met again answer (ADR-5.2, *Lines that answer again*), each with
    the path its line binds it to: one that the Ledger recorded for it before, and records now for another of them."""
    registry, head = judgement.registry, judgement.head
    if registry.is_file or judgement.recorded is None:
        return {}
    moved = {number: entry.path for number, entry in judgement.entries.items() if entry.state == RELINKED
             and entry.path in map(registry.repo_path, judgement.recorded.places(number))}
    onto: dict[str, list[int]] = defaultdict(list)
    for number, path in moved.items():
        onto[path].append(number)
    recorded = {registry.repo_path(head.row(number).locator) for number in moved}
    ahead = [number for number, path in moved.items() if path not in recorded]
    while ahead:
        number = ahead.pop()
        if moved.pop(number, None) is not None:
            ahead += onto[registry.repo_path(head.row(number).locator)]
    return moved


def holding(judgement: Judgement, lines: dict[int, str]) -> dict[int, str]:
    """The lines of `lines`, a `relink` path by entry number, that hold in the judged tree of a directory registry, read
    together (ADR-5.2): each names a candidate that the ledger records for no entry, or for one a line that holds takes
    elsewhere; and its own entry's recorded file is gone, or is given to another entry by a line that holds, or tells no
    more than the line's own file whose it is (`Judgement.untold`). Of two lines that name one file, the lower number's
    holds."""
    registry, head = judgement.registry, judgement.head
    files = judgement.tree.files(registry.path)
    recorded: dict[str, int] = {}
    for number, entry in judgement.entries.items():
        if entry.state in (OTHER_KIND, RETIRED) and entry.path is not None:
            recorded[entry.path] = number
    at: dict[int, str] = {}
    for row in head.rows if head is not None else ():
        if row.state == ACTIVE and not row.locator.startswith(LOCATOR_MARK) \
                and row.number not in head.shielded and row.number not in judgement.elsewhere:
            at[row.number] = registry.repo_path(row.locator)
            if at[row.number] in files:
                recorded[at[row.number]] = row.number

    def settled(held: dict[int, str]) -> dict[int, str]:
        """Those of `held` that hold together. A line is asked again only when one that it rests on is taken away."""
        given, onto, leaving = Counter(held.values()), defaultdict(list), defaultdict(list)
        for number, path in held.items():
            onto[recorded.get(path, number)].append(number)
            leaving[at[number]].append(number)
        ahead = list(held)
        while ahead:
            number = ahead.pop()
            path = held.get(number)
            if path is None or recorded.get(path, number) in held and (
                    at[number] not in files or given[at[number]] or judgement.untold(number, path)):
                continue
            del held[number]
            given[path] -= 1
            ahead += [*onto[number], *(leaving[path] if not given[path] else ())]
        return held

    candidates = set(judgement.candidates)
    held = settled({number: lines[number] for number in sorted(lines) if number in at and lines[number] in candidates})
    first: dict[str, int] = {}
    for number, path in held.items():
        first.setdefault(path, number)
    return settled({number: path for path, number in first.items()})


def recorded_at(registry: Registry, head: LedgerHead | None) -> Callable[[str], str | None]:
    """What a `relink` line names for an id of `registry` when it names the entry's recorded locator in `head`: its
    repository path, `<file>#<key>` for a row, an id under a former prefix read in the declared one, as the moves file
    is read (`declared_place`); None for an id of another registry or an entry `head` does not hold."""
    rows = head.by_number() if head is not None else {}  # Asked for each line of the Moves file.

    def recorded(entry_id: str) -> str | None:
        number = registry.id_number(entry_id) if entry_id.startswith(f"{registry.prefix}-") else None
        row = rows.get(number)
        return None if row is None else declared_place(registry, relink_path(registry, row.locator))
    return recorded


def declared_place(registry: Registry, member: str) -> str:
    """`member` as the moves file is read (`moves.row_declared`): of two spellings of one place, one."""
    return moving.row_declared(member, registry.declared_form)


def relink_path(registry: Registry, locator: str) -> str:
    """What a `relink` line names for a ledger locator of `registry`: its repository path, `<file>#<key>` for a row."""
    if locator.startswith(LOCATOR_MARK):
        return f"{registry.path}{locator}"
    return registry.repo_path(locator)


def stated_number(git: Git, index: DerivedIndex, registry: Registry, commit: str, oid: str, kind: str) -> int | None:
    """The greatest number the registry's storage object `oid` (of `kind`, as `object_ids` names it) of `commit` states
    (`stated_numbers`); None when it states none (UGD-18's W4)."""
    return max(stated_numbers(git, index, registry, commit, oid, kind), default=None)


def stated_numbers(git: Git, index: DerivedIndex, registry: Registry, commit: str, oid: str, kind: str) -> set[int]:
    """Every number the registry's storage object `oid` (of `kind`, as `object_ids` names it) of `commit` states
    (`stated_places`)."""
    return set(stated_places(git, index, registry, commit, oid, kind))


def stated_places(git: Git, index: DerivedIndex, registry: Registry, commit: str, oid: str, kind: str
                  ) -> dict[int, tuple[str, ...]]:
    """Every number the registry's storage object `oid` (of `kind`, as `object_ids` names it) of `commit` states, with the
    locators that state it, read from that object alone, no history: ids of numbered rows (file registry), file names the
    template numbers (directory registry); none when it is not the kind of object the registry stores in. One git process
    for a tree."""
    found: dict[int, list[str]] = {}
    if registry.is_file:
        if kind != "blob":
            return {}
        with leftout.older(commit):
            rows = index.rows(git.read_paths([oid])[oid], registry).rows
        for row in rows:
            if row.number is not None:
                found.setdefault(row.number, []).append(f"{LOCATOR_MARK}{row.key}")
        return {number: tuple(places) for number, places in found.items()}
    return borne(files_held(git, registry, oid, kind))


def files_held(git: Git, registry: Registry, oid: str, kind: str, inner: Collection[str] = ()) -> dict[str, Reading]:
    """What each file name of the directory registry's storage object `oid` (of `kind`) holds (`held_in`), by locator, none
    for a name that holds no number; one git process for a tree."""
    if kind != "tree":
        return {}
    out = git.check("ls-tree", "-r", "-z", "--name-only", oid).stdout
    locators = (name.decode("utf-8", "surrogateescape") for name in out.split(b"\0") if name)
    return {locator: held for locator in locators if (held := held_in(registry, locator, inner)) is not None}


def held_in(registry: Registry, locator: str, inner: Collection[str] = ()) -> Reading | None:
    """What the name of the file at `locator` holds in the storage of the directory registry `registry` (ADR-2.2): the number
    that the declaration reads, or one that it does not read, of a candidate or of another document that is no Entry's
    (`deciding`); None for none, for a file that is no document, and for one below `inner`, the storages of other
    registries inside this one."""
    path = registry.repo_path(locator)
    read = registry.read(locator)
    if registry.is_candidate(path):
        if read.kind == NUMBERED:
            return READ, read.number
        kind = HELD
    elif not registry.contains(path) or not locator.lower().endswith(DOCUMENT_ENDINGS):
        return None
    else:
        kind = OUT
    if any(path == other or path.startswith(f"{other}/") for other in inner):
        return None
    if read.kind == NUMBERED:
        return kind, read.number
    digits = number_in(registry.prefixes, locator)
    return None if digits is None else (kind, number_of(digits))


def worktree_names(worktree: Path, registry: Registry, inner: Collection[str] = ()) -> dict[str, Reading]:
    """What each file name of the directory registry's storage holds in the working tree (`held_in`), tracked or not, read from
    the disk with no git process; at the repository root, those of the root and of its folders alone."""
    root = worktree if registry.at_root else worktree / registry.path
    found: dict[str, Reading] = {}
    for below, folders, files in clonefiles.walk(root):
        at = PurePosixPath(below.relative_to(root).as_posix())
        folders[:] = [] if registry.at_root and at.parts else [name for name in folders if name not in RESERVED_FOLDERS]
        for name in files:
            locator = str(at / name)
            held = held_in(registry, locator, inner)
            if held is not None:
                found[locator] = held
    return found


def borne(files: Files) -> dict[int, tuple[str, ...]]:
    """The places of `files` that bear each number."""
    found: dict[int, list[str]] = {}
    for place, held in files.items():
        if held is not None and held[0] == READ:
            found.setdefault(held[1], []).append(place)
    return {number: tuple(places) for number, places in found.items()}


def _numbered_files(registry: Registry, candidates: list[str]) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for path in candidates:
        outcome = registry.read(registry.locator(path))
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


def former_directory(git: Git, registry: Registry, tree: Tree) -> Registry | None:
    """The last directory declaration of the registry on the first-parent history of the judged tree's commit: the one that
    read the numbers of the locators a file registry's ledger still records as files ("bound (other kind)")."""
    return next((former for former in former_declarations(git, registry, tree) if not former.is_file), None)


def _vacated(git: Git, registry: Registry, head: LedgerHead | None, judgement: Judgement,
             index: DerivedIndex) -> None:
    """A released row or a recorded removed row (ADR-5.2) resolves to nothing and holds no file: its
    former file or row is a candidate no row resolves to. A durable registry's removed row carries the commit that
    removed it, which its ledger records (`recorded_removals`), so no history is walked for it."""
    removals: dict[int, str] | None = None
    for row in head.rows if head is not None else ():
        if row.state not in VACATED:
            continue
        if row.state == REMOVED and not registry.is_temporary and row.removed_by is None and not head.projected:
            if removals is None:
                removals = recorded_removals(git, head.commit, index)
            row = replace(row, removed_by=removals.get(row.number))
        judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), row.state, None)


RECORDED_REMOVALS = "removals-recorded"
"""The derived index's record of the removing commits a ledger head's history records (`recorded_removals`),
keyed by the head: what a commit holds never changes."""


def recorded_removals(git: Git, head: str, index: DerivedIndex) -> dict[int, str]:
    """The removing commit of each number the ledger at `head` records removed (ADR-5.2,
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
            index: DerivedIndex, judgement: Judgement, default: str | None) -> None:
    """Each absent row followed by exact moves from its locator below the storage, or, across a relocation
    (UGD-7.1), from its locator below each former directory declaration, newest first: the first of those paths the
    judged tree's history holds decides the row, but where another document is written there since (`_written_since`)."""
    declarations, tracks = _tracks(git, registry, rows, absent, tree, index)
    shown = _drafted_files(git, registry, tree, judgement.head, absent, declarations, tracks)
    if any(own is not None for own in shown.values()):
        _, tracks = _tracks(git, registry, rows, absent, tree, index, shown=shown)
    for path, own in shown.items():
        if own is None:
            tracks[path] = history.Track()
    files = tree.files(registry.path)
    said = {entry.path for entry in judgement.entries.values() if entry.state == RELINKED}  # a line is read before a move
    for row in absent:
        entry_id = registry.entry_id(row.number)
        was = judgement.earlier.get(row.number)
        found = next(((declaration, tracks[declaration.repo_path(row.locator)]) for declaration in declarations
                      if tracks[declaration.repo_path(row.locator)].seen
                      and (was is None or declaration.repo_path(row.locator) == was.path)), None)
        origin = None
        if found is None:
            state, path = PENDING if was is None else UNBOUND, None
        elif found[1].current is not None and found[1].current in files and found[1].current not in said \
                and not (found[1].current == found[0].repo_path(row.locator)
                         and _written_since(git, judgement, row, found[1].current, default)):
            state, path, origin = FOLLOWED, found[1].current, found[0].repo_path(row.locator)
        else:
            left_behind = found[0] is not registry
            state, path = (REMOVED if registry.is_temporary and not left_behind else UNBOUND), None
        judgement.entries[row.number] = EntryState(row, entry_id, state, path, followed_from=origin)
    unbound = [row for row in absent if judgement.entries[row.number].state == UNBOUND]
    if unbound and isinstance(tree, WorktreeTree):
        judgement.staged_moves = _staged_moves(git, registry, rows, unbound, tree, index)


def _drafted_files(git: Git, registry: Registry, tree: Tree, head: LedgerHead, gone: list[Row],
                   declarations: list[Registry], tracks: dict[str, history.Track]) -> dict[str, str | None]:
    """The recorded paths of the rows `gone` that the judged tree's history shows as a draft's file, each with the first
    commit that shows the Entry's own there, None where none does (`shown.drafted_places`, ADR-34.2.9)."""
    owners = {(path, None): registry.entry_id(row.number) for row in gone for declaration in declarations
              if tracks[path := declaration.repo_path(row.locator)].seen}
    found = drafted_places(History.of(git, tree), owners,
                           head.drafts, registry.declared_form, lambda path, data: {})
    return {path: own for (path, _), own in found.items()}


def _retired_moves(git: Git, registry: Registry, rows: tuple[Row, ...], retired: list[Row], tree: Tree,
                   index: DerivedIndex, judgement: Judgement) -> None:
    """Each unregistered candidate git proves to be an exact move of a retired entry's file whose recorded
    path the judged tree lacks (ADR-5.2): a retired entry does not follow a move, so the candidate stays unregistered,
    named as that entry's file. In a shallow clone the moves cannot be proven: `unproven` is set instead."""
    reason = history_gap(git, tree.commit, registry.horizon)
    if reason is not None:
        judgement.unproven = reason
        return
    declarations, tracks = _tracks(git, registry, rows, retired, tree, index)
    drafted = _drafted_files(git, registry, tree, judgement.head, retired, declarations, tracks)
    unregistered = set(judgement.unregistered)
    for row in retired:
        if registry.repo_path(row.locator) in drafted:
            continue
        current = tracks[registry.repo_path(row.locator)].current
        if current is not None and current in unregistered and current not in judgement.moved_files:
            judgement.moved_files[current] = MovedFile(judgement.entries[row.number], registry.repo_path(row.locator),
                                                       registry.key)


def judge_all(git: Git, registries: dict[str, Registry], heads: dict[str, LedgerHead | None], tree: Tree,
              index: DerivedIndex, default: str | None = None) -> dict[str, Judgement]:
    """Every registry judged in `tree` (`judge`), against the `default` branch's commit, then each unregistered candidate of one named as the file of another's
    Entry where git proves the exact move (ADR-5.2). History is read for that only where one registry of documents holds
    an Entry whose file is gone and another holds a candidate."""
    judgements = {key: judge(git, registry, heads[key], tree, index, default) for key, registry in registries.items()}
    for key, registry in registries.items():
        judgement = judgements[key]
        others = {member: other for other in judgements.values()
                  if other.registry.key != key and not other.registry.is_file
                  for member in other.unregistered if member not in other.moved_files}
        lost = [entry.row for entry in judgement.entries.values() if entry.path is None and entry.row.locator
                and entry.state in (UNBOUND, RETIRED) and not entry.row.locator.startswith(LOCATOR_MARK)]
        if registry.is_file or not others or not lost or history_gap(git, tree.commit, registry.horizon) is not None:
            continue
        rows = tuple(row for row in judgement.head.rows if row.state not in VACATED)
        declarations, tracks = _tracks(git, registry, rows, lost, tree, index, tuple(sorted(
            {other.registry.path for other in others.values()})), frozenset(others))
        drafted = _drafted_files(git, registry, tree, judgement.head, lost, declarations, tracks)
        for row in lost:
            recorded = registry.repo_path(row.locator)
            if recorded in drafted:
                continue
            current = tracks[recorded].current
            if current in others:
                others[current].moved_files.setdefault(current, MovedFile(judgement.entries[row.number], recorded, key))
    return judgements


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


def proven_paths(git: Git, registry: Registry, rows: tuple[Row, ...], tree: Tree, index: DerivedIndex) -> dict[int, str]:
    """Where git proves the file of each of `rows`, one ledger's, to stand in `tree`, by number, one with none left out: at
    its recorded path, under the storage or, where that history holds none, under a former one, or at the end of its moves.
    One walk answers them all."""
    live = [row for row in rows if row.state not in VACATED and not row.locator.startswith(LOCATOR_MARK)]
    declarations, tracks = _tracks(git, registry, tuple(live), live, tree, index)
    seen = {row.number: next((track for declaration in declarations
                              if (track := tracks[declaration.repo_path(row.locator)]).seen), None) for row in live}
    return {number: track.current for number, track in seen.items() if track is not None and track.current is not None}


def _tracks(git: Git, registry: Registry, rows: tuple[Row, ...], wanted: list[Row], tree: Tree,
            index: DerivedIndex, beside: tuple[str, ...] = (), reached: frozenset[str] = frozenset(),
            shown: dict[str, str | None] | None = None) -> tuple[list[Registry], dict[str, history.Track]]:
    """The declarations whose storage the rows' locators are read below (the registry, then each former directory
    declaration, newest first) and every plain locator's track in the judged tree, by repository path; the untracked
    candidates of a working tree are hashed only when a track of `wanted` reaches the index. A track may also land on a
    path of `reached`, in the storages `beside`: other registries' candidates. `shown`: where a draft's file held a
    recorded path first, the commit that first shows the Entry's own there, from which its track is walked."""
    formers = [former for former in former_declarations(git, registry, tree) if not former.is_file]
    declarations = [registry, *formers]
    storage_paths = tuple(dict.fromkeys([*(declaration.path for declaration in declarations), *beside]))
    plain = [row for row in rows if not row.locator.startswith(LOCATOR_MARK)]
    locators = sorted({declaration.repo_path(row.locator) for declaration in declarations for row in plain})

    def is_candidate(path: str) -> bool:
        return path in reached or any(declaration.follows(path) for declaration in declarations)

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
        for path, own in (shown or {}).items():
            if own is not None:
                tracks[path] = history.walk(git, tree.commit, storage_paths, [path], is_candidate, forms,
                                            (own, {path: history.Track(True, path)}))[path]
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


def _rows_as_recorded(registry: Registry, head: LedgerHead | None) -> RowTable:
    """The rows the Ledger records in the file of `registry`: what stands for its rows where a reader failed on the file
    (ADR-40.2.5), so that no Citation of an Entry, and no Entry, is refused for want of reading it. Each
    is at the file's first line, untitled."""
    return RowTable(tuple(FileRow(key, registry.id_number(key), "", 1, 1, 0, 0, 1, 1, registry.rows.on)
                          for row in (head.rows if head is not None else ()) if row.state not in VACATED
                          if (key := row.locator.partition(LOCATOR_MARK)[2])), (), ())


def _judge_file(git: Git, registry: Registry, head: LedgerHead | None, tree: Tree, index: DerivedIndex,
                default: str | None) -> Judgement:
    """A file registry judged in `tree`. A locator of the other storage kind binds by the number the former directory
    declaration reads in it (`Registry.bears`) (bound, other kind); a clone whose history does not reach that
    declaration cannot read it, and the Entry is `shallow`, never unbound (ADR-8.2, AC-40)."""
    files = tree.files(registry.path)
    judgement = Judgement(registry, head, tree)
    judgement.data = tree.read(registry.path) if registry.path in files else None
    judgement.rows = index.rows(judgement.data, registry)
    if judgement.rows is UNREAD_ROWS:
        judgement.rows = _rows_as_recorded(registry, head)
    keys = _row_keys(registry, table_keys(judgement.rows))
    judgement.candidates = [registry.repo_path(row.locator) for row in judgement.rows.rows
                            if row_draft(registry, row) is None]
    rows = tuple(row for row in head.rows if row.state not in VACATED) if head is not None else ()
    _vacated(git, registry, head, judgement, index)
    places = _places(git, registry, judgement, index, {
        row.locator[len(LOCATOR_MARK):]: row for row in rows if row.locator.startswith(LOCATOR_MARK) and row.state != RETIRED})
    absent: list[tuple[Row, str]] = []
    directory: list[Registry | None] = []
    for row in rows:
        entry_id = registry.entry_id(row.number)
        if row.number in head.shielded:
            judgement.entries[row.number] = _shielded(row, entry_id)
            continue
        if not row.locator.startswith(LOCATOR_MARK):
            if not directory:
                directory.append(former_directory(git, registry, tree))
            if directory[0] is None and row.state != RETIRED:
                reason = history_gap(git, tree.commit, registry.horizon)
                if reason is not None:
                    judgement.shallow_reason = reason
                    judgement.entries[row.number] = EntryState(row, entry_id, SHALLOW, None)
                    continue
            stated = directory[0] is not None and directory[0].bears(row.locator) == row.number
            written = keys.get(entry_id) if stated else None
            bound = registry.path if written is not None else None
            state = RETIRED if row.state == RETIRED else (OTHER_KIND if bound is not None else UNBOUND)
            judgement.entries[row.number] = EntryState(row, entry_id, state, bound if state != UNBOUND else None,
                                                       written)
            continue
        key = row.locator[len(LOCATOR_MARK):]
        written, place = keys.get(key) if key not in places else None, places.get(key)
        if place is not None and place.number == row.number:
            judgement.entries[row.number] = EntryState(row, entry_id, OTHER_KIND, registry.path, place.key)
            continue
        present = registry.path if written is not None else None
        if row.state == RETIRED:
            judgement.entries[row.number] = EntryState(row, entry_id, RETIRED, present, written or key)
        elif present is not None:
            judgement.entries[row.number] = EntryState(row, entry_id, BOUND, present, written)
        else:
            absent.append((row, key))
    lines = relinks(git, index, registry, head, tree)
    relinked, judgement.old_lines = lines.paths, lines.old
    if relinked and absent:
        taken = {entry.member for entry in judgement.entries.values() if entry.member is not None}
        candidates, left = set(judgement.candidates), []
        for row, key in absent:
            path, _, named = relinked.get(row.number, "").partition(LOCATOR_MARK)
            written = keys.get(named) if path == registry.path else None
            member = None if written is None else registry.repo_path(LOCATOR_MARK + written)
            if member in candidates and member not in taken:
                judgement.entries[row.number] = EntryState(row, registry.entry_id(row.number), RELINKED,
                                                           registry.path, written)
                taken.add(member)
            else:
                left.append((row, key))
        absent = left
    if absent:
        reason = history_gap(git, tree.commit, registry.horizon)
        seen: set[str] = set()
        if reason is None:
            holders = [registry, *(former for former in former_declarations(git, registry, tree) if former.is_file)]
            held = {(holder.path, key): holder for holder in holders for key in _row_keys_seen(git, holder, tree, index)}
            shown = drafted_places(
                History.of(git, tree),
                {(holder.path, key): registry.entry_id(row.number) for holder in holders for row, key in absent
                 if (holder.path, key) in held}, head.drafts, registry.declared_form,
                lambda path, data: _version_rows(next(holder for holder in holders if holder.path == path), data))
            seen = {key for path, key in held if (path, key) not in shown or shown[path, key] is not None}
        gone = REMOVED if registry.is_temporary else UNBOUND
        for row, key in absent:
            entry_id = registry.entry_id(row.number)
            if reason is not None:
                judgement.shallow_reason = reason
                judgement.entries[row.number] = EntryState(row, entry_id, SHALLOW, None, key)
            else:
                was = key in seen or key in places or any(alias in seen for alias in _id_forms(registry, key))
                place = places.get(key)
                judgement.entries[row.number] = EntryState(row, entry_id, gone if was else PENDING, None, key, restated=(
                    place if place is not None and place.number is not None else None))
    keep(git, index, judgement, default, _keys_reader(git, index))
    told = {entry.member for entry in judgement.entries.values() if entry.member is not None}
    told |= {registry.repo_path(entry.restated.locator) for entry in judgement.entries.values() if entry.restated is not None}
    judgement.unregistered = [member for member in judgement.candidates if member not in told]
    return judgement


def _id_forms(registry: Registry, key: str) -> list[str]:
    """The ids that write the same number as the row key `key` when it is an id of the registry: one per prefix it
    may be written in, the declared one and each former one (ADR-1.2); none for a text key."""
    number = registry.id_number(key)
    return [] if number is None else [f"{prefix}-{number}" for prefix in registry.prefixes]


def _version_rows(registry: Registry, data: bytes) -> dict[str, str]:
    """Each key a version `data` of the registry's file holds, in each of its forms (`_row_keys`), with the row's own."""
    with leftout.reading(registry.path, data):
        return _row_keys(registry, row_keys(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs,
                                            registry.former))
    return {}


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


VersionKeys = Callable[[dict[str, str]], dict[str, tuple[tuple[str, int | None], ...]]]
"""What reads the keys of versions of a file registry's file, each blob with a commit that holds it: each blob's rows as
`row_keys` gives them, less those of a version left out because it could not be read, which shows nothing."""


def version_keys(git: Git, registry: Registry) -> VersionKeys:
    """The keys of each version, by blob, read on this thread: every blob in one batch, each version's keys by
    `row_keys`, the reading `read_rows` builds its rows from; no `rows` record is written for a version a walk reads."""
    def read(blobs: dict[str, str]) -> dict[str, tuple[tuple[str, int | None], ...]]:
        found = git.read_objects(list(blobs)) if blobs else {}
        out = {}
        for blob, commit in blobs.items():
            if found.get(blob):
                data = found[blob][1]
                with leftout.older(commit), leftout.reading(registry.path, data):
                    out[blob] = row_keys(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs,
                                         registry.former)
        return out
    return read


VERSIONS_READ = 16
"""How many commits are read at once, newest first, for the version whose text the Ledger recorded."""


def _places(git: Git, registry: Registry, judgement: Judgement, index: DerivedIndex, rows: dict[str, Row]
            ) -> dict[str, FileRow | None]:
    """The row that each recorded key of `rows` names under an earlier Row form of the registry, as the tree's own form reads
    it, None where that reads none there (ADR-8.2). Left out: a key that the tree's form gives to that row too, to one that states
    the number or has the recorded text, or under which it was recorded."""
    if judgement.data is None:
        return {}
    by_key = {row.key: row for row in judgement.rows.rows}
    by_start = {row.start: row for row in judgement.rows.rows}
    unsettled = {key: row for key, row in rows.items() if (held := by_key.get(key)) is None
                 or held.number != row.number and _blob(git, judgement.data, held) != row.blob
                 and not _recorded_as_declared(git, registry, judgement.tree, index, key, row)}
    places: dict[str, FileRow | None] = {}
    for former in reformed_declarations(git, registry, judgement.tree) if unsettled else ():
        for row in index.rows(judgement.data, former).rows:
            if row.key in unsettled:
                places.setdefault(row.key, by_start.get(row.start))
    return {key: place for key, place in places.items() if key not in by_key or by_key[key] is not place}


def _blob(git: Git, data: bytes, row: FileRow) -> str:
    return git.object_oid("blob", data[row.start:row.end])


def _recorded_as_declared(git: Git, registry: Registry, tree: Tree, index: DerivedIndex, key: str, row: Row) -> bool:
    """Whether the newest commit whose own Row form gives `key` to the text that the Ledger recorded declares the tree's."""
    commits = git.first_parent_changes(tree.commit, registry.path, REGISTRIES_FILE) if tree.commit is not None else []
    for start in range(0, len(commits), VERSIONS_READ):
        some = commits[start:start + VERSIONS_READ]
        held = git.read_paths([f"{commit}:{registry.path}" for commit in some])
        for commit, declared in registries_at_many(git, some).items():
            data, form = held[f"{commit}:{registry.path}"], (declared or {}).get(registry.key)
            if data is not None and form is not None and form.is_file and any(
                    found.key == key and _blob(git, data, found) == row.blob for found in index.rows(data, form).rows):
                return form.rows == registry.rows
    return False


def _row_keys_seen(git: Git, registry: Registry, tree: Tree, index: DerivedIndex) -> set[str]:
    """Every row key the registry's file held on the judged tree's first-parent history (`keys_seen`), plus the staged
    file beneath a working tree."""
    seen: set[str] = set(keys_seen(git, registry, tree.commit, index)) if tree.commit is not None else set()
    if isinstance(tree, WorktreeTree):
        staged = index_beneath(git, tree)
        if registry.path in staged.files(registry.path):
            with leftout.of(staged):
                seen.update(index.rows(staged.read(registry.path), registry).keys())
    return seen


def keys_seen(git: Git, registry: Registry, tip: str, index: DerivedIndex, read: VersionKeys | None = None
              ) -> list[str]:
    """Every row key the registry's file held on the first-parent history of `tip` (`--root`, so a user's
    `log.showRoot = false` hides nothing), sorted: a fold over the chain, `keys_seen(c) = keys(file at c) ∪
    keys_seen(first parent of c)`, so the record of the nearest commit of the chain that changed the file and has one
    (`DerivedIndex.row_history`) is that commit's whole answer, and only the versions after it are read; the record is
    then kept at the newest commit that changed the file, whose answer is `tip`'s, and at `tip`, whose record answers
    without the walk. A version's keys are those its row table would hold, read by `read` (`version_keys` when None),
    which builds no table (ADR-3.2). The records are keyed by the clone's object view too
    (`history_digest`), which cut the history the fold reads. A fold another caller is making of the same record is
    waited for, never made twice (`index.IN_FLIGHT`)."""
    cut = history_digest(git)
    key = index.row_history_key(tip, registry.path, registry, cut)
    while True:
        held = index.row_history(tip, registry.path, registry, cut)
        if held is not None:
            return list(held)
        own, others = IN_FLIGHT.claim("row-history", [key], lambda taken: index.get("row-history", taken) is not None)
        if own:
            break
        for running in others:
            running.wait()
    try:
        out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root",
                        "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", tip, "--",
                        registry.path).stdout
        whole = leftout.whole()
        found = keys_folded(git, registry, changes_by_commit(out, registry.path), cut, index, read)
        if whole():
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
    whole = leftout.whole()
    blobs = {blob: commit for commit, blob in newer if blob is not None}
    for keys in (read or version_keys(git, registry))(blobs).values():
        found.update(key for key, _ in keys)
    if newer and whole():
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
    """The digest of the object view, which holds what cuts the history a `git log` reads: the clone's `shallow` and
    `info/grafts`."""
    return git.view().digest


def _holding(rows: list[tuple[int, int, *tuple[Any, ...]]], line: int) -> tuple[Any, ...] | None:
    """The one of `rows`, each led by its first line and its last, in the order of the file, that holds `line`."""
    at = bisect_right(rows, line, key=lambda row: row[0]) - 1
    return rows[at] if at >= 0 and line <= rows[at][1] else None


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
        key, ranges = rows.get(path, (None, []))
        return key if _holding(ranges, line) is not None else None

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
            owners = {entry.member: entry for entry in reversed(judgement.entries.values())}
            for row in judgement.rows.rows if judgement.rows is not None else ():
                owner = owners.get(registry.repo_path(row.locator))
                drafted = row_draft(registry, row)
                name = (owner.entry_id if owner is not None else
                        registry.entry_id(row.number) if row.number is not None else
                        registry.declared_form(drafted[0]) if drafted is not None else None)
                held.append((row.line, row.last_line, name))
            rows[registry.path] = held
            continue
        for path in judgement.candidates:
            owner = judgement.owner_of(path)
            outcome = registry.read(registry.locator(path)) if owner is None else None
            files[path] = (owner.entry_id if owner is not None else
                           registry.entry_id(outcome.number) if outcome.kind == NUMBERED else path)
        files.update(judgement.drafts)

    def citer(path: str, line: int) -> str:
        if path in files:
            return files[path]
        if path not in rows:
            return path
        held = _holding(rows[path], line)
        if held is None:
            return f"the preamble of {path}"
        return held[2] if held[2] is not None else path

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
                   index: DerivedIndex, granted: tuple[DraftPair, ...] = ()) -> dict[int, str]:
    """For each of a temporary registry's `rows` whose locator `tip`'s first-parent history held and then lost, the
    first commit after which it is absent (ADR-16.2): a removal is final once its commit is on the default
    branch, so a later commit that holds the row again does not undo it; a removal at or behind the Registry's horizon
    is known only from the Ledger, which the move of the horizon caught up (ADR-6.2). A file registry's row is held while the file
    holds its key, or its id in another prefix of the registry; a file follows exact moves. The walk is kept
    in the derived index with the tip it reached and resumed from there (`_absences`), so a default branch that moved
    by a commit costs the log of that commit. A commit that holds the locator as a draft's shows no Entry there
    (`shown.drafted_places`), `granted` the Ledger's `map`: the removal is then the first after the Entry's own."""
    plain = sorted((row for row in rows if row.locator.startswith(LOCATOR_MARK) == registry.is_file),
                   key=lambda row: row.number)
    if not plain:
        return {}
    locators = {(row.locator[len(LOCATOR_MARK):] if registry.is_file else registry.repo_path(row.locator)): row.number
                for row in plain}
    walked = _absences(git, registry, tip, index, None if registry.is_file else sorted(locators))
    walked = {locator: commit for locator, commit in walked.items() if locator in locators}
    drafted = drafted_places(History(git, (tip,)), {
        (registry.path, locator) if registry.is_file else (locator, None): registry.entry_id(locators[locator])
        for locator in walked}, granted, registry.declared_form, lambda path, data: _version_rows(registry, data))
    for (path, key), own in drafted.items():
        locator = path if key is None else key
        again = _removed_after(git, registry, own, tip, locator) if own is not None else None
        walked = {**walked, locator: again} if again is not None else \
            {held: commit for held, commit in walked.items() if held != locator}
    start = registry.horizon
    return {locators[locator]: commit for locator, commit in walked.items() if locator in locators
            and (start is None or commit != start and not git.is_ancestor(commit, start))}


def _removed_after(git: Git, registry: Registry, own: str, tip: str, locator: str) -> str | None:
    """The first commit of `own..tip` after which `locator`, held at `own`, is absent; None while it stands."""
    state: dict[str, Any] = {"present": [locator], "tracks": {locator: [True, locator]}, "removed": {}}
    if own != tip:
        (_fold_rows if registry.is_file else _fold_files)(git, registry, f"{own}..{tip}", state)
    return state["removed"].get(locator)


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
    since, whole = None, leftout.whole()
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
        if whole():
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
    out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root",
                    "--reverse", "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", revisions, "--",
                    registry.path).stdout
    versions = _file_versions(out, registry.path)
    keys = version_keys(git, registry)({blob: commit for commit, blob in versions if blob is not None})
    present = set(state["present"])
    removed = state["removed"]
    for commit, blob in versions:
        if blob is not None and blob not in keys:
            continue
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
    gone = final_removals(git, registry, active, default, index, head.drafts)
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
    out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root",
                    "--reverse", "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", tip, "--",
                    registry.path).stdout
    versions = _file_versions(out, registry.path)
    whole = leftout.whole()
    keys = version_keys(git, registry)({blob: commit for commit, blob in versions if blob is not None})
    walked: dict[str, list] = {}
    present: set[str] = set()
    for commit, blob in versions:
        if blob is not None and blob not in keys:
            continue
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
    if whole():
        index.put("row-removals", key, {"keys": walked})
    return walked


def _file_versions(out: bytes, path: str) -> list[tuple[str, str | None]]:
    """Each commit of a `log --raw -z --no-renames --no-abbrev --format=%x01%H` output on `path`, oldest first, with
    the blob of the regular file `path` holds after it: the record's new object, None once deleted, or once a link, a
    submodule or a folder stands there, which holds no row."""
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
                current = fields[3] if fields[4] != "D" and fields[1].startswith("100") else None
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
    if registry.is_file:
        def keys() -> dict[str, str]:
            return _row_keys(registry, table_keys(landed_rows(git, index, registry, coordinate)))
        return row.locator[len(LOCATOR_MARK):] in remembered(("landed-keys", git.reader_key, registry, coordinate), keys)
    return registry.repo_path(row.locator) in CommitTree(git, DEFAULT, coordinate).files(registry.path)


def restorable(git: Git, index: DerivedIndex, judgement: Judgement, entry: EntryState, coordinate: str | None) -> bool:
    """Whether the default branch's tree at `coordinate` gives the unbound `entry` its file back: it binds the entry
    (`landed_pending`), and what it holds there is no other entry's document by the record, as a rename over this entry's
    file that landed with no check leaves it (ADR-5.2)."""
    registry = judgement.registry
    if not landed_pending(git, index, registry, entry.row, coordinate):
        return False
    if registry.is_file:
        return True
    path = registry.repo_path(entry.row.locator)
    blob = CommitTree(git, DEFAULT, coordinate).files(registry.path)[path]
    if judgement.recorded is None:
        return True
    standing = judgement.recorded.standing(coordinate, {path: blob})
    return not standing or not all(judgement.recorded.of_another(entry.row.number, each) for each in standing[path])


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
    return (f"fetch {branch_in_next(default_ref)}, on which it may have landed since this clone last fetched it: "
            f"{wire.FETCH_NEXT}; if it has not landed there, merge the branch that holds its document; {relink}")


def landed_clause(default_ref: str) -> str:
    """What a pending entry's refusal says of the judged tree when the default branch binds the entry
    (`landed_pending`)."""
    return f"{default_ref} holds it, so this tree is behind the default branch"


def released_error(code: str, location: str, registry: Registry, entry: EntryState, epoch: int | None,
                   path: str | None = None) -> Diagnostic:
    """A citation (`E-CITE-RELEASED`) or a resolution (`E-RESOLVE-RELEASED`) of a released id: the
    reset's epoch and the released row's last locator, or, where no reset released it, that its number was taken already
    when an act gave it (ADR-2.2); `path`, the file `location` is in (`Diagnostic.path`)."""
    former = (f"its document was {registry.repo_path(entry.row.locator)}" if entry.row.locator
              else "no document was recorded for it")
    by = (f"released by reset {epoch} of registry {registry.key} ({former})" if epoch is not None else
          f"released: another document had this number before a purge or a clear of registry {registry.key}")
    return Diagnostic(code, location, f"{entry.entry_id} was {by}",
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
                          f"cite what {entry.entry_id} produced, remove the citation, or, if {file_in_next(path)} records "
                          "history, "
                          "list it in citations.history", path=path)
    if code == "E-CITE-REMOVED":
        return Diagnostic(code, location, what, "an id that resolves", found,
                          "remove the citation, or cite the durable record of what the entry produced", path=path)
    return Diagnostic(code, location, what, "an entry that resolves", found, f"read its last text: {show}",
                      path=path)


def sole_candidate(registry: Registry, judgement: Judgement, entry: EntryState,
                   offers: Callable[[int, str], bool] = lambda number, path: True,
                   titled: Callable[[int, str], bool] = lambda number, path: True) -> str | None:
    """The one unregistered candidate of the judged tree that could be the unbound `entry`, by the rule
    `E-ENTRY-UNREGISTERED`'s `next:` names an entry with (AC-30): its name or row states the entry's number, or states
    none while the entry is its registry's only unbound one; None when no candidate or several could be. A candidate
    the tree names as another entry's file (`moved_files`, a pending entry's earlier file) is none, and so is
    one `offers` refuses the entry (`changed_names.ChangedNames.offers`); a file it refuses the entry of this registry
    that `moved_files` names is not that entry's. Nor is a second document at a place (`Judgement.seconds`), nor one that
    `titled` says has not the entry's last title (`kept_places.LastTitles`)."""
    found = []
    for member in (*judgement.stating.get(entry.row.number, ()), *(judgement.stating.get(None, ()) if judgement.one_unbound else ())):
        moved = judgement.moved_files.get(member)
        if (moved is None or moved.registry == registry.key and not offers(moved.entry.row.number, member)) \
                and offers(entry.row.number, member):
            found.append(member)
    return found[0] if len(found) == 1 and titled(entry.row.number, found[0]) else None


def _ending(entry_id: str) -> str:
    """The retirement an unbound Entry's `next:` offers last (ADR-34.2.9): drafted, a line the branch carries for
    review; with `--by` or `--force`, which `E-RETIRE-BOUND` asks of an Entry the default branch binds (ADR-5.2)."""
    return (f"to end it, drafted, if it is superseded: tessr retire {entry_id} --by <its successor>; if it is withdrawn "
            f"for good: tessr retire {entry_id} --force")


def unbound_error(git: Git, registry: Registry, entry: EntryState, tree_label: str, candidate: str | None = None,
                  landed: str | None = None, staged: str | None = None):
    """`E-ENTRY-UNBOUND` for `entry`, its `next:` naming `candidate` when the judged tree holds exactly one file or row
    that could be it (`sole_candidate`), else a placeholder for it. `landed`: the default branch's ref when that branch,
    as last fetched, binds a directory registry's entry at its recorded file (`landed_pending`); its `next:` is then the
    file's restore from that ref, in words where work stands at its path (`free`), or its relink, or its retirement with `--by` or `--force`, which `E-RETIRE-BOUND`
    asks of an Entry the default branch binds (ADR-5.2), drafted: a line reviewed with the branch, deleted to undo it
    (ADR-34.2.9). `staged`: the path the index alone moves the working tree's unbound entry to, exactly; its
    `next:` is then the order that passes, that move committed alone, then the edit, or the relink (ADR-8.2), the commit
    in words where the index holds more than the move or a git operation is under way (ADR-26.2.24.2). A File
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
    if entry.restated is not None:
        row, stated = entry.restated, registry.entry_id(entry.restated.number)
        return fail("E-ENTRY-UNBOUND", f"{registry.path}:{row.key_line}:{row.key_column}",
                    f"this row is {entry.entry_id}, as its Ledger records it ({entry.row.locator}), and states {stated} under the "
                    "Row form this tree declares", entry.entry_id, stated, f"write {entry.entry_id} in this row", path=registry.path)
    if registry.is_file:
        return fail("E-ENTRY-UNBOUND", path,
                    f"{entry.entry_id} is unbound in the {tree_label} tree: its row key is gone from {registry.path} "
                    "(a renamed row heading or key cell, or a removed row)", f"a row keyed {entry.row.locator[1:]}",
                    "no such row", f"to restore it, put its row back in {file_in_next(registry.path)}; to bind it to its new key: "
                    f"{command('tessr relink', [entry.entry_id, candidate or Blank(operand(registry.path) + '#<its new key>')])}; "
                    f"{_ending(entry.entry_id)}",
                    path=registry.path)
    relink = command("tessr relink", [entry.entry_id, candidate if candidate and is_utf8(candidate) else Blank("<its file>")])
    if staged is not None and is_utf8(staged):
        index = changes(git)
        commit = f": {commit_staged(f'Move {entry.entry_id}')}" \
            if index.staged == {index.renamed.get(staged, path), staged} and not index.operation else ""
        remedy = (f"to keep the move git proves, commit it alone, then the edit{commit}; to bind it to the new path "
                  f"instead: {command('tessr relink', [entry.entry_id, staged])}")
        return fail("E-ENTRY-UNBOUND", path,
                    f"{entry.entry_id} is unbound in the {tree_label} tree: its file is gone, or was moved and edited "
                    "in one step", f"the file {path}, or an exact move of it", "no file git proves to be it", remedy,
                    path=path)
    if landed is not None:
        beyond = remembered(("beyond-head", git.reader_key, git.extra_env.get(INDEX_FILE_ENV)), lambda: beyond_head(git))
        back = f"git checkout {operand(landed)} -- {named_file(path)}" if free(git, path, beyond) else \
            "put its document there and stage it, keeping the work that stands there"
    remedy = (f"{branch_in_next(landed)} binds {entry.entry_id} at {file_in_next(path)}: {back}; to bind it to another file: {relink}; "
              f"{_ending(entry.entry_id)}" if landed is not None else f"to restore it: put {file_in_next(path)} back; to bind it to another file: {relink}; "
              f"{_ending(entry.entry_id)}")
    return fail("E-ENTRY-UNBOUND", path,
                f"{entry.entry_id} is unbound in the {tree_label} tree: its file is gone, or was moved and edited "
                "in one step", f"the file {path}, or an exact move of it", "no file git proves to be it", remedy,
                path=path)
