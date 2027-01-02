"""The candidates with no number (ADR-8.2): each one that the change adds is refused, every other is told, and each line asks
whether the document is a record, and names both ways out (ADR-26.2.24.7)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Any

from ..config import exclusion, judging
from ..config.config import Compared, DesiredState, Registry
from ..config.template import NOT_NUMBERED
from ..documents.rows import HEADING
from ..foundation import deal, toml
from ..foundation.errors import ASKS_OF_ALL, ASKS_OF_ONE, Diagnostic, adoption, file_in_next, in_next, key_in_next
from ..foundation.gitio import Git
from ..foundation.landing import after_fetch
from ..registries.adoption import served, storage_changes, unread_next
from ..registries.entries import Judgement
from ..registries.file_names import SAME_COMMIT
from ..registries.index import DerivedIndex
from ..registries.trees import CommitTree, Tree

NAMED_AT_MOST = 3
"""The most files that one adoption names: more are named by their folder."""

BESIDE_UNBOUND = ("if it is that entry: ", "if it is one of the unbound entries ")
"""How the choice of a file beside the unbound Entries of its Registry begins (ADR-26.2.24.7)."""


@dataclass(frozen=True)
class Unnumbered:
    """A candidate with no number, and no claim on one: where a finding on it stands, whether the change adds it, and the
    finding that says so."""

    member: str
    location: str
    refused: bool
    error: Diagnostic


def states_no_number(registry: Registry, judgement: Judgement, member: str) -> bool:
    """Whether the document `member` states no number, its name one that the template takes or passes over."""
    if registry.is_file:
        return judgement.rows.find(registry.locator(member)[1:]).number is None
    return registry.read(registry.locator(member)).kind == NOT_NUMBERED


def asked_of(registry: Registry, judgement: Judgement, member: str, error: Diagnostic) -> bool:
    """Whether `error`, the finding on the candidate `member`, leaves open that it is no record: it states no number, and
    nothing but an unbound Entry of its Registry says whose document it may be (ADR-26.2.24.7)."""
    return states_no_number(registry, judgement, member) and member not in judgement.moved_files \
        and member not in judgement.seconds \
        and (error.next == adoption(member) or error.next.startswith(BESIDE_UNBOUND))


def stood_before(git: Git, index: DerivedIndex, tree: Tree, compared: Compared | None) -> Callable[[Registry, str], bool]:
    """Whether a member of a Registry stood at the commit where the judged tree left the Default branch: a file by its path,
    a row by its key. Every one stood in a tree that is the Default branch's."""
    if compared is None or compared.commit is None or tree.kind == "commit" and tree.commit == compared.commit:
        return lambda registry, member: True
    base = CommitTree(git, "base", compared.commit)

    def stood(registry: Registry, member: str) -> bool:
        if not registry.is_file:
            return member in base.files(registry.path)
        before = compared.state.registries.get(registry.key) if compared.state is not None else None
        if before is None or not before.is_file:
            return False
        rows = index.rows(base.read(before.path) or b"", before)
        return rows.find(registry.locator(member)[1:]) is not None
    return stood


def added(state: DesiredState, compared: Compared | None, registry: Registry, member: str, stood: bool) -> bool:
    """Whether the change adds the candidate `member` (`judging.unnumbered`)."""
    if compared is None or not compared.own:
        return False
    if not registry.is_file:
        return judging.unnumbered(state, compared.state, member, stood).get(registry.key, False)
    before = compared.state.registries.get(registry.key) if compared.state is not None else None
    return not stood and before is not None and before.is_file


@dataclass(frozen=True)
class Asking:
    """What the lines of the candidates of `judgement`, one Registry's, say under the configuration `state`: `landed` is that of
    the Default branch, None where nothing reads it."""

    state: DesiredState
    landed: DesiredState | None
    judgement: Judgement

    @property
    def registry(self) -> Registry:
        return self.judgement.registry

    @property
    def record(self) -> str:
        return f"of {key_in_next(self.registry.key)}"

    @cached_property
    def standing(self) -> dict[str, bool]:
        """Each document that the Registry reads, with whether it is an Entry's, final or Provisional."""
        registry, entries = self.registry, self.judgement.entries.values()
        drafts = [] if registry.is_file else [member for member in self.judgement.tree.files(registry.path)
                                              if registry.contains(member) and registry.draft_of(member) is not None]
        return {**dict.fromkeys(self.judgement.candidates, False), **dict.fromkeys(drafts, True),
                **{entry.path: True for entry in entries if entry.resolves and entry.path}}

    @cached_property
    def moves(self) -> bool:
        """Whether the Default branch declares no such Registry, or places it otherwise (`storage_changes`)."""
        if self.landed is None or self.registry.key not in self.landed.registries:
            return True
        return self.landed is not self.state and bool(storage_changes(
            toml.loads(self.landed.text), toml.loads(self.state.text), [self.registry.key]))

    def excluded(self, members: Sequence[str]) -> str:
        rows = self.registry.rows
        if not self.registry.is_file:
            return exclusion.words(self.state.text, self.registry.key, list(members), self.standing)
        if rows.on == HEADING:
            return f"write it with no level {rows.level} heading"
        return f"move it to a table without the column {in_next(rows.column, 'that the declaration names', quotes=True)}"

    def waits(self, members: Sequence[str], refused: bool) -> str:
        """What the adoption of `members` waits for while the Default branch does not declare the storage that takes them
        (`E-ADOPT-CONFIG`, ADR-26.2.21), empty where it can run now."""
        if not self.moves and all(served(self.landed.registries[self.registry.key], self.registry, member) for member in members):
            return ""
        if not refused:
            return "once this has landed"
        named = in_next(members[0], "the row named above") if self.registry.is_file else file_in_next(members[0])
        them, back = (named, "it") if len(members) == 1 else ("them", "them")
        return f"land the change of registries.{key_in_next(self.registry.key)}.storage without {them}, then add {back} back"

    def adopted(self, members: Sequence[str], refused: bool) -> tuple[str, str]:
        """What stands between the condition and the adoption of `members`, which is what it waits for, and that adoption."""
        plan = adoption(*members) if len(members) <= NAMED_AT_MOST else adoption(self.registry.path)
        waits = self.waits(members, refused)
        return (f", {waits}", after_fetch(self.state.remote, plan) if refused else plan) if waits else ("", plan)

    def refusal(self, error: Diagnostic, member: str) -> Diagnostic:
        """`error`, the finding on `member`, which asks no question, each of its lines as `waiting` writes it."""
        after = error.after_fetch
        return replace(error, next=self.waiting(error.next, member, True), after_fetch=after and replace(
            after, built_next=self.waiting(after.built_next, member, True), next=self.waiting(after.next, member, True)))

    def waiting(self, line: str, member: str, refused: bool) -> str:
        """`line`, the `next:` of the finding on `member`, where it ends with its adoption, with what that one waits for."""
        plan = adoption(member)
        waits = self.waits([member], refused)
        if not waits or not line.endswith(plan):
            return line
        then = after_fetch(self.state.remote, plan) if refused else plan
        if line == plan:
            return f"{waits}: {then}"
        if not line.endswith(f": {plan}"):
            return f"{waits}: {line}"
        return f"{line.removesuffix(f': {plan}')}, {waits}: {then}"

    def one(self, item: Unnumbered) -> str:
        """The question of one file: the choice that its finding already asks, with the exclusion, or the adoption or it."""
        same = SAME_COMMIT if item.refused and not self.registry.is_file else ""
        if self.registry.unread(item.member) is not None:
            return self.waiting(unread_next(self.registry, self.state.text, item.member, same=same), item.member, item.refused)
        if item.error.next != adoption(item.member):
            return f"{self.waiting(item.error.next, item.member, item.refused)}; if it is no record {self.record}: " \
                   f"{self.excluded([item.member])}{same}"
        waits, plan = self.adopted([item.member], item.refused)
        return f"{ASKS_OF_ONE}{key_in_next(self.registry.key)}{waits}: {plan}; if it is not: {self.excluded([item.member])}{same}"

    def all(self, items: Sequence[Unnumbered]) -> str:
        members, refused = [item.member for item in items], items[0].refused
        same = SAME_COMMIT if refused and not self.registry.is_file else ""
        waits, plan = self.adopted(members, refused)
        return (f"{ASKS_OF_ALL}{key_in_next(self.registry.key)}{waits}: {plan}; if none is: {self.excluded(members)}{same}; "
                "if some are: adopt those by name, and exclude the others")

    def lines(self, items: Sequence[Unnumbered]) -> dict[str, str]:
        """The line of each of `items`, all refused or all told, by its location: of several that ask the same question, the
        last asks it of all of them."""
        said = {item.location: self.one(item) for item in items}
        together = [item for item in items if said[item.location].startswith(ASKS_OF_ONE)]
        return {**said, together[-1].location: self.all(together)} if len(together) > 1 else said

    @deal.ensure(lambda _: {error.location for error in _.result[0]} | {item["path"] for item in _.result[1]}
                 == {item.location for item in _.asking}, message="each file is refused or told")
    def questions(self, asking: Sequence[Unnumbered]) -> tuple[list[Diagnostic], list[dict[str, Any]]]:
        """The findings on those of `asking`, the candidates with no number, that the change adds, and what is told of the
        others, as `--json` lists it."""
        refused = self.lines([item for item in asking if item.refused])
        told = self.lines([item for item in asking if not item.refused])
        return ([replace(item.error, next=refused[item.location]) for item in asking if item.refused],
                [{"registry": self.registry.key, "path": item.location, "next": told[item.location]}
                 for item in asking if not item.refused])
