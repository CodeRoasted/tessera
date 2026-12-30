"""Adoption in place and the explicit transitions: `adopt`, `relink`,
`retire`, and `sync`'s `record-move`. Each is planned against the working tree (the commit hook's adoption:
the staged tree) and a ledger head, and each ledger write recomputes its rows against the head it is built
on, so a concurrent writer can only shift unnumbered ids, never make two rows of one file or one number."""

from __future__ import annotations

import posixpath
from dataclasses import dataclass, replace
from functools import partial
from typing import Any, Callable, Collection, Iterable, Iterator, Mapping

from ..config.config import NEVER_ENTRIES, REGISTRIES_FILE, ROOT, DesiredState, Registry, states_foreign
from ..config.declare import declaring_next, undeclarable
from ..config.detect import Stated, stated_number
from ..config.template import (NOT_NUMBERED, NUMBERED, REFUSED, Field, Folded, Outcome, is_year, parse_template,
                               unportable)
from ..documents.forms import document_title
from ..documents.rows import LOCATOR_MARK
from ..foundation import clonefiles, leftout
from ..foundation.errors import (Blank, Diagnostic, TesseraError, adoption, fail, file_in_next, in_next, is_utf8, literal, operand,
                                 pattern_in_next, renaming)
from ..foundation.numbers import number_of
from .changed_names import ChangedNames
from .entries import BOUND, FOLLOWED, OTHER_KIND, PENDING, RELINKED, UNBOUND, EntryState, Judgement
from .granting import Places, Removal, Taken
from .held_head import Head, Held
from .kept_places import entry_title, new_record, rewritten_or_new
from .ledger import ACTIVE, RELEASED, REMOVED, RETIRED, LedgerHead, Row, undo_first
from .trees import Tree, WorktreeTree, symlink

NEW_NAME, NEW_PATH = Blank("<new name>"), Blank("<new path>")
"""What the reader fills in a rename."""


@dataclass(frozen=True)
class Candidate:
    """A file, or a file registry's row member `<file>#<key>`, to adopt; `order` is a row's position in its
    file (rows are adopted in file order), 0 for a file; `tracked`, whether the git index holds its file; `title`, the
    document's, its id still before it in a file that states one (`entry_title`)."""

    path: str
    locator: str
    number: int | None
    blob: str
    order: int = 0
    tracked: bool = True
    title: str = ""


@dataclass
class AdoptionPlan:
    """The candidates one registry adopts; `unbound`, the numbers of its entries unbound in the tree the plan judged,
    which a candidate stating one of them is relinked to, never adopted (AC-25)."""

    registry: Registry
    candidates: list[Candidate]
    unbound: frozenset[int] = frozenset()

    @property
    def claimed(self) -> frozenset[int]:
        """The numbers its candidates state."""
        return frozenset(candidate.number for candidate in self.candidates if candidate.number is not None)

    def titles(self, rows: Iterable[Row]) -> dict[int, str]:
        """The title each of `rows`, assigned to the candidates, records of its document, by number."""
        titles = {candidate.locator: candidate.title for candidate in self.candidates}
        return {row.number: entry_title(self.registry, titles[row.locator]) for row in rows}

    def assign(self, head: LedgerHead | None, numbers: Callable[[Collection[int]], Iterator[int]], floor: int | None = None,
               taken: Callable[[Taken], TesseraError] | None = None, held: Held = Held(),
               removal: Callable[[int], Removal | None] = lambda _: None,
               titles: Callable[[str], Mapping[int, Collection[str]]] = lambda _: {}) -> list[Row]:
        """The rows this adoption records against `head`: numbered files under their number, ascending,
        then unnumbered files at those `numbers` gives beside them (`Allocator.numbers`), in ascending locator order (UTF-8 bytes); a file registry's
        unnumbered rows in file order. A number at or below the prefix's `floor` is refused, and so is a candidate whose
        place another Entry holds (`Places`), by `taken`, an adoption's own refusal (`refused_place`) when None, and a number that
        belongs to another document: the one that a head of `held` gave it to, known by its text, or at its place by a title
        that the head at that commit gave it under (`titles`), or the one that was removed with it, known by its text alone
        (`removal`; ADR-5.2)."""
        rows_by_number = head.by_number() if head is not None else {}
        places = Places(rows_by_number.values())
        taken = taken or partial(self.refused_place, head)
        errors = []
        for candidate in self.candidates:
            holder, gone = places.holder(candidate.locator), None if candidate.number is None else removal(candidate.number)
            if gone is not None:
                if gone.blob != candidate.blob:
                    errors.append(removed_number_error(self.registry, candidate.number, candidate.path, gone))
            elif holder is not None:
                errors += taken(Taken(Row(candidate.number or 0, ACTIVE, candidate.locator, candidate.blob), holder,
                                      False)).diagnostics
            elif candidate.number is not None and candidate.number in rows_by_number:
                row = rows_by_number[candidate.number]
                errors.append(_error("E-ADOPT-NUMBER-TAKEN", candidate.path,
                                     "the number its name states already has a ledger row",
                                     f"a number without a row in registry {self.registry.key}",
                                     f"{self.registry.entry_id(candidate.number)} recorded at {row.locator} ({row.state})",
                                     taken_next(self.registry, candidate.number, candidate.path,
                                                candidate.number in self.unbound and row.state == ACTIVE,
                                                row.state == RELEASED)))
            elif candidate.number is not None and floor is not None and candidate.number <= floor:
                errors.append(floor_error(self.registry, candidate.path, candidate.number, floor))
            elif candidate.number is not None and (given := held.row(candidate.number)) is not None \
                    and given[1].blob != candidate.blob and not (given[1].locator == candidate.locator and entry_title(
                        self.registry, candidate.title) in titles(given[0].commit).get(candidate.number, ())):
                errors.append(self._given_elsewhere(candidate, *given))
        if errors:
            raise TesseraError(errors if len(errors) > 1 else errors[0])
        numbered = sorted((c for c in self.candidates if c.number is not None), key=lambda c: c.number)
        unnumbered = sorted((c for c in self.candidates if c.number is None),
                            key=lambda c: (c.order, c.locator.encode("utf-8", "surrogateescape")))
        rows = [Row(c.number, ACTIVE, c.locator, c.blob) for c in numbered]
        rows += [Row(number, ACTIVE, candidate.locator, candidate.blob)
                 for candidate, number in zip(unnumbered, numbers(self.claimed))]
        found = Places(()).taken(rows)
        if found is not None:
            raise taken(found)
        return rows

    def start(self, counter: int) -> int:
        """The number that the documents stating none are numbered above, `counter` the greatest on record."""
        return max([counter, *self.claimed])

    def _given_elsewhere(self, candidate: Candidate, head: Head, row: Row) -> Diagnostic:
        where = f"{self.registry.repo_path(row.locator)} ({row.state})" if row.locator else row.state
        return _error("E-ADOPT-NUMBER-TAKEN", candidate.path,
                      f"{head.commit[:12]}, a ledger head this clone holds, gave the number its name states to another document",
                      f"a number that no ledger head of {self.registry.key} this clone holds gave",
                      f"{self.registry.entry_id(row.number)} recorded at {where}",
                      taken_next(self.registry, row.number, candidate.path, False, row.state == RELEASED))

    def refused_place(self, head: LedgerHead | None, found: Taken) -> TesseraError:
        """`E-ADOPT-KNOWN` of a candidate whose place another Entry holds (ADR-2.2, *A place holds one Entry*): the very
        file or row the Ledger records, or another one, equal to it under case folding, removed, or adopted with it."""
        registry, holder = self.registry, found.holder
        path = registry.repo_path(found.row.locator)
        entry_id = registry.entry_id(holder.number)
        tracked = all(candidate.tracked for candidate in self.candidates if candidate.locator == found.row.locator)
        if holder.locator == found.row.locator and holder.state != REMOVED and not found.beside:
            return fail("E-ADOPT-KNOWN", path, "a ledger row already records this file", "an unregistered file",
                        f"the locator {holder.locator} in the ledger",
                        known_next(registry, path, holder.number, holder.state == RETIRED, tracked,
                                   head.successor(holder.number), " at its recorded path"))
        where = registry.repo_path(holder.locator)
        if found.beside:
            return place_twice(registry, path, where)
        return fail("E-ADOPT-KNOWN", path,
                    f"{entry_id} holds this place in the ledger", f"a place no entry of {registry.key} holds",
                    f"{entry_id} at {where}, {holder.state}",
                    "give the row another title, then adopt it under its new key: "
                    + adoption(Blank(f"{operand(registry.path)}#<its new key>")) if registry.is_file else
                    f"rename it and adopt it there: {renaming(tracked, [path, NEW_NAME])} && tessr adopt "
                    "<new name> --plan")


def removed_number_error(registry: Registry, number: int, path: str, gone: Removal) -> Diagnostic:
    """`E-ADOPT-NUMBER-TAKEN` of another document that states a removed number (ADR-2.2, *A removed number stays with its
    document, for ever*), its `next:` a choice (ADR-26.2.24.7): a new record, or that document, edited, brought back as it
    was and edited again."""
    entry_id, place = registry.entry_id(number), registry.repo_path(gone.locator)
    by = f"{gone.commit[:12]} removed" if gone.commit else "was removed"
    if registry.is_file:
        steps = "if it is a new row: change its key, then adopt it" + (
            f"; if it is that row, edited: write it as git show {gone.commit}^:{operand(registry.path)} prints it, adopt it, "
            "then edit it again" if gone.commit else "")
    else:
        aside = f"edited-{entry_id}"
        steps = f"if it is a new record: {new_record(path)}" + (
            f"; if it is that document, edited: mkdir {aside} && mv {operand(path)} {aside}/ && git restore "
            f"--source={gone.commit}^ -- {operand(place)} && {adoption(place)}, then edit it again" if gone.commit else "")
    return _error("E-ADOPT-NUMBER-TAKEN", path,
                  f"{entry_id} is {place}, which {by}; a removed number is never given again",
                  "that document as it was", "another text", steps)


def removed_ways(registry: Registry, number: int, commit: str, gone: Removal) -> str:
    """What becomes of a number above the counter whose document was removed, `commit` its last removal: kept from every
    document by a `reused` line, or given back to the document `gone` (ADR-2.2, *Two causes, one act each*)."""
    place = registry.repo_path(gone.locator)
    return (f"if it was written by hand and is gone for good, land the line that keeps {number} from every document: "
            f"[registries.{registry.key}.reused] {number} = \"{commit}\" in {REGISTRIES_FILE}; if you want it back: "
            f"git restore --source={gone.commit}^ -- {operand(place)} && {adoption(place)}")


def place_twice(registry: Registry, path: str, other: str) -> TesseraError:
    """Two equal places that one adoption or one validation would add (ADR-2.2): `E-ADOPT-DUPLICATE` for rows,
    `E-ADOPT-CASE` for files."""
    if registry.is_file:
        return fail("E-ADOPT-DUPLICATE", path, "two rows have one key under case folding and NFC", "one row per key", other,
                    "change the key of one of the rows (its heading or its key cell)")
    return fail("E-ADOPT-CASE", path, "another candidate equals this path under case folding or NFC normalisation",
                "paths that differ on a case-insensitive filesystem", f"{path}, {other}", "rename one of the files")


def _error(code: str, location: str, message: str, expected: str, found: str, next_action: str,
           path: str | None = None) -> Diagnostic:
    return Diagnostic(code, location, message, expected, found, next_action, path=path)


def refused_name_error(registry: Registry, path: str, outcome: Outcome, located: str | None = None) -> Diagnostic:
    """`E-FORM-NAME` of a file whose name `registry`'s template refuses, `located` its `path`. A name that
    states 0 holds no number, since an id's number is at least 1 (ADR-4.2): its message says so, and its `next:` names
    the exclusion and a rename to a number no file states, never the template's rendering of 0, which is the name the
    file has; any other refused name is renamed to the template's rendering of its number, or owned by a template."""
    if outcome.states_zero:
        return _error("E-FORM-NAME", path,
                      "the file name states 0, and an id's number is at least 1, so the file holds no number",
                      "a number of 1 or more", f"the digits {outcome.digits}",
                      f"if it is no record, exclude it (registries.{registry.key}.storage.exclude); if it is one, "
                      "rename it so that its name states a number no file states", located)
    return _error("E-FORM-NAME", path,
                  f"the file name states a number the file-name template of `{registry.key}` cannot own",
                  f"a name the template {registry.template.source} renders from a number >= 1",
                  f"the digits {outcome.digits}",
                  "rename the file to the template's rendering of its number, or declare a template that owns it",
                  located)


def known_next(registry: Registry, path: str, number: int, retired: bool, tracked: bool, successor: str | None,
               where: str = "") -> str:
    """The `next:` of `E-ADOPT-KNOWN` (AC-25), true of the file or row it names, `path`, which its move names: a
    retired entry's file takes a new number by a move, an adoption, the move landed and the retirement's successor
    recorded (left out when the ledger already names one, the move then landed last); any other entry's file is
    already that entry (`where` it is), and another document moves to a name of its own; `mv -n` in place of `git mv`
    for a file the git index does not hold. A row changes its key."""
    entry_id = registry.entry_id(number)
    if registry.is_file:
        if retired:
            return (f"the row is {entry_id}, retired: to give it a new number, change its key and adopt the row under "
                    "its new key")
        return (f"nothing to adopt: the row is {entry_id}; if it is another entry, change its key and adopt the row "
                "under its new key")
    move = renaming(tracked, [path, NEW_NAME])
    if retired:
        steps = (f"rename it and adopt it under its new name: {move} && tessr adopt <new name> "
                 f"--plan; then land the move, and name its successor: tessr retire {entry_id} --by <its new id>"
                 if successor is None else f"rename it, adopt it under its new name and land the move: {move} "
                 "&& tessr adopt <new name> --plan")
        return f"the file is {entry_id}, retired: to give the document a new number, {steps}"
    return (f"nothing to adopt: the file is {entry_id}{where}; if it is another document, rename it and adopt it "
            f"there: {move} && tessr adopt <new name> --plan")


def taken_next(registry: Registry, number: int, member: str, unbound: bool, released: bool = False) -> str:
    """The `next:` of `E-ADOPT-NUMBER-TAKEN` (AC-25): a choice when the number's entry is unbound in the judged tree, `relink`,
    since the candidate may be its file moved and edited in one step, or a record of its own; the rename that drops a `released` number from
    a file's name, then the adoption (`renaming_next`); otherwise another number, or none."""
    if unbound:
        return rewritten_or_new(registry, number, member)
    if registry.is_file:
        return "change the row's id, or adopt it without one"
    if released:
        return renaming_next(member)
    return "rename the file to another number, or adopt it without a number in its name"


def renaming_next(member: str) -> str:
    """The step a file whose name states a released number needs (AC-273): that number can never be granted
    again, so the file is renamed to a name stating none, then adopted there, which gives it a new number."""
    return (f"rename it to a name stating no number, then adopt it there: {renaming(True, [member, NEW_PATH])} && "
            "tessr adopt <new path> --plan")


def _where(entry: EntryState) -> str:
    """Where a file's owner is, as `E-ADOPT-KNOWN`'s `next:` says it: at its recorded path, followed there from
    another, or bound by the number its name states."""
    if entry.state == FOLLOWED:
        return f", followed from {in_next(entry.followed_from, 'another path')}"
    return " at its recorded path" if entry.state == BOUND else ""


def portability_error(registry: Registry, path: str, files: Folded = Folded(())) -> Diagnostic | None:
    """`E-FORM-PORTABLE` (UGD-16.1) for a candidate or a bound entry at `path`: its locator is not a portable name, or
    `path` equals another of `files`, its storage's tracked paths (`Tree.folded`), under full case folding and NFC;
    else None."""
    why = unportable(registry.locator(path))
    if why is not None:
        return _error("E-FORM-PORTABLE", path, "the entry's file name is not portable to every OS",
                      "a name Linux, macOS and Windows can all create (UGD-16.1)", why,
                      "an exact move is followed, so rename the file to a portable name: git mv <file> <portable name>", path)
    others = files.collisions(path)
    if others:
        return _error("E-FORM-PORTABLE", path, "another tracked path equals this one under case folding and NFC",
                      "paths that differ on a case-insensitive filesystem", ", ".join([path, *others]),
                      "an exact move is followed, so rename one of the files: git mv <file> <new name>", path)
    return None


def floor_error(registry: Registry, location: str, number: int, floor: int, undo: str | None = None) -> Diagnostic:
    """A file or row stating a number a purged registry of the same prefix granted. `undo`, the way back
    from that purge while this clone holds the head it deleted (`ledger.held_purge`, ADR-34.2.6), is named first."""
    return _error("E-ADOPT-FLOOR", location,
                  f"the number it states is at or below the floor ref a purge left for the prefix {registry.prefix}",
                  f"a number above {registry.entry_id(floor)}, the floor at refs/tessera/floor/{registry.prefix}",
                  registry.entry_id(number),
                  undo_first(registry.key, undo, "drop the number it states and adopt it unnumbered, so it is "
                                    "granted a number above the floor"))


def owning_registry(state: DesiredState, path: str) -> Registry | None:
    """The registry a file, a row member or a folder belongs to (ADR-5.2, rule S3): the innermost whose storage holds
    it, whatever the order of the keys. A registry the path is a candidate of comes before one it is none of, so a file
    only an outer registry's `include` lists is the outer's (ADR-26.2.26.3)."""
    file_path = path.split(LOCATOR_MARK, 1)[0]
    holding = [reg for reg in state.registries.values()
               if (reg.path == file_path if reg.is_file else (reg.contains(path) or reg.path == path))]
    return max(holding, key=lambda reg: (reg.is_file or reg.is_candidate(path), not reg.at_root, len(reg.path)),
               default=None)


def storage_changes(desired: dict[str, Any], worktree: dict[str, Any], keys: list[str]) -> list[str]:
    """The dotted keys `registries.<key>.storage.<name>` of each registry of `keys` whose value differs between the
    Desired state's configuration and the working tree's (`desired`, `worktree`, each the registries file read as
    plain TOML), in byte order: what an adoption would read otherwise once that change lands (ADR-26.2.21)."""
    def storage(document: dict[str, Any], key: str) -> dict[str, Any]:
        table = document.get("registries", {}).get(key, {})
        table = table.get("storage", {}) if isinstance(table, dict) else {}
        return table if isinstance(table, dict) else {}

    return sorted((f"registries.{key}.storage.{name}" for key in keys
                   for name in set(storage(desired, key)) | set(storage(worktree, key))
                   if storage(desired, key).get(name) != storage(worktree, key).get(name)),
                  key=lambda dotted: dotted.encode("utf-8", "surrogateescape"))


def config_error(argument: str, changes: list[str], landing: Callable[[str], str], arguments: list[str]) -> Diagnostic:
    """`E-ADOPT-CONFIG` (ADR-26.2.21): `argument` names files of a registry whose storage table the working tree's
    configuration changes (`changes`), and an adoption grants for good, so it waits for that change to land; `landing`
    writes the act that lands it, then the command given, which adopts `arguments` again."""
    return _error("E-ADOPT-CONFIG", argument,
                  f"your working tree's configuration changes {', '.join(changes)}, and an adoption grants for good",
                  "the configuration of the default branch", "a change in flight",
                  landing(adoption(*arguments)))


def plan_adoption(state: DesiredState, tree: WorktreeTree, judgements: dict[str, Judgement],
                  arguments: list[str], created: dict[str, frozenset[str]],
                  changes: dict[str, ChangedNames] | None = None) -> tuple[dict[str, AdoptionPlan], list["Withheld"]]:
    """Check every argument (a candidate file, or a storage directory meaning its unregistered candidates)
    and return one plan per registry, and the candidates a directory argument withholds: each whose name states an id
    of another numbering (`states_foreign`, ADR-5.2), and each that `changes`, by registry, says is an entry's
    (`moved_documents`), which only an argument naming its own path adopts, in path order, each once; every refusal is
    reported, and any refusal refuses the whole adoption. A file git follows an entry to while that entry's own document
    stands elsewhere (`ChangedNames.astray`) is no file of that entry.
    `created` holds, per registry whose ledger this invocation's convergence creates, the paths (files or row
    members) the creation records: an argument naming one is satisfied, never refused `E-ADOPT-KNOWN`, which is
    judged against the ledger as it stood before the invocation."""
    errors: list[Diagnostic] = []
    chosen: dict[str, dict[str, None]] = {}
    foreign: dict[str, Withheld] = {}
    root = tree.git.worktree
    documents = moved_documents(changes.values()) if changes is not None else {}
    for argument in arguments:
        path = argument.strip("/")
        registry = owning_registry(state, path or ROOT)
        if registry is not None and registry.is_file:
            _choose_rows(registry, judgements[registry.key], path, chosen, errors,
                         created.get(registry.key, frozenset()))
            continue
        full = root / path if path else root
        if path and symlink(tree.git, path):
            errors.append(_error("E-ADOPT-SYMLINK", path, "the path is a symbolic link", "a regular file",
                                 "a symbolic link", "adopt the file the link points to, at its own path"))
            continue
        if path == "" or clonefiles.is_folder(full):
            if registry is None:
                errors.append(_outside(path or ROOT, "a directory outside every registry", declaring_next(path or ROOT))
                              if undeclarable(path) is None else
                              _outside(path or ".", "a directory outside every registry"))
                continue
            prefix = "" if registry.at_root and path in ("", ROOT) else path + "/"
            for candidate in judgements[registry.key].unregistered:
                if not candidate.startswith(prefix):
                    continue
                if candidate in documents:
                    foreign[candidate] = documents[candidate]
                    continue
                stated = states_foreign(registry, candidate)
                if stated is not None:
                    foreign[candidate] = Withheld(registry.key, candidate, foreign=stated)
                else:
                    chosen.setdefault(registry.key, {})[candidate] = None
            continue
        if not clonefiles.exists(full):
            errors.append(_error("E-ADOPT-MISSING", path, "the path does not exist in the working tree",
                                 "an existing file", "nothing", "check the path, or create the file first"))
            continue
        if registry is None or not registry.is_candidate(path):
            if registry is not None and registry.named and registry.follows(path) \
                    and not registry.template_names(path):
                errors.append(unnamed_error(registry, judgements[registry.key], path))
                continue
            if registry is not None and registry.never_entry(path):
                errors.append(_outside(path, f"{', '.join(NEVER_ENTRIES[:-1])} and {NEVER_ENTRIES[-1]} are never entries",
                                       f"rename it, then adopt it there: {renaming(True, [path, NEW_PATH])} && tessr adopt "
                                       "<new path> --plan"))
                continue
            if registry is not None and registry.excluded(registry.locator(path)):
                table = f"registries.{registry.key}.storage.exclude"
                errors.append(_outside(path, f"excluded by {table}",
                                       f"remove its pattern from {table}, and land that change, to adopt it"))
                continue
            errors.append(_outside(path, "outside every registry" if registry is None else "not a markdown candidate"))
            continue
        judgement = judgements[registry.key]
        if path not in judgement.candidates:
            errors.append(_outside(path, "ignored by git"))
            continue
        owner = judgement.owner_of(path)
        if owner is not None and path in created.get(registry.key, frozenset()):
            continue
        if changes is not None and registry.key in changes and path in changes[registry.key].astray:
            owner = None
        if owner is not None and is_utf8(path):  # any other name is refused with the names (`_check_names`)
            head = judgement.head
            errors.append(_error("E-ADOPT-KNOWN", path, f"the file already resolves to {owner.entry_id}",
                                 "an unregistered file", f"{owner.entry_id} ({owner.state})",
                                 known_next(registry, path, owner.row.number, owner.state == RETIRED, tree.tracked(path),
                                            head.successor(owner.row.number) if head is not None else None,
                                            _where(owner))))
            continue
        chosen.setdefault(registry.key, {})[path] = None
    named = {path for picked in chosen.values() for path in picked}
    withheld = sorted((item for path, item in foreign.items() if path not in named),
                      key=lambda item: item.path.encode("utf-8", "surrogateescape"))
    return _plans(state, tree, judgements, chosen, errors), withheld


@dataclass(frozen=True)
class Withheld:
    """A candidate the hook's adoption leaves to a person (ADR-5.2, AC-30): every candidate of a registry holding an
    unbound entry (`unbound`, those entries' ids), a candidate git proves to be an exact move of the file of a retired
    entry (`retired`) or of another registry's entry (`moved`), either moved from `moved_from`, and, where the clone lacks
    the history that proof reads, every candidate of the registry (`unproven`, why: `shallow` or `grafts`), a candidate at a path the ledger once recorded for an
    entry pending in the tree (`pending`, that entry's id): its earlier file, which a relink binds again; a candidate
    whose name or first line states a pending entry's id (`states`, that id, listed as `"pending": [<id>]`,
    ADR-26.2.24.7): that entry's file, which a relink binds; a candidate whose name states an id of another numbering
    (`foreign`, that id, listed as `"states"`, ADR-5.2), which only its own path adopts, by the hook's adoption as by
    the adoption of its folder; the document of an active entry that moved where names changed hands (`document`,
    that entry's id, listed as `"moved"`, from `moved_from`, `moved_documents`), which too only its own path adopts, as only its own adopts
    a file that holds the text of an entry (`text`) whose own file (`file`) holds another, and one the branch did not
    create, which the default branch (`behind`) changed since it forked; another document at the place of an entry
    (`place`, that entry's id, `Judgement.seconds`), which needs a number of its own or a relink; and every
    candidate of a registry whose `storage` table the committed configuration changes (`storage`, ADR-8.2), as the
    default branch or that configuration declares it: an adoption grants for good, so it waits for that change to
    land, as `tessr adopt` waits (`E-ADOPT-CONFIG`)."""

    registry: str
    path: str
    unbound: tuple[str, ...] = ()
    retired: str | None = None
    moved: str | None = None
    moved_from: str | None = None
    unproven: str | None = None
    pending: str | None = None
    states: str | None = None
    document: str | None = None
    text: str | None = None
    file: str | None = None
    behind: str | None = None
    storage: bool = False
    foreign: str | None = None
    place: str | None = None

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"registry": self.registry, "path": self.path}
        if self.foreign is not None:
            out["states"] = self.foreign
        elif self.storage:
            out["storage"] = f"registries.{self.registry}.storage"
        elif self.pending is not None:
            out["pending"] = self.pending
        elif self.states is not None:
            out["pending"] = [self.states]
        elif self.place is not None:
            out["place"] = self.place
        elif self.behind is not None:
            out["behind"] = self.behind
        elif self.text is not None:
            out.update({"text": self.text, "file": self.file})
        elif self.document is not None:
            out.update({"moved": self.document, "from": self.moved_from})
        elif self.unbound:
            out["unbound"] = list(self.unbound)
        elif self.retired is not None:
            out.update({"retired": self.retired, "from": self.moved_from})
        elif self.moved is not None:
            out.update({"moved": self.moved, "from": self.moved_from})
        else:
            out["unproven"] = self.unproven
        return out


def withheld_json(withheld: list[Withheld]) -> dict[str, Any]:
    """What an adoption's answer says of the candidates it withheld, nothing where there is none."""
    return {"withheld": [item.to_json() for item in withheld]} if withheld else {}


def moved_documents(changes: Iterable[ChangedNames]) -> dict[str, Withheld]:
    """The files an adoption withholds since `changes` says whose they are, by path (ADR-5.2): the documents that moved
    where names changed hands, the texts left beside their homes and the files the branch did not create, whatever document
    those hold."""
    out = {}
    for change in changes:
        registry = change.judgement.registry
        for path, number in change.documents.items():
            entry = change.judgement.entries[number]
            named = {"retired" if entry.state == RETIRED else "document": entry.entry_id}
            out[path] = Withheld(registry.key, path, moved_from=change.left(number), **named)
        for path in change.inherited:
            out[path] = Withheld(registry.key, path, behind=change.default_ref)
        for path, number in {**change.beside, **change.asked}.items():
            entry = change.judgement.entries[number]
            out[path] = Withheld(registry.key, path, text=entry.entry_id, file=entry.path)
    return out


def unregistered_candidates(state: DesiredState, judgements: dict[str, Judgement]) -> dict[str, list[str]]:
    """For each registry of `state`, by key, the candidates `check`'s C3 refuses in the tree `judgements` judged
    (files and rows), in the judgement's order: a file whose name the template refuses is `E-FORM-NAME`'s, and one
    whose name is not portable `E-FORM-PORTABLE`'s, never a candidate an adoption numbers as named."""
    found: dict[str, list[str]] = {}
    for key in sorted(state.registries):
        registry = state.registries[key]
        judgement = judgements[key]
        files = judgement.tree.folded(registry.path) if not registry.is_file else Folded(())
        found[key] = [member for member in judgement.unregistered
                      if registry.is_file or (registry.read(registry.locator(member)).kind != REFUSED
                                              and portability_error(registry, member, files) is None)]
    return found


def plan_unregistered(state: DesiredState, tree: Tree, judgements: dict[str, Judgement],
                      in_flight: dict[str, list[str]] | None = None, documents: dict[str, Withheld] | None = None
                      ) -> tuple[dict[str, AdoptionPlan], list[Withheld]]:
    """Every candidate `check`'s C3 refuses in `tree` (`unregistered_candidates`): what the commit hook's adoption
    adopts, less every candidate an existing entry may own, withheld (ADR-5.2): the whole registry while it
    holds an unbound entry, or while the clone lacks the history that judges it, and each exact move of
    the file of an entry that does not follow it (`Judgement.moved_files`); less every candidate whose name states an id of another numbering (`states_foreign`), withheld; less each of `documents`, those that moved where names
    changed hands (`moved_documents`), withheld; less each second document at an entry's place (`Judgement.seconds`), withheld; and less every candidate of a registry of `in_flight`, whose `storage` table the committed
    configuration changes, withheld with the candidates that configuration gives it, its value (ADR-8.2), each once
    per registry. The withheld candidates come back in path order."""
    chosen, withheld = _chosen_unregistered(state, judgements, in_flight or {}, documents or {})
    return _plans(state, tree, judgements, chosen, []), withheld


def adoptable_unregistered(state: DesiredState, tree: Tree, judgements: dict[str, Judgement],
                           in_flight: Iterable[str], documents: dict[str, Withheld]) -> frozenset[str]:
    """The candidates `plan_unregistered` would adopt in `tree`: neither withheld, those of the registries `in_flight`
    among them, nor refused where they stand; no row of a file refused elsewhere."""
    out: set[str] = set()
    for key, members in _chosen_unregistered(state, judgements, {key: [] for key in in_flight}, documents)[0].items():
        registry, judgement = state.registries[key], judgements[key]
        errors: list[Diagnostic] = []
        placed = {member: member for member in members}
        if registry.is_file:
            _row_plan(tree, registry, judgement, list(members), errors, state.default_ref)
            rows = {member: judgement.rows.find(registry.locator(member)[len(LOCATOR_MARK):]) for member in members}
            placed = {member: f"{registry.path}:{row.key_line}:{row.key_column}" for member, row in rows.items()}
        else:
            errors = _check_names(registry, judgement, list(members), state.default_ref)
        refused = {error.location for error in errors}
        if refused <= set(placed.values()):
            out.update(member for member, place in placed.items() if place not in refused)
    return frozenset(out)


def _chosen_unregistered(state: DesiredState, judgements: dict[str, Judgement], in_flight: dict[str, list[str]],
                         documents: dict[str, Withheld]) -> tuple[dict[str, dict[str, None]], list[Withheld]]:
    """`plan_unregistered`'s candidates by registry, those it withholds apart."""
    chosen: dict[str, dict[str, None]] = {}
    withheld: list[Withheld] = []
    for key, members in unregistered_candidates(state, judgements).items():
        if key in in_flight:
            withheld.extend(Withheld(key, member, storage=True) for member in dict.fromkeys([*members, *in_flight[key]]))
            continue
        registry = state.registries[key]
        judgement = judgements[key]
        unbound = tuple(entry.entry_id for number, entry in sorted(judgement.entries.items())
                        if entry.state == UNBOUND)
        unproven = judgement.shallow_reason or judgement.unproven
        for member in members:
            moved = judgement.moved_files.get(member)
            earlier = judgement.earlier_files.get(member)
            stating = judgement.stated_pending.get(member)
            foreign = states_foreign(registry, member)
            if earlier is not None:
                withheld.append(Withheld(key, member, pending=earlier.entry_id))
            elif stating is not None:
                withheld.append(Withheld(key, member, states=stating.entry_id))
            elif foreign is not None:
                withheld.append(Withheld(key, member, foreign=foreign))
            elif member in documents:
                withheld.append(documents[member])
            elif member in judgement.seconds:
                withheld.append(Withheld(key, member, place=judgement.seconds[member].entry_id))
            elif unbound:
                withheld.append(Withheld(key, member, unbound=unbound))
            elif unproven is not None:
                withheld.append(Withheld(key, member, unproven=unproven))
            elif moved is not None:
                withheld.append(Withheld(key, member, retired=moved.entry.entry_id if moved.retired else None,
                                         moved=None if moved.retired else moved.entry.entry_id,
                                         moved_from=moved.recorded))
            else:
                chosen.setdefault(key, {})[member] = None
    withheld.sort(key=lambda item: item.path.encode("utf-8", "surrogateescape"))
    return chosen, withheld


def _plans(state: DesiredState, tree: Tree, judgements: dict[str, Judgement], chosen: dict[str, dict[str, None]],
           errors: list[Diagnostic]) -> dict[str, AdoptionPlan]:
    plans: dict[str, AdoptionPlan] = {}
    for key in sorted(chosen):
        registry = state.registries[key]
        paths = list(chosen[key])
        if registry.is_file:
            plans[key] = _row_plan(tree, registry, judgements[key], paths, errors, state.default_ref)
            continue
        errors.extend(_check_names(registry, judgements[key], paths, state.default_ref))
        blobs = tree.blobs(paths) if paths else {}
        texts = tree.read_many(paths) if paths else {}
        candidates = []
        for path in sorted(paths, key=lambda p: p.encode("utf-8", "surrogateescape")):
            outcome = registry.read(registry.locator(path))
            number = outcome.number if outcome.kind == NUMBERED else None
            tracked = tree.tracked(path) if isinstance(tree, WorktreeTree) else True
            with leftout.refusing(path, texts[path]):
                title = document_title(texts[path] or b"")
            candidates.append(Candidate(path, registry.locator(path), number, blobs[path], tracked=tracked,
                                        title=title))
        plans[key] = AdoptionPlan(registry, candidates, unbound_numbers(judgements[key]))
    if errors:
        errors.sort(key=lambda diag: (diag.location.encode("utf-8", "surrogateescape"), diag.code))
        raise TesseraError(errors if len(errors) > 1 else errors[0])
    return plans


def _choose_rows(registry: Registry, judgement: Judgement, argument: str, chosen: dict[str, dict[str, None]],
                 errors: list[Diagnostic], created: frozenset[str]) -> None:
    """A file registry's file means its unregistered rows; `<file>#<key>` names one row, satisfied when the ledger
    creation records it (`created`)."""
    picked = chosen.setdefault(registry.key, {})
    if judgement.data is None:
        errors.append(_error("E-ADOPT-MISSING", argument, "the registry's file does not exist in the working tree",
                             f"the file {registry.path}", "nothing", "check the path, or create the file first"))
        return
    if argument == registry.path:
        for member in judgement.unregistered:
            picked[member] = None
        return
    if argument not in judgement.candidates:
        errors.append(_error("E-ADOPT-MISSING", argument, "no row of the file has this key",
                             f"a row of {registry.path}", "no such row",
                             "name a row as <file>#<key>, or adopt the whole file"))
        return
    owner = judgement.owner_of(argument)
    if owner is not None and argument in created:
        return
    if owner is not None:
        errors.append(_error("E-ADOPT-KNOWN", argument, f"the row already resolves to {owner.entry_id}",
                             "an unregistered row", f"{owner.entry_id} ({owner.state})",
                             known_next(registry, argument, owner.row.number, owner.state == RETIRED, True, None)))
        return
    picked[argument] = None


def _row_plan(tree: Tree, registry: Registry, judgement: Judgement, members: list[str],
              errors: list[Diagnostic], default_ref: str) -> AdoptionPlan:
    """The rows to adopt, after the file's own refusals: a row form defect (`E-FORM-ROWS`), two rows with one
    key (`E-ADOPT-DUPLICATE`, every row of the key, or the ones that are not the Entry's, `Judgement.twins`), a number
    with a ledger row (`E-ADOPT-NUMBER-TAKEN`), whose place a second document has as `check` says it."""
    table = judgement.rows
    duplicated = {row.key for row in table.duplicates}
    repeated_at = {(row.key_line, row.key_column) for row in table.duplicates}

    def located(line: int, column: int) -> str:
        return f"{registry.path}:{line}:{column}"

    for error in table.errors:
        if (error.line, error.column) not in repeated_at:
            errors.append(_error(error.code, located(error.line, error.column), error.message, error.expected,
                                 error.found, error.next))
    errors += [replace(error, code="E-ADOPT-DUPLICATE") for twins in judgement.twins.values() for error in twins]
    duplicated -= judgement.twins.keys()
    for row in sorted([row for row in (*table.rows, *table.duplicates) if row.key in duplicated],
                      key=lambda row: row.line):
        errors.append(_error("E-ADOPT-DUPLICATE", located(row.key_line, row.key_column), "two rows have one key",
                             "one row per key", f"key {row.key} at lines " + ", ".join(
                                 str(other.line) for other in [*table.rows, *table.duplicates] if other.key == row.key),
                             "change the key of one of the rows (its heading or its key cell)"))
    head = judgement.head
    unbound = unbound_numbers(judgement)
    order = {registry.repo_path(row.locator): index for index, row in enumerate(table.rows)}
    candidates = []
    for member in sorted(members, key=lambda name: order[name]):
        row = table.find(registry.locator(member)[len(LOCATOR_MARK):])
        taken = _standing_row(registry, head, row.number)
        second = judgement.seconds.get(member)
        if second is not None:
            errors.append(second.error("E-ADOPT-NUMBER-TAKEN", located(row.key_line, row.key_column), default_ref))
        elif taken is not None:
            errors.append(_error("E-ADOPT-NUMBER-TAKEN", located(row.key_line, row.key_column),
                                 "the number its row states already has a ledger row",
                                 f"a number without a row in registry {registry.key}",
                                 f"{registry.entry_id(row.number)} recorded at {taken.locator} ({taken.state})",
                                 taken_next(registry, row.number, member, row.number in unbound)))
        blob = tree.git.object_oid("blob", judgement.data[row.start:row.end])
        candidates.append(Candidate(member, row.locator, row.number, blob, order[member] + 1, title=row.title))
    return AdoptionPlan(registry, candidates, unbound)


def unbound_numbers(judgement: Judgement) -> frozenset[int]:
    return frozenset(number for number, entry in judgement.entries.items() if entry.state == UNBOUND)


def _outside(path: str, why: str,
             next_action: str = "adopt a file of a declared registry, or declare the registry first") -> Diagnostic:
    return _error("E-ADOPT-OUTSIDE", path, f"the path is not a candidate document ({why})",
                  "a .md file under a registry's storage path, not excluded and not ignored", path, next_action)


TEMPLATE_LANDS = "which takes effect once .tessera/registries.toml lands on the default branch"
"""What declaring a template means for the file `E-ADOPT-NAME-NUMBER` refused (ADR-5.2): the adoption reads the
default branch's configuration, so the declaration numbers the file only once it lands there."""


def _name_number_error(registry: Registry, judgement: Judgement, path: str, stated: Stated) -> Diagnostic:
    """A file the declared template does not number, whose name `stated.template`, which it does not declare,
    numbers: adopted unnumbered, it would get the counter's next number while its name states another. Its
    `next` is a choice (ADR-26.2.24.7): first the rename that leads to an adoption, run as printed (`renamed`), then the
    template, only when declaring it is safe (`_declarable`, ADR-5.2), with what landing it means, then the exclusion."""
    template = (f"to number every such file by its name: declare {stated.template} as "
                f"registries.{registry.key}.storage.file_name, {TEMPLATE_LANDS}; "
                if _declarable(registry, stated, judgement.candidates, judgement.head) else "")
    remedy = (f"{': '.join(renamed(registry, judgement, path, stated))}; {template}if it is no record: exclude it in "
              f"registries.{registry.key}.storage.exclude")
    return _error("E-ADOPT-NAME-NUMBER", path,
                  f"the name states {registry.entry_id(stated.number)} under {stated.template}, a template registry "
                  f"{registry.key} does not declare",
                  f"no number in the name of a file {registry.template.source} does not number", str(stated.number),
                  remedy)


def renamed(registry: Registry, judgement: Judgement, path: str, stated: Stated) -> tuple[str, str]:
    """The rename `E-ADOPT-NAME-NUMBER`'s `next` names first, and the adoption under the new name (ADR-5.2), as the
    words that say what it does and its command line, which `check` names for the file too: to the
    declared template's rendering of the number the name states, with the `{title}` text it read, when no row of the
    Ledger holds that number, no candidate of the Registry states or holds it, it is no year, and the target is free;
    else to that `{title}` text alone, a name stating no number, which adoption gives the counter's next number;
    `mv -n` for a file of the working tree the index does not hold, else `git mv`. A target the tree holds, folded, or one that is no portable name,
    or a name the declared template or a candidate still numbers, falls to the next; with none left, the rename to a
    name of the reader's choice. A tree other than the working tree holds the file in a commit or the index, so its
    move is `git mv`."""
    tracked = _tracked(judgement, path)
    held = judgement.tree.files(registry.path)
    folded = Folded(held)
    title = parse_template(stated.template).bind(registry.prefix, registry.former).title_text(registry.locator(path))
    head = judgement.head
    holders = [other for other in judgement.candidates if other != path and _number_of(registry, other) == stated.number]
    kept = None
    if not is_year(stated.digits) and (head is None or head.row(stated.number) is None) and not holders \
            and stated.number not in judgement.entries and (title is not None or not _titled(registry)):
        kept = registry.repo_path(registry.template.render_text(stated.number, title or ""))
    unnumbered = posixpath.join(posixpath.dirname(path), f"{title}.md") if title else None

    def free(target: str | None) -> bool:
        return target is not None and target not in held and not folded.collisions(target) and unportable(
            registry.locator(target)) is None

    if free(kept) and registry.read(registry.locator(kept)).number == stated.number:
        return (f"to adopt it as {registry.entry_id(stated.number)}, the number its name states",
                _renamed_to(tracked, path, kept))
    if free(unnumbered) and registry.read(registry.locator(unnumbered)).kind == NOT_NUMBERED and \
            stated_number(registry.template.source, registry.prefix, registry.locator(unnumbered)) is None:
        return ("to adopt it under the counter's next number, its name stating none",
                _renamed_to(tracked, path, unnumbered))
    return ("rename it to a name stating no number, then adopt it there",
            f"{renaming(tracked, [path, NEW_PATH])} && tessr adopt <new path> --plan")


@dataclass(frozen=True)
class OffTemplate:
    """What the name of a file off a `"named"` template states (ADR-5.2, RUL-183.2): the prefix as declared, empty for
    a name that states none (`leading_number`), the number, and the title the name holds after it, None for none."""

    prefix: str
    number: int
    title: str | None


_SEPARATORS = ("-", "_", " ")


def states_prefix(registry: Registry, path: str) -> OffTemplate | None:
    """What the name of the file at `path` states as ADR-26.2.21 reads a name, for `registry`'s prefix or a Former
    prefix: it begins with the prefix, in its case or in lowercase, then `-`, `_` or a space, then digits reading a
    number of 1 or more; the title is what follows, one separator and `.md` dropped (`DEC-018-cache.md` states `DEC`,
    18 and `cache`; `dec_018.md` states `DEC` and 18; `dec-template.md` states nothing). None for a name that states
    none."""
    name = posixpath.basename(path)
    for prefix in registry.prefixes:
        for written in dict.fromkeys((prefix, prefix.lower())):
            if not name.startswith(written) or name[len(written):len(written) + 1] not in _SEPARATORS:
                continue
            rest = name[len(written) + 1:]
            digits = rest[:len(rest) - len(rest.lstrip("0123456789"))]
            number = number_of(digits)
            if not number:
                continue
            title = rest[len(digits):].removesuffix(".md")
            title = title[1:] if title[:1] in _SEPARATORS else title
            return OffTemplate(prefix, number, title or None)
    return None


def foreign_next(registry: Registry, path: str) -> str:
    """The `next:` of a candidate whose name states an id of another numbering (`states_foreign`, ADR-5.2): both
    ways out, the exclusion first, then the adoption's plan by its own path, never its folder's."""
    return (f"if it is no record of {registry.key}, exclude it (registries.{registry.key}.storage.exclude); "
            f"if it is: {adoption(path)}")


def leading_number(path: str) -> OffTemplate | None:
    """What a name that states no prefix states as a number (ADR-5.2, the name notice): digits reading a number of 1
    or more, then `-`, `_` or a space, then a title, then `.md` (`0019-use-redis.md` states 19 and `use-redis`). None
    for any other name, and for a year (`is_year`, ADR-4.2's year rule), which is read as no Entry's number."""
    name = posixpath.basename(path).removesuffix(".md")
    digits = name[:len(name) - len(name.lstrip("0123456789"))]
    title = name[len(digits) + 1:]
    number = number_of(digits)
    if not number or is_year(digits) or name[len(digits):len(digits) + 1] not in _SEPARATORS \
            or not title:
        return None
    return OffTemplate("", number, title)


def _off_named(registry: Registry, paths: Iterable[str]) -> list[str]:
    """The files among `paths` a `"named"` storage holds off its template (ADR-5.2): each markdown file where the
    template names files, at its depth under the storage path, not excluded, no draft, that the template does not
    name, in path order. None for any other storage."""
    if registry.is_file or not registry.by_template:
        return []
    return [path for path in sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape"))
            if registry.follows(path) and not registry.template_names(path)
            and registry.locator(path).count("/") + 1 == registry.template.depth]


def stating_off_template(registry: Registry, paths: Iterable[str]) -> list[tuple[str, OffTemplate]]:
    """The files among `paths` that state the prefix of a `"named"` storage off its template (ADR-5.2, RUL-183.2):
    each of `_off_named` whose name states the prefix or a Former prefix with a number (`states_prefix`), in path
    order, each with what it states."""
    return [(path, stated) for path in _off_named(registry, paths)
            if (stated := states_prefix(registry, path)) is not None]


def numbered_off_template(registry: Registry, judgement: Judgement,
                          paths: Iterable[str] | None = None) -> list[tuple[str, OffTemplate]]:
    """The name notice (ADR-5.2, beside RUL-183.2): each file of `_off_named` over the judged tree, or over `paths`
    when given, that is no Entry's file, whose name states no prefix (`states_prefix`) and starts with a number
    (`leading_number`), and whose number a Ledger row, an Entry or another candidate holds (`holder`) or that the
    rename to the template's rendering of that number may take (`_rendering`): each with that path and what its name
    states. No other Registry names such a file: rule S3 lets no storage hold a file at the depth a `"named"` template
    names files in its folder. A name such as `0019-use-redis.md` may be a record numbered another way, or a page that
    only starts with a number, so it is noticed, never refused."""
    entries = {entry.path for entry in judgement.entries.values() if entry.path is not None}
    held = judgement.tree.files(registry.path) if paths is None else paths
    out = []
    for path in _off_named(registry, held):
        stated = leading_number(path) if path not in entries and states_prefix(registry, path) is None else None
        if stated is not None and (holder(registry, judgement, path, stated.number) is not None
                                   or _rendering(registry, judgement, path, stated) is not None):
            out.append((path, stated))
    return out


def name_notice(registry: Registry, judgement: Judgement, path: str, stated: OffTemplate) -> dict[str, Any]:
    """One name notice (ADR-5.2): `{"path", "registry", "template", "target", "holder", "next"}`. Where the number
    `stated` is free, `holder` is null and the `next:` is the rename to `target`, then the adoption's plan there, since
    the file may be no record; where it is held, `holder` names its holder (`holder`), `target` is null, and the
    `next:` is the rename to a path the owner chooses, `<new path>`, then the adoption's plan there."""
    held = holder(registry, judgement, path, stated.number)
    target = _rendering(registry, judgement, path, stated)
    tracked = _tracked(judgement, path)
    return {"path": path, "registry": registry.key, "template": registry.template.source, "target": target,
            "holder": held,
            "next": f"rename it as {_template_in_next(registry)} names a record, then adopt it under its new name"
                    if not is_utf8(path) else _renamed_to(tracked, path, target) if target is not None else
                    f"rename it as {_template_in_next(registry)} names a record, then adopt it: {renaming(tracked, [path, NEW_PATH])} && "
                    "tessr adopt <new path> --plan"}


def _template_in_next(registry: Registry) -> str:
    source, parts = registry.template.source, registry.template.template.parts
    return pattern_in_next(source, [part for part in parts if isinstance(part, str)],
                           "its registry's file_name")


def holder(registry: Registry, judgement: Judgement, path: str, number: int) -> dict[str, str | None] | None:
    """Who holds `number` in the judged tree besides the file `path` (ADR-5.2's name notice), None when no Ledger row,
    Entry or other candidate holds it: `{"id", "path"}`, the file the tree holds for that number, an Entry's, else
    another candidate's; else `{"id", "path": None, "state"}`, the state of the Entry or Ledger row whose file the tree
    does not hold (`retired`, `removed`, `pending`)."""
    entry_id = registry.entry_id(number)
    entry = judgement.entries.get(number)
    if entry is not None and entry.path is not None:
        return {"id": entry_id, "path": entry.path}
    other = next((candidate for candidate in judgement.candidates
                  if candidate != path and _number_of(registry, candidate) == number), None)
    if other is not None:
        return {"id": entry_id, "path": other}
    row = judgement.head.row(number) if judgement.head is not None else None
    state = entry.state if entry is not None else row.state if row is not None else None
    return None if state is None else {"id": entry_id, "path": None, "state": state}


def off_template(registry: Registry, judgement: Judgement) -> list[tuple[str, OffTemplate]]:
    """`stating_off_template` over the files of the judged tree, an Entry's file aside, whose name C2 judges
    (`E-ENTRY-NAME`)."""
    entries = {entry.path for entry in judgement.entries.values() if entry.path is not None}
    return [(path, stated) for path, stated in stating_off_template(registry, judgement.tree.files(registry.path))
            if path not in entries]


def off_template_error(registry: Registry, judgement: Judgement, path: str, stated: OffTemplate) -> Diagnostic:
    """`E-FORM-NAME` of a file that states the prefix off a `"named"` template (ADR-5.2, RUL-183.2): the file is no
    record, and its `next:` renames it to the template's rendering of the number it states with the title its name
    held, adopting it there, while no Ledger row, Entry or other candidate holds that number and the target is free
    and portable (`mv -n` for a file the index does not hold), else to a name the template names or one that states no
    prefix; then its exclusion. A name that is no UTF-8 is `E-FORM-PORTABLE`."""
    if not is_utf8(path):
        return portability_error(registry, path)
    name = posixpath.basename(path)
    template = registry.template.source
    return _error("E-FORM-NAME", path,
                  f"the name states {stated.prefix} and the number {stated.number}, and the template of registry "
                  f"{registry.key}, {template}, does not name it, so the file is no record",
                  "a name the template names", name,
                  f"{_renaming(registry, judgement, path, stated)}; or exclude it "
                  f"(registries.{registry.key}.storage.exclude)", path)


def _renaming(registry: Registry, judgement: Judgement, path: str, stated: OffTemplate) -> str:
    """The rename `off_template_error`'s `next:` names first (ADR-5.2)."""
    target = _rendering(registry, judgement, path, stated)
    if target is not None:
        return (f"to adopt it as {registry.entry_id(stated.number)}, the number its name states: "
                f"{_renamed_to(_tracked(judgement, path), path, target)}")
    return f"rename it to a name {_template_in_next(registry)} names, or to one that states no {registry.prefix}"


def unnamed_error(registry: Registry, judgement: Judgement, path: str) -> Diagnostic:
    """`E-ADOPT-OUTSIDE` of a file of a `"named"` or a `"numbered"` storage whose name it does not read (ADR-5.2): its `next:` the rename to
    the template's rendering of the number its name states, with the prefix (`states_prefix`) or as its leading number
    (`leading_number`), and the adoption there, when the rename may take it (`_rendering`), else the rename to a name of
    the reader's choice. A name that is no UTF-8 is `E-FORM-PORTABLE`."""
    if not is_utf8(path):
        return portability_error(registry, path)
    stated = states_prefix(registry, path) or leading_number(path)
    target = _rendering(registry, judgement, path, stated) if stated is not None else None
    tracked = _tracked(judgement, path)
    remedy = (f"to adopt it as {registry.entry_id(stated.number)}, the number its name states: "
              f"{_renamed_to(tracked, path, target)}" if target is not None else
              f"rename it as {_template_in_next(registry)} names a record, then adopt it there: {renaming(tracked, [path, NEW_PATH])} "
              "&& tessr adopt <new path> --plan")
    held = f"its template, {registry.template.source}, names" if registry.by_template else "whose names hold a number"
    return _outside(path, f"registry {registry.key} holds only the files {held}", remedy)


def _renamed_to(tracked: bool, path: str, target: str) -> str:
    """The rename of `path` to `target` (`renaming`), then the plan of the adoption there."""
    return f"{renaming(tracked, [path, target])} && {adoption(target)}"


def _tracked(judgement: Judgement, path: str) -> bool:
    """Whether `git mv` renames `path` (`renaming`): not a file of the working tree that the index does not hold."""
    return not isinstance(judgement.tree, WorktreeTree) or judgement.tree.tracked(path)


def _rendering(registry: Registry, judgement: Judgement, path: str, stated: OffTemplate) -> str | None:
    """The template's rendering of the number `stated` with the title the name held (ADR-5.2): the path a file
    stating the prefix off a `"named"` template is renamed to, while no Ledger row, Entry or other candidate holds that
    number, the template holds no `{title}` or the name held one, and the target is free and portable; None
    otherwise."""
    held = judgement.tree.files(registry.path)
    if holder(registry, judgement, path, stated.number) is not None or (stated.title is None and _titled(registry)):
        return None
    target = registry.repo_path(registry.template.render_text(stated.number, stated.title or ""))
    if target in held or set(Folded(held).collisions(target)) - {path} \
            or unportable(registry.locator(target)) is not None \
            or registry.read(registry.locator(target)).number != stated.number:
        return None
    return target


def _titled(registry: Registry) -> bool:
    return any(isinstance(part, Field) and part.kind == "title" for part in registry.template.template.parts)


def _number_of(registry: Registry, path: str) -> int | None:
    """The number a candidate's name gives or states: the declared template's, else the first candidate template's
    (`stated_number`); None for neither."""
    outcome = registry.read(registry.locator(path))
    if outcome.kind == NUMBERED:
        return outcome.number
    stated = stated_number(registry.template.source, registry.prefix, registry.locator(path))
    return stated.number if stated is not None else None


def _declarable(registry: Registry, stated: Stated, candidates: list[str], head: LedgerHead | None) -> bool:
    """Whether the `next` of `E-ADOPT-NAME-NUMBER` may name `stated.template` (ADR-5.2): declared, it gives no number
    to two of the storage's `candidates` and refuses none of them, the number it reads from the refused file is no
    year (ADR-4.2's year rule), and no row of the Ledger (`head`, as last fetched) holds that number, so the `next`, run
    as printed, never leads to `E-CONVERGE-DUPLICATE` or `E-ADOPT-NUMBER-TAKEN` nor grants a year as an id. Other
    candidates may stay unnumbered."""
    if is_year(stated.digits) or head is not None and head.row(stated.number) is not None:
        return False
    bound = parse_template(stated.template).bind(registry.prefix, registry.former)
    numbers: set[int] = set()
    for path in candidates:
        outcome = bound.parse(registry.locator(path))
        if outcome.kind == REFUSED or (outcome.kind == NUMBERED and outcome.number in numbers):
            return False
        if outcome.kind == NUMBERED:
            numbers.add(outcome.number)
    return True


def _standing_row(registry: Registry, head: LedgerHead | None, number: int | None) -> Row | None:
    """The row of `number`, None for none and for a removed one of a durable registry, whose document may come back: `assign`
    says whose it is."""
    row = head.row(number) if head is not None and number is not None else None
    return None if row is not None and row.state == REMOVED and not registry.is_temporary else row


def _check_names(registry: Registry, judgement: Judgement, paths: list[str], default_ref: str) -> list[Diagnostic]:
    errors: list[Diagnostic] = []
    numbers: dict[int, list[str]] = {}
    head = judgement.head
    for path in filter(is_utf8, paths):  # any other name is `E-FORM-PORTABLE`'s alone
        outcome = registry.read(registry.locator(path))
        if outcome.kind == REFUSED:
            errors.append(refused_name_error(registry, path, outcome))
        elif outcome.kind == NOT_NUMBERED:
            stated = stated_number(registry.template.source, registry.prefix, registry.locator(path))
            if stated is not None:
                errors.append(_name_number_error(registry, judgement, path, stated))
        elif outcome.kind == NUMBERED:
            numbers.setdefault(outcome.number, []).append(path)
            row = _standing_row(registry, head, outcome.number)
            if path in judgement.seconds:
                errors.append(judgement.seconds[path].error("E-ADOPT-NUMBER-TAKEN", path, default_ref))
            elif row is not None:
                entry = judgement.entries.get(outcome.number)
                errors.append(_error("E-ADOPT-NUMBER-TAKEN", path, "the number its name states already has a ledger row",
                                     f"a number without a row in registry {registry.key}",
                                     f"{registry.entry_id(outcome.number)} recorded at {row.locator} ({row.state})",
                                     taken_next(registry, outcome.number, path,
                                                entry is not None and entry.state == UNBOUND, row.state == RELEASED)))
    for number, holders in sorted(numbers.items()):
        if len(holders) > 1:
            for path in holders:
                errors.append(_error("E-ADOPT-DUPLICATE", path, "two files carry the same number",
                                     "one file per number", f"{registry.entry_id(number)} in " + " and ".join(holders),
                                     "renumber or remove one file of the pair"))
    folded = Folded(judgement.candidates)
    candidates = set(judgement.candidates)
    files = Folded(path for path in judgement.tree.files(registry.path) if path not in candidates)
    for path in paths:
        others = folded.collisions(path)
        if others:
            errors.append(_error("E-ADOPT-CASE", path,
                                 "another candidate equals this path under case folding or NFC normalisation",
                                 "paths that differ on a case-insensitive filesystem", ", ".join([path, *others]),
                                 "rename one of the files"))
        portable = portability_error(registry, path, files)
        if portable is not None:
            errors.append(portable)
    return errors


# -- relink, retire, record-move --------------------------------------------------------------------------

def relink_check(registry: Registry, judgement: Judgement, number: int, path: str, given_back: bool = False,
                 names: ChangedNames | None = None) -> None:
    """Check `relink <id> <path>` against the working tree: an unbound or pending entry, or one the tree binds whose number
    is `given_back` to the document that landed under it (`converge.landed_instead`), and the path an unregistered
    candidate of the same registry, a file or a row, which `names`, the registry's change of names, says is no other
    entry's document, no text left beside another's home and no file the branch did not create, nor a second document at
    the place of an entry that landed or is retired (ADR-5.2); `E-RELINK-STATE` or `E-RELINK-TARGET` otherwise."""
    entry_id = registry.entry_id(number)
    owner = names.documents.get(path, number) if names is not None else number
    if owner != number and names.next_of(path) is not None:
        raise fail("E-RELINK-TARGET", path, f"the target cannot become {entry_id}",
                   f"{entry_id}'s own document", f"{registry.entry_id(owner)}'s document",
                   names.next_for(number) or names.next_of(path))
    if names is not None and path in names.inherited:
        raise fail("E-RELINK-TARGET", path, f"the target cannot become {entry_id}", "a file this branch created",
                   f"a file {names.default_ref} changed since this branch forked", names.merge_next)
    if names is not None and names.beside.get(path, number) != number:
        raise fail("E-RELINK-TARGET", path, f"the target cannot become {entry_id}", f"{entry_id}'s own document",
                   f"the text of {registry.entry_id(names.beside[path])}{names.bound_said(path)}", names.beside_next(path))
    second = judgement.seconds.get(path)
    if second is not None and second.number == number and not second.relinks:
        raise fail("E-RELINK-TARGET", path, f"the target cannot become {entry_id}", f"{entry_id}'s document",
                   literal(second.title), second.next)
    entry = judgement.entries.get(number)
    if entry is not None and entry.state == RELEASED:
        raise fail("E-RELINK-STATE", entry_id, "a released entry never binds again", "an unbound or pending entry",
                   f"{entry_id} released",
                   f"adopt the document, which receives a new id: {adoption(path)}")
    if entry is None or not (entry.state in (UNBOUND, PENDING) or given_back and entry.resolves
                             or entry.state == BOUND and judgement.untold(number, path)):
        state = "unknown" if entry is None else entry.state
        raise fail("E-RELINK-STATE", entry_id, "only an unbound or pending entry can be relinked",
                   "an unbound or pending entry", f"{entry_id} {state}",
                   f"relink an entry whose file is gone, or that is pending; to see its state: tessr resolve {entry_id}")
    if registry.is_file:
        _relink_target_row(registry, judgement, number, path)
        return
    why = None
    if not registry.contains(path):
        why = f"a path outside registry {registry.key}"
    elif not registry.is_candidate(path):
        why = "an excluded path, or not a markdown candidate"
    elif path not in judgement.candidates:
        why = "no candidate file in the working tree"
    elif judgement.owner_of(path) is not None and (names is None or path not in names.astray or names.stands.get(number) != [path]):
        owner = judgement.owner_of(path)
        why = f"a file of {owner.entry_id} ({owner.state})"
    else:
        outcome = registry.read(registry.locator(path))
        if outcome.kind == REFUSED or (outcome.kind == NUMBERED and outcome.number != number):
            why = f"a name the template numbers {outcome.digits}, not {number}"
    if why is not None:
        raise fail("E-RELINK-TARGET", path, f"the target cannot become {entry_id}",
                   f"an unregistered candidate of registry {registry.key}", why,
                   "name an unregistered .md file of the same registry")


def _relink_target_row(registry: Registry, judgement: Judgement, number: int, member: str) -> None:
    entry_id = registry.entry_id(number)
    why = None
    if member not in judgement.candidates:
        why = f"no row {member} in the working tree (a row is named <file>#<key>)"
    elif judgement.owner_of(member) is not None:
        owner = judgement.owner_of(member)
        why = f"a row of {owner.entry_id} ({owner.state})"
    else:
        row = judgement.rows.find(registry.locator(member)[len(LOCATOR_MARK):])
        if row.number is not None and row.number != number:
            why = f"a row whose id is {registry.entry_id(row.number)}, not {entry_id}"
    if why is not None:
        raise fail("E-RELINK-TARGET", member, f"the target cannot become {entry_id}",
                   f"an unregistered row of registry {registry.key}", why,
                   f"name an unregistered row of {file_in_next(registry.path)} as {file_in_next(registry.path)}#<key>")


def retire_check(registry: Registry, head: LedgerHead | None, number: int, by: str | None = None) -> Row:
    """The row `retire` changes: an active one; with `--by`, also a retired one, whose successor `--by`
    records, the first or a correction, the one change a retired entry admits."""
    entry_id = registry.entry_id(number)
    row = head.row(number) if head is not None else None
    if row is not None and row.state == RETIRED and by is not None:
        return row
    if row is None or row.state != ACTIVE:
        raise fail("E-RETIRE-STATE", entry_id, "only an active entry can be retired",
                   "an active entry, or with --by a retired one",
                   f"{entry_id} {'never allocated' if row is None else 'already ' + row.state}",
                   "name an allocated, active entry")
    return row


def retire_op(number: int, reason: str) -> str:
    return f"retire {number}{' ' + reason if reason else ''}\n"


def moves_of(judgement: Judgement, tree_blobs: dict[str, str], states: tuple[str, ...] = (FOLLOWED, OTHER_KIND)
             ) -> list[Row]:
    """The rows `sync` records as moved: every entry followed on the default branch, and every entry bound
    there by a locator of the other storage kind, recorded at its new file or row; no number is granted.
    With `states` `(RELINKED,)`, every entry a `relink` line of the default branch's moves file binds."""
    moved = []
    for number in sorted(judgement.entries):
        entry = judgement.entries[number]
        if entry.state not in states or not is_utf8(entry.path or ""):  # no row can hold such a name (ADR-4.2)
            continue
        if entry.key is not None and entry.state == RELINKED:
            row = judgement.rows.find(entry.key)
            blob = judgement.tree.git.object_oid("blob", judgement.data[row.start:row.end])
            moved.append(Row(number, ACTIVE, LOCATOR_MARK + entry.key, blob))
        elif entry.state in (FOLLOWED, RELINKED) or (entry.state == OTHER_KIND and entry.key is None):
            moved.append(Row(number, ACTIVE, judgement.registry.locator(entry.path), tree_blobs[entry.path]))
        elif entry.state == OTHER_KIND:
            row = judgement.rows.find(entry.key)
            blob = judgement.tree.git.object_oid("blob", judgement.data[row.start:row.end])
            moved.append(Row(number, ACTIVE, LOCATOR_MARK + entry.key, blob))
    return moved

