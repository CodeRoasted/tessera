"""Names that change hands (ADR-5.2): two files of a directory registry shift their names when one takes the name the
other left, and exchange them when each takes the other's. The Ledger records a path, so each number would then name
another document. `changed_names` compares the judged tree with where each document should be, and says which entries
stand elsewhere than at their own document and what brings each number back to it.

Whose a document is, the Ledger says (`recorded_documents`). An entry's **home** is the path where the default branch's
commit binds it, a retired one's its recorded path, and its **document** the text there, unless the Ledger says that the
text is another entry's (`_own_documents`). Names that changed hands are read in **turns**: the entries a chain or a cycle
of taken names links.

Two more files are none of a change of names and no new document either: a **text left beside its home**, an entry's own
document while that entry's file holds another text (`ChangedNames.beside`), and a file the branch did not create
(`ChangedNames.inherited`)."""

from __future__ import annotations

import heapq
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, Callable, Iterable, TypeVar

from ..config.config import ROOT
from ..config.template import NUMBERED, REFUSED
from ..documents.rows import LOCATOR_MARK
from ..foundation import leftout
from ..foundation.errors import Blank, Diagnostic, adoption, command, in_next, is_utf8, literal, operand, renaming
from ..foundation.gitio import Git, committed_at, remembered
from . import history
from . import moves as moving
from .entries import BOUND, FOLLOWED, PENDING, RELINKED, UNBOUND, EntryState, Judgement, borne_out, first_line_number, holding, judge
from .index import DerivedIndex
from .kept_places import Retitled
from .ledger import ACTIVE, RETIRED, VACATED
from .trees import DEFAULT, CommitTree, WorktreeTree, blobs_at, merge_heads

T = TypeVar("T")

MOST_FILES = 20
"""How many files of one turn a `next:` names."""
NEW_NAME = Blank("<a new name>")
"""What the reader fills in a rename."""


@dataclass(frozen=True)
class Base:
    """Where each entry's document should be: the home of each, by number, the blob of its document, and the numbers that
    the default branch's commit holds. `names`: the file that commit binds each entry to, whosever document stands there;
    of an entry it binds to none, or that git alone follows, its home. `places`: the one place of each entry by the record, the
    path of the line of that commit that holds, else the Ledger's."""

    commit: str
    homes: dict[int, str]
    texts: dict[int, str]
    known: frozenset[int]
    names: dict[int, str]
    places: dict[int, str]


@dataclass(frozen=True)
class Turn:
    """The entries one chain or cycle of taken names links: the home of each that `commit` binds, those whose document
    no file holds any more, and where the document of each that moved stands now. `left`: the name each of those left,
    `Base.names`, or the path the tree binds it to where its home still holds its document. `filled`: the entry whose left
    name holds a text that is no moved document, nor that of an entry that the tree binds there, None when no left name
    does."""

    commit: str
    members: frozenset[int]
    homes: dict[int, str]
    lost: frozenset[int]
    moved: dict[int, str]
    left: dict[int, str]
    filled: int | None

    def files_said(self) -> str:
        """The files that changed names, in the words of a `next:`: the same for each entry of the turn, made once. Past
        `MOST_FILES` they are not named, since the finding of each names its own."""
        return self._said

    @cached_property
    def _said(self) -> str:
        homes = [in_next(path, "") for path in _ordered(self.moved.values())] if len(self.moved) <= MOST_FILES else [""]
        return f"{', '.join(homes[:-1])} and {homes[-1]}" if all(homes) else "the files that changed names"


class Reading:
    """What the rule compares, each part read once: the candidates of the judged tree and of the default branch's
    commit, path to blob, the forms under which two texts are one entry, and that commit judged."""

    def __init__(self, git: Git, index: DerivedIndex, judgement: Judgement, coordinate: str):
        self.git, self.index, self.judgement, self.coordinate = git, index, judgement, coordinate
        self.default = CommitTree(git, DEFAULT, coordinate)
        self.sides: dict[str, frozenset[str]] = {}
        """The titles that the two sides of a merge gave the document at each path of `files` whose own version, the merge's,
        does not read, where they differ: nothing says which of them it held."""

    @cached_property
    def files(self) -> dict[str, str]:
        return self._read(self.coordinate, _candidates(self.judgement, self.default))

    def _read(self, commit: str, files: dict[str, str]) -> dict[str, str]:
        """`files` of `commit`, those that the judged tree holds otherwise in a version that reads
        (`RecordedDocuments.standing`): what the two are compared by, and whose each document is."""
        differing = {path: blob for path, blob in files.items() if self.blobs.get(path) != blob}
        standing = self.judgement.recorded.standing(commit, differing)
        if standing == {path: [blob] for path, blob in differing.items()}:
            return files
        if commit == self.coordinate:
            titles = {path: frozenset(map(self.judgement.recorded.title, blobs)) for path, blobs in standing.items()}
            self.sides = {path: held for path, held in titles.items() if len(held) > 1}
        return {path: standing[path][0] if path in differing else blob for path, blob in files.items()
                if path in standing or path not in differing}

    @cached_property
    def blobs(self) -> dict[str, str]:
        return self.judgement.tree.blobs(self.judgement.candidates)

    @cached_property
    def forms(self) -> history.BlobForms:
        """A file git does not store yet is read from the judged tree."""
        def unstored(wanted: list[str]) -> dict[str, bytes]:
            held = set(wanted)
            paths = [path for path, blob in self.blobs.items() if blob in held]
            return {self.blobs[path]: data for path, data in self.judgement.tree.read_many(paths).items()
                    if data is not None}
        return history.BlobForms(self.git, unstored=unstored)

    @cached_property
    def base(self) -> Base:
        return _own_documents(self)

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
        return self._read(self.fork, blobs_at(self.git, self.fork, paths))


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
    _asked_unbound: tuple[dict[int, EntryState], list[EntryState], dict[str, list[int]]] | None = None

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

    def left(self, number: int) -> str:
        """The name the moved document of entry `number` left, where its finding is."""
        return next(turn.left[number] for turn in self.turns if number in turn.left)

    def next_of(self, path: str) -> str | None:
        """The `next:` of the unregistered file at `path` while an entry is refused, None once none is, and for the document
        of a pending entry, whose own answer it has."""
        number = self._answering(path)
        return None if number is None else self._next(number)

    def _answering(self, path: str) -> int | None:
        """The refused entry whose `next:` the unregistered file at `path` has (`next_of`): the one whose document it is,
        else the first."""
        owner = self.documents.get(path)
        if owner in self.refused:
            return owner
        lost = self.homeless(path) if self.refused else None
        pending = lost is not None and self.judgement.entries[lost].state == PENDING
        return None if pending or not self.refused else self.refused[0]

    def refilled_said(self, path: str) -> str:
        """What `found` ends with where the `next:` of the unregistered file at `path` (`next_of`) does not repeat the first
        name of a shift (ADR-26.2.24.14)."""
        number = self._answering(path)
        turn = None if number is None else self.misplaced[number]
        name = None if turn is None or self._behind(turn) else self._refilled_home(turn)
        return "" if name is None or in_next(name, "") else f"; {literal(name)} holds another text"

    @staticmethod
    def _refilled_home(turn: Turn) -> str | None:
        """The home that the first entry of a shift left and that holds another text, None where `turn` has none."""
        name = None if turn.filled is None else turn.left[turn.filled]
        return name if turn.filled is not None and name == turn.homes[turn.filled] else None

    def next_for(self, number: int) -> str | None:
        """The `next:` of the misplaced entry `number`, None for any other."""
        return self._next(number) if number in self.misplaced else None

    def behind(self, number: int) -> bool:
        """Whether the default branch gave the document of the entry another name since the judged branch forked: this tree
        holds the document of another at the entry's path, and the merge of that branch alone answers it."""
        return number in self.misplaced and self._behind(self.misplaced[number])

    def needs(self, number: int, path: str) -> bool:
        """Whether the change of names needs the `relink` line of entry `number` to `path`, now or once the name it
        waits for is free."""
        return any(turn.moved.get(number) == path and (turn.filled is not None or self._obstacle(turn) is None)
                   for turn in self.turns)

    def accepts(self, number: int, path: str) -> bool:
        """Whether `tessr relink` writes the line of entry `number` to `path` though the tree binds that entry: a line
        the change of names needs, or, of an entry git follows, one to the file git follows it to or to the one that
        holds its text or may be its document (`questioned`)."""
        if number in self.misplaced:
            turn = self.misplaced[number]
            return turn.moved[number] == path and self._obstacle(turn) is None and not self._behind(turn) \
                and not self.left_before(number, path)
        entry = self.judgement.entries.get(number)
        return entry is not None and entry.state == FOLLOWED \
            and (entry.path == path or path in self.questioned.get(number, ()))

    def offers(self, number: int, path: str, titles: bool = True) -> bool:
        """Whether a `next:` may offer entry `number` the file at `path`: no file that holds another entry's document
        and not its own, none that the branch did not create, and none but a file that holds its own where one does. A
        document is known by its text alone without `titles`: a choice that asks which of several entries it is."""
        if self.reading is None:
            return True
        recorded = self.judgement.recorded
        if path in self.inherited or (self.judgement.owner(path) not in (None, number) if titles
                                      else recorded.text_of_another(number, self.reading.blobs[path])):
            return False
        blob = self.reading.blobs.get(path)
        others = self._standing[titles].get(path, frozenset()) | self._of_text.get(blob, frozenset())
        own = self._own_files(number, titles)
        return (not own or path in own) and (not others or number in others or recorded.holds(number, blob))

    def offers_alone(self, number: int, path: str) -> bool:
        """Whether the finding of the unbound entry `number` may name the file at `path`: one that `offers` gives it, and
        that no other entry may have for its document (`asked`)."""
        return path not in self.asked and self.offers(number, path)

    def _own_files(self, number: int, titles: bool) -> list[str]:
        """The files that hold the document of entry `number`: those of a change of names, else the unregistered files
        that are its by the record."""
        if (number, titles) not in self._own:
            self._own[number, titles] = self._stands_at(number, titles) or self._unregistered_of[titles].get(number, [])
        return self._own[number, titles]

    @cached_property
    def _own(self) -> dict[tuple[int, bool], list[str]]:
        return {}

    @cached_property
    def _unregistered_of(self) -> dict[bool, dict[int | None, list[str]]]:
        """The unregistered files that are each entry's by the record, with titles and without."""
        out: dict[bool, dict[int | None, list[str]]] = {True: defaultdict(list), False: defaultdict(list)}
        for path in self.judgement.unregistered:
            holders = self.judgement.recorded.holders(self.reading.blobs[path])
            for number in holders:
                out[False][number].append(path)
            for number in {*holders, self.judgement.owner(path)}:
                out[True][number].append(path)
        return out

    def several(self, path: str, unbound: dict[int, EntryState]) -> list[EntryState]:
        """Those of `unbound`, by number, that `offers` gives the file at `path`, no title asked, in number order: one list for
        every file whose text nothing tells."""
        if self.reading is None:
            return self._undecided(unbound)[0]
        if not unbound or path in self.inherited:  # with none, the Ledger's history is not asked
            return []
        blob = self.reading.blobs.get(path)
        holders = self.judgement.recorded.holders(blob)
        others = self._standing[False].get(path, frozenset()) | self._of_text.get(blob, frozenset())
        if holders or others:
            return [unbound[number] for number in sorted((holders | others) & unbound.keys())
                    if self.offers(number, path, titles=False)]
        free, own = self._undecided(unbound)
        return free if path not in own else [unbound[number] for number in
                                             sorted([*(entry.row.number for entry in free), *own[path]])]

    def _undecided(self, unbound: dict[int, EntryState]) -> tuple[list[EntryState], dict[str, list[int]]]:
        """Those of `unbound` that no file is known to be, and the others by each file that may be theirs."""
        if self._asked_unbound is None or self._asked_unbound[0] is not unbound:
            free, own = [], defaultdict(list)
            for number, entry in unbound.items():
                files = self._own_files(number, False) if self.reading is not None else []
                for path in files:
                    own[path].append(number)
                if not files:
                    free.append(entry)
            self._asked_unbound = unbound, free, own
        return self._asked_unbound[1:]

    @cached_property
    def _of_text(self) -> dict[str, frozenset[int]]:
        """The entries whose document each text is, by its blob."""
        return _numbers((text, number) for number, text in self.texts.items())

    @cached_property
    def _standing(self) -> dict[bool, dict[str, frozenset[int]]]:
        """The entries whose document each file holds (`_stands_at`), by path, with titles and without."""
        return {titles: _numbers((path, number) for number in self.stands for path in self._stands_at(number, titles))
                for titles in (True, False)}

    def _stands_at(self, number: int, titles: bool) -> list[str]:
        """The files of `stands` for entry `number`; without `titles`, those of a change of names or of a recorded text."""
        return [path for path in self.stands.get(number, ()) if titles or number in self.members
                or self.judgement.recorded.holds(number, self.reading.blobs[path])]

    @cached_property
    def inherited(self) -> frozenset[str]:
        """The unregistered files this branch did not create (ADR-5.2): the commit it forked from holds a file there,
        which the default branch changed, moved or deleted since. A pending entry's earlier file is none."""
        if self.reading is None or not self.judgement.unregistered or self.reading.fork is None:
            return frozenset()
        asked = [path for path in self.judgement.unregistered if path not in self.judgement.earlier_files]
        held = self.reading.forked(asked)
        return frozenset(path for path, blob in held.items() if blob != self.reading.files.get(path)) \
            | {path for path in asked if (owner := self.homeless(path)) is not None
               and self.judgement.entries[owner].state == PENDING and owner in self.reading.base.known}

    def merges(self, number: int) -> bool:
        """Whether the document of the entry, which the tree binds nowhere, stands at a file that the branch did not create."""
        return number in self._merging

    @cached_property
    def _merging(self) -> frozenset[int | None]:
        return frozenset(map(self.homeless, self.inherited))

    def unbound_next(self, number: int) -> str | None:
        """The `next:` of the unbound entry `number` that no relink and no restore of its file answers (ADR-5.2): the line
        of the tree that takes it to a file, which `relink` would refuse a second one beside, else the merge of the branch
        that moved its document; None for any other."""
        if not self.judgement.registry.is_file and self.judgement.lines.get(number) in self.judgement.candidates:
            return moving.relink_conflict_next(self._id(number))
        return self.merge_next if self.merges(number) else None

    def homeless(self, path: str) -> int | None:
        """The active entry that the tree binds nowhere, and whose document the file at `path` is: it holds a text recorded
        for that entry, or has the title of a pending one."""
        lost = self._lost
        blob = self.reading.blobs.get(path) if self.reading is not None else None
        if blob is None or not lost:
            return None
        found = min((number for number in self.judgement.recorded.holders(blob)
                     if number in lost and lost[number].path is None), default=None)
        if found is not None:
            return found
        owner = self.judgement.owner(path)
        if owner not in lost or lost[owner].state != PENDING:
            return None
        return None if owner not in self.reading.base.known and self._disowned(owner, path) else owner

    @cached_property
    def _lost(self) -> dict[int, EntryState]:
        return {number: entry for number, entry in sorted(self.judgement.entries.items())
                if entry.row.state == ACTIVE and (entry.path is None or entry.state == PENDING)}

    def _disowned(self, number: int, path: str) -> bool:
        """Whether the entry's recorded text states its id, as `tessr mint` writes it, and the file at `path` does not: its
        author took the id out, and the file keeps the adoption (AC-30). An adopted text never stated one."""
        judgement = self.judgement
        written = first_line_number(judgement.registry, judgement.recorded.text(judgement.entries[number].row.blob))
        return written == number and first_line_number(judgement.registry, judgement.tree.read(path)) != number

    def left_before(self, number: int, path: str) -> bool:
        """Whether the Ledger had the entry at `path` before, and nothing says that it is there again
        (`entries.borne_out`)."""
        judgement = self.judgement
        row, recorded = judgement.head.row(number), judgement.recorded
        if recorded is None or judgement.registry.repo_path(row.locator) == path \
                or path not in {judgement.registry.repo_path(place) for place in recorded.places(number)}:
            return False
        return not borne_out(self.reading.index, judgement.registry, judgement.tree, recorded, row, path)

    def renamed(self, path: str, chosen: bool = False) -> str:
        """The words, then the command, that give the file at `path` a name that no Entry had; the command alone as an
        action of a choice (`chosen`), whose condition stands in their place."""
        return f"{'' if chosen else 'give the file a new name: '}{self._renames(path, NEW_NAME)}"

    @property
    def merge_next(self) -> str:
        """The `next:` of what the default branch changed and this branch lacks."""
        return f"git merge {operand(self.default_ref)}"

    @cached_property
    def retaken(self) -> list[Retitled]:
        """Each active entry whose file has on the branch the title of another one's document, and had another title on the
        default branch (ADR-5.2, *A title that is another Entry's*), in number order. An entry that the change of names
        speaks of has none, nor has a file that the branch left as the default branch gave it."""
        judgement, reading, recorded = self.judgement, self.reading, self.judgement.recorded
        if reading is None or judgement.tree.kind == "commit" and judgement.tree.commit == reading.coordinate:
            return []
        out, titled = [], defaultdict(list)
        for number, entry in sorted(judgement.entries.items()):
            if entry.row.state != ACTIVE or entry.path is None or number in self.members:
                continue
            blob, landed = reading.blobs.get(entry.path), reading.files.get(entry.path)
            if blob in (None, landed):
                continue
            title = _title(judgement, entry.path)
            if not title or landed is not None and title in reading.sides.get(entry.path, {recorded.title(landed)}) \
                    or recorded.has_title(number, title):
                continue
            at = reading.files.get(reading.base.homes.get(number))
            was = recorded.title(at) if at is not None else ""
            for other, text in sorted(reading.base.texts.items()) if not titled else ():
                titled[recorded.title_of_entry(other, text)].append(other)
            whose = next((other for other in titled.get(title, ()) if other != number), None)
            if was not in ("", title) and whose is not None and reading.forked([entry.path]).get(entry.path) != blob:
                out.append(Retitled(judgement.registry, number, entry.path, was, title, True, False, self._id(whose)))
        return out

    @cached_property
    def beside(self) -> dict[str, int]:
        """The entry whose text each unregistered file holds, by path (ADR-5.2): the document of that one active entry,
        while the file the judged tree binds it to holds another. A blank says nothing of whose it is: an empty file, a
        text that the default branch holds at two paths, or one recorded for two entries."""
        judgement, reading = self.judgement, self.reading
        if reading is None:
            return {}
        here = {path: reading.blobs[path] for path in judgement.unregistered if path not in self.documents
                and path not in judgement.stated_pending and path not in judgement.earlier_files
                and path not in self.inherited}
        if not here or judgement.tree.kind == "commit" and judgement.tree.commit == reading.coordinate \
                and not judgement.elsewhere and not _untold(judgement, here):
            return {}
        return {**self._recorded_beside(here), **self._landed_beside(here)}

    def _recorded_beside(self, here: dict[str, str]) -> dict[str, int]:
        """Those of the files `here` whose text is recorded for one entry that stands at another document, where the
        default branch holds that text at this path alone, or alone at one that the judged tree lacks."""
        judgement, recorded, out = self.judgement, self.judgement.recorded, {}
        for path, blob in here.items():
            number = recorded.of_text(blob)
            entry = judgement.entries.get(number)
            if entry is None or entry.row.state != ACTIVE or entry.path is None or number in self.members \
                    or judgement.owner(entry.path) == number:
                continue
            landed = self._landed_at(blob)
            if landed == [path] or len(landed) == 1 and landed[0] in self.reading.files \
                    and landed[0] not in self.reading.blobs:
                out[path] = number
        return out

    def _landed_beside(self, here: dict[str, str]) -> dict[str, int]:
        """Those of the files `here` that hold, under the move rule's two forms, the document of one entry, which the tree
        binds to a file that does not."""
        judgement, reading, recorded = self.judgement, self.reading, self.judgement.recorded
        left = {number: (home, reading.base.texts[number]) for number, home in reading.base.homes.items()
                if judgement.entries[number].row.state == ACTIVE and judgement.entries[number].path is not None
                and (judgement.entries[number].path != home or reading.blobs.get(home) != reading.base.texts[number])
                and recorded.held(reading.base.texts[number])
                and (judgement.owner(judgement.entries[number].path) != number
                     or recorded.of_text(reading.base.texts[number]) == number)}
        bound = {judgement.entries[number].path for number in left}
        found = history.same_entries(left, {**{path: reading.blobs[path] for path in bound if path in reading.blobs}, **here},
                                     reading.forms)
        of: dict[str, list[int]] = {}
        for number, paths in found.items():
            for path in paths if judgement.entries[number].path not in paths else ():
                of.setdefault(path, []).append(number)
        empty = reading.git.object_oid("blob", b"")
        return {path: numbers[0] for path, numbers in of.items() if path in here and len(numbers) == 1
                and (text := left[numbers[0]][1]) != empty and len(self._landed_at(text)) <= 1}

    def _landed_at(self, blob: str) -> list[str]:
        """Every path where the default branch's commit holds the text."""
        return self._landed_paths.get(blob, [])

    @cached_property
    def _landed_paths(self) -> dict[str | None, list[str]]:
        return _paths(self.reading.default.listed(ROOT))

    @cached_property
    def asked(self) -> dict[str, int]:
        """The entry whose document each unregistered file may be, by path, where the entry's own file says it no better
        (ADR-5.2, *Two files for one Entry*): the record knows that file neither by its text nor by its title. The other,
        its text recorded for nobody, has the entry's title, or a title recorded for nobody either and a place where the
        Ledger has or had the entry, or where a line of the tree puts it. Nothing is asked where the default branch holds
        the entry's file as the tree does, and none of the others."""
        judgement, reading = self.judgement, self.reading
        if reading is None:
            return {}
        recorded, registry, out = judgement.recorded, judgement.registry, {}
        here = [path for path in judgement.unregistered if path not in self.documents and path not in self.beside
                and path not in judgement.stated_pending and path not in judgement.earlier_files
                and path not in self.inherited and not self._blank(reading.blobs[path])]
        landed = judgement.tree.kind == "commit" and judgement.tree.commit == reading.coordinate
        beside = any(path in reading.files for path in here)
        doubtful = [number for number, entry in sorted(judgement.entries.items())
                    if entry.row.state == ACTIVE and entry.path in reading.blobs and number not in self.members
                    and (landed or reading.files.get(entry.path) != reading.blobs[entry.path]
                         or beside)
                    and not judgement.as_recorded(number, entry.path)] if here else []
        if not doubtful:
            return {}
        titled, untitled = defaultdict(list), set()
        for path in here:
            if not recorded.knows(reading.blobs[path]):
                if self._recorded_title(path):
                    titled[judgement.owner(path)].append(path)
                else:
                    untitled.add(path)
        order = {path: at for at, path in enumerate(here)}
        for number in doubtful:
            entry = judgement.entries[number]
            places = {registry.repo_path(place) for place in recorded.places(number)} | {judgement.lines.get(number)}
            files = sorted([*titled[number], *(place for place in places if place in untitled)], key=order.__getitem__)
            if not files or recorded.knows(reading.blobs[entry.path]) or self._recorded_title(entry.path):
                continue
            if landed or reading.files.get(entry.path) != reading.blobs[entry.path] or any(path in reading.files for path in files):
                out.update((path, number) for path in files if path not in out)
        return out

    def _blank(self, blob: str) -> bool:
        """Whether a text says nothing of whose it is: an empty one, or one that the default branch holds at two paths."""
        return blob == self.judgement.recorded.empty or len(self._landed_at(blob)) > 1

    def _recorded_title(self, path: str) -> bool:
        """Whether the file has a title recorded for an entry, one or more."""
        return self.judgement.recorded.knows_title(_title(self.judgement, path))

    @cached_property
    def questioned(self) -> dict[int, frozenset[str]]:
        """Each entry that the tree binds while another file may be its document (`beside`, `asked`), by number, with its
        own file and the others: `check` asks which it is, and until then nothing is told or recorded of the entry."""
        out: dict[int, set[str]] = {}
        for path, number in {**self.beside, **self.asked}.items():
            out.setdefault(number, {self.judgement.entries[number].path}).add(path)
        return {number: frozenset(paths) for number, paths in out.items()}

    def asked_message(self, path: str) -> str:
        """What the finding of the file at `path`, one of `asked`, says of the entry, for a person who opens both files."""
        entry = self.judgement.entries[self.asked[path]]
        said = self.judgement.recorded.said(entry.row.number, entry.row.blob)
        return (f"the file may be {entry.entry_id}'s document: {f'{entry.entry_id} {said}, and ' if said else ''}"
                f"its file {entry.path} holds another text")

    def asked_next(self, path: str, other: str) -> str:
        """The choice of the file at `path`, one of `asked`; `other`, the `next:` it has where it is not that entry's."""
        return f"{self._if_moved(self.asked[path], path)}; {other if other.startswith('if ') else f'if it is a new document: {other}'}"

    def beside_next(self, path: str) -> str | None:
        """The choice of the unregistered file at `path` that holds an entry's text (`beside`), None for any other."""
        if path not in self.beside:
            return None
        return f"{self._if_moved(self.beside[path], path)}; if it is a new document: {adoption(path)}"

    def bound_said(self, path: str) -> str:
        """What `found` ends with where the choice of the file at `path`, one of `beside`, does not repeat the name of the
        entry's own file (ADR-26.2.24.14)."""
        entry = self.judgement.entries[self.beside[path]]
        return "" if entry.state == FOLLOWED or in_next(entry.path, "") else f"; {entry.entry_id} is bound to {literal(entry.path)}"

    def _if_moved(self, number: int, path: str) -> str:
        """The action that binds entry `number` to the file at `path`, under its condition: the relink, once the entry's own
        file is out of the way, unless a line of the tree takes the entry elsewhere."""
        entry, entry_id = self.judgement.entries[number], self._id(number)
        relink = command("tessr relink", [entry_id, path])
        if self.judgement.lines.get(number, path) != path:
            act = moving.LINE_ELSEWHERE_NEXT
        else:
            act = relink if entry.state == FOLLOWED else \
                f"rename or delete {in_next(entry.path, f'the file that {entry_id} is bound to')}, then: {relink}"
        return f"if it is {entry_id}, moved: {act}"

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
        texts = self.reading.base.texts
        title = self.judgement.recorded.title_of_entry(number, texts[number]) if number in texts else ""
        stands = f"its document{f', {literal(title)},' if title else ''} stands at {turn.moved[number]}"
        if self._landed(turn):
            said = "" if self._obstacle(turn) is not None else ", and no relink line says it"
            stands += f"; {self.default_ref} holds this change{said}"
        if over is not None:
            stands += f", over {self._id(over)}'s, which no file here holds"
        return Diagnostic(
            "E-ENTRY-UNBOUND", left,
            f"{entry_id} is unbound in the {self.judgement.tree.label} tree: names changed hands{why} and {stands}",
            f"{entry_id}'s document at {left}, or a relink line that says where it is",
            f"another document at {left}" if held else f"no file at {left}", self._next(number), path=left)

    def _landed(self, turn: Turn) -> bool:
        """Whether the default branch's commit holds the change of names itself."""
        files, blobs = self.reading.files, self.reading.blobs
        return all(path in files and (files[path] == blobs[path] or self.judgement.recorded.owner(files[path]) == number)
                   for number, path in turn.moved.items())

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
        if self._once(self._two_readings, turn):
            files = turn.files_said()
            return (f"if the files changed names: {self._way(turn, number, chosen=True)}; if each number is right where it stands: give "
                    f"{files} each a new title")
        return self._way(turn, number)

    def _writable(self, turn: Turn) -> bool:
        return all(map(is_utf8, turn.moved.values()))

    def _two_readings(self, turn: Turn) -> bool:
        """Whether `turn` is an exchange or a longer round, which no line answered yet: the files changed names, or each
        number is right where it stands, and one tree says both."""
        return turn.members == turn.moved.keys() and len(turn.moved) > 1 \
            and set(turn.left.values()) == set(turn.moved.values()) \
            and all(turn.left[number] == turn.homes.get(number) != path for number, path in turn.moved.items()) \
            and not any(number in self.judgement.lines and home not in self.reading.sides for number, home in turn.homes.items())

    def _way(self, turn: Turn, number: int, chosen: bool = False) -> str:
        """The `next:` that keeps each number of `turn` with its document; `chosen`, as an action of a choice, whose
        condition stands in place of the words before a command."""
        if not self._once(self._writable, turn):
            return "rename the file to a portable name: git mv <file> <portable name>"  # no line holds such a name (ADR-4.2)
        if self._obstacle(turn) is None:
            if self._written(number):
                number = next(other for other, its in self.misplaced.items() if its is turn and not self._written(other))
            if number in self.judgement.lines:
                return moving.relink_conflict_next(self._id(number))
            if self.left_before(number, turn.moved[number]):
                return self.renamed(turn.moved[number], chosen)
            return command("tessr relink", [self._id(number), turn.moved[number]])
        over = self._put_over(turn)
        if over is not None:
            return (f"to put the name back: {self._put_back(turn, chosen=True)}; if the text is {self._id(over)}'s new version: "
                    f"tessr retire {self._id(number)} --by {self._id(over)}")
        return self._put_back(turn, chosen)

    def _emptied(self, turn: Turn, first: int) -> str:
        """The `next:` of a turn whose entry `first` left a name that holds another text (ADR-5.2): a choice, the name
        freed of a new document, or, where that name is the entry's home, the entry rewritten there and its old text
        taken off the name of another."""
        name = self._refilled_home(turn)
        if name is None:
            return self.renamed(turn.left[first])
        return (f"if {in_next(name, 'the file that holds another text')} is a new document: {self.renamed(name, chosen=True)}; if it is {self._id(first)} rewritten: "
                f"{self.renamed(turn.moved[first], chosen=True)}")

    def _renames(self, path: str, to: str, now: str | None = None) -> str:
        """The command that renames the file at `path` as `to`; `now`, the name that the line gave it before."""
        tree = self.judgement.tree
        return renaming(not isinstance(tree, WorktreeTree) or tree.tracked(path), [path if now is None else now, to])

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

    def _put_back(self, turn: Turn, chosen: bool) -> str:
        """What puts the names of `turn` back: the document of an absent home, else a whole round through a free name, with
        words before it unless it is an action of a choice (`chosen`)."""
        files, names = self.judgement.tree.files(self.judgement.registry.path), {**turn.homes, **turn.left}
        for other, path in sorted(turn.moved.items()):
            if turn.homes[other] not in files:
                return self._renames(path, turn.homes[other])
        free = first = names[min(turn.moved)]
        if names.keys() != turn.moved.keys() or set(names.values()) != set(turn.moved.values()):
            return self.renamed(first if first in files else turn.moved[min(turn.moved)], chosen)
        owner = {name: number for number, name in names.items()}
        acts = [self.renamed(first, chosen=True)]
        while (path := turn.moved[owner[free]]) != first:
            acts.append(self._renames(path, free))
            free = path
        acts.append(self._renames(first, free, now=Blank("<that new name>")))
        return f"{'' if chosen else 'to put the names back: '}{' && '.join(acts)}"

    @cached_property
    def _asked_turns(self) -> dict[tuple[Callable[[Turn], Any], int], Any]:
        return {}

    def _once(self, asked: Callable[[Turn], T], turn: Turn) -> T:
        """What `asked` answers of `turn`, one of `turns`: each entry of it asks."""
        key = asked.__func__, id(turn)
        if key not in self._asked_turns:
            self._asked_turns[key] = asked(turn)
        return self._asked_turns[key]

    def _obstacle(self, turn: Turn) -> str | None:
        """Why no `relink` lines can bind every entry of `turn` to its document, None when they can."""
        return self._once(self._find_obstacle, turn)

    def _find_obstacle(self, turn: Turn) -> str | None:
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
            if path is None and entries[number].state == FOLLOWED and entries[number].path in turn.moved.values():
                continue  # git follows it onto the document of another, which is no move of it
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
        """Whether the default branch moved a document of `turn` that the judged tree holds, edited or not, where their fork
        held it."""
        return self._once(self._find_behind, turn)

    def _find_behind(self, turn: Turn) -> bool:
        blobs, files, owner = self.reading.blobs, self.reading.files, self.judgement.recorded.owner
        forked = self.reading.forked(_ordered(turn.moved.values()))
        return any(blob == blobs.get(path) != files.get(path) for path, blob in forked.items()) or any(
            path in forked and owner(forked[path]) == number and (path not in files or owner(files[path]) not in (None, number))
            for number, path in turn.moved.items())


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
    crossed = _crossed(judgement)
    if tree.kind == "commit" and tree.commit == coordinate and not unbound and not named and not crossed:
        return nothing
    if not crossed and not unbound and not named and not _name_taken(reading) and not reading.sides:
        return nothing
    base = reading.base
    turns, stands = _turns(reading, base)
    texts = {number: blob for number, blob in base.texts.items()
             if number in stands or reading.blobs.get(base.homes[number]) == blob}
    return ChangedNames(judgement, reading, default_ref, tuple(turns), texts, stands)


def _crossed(judgement: Judgement) -> bool:
    """Whether the Ledger says that the file of a bound entry is the document of another one, which is not at its own."""
    changed = {number: entry.path for number, entry in judgement.entries.items() if entry.path is not None}
    blobs = judgement.tree.blobs(list(changed.values()))
    for number, path in _untold(judgement).items():
        with leftout.of(judgement.tree):
            if not judgement.recorded.of_another(number, blobs[path], lambda path=path: judgement.tree.read(path), path):
                continue
        owner = judgement.owner(path)
        if owner in judgement.entries and (changed.get(owner) is None or judgement.owner(changed[owner]) != owner):
            return True
    return False


def _untold(judgement: Judgement, others: Iterable[str] = ()) -> dict[int, str]:
    """The entries whose file the Ledger's head does not say to be their document, with that file: its text is not the one
    recorded there, and its title not the one of that text, or one that another such entry has or had, or one of the files
    `others` has."""
    held = {number: entry.path for number, entry in judgement.entries.items() if entry.path is not None}
    changed = judgement.edited(held)
    titles = {number: (_title(judgement, path), judgement.recorded.title(judgement.entries[number].row.blob))
              for number, path in changed.items()}
    shared = Counter(title for pair in titles.values() for title in set(pair))
    if titles:
        shared.update({_title(judgement, path) for path in others})
    return {number: path for number, path in changed.items()
            if not (now := titles[number][0]) or now != titles[number][1] or shared[now] > 1}


def _own_documents(reading: Reading) -> Base:
    """The home and the document of each entry (ADR-5.2, *Where a document should be*): what the default branch's commit
    holds where it binds the entry, or, where another entry's document stands there while that one's own home has lost it,
    where the commit does not hold the entry, and where its document stands at another's home, the path and the text that
    the Ledger records, a text recorded for that entry alone."""
    judgement, recorded = reading.judgement, reading.judgement.recorded
    landed = judge(reading.git, judgement.registry, judgement.head, reading.default, reading.index)
    entries = landed.entries
    places = _recorded(judgement) | {number: entry.path for number, entry in entries.items() if entry.state == RELINKED}
    bound = {number: path for number, path in places.items() if entries[number].state == RETIRED}
    bound.update((number, entry.path) for number, entry in entries.items() if entry.path in reading.files)
    owners = {}
    for number, home in bound.items():
        if home not in reading.files:
            continue
        blob = reading.files[home]
        owner = recorded.owner(blob)
        retitled = owner not in (None, number) and recorded.retitled(blob, judgement.entries[number].row.blob)
        owners[number] = number if retitled or home in reading.sides else owner
    elsewhere = {owner for number, owner in owners.items() if owner not in (None, number)}

    def at_home(number: int) -> bool:
        owner = owners[number]
        return number not in elsewhere if owner is None else owner == number \
            or owners.get(owner) == owner and bound[owner] not in reading.sides

    known = {number for number, entry in entries.items() if entry.state != PENDING}
    homes, texts = {}, {}
    for number, path in places.items():
        row = judgement.entries[number].row
        if number in owners and at_home(number):
            homes[number], texts[number] = bound[number], reading.files[bound[number]]
        elif row.blob and recorded.of_text(row.blob) == number \
                and (number in known or judgement.entries[number].state in (UNBOUND, RETIRED, BOUND, RELINKED, FOLLOWED)):
            homes[number], texts[number] = path, row.blob
            known.add(number)
    names = {**homes, **{number: path for number, path in bound.items() if entries[number].state != FOLLOWED}}
    return Base(reading.coordinate, homes, texts, frozenset(known), names, places)


def _numbers(pairs: Iterable[tuple[str, int]]) -> dict[str, frozenset[int]]:
    out: dict[str, set[int]] = defaultdict(set)
    for value, number in pairs:
        out[value].add(number)
    return {value: frozenset(numbers) for value, numbers in out.items()}


def _paths(files: dict[str, str | None]) -> dict[str | None, list[str]]:
    """The paths of `files`, path to blob, that hold each text, by its blob, in their order."""
    out: dict[str | None, list[str]] = {}
    for path, blob in files.items():
        out.setdefault(blob, []).append(path)
    return out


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
    if any(entry.state == BOUND and entry.path != recorded.get(number) or entry.state == RELINKED
           for number, entry in judgement.entries.items()):
        return True
    if any(judgement.registry.id_number(entry_id) is not None for _, entry_id, _
           in moving.read(reading.default, judgement.registry.declared_form).relink_lines):
        return True
    at: dict[str, list[int]] = defaultdict(list)
    for number, entry in judgement.entries.items():
        at[entry.path or ""].append(number)
    for path, targets in history.same_entries(left, changed, reading.forms).items():
        if len(targets) > 1 and any(target in files for target in targets):
            return True
        if len(targets) != 1 or targets[0] == path:
            continue
        others = [number for number in at.get(targets[0], ()) if recorded.get(number) != path]
        if targets[0] in files or others:
            return True
    return False


def _turns(reading: Reading, base: Base) -> tuple[list[Turn], dict[int, list[str]]]:
    """The turns of names between `base` and the judged tree, and the files that hold the document of each entry whose
    home no longer does."""
    judgement, blobs = reading.judgement, reading.blobs
    stands = _stands(reading, base)
    places = {path: other for table in (base.homes, base.places) for other, path in table.items()}
    moved = {number: paths[0] for number, paths in stands.items() if len(paths) == 1 and paths[0] != base.homes[number]
             and not _anothers(judgement, places, number, paths[0], blobs[paths[0]])}
    names = {number: _name_left(judgement, base, number, path) for number, path in moved.items()}
    elsewhere = _bound_elsewhere(judgement, base, stands)
    recorded = _recorded(judgement) if elsewhere else {}
    for number, home in elsewhere.items():
        entry = judgement.entries[number]
        moved[number] = home
        names[number] = entry.path if entry.path and entry.state != FOLLOWED else recorded[number]
    claimed = Counter(moved.values())
    moved = {number: path for number, path in moved.items()
             if claimed[path] == 1 and not _bound_by_hand(judgement, number, (base.homes[number], path))}
    moved = _changing(judgement, base, moved, names)
    links = _links(judgement, base, moved, names)
    held = judgement.tree.files(judgement.registry.path)
    settled = {home for number, home in base.homes.items() if number not in stands and number not in moved
               and judgement.entries[number].state != FOLLOWED and judgement.entries[number].path == home}
    turns, seen, taken = [], set(), set(moved.values())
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
                          next((member for member in away if names[member] in held
                                and names[member] not in taken and names[member] not in settled), None)))
    return turns, stands


def _name_left(judgement: Judgement, base: Base, number: int, path: str) -> str:
    """The name that the document of entry `number`, at `path` now, left: the file the tree binds the entry to, else the
    one of `base`."""
    entry = judgement.entries[number]
    return entry.path if entry.path not in (None, path) and entry.state != FOLLOWED else base.names[number]


def _stands(reading: Reading, base: Base) -> dict[int, list[str]]:
    """The files that hold the document of each entry whose home no longer does (ADR-5.2, *When a document has moved*):
    known by its text, under the move rule's two forms, else by a text recorded for that entry alone, else by its title. An
    entry whose document stays at its home, edited, is left out."""
    judgement, blobs, recorded = reading.judgement, reading.blobs, reading.judgement.recorded
    still = {number for number, home in base.homes.items() if blobs.get(home) == base.texts[number]
             and home not in reading.sides}
    settled = {base.homes[number] for number in still
               if number in base.known or judgement.entries[number].row.state == RETIRED}
    others = {path: blob for path, blob in blobs.items() if path not in settled}
    left = {number: (home, base.texts[number]) for number, home in base.homes.items() if number not in still}
    alike = _paths(others) if left else {}
    stands = {number: alike.get(text, []) for number, (_, text) in left.items()}
    stands |= history.same_entries({number: at for number, at in left.items() if recorded.held(at[1])}, others,
                                   reading.forms)
    lost = [number for number in left if not stands[number]]
    titles = {number: recorded.title_of_entry(number, text) for number, text in base.texts.items()} if lost else {}
    shared, titled = Counter(titles.values()), defaultdict(list)
    of_one: dict[int | None, dict[str, str]] = defaultdict(dict)
    for path, blob in others.items() if lost else ():
        of_one[recorded.of_text(blob)][path] = blob
    for number in [number for number in left if base.homes[number] in reading.sides]:
        found = _beside_sides(reading, base, number, others)
        if found is None:
            del stands[number]
        else:
            stands[number] = found
    for number in [number for number in lost if base.homes[number] not in reading.sides]:
        home, text = left[number]
        with leftout.of(judgement.tree):
            retitled = home in others and recorded.retitled(others[home], text, lambda home=home: judgement.tree.read(home), home)
        if retitled:
            del stands[number]
            continue
        found = _recorded_at(judgement, number, of_one[number])
        if not found and titles[number] and shared[titles[number]] == 1:
            for path in others if not titled else ():
                titled[_title(judgement, path)].append(path)
            found = titled.get(titles[number], [])
        if home in found:
            del stands[number]
        else:
            stands[number] = found
    return {**stands, **_by_elimination(reading, base, stands, titles, others)}


def _beside_sides(reading: Reading, base: Base, number: int, others: dict[str, str]) -> list[str] | None:
    """The files other than its home that may be the document of the entry, whose home a merge left with the text of one of
    its two sides, nothing says which (`Reading.sides`): each with a title that either gave it. None where nothing is asked:
    its home alone has such a title. A file that the branch left as it found it, or that is the entry's by the record,
    stands where the tree binds the entry to it."""
    judgement, home = reading.judgement, base.homes[number]
    entry = judgement.entries[number]
    if entry.path in others and (judgement.owner(entry.path) == number
                                 or reading.forked([entry.path]).get(entry.path) == others[entry.path]):
        return [entry.path] if entry.path != home else None
    found = [path for path in others if _title(judgement, path) in reading.sides[home]]
    return None if found == [home] else \
        sorted((path for path in found if path != home), key=lambda path: judgement.owner(path) != number)[:1]


def _by_elimination(reading: Reading, base: Base, stands: dict[int, list[str]], titles: dict[int, str],
                    others: dict[str, str]) -> dict[int, list[str]]:
    """The file of each entry that has none of `stands` while another entry's document stands at its home: the only one of
    `others` at a name that a moved document left, its text recorded for no entry, that has the same one of `titles`, or
    none as the document has none."""
    judgement = reading.judgement
    moved = {number: paths[0] for number, paths in stands.items() if len(paths) == 1 and paths[0] != base.homes[number]}
    left = {_name_left(judgement, base, number, path) for number, path in moved.items()} - set(moved.values())
    fits = {number: [path for path in left & others.keys() if path != base.homes[number]
                     and not judgement.recorded.knows(others[path]) and _title(judgement, path) == titles[number]]
            for number, paths in stands.items() if not paths
            and not {base.homes[number], judgement.entries[number].path}.isdisjoint(moved.values())}
    claimed = Counter(path for paths in fits.values() for path in paths)
    return {number: paths for number, paths in fits.items() if len(paths) == 1 and claimed[paths[0]] == 1}


def _recorded_at(judgement: Judgement, number: int, held: dict[str, str]) -> list[str]:
    """Those of `held`, the files whose text the Ledger recorded for the entry alone, path to blob, that hold the one it
    records now, else all."""
    last = judgement.entries[number].row.blob
    return [path for path, blob in held.items() if blob == last] or list(held)


def _anothers(judgement: Judgement, places: dict[str, int], number: int, path: str, blob: str) -> bool:
    """Whether the file at `path` holds a text recorded for the entry whose place that is by `places`, and not for entry
    `number`."""
    return path in places and judgement.recorded.holds(places[path], blob) and not judgement.recorded.holds(number, blob)


def _title(judgement: Judgement, path: str) -> str:
    with leftout.of(judgement.tree):
        return judgement.recorded.title(judgement.tree.blobs([path])[path], lambda: judgement.tree.read(path), path)


def _bound_elsewhere(judgement: Judgement, base: Base, stands: dict[int, list[str]]) -> dict[int, str]:
    """The home of each active entry whose document it still holds, edited or not (it has none of `stands`), while
    the tree binds the entry to another path or to none: what a line of `base`, or a move, that no `sync` has recorded
    leaves (ADR-5.2)."""
    homes = Counter((home, base.texts.get(number)) for number, home in base.homes.items())
    out = {}
    for number, home in base.homes.items():
        entry = judgement.entries.get(number)
        if entry is not None and entry.row.state == ACTIVE and entry.path != home \
                and homes[home, base.texts.get(number)] == 1 \
                and number not in stands:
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
    return entry is None or entry.state == RELINKED and entry.path not in own \
        and judgement.owner(entry.path) in (None, number)


def _changing(judgement: Judgement, base: Base, moved: dict[int, str], names: dict[int, str]) -> dict[int, str]:
    """The entries of `moved` that may be of a change of names, by the name each left (`names`): one that is absent, or
    holds the document of another of them; or any, where the document took the home or the recorded path of another of
    them. At any other name the entry stays, its file rewritten."""
    present, recorded = judgement.tree.files(judgement.registry.path), base.places

    def left(number: int) -> set[str | None]:
        return {names[number], base.homes[number], recorded.get(number)}

    while True:
        taken, given = Counter(moved.values()), Counter(name for number in moved for name in left(number))
        kept = {number: path for number, path in moved.items()
                if names[number] not in present or taken[names[number]] > (path == names[number])
                or given[path] > (path in left(number))}
        if len(kept) == len(moved):
            return moved
        moved = kept


def _links(judgement: Judgement, base: Base, moved: dict[int, str], names: dict[int, str]) -> dict[int, set[int]]:
    """Each entry of `moved` linked both ways to the entry whose name its document now has: its home, the name its own
    document left (`names`), or the path the tree binds an entry of the default branch to."""
    named: dict[str, set[int]] = {}
    for number, home in base.homes.items():
        named.setdefault(home, set()).add(number)
    for number in moved:
        named.setdefault(names[number], set()).add(number)
    for number, entry in judgement.entries.items():
        if entry.path is not None and number in base.known:
            named.setdefault(entry.path, set()).add(number)
    links: dict[int, set[int]] = {}
    for number, path in moved.items():
        for other in named.get(path, set()) - {number}:
            links.setdefault(number, set()).add(other)
            links.setdefault(other, set()).add(number)
    return links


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
        assert read is not None
        heapq.heappush(waiting, (-committed_at(read[2]), commit, git.parents(read)))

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
