"""Where the document of each number that a reset joins stands, and whether it states that number (ADR-13.2, *The rows
rule*). A reset releases a number for good, so the answer rests on the recorded places and on the commit the reset reads,
never on the configuration that named a file: that one may have changed since, or lie where this build reads nothing."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ..config.config import Registry
from ..documents.rows import LOCATOR_MARK
from ..foundation import leftout
from ..foundation.errors import TesseraError
from ..foundation.gitio import Git
from ..registries.entries import SHALLOW, Judgement, history_gap, judge, proven_paths, shallow_error
from ..registries.index import DerivedIndex
from ..registries.ledger import VACATED, LedgerHead, Row, read_head
from ..registries.trees import CommitTree

DIGITS = re.compile("[0-9]+")

Record = tuple[str, Row]
"""A number's row, with the Ledger commit that records it, the head of a joined history."""


def states_number(registry: Registry, locator: str, number: int) -> bool:
    """Whether the place `locator` states `number`: a run of digits of its path under the storage, read as a number, or the
    id that keys its row, under the prefix of `registry` or a former one."""
    if locator.startswith(LOCATOR_MARK):
        return registry.id_number(locator[len(LOCATOR_MARK):]) == number
    return any((run.lstrip("0") or "0") == str(number) for run in DIGITS.findall(locator))


class Standing:
    """The documents of `registry`, read under every prefix the joined histories record, in `tree`, the commit the reset
    reads, None where there is none. `parents` holds the parents of every commit of those histories, and `rows` what each
    of their Ledger commits records."""

    def __init__(self, git: Git, index: DerivedIndex, registry: Registry, tree: CommitTree | None,
                 parents: Mapping[str, tuple[str, ...]], rows: Mapping[str, tuple[Row, ...]]):
        self.git = git
        self.index = index
        self.registry = registry
        self.tree = tree
        self.parents = parents
        self.rows = rows
        self._numbered: dict[str, dict[int, Row]] = {}
        self._reached: dict[str, frozenset[str]] = {}
        self._joints: dict[tuple[str, ...], list[str]] = {}
        self._proven: dict[str, dict[int, str]] = {}
        self._judged: dict[str, Judgement] = {}
        self._heads: dict[str, LedgerHead | None] = {}

    def place_since(self, records: Sequence[Record]) -> str | None:
        """The place of a number given once, which every history of `records` holds the grant of: the one changed since, and
        where two were, the one the tree holds, else the first. None where they share no commit that records it."""
        places = list(dict.fromkeys(row.locator for _, row in records))
        if len(places) == 1:
            return places[0]
        given = self._given_once(records)
        if given is None:
            return None
        changed = [place for place in places if place != given.locator]
        standing = [place for place in changed if self._holds(place)]
        return standing[0] if len(standing) == 1 else changed[0]

    def one_place(self, records: Sequence[Record]) -> str | None:
        """The recorded place of the one document that `records` were given to; None for two documents. A number not given
        once (`place_since`) is one document's where git proves a move from one of its places to the other."""
        since = self.place_since(records)
        if since is not None:
            return since
        places = [row.locator for _, row in records]
        ends = {self._end(commit, row) for commit, row in records}
        if len(ends) > 1:
            return None
        end = ends.pop()
        return end if end in places else places[0]

    def stated_at(self, record: Record) -> str | None:
        """The place of `record` that states its number: the recorded one, else, where the tree holds nothing there, the one
        `check` follows the Entry to; None when neither does."""
        commit, row = record
        if states_number(self.registry, row.locator, row.number):
            return row.locator
        if self.tree is None or self._holds(row.locator):
            return None
        judged = self._judgement(commit)
        if judged is None:
            return None
        entry = judged.entries[row.number]
        if entry.state == SHALLOW:
            raise self._untold(row, judged.shallow_reason)
        if entry.member is None:
            return None
        followed = self.registry.locator(entry.member)
        return followed if states_number(self.registry, followed, row.number) else None

    def _head(self, commit: str) -> LedgerHead | None:
        if commit not in self._heads:
            self._heads[commit] = read_head(self.git, commit)
        return self._heads[commit]

    def _judgement(self, commit: str) -> Judgement | None:
        head = self._head(commit)
        if head is not None and commit not in self._judged:
            self._judged[commit] = judge(self.git, self.registry, head, self.tree, self.index)
        return self._judged.get(commit)

    def _untold(self, row: Row, reason: str) -> TesseraError:
        return TesseraError(shallow_error(self.registry.repo_path(row.locator), self.registry.entry_id(row.number), reason))

    def _holds(self, locator: str) -> bool:
        """Whether the tree holds a document at the recorded place `locator`."""
        registry = self.registry
        if self.tree is None or registry.is_file != locator.startswith(LOCATOR_MARK):
            return False
        if not registry.is_file:
            return registry.repo_path(locator) in self.tree.files(registry.path)
        data = self.tree.read(registry.path)
        with leftout.of(self.tree):
            return data is not None and self.index.rows(data, registry).find(locator[len(LOCATOR_MARK):]) is not None

    def _end(self, commit: str, row: Row) -> str:
        """Where the moves that git proves lead from the place of `row`; that place where the tree holds it, or where none
        does. A `relink` line is no proof here: it names an id, and two documents may hold this one."""
        if self.tree is None or row.state in VACATED or row.locator.startswith(LOCATOR_MARK) or self._holds(row.locator):
            return row.locator
        gap = history_gap(self.git, self.tree.commit, self.registry.horizon)
        if gap is not None:
            raise self._untold(row, gap)
        if commit not in self._proven:
            self._proven[commit] = proven_paths(self.git, self.registry, self.rows[commit], self.tree, self.index)
        moved = self._proven[commit].get(row.number)
        return row.locator if moved is None else self.registry.locator(moved)

    def _given_once(self, records: Sequence[Record]) -> Row | None:
        """The number's row in the newest commit that every head of `records` holds and that records it."""
        number = records[0][1].number
        level = self._joined_at(tuple(commit for commit, _ in records))
        seen = set(level)
        while level:
            for commit in level:
                row = self._recorded(commit).get(number)
                if row is not None:
                    return row
            level = [parent for parent in dict.fromkeys(parent for commit in level for parent in self.parents[commit])
                     if parent not in seen]
            seen.update(level)
        return None

    def _joined_at(self, heads: tuple[str, ...]) -> list[str]:
        """The newest commits that every one of `heads` holds: those no other such commit descends from."""
        if heads not in self._joints:
            shared = frozenset.intersection(*(self._reach(head) for head in heads))
            older = {parent for commit in shared for parent in self.parents[commit]}
            self._joints[heads] = sorted(shared - older)
        return self._joints[heads]

    def _reach(self, head: str) -> frozenset[str]:
        if head not in self._reached:
            reached, waiting = {head}, [head]
            while waiting:
                new = [parent for parent in self.parents[waiting.pop()] if parent not in reached]
                reached.update(new)
                waiting += new
            self._reached[head] = frozenset(reached)
        return self._reached[head]

    def _recorded(self, commit: str) -> dict[int, Row]:
        if commit not in self._numbered:
            self._numbered[commit] = {row.number: row for row in self.rows.get(commit, ())}
        return self._numbered[commit]
