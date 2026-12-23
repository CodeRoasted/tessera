"""Numbers that come from elsewhere (`numbers_from`, ADR-draft-a47165-1): what landed on the Default branch and no Ledger
row grants yet, read from its history since the last recording, and what a judged tree makes of it.

The Ledger alone holds a number. A document of such a Registry states the number it was given; the number is *due* from
the commit that landed it to the recording that grants it (`tessr sync`), and this module is what says so. Three steps:

- `landings` walks the first-parent commits after R, the commit the last recording read (`LedgerHead.landed`), each under
  its own configuration, and follows every document that lands, moves, leaves or is hidden (`Document`). It reads no
  Ledger, so its record in the Derived index is a function of the two commits and the Registry's key.
- `Landings.against` sets those documents against a Ledger's rows: each number due, each contested, each recorded document
  moved, and the commit the next recording may name as its R.
- `read_tree` sets a judged tree beside both: the rows its projection adds, so that a document not recorded yet resolves,
  and the facts `check` gives its findings and notices from (`Reading`)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Iterable

from ..config.config import REGISTRIES_FILE, Registry, declared_registries, registries_at_many
from ..config.template import NUMBERED
from ..foundation.errors import TesseraError
from ..foundation.gitio import Git
from . import history
from .entries import RETIRED, judge, shallow_error
from .index import DerivedIndex
from .ledger import ACTIVE, LedgerHead, Row, ledger_ref, with_rows
from .trees import DEFAULT, CommitTree, Tree, history_cut

UNRECORDED = "unrecorded"
"""The state `brief` answers for a document that states a number no Ledger row grants yet, landed or not."""
LANDINGS = "given-landings"
"""The Derived index's record of a walk (`landings`), keyed by its two commits, the Registry's key and the horizon."""


def stated(registry: Registry | None, path: str) -> int | None:
    """The number the candidate at `path` states under `registry`; None for any other path, and for no registry."""
    if registry is None or registry.is_file or not registry.is_candidate(path):
        return None
    outcome = registry.template.parse(registry.locator(path))
    return outcome.number if outcome.kind == NUMBERED else None


@dataclass
class Document:
    """One document the walk follows. `trail`, each name it had since the walk's start, oldest first, as the number it
    states, its path and its locator below the storage of the time. `landed`, the commit that brought it, or that gave it
    its present number by an unchanged move; None for a document the walk's start already held, under the name it had
    there. `gone`, the commit that took it away, None while the tip holds it; `hidden`, whether that commit left its file
    and changed the configuration."""

    trail: list[tuple[int, str, str]]
    landed: str | None
    gone: str | None = None
    hidden: bool = False

    @property
    def number(self) -> int:
        return self.trail[-1][0]

    @property
    def path(self) -> str:
        return self.trail[-1][1]

    @property
    def locator(self) -> str:
        return self.trail[-1][2]

    def was(self, locator: str) -> bool:
        return any(at == locator for _, _, at in self.trail)

    def held_at(self, tip: str) -> str:
        """The object name of its bytes at the last commit that held it."""
        return f"{tip}:{self.path}" if self.gone is None else f"{self.gone}^1:{self.path}"

    def to_json(self) -> list[Any]:
        return [[list(name) for name in self.trail], self.landed, self.gone, self.hidden]


@dataclass(frozen=True)
class Against:
    """The walk's documents set against a Ledger's rows (`Landings.against`)."""

    due: dict[int, Document] = field(default_factory=dict)
    """Each number no row grants that one document landed with: the next recording grants it that number."""
    contested: dict[int, list[Document]] = field(default_factory=dict)
    """Each number no row grants that two documents landed with, whatever became of them: a person settles it."""
    moved: dict[int, Document] = field(default_factory=dict)
    """Each active row whose document the tip holds under another name than the row records, by exact moves."""
    read: str | None = None
    """The commit a recording of `due` names as its R: the tip, or the first parent of the first landing that stays
    unsettled; None where that one has no parent."""


@dataclass(frozen=True)
class Landings:
    """What landed in one Registry on the first-parent commits after `since` up to `tip`, in the order it landed."""

    tip: str
    documents: tuple[Document, ...] = ()

    def against(self, git: Git, head: LedgerHead, floor: int | None) -> Against:
        """`documents` against the rows of `head`. A number at or below the prefix's Reset `floor` is granted to none,
        and stays unsettled. A document that an exact move took from the name an active row records is that Entry's file
        still, whatever number it now states: `check` refuses its name (`E-ENTRY-NAME`), and no number is due for it."""
        rows = head.by_number()
        owned: dict[int, Document] = {}
        for number, row in rows.items():
            document = next((found for found in self.documents if found.was(row.locator)), None)
            if document is not None:
                owned[number] = document
        kept = {id(document) for number, document in owned.items()
                if rows[number].state == ACTIVE and document.number != number}
        unsettled = [document for document in self.documents if id(document) in kept]
        by_number: dict[int, list[Document]] = {}
        for document in self.documents:
            if document.landed is not None and document.number not in rows and id(document) not in kept:
                by_number.setdefault(document.number, []).append(document)
        due, contested = {}, {}
        for number, documents in sorted(by_number.items()):
            if floor is not None and number <= floor:
                unsettled += documents
            elif len(documents) == 1:
                due[number] = documents[0]
            else:
                contested[number] = documents
                unsettled += documents
        moved = {number: document for number, document in owned.items()
                 if rows[number].state == ACTIVE and document.gone is None and document.locator != rows[number].locator
                 and document.number == number}
        landed = {document.landed for document in unsettled if document.landed is not None}
        if not landed:
            return Against(due, contested, moved, self.tip)
        first = next(document.landed for document in self.documents if document.landed in landed)
        parent = git.object_ids([f"{first}^1"])[f"{first}^1"]
        return Against(due, contested, moved, parent[0] if parent is not None else None)


def _shape(registry: Registry | None) -> tuple[Any, ...] | None:
    """What of a declaration decides which files are its documents, and whether their numbers are given."""
    if registry is None or registry.is_file:
        return None
    return (registry.path, registry.template.source, registry.prefixes, registry.exclude, registry.include,
            registry.candidates, registry.numbers_from is not None)


def _given(registry: Registry | None) -> bool:
    return registry is not None and registry.numbers_from is not None


def _declared_since(git: Git, key: str, tip: str) -> tuple[bool, str | None]:
    """Where a walk with no R starts (ADR-draft-a47165-1.2.2): whether `tip`'s configuration has the numbers of `key`
    given, and the first parent of the commit that declared it, the oldest of the run of declarations that ends at
    `tip`; None for a root commit. A configuration this build cannot read stays in the run."""
    changes = git.first_parent_changes(tip, REGISTRIES_FILE)
    read = registries_at_many(git, changes)
    first = None
    for commit in changes:
        declared = read[commit]
        if declared is not None and not _given(declared.get(key)):
            break
        if declared is not None:
            first = commit
    if first is None:
        return False, None
    parent = git.object_ids([f"{first}^1"])[f"{first}^1"]
    return True, parent[0] if parent is not None else None


def landings(git: Git, index: DerivedIndex, key: str, since: str | None, tip: str, horizon: str | None) -> Landings:
    """The documents of the Registry `key` that landed on `tip`'s first-parent commits after `since`, the R its Ledger
    names. Where it names none, or one this clone does not hold, as after a forced push, from the commit that declared
    `numbers_from`: a longer read of the same answer, since a number a row grants is never due. Never behind the
    `horizon`. Two `git log` processes and one listing per change of the configuration; none where `since` is `tip`."""
    if since == tip:
        return Landings(tip)
    record = {"key": key, "since": since, "tip": tip, "horizon": horizon}
    stored = index.get(LANDINGS, record)
    if stored is not None:
        return Landings(tip, tuple(Document([tuple(name) for name in trail], landed, gone, hidden)
                                   for trail, landed, gone, hidden in stored["documents"]))
    git = git.history()
    cut = history_cut(git, tip, since)
    if cut is not None:
        raise TesseraError(shallow_error(ledger_ref(key), f"what landed in registry {key} since its last recording", cut))
    start = since
    if since is None or not git.has_commit(since):
        given, start = _declared_since(git, key, tip)
        if not given:
            return Landings(tip)
    if horizon is not None and git.has_commit(horizon) and (start is None or git.is_ancestor(start, horizon)):
        start = horizon
    found = tuple(_walk(git, key, start, tip))
    index.put(LANDINGS, record, {"documents": [document.to_json() for document in found]})
    return Landings(tip, found)


def _walk(git: Git, key: str, since: str | None, tip: str) -> list[Document]:
    span = tip if since is None else f"{since}..{tip}"
    changes = git.first_parent_changes(span, REGISTRIES_FILE)
    read = registries_at_many(git, [*changes, *([since] if since is not None else [])])
    now = (read[since] or {}).get(key) if since is not None else None
    readings = {commit: read[commit] for commit in changes}
    storages = {declared.path for registries in read.values() for declared in [(registries or {}).get(key)]
                if declared is not None and not declared.is_file}
    if not storages:
        return []
    documents: list[Document] = []
    forms = history.BlobForms(git)
    for commit, _, step in history.log_steps(git, span, (REGISTRIES_FILE, *sorted(storages))):
        before = now
        if commit in readings and readings[commit] is not None:
            now = readings[commit].get(key)
        _apply(documents, before, now, commit, step, forms)
        if _shape(now) != _shape(before):
            _redeclared(git, documents, now, commit)
    return documents


def _held(documents: Iterable[Document], path: str) -> Document | None:
    """The document the walk last saw at `path`, held there now."""
    return next((document for document in documents if document.gone is None and document.path == path), None)


def _returned(documents: list[Document], number: int, path: str) -> Document | None:
    """The document that left `path` with the number `number`: a file that comes back there is that document, as a
    document replaced in place is read as the same Entry (ADR-draft-a47165-1.4)."""
    return next((document for document in reversed(documents)
                 if document.gone is not None and document.path == path and document.number == number), None)


def _apply(documents: list[Document], before: Registry | None, now: Registry | None, commit: str, step: history.Step,
           forms: history.BlobForms) -> None:
    """One commit's additions and deletions: each document it deletes follows the one exact copy it adds under a name
    that states a number, else is gone; every other candidate it adds has landed."""
    leaving: dict[str, tuple[Document, str]] = {}
    for path, blob in step.deleted.items():
        if path in step.added:
            continue
        document = _held(documents, path)
        if document is None:
            number = stated(before, path)
            if number is None:
                continue
            document = Document([(number, path, before.locator(path))], None)
            documents.append(document)
        leaving[path] = document, blob
    added = {path: number for path in step.added if path not in step.deleted
             and (number := stated(now, path)) is not None}
    targets = history.follow_targets({path: (path, blob) for path, (_, blob) in leaving.items()},
                                     {path: step.added[path] for path in added}, forms)
    for path, (document, _) in leaving.items():
        target = targets[path]
        if target is None:
            document.gone, document.hidden = commit, False
            continue
        if added[target] != document.number:
            document.landed = commit
        document.trail.append((added[target], target, now.locator(target)))
    taken = {target for target in targets.values() if target is not None}
    for path in sorted(set(added) - taken):
        returned = _returned(documents, added[path], path)
        if returned is not None:
            returned.gone, returned.hidden = None, False
        elif _given(now):
            documents.append(Document([(added[path], path, now.locator(path))], commit))


def _redeclared(git: Git, documents: list[Document], now: Registry | None, commit: str) -> None:
    """A commit that changed what the Registry's documents are: each document its declaration no longer makes a
    candidate under a given number is gone, its file left; each candidate its tree holds that the walk does not follow
    has landed there, since the declaration brought it in."""
    for document in documents:
        if document.gone is None and not (_given(now) and stated(now, document.path) == document.number):
            document.gone, document.hidden = commit, True
    if not _given(now):
        return
    followed = {document.path for document in documents if document.gone is None}
    for path in sorted(CommitTree(git, DEFAULT, commit).files(now.path)):
        number = stated(now, path) if path not in followed else None
        if number is None:
            continue
        returned = _returned(documents, number, path)
        if returned is not None:
            returned.gone, returned.hidden = None, False
        else:
            documents.append(Document([(number, path, now.locator(path))], commit))


# -- a judged tree -------------------------------------------------------------------------------------------

@dataclass
class Reading:
    """One Registry whose numbers are given, or whose Ledger still names an R, in one judged tree."""

    key: str
    registry: Registry | None
    """The Registry the tree is judged by, else the Default branch's: None where neither declares it."""
    head: LedgerHead
    """The Ledger's head with a row for each number of the tree that is due or free (`LedgerHead.unrecorded`), and each
    recorded document at the path where the Default branch's tip holds it, where the tree holds it there too."""
    tip: str | None
    own: bool
    """Whether the judged tree is the Default branch's own commit."""
    given: bool
    """Whether the numbers are given still; False for a Registry that dropped the key, read until what is due has its
    row."""
    against: Against = field(default_factory=Against)
    stating: dict[str, int] = field(default_factory=dict)
    """Each file of the tree the reading rules on, with the number it states."""
    declared: dict[str, Registry] = field(default_factory=dict)
    """For each of those files, the declaration that makes it a candidate."""
    free: frozenset[int] = frozenset()
    left: list[int] = field(default_factory=list)
    """Each number due whose document this tree's history held and the tree holds no more."""
    returning: list[int] = field(default_factory=list)
    """Each retired number whose recorded path the tree holds and the Default branch's tip does not."""
    floor: int | None = None


def own_registries(git: Git, tree: Tree) -> dict[str, Registry]:
    """The registries the judged tree's own configuration declares, none where it holds none that validates."""
    if tree.kind == "commit":
        return registries_at_many(git, [tree.commit])[tree.commit] or {}
    return declared_registries(git, {REGISTRIES_FILE: tree.read(REGISTRIES_FILE)}) or {}


def read_tree(git: Git, index: DerivedIndex, registry: Registry | None, key: str, head: LedgerHead, tree: Tree,
              coordinate: str | None, floor: int | None) -> Reading | None:
    """What `tree` makes of the given numbers of the Registry `key`, judged as `registry` against `head`; None, nothing
    read, for a Registry that counts and whose Ledger names no R. `registry` is the declaration `check` judges by; the
    tree's own configuration and the Default branch's are read beside it for these rows alone: a file is judged when
    either makes it a candidate, and an unrecorded document is kept only while the tree's own does."""
    if not _given(registry) and head.landed is None or coordinate is None:
        return None
    theirs = (registries_at_many(git, [coordinate])[coordinate] or {}).get(key)
    judged = registry or theirs
    own = tree.kind == "commit" and tree.commit == coordinate
    mine = theirs if own else own_registries(git, tree).get(key)
    horizon = judged.horizon if judged is not None else None
    found = landings(git, index, key, head.landed, coordinate, horizon).against(git, head, floor)
    shapes: dict[Any, Registry] = {}
    for item in (registry, mine, theirs):
        if item is not None and not item.is_file:
            shapes.setdefault(_shape(item), item)  # one declaration read twice makes the same candidates
    declared = list(shapes.values())
    given = any(_given(item) for item in (registry, mine, theirs) if item is not None)
    reading = Reading(key, judged, head, coordinate, own, given, found, floor=floor)
    held = {path for item in declared for path in tree.files(item.path)}
    rows = head.by_number()
    for path in sorted(held, key=lambda path: path.encode("utf-8", "surrogateescape")):
        naming = [(item, number) for item in declared if (number := stated(item, path)) is not None]
        if naming and (any(_given(item) for item, _ in naming) or naming[0][1] in rows
                       or naming[0][1] in found.due or naming[0][1] in found.contested):
            reading.declared[path], reading.stating[path] = naming[0]
    descends: dict[str, bool] = {}

    def holds(commit: str) -> bool:
        """Whether the judged tree's history holds `commit`."""
        if commit not in descends:
            # The walk's commits are the tip's ancestors, and git is asked of any other tree.
            descends[commit] = tree.commit is not None and (tree.commit in (commit, coordinate)
                                                            or git.is_ancestor(commit, tree.commit))
        return descends[commit]

    changed: list[Row] = []
    for number, document in found.moved.items():
        # The place where the Default branch's tip holds a recorded document comes before the recorded path.
        if document.path in held or holds(coordinate):
            changed.append(replace(rows[number], locator=document.locator))
    due = list(found.due)
    here: set[int] = set(due) if own else set()
    blobs = git.object_ids([found.due[number].held_at(coordinate) for number in due]) if due else {}
    for number in due:
        document = found.due[number]
        changed.append(Row(number, ACTIVE, document.locator, blobs[document.held_at(coordinate)][0]))
        kept = _given(mine) and document.path in held and stated(mine, document.path) == number
        if not own and holds(document.landed):
            here.add(number)
        if not own and number in here and document.gone is None and not kept:
            reading.left.append(number)
    base = replace(head, rows=tuple(with_rows(head, changed)), unrecorded=frozenset(due),
                   landed_here=frozenset(here),
                   contested=frozenset(found.contested))
    if registry is not None and given:
        base = _with_free(git, index, registry, base, tree, reading, blobs)
    reading.head = base
    if not own and judged is not None:
        landed = CommitTree(git, DEFAULT, coordinate)
        reading.returning = [row.number for row in head.rows if row.state == RETIRED
                             and judged.repo_path(row.locator) in held
                             and judged.repo_path(row.locator) not in landed.files(judged.path)]
    return reading


def _with_free(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead, tree: Tree, reading: Reading,
               blobs: dict[str, Any]) -> LedgerHead:
    """`head` with a row for each number that one document of the tree states and nothing holds: that document resolves
    in this tree. A number two of its files state, with no row, is contested there. A file that is already an Entry's,
    moved from the place its row records, states nothing here: its name is that Entry's finding."""
    rows, contested = head.by_number(), set(head.contested)
    unheld: dict[int, list[str]] = {}
    for path, number in reading.stating.items():
        if number not in rows and (reading.floor is None or number > reading.floor):
            unheld.setdefault(number, []).append(path)
    if not unheld:
        return head
    judgement = judge(git, registry, head, tree, index)
    owned = {entry.path for entry in judgement.entries.values() if entry.path is not None}
    free = {}
    for number, paths in unheld.items():
        paths = [path for path in paths if path not in owned]
        if len(paths) > 1:
            contested.add(number)
        elif paths and number not in contested and registry.contains(paths[0]):
            free[number] = paths[0]
    named = tree.blobs(sorted(free.values())) if free else {}
    reading.free = frozenset(free)
    return replace(head, rows=tuple(with_rows(head, [Row(number, ACTIVE, registry.locator(path), named[path])
                                                     for number, path in free.items()])),
                   unrecorded=head.unrecorded | frozenset(free), contested=frozenset(contested))
