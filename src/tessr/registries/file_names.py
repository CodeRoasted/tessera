"""The file names of the entries of a directory registry in one judged tree (ADR-5.2, *A file name that an Entry has had is
never given to another Entry*): what the record, the Default branch and its history say of each Entry, the judgement that
`whose` makes of it, and the line of each finding. A name is a path below the storage, so a storage that moves keeps them."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from functools import cached_property
from typing import TYPE_CHECKING

from ..config import exclusion
from ..config.config import CANDIDATE_SUFFIX, ROOT, Registry
from ..config.template import NUMBERED, fold_key
from ..documents.rows import LOCATOR_MARK
from ..foundation import leftout
from ..foundation.errors import Diagnostic, adoption, branch_in_next, command, file_in_next, is_utf8, key_in_next, operand
from ..foundation.gitio import Git, remembered
from . import history
from . import moves as moving
from .index import DerivedIndex
from .kept_places import Retitled, says_number_alone, titled_by_template
from .ledger import RETIRED, VACATED, Row
from .recorded_documents import RecordedDocuments
from .trees import DEFAULT, CommitTree, blobs_at, merge_heads, versions_before
from .states import OTHER_KIND
from .whose import Copy, Document, Elsewhere, Entry, Had, Held, May, Merge, Name, NotRead, Told, Tree, Twice, Unread, whose

if TYPE_CHECKING:
    from .entries import Judgement

LANDED_NAMES = "landed-names"
"""The derived index's record of what the Default branch's history says of the names below a storage."""
A_NEW_NAME = "<a new name>"
SAME_COMMIT = ", in the same commit"
DELETE = "delete the line"

Follow = Callable[[Mapping[int, tuple[str, ...]]], Mapping[int, str]]
"""Where git's exact moves have the document of each number in the judged tree, from the first of its paths that the history
holds."""


# -- the names that the Default branch's history tells ---------------------------------------------------------------------

@dataclass(frozen=True)
class Landed:
    """Each path that has held a file, each exact move in the order of the commits, and the path of each `relink` line by the
    id that it names."""

    held: frozenset[str]
    moves: tuple[tuple[str, str], ...]
    lines: Mapping[str, tuple[str, ...]]


def landed(git: Git, index: DerivedIndex, storages: tuple[str, ...], commit: str) -> Landed:
    """What the first-parent history of `commit` says of the names below `storages`. Only the commits since the last record are
    read."""
    return remembered((LANDED_NAMES, git.reader_key, storages, commit), lambda: _landed(git, index, storages, commit))


def _landed(git: Git, index: DerivedIndex, storages: tuple[str, ...], commit: str) -> Landed:
    key = {"storages": list(storages)}
    kept = index.get(LANDED_NAMES, key)
    known = kept is not None and history.first_parent_of(git, kept["tip"], commit)
    held, joined = set(kept["held"] if known else ()), [tuple(each) for each in kept["moves"]] if known else []
    lines = {named: dict.fromkeys(paths) for named, paths in kept["lines"].items()} if known else {}
    if not known or kept["tip"] != commit:
        forms, versions = history.BlobForms(git), []
        since = f"{kept['tip']}..{commit}" if known else commit
        for _, _, step in history.log_steps(git, since, (*storages, moving.MOVES_FILE)):
            versions += [blob for paths in (step.added, step.edited) if (blob := paths.get(moving.MOVES_FILE)) is not None]
            gone, new = ({path: blob for path, blob in paths.items() if path.endswith(CANDIDATE_SUFFIX)}
                         for paths in (step.deleted, step.added))
            held.update(new)
            joined += _joined(gone, new, forms, step.commit)
        for blob, item in git.read_objects(list(dict.fromkeys(versions))).items():
            for _, named, path in moving.parse(item[1]).relink_lines:
                lines.setdefault(named, {})[path] = None
        index.put(LANDED_NAMES, key, {"tip": commit, "held": sorted(held), "moves": [list(each) for each in joined],
                                      "lines": {named: list(paths) for named, paths in sorted(lines.items())}})
    return Landed(frozenset(held), tuple(joined), {named: tuple(paths) for named, paths in lines.items()})


def _joined(gone: dict[str, str], new: dict[str, str], forms: history.BlobForms, commit: str | None) -> list[tuple[str, str]]:
    """The exact moves of one step. Of two alike that both left, git cannot tell which one came."""
    with leftout.older(commit):
        targets = history.follow_targets({path: (path, blob) for path, blob in gone.items()}, new, forms) if gone and new else {}
    onto = list(targets.values())
    return [(path, to) for path, to in targets.items() if to is not None and onto.count(to) == 1]


# -- what is known of each Entry -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Gathering:
    """The record, the Default branch at `default` and the judged tree, read as the values of `whose`. `storages`: the
    declarations that placed the registry, its own first. `whole`: whether this clone holds the history."""

    git: Git
    index: DerivedIndex
    judgement: Judgement
    default: str
    storages: tuple[Registry, ...]
    whole: bool
    follow: Follow

    @property
    def registry(self) -> Registry:
        return self.judgement.registry

    @property
    def recorded(self) -> RecordedDocuments:
        return self.judgement.recorded

    def locator(self, path: str) -> str | None:
        return next((storage.locator(path) for storage in self.storages if storage.contains(path)), None)

    def _located(self, commit: str) -> dict[str, tuple[str, str]]:
        """The path and the blob of each document of `commit`, by its name."""
        tree, out = CommitTree(self.git, DEFAULT, commit), {}
        for storage in reversed(self.storages):
            out.update({storage.locator(path): (path, blob) for path, blob in tree.listed(storage.path).items()
                        if blob is not None and storage.contains(path) and path.endswith(CANDIDATE_SUFFIX)})
        return out

    @cached_property
    def there(self) -> dict[str, tuple[str, str]]:
        return self._located(self.default)

    @cached_property
    def fork(self) -> dict[str, tuple[str, str]] | None:
        """What the commit held where the judged tree left the Default branch, a merge in progress read as made; None where the
        tree holds that branch's commit."""
        tree = self.judgement.tree
        merged = () if tree.kind == "commit" else merge_heads(self.git)
        if tree.commit in (None, self.default) or self.default in merged:
            return None
        base = self.git.merge_base(self.default, tree.commit, *merged)
        return None if base in (None, self.default) else self._located(base)

    @cached_property
    def rows(self) -> dict[int, Row]:
        """The row of each Entry that has a file name."""
        head = self.judgement.head
        return {row.number: row for row in head.rows if row.state not in VACATED and not row.locator.startswith(LOCATOR_MARK)
                and row.number not in self.judgement.elsewhere and row.number not in head.shielded}

    @cached_property
    def history(self) -> Landed:
        if not self.whole:
            return Landed(frozenset(path for path, _ in self.there.values()), (), {})
        return landed(self.git, self.index, tuple(dict.fromkeys(storage.path for storage in self.storages)), self.default)

    # -- the names -------------------------------------------------------------------------------------------------------

    @cached_property
    def _canonical(self) -> dict[str, str]:
        """The name that stands for each of those that a system reads as one: the file's own."""
        return {fold_key(name): name for name in (*self.there, *map(self.registry.locator, self.judgement.tree.files(
            self.registry.path)))}

    def one(self, name: str) -> str:
        return self._canonical.get(fold_key(name), name)

    def _before(self, number: int) -> set[str]:
        """The names that the Ledger recorded for the Entry or a landed line gave it. A path that the Default branch never
        held is no name (ADR-5.2): one that only a branch given up had is free again."""
        said = [path for prefix in self.registry.prefixes for path in self.history.lines.get(f"{prefix}-{number}", ())]
        recorded = [storage.repo_path(place) for storage in self.storages for place in self.recorded.places(number)
                    if not place.startswith(LOCATOR_MARK)]
        return {name for path in (*said, *recorded) if path in self.history.held
                and (name := self.locator(path)) is not None}

    @cached_property
    def _last(self) -> dict[str, int]:
        """The Entry that the Ledger last recorded at each name."""
        return {**{name: number for name, number in self.recorded.last_at.items() if number in self.rows},
                **{row.locator: number for number, row in self.rows.items()}}

    @cached_property
    def names(self) -> dict[int, frozenset[str]]:
        """Each name that each Entry has had. One that an earlier build let pass is the last one's. A move to a file that stands,
        while the Entry is at another, is that of a page written at the name that the Entry had left."""
        joined, _ = self._moved
        now = {number: {row.locator, *([place] if (place := self.places[number]) is not None else [])}
               for number, row in self.rows.items()}
        owner = {**self._last, **{name: number for number, names in now.items() for name in names}}
        out = {}
        for number in self.rows:
            met, ahead = set(), [*now[number], *self._before(number)]
            while ahead:
                name = ahead.pop()
                if name is None or name in met or owner.get(name, number) != number:
                    continue
                met.add(name)
                ahead += [to for to, end in joined.get(name, ()) if self.places[number] in (None, end) or end not in self.there]
            out[number] = frozenset(map(self.one, met))
        return out

    # -- the Default branch ----------------------------------------------------------------------------------------------

    def _anothers(self, number: int, blob: str) -> bool:
        return self.recorded.of_another(number, blob)

    def _own(self, number: int, blob: str) -> bool:
        return self.recorded.holds(number, blob) or self.recorded.has_title(number, self.recorded.title(blob))

    @cached_property
    def _lines_there(self) -> dict[int, str]:
        moves = moving.read(CommitTree(self.git, DEFAULT, self.default), self.registry.declared_form)
        return {number: name for _, entry_id, path in moves.relink_lines
                if (number := self.number(entry_id)) is not None and (name := self.locator(path)) is not None}

    def number(self, entry_id: str) -> int | None:
        return self.registry.id_number(entry_id) if entry_id.startswith(f"{self.registry.prefix}-") else None

    @cached_property
    def places(self) -> dict[int, str | None]:
        """Where the Default branch has each Entry: at its landed line, else where the Ledger records it, or where git's moves
        took it since."""
        return {number: self._place(number, row.locator) for number, row in self.rows.items()}

    @cached_property
    def _moved(self) -> tuple[dict[str, set[tuple[str, str]]], dict[str, str]]:
        """Where each landed move took the file of a name, at once and in the end; and where the first file of each name is in
        the end."""
        joined: dict[str, set[tuple[str, str]]] = {}
        ends: dict[str, str] = {}
        for path, to in reversed(self.history.moves):
            name, next_ = self.locator(path), self.locator(to)
            ends[name] = ends.get(next_, next_)
            joined.setdefault(name, set()).add((next_, ends[name]))
        return joined, ends

    def _place(self, number: int, recorded: str) -> str | None:
        def own(name: str) -> bool:
            return name in self.there and self._own(number, self.there[name][1])

        lined = self._lines_there.get(number)
        known = lined in self.there and lined != recorded and self._last.get(lined, number) == number \
            and not self._anothers(number, self.there[lined][1]) \
            and (lined not in self.recorded.places(number) or own(lined) and not own(recorded))
        start = lined if known else recorded
        if start in self.there and (known or self.there[start][1] == self.rows[number].blob or own(start)):
            return start
        end = self._moved[1].get(start, start)
        if end in self.there and end != start and not self._anothers(number, self.there[end][1]):
            return end
        return start if start in self.there else None

    @cached_property
    def _stood(self) -> dict[int, tuple[str, str]]:
        """The newest version of each Entry on the Default branch, with a commit that holds it. What a refused tree landed at
        its place is none, where the record gives it to another, or gives this one a file of no Entry."""
        reads = self.readable
        loose = [blob for name, (_, blob) in self.there.items() if name not in self.places.values()]
        out = {}
        for number, row in self.rows.items():
            place = self.places[number]
            path, blob = self.there[place] if place is not None else (None, row.blob)
            shown = reads.get(number, blob)
            strange = place is None or blob != row.blob and (self._anothers(number, shown) or not self._own(number, shown) and any(
                self._own(number, other) for other in loose))
            if strange and self.whole and (path := path or self._path_before(row)) is not None:
                found = versions_before(self.git, self.default, path, lambda commit, path=path: blobs_at(
                    self.git, commit, [path]).get(path), lambda _, held, number=number: self._own(number, held))
                blob = next(iter(found), row.blob)
                out[number] = blob, found.get(blob, self.default)
            else:
                out[number] = row.blob if strange else blob, self.default
        return out

    @cached_property
    def readable(self) -> dict[int, str]:
        """The version before it that reads, for each Entry whose file on the Default branch holds a text that a reader fails on
        (ADR-40.2.5); of a merge that kept neither side's, its first parent's."""
        held = {number: self.there[place] for number, place in self.places.items() if place is not None}
        fails = {path: blob for path, blob in held.values() if not self.recorded.reads(blob)} if self.whole else {}
        before = self.recorded.standing(self.default, fails) if fails else {}
        return {number: before[path][0] for number, (path, _) in held.items() if path in before}

    def _path_before(self, row: Row) -> str | None:
        return next((path for storage in self.storages if (path := storage.repo_path(row.locator)) in self.history.held), None)

    def _held(self, blob: str, body: bool) -> Held:
        recorded = self.recorded
        return Document(blob, recorded.body(blob) if body else "", recorded.title(blob)) if recorded.reads(blob) else Unread(blob)

    # -- the values ------------------------------------------------------------------------------------------------------

    def asked(self, lines: Mapping[int, str]) -> FileNames:
        registry, tree, recorded = self.registry, self.judgement.tree, self.recorded
        other = {entry.path for entry in self.judgement.entries.values() if entry.state == OTHER_KIND}
        files = {path: blob for path, blob in tree.files(registry.path).items() if path not in other}
        told = {*(row.locator for row in self.rows.values()), *lines.values()}
        at = {registry.locator(path): path for path in files if registry.follows(path)
              or path.endswith(CANDIDATE_SUFFIX) and registry.contains(path) and registry.locator(path) in told}
        blobs = tree.blobs(list(at.values()))
        text = {name: blobs[path] for name, path in at.items()}
        landed = {*(blob for _, blob in self.there.values()), *(row.blob for row in self.rows.values())}
        here = {blob for _, blob in self.there.values()}
        of = {blob: path for path, blob in blobs.items() if blob not in here}
        with leftout.of(tree):
            recorded.read_titles(of, lambda wanted: dict(zip(wanted, map(
                tree.read_many([of[blob] for blob in wanted]).get, [of[blob] for blob in wanted]))), of)
        recorded.read_titles(landed)
        stood = self._stood

        def ahead(number: int) -> bool:
            name = self.places[number] or self.rows[number].locator
            return self.rows[number].state != RETIRED and (name not in text or text[name] != stood[number][0])
        starts = {number: tuple(path for name in dict.fromkeys([self.places[number], row.locator]) if name is not None
                                for path in dict.fromkeys(storage.repo_path(name) for storage in self.storages))
                  for number, row in self.rows.items() if ahead(number)}
        followed = {number: registry.locator(path) for number, path in (
            {} if self._as_landed(files) else self.follow(starts) if starts else {}).items() if path in files}
        for number, name in followed.items():
            if name not in text:
                at[name] = registry.repo_path(name)
                text[name] = tree.blobs([at[name]])[at[name]]
        followed = {number: name for number, name in followed.items()
                    if self.places[number] is not None or at[name] not in starts[number] or self._own(number, text[name])}
        compared = {number: {name for name in (self.places[number], row.locator, followed.get(number), lines.get(number))
                             if name in text and text[name] != stood[number][0]} for number, row in self.rows.items()}
        bodies = {name for names in compared.values() for name in names}

        def held(name: str) -> Held:
            path, blob = at[name], text[name]
            if blob in landed or not recorded.reads(blob):
                return self._held(blob, name in bodies)
            with leftout.of(tree):
                return Document(blob, recorded.body(blob, lambda: tree.read(path), path) if name in bodies else "",
                                recorded.title(blob, lambda: tree.read(path), path))

        def known(number: int) -> tuple[frozenset[str], frozenset[str]]:
            texts, titles = recorded.of_entry(number, stood[number][0])
            before = self.readable.get(number)
            if before is None or self._anothers(number, before):
                return texts, titles
            return texts | {before}, titles | {recorded.title(before)} - {""}

        blank = self._blank({blob for name, blob in text.items() if name not in self.there or self.there[name][1] != blob})
        entries = {number: Entry(self.names[number], self._one(self.places[number]), self.one(row.locator),
                                 (self.one(followed[number]),) if number in followed else (),
                                 self._held(stood[number][0], bool(compared[number])),
                                 *known(number), row.state == RETIRED)
                   for number, row in self.rows.items()}
        gone = {self.places[number] for number, name in followed.items() if self.places[number] not in text}
        changed = {name for name in {*text, *self.there} - gone if text.get(name) != self.there.get(name, (None, None))[1]}
        values = Tree({name: held(name) for name in text}, {number: self.one(name) for number, name in lines.items()
                                                            if number in entries}, changed, blank)
        values = replace(values, behind=self._behind(entries, values))
        return FileNames(self, entries, values, whose(entries, values), {number: commit for number, (_, commit) in stood.items()})

    def _as_landed(self, files: Iterable[str]) -> bool:
        """Whether no file has moved since the Default branch's commit: no commit since, and no path that it does not hold."""
        return self.judgement.tree.commit == self.default and {path for path in files if path.endswith(CANDIDATE_SUFFIX)} <= {
            path for path, _ in self.there.values()}

    def _blank(self, blobs: set[str]) -> set[str]:
        """Those of `blobs` that say nothing of whose they are: an empty text, or one that the Default branch holds at two paths."""
        known = {blob for blob in blobs if self.recorded.knows(blob)}
        return {self.recorded.empty, *(_twice(blob for blob in CommitTree(self.git, DEFAULT, self.default).listed(ROOT).values()
                                              if blob in known) if known else ())}

    def _one(self, name: str | None) -> str | None:
        return None if name is None else self.one(name)

    def _behind(self, entries: Mapping[int, Entry], tree: Tree) -> frozenset[str]:
        """The files that wait for the merge: at a path that the Default branch changed since the branch left it, or the
        document of an Entry that stood at one."""
        if self.fork is None:
            return frozenset()
        moved = {name for name, (_, blob) in self.fork.items() if self.there.get(name, (None, None))[1] != blob}
        late = [entry for entry in entries.values() if entry.names & moved]
        return frozenset(name for name, held in tree.files.items() if name in moved or any(
            held.text in entry.texts or isinstance(held, Document) and held.title in entry.titles for entry in late))


def _twice(blobs: Iterable[str]) -> set[str]:
    met: set[str] = set()
    return {blob for blob in blobs if blob in met or met.add(blob)}


# -- the lines -------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class FileNames:
    """The judgement of the file names of one tree, and the line of each finding. `stood`: for each Entry, a commit of the
    Default branch that holds its newest version."""

    of: _Gathering
    entries: Mapping[int, Entry]
    tree: Tree
    verdict: Told
    stood: Mapping[int, str]

    @property
    def registry(self) -> Registry:
        return self.of.registry

    def path(self, name: str) -> str:
        return self.registry.repo_path(name)

    def stood_at(self, path: str) -> bool:
        """Whether the Default branch holds a file at the path."""
        return self.of.there.get(self.registry.locator(path), (None,))[0] == path

    def place(self, number: int) -> str | None:
        """The file of the Entry in the judged tree."""
        name = self.verdict.places.get(number)
        return None if name is None else self.path(name)

    def finding(self, path: str) -> object | None:
        """What is asked of the file at `path`; of one that is no candidate and no Entry's place, nothing but whose it is."""
        name = self.registry.locator(path)
        found = self.verdict.files.get(name)
        if isinstance(found, Had) and any(self._kept(number, name) for number in found.entries):
            return None
        if found is None or self.registry.is_candidate(path) or name in self.verdict.places.values():
            return found
        return found if self.registry.follows(path) and isinstance(found, May) and self._own_name(name) is not None else None

    def _kept(self, number: int, name: str) -> bool:
        """Whether the file is the one that a retired Entry left at its recorded place."""
        entry = self.entries[number]
        return entry.retired and name == entry.recorded and (entry.place == name or number in self.by(name))

    def taken(self, number: int) -> bool:
        """Whether the file at the recorded place of a retired Entry is another document."""
        entry = self.entries[number]
        return entry.retired and entry.recorded in self.tree.files and not self._kept(number, entry.recorded)

    @cached_property
    def asked(self) -> tuple[str, ...]:
        """Each file that a line is given for, but for the one that a reader fails on."""
        return tuple(path for name in sorted(self.verdict.files, key=lambda name: name.encode("utf-8", "surrogateescape"))
                     if isinstance(self.finding(path := self.path(name)), (Merge, Name, NotRead, May, Had)))

    def with_line(self, number: int, path: str) -> FileNames:
        """The same tree, once its line gives the file at `path` to the Entry."""
        tree = replace(self.tree, lines={**self.tree.lines, number: self.of.one(self.registry.locator(path))})
        return replace(self, tree=tree, verdict=whose(self.entries, tree))

    @cached_property
    def merged(self) -> Told:
        """What is asked once the branch has merged the Default branch."""
        return whose(self.entries, replace(self.tree, behind=())) if self.tree.behind else self.verdict

    def _id(self, number: int) -> str:
        return self.registry.entry_id(number)

    def _ids(self, numbers: Iterable[int], between: str = " and ") -> str:
        return between.join(map(self._id, sorted(numbers)))

    def _free(self, name: str) -> bool:
        return name not in self.tree.files and not any(name in entry.names for entry in self.entries.values())

    def _own_name(self, name: str) -> str | None:
        """The name that a template of numbers alone gives the one Entry whose document the file at `name` is, where it is
        free; None where its author chooses one."""
        found = self.merged.files.get(name)
        numbers = found.holds if isinstance(found, Name) else found.entries if isinstance(found, May) else ()
        if len(numbers) != 1 or not self.registry.named or titled_by_template(self.registry):
            return None
        number = next(iter(numbers))
        given = self.registry.template.render_text(number, "")
        free = given not in self.tree.files and not any(given in entry.names for other, entry in self.entries.items()
                                                        if other != number)
        return given if free else None

    def _new_name(self, name: str) -> str:
        given = self._own_name(name)
        return A_NEW_NAME if given is None else file_in_next(self.path(given))

    def _relink(self, number: int, path: str) -> str:
        return command("tessr relink", [self._id(number), path])

    def _to_its_file(self, number: int) -> str:
        return f"tessr relink {self._id(number)} <its file>"

    # -- one file --------------------------------------------------------------------------------------------------------

    def code(self, path: str) -> str:
        found = self.merged.files.get(self.registry.locator(path))
        if isinstance(found, Name) or not self.registry.is_candidate(path) and isinstance(found, May):
            return "E-ENTRY-NAME"
        return "E-ENTRY-UNBOUND" if isinstance(found, NotRead) else "E-ENTRY-UNREGISTERED"

    def error(self, path: str, config: str, default_ref: str) -> Diagnostic:
        """The finding on the file at `path`, one of `asked`."""
        name = self.registry.locator(path)
        found, code = self.merged.files[name], self.code(path)
        expected, held = "every candidate an entry", "an unregistered file"
        if isinstance(found, Name):
            message = (f"{path} is the name of {self._ids(found.had)} and holds the document of {self._ids(found.holds, ' or ')}: "
                       "a name that an entry had is given to no other one")
            expected, held = f"the document of {self._ids(found.had)}, or no file", f"the document of {self._ids(found.holds, ' or ')}"
        elif isinstance(found, NotRead):
            message = (f"nothing tells whether the file is {self._id(found.entry)}'s document: the version of "
                       f"{self._id(found.entry)} at {self.stood[found.entry][:12]} was not read")
            expected, held = f"{self._id(found.entry)}'s document, or a line that says where it is", "another text"
        elif isinstance(found, May) and code == "E-ENTRY-NAME":
            message = (f"the file of {self._ids(found.entries)} has a name the template of registry {self.registry.key}, "
                       f"{self.registry.template.source}, does not name")
            expected, held = f"a name {self.registry.template.source} names", name
        elif isinstance(found, May):
            message = f"the file may be {self._ids(found.entries, ' or ')}'s document: {'; '.join(map(self.was, sorted(found.entries)))}"
        else:
            message = (f"the file is a candidate of registry {self.registry.key} and no ledger row resolves to it; "
                       f"{self._ids(found.entries)} {'has' if len(found.entries) == 1 else 'have'} had this name")
        if isinstance(self.verdict.files[name], Merge):
            message = f"{message}; {default_ref} changed it since this branch forked"
        return Diagnostic(code, path, message, expected, held, self.next(path, config, default_ref), path=path)

    def was(self, number: int) -> str:
        """What a person can know the Entry by, and what stands at its place."""
        said, place = self.of.recorded.said(number, self.entries[number].newest.text), self.place(number)
        stands = "its file is gone" if place is None else f"its file {place} holds another text"
        return f"{f'{self._id(number)} {said}, and ' if said else ''}{stands}"

    def next(self, path: str, config: str, default_ref: str) -> str:
        """The `next:` of the file at `path`, one of `asked`: the words of each action that only its author can choose."""
        name, shown = self.registry.locator(path), file_in_next(path)
        found = self.verdict.files[name]
        if isinstance(found, Merge):
            return f"merge {branch_in_next(default_ref)}"
        if not is_utf8(path):
            return "rename the file to a portable name: git mv <file> <portable name>"
        if isinstance(found, Name):
            return (f"if {shown} was renamed: rename it to {self._new_name(name)}; if its text was written there: give it a title "
                    "of its own")
        if isinstance(found, NotRead):
            own = f"tessr relink {self._id(found.entry)} <its file>"
            if found.anothers:
                return (f"if {self._id(found.entry)}'s document is in another file: {own}; if it is in none: put {shown} back as "
                        f"{operand(self.stood[found.entry][:12])} holds it")
            return f"if {shown} is {self._id(found.entry)}'s document: {self._relink(found.entry, path)}; if it is not: {own}"
        if isinstance(found, Had):
            return f"if it is a record of {key_in_next(self.registry.key)}: rename it to {A_NEW_NAME}; if it is not: {self._excluded(path, config)}"
        if self.code(path) == "E-ENTRY-NAME":
            return f"rename {shown} to {self._new_name(name)}"
        stated = self.stated(path)
        if stated is not None:
            return self._relink(stated, path)
        acts = [f"if it is {self._id(number)}: " + (
            f"rename {shown} to {A_NEW_NAME}, then: tessr relink {self._id(number)} {A_NEW_NAME}" if number in found.moved
            else self._relink(number, path)) for number in sorted(found.entries)]
        rename, title = f"rename it to {A_NEW_NAME}", "give it a title of its own"
        new = f"{title}, and {rename}" if found.title and found.name else rename if found.name else f"{title}, then: {adoption(path)}"
        return f"{'; '.join(acts)}; if it is a new document: {new}; {self._no_record(path, config)}"

    def stated(self, path: str) -> int | None:
        """The Entry with no file whose number the name of the file states, where the file is no other Entry's."""
        found, outcome = self.verdict.files.get(self.registry.locator(path)), self.registry.read(self.registry.locator(path))
        alone = isinstance(found, May) and outcome.kind == NUMBERED and found.entries == {outcome.number} \
            and self.verdict.places[outcome.number] is None
        return outcome.number if alone else None

    def copy_next(self, path: str, config: str) -> str | None:
        """The `next:` of a copy of the document of an Entry whose place holds another text under its newest title; None for
        any other file."""
        found = self.verdict.files.get(self.registry.locator(path))
        if not isinstance(found, Copy):
            return None
        return (f"if it is {self._id(found.entry)}, moved: give {file_in_next(self.place(found.entry))} another title, then: tessr "
                f"check; if it is a new document: {adoption(path)}; {self._no_record(path, config)}")

    def _no_record(self, path: str, config: str) -> str:
        return f"if it is no record of {key_in_next(self.registry.key)}: {self._excluded(path, config)}"

    def _excluded(self, path: str, config: str) -> str:
        placed = {self.path(name) for name in self.verdict.places.values() if name is not None}
        standing = {**{member: member in placed for member in self.of.judgement.candidates}, path: False}
        return exclusion.words(config, self.registry.key, [path], standing) + SAME_COMMIT

    # -- one Entry --------------------------------------------------------------------------------------------------------

    def by(self, name: str) -> frozenset[int]:
        """The entries whose document the file is by the record."""
        held = self.tree.files[name]
        return frozenset(number for number, entry in self.entries.items() if held.text in entry.texts
                         or isinstance(held, Document) and held.title in entry.titles)

    @cached_property
    def spoken(self) -> frozenset[int]:
        """The entries that a finding on a file asks about: no notice names one, and no `sync` records a place for it."""
        asked = [found for path in self.asked if not isinstance(found := self.merged.files[self.registry.locator(path)], Had)]
        return frozenset(number for found in asked for number in (
            found.holds if isinstance(found, Name) else found.entries if isinstance(found, May) else [found.entry]))

    def left(self, number: int, path: str) -> bool:
        """Whether the Entry has had the name of `path`, and its document is not there: a line that says so is an old one."""
        name = self.of.one(self.registry.locator(path))
        return number in self.entries and name in self.entries[number].names and (
            name not in self.tree.files or number not in self.by(name))

    def waits(self, path: str) -> bool:
        """Whether the file waits for the merge of the Default branch."""
        return self.registry.locator(path) in self.tree.behind

    def misnamed(self, path: str) -> frozenset[int]:
        """The entries with no file whose document has, at `path`, a name that the template does not give: that line alone speaks."""
        found = self.merged.files[self.registry.locator(path)]
        return found.entries if isinstance(found, May) else frozenset()

    @cached_property
    def landed_there(self) -> frozenset[int]:
        """The entries that the Default branch has where the judged tree has them."""
        return frozenset(number for number, entry in self.entries.items() if entry.place is not None
                         and entry.place == self.verdict.places[number])

    def late(self, number: int) -> bool:
        """Whether the file at the place of the Entry waits for the merge."""
        return isinstance(self.verdict.files.get(self.verdict.places.get(number)), Merge)

    def may_be(self, path: str) -> int | None:
        """The first Entry whose document the file may be; None where its name alone is asked about."""
        found = self.merged.files[self.registry.locator(path)]
        return min(found.entries) if isinstance(found, May) else None

    def offers(self, number: int, path: str) -> bool:
        """Whether nothing says that the file is not the document of the Entry."""
        name = self.registry.locator(path)
        found = self.verdict.files.get(name)
        return number in found.entries - found.moved if isinstance(found, May) else \
            found is None and name in self.tree.files and self.by(name) <= {number}

    def takers(self, locator: str, but: int | None = None) -> list[str]:
        """The id of each Entry that has had the name `locator`, `but` one, where no file need stand."""
        name = self.of.one(locator)
        return [self._id(number) for number, entry in sorted(self.entries.items()) if name in entry.names and number != but]

    def retitled(self) -> list[Retitled]:
        """Each Entry whose document has on the branch a title that is none of the recorded ones, but one that the branch left as it
        had it from the Default branch (ADR-5.2, *A changed title is told*), in number order. An Entry whose place says its number
        alone is the rule of places' (`kept_places.keep`)."""
        fork, recorded, out = self.of.fork or {}, self.of.recorded, []
        for number, entry in sorted(self.entries.items()):
            name = entry.recorded if entry.retired else self.verdict.places[number]
            held = self.tree.files.get(name)
            if name not in self.tree.changed or not isinstance(held, Document) or not isinstance(entry.newest, Document) \
                    or not held.title or held.title in entry.titles or says_number_alone(self.registry, self.of.rows[number]) \
                    or held.title in {recorded.title(fork[before][1]) for before in (name, entry.place) if before in fork}:
                continue
            on_default = entry.place is not None or self.stood[number] != self.of.default
            was = entry.newest.title if on_default else recorded.given_first(number) or entry.newest.title
            if was:
                out.append(Retitled(self.registry, number, self.path(name), was, held.title, on_default, False))
        return out

    def relink_error(self, number: int, path: str, config: str, default_ref: str) -> Diagnostic | None:
        """Why `tessr relink` refuses the file at `path`, one of the tree, for the Entry: the line of that file, or what its
        author alone can know; None where the line would say where the Entry is."""
        name, shown, entry_id = self.of.one(self.registry.locator(path)), file_in_next(path), self._id(number)
        bound = self.of.judgement.owner_of(path)
        found, here = self.verdict.files.get(name), self.verdict.places.get(number)
        owners = [other for other, place in self.verdict.places.items() if place == name and other != number
                  and (place in (self.entries[other].place, self.entries[other].recorded, self.tree.lines.get(other)))]
        had = [other for other, entry in self.entries.items() if other != number and name in entry.names]
        aside = f"rename {shown} to {A_NEW_NAME}, then: tessr relink {entry_id} {A_NEW_NAME}"

        def target(held: str, then: str) -> Diagnostic:
            return Diagnostic("E-RELINK-TARGET", path, f"the target cannot become {entry_id}", f"{entry_id}'s own document", held, then)
        said = self.next(path, config, default_ref) if path in self.asked and self.code(path) != "E-ENTRY-UNBOUND" else None
        if name in self.tree.behind:
            return target(f"a file {default_ref} changed since this branch forked", f"merge {branch_in_next(default_ref)}")
        if bound is not None and bound.row.number != number and (bound.state == RETIRED or self.verdict.places[bound.row.number] == name):
            return target(f"a file of {bound.entry_id} ({bound.state})", said or aside)
        if had:
            return target(f"a name that {self._ids(had)} {'has' if len(had) == 1 else 'have'} had", said or aside)
        by = self.by(name)
        if by and number not in by and (here is not None or self.tree.files[name].text not in self.tree.blank):
            return target(f"the document of {self._ids(by, ' or ')}", said or f"tessr relink {entry_id} <its file>")
        if owners:
            return target(f"a file of {self._ids(owners)}", f"tessr relink {entry_id} <its file>")
        if number not in self.entries:
            return None
        newest = here is not None and here not in (None, name) and self._settled(number, here)
        asked = isinstance(found, May) and number in found.entries or number in by and not newest or any(
            isinstance(each, NotRead) and each.entry == number for each in self.verdict.files.values())
        if name in self.entries[number].names and self.with_line(number, path).verdict.places[number] != name:
            return target(f"a place that {entry_id} had before", aside)
        if here is not None and not asked:
            asked = self._untold(here) and self._untold(name) or any(self.of.follow({number: (self.path(each),)}).get(number) == path for each in self.entries[number].names)
        followed = here == name and here not in (self.entries[number].place, self.entries[number].recorded)
        if here is not None and not asked and not followed:
            return Diagnostic("E-RELINK-STATE", entry_id, "an entry that has a file is relinked where a finding asks for it",
                              "an entry with no file, or one that a finding asks about", f"{entry_id} at {self.path(here)}",
                              f"relink an entry whose file is gone, or that is pending; to see its state: tessr resolve {entry_id}"
                              if newest or here == name else
                              f"if {file_in_next(self.path(here))} is not {entry_id}'s document: take it out of "
                              f"{file_in_next(self.registry.path)}, then: {self._relink(number, path)}")
        return None

    def _untold(self, name: str) -> bool:
        """Whether nothing but its author's word says whose the file is: it has no title, and the record gives its text to none."""
        held = self.tree.files[name]
        return isinstance(held, Document) and not held.title and not self.by(name)

    def _settled(self, number: int, name: str) -> bool:
        held, newest = self.tree.files[name], self.entries[number].newest
        return held.text == newest.text or isinstance(held, Document) and isinstance(newest, Document) and (
            bool(held.title) and held.title == newest.title or bool(held.body) and held.body == newest.body)

    # -- one line of the moves file, one Entry with no file --------------------------------------------------------------

    def line_next(self, number: int) -> str | None:
        """What is asked of the line of the Entry; None where it binds, or is an old line, or its file has the finding."""
        found, name = self.verdict.lines.get(number), self.tree.lines.get(number)
        if found is None:
            return None
        path = file_in_next(self.path(name))
        if isinstance(found, Twice):
            return f"keep the line of the entry whose document {path} is, and delete the other"
        if isinstance(found, Elsewhere) and found.name:
            return (f"if {path} is {self._id(number)}'s document: rename it to {A_NEW_NAME}, then: tessr relink {self._id(number)} "
                    f"{A_NEW_NAME}; if it is not: {DELETE}")
        return moving.MOVES_NEXT

    def old(self, number: int) -> bool:
        """Whether the line of the Entry names a place that it had, and counts for nothing."""
        name, entry = self.tree.lines.get(number), self.entries[number]
        return name in entry.names and name != entry.recorded and (entry.retired or self.verdict.places[number] != name) \
            and not isinstance(self.verdict.lines.get(number), Twice)

    def restore(self, number: int) -> str | None:
        """What puts back the document of an Entry with no file, where the Default branch holds another's at its place."""
        entry = self.entries.get(number)
        name = None if entry is None else entry.place
        if name is None or self.of.there.get(name, (None, None))[1] == entry.newest.text or self.stood[number] == self.of.default:
            return None
        return f"to restore it: put {file_in_next(self.path(name))} back as {operand(self.stood[number][:12])} holds it; if it is in another file: " \
               f"{self._to_its_file(number)}"


def gather(git: Git, index: DerivedIndex, judgement: Judgement, default: str, storages: Iterable[Registry], follow: Follow,
           lines: Mapping[int, str], whole: bool) -> FileNames:
    """The judgement of the file names of `judgement`'s tree, each path of `lines` the one of its Entry's `relink` line, against
    the Default branch's commit `default`. `whole`: whether this clone holds the history."""
    with leftout.beside():
        return _Gathering(git, index, judgement, default, tuple(storages), whole, follow).asked(
            {number: judgement.registry.locator(path) for number, path in lines.items()})
