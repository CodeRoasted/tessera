"""The candidates with no number (ADR-8.2): each one that the change adds is refused, every other is told, and each line asks
whether the document is a record, and names both ways out (ADR-26.2.24.7)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from ..config import exclusion, judging
from ..config.config import Compared, DesiredState, Registry
from ..config.template import NOT_NUMBERED
from ..documents.rows import HEADING
from ..foundation import deal, toml
from ..foundation.errors import ASKS_OF_ALL, ASKS_OF_ONE, Diagnostic, adoption, file_in_next, in_next, key_in_next
from ..foundation.gitio import Git
from ..foundation.landing import after_fetch
from ..registries.adoption import storage_changes, unread_next
from ..registries.entries import Judgement
from ..registries.index import DerivedIndex
from ..registries.trees import CommitTree, Tree

NAMED_AT_MOST = 3
"""The most files that one adoption names: more are named by their folder."""
SAME_COMMIT = ", in the same commit"
OF_THE_UNBOUND, OF_SEVERAL_UNBOUND = "if it is that entry: ", "if it is one of the unbound entries "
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
        and (error.next == adoption(member) or error.next.startswith((OF_THE_UNBOUND, OF_SEVERAL_UNBOUND)))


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
class _Asking:
    """What the lines of one Registry's files say: `text` its configuration, `standing` each document that it reads with
    whether it is an Entry's, final or Provisional, `landed` the Registry as the Default branch declares it, None where it
    declares none, and `moves` whether what the Default branch says of its storage keeps an adoption waiting
    (`storage_changes`)."""

    registry: Registry
    text: str
    standing: dict[str, bool]
    landed: Registry | None
    moves: bool
    remote: str

    @property
    def record(self) -> str:
        return f"of {key_in_next(self.registry.key)}"

    def excluded(self, members: Sequence[str]) -> str:
        rows = self.registry.rows
        if not self.registry.is_file:
            return exclusion.words(self.text, self.registry.key, list(members), self.standing)
        if rows.on == HEADING:
            return f"write it with no level {rows.level} heading"
        return f"move it to a table without the column {in_next(rows.column, 'that the declaration names', quotes=True)}"

    def adopted(self, members: Sequence[str], refused: bool) -> tuple[str, str]:
        """What stands between "a record" and the adoption, and the adoption of `members`: what it waits for."""
        plan = adoption(*members) if len(members) <= NAMED_AT_MOST else adoption(self.registry.path)
        if refused and self.moves:
            it = file_in_next(members[0]) if len(members) == 1 else "them"
            back = "it" if len(members) == 1 else "them"
            return f", land the change of registries.{key_in_next(self.registry.key)}.storage without {it}, then add {back} back", \
                after_fetch(self.remote, plan)
        waits = not refused and (self.moves or not self.registry.is_file and any(
            not self.landed.is_candidate(member) for member in members))
        return ", once this has landed" if waits else "", plan

    def one(self, item: Unnumbered) -> str:
        """The question of one file: the choice that its finding already asks, with the exclusion, or the adoption or it."""
        same = SAME_COMMIT if item.refused and not self.registry.is_file else ""
        if self.registry.unread(item.member) is not None:
            return unread_next(self.registry, item.member)
        if item.error.next != adoption(item.member):
            return f"{item.error.next}; if it is no record {self.record}: {self.excluded([item.member])}{same}"
        waits, plan = self.adopted([item.member], item.refused)
        return f"{ASKS_OF_ONE}{key_in_next(self.registry.key)}{waits}: {plan}; if it is not: {self.excluded([item.member])}{same}"

    def all(self, items: Sequence[Unnumbered]) -> str:
        members, refused = [item.member for item in items], items[0].refused
        waits, plan = self.adopted(members, refused)
        same = SAME_COMMIT if refused and not self.registry.is_file else ""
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
def questions(state: DesiredState, landed: DesiredState | None, judgement: Judgement, asking: Sequence[Unnumbered]
              ) -> tuple[list[Diagnostic], list[dict[str, Any]]]:
    """The findings on those of `asking`, the candidates of one Registry with no number, that the change adds, and what is told
    of the others, as `--json` lists it: `landed` is the configuration of the Default branch, None where nothing reads it."""
    registry = judgement.registry
    standing = {member: False for member in judgement.candidates}
    if not registry.is_file:
        standing.update((member, True) for member in judgement.tree.files(registry.path)
                        if registry.contains(member) and registry.draft_of(member) is not None)
    standing.update((entry.path, True) for entry in judgement.entries.values() if entry.resolves and entry.path)
    text = (state.source or b"").decode("utf-8")
    there = landed.registries.get(registry.key) if landed is not None else None
    moves = there is None or landed is not state and bool(storage_changes(
        toml.loads((landed.source or b"").decode("utf-8")), toml.loads(text), [registry.key]))
    lines = _Asking(registry, text, standing, there, moves, state.remote)
    refused = lines.lines([item for item in asking if item.refused])
    told = lines.lines([item for item in asking if not item.refused])
    return ([replace(item.error, next=refused[item.location]) for item in asking if item.refused],
            [{"registry": registry.key, "path": item.location, "next": told[item.location]} for item in asking if not item.refused])
