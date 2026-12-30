"""A file name belongs to one Entry (prototype of the study v8-simplify-ledger). A name that an Entry has is never given to
another Entry's document: `check` refuses the file that stands there, and its `next:` gives that file a name of its own.
Whose a document is: the text that the default branch holds for the Entry, else the Ledger's record of texts, else of
titles (`recorded_documents`). Nothing is asked of the order or the number of the names that moved."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property

from ..foundation import leftout
from ..foundation.errors import Blank, Diagnostic, adoption, command, in_next, literal, operand, renaming
from ..foundation.gitio import Git
from . import moves as moving
from .entries import FOLLOWED, PENDING, UNBOUND, EntryState, Judgement, borne_out, judge
from .index import DerivedIndex
from .ledger import ACTIVE, RETIRED, VACATED
from .trees import DEFAULT, CommitTree, WorktreeTree, merge_heads

NEW_NAME = Blank("<a new name>")


def _alone(found: set[int]) -> int | None:
    return next(iter(found)) if len(found) == 1 else None


class Reading:
    """The default branch's commit beside the judged tree: the name of each Entry there, and whose each file is."""

    def __init__(self, git: Git, index: DerivedIndex, judgement: Judgement, coordinate: str):
        self.git, self.index, self.judgement, self.coordinate = git, index, judgement, coordinate
        self.default = CommitTree(git, DEFAULT, coordinate)
        registry = judgement.registry
        self.files = {path: blob for path, blob in self.default.listed(registry.path).items() if registry.is_candidate(path)}
        self.blobs = judgement.tree.blobs(judgement.candidates)
        landed = judge(git, registry, judgement.head, self.default, index).entries
        whole: dict[int, list[str]] = defaultdict(list)
        for path, blob in self.files.items():
            if (owner := judgement.recorded.of_text(blob)) is not None:
                whole[owner].append(path)
        self.names: dict[int, str] = {}
        for row in judgement.head.rows:
            if row.state in VACATED or row.number not in judgement.entries:
                continue
            at = landed[row.number].path if row.number in landed and row.state != RETIRED else None
            if at in self.files and len(whole[row.number]) == 1 and at not in whole[row.number] and row.state == ACTIVE:
                at = whole[row.number][0]  # a new text took the name that its document left
            self.names[row.number] = at if at in self.files else registry.repo_path(row.locator)

    @cached_property
    def _texts(self) -> dict[str, set[int]]:
        out: dict[str, set[int]] = defaultdict(set)
        for number, name in self.names.items():
            if name in self.files:
                out[self.files[name]].add(number)
        return out

    @cached_property
    def _titles(self) -> dict[str, set[int]]:
        out: dict[str, set[int]] = defaultdict(set)
        for blob, numbers in self._texts.items():
            with leftout.of(self.judgement.tree):
                if title := self.judgement.recorded.title(blob):
                    out[title] |= numbers
        return out

    def allows(self, path: str, number: int) -> bool:
        """Whether the file at `path` can be the document of `number`: nothing says that it is another one's, nor that it
        is one of several others'."""
        owner, blob = self.of(path), self.blobs.get(path)
        if owner is not None or blob is None:
            return owner in (None, number)
        if among := self._among(path):
            return number in among
        return not any(number in others and not any(self.names.get(each) == at for each in others)
                       for at in self.blobs if at != path and len(others := self._among(at)) > 1)

    def _among(self, path: str) -> set[int]:
        """The Entries whose text the file at `path` holds."""
        blob = self.blobs.get(path)
        return self._texts.get(blob, set()) | self.judgement.recorded.with_text(blob) if blob else set()

    def of(self, path: str) -> int | None:
        """The one Entry whose document the file at `path` is, None where nothing says one."""
        blob, recorded = self.blobs.get(path), self.judgement.recorded
        if blob is None:
            return None
        said = self.judgement.owner(path)
        if recorded.knows(blob):
            return said
        if blob in self._texts:
            return _alone(self._texts[blob])
        if said is not None:
            return said
        with leftout.of(self.judgement.tree):
            title = recorded.title(blob, lambda: self.judgement.tree.read(path), path)
        return _alone(self._titles.get(title, set())) if title and not recorded.knows_title(title) else None

    @cached_property
    def fork(self) -> str | None:
        beneath = self.judgement.tree.commit
        if beneath is None or beneath == self.coordinate or self.coordinate in merge_heads(self.git):
            return None
        found = self.git.run("merge-base", beneath, self.coordinate)
        base = found.text.strip().split("\n")[0] if found.returncode == 0 else ""
        return base if base and base != self.coordinate else None

    def forked(self, path: str) -> str | None:
        if self.fork is None:
            return None
        return CommitTree(self.git, "commit", self.fork).listed(self.judgement.registry.path).get(path)

    def behind(self, path: str) -> bool:
        """Whether the default branch changed, moved or deleted the file that the fork held at `path`, and the judged tree
        holds it still: the merge answers."""
        held = self.forked(path)
        return held is not None and self.files.get(path) != held


@dataclass(frozen=True)
class ChangedNames:
    judgement: Judgement
    reading: Reading | None = None
    default_ref: str = ""

    @cached_property
    def stands(self) -> dict[int, list[str]]:
        """The files that are each Entry's document, by number."""
        out: dict[int, list[str]] = {}
        for path in self.reading.blobs if self.reading is not None else ():
            number = self.reading.of(path)
            if number is not None:
                out.setdefault(number, []).append(path)
        return out

    @cached_property
    def taken(self) -> dict[int, tuple[str, int]]:
        """Each Entry whose document stands at the name of another one, and not at its own, with that name and that Entry."""
        if self.reading is None:
            return {}
        names = {name: number for number, name in self.reading.names.items()}
        for number, entry in self.judgement.entries.items():
            if entry.path is not None and entry.state != FOLLOWED:
                names.setdefault(entry.path, number)
        out = {}
        for number, paths in self.stands.items():
            if self.reading.names.get(number) in paths:
                continue
            for path in paths:
                if names.get(path, number) != number:
                    out[number] = path, names[path]
        return out

    @cached_property
    def strayed(self) -> dict[int, str]:
        """Each Entry that git follows to the document of another one: no move of it (RUL-13)."""
        if self.reading is None:
            return {}
        return {number: entry.path for number, entry in self.judgement.entries.items()
                if entry.row.state == ACTIVE and entry.state == FOLLOWED
                and self.reading.of(entry.path) not in (None, number)}

    @cached_property
    def misplaced(self) -> dict[int, str]:
        found = {number: path for number, (path, _) in self.taken.items()
                 if self.judgement.entries[number].row.state in (ACTIVE, RETIRED)}
        return dict(sorted({**self.strayed, **found}.items()))

    @property
    def refused(self) -> list[int]:
        return list(self.misplaced)

    @cached_property
    def members(self) -> frozenset[int]:
        return frozenset([*self.misplaced, *(other for _, other in self.taken.values())])

    @cached_property
    def documents(self) -> dict[str, int]:
        return {path: number for number, (path, _) in self.taken.items()}

    @cached_property
    def astray(self) -> frozenset[str]:
        return frozenset(self.strayed.values())

    def left(self, number: int) -> str:
        return self.reading.names.get(number, "")

    @cached_property
    def had(self) -> dict[str, int]:
        """The Entry that has had the name of each unregistered file, which is another document."""
        if self.reading is None or not self.judgement.unregistered:
            return {}
        judgement = self.judgement
        names = {judgement.registry.repo_path(place): number for number, entry in judgement.entries.items()
                 if entry.row.state in (ACTIVE, RETIRED) for place in judgement.recorded.places(number)}
        return {path: names[path] for path in judgement.unregistered if path in names and path not in judgement.earlier_files
                and path not in judgement.stated_pending and self.reading.of(path) != names[path]
                and judgement.entries[names[path]].path not in (None, path)}

    def next_of(self, path: str) -> str | None:
        if path in self.had and path not in self.documents and path not in self.beside:
            return self.asked_next(path, self.renamed(path, chosen=True)) if path in self.asked else self.renamed(path)
        if not self.misplaced:
            return None
        owner = self.documents.get(path)
        lost = self.homeless(path)
        if lost is not None and self.judgement.entries[lost].state == PENDING:
            return None
        return self._next(owner if owner in self.misplaced else next(iter(self.misplaced)))

    def refilled_said(self, path: str) -> str:
        return f"; {self._id(self.had[path])} has had this name" if path in self.had else ""

    def next_for(self, number: int) -> str | None:
        return self._next(number) if number in self.misplaced else None

    def behind(self, number: int) -> bool:
        return number in self.members and any(
            self.reading.behind(path) for owner, (path, other) in self.taken.items() if number in (owner, other))

    def needs(self, number: int, path: str) -> bool:
        return False

    def accepts(self, number: int, path: str) -> bool:
        if number in self.strayed:
            return self.stands.get(number) == [path] and (path in self.judgement.unregistered or path in self.astray)
        entry = self.judgement.entries.get(number)
        return entry is not None and entry.state == FOLLOWED \
            and (entry.path == path or path in self.questioned.get(number, ()))

    def offers(self, number: int, path: str, titles: bool = True) -> bool:
        if self.reading is None:
            return True
        own = self.stands.get(number, [])
        return path not in self.inherited and self.reading.allows(path, number) and (not own or path in own)

    def offers_alone(self, number: int, path: str) -> bool:
        return self.offers(number, path)

    def several(self, path: str, unbound: dict[int, EntryState]) -> list[EntryState]:
        if self.reading is None:
            return list(unbound.values())
        if path in self.inherited:
            return []
        owner = self.reading.of(path)
        return [entry for number, entry in unbound.items()
                if (number == owner if owner is not None else not self.stands.get(number) and self.reading.allows(path, number))]

    @cached_property
    def inherited(self) -> frozenset[str]:
        """The unregistered files that the branch did not create, and that the default branch changed since."""
        if self.reading is None:
            return frozenset()
        asked = [path for path in self.judgement.unregistered if path not in self.judgement.earlier_files]
        return frozenset(path for path in asked if self.reading.behind(path) or self.reading.fork is not None
                         and (owner := self.homeless(path)) is not None and self.judgement.entries[owner].state == PENDING
                         and self.reading.names.get(owner) in self.reading.files)

    def merges(self, number: int) -> bool:
        return any(self.homeless(path) == number for path in self.inherited)

    def unbound_next(self, number: int) -> str | None:
        if not self.judgement.registry.is_file and self.judgement.lines.get(number) in self.judgement.candidates:
            return moving.relink_conflict_next(self._id(number))
        return self.merge_next if self.merges(number) else None

    def homeless(self, path: str) -> int | None:
        if self.reading is None:
            return None
        number = self.reading.of(path)
        entry = self.judgement.entries.get(number)
        return number if entry is not None and entry.row.state == ACTIVE and (entry.path is None or entry.state == PENDING) else None

    def left_before(self, number: int, path: str) -> bool:
        judgement = self.judgement
        row, recorded = judgement.head.row(number), judgement.recorded
        if recorded is None or judgement.registry.repo_path(row.locator) == path \
                or path not in {judgement.registry.repo_path(place) for place in recorded.places(number)}:
            return False
        return not borne_out(self.reading.index, judgement.registry, judgement.tree, recorded, row, path)

    def renamed(self, path: str, chosen: bool = False) -> str:
        tree = self.judgement.tree
        move = renaming(not isinstance(tree, WorktreeTree) or tree.tracked(path), [path, NEW_NAME])
        return f"{'' if chosen else 'give the file a new name: '}{move}"

    @property
    def merge_next(self) -> str:
        return f"git merge {operand(self.default_ref)}"

    @property
    def retaken(self) -> tuple[int, ...]:
        return ()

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
        return blob == self.judgement.recorded.empty or list(self.reading.files.values()).count(blob) > 1

    def _recorded_title(self, path: str) -> bool:
        """Whether the file has a title recorded for an entry, one or more."""
        return self.judgement.recorded.knows_title(_title(self.judgement, path))

    def asked_message(self, path: str) -> str:
        """What the finding of the file at `path`, one of `asked`, says of the entry, for a person who opens both files."""
        entry = self.judgement.entries[self.asked[path]]
        said = self.judgement.recorded.said(entry.row.number, entry.row.blob)
        return (f"the file may be {entry.entry_id}'s document: {f'{entry.entry_id} {said}, and ' if said else ''}"
                f"its file {entry.path} holds another text")

    def asked_next(self, path: str, other: str) -> str:
        """The choice of the file at `path`, one of `asked`; `other`, the `next:` it has where it is not that entry's."""
        return f"{self._if_moved(self.asked[path], path)}; {other if other.startswith('if ') else f'if it is a new document: {other}'}"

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

    @cached_property
    def beside(self) -> dict[str, int]:
        """Each unregistered file that is the document of an Entry whose own file, changed since the default branch, is
        not: which of the two it is, its author alone knows."""
        if self.reading is None:
            return {}
        out = {}
        for path in self.judgement.unregistered:
            number = self.reading.of(path)
            entry = self.judgement.entries.get(number)
            if entry is None or entry.row.state != ACTIVE or entry.path is None or entry.state == PENDING \
                    or path in self.inherited or path in self.judgement.earlier_files or path in self.judgement.stated_pending \
                    or self.reading.of(entry.path) == number:
                continue
            landed = self.reading.files.get(entry.path)
            if landed is None or landed != self.reading.blobs.get(entry.path) or self.reading.files.get(path) == self.reading.blobs[path]:
                out[path] = number
        return out

    @cached_property
    def questioned(self) -> dict[int, frozenset[str]]:
        out: dict[int, set[str]] = {}
        for path, number in self.beside.items():
            out.setdefault(number, {self.judgement.entries[number].path}).add(path)
        return {number: frozenset(paths) for number, paths in out.items()}

    def beside_next(self, path: str) -> str | None:
        if path not in self.beside:
            return None
        number = self.beside[path]
        entry, relink = self.judgement.entries[number], command("tessr relink", [self._id(number), path])
        if self.judgement.lines.get(number, path) != path:
            act = moving.LINE_ELSEWHERE_NEXT
        else:
            act = relink if entry.state == FOLLOWED else \
                f"rename or delete {in_next(entry.path, f'the file that {self._id(number)} is bound to')}, then: {relink}"
        return f"if it is {self._id(number)}, moved: {act}; if it is a new document: {adoption(path)}"

    def bound_said(self, path: str) -> str:
        entry = self.judgement.entries[self.beside[path]]
        return "" if entry.state == FOLLOWED or in_next(entry.path, "") else f"; {entry.entry_id} is bound to {literal(entry.path)}"

    def _id(self, number: int) -> str:
        return self.judgement.registry.entry_id(number)

    def _next(self, number: int) -> str:
        if number not in self.taken:  # git followed it to another's document
            own = self.stands.get(number, [])
            if len(own) == 1 and (own[0] in self.judgement.unregistered or own[0] in self.astray):
                return command("tessr relink", [self._id(number), own[0]])
            return f"put {self._id(number)}'s file back at {in_next(self.left(number), 'its name')}, or end it: tessr retire {self._id(number)}"
        path, other = self.taken[number]
        if self.reading.behind(path):
            return self.merge_next
        if any(each != path for each in self.stands.get(other, [])):  # the name's own document moved too: nothing was rewritten
            return self.renamed(path)
        move = self.renamed(path, chosen=True)
        named = in_next(path, "the file")
        return f"if {named} was renamed: {move}; if its text was written there: give {named} a title of its own"

    def error(self, number: int) -> Diagnostic:
        path = self.misplaced[number]
        if number not in self.taken:
            return Diagnostic("E-ENTRY-UNBOUND", self.left(number) or path,
                              f"{self._id(number)} is unbound in the {self.judgement.tree.label} tree: git follows its file to "
                              f"{path}, another entry's document", f"{self._id(number)}'s document", f"another document at {path}",
                              self._next(number), path=self.left(number) or path)
        other = self._id(self.taken[number][1])
        return Diagnostic("E-ENTRY-NAME", path,
                          f"{path} is the name of {other} and holds the document of {self._id(number)}: a name that an entry "
                          "had is given to no other one", f"the document of {other}, or no file",
                          f"the document of {self._id(number)}", self._next(number), path=path)


def changed_names(git: Git, index: DerivedIndex, judgement: Judgement, coordinate: str | None,
                  default_ref: str) -> ChangedNames:
    registry, head = judgement.registry, judgement.head
    if registry.is_file or head is None or head.projected or judgement.shallow_reason is not None or coordinate is None:
        return ChangedNames(judgement)
    return ChangedNames(judgement, Reading(git, index, judgement, coordinate), default_ref)


__all__ = ["ChangedNames", "Reading", "UNBOUND", "changed_names"]


def _title(judgement: Judgement, path: str) -> str:
    with leftout.of(judgement.tree):
        return judgement.recorded.title(judgement.tree.blobs([path])[path], lambda: judgement.tree.read(path), path)
