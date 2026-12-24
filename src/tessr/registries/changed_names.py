"""Names that change hands (ADR-5.2): two files of a directory registry shift their names when one takes the name the
other left, and exchange them when each takes the other's. The Ledger records a path, so each number would then name
another document. `changed_names` compares the judged tree with the default branch's commit, by the texts alone, and says
which entries stand elsewhere than at their own document and what brings each number back to it.

An entry's **home** is the path where the default branch's commit binds it, a retired one's its recorded path, and its
**document** the file that commit holds there. Names that changed hands are read in **turns**: the entries a chain or a
cycle of taken names links.

Two more files are none of a change of names and no new document either: a **text left beside its home**, an entry's own
document while that entry's file holds another text (`ChangedNames.beside`), and a file the branch did not create
(`ChangedNames.inherited`)."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from functools import cached_property
from typing import Collection, Iterable, Iterator

from ..config.config import ROOT
from ..config.template import NUMBERED, REFUSED
from ..documents.rows import LOCATOR_MARK
from ..foundation.errors import Diagnostic, operand
from ..foundation.gitio import Git, remembered
from . import history
from . import moves as moving
from .entries import BOUND, FOLLOWED, PENDING, RELINKED, UNBOUND, Judgement, holding, judge, relinks
from .index import DerivedIndex
from .ledger import ACTIVE, RETIRED, VACATED, recorded_texts
from .trees import DEFAULT, CommitTree, WorktreeTree, merge_heads

DELETIONS = "path-deletions"
"""The derived index's record of the commits before each deletion of a path on a first-parent history (`_deletions`)."""
PATH_TEXTS = "path-texts"
"""The derived index's record of the blobs a path has held on a first-parent history (`_texts_held`)."""
SCANNED = 256


@dataclass(frozen=True)
class Base:
    """A commit that says whose each document is: its candidate files, path to blob, the home of each entry it binds,
    by number, and the numbers the default branch holds."""

    commit: str
    files: dict[str, str]
    homes: dict[int, str]
    known: frozenset[int]


@dataclass(frozen=True)
class Turn:
    """The entries one chain or cycle of taken names links: the home of each that `commit` binds, those whose document
    no file holds any more, and where the document of each that moved stands now. `left`: the name each of those left,
    its home, or the path the tree binds it to where its home still holds its document. `filled`: the entry whose left
    name holds a text that is no moved document, None when every left name is free or taken."""

    commit: str
    members: frozenset[int]
    homes: dict[int, str]
    lost: frozenset[int]
    moved: dict[int, str]
    left: dict[int, str]
    filled: int | None


class Reading:
    """What the rule compares, each part read once: the candidates of the judged tree and of the default branch's
    commit, path to blob, the forms under which two texts are one entry, and that commit judged."""

    def __init__(self, git: Git, index: DerivedIndex, judgement: Judgement, coordinate: str):
        self.git, self.index, self.judgement, self.coordinate = git, index, judgement, coordinate
        self.default = CommitTree(git, DEFAULT, coordinate)

    @cached_property
    def files(self) -> dict[str, str]:
        return _candidates(self.judgement, self.default)

    @cached_property
    def blobs(self) -> dict[str, str]:
        return self.judgement.tree.blobs(self.judgement.candidates)

    @cached_property
    def forms(self) -> history.BlobForms:
        """A file git does not store yet is read from the judged tree."""
        def unstored(wanted: list[str]) -> dict[str, bytes]:
            paths = [path for path, blob in self.blobs.items() if blob in set(wanted)]
            return {self.blobs[path]: data for path, data in self.judgement.tree.read_many(paths).items()
                    if data is not None}
        return history.BlobForms(self.git, unstored=unstored)

    @cached_property
    def base(self) -> Base:
        return _judged_base(self.git, self.index, self.judgement, self.default, self.files)

    @cached_property
    def fork(self) -> str | None:
        """The commit the judged tree forked from the default branch at, None where it holds that branch's commit."""
        beneath = self.judgement.tree.commit
        if beneath in (None, self.coordinate) or self.coordinate in merge_heads(self.git):
            return None
        fork = remembered(("changed-names-fork", str(self.git.worktree), self.coordinate, beneath),
                          lambda: _fork(self.git, self.coordinate, beneath))
        return None if fork == self.coordinate else fork

    def forked(self, paths: Iterable[str]) -> dict[str, str]:
        """The blob the fork's commit holds at each of `paths`, one it holds no file at left out."""
        if self.fork is None:
            return {}
        held = self.git.object_ids([f"{self.fork}:{path}" for path in dict.fromkeys(paths)])
        return {question.split(":", 1)[1]: found[0] for question, found in held.items() if found is not None}


@dataclass
class ChangedNames:
    """The change of names of one registry in one judged tree; with no turn, it refuses no entry. `reading`: None where
    the rule does not speak, for a File registry and in a clone that cannot judge."""

    judgement: Judgement
    reading: Reading | None = None
    default_ref: str = ""
    turns: tuple[Turn, ...] = ()
    texts: dict[int, str] = field(default_factory=dict)
    """The blob of each entry's document, by number."""
    stands: dict[int, list[str]] = field(default_factory=dict)
    """The files that hold the document of an entry whose home no longer holds it, by number."""

    @cached_property
    def members(self) -> frozenset[int]:
        return frozenset(number for turn in self.turns for number in turn.members)

    @cached_property
    def documents(self) -> dict[str, int]:
        """The entry whose moved document each file is, by path."""
        return {path: number for turn in self.turns for number, path in turn.moved.items()}

    @cached_property
    def misplaced(self) -> dict[int, Turn]:
        """Each active entry that the tree binds elsewhere than at its document, or nowhere, in number order."""
        out = {}
        for turn in self.turns:
            for number, path in turn.moved.items():
                entry = self.judgement.entries[number]
                if entry.row.state == ACTIVE and not (entry.resolves and entry.path == path):
                    out[number] = turn
        return dict(sorted(out.items()))

    @cached_property
    def astray(self) -> frozenset[str]:
        """The files git follows a misplaced entry to: none is that entry's document, so each may be adopted."""
        entries = (self.judgement.entries[number] for number in self.misplaced)
        return frozenset(entry.path for entry in entries if entry.state == FOLLOWED)

    @cached_property
    def refused(self) -> list[int]:
        """The misplaced entries `check` refuses: all but those whose own line is written and waits for another's."""
        return [number for number in self.misplaced if not self._waits(number)]

    @property
    def next(self) -> str | None:
        """The `next:` of the first refused entry: every unregistered file that is no refused entry's document has it."""
        return self._next(self.refused[0]) if self.refused else None

    def left(self, number: int) -> str:
        """The name the moved document of entry `number` left, where its finding is."""
        return next(turn.left[number] for turn in self.turns if number in turn.left)

    def next_of(self, path: str) -> str | None:
        """The `next:` of the unregistered file at `path` while an entry is refused, None once none is."""
        owner = self.documents.get(path)
        return self._next(owner) if owner in self.refused else self.next

    def next_for(self, number: int) -> str | None:
        """The `next:` of the misplaced entry `number`, None for any other."""
        return self._next(number) if number in self.misplaced else None

    def asks(self, number: int, path: str) -> bool:
        """Whether the change of names needs the `relink` line of entry `number` to `path`, now or once the name it
        waits for is free."""
        return any(turn.moved.get(number) == path and (turn.filled is not None or self._obstacle(turn) is None)
                   for turn in self.turns)

    def accepts(self, number: int, path: str) -> bool:
        """Whether `tessr relink` writes the line of entry `number` to `path` though the tree binds that entry: a line
        the change of names needs, or, of an entry git follows, one to the file git follows it to or to the one that
        holds its text (`beside`)."""
        if number in self.misplaced:
            turn = self.misplaced[number]
            return turn.moved[number] == path and self._obstacle(turn) is None and not self._behind(turn)
        entry = self.judgement.entries.get(number)
        return entry is not None and entry.state == FOLLOWED and (entry.path == path or self.beside.get(path) == number)

    def offers(self, number: int, path: str) -> bool:
        """Whether a `next:` may offer entry `number` the file at `path`: no file that holds another entry's document
        and not its own, and none but a file that holds its own where one does."""
        owners = {other for other, paths in self.stands.items() if path in paths}
        owners |= {other for other, blob in self.texts.items() if blob == self.reading.blobs.get(path)}
        own = self.stands.get(number, [])
        return (not owners or number in owners) and (not own or path in own)

    @cached_property
    def inherited(self) -> frozenset[str]:
        """The unregistered files this branch did not create (ADR-5.2): the commit it forked from holds a file there,
        which the default branch changed, moved or deleted since. A pending entry's earlier file is none."""
        if self.reading is None or not self.judgement.unregistered:
            return frozenset()
        held = self.reading.forked(path for path in self.judgement.unregistered
                                   if path not in self.judgement.earlier_files)
        return frozenset(path for path, blob in held.items() if blob != self.reading.files.get(path))

    @property
    def merge_next(self) -> str:
        """The `next:` of what the default branch changed and this branch lacks."""
        return f"git merge {operand(self.default_ref)}"

    @cached_property
    def beside(self) -> dict[str, int]:
        """The entry whose text each unregistered file holds, by path (ADR-5.2): the text the default branch holds at
        the home of that one active entry, while the file the judged tree binds it to holds another. A blank says
        nothing of whose it is: an empty file, or a text that branch holds at two paths."""
        judgement, reading = self.judgement, self.reading
        asked = [path for path in judgement.unregistered if path not in self.documents
                 and path not in judgement.stated_pending and path not in judgement.earlier_files]
        if reading is None or not asked:
            return {}
        bound = {entry.path for entry in judgement.entries.values()}
        left = {path: blob for path, blob in reading.files.items() if reading.blobs.get(path) != blob or path not in bound}
        here = {path: reading.blobs[path] for path in asked if path not in self.inherited}
        found = history.same_entries({path: (path, blob) for path, blob in here.items()}, left, reading.forms)
        if not any(found.values()):
            return {}
        homes = {number: (home, reading.files[home]) for number, home in reading.base.homes.items()
                 if home in left and judgement.entries[number].row.state == ACTIVE
                 and judgement.entries[number].path is not None}
        own = {judgement.entries[number].path: reading.blobs.get(judgement.entries[number].path) for number in homes}
        holders = history.same_entries(homes, {**{path: blob for path, blob in own.items() if blob is not None}, **here},
                                       reading.forms)
        of: dict[str, list[int]] = {}
        for number, paths in holders.items():
            for path in paths if judgement.entries[number].path not in paths else ():
                of.setdefault(path, []).append(number)
        if not of:
            return {}
        everywhere = list(reading.default.listed(ROOT).values())
        empty = reading.git.object_oid("blob", b"")
        return {path: numbers[0] for path, numbers in of.items() if len(numbers) == 1
                and homes[numbers[0]][1] != empty and everywhere.count(homes[numbers[0]][1]) == 1}

    def beside_next(self, path: str) -> str | None:
        """The choice of the unregistered file at `path` that holds an entry's text (`beside`), None for any other."""
        if path not in self.beside:
            return None
        entry = self.judgement.entries[self.beside[path]]
        if entry.state == FOLLOWED:
            return (f"if it is {entry.entry_id}, moved: tessr relink {entry.entry_id} {operand(path)}; if it is a new "
                    f"document: tessr adopt {operand(path)} --plan")
        return (f"if it is {entry.entry_id}, moved: give {operand(entry.path)} another name, or delete it, then: tessr "
                f"relink {entry.entry_id} {operand(path)}; if it is a new document: tessr adopt {operand(path)} --plan")

    def error(self, number: int) -> Diagnostic:
        """`E-ENTRY-UNBOUND` of the misplaced entry `number`, at the name its document left."""
        turn, left = self.misplaced[number], self.left(number)
        entry_id = self._id(number)
        over = self._put_over(turn)
        if self._behind(turn):
            why = f", which {self.default_ref} changed since this branch forked,"
        else:
            obstacle = self._obstacle(turn)
            why = "" if obstacle is None or over is not None else f", no relink can say it ({obstacle}),"
        held = left in self.judgement.tree.files(self.judgement.registry.path)
        stands = f"its document stands at {turn.moved[number]}"
        if over is not None:
            stands += f", over {self._id(over)}'s, which no file here holds"
        return Diagnostic(
            "E-ENTRY-UNBOUND", left,
            f"{entry_id} is unbound in the {self.judgement.tree.label} tree: names changed hands{why} and {stands}",
            f"{entry_id}'s document at {left}, or a relink line that says where it is",
            f"another document at {left}" if held else f"no file at {left}", self._next(number), path=left)

    def _id(self, number: int) -> str:
        return self.judgement.registry.entry_id(number)

    def _written(self, number: int) -> bool:
        return self.judgement.lines.get(number) == self.misplaced[number].moved[number]

    def _waits(self, number: int) -> bool:
        turn = self.misplaced[number]
        return self._written(number) and self._obstacle(turn) is None and not self._behind(turn)

    def _next(self, number: int) -> str:
        turn = self.misplaced[number]
        if self._behind(turn):
            return self.merge_next
        if turn.filled is not None:
            return self._emptied(turn, turn.filled)
        if self._obstacle(turn) is None:
            if self._written(number):
                number = next(other for other, its in self.misplaced.items() if its is turn and not self._written(other))
            if number in self.judgement.lines:
                return moving.relink_conflict_next(self._id(number))
            return f"tessr relink {self._id(number)} {operand(turn.moved[number])}"
        over = self._put_over(turn)
        if over is not None:
            return (f"to put the name back: {self._put_back(turn)}; if the text is {self._id(over)}'s new version: "
                    f"tessr retire {self._id(number)} --by {self._id(over)}")
        return self._put_back(turn)

    def _emptied(self, turn: Turn, first: int) -> str:
        """The `next:` of a turn whose entry `first` left a name that holds another text (ADR-5.2): a choice, the name
        freed of a new document, or, where that name is the entry's home, the entry rewritten there and its old text
        taken off the name of another."""
        name = turn.left[first]
        new = f"{self._renames(name)} <a new name>"
        if name != turn.homes[first]:
            return new
        return (f"if {name} is a new document: {new}; if it is {self._id(first)} rewritten: "
                f"{self._renames(turn.moved[first])} <a new name>")

    def _renames(self, path: str) -> str:
        """The command that renames the file at `path`, up to its new name."""
        tree = self.judgement.tree
        verb = "mv" if isinstance(tree, WorktreeTree) and not tree.tracked(path) else "git mv"
        return f"{verb} {operand(path)}"

    def _put_over(self, turn: Turn) -> int | None:
        """The active entry whose file the one moved document of `turn` replaced, a new version or a mistake that only
        its author can tell; None where names changed hands otherwise, in a temporary registry, and beside an
        unregistered file, which may be the document that entry lost."""
        if len(turn.moved) != 1 or len(turn.members) != 2 or self.judgement.registry.is_temporary \
                or self.judgement.unregistered or self._behind(turn):
            return None
        other = next(iter(turn.members - turn.moved.keys()))
        active = self.judgement.entries[other].row.state == ACTIVE
        return other if active and other in turn.lost and turn.homes[other] in turn.moved.values() else None

    def _put_back(self, turn: Turn) -> str:
        """The command that puts the names of `turn` back: the document of an absent home first, else every home."""
        files = self.judgement.tree.files(self.judgement.registry.path)
        for other, path in sorted(turn.moved.items()):
            if turn.homes[other] not in files:
                return f"{self._renames(path)} {operand(turn.homes[other])}"
        # A cycle of names leaves no home absent, so `turn.commit` holds a file at each.
        source = self.default_ref if turn.commit == self.reading.coordinate else turn.commit
        return f"git checkout {operand(source)} -- {' '.join(map(operand, _ordered(turn.homes.values())))}"

    def _obstacle(self, turn: Turn) -> str | None:
        """Why no `relink` lines can bind every entry of `turn` to its document, None when they can."""
        registry, entries = self.judgement.registry, self.judgement.entries
        if turn.filled is not None:
            return f"{turn.left[turn.filled]} holds another text"
        if registry.is_temporary:
            return f"registry {registry.key} is temporary"
        for number in sorted(turn.members):
            if entries[number].row.state == RETIRED:
                return f"{self._id(number)} is retired"
        for number in sorted(turn.members):
            path = turn.moved.get(number)
            if path is None:
                return f"the document of {self._id(number)} is not found"
            stated = registry.template.parse(registry.locator(path))
            if stated.kind == REFUSED or stated.kind == NUMBERED and stated.number != number:
                return f"the name {path} states another number"
        held = holding(self.judgement, {**self.judgement.lines, **turn.moved})
        for number, path in sorted(turn.moved.items()):
            if path in self._drafted or held.get(number) != path:
                return f"{path} is taken under another number"
        return None

    @cached_property
    def _drafted(self) -> frozenset[str]:
        """The files the tree's moves file drafts an adoption of."""
        moves = moving.read(self.judgement.tree, self.judgement.registry.declared_form)
        return frozenset([*(path for _, path in moves.adopts), *(path for _, _, path in moves.named_drafts)])

    def _behind(self, turn: Turn) -> bool:
        """Whether the default branch moved a document of `turn` that the judged tree holds where their fork held it."""
        blobs, files = self.reading.blobs, self.reading.files
        return any(blob == blobs.get(path) != files.get(path)
                   for path, blob in self.reading.forked(_ordered(turn.moved.values())).items())


def changed_names(git: Git, index: DerivedIndex, judgement: Judgement, coordinate: str | None,
                  default_ref: str) -> ChangedNames:
    """The change of names of `judgement`'s registry against the default branch's commit `coordinate`, named
    `default_ref` in what a user runs. Where no name changed hands it starts no git process."""
    registry, head, tree = judgement.registry, judgement.head, judgement.tree
    if registry.is_file or head is None or head.projected or judgement.shallow_reason is not None or coordinate is None:
        return ChangedNames(judgement)
    reading = Reading(git, index, judgement, coordinate)
    nothing = ChangedNames(judgement, reading, default_ref)
    unbound = [number for number, entry in judgement.entries.items() if entry.state == UNBOUND]
    named = judgement.stated_pending or judgement.earlier_files
    if tree.kind == "commit" and tree.commit == coordinate and not unbound and not named:
        return nothing
    taken = _name_taken(reading)
    if not taken and not unbound and not named:
        return nothing
    base = reading.base if taken else _recorded_base(reading)
    earlier = _before_landing(reading, base)
    turns, stands = _turns(reading, base, earlier.back)
    texts = {number: reading.files[path] for number, path in base.homes.items()
             if path in reading.files and (number in stands or reading.blobs.get(path) == reading.files[path])}
    return ChangedNames(judgement, reading, default_ref, _with(earlier.turns, turns), {**texts, **earlier.texts},
                        {**stands, **earlier.stands})


@dataclass
class Earlier:
    """What the commits before a change of names that landed with no check say: its turns, the text of each entry they
    bind and the files that hold it, by number, and the files `back`, each again, at its recorded path, the document of
    an entry that the default branch binds nowhere."""

    turns: list[Turn] = field(default_factory=list)
    texts: dict[int, str] = field(default_factory=dict)
    stands: dict[int, list[str]] = field(default_factory=dict)
    back: set[str] = field(default_factory=set)


def _before_landing(reading: Reading, base: Base) -> Earlier:
    """An entry that the default branch, `base`, binds nowhere, read from the commit before each deletion of its
    recorded file (ADR-5.2), the newest first, judged as any commit is: a turn counts where it holds such an entry."""
    git, index, judgement = reading.git, reading.index, reading.judgement
    recorded = _recorded(judgement)
    lost = [number for number, path in recorded.items() if path not in base.files and number not in base.homes
            and judgement.entries[number].state in (UNBOUND, BOUND)]
    out = Earlier()
    before = dict.fromkeys(commit for number in lost for commit in _deletions(git, index, base.commit, recorded[number]))
    given = _given_twice(judgement, git) if before else {}
    for commit in before:
        tree = CommitTree(git, commit, commit)
        found = _judged_base(git, index, judgement, tree, _candidates(judgement, tree))
        homes = {number: path for number, path in found.homes.items()
                 if path not in given or given[path].get(number, frozenset()) & _texts_held(git, index, commit, path)}
        turns, stands = _turns(reading, Base(commit, found.files, homes, base.known | frozenset(homes)))
        fresh = _with(out.turns, [turn for turn in turns if not turn.members.isdisjoint(lost)])[len(out.turns):]
        out.turns += fresh
        out.back |= {homes[number] for number in lost if homes.get(number) in found.files
                     and reading.blobs.get(homes[number]) == found.files[homes[number]]}
        homeless = any(number in found.homes and number not in homes for number in lost)
        said = homes.keys() if homeless else {*lost, *(member for turn in fresh for member in turn.members)}
        for number in said & stands.keys():
            out.texts.setdefault(number, found.files[homes[number]])
            out.stands.setdefault(number, stands[number])
    return out


def _given_twice(judgement: Judgement, git: Git) -> dict[str, dict[int, frozenset[str]]]:
    """Each path the Ledger has recorded for two entries, a name one document left and another took, with the texts it
    recorded there for each."""
    found: dict[str, dict[int, frozenset[str]]] = {}
    for (number, locator), blobs in recorded_texts(git, judgement.head.commit).items():
        if not locator.startswith(LOCATOR_MARK):
            found.setdefault(judgement.registry.repo_path(locator), {})[number] = blobs
    return {path: texts for path, texts in found.items() if len(texts) > 1}


def _with(turns: Iterable[Turn], more: Iterable[Turn]) -> tuple[Turn, ...]:
    """`turns`, then each of `more` that holds no entry of one already there."""
    out: list[Turn] = []
    for turn in (*turns, *more):
        if all(turn.members.isdisjoint(other.members) for other in out):
            out.append(turn)
    return tuple(out)


def _ordered(paths: Iterable[str]) -> list[str]:
    return sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape"))


def _candidates(judgement: Judgement, tree: CommitTree) -> dict[str, str]:
    registry = judgement.registry
    return {path: blob for path, blob in tree.listed(registry.path).items() if registry.is_candidate(path)}


def _recorded(judgement: Judgement) -> dict[int, str]:
    """The path the ledger records for each entry of the registry, by number."""
    return {row.number: judgement.registry.repo_path(row.locator) for row in judgement.head.rows
            if row.state not in VACATED and not row.locator.startswith(LOCATOR_MARK)
            and row.number not in judgement.head.shielded}


def _name_taken(reading: Reading) -> bool:
    """Whether a document of the default branch may stand at a name that is not free, or an entry elsewhere than that
    branch binds it: the one sign that names may have changed hands, read with no judgement of that branch."""
    judgement, files, blobs = reading.judgement, reading.files, reading.blobs
    changed = {path: blob for path, blob in blobs.items() if files.get(path) != blob}
    left = {path: (path, blob) for path, blob in files.items() if blobs.get(path) != blob}
    if len(changed) == 1 and left.keys() == changed.keys():
        left = {}
    recorded = _recorded(judgement)
    lines = relinks(judgement.registry, reading.default, judgement.head)
    if any(judgement.entries[number].path != path for number, path in lines.items() if number in judgement.entries):
        return True
    if not files.keys() <= set(recorded.values()) and any(
            entry.state == BOUND and entry.path not in files
            and _deletions(reading.git, reading.index, reading.coordinate, entry.path)
            for entry in judgement.entries.values()):
        return True
    for path, targets in history.same_entries(left, changed, reading.forms).items():
        if len(targets) > 1 and any(target in files for target in targets):
            return True
        if len(targets) != 1 or targets[0] == path:
            continue
        others = [entry for number, entry in judgement.entries.items()
                  if entry.path == targets[0] and recorded.get(number) != path]
        if targets[0] in files or any(entry.state != BOUND for entry in others) or (
                others and _deletions(reading.git, reading.index, reading.coordinate, targets[0])):
            return True
    return False


def _recorded_base(reading: Reading) -> Base:
    """The default branch's commit as a `Base` while no name is taken: by the ledger alone where judging that commit
    would walk its history for an entry whose recorded file it lacks, which then has no home."""
    judgement, files = reading.judgement, reading.files
    recorded = _recorded(judgement)
    absent = {number for number, path in recorded.items()
              if path not in files and judgement.head.row(number).state == ACTIVE}
    if absent <= relinks(judgement.registry, reading.default, judgement.head).keys():
        return reading.base
    homes = {number: path for number, path in recorded.items()
             if path in files or judgement.entries[number].state == RETIRED}
    return Base(reading.coordinate, files, homes, frozenset(homes))


def _judged_base(git: Git, index: DerivedIndex, judgement: Judgement, tree: CommitTree, files: dict[str, str]) -> Base:
    """The commit of `tree`, whose candidates are `files`, as a `Base`: judged as every tree is."""
    entries = judge(git, judgement.registry, judgement.head, tree, index).entries
    homes = {number: path for number, path in _recorded(judgement).items() if entries[number].state == RETIRED}
    homes.update((number, entry.path) for number, entry in entries.items() if entry.path in files)
    return Base(tree.commit, files, homes, frozenset(number for number, entry in entries.items()
                                                     if entry.state != PENDING))


def _turns(reading: Reading, base: Base, back: Collection[str] = ()) -> tuple[list[Turn], dict[int, list[str]]]:
    """The turns of names between `base` and the judged tree, and the files that hold the document of each entry whose
    home no longer does. `back`: the files that are again, at its recorded path, the document of an entry `base` binds
    nowhere, so that what `base` holds of it at another home is no document of that home's entry."""
    judgement, blobs = reading.judgement, reading.blobs
    changed = {path: blob for path, blob in blobs.items() if base.files.get(path) != blob}
    left = {home: (home, base.files[home]) for home in base.homes.values()
            if home in base.files and blobs.get(home) != base.files[home]}
    holders = history.same_entries(left, changed, reading.forms)
    stands = {number: holders[home] for number, home in base.homes.items()
              if home in holders and not set(holders[home]) & set(back)}
    moved = {number: paths[0] for number, paths in stands.items()
             if len(paths) == 1 and paths[0] != base.homes[number]}
    names = {number: base.homes[number] for number in moved}
    for number, home in _bound_elsewhere(judgement, base, blobs).items():
        moved[number], names[number] = home, judgement.entries[number].path or _recorded(judgement)[number]
    claimed = list(moved.values())
    moved = {number: path for number, path in moved.items() if claimed.count(path) == 1 and not _bound_by_hand(judgement, number, (base.homes[number], path))}
    moved = _changing(judgement, base, moved, names)
    links = _links(judgement, base, moved)
    held = judgement.tree.files(judgement.registry.path)
    turns, seen = [], set()
    for number in sorted(moved):
        if number in seen or not (links.get(number) or _followed_onto_another(judgement, number, moved[number], stands)):
            continue
        members, reached = {number}, [number]
        while reached:
            fresh = links.get(reached.pop(), set()) - members
            members |= fresh
            reached += fresh
        seen |= members
        away = {member: moved[member] for member in sorted(members) if member in moved}
        turns.append(Turn(base.commit, frozenset(members), {n: base.homes[n] for n in members if n in base.homes},
                          frozenset(n for n in members if n in stands and not stands[n]), away,
                          {member: names[member] for member in away},
                          next((member for member in away
                                if names[member] in held and names[member] not in moved.values()), None)))
    return turns, stands


def _bound_elsewhere(judgement: Judgement, base: Base, blobs: dict[str, str]) -> dict[int, str]:
    """The home of each active entry whose document it still holds, while the tree binds the entry to another path or to
    none: what a line of `base`, or a move, that no `sync` has recorded leaves (ADR-5.2)."""
    homes = list(base.homes.values())
    out = {}
    for number, home in base.homes.items():
        entry = judgement.entries.get(number)
        if entry is not None and entry.row.state == ACTIVE and entry.path != home and homes.count(home) == 1 \
                and home in base.files and blobs.get(home) == base.files[home]:
            out[number] = home
    return out


def _followed_onto_another(judgement: Judgement, number: int, own: str, stands: dict[int, list[str]]) -> bool:
    """Whether git follows entry `number` to a file that holds another entry's document, its own at `own`."""
    entry = judgement.entries[number]
    return entry.state == FOLLOWED and entry.path != own \
        and any(entry.path in paths for other, paths in stands.items() if other != number)


def _bound_by_hand(judgement: Judgement, number: int, own: tuple[str, str]) -> bool:
    """Whether a `relink` line binds the entry to a file that is neither its home nor its document (`own`)."""
    entry = judgement.entries.get(number)
    return entry is None or entry.state == RELINKED and entry.path not in own


def _changing(judgement: Judgement, base: Base, moved: dict[int, str], names: dict[int, str]) -> dict[int, str]:
    """The entries of `moved` that may be of a change of names, by the name each left (`names`): one that is absent, or
    holds the document of another of them; or any, where the document took the home or the recorded path of another of
    them. At any other name the entry stays, its file rewritten."""
    present, recorded = judgement.tree.files(judgement.registry.path), _recorded(judgement)

    def stays(number: int) -> bool:
        others = [other for other in moved if other != number]
        return names[number] in present and all(
            moved[other] != names[number] and moved[number] not in (base.homes[other], recorded.get(other))
            for other in others)

    while any(map(stays, moved)):
        moved = {number: path for number, path in moved.items() if not stays(number)}
    return moved


def _links(judgement: Judgement, base: Base, moved: dict[int, str]) -> dict[int, set[int]]:
    """Each entry of `moved` linked both ways to the entry whose name its document now has: its home, or the path
    the tree binds an entry of the default branch to."""
    named: dict[str, set[int]] = {}
    for number, home in base.homes.items():
        named.setdefault(home, set()).add(number)
    for number, entry in judgement.entries.items():
        if entry.path is not None and number in base.known:
            named.setdefault(entry.path, set()).add(number)
    links: dict[int, set[int]] = {}
    for number, path in moved.items():
        for other in named.get(path, set()) - {number}:
            links.setdefault(number, set()).add(other)
            links.setdefault(other, set()).add(number)
    return links


def _deletions(git: Git, index: DerivedIndex, tip: str, path: str) -> list[str]:
    """The first parent of each commit of `tip`'s first-parent history that deleted `path`, newest first, read by the
    request's object reader, which starts no process; resumed from the tip the record of `path` reached."""
    stored = index.get(DELETIONS, {"path": path})
    if stored is not None and stored["tip"] == tip:
        return list(stored["before"])
    out: list[str] = []
    after: bool | None = None
    for commit, blob in _first_parents(git, tip, path):
        if blob is not None and after is False:
            out.append(commit)
        after = blob is not None
        if stored is not None and commit == stored["tip"]:
            out += stored["before"]
            break
    index.put(DELETIONS, {"path": path}, {"tip": tip, "before": out})
    return out


def _texts_held(git: Git, index: DerivedIndex, tip: str, path: str) -> frozenset[str]:
    """Every blob a commit of `tip`'s first-parent history holds at `path`, kept for `tip`."""
    key = {"tip": tip, "path": path}
    stored = index.get(PATH_TEXTS, key)
    if stored is None:
        stored = {"blobs": sorted({blob for _, blob in _first_parents(git, tip, path) if blob is not None})}
        index.put(PATH_TEXTS, key, stored)
    return frozenset(stored["blobs"])


def _first_parents(git: Git, tip: str, path: str) -> Iterator[tuple[str, str | None]]:
    """Each commit of `tip`'s first-parent history, newest first, with the blob it holds at `path`, None for none."""
    start = tip
    while True:
        commits = [f"{start}~{step}" for step in range(SCANNED)]
        held = git.object_ids([question for commit in commits for question in (commit, f"{commit}:{path}")])
        for commit in commits:
            named = held[commit]
            if named is None:
                return
            found = held[f"{commit}:{path}"]
            yield named[0], found[0] if found is not None and found[1] == "blob" else None
        start = f"{held[commits[-1]][0]}~1"


def _fork(git: Git, one: str, two: str) -> str | None:
    """The newest common ancestor of two commits, as `git merge-base` names it, read by the request's object reader,
    which starts no process; None when they share none. Each commit is reached from `one`, from `two`, or from a common
    ancestor already found, whose own ancestors are no answer."""
    reached: dict[str, set[str]] = {}
    waiting: list[tuple[int, str, list[str]]] = []
    found: list[str] = []

    def reach(commit: str, marks: set[str]) -> None:
        held = reached.setdefault(commit, set())
        if marks <= held:
            return
        held |= marks
        read = git.objects([commit])[0]
        if read is None:
            return
        lines = read[2].split(b"\n\n", 1)[0].decode("utf-8", "replace").split("\n")
        parents = [line[len("parent "):] for line in lines if line.startswith("parent ")]
        stamp = next(int(line.split()[-2]) for line in lines if line.startswith("committer "))
        heapq.heappush(waiting, (-stamp, commit, parents))

    reach(one, {"one"})
    reach(two, {"two"})
    while any("beneath" not in reached[commit] for _, commit, _ in waiting):
        _, commit, parents = heapq.heappop(waiting)
        marks = set(reached[commit])
        if marks == {"one", "two"}:
            found.append(commit)
            marks.add("beneath")
        for parent in parents:
            reach(parent, marks)
    return next((commit for commit in found if "beneath" not in reached[commit]), None)
