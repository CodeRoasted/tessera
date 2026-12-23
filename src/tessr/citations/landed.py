"""What `check` and the commit hook say of a Registry whose numbers come from elsewhere (ADR-draft-a47165-1.2.3): the
findings `E-ENTRY-UNRECORDED` and `E-ENTRY-TAKEN`, and `notice[given]`, each from what `registries/given.py` read of the
judged tree. Every `next:` that could give a number another document holds asks which document the file is first."""

from __future__ import annotations

import posixpath
from typing import Any, Callable, Iterable

from ..config.config import DesiredState, Registry
from ..config.template import NUMBERED, Outcome
from ..foundation.errors import Diagnostic, operand
from ..foundation.gitio import Git
from ..registries.adoption import floor_error
from ..registries.entries import PENDING, RETIRED, UNBOUND, EntryState, Judgement
from ..registries.given import Document, Reading
from ..registries.trees import DEFAULT, CommitTree, Tree
from .citations import Citation, CitationTable

RECORD = "tessr sync"
"""The one act that records what landed (ADR-draft-a47165-1.2.4)."""


def renamed(registry: Registry, path: str) -> str:
    """`path` with `<number>` in the place of the number its name states: the name a document of `registry` takes once it
    is given another."""
    locator = registry.locator(path)
    digits = registry.template.parse(locator).digits
    at = -1
    while (at := locator.find(digits, at + 1)) >= 0:
        for number in ("7", "0007", "12345"):
            told = registry.template.parse(locator[:at] + number + locator[at + len(digits):])
            if told.kind == NUMBERED and told.number == int(number):
                return registry.repo_path(f"{locator[:at]}<number>{locator[at + len(digits):]}")
    return posixpath.join(posixpath.dirname(path), "<number>.md")


def rename(registry: Registry, path: str) -> str:
    """The rename of a file to the number it was given."""
    return f"rename it to the number it was given: git mv {operand(path)} {renamed(registry, path)}"


def zero_error(registry: Registry, path: str, outcome: Outcome) -> Diagnostic:
    """`E-FORM-NAME` of a file that waits for its number where nothing may wait: the Default branch, and any commit."""
    return Diagnostic("E-FORM-NAME", path,
                      f"the file name states 0, and a document of {registry.key} is committed under the number "
                      f"{registry.numbers_from} gives it", "a number of 1 or more", f"the digits {outcome.digits}",
                      rename(registry, path), path=path)


def registry_unrecorded(registry: Registry, branch: str) -> Diagnostic:
    """`E-ENTRY-UNRECORDED` at a Registry with no Ledger, on the Default branch's own commit (ADR-draft-a47165-1.2.5)."""
    return Diagnostic("E-ENTRY-UNRECORDED", registry.key,
                      f"no ledger of registry {registry.key} records the documents {branch} holds",
                      f"a ledger that grants the numbers landed on {branch}", "none", RECORD)


def unknown_citation(state: DesiredState, registry: Registry, citation: Citation, entry_id: str) -> Diagnostic:
    """`E-CITE-UNKNOWN` of a given number no document here holds: the highest id says nothing of it, and no fetch would."""
    return Diagnostic("E-CITE-UNKNOWN", citation.location,
                      f"no document of {registry.key} holds {entry_id} in this tree or on {state.default_branch}",
                      f"an id a document of {registry.key} holds", entry_id,
                      "if its document has not landed, cite it once it has, and write the id in backticks until then; "
                      "else correct the id", path=citation.path)


class Judged:
    """The findings and the notices of one judged tree (`judge`), each Registry of `readings` in key order."""

    def __init__(self, git: Git, state: DesiredState, tree: Tree, table: CitationTable):
        self.git, self.state, self.tree, self.table = git, state, tree, table
        self.errors: list[Diagnostic] = []
        self.notices: list[dict[str, Any]] = []

    def judge(self, readings: Iterable[Reading], judgements: dict[str, Judgement], waiting: Callable[[], bool]) -> "Judged":
        """Every file each reading rules on, then each unrecorded document the tree lost. `waiting`: whether a file
        that states 0 may wait for its number in this tree."""
        for reading in readings:
            judgement = judgements.get(reading.key)
            for path, number in reading.stating.items():
                self._file(reading, judgement, path, number)
            self._lost(reading)
            if judgement is not None and judgement.registry.numbers_from is not None:
                self._waiting(judgement.registry, judgement, waiting)
        return self

    def _notice(self, reading: Reading, path: str, message: str) -> None:
        self.notices.append({"registry": reading.key, "path": path, "message": f"{path}{message}"})

    def _file(self, reading: Reading, judgement: Judgement | None, path: str, number: int) -> None:
        """The verdict on the file at `path`, which states `number`."""
        landed = reading.against.due.get(number)
        if landed is not None and landed.path == path and (landed.gone is not None or number in reading.left):
            return
        if number in reading.left and self.tree.blobs([path]).get(path) == reading.head.by_number()[number].blob:
            return  # the document itself, renamed: the finding stands at the place it landed at
        registry, entry_id = reading.declared[path], reading.declared[path].entry_id(number)
        owner = judgement.owner_of(path) if judgement is not None else None
        if owner is not None:
            self._owned(reading, owner, path)
            return
        branch, tip = self.state.default_branch, reading.tip[:12]
        if reading.floor is not None and number <= reading.floor and number not in reading.head.by_number():
            if reading.given:
                self.errors.append(floor_error(registry, path, number, reading.floor))
            return
        if number in reading.head.contested:
            self._contested(reading, path, number)
            return
        entry = judgement.entries.get(number) if judgement is not None else None
        if entry is None:
            if number in reading.head.by_number():
                self._taken(reading, None, path, number)
            elif reading.given:
                # The tree's own configuration alone makes it a candidate, outside the storage the tree is judged by.
                self._notice(reading, path, f" states {entry_id}, which no document holds at {branch} {tip}; it is "
                                            "granted once it lands")
            return
        self._taken(reading, entry, path, number, judgement)

    def _owned(self, reading: Reading, owner: EntryState, path: str) -> None:
        """A file an Entry of the projection holds: one the Ledger does not grant yet, free or landed; a retired one
        whose file the tree brings back; or a recorded one, of which nothing is said."""
        number, branch, tip = owner.row.number, self.state.default_branch, reading.tip[:12]
        document = reading.against.due.get(number)
        if number in reading.free:
            if reading.own:
                self._unrecorded(path, owner.entry_id, f"the document landed and no ledger row grants it "
                                                                f"{owner.entry_id}", RECORD)
            else:
                self._notice(reading, path, f" states {owner.entry_id}, which no document holds at {branch} {tip}; it is "
                                            "granted once it lands")
        elif document is not None:
            if document.gone is not None or path != document.path:
                return
            if reading.own:
                self._unrecorded(path, owner.entry_id, f"the document landed at {document.landed[:12]} and no "
                                                                f"ledger row grants it {owner.entry_id}", RECORD)
            else:
                self._notice(reading, path, f" landed with {owner.entry_id} at {document.landed[:12]}, and no ledger row "
                                            f"grants it at {branch} {tip}; its recording is due, by {RECORD}")
        elif number in reading.returning and owner.state == RETIRED:
            self._notice(reading, path, f": {owner.entry_id} is retired; if this is its document, once it has landed: "
                                        f"tessr ledger restore {owner.entry_id}; if it is another, rename it to the "
                                        f"number it was given: git mv {operand(path)} {renamed(reading.declared[path], path)}")

    def _unrecorded(self, path: str, entry_id: str, message: str, next_action: str, scoped: bool = True) -> None:
        """`scoped` false: the finding is kept under `--changed` whatever the change touched, since a change of the
        configuration alone can lose a document."""
        self.errors.append(Diagnostic("E-ENTRY-UNRECORDED", path, message, "a ledger row for each document that landed",
                                      f"{entry_id} unrecorded", next_action, path=path if scoped else None))

    def _lost(self, reading: Reading) -> None:
        """Each number due whose document the judged tree does not hold where it landed: on the Default branch's own
        commit, one that left before its recording; in any other tree, one this tree's own changes would lose."""
        branch = self.state.default_branch
        registry = reading.registry
        prefix = registry.prefix if registry is not None else (reading.head.prefixes or ("",))[-1]
        if reading.own:
            for number, document in reading.against.due.items():
                if document.gone is not None:
                    self._left([document], f"{prefix}-{number}")
            for number, documents in reading.against.contested.items():
                if number not in reading.stating.values():
                    self._left(documents, f"{prefix}-{number}")
        for number in reading.left:
            document = reading.against.due[number]
            self._unrecorded(document.path, f"{prefix}-{number}",
                             f"the document landed with {prefix}-{number} at {document.landed[:12]}, no ledger row grants "
                             "it that number yet, and this tree no longer holds it there as a document of "
                             f"{reading.key}: the number could go to another",
                             f"wait until {branch} records it, then merge that branch and run this check again; whoever "
                             f"may push there records it now: {RECORD}",
                             scoped=False)

    def _left(self, documents: list[Document], entry_id: str) -> None:
        first = documents[0]
        how = "left its file and changed the configuration that made it a document" if first.hidden else "took it away"
        message = (f"the document landed with {entry_id} at {first.landed[:12]}, {first.gone[:12]} {how}, and no ledger "
                   "row grants it that number")
        if len(documents) > 1:
            message += f", which {_listed([other.path for other in documents[1:]])} landed with too"
            self._unrecorded(first.path, entry_id, message,
                             "put back the one the number was given to, then: tessr adopt <its path>")
            return
        self._unrecorded(first.path, entry_id, message, RECORD)

    def _taken(self, reading: Reading, entry: EntryState | None, path: str, number: int,
               judgement: Judgement | None = None) -> None:
        """`E-ENTRY-TAKEN` at a file that states the number of another document, `entry`'s."""
        registry, entry_id = reading.declared[path], reading.declared[path].entry_id(number)
        document = reading.against.due.get(number)
        row = reading.head.by_number()[number]
        holder = (entry.path if entry is not None and entry.path is not None else
                  document.path if document is not None else registry.repo_path(row.locator))
        message = f"{entry_id} is {holder}"
        if document is not None:
            message += f", landed at {document.landed[:12]} and not recorded yet"
        elif entry is not None and entry.state == RETIRED:
            message += ", retired"
        elif entry is not None and entry.state == PENDING:
            message += ", a file this tree never held"
        elif entry is not None and entry.state == UNBOUND:
            message += ", whose file is gone from this tree"
        message += self._citing(entry_id)
        step = rename(registry, path) + ", and correct the lines that cite it where they mean this document"
        spent = f"if {number} is the number it was given, it is spent: ask for another"
        if entry is not None and entry.state == UNBOUND and document is None:
            gone = [other.entry_id for other in judgement.entries.values()
                    if other.state == UNBOUND and other.row.number != number]
            if gone:
                message += f"; this tree also lost the file of {_listed(gone)}"
            step = (f"if it is {entry_id}, renamed and edited: tessr relink {entry_id} {operand(path)}; if it is another "
                    f"document, {step}")
        elif entry is not None and entry.state == RETIRED:
            step = f"if it is {entry_id}, put it back at {holder}; if it is another document, {step}"
        self.errors.append(Diagnostic("E-ENTRY-TAKEN", path, message, "a number no other document holds",
                                      f"{entry_id} stated by another document", f"{step}; {spent}", path=path))

    def _contested(self, reading: Reading, path: str, number: int) -> None:
        """`E-ENTRY-TAKEN` at each file of the tree that states a number two documents took, which no row grants."""
        registry, entry_id = reading.declared[path], reading.declared[path].entry_id(number)
        landed = {document.path for document in reading.against.contested.get(number, ())}
        beside = {other for other, stating in reading.stating.items() if stating == number}
        others = sorted((landed | beside) - {path})
        choice = f"; if this is the one that keeps it, once it is on {self.state.default_branch}: " \
                 f"tessr adopt {operand(path)}" if path in landed else ""
        self.errors.append(Diagnostic(
            "E-ENTRY-TAKEN", path, f"{entry_id} is stated by {_listed(others)} too, and no ledger row grants it"
            + self._citing(entry_id), "a number one document states", f"{len(others) + 1} documents at {number}",
            f"if this document was given another number, {rename(registry, path)}, and correct the lines that cite it"
            + choice, path=path))

    def _waiting(self, registry: Registry, judgement: Judgement, waiting: Callable[[], bool]) -> None:
        for path in judgement.candidates:
            outcome = registry.template.parse(registry.locator(path))
            if not outcome.states_zero:
                continue
            if waiting():
                self.notices.append({"registry": registry.key, "path": path,
                                     "message": f"{path} waits for the number {registry.numbers_from} gives it; "
                                                f"{rename(registry, path)}"})
            else:
                self.errors.append(zero_error(registry, path, outcome))

    def _citing(self, entry_id: str) -> str:
        """The Citations of `entry_id` this tree adds to what the Default branch holds, as the message lists them."""
        cited = [citation for citation in self.table.citations if citation.address.split(".", 1)[0] == entry_id]
        if not cited or self.state.coordinate is None:
            return ""
        paths = sorted({citation.path for citation in cited})
        now = self.tree.read_many(paths)
        then = CommitTree(self.git, DEFAULT, self.state.coordinate).read_many(paths)
        added = []
        for citation in cited:
            line = (now[citation.path] or b"").splitlines()[citation.line - 1:citation.line]
            where = f"{citation.path}:{citation.line}"
            if line and line[0] not in (then[citation.path] or b"").splitlines() and where not in added:
                added.append(where)
        return f"; this change cites {entry_id} at {_listed(added)}" if added else ""


def _listed(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"
