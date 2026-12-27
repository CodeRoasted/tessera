"""Whose the lines of a Ledger's `map` are (ADR-2.2, RUL-153 point 5): one Provisional id can name two documents, so a
line is a judged tree's draft's only where its number was given under the title or the place that the draft has, or had
in an earlier state of the line that states it."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace

from ..config.config import DesiredState, Registry
from ..foundation import leftout
from ..foundation.gitio import Git, Pathspec
from . import converge, drafts, ledger
from . import moves as movesfile
from .entries import judge
from .index import DerivedIndex
from .ledger import DraftState, GrantedUnder, LedgerHead, title_line
from .shown import History
from .trees import DEFAULT, CommitTree, Tree

Stated = Callable[[bytes], list[str]]
"""The titles or the places that a version of a file states under one Provisional id."""


@dataclass(frozen=True)
class _Statement:
    """A draft of the judged tree whose Provisional id the `map` holds: the file whose line states it, how a version of
    that file reads, and the title or, for a drafted adoption or name (`member`), the place the line has now."""

    entry_id: str
    member: str | None
    path: str
    now: str
    read: Stated


def with_drafts(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None], tree: Tree
                ) -> dict[str, LedgerHead | None]:
    """`heads` as `tree` reads their `map` (`LedgerHead.stated`). A tree that states no draft of an id that a `map` holds
    starts no git process here."""
    held = {key: {state.as_declared(draft) for draft, _ in head.giving} for key, head in heads.items()
            if head is not None and head.giving}
    if not held:
        return heads
    statements = _statements(index, state, tree, held)
    versions = _Versions(git, tree)
    out = dict(heads)
    for key, found in statements.items():
        judge = _Judge(git, index, state, state.registries.get(key), heads[key], versions, {item.entry_id for item in found})
        out[key] = replace(heads[key], stated=tuple(DraftState(item.entry_id, item.member, *judge.number_of(item))
                                                    for item in found))
    return out


def _statements(index: DerivedIndex, state: DesiredState, tree: Tree, held: dict[str, set[str]]
                ) -> dict[str, list[_Statement]]:
    """The drafts and the drafted names of `tree` whose Provisional id its Ledger's `map` holds (`held`), by Registry."""
    out: dict[str, list[_Statement]] = {}
    for draft in drafts.stated(state, tree, index.rows):
        registry, entry_id = draft.registry, draft.entry_id
        if entry_id not in held.get(registry.key, ()):
            continue
        if draft.member is not None:
            statement = _lined(state, entry_id, draft.member, registry.locator)
        elif registry.is_file:
            statement = _Statement(entry_id, None, registry.path, draft.title or "",
                                   lambda data, registry=registry, entry_id=entry_id: [
                                       title for row in index.rows(data, registry).rows
                                       if (found := drafts.row_draft(registry, row)) is not None
                                       for written, title in [found] if registry.declared_form(written) == entry_id])
        else:
            def read(data: bytes, written: str = draft.written) -> list[str]:
                title = drafts.file_title(written, data)
                return [] if title is None else [title]

            statement = _Statement(entry_id, None, draft.path, next(iter(read(tree.read(draft.path) or b"")), ""), read)
        out.setdefault(registry.key, []).append(statement)
    if state.names is not None and state.names.key in held:
        out.setdefault(state.names.key, []).extend(
            _lined(state, entry_id, member, str) for _, entry_id, member in movesfile.read(tree, state.as_declared).named_drafts
            if entry_id in held[state.names.key] and state.names.declares_in(member.partition("#")[0]))
    return {key: found for key, found in out.items() if found}


def _lined(state: DesiredState, entry_id: str, member: str, locator: Callable[[str], str]) -> _Statement:
    """The statement of the `draft` line that names `member`, a place as the Ledger's rows write it by `locator`."""
    def read(data: bytes) -> list[str]:
        lines = movesfile.parse(data).reading(state.as_declared).named_drafts
        return [locator(named) for _, drafted, named in lines if drafted == entry_id]

    return _Statement(entry_id, member, movesfile.MOVES_FILE, locator(member), read)


class _Judge:
    """What gives the drafts `ids` of one Registry their numbers: the `map` of its Ledger at `head`, how each number was
    given (`ledger.granted_under`, one walk for them all), and the documents of the default branch that state one."""

    def __init__(self, git: Git, index: DerivedIndex, state: DesiredState, registry: Registry | None, head: LedgerHead,
                 versions: "_Versions", ids: set[str]) -> None:
        self.git, self.index, self.state, self.registry, self.versions = git, index, state, registry, versions
        self.head = head
        self._records: tuple[int, list[str]] | None = None
        self.finals: dict[str, list[tuple[str, int]]] = {}
        for draft, final in head.giving:
            if state.as_declared(draft) in ids:
                self.finals.setdefault(state.as_declared(draft), []).append(
                    (state.as_declared(final), int(final.rpartition("-")[2])))
        self.under = ledger.granted_under(git, head.commit, {number for found in self.finals.values() for _, number in found})
        self._landed: dict[int, tuple[str, ...]] | None = None

    def number_of(self, statement: _Statement) -> tuple[str | None, tuple[int, ...], tuple[str, ...]]:
        """The final id the `map` gives the draft of `statement`, None where each line of its id is another document's: the
        line whose number was given under its title or place now, else under the newest earlier one that matches. Then the
        numbers it was given that another document had (`_taken`), which it does not keep, and the deleted heads this clone
        lacks to tell so of the number it is read to keep."""
        taken: list[int] = []
        for value in self.versions.values(statement):
            for final, number in self.finals[statement.entry_id]:
                given = self.under.get(number)
                own = [one for one in given or () if self._same(statement, value, one) and not self._landed_elsewhere(number, one)]
                judged = [self._taken(number, one) for one in own]
                if given is None or False in judged:
                    return final, tuple(taken), ()
                if None in judged:
                    held = ledger.held_heads(self.git, self._records[1])
                    return final, tuple(taken), tuple(head for head in self._records[1] if head not in held)
                taken += [number] if own and number not in taken else []
        return None, tuple(taken), ()

    def _taken(self, number: int, given: GrantedUnder) -> bool | None:
        """Whether a floor or the clear's witness holds `number` though no Ledger that either lists as deleted gave it as
        `given` did: another document had it, and the commit that releases this grant never landed (ADR-2.2, *Until that
        release lands*). Not where the default branch states it, which `_landed_elsewhere` found in this very document. None
        where this clone lacks one of those ledgers, and no other holds that commit: nothing is known of it."""
        if self.registry is None or self._landed and number in self._landed:
            return False
        if self._records is None:
            self._records = converge.records(self.git, self.state, self.registry)
        counter, deleted = self._records
        if number > counter:
            return False
        held = ledger.held_heads(self.git, deleted)
        if any(ledger.descends(self.git, head, given.commit) for head in held):
            return False
        return True if len(held) == len(deleted) else None

    @staticmethod
    def _same(statement: _Statement, value: str, given: GrantedUnder) -> bool:
        if statement.member is None:
            return given.title is not None and title_line(value) == title_line(given.title)
        return given.title is None and value == given.place

    def _landed_elsewhere(self, number: int, given: GrantedUnder) -> bool:
        """Whether the default branch states `number` in another document than the one `given` gave it to: at another place,
        unless that document landed and is the one there now (`_moved_to`), or, for a mint, at that place in a document that
        never had its title."""
        if self.registry is None or self.state.coordinate is None:
            return False
        if self._landed is None:
            self._landed = converge.stated_at(self.git, self.index, self.registry, self.state.coordinate)
        places = self._landed.get(number, ())
        if not places or given.place is None:
            return bool(places)
        if given.place in places and given.title is None:
            return False
        had = any(given.title is None or title_line(given.title) in map(title_line, self._titles(number, *version))
                  for version in self.versions.contents(self.state.coordinate, self._file(given.place)))
        return not had or given.place not in places and not self._moved_to(number, given.place).intersection(places)

    def _moved_to(self, number: int, place: str) -> set[str]:
        """Where the document that landed at `place` as `number` is now: the place the Ledger records, and the one the default
        branch's tree binds it to from there, by a `relink` line that landed or by the exact moves git proves (ADR-5.2)."""
        row = self.head.row(number)
        if row is None:
            return set()
        entry = judge(self.git, self.registry, replace(self.head, rows=tuple(
            replace(row, locator=place) if row.number == number else row for row in self.head.rows)),
            CommitTree(self.git, DEFAULT, self.state.coordinate), self.index).entries.get(number)
        return {row.locator, *([self.registry.locator(entry.member)] if entry is not None and entry.member is not None else [])}

    def _file(self, place: str) -> str:
        return self.registry.path if self.registry.is_file else self.registry.repo_path(place)

    def _titles(self, number: int, commit: str, data: bytes) -> list[str]:
        """The titles a version of the file that states `number`, that of `commit`, gives it."""
        if self.registry.is_file:
            with leftout.older(commit):
                return [row.title for row in self.index.rows(data, self.registry).rows if row.number == number]
        titles = (drafts.file_title(f"{prefix}-{number}", data) for prefix in self.registry.prefixes)
        return [title for title in titles if title is not None]


class _Versions:
    """The versions of files that commits hold, each read once: beneath the judged `tree`, or down from a commit."""

    def __init__(self, git: Git, tree: Tree) -> None:
        self.git, self.tree = git, tree
        self._links: dict[str, tuple[tuple[str, ...], dict[str, tuple[str, ...]]]] = {}
        self._read: dict[tuple[str, str], bytes | None] = {}

    def contents(self, tip: str, path: str) -> Iterator[tuple[str, bytes]]:
        """The version of the file at `path` that `tip` holds, then each earlier one, the newest first, each with its
        commit."""
        yield from ((commit, data) for commit, data in self._held([tip], path).items() if data is not None)
        for commit in self._listed(tip, path):
            yield from ((commit, data) for commit, data in self._held([commit], path).items() if data is not None)

    def values(self, statement: _Statement) -> Iterator[str]:
        """The title or the place of `statement`'s line, now and then in each earlier state, followed back from `HEAD`, and
        from each side of a merge in progress: at each commit that touches its file, to the first parent that holds the line
        as it stands, else to the first that holds a line of its id. A line that stands beside it under that id is another
        draft's."""
        now, beside = statement.now, []
        yield now
        following, parents = self._history(statement.path)
        while following:
            held = self._held(following, statement.path)
            stated = []
            for commit in following:
                if held[commit] is not None:
                    with leftout.older(commit):
                        stated.append((commit, statement.read(held[commit])))
            at = next((commit for commit, values in stated if now in values), None)
            if at is None:
                at, now = next(((commit, value) for commit, values in stated for value in values if value not in beside),
                               (None, now))
                if at is None:
                    return
                yield now
            beside = [value for value in dict(stated)[at] if value != now]
            following = parents[at]

    def _history(self, path: str) -> tuple[tuple[str, ...], dict[str, tuple[str, ...]]]:
        """The commits beneath the judged tree that touch `path`, and every merge: where each side of it begins, and the
        parents of each among them."""
        if path not in self._links:
            starts: list[str] = []
            parents: dict[str, tuple[str, ...]] = {}
            for tip in History.of(self.git, self.tree, linear=False).tips:
                listed = [line.split(" ") for line in self._listed(tip, path, "--full-history", "--topo-order", "--parents")]
                starts += [listed[0][0]] if listed else []
                parents.update((commit, tuple(above)) for commit, *above in listed)
            self._links[path] = tuple(starts), parents
        return self._links[path]

    def _listed(self, tip: str, path: str, *options: str) -> list[str]:
        return self.git.check("rev-list", *options, tip, "--", Pathspec(f":(literal){path}")).text.splitlines()

    def _held(self, commits: Iterable[str], path: str) -> dict[str, bytes | None]:
        missing = [commit for commit in commits if (commit, path) not in self._read]
        found = self.git.read_paths([f"{commit}:{path}" for commit in missing]) if missing else {}
        self._read.update(((commit, path), found[f"{commit}:{path}"]) for commit in missing)
        return {commit: self._read[commit, path] for commit in commits}
