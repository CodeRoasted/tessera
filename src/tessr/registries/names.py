"""The global registry's names (ADR-23): their grammar, their collision, the rows of the declaring files that
declare them, and their states in a judged tree.

- **A declaring row** is a body row of a table of a declaring file whose header holds exactly one cell equal to the
  name column. Its name cell's plain text is its primary name; its aliases cell (when the configuration names an
  aliases column and the table holds it) holds its aliases, separated by `, `. Its other cells are its meaning.
- **The grammar** (`shape_refusal`): NFC, 2 to 64 code points, a word character (`slug.word_character`) first and
  last, inside only word characters, `-` `.` `'` `/` `+` `&` and single spaces between two word characters, and no
  address of a declared prefix, provisional id or zero-padded lookalike.
- **Collision** (`name_key`): two names collide when their slugs are equal under the project's slug policy, which
  folds case. Names of one row may collide with each other; names of two rows may not (`E-NAME-DUPLICATE`).
- **A registry is an entry by its `names`** (ADR-23.2.6): its table in the configuration that judges the tree is its
  entry's declaring row when its `names` lists a name, the first its primary name, each located at the line of
  `.tessera/registries.toml` that writes it; its `description` is the entry's meaning. Its `title` is a display
  string, no name: a registry whose `names` is absent or empty is no entry.
- **States in a judged tree T.** A global entry is bound by its names: bound where a row of T declares one of them,
  pending where no version of a declaring file in T's history declared one, unbound otherwise, an active entry to which
  no name is bound included. A name the ledger
  binds `active` that T does not declare is pending or `E-NAME-UNBOUND` by the same history; a name T declares that
  no ledger row binds is `E-NAME-UNREGISTERED`, refused in a staged tree and a commit, allowed in the working tree.
  The history is one pass over every version of the declaring files that a commit reachable from T holds, cached
  per tip in the derived index."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from ..config.config import GLOBAL_KEY, REGISTRIES_FILE, DesiredState, GlobalRegistry
from ..config.positions import string_positions
from ..documents import address as grammar
from ..documents.markdown import (TableCell, cells_under, parse, plain_text, plain_text_sources, split_lines,
                                  table_rows)
from ..foundation import leftout, toml
from ..foundation.errors import (Diagnostic, TesseraError, adoption, branch_in_next, in_next, literal, name_in_next,
                                 operand, quoted)
from ..foundation.gitio import Git, failed
from ..foundation.slug import nfc, slug, word_character
from . import moves as moving
from .entries import BOUND, PENDING, UNBOUND
from .index import DerivedIndex
from .ledger import ACTIVE, RELEASED, RETIRED, BuiltCommit, LedgerHead, NameBinding, Row, successors, with_names
from .shown import History, drafted_places
from .trees import DEFAULT, CommitTree, Tree, index_beneath, merge_heads, parse_raw

NAME_MIN = 2
NAME_MAX = 64
INNER = frozenset("-.'/+&")
ALIAS_SEPARATOR = ", "
_ADDRESS_SHAPED = r"-(?:draft-[0-9a-f]{6}-)?[0-9]+(?:\..*)?\Z"


def shape_refusal(name: str, prefixes: list[str]) -> str | None:
    """Why `name` breaks the name grammar (ADR-23.2.2), None when it keeps it. `prefixes` are the declared prefixes,
    the global registry's among them."""
    if name != nfc(name):
        return "it is not in NFC"
    if not NAME_MIN <= len(name) <= NAME_MAX:
        return f"it holds {len(name)} code points, not {NAME_MIN} to {NAME_MAX}"
    if not word_character(name[0]) or not word_character(name[-1]):
        return "it does not begin and end with a word character"
    for index, char in enumerate(name[1:-1], start=1):
        if char == " ":
            if not (word_character(name[index - 1]) and word_character(name[index + 1])):
                return "a space stands next to a character other than a word character"
        elif not word_character(char) and char not in INNER:
            return f"it holds {literal(char)}, which is neither a word character nor one of - . ' / + &"
    if prefixes:
        alternatives = "|".join(re.escape(prefix) for prefix in sorted(prefixes, key=lambda p: (-len(p), p)))
        if re.match(rf"(?:{alternatives}){_ADDRESS_SHAPED}", name):
            return "it reads as an address, a provisional id or a zero-padded lookalike of a declared prefix"
    return None


def name_key(name: str, slugs: str) -> str:
    """What two colliding names share: the slug of each, which folds case (ADR-23.2.2)."""
    return slug(name, slugs)


def ledger_primary(row: Row, bindings: dict[str, NameBinding], slugs: str) -> str | None:
    """The primary name a global entry's ledger row records (ADR-34.2.8): of the names the record binds to its number,
    the one whose key its locator's fragment holds (`<file>#<primary name's key>`, ADR-23.2.2). None when no name
    does: a registry's row is located at the registry's key (ADR-23.2.6), which records no name, and the record
    keeps no order of its names but its bytes'."""
    fragment = row.locator.rpartition("#")[2]
    return next((name for name, bound in bindings.items()
                  if bound.number == row.number and name_key(name, slugs) == fragment), None)


@dataclass(frozen=True)
class DeclaredName:
    """One name a declaring row writes: the name, whether it is the row's primary name, and where it is written (the
    1-based line, and the 0-based character offsets in that line of its name cell's content for the primary name, of
    the alias's own characters for an alias)."""

    name: str
    primary: bool
    path: str
    line: int
    start: int
    end: int

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.start + 1}"


@dataclass(frozen=True)
class DeclaringRow:
    """One row of a declaring file: its file, its line, its names (the primary first), the character ranges of its
    name and aliases cells' contents in that line, which declare and cite nothing (ADR-23.2.1), the line of its
    table's header row, and its text as the table holds it, its global entry's node (ADR-23.2.8). A registry's table
    is one too (`registry_rows`): `registry` is then its key, its line its primary name's, and `meaning` its
    `description` with the first and last lines that write it."""

    path: str
    line: int
    names: tuple[DeclaredName, ...]
    cells: tuple[tuple[int, int], ...]
    header_line: int | None
    text: str
    registry: str | None = None
    meaning: tuple[int, int, str] | None = None

    @property
    def location(self) -> str:
        return self.names[0].location


def _aliases(cell: TableCell, path: str, line: int, offset: int) -> list[DeclaredName]:
    """The aliases an aliases cell declares, its plain text split at `ALIAS_SEPARATOR`, each located at the characters
    it is written in (`plain_text_sources`): from its first to past its last, both on the cell's line, whose content
    begins at character `offset`. An alias with no character (an empty part) is located where its part begins, or at
    the cell's start when the cell's plain text is empty."""
    plain, sources = plain_text_sources(cell.text, {})

    def column(index: int) -> int:
        return offset + (cell.offsets[sources[index]] if index < len(sources) else cell.start)

    out: list[DeclaredName] = []
    at = 0
    for alias in plain.split(ALIAS_SEPARATOR):
        start = column(at)
        end = column(at + len(alias) - 1) + 1 if alias else start
        out.append(DeclaredName(alias, False, path, line, start, end))
        at += len(alias) + len(ALIAS_SEPARATOR)
    return out


def declaring_rows(path: str, data: bytes | None, registry: GlobalRegistry) -> tuple[list[DeclaringRow], list[Diagnostic]]:
    """The declaring rows of one declaring file, in file order, and the rows refused `E-FORM-ROWS` (an empty name
    cell). An absent file declares nothing, nor does one left out because it could not be read (`UNREAD_ROWS`)."""
    if data is None:
        return [], []
    with leftout.reading(path, data):
        return _declaring_rows(path, data, registry)
    return UNREAD_ROWS


UNREAD_ROWS: tuple[list[DeclaringRow], list[Diagnostic]] = ([], [])
"""The declaring rows of a file no reader could read, told by its identity."""


def _declaring_rows(path: str, data: bytes, registry: GlobalRegistry) -> tuple[list[DeclaringRow], list[Diagnostic]]:
    document = parse(data, tables=True)
    rows: list[DeclaringRow] = []
    errors: list[Diagnostic] = []
    for block in document.root.children:
        if block.kind != "table":
            continue
        header, body = table_rows(block)
        names = [plain_text(cell.text, {}) for cell in header]
        if names.count(registry.column) != 1:
            continue
        name_index = names.index(registry.column)
        alias_index = (names.index(registry.aliases) if registry.aliases is not None and names.count(registry.aliases) == 1
                       else None)
        for content, written in body:
            cells = cells_under(header, written)
            cell = cells[name_index]
            primary = plain_text(cell.text, {}) if cell is not None else ""
            offset = content.column
            if primary == "":
                start = offset + (cell.start if cell is not None else len(content.text))
                errors.append(Diagnostic("E-FORM-ROWS", f"{path}:{content.line}:{start + 1}", "the name cell is empty",
                                         f"a name under column {registry.column}", "an empty cell",
                                         "write the entry's primary name in the cell, or remove the row", path=path))
                continue
            declared = [DeclaredName(primary, True, path, content.line, offset + cell.start, offset + cell.end)]
            ranges = [(offset + cell.start, offset + cell.end)]
            alias_cell = cells[alias_index] if alias_index is not None else None
            if alias_cell is not None and alias_cell.text != "":
                ranges.append((offset + alias_cell.start, offset + alias_cell.end))
                declared.extend(_aliases(alias_cell, path, content.line, offset))
            rows.append(DeclaringRow(path, content.line, tuple(declared), tuple(ranges), block.lines[0].line,
                                     content.text))
    return rows, errors


def registry_rows(state: DesiredState) -> list[DeclaringRow]:
    """Each registry of `state` that lists names as its global entry's declaring row (ADR-23.2.6), in key order: its
    `names`, the first its primary name, each located where `state`'s configuration file writes it, the row at its
    primary name's line; its node the title and names, so that `--changed` reads a registry added, retitled or renamed
    as a declaring row changed, and a changed description as no change of a name. A registry whose `names` is absent
    or empty is no entry: its title is a display string."""
    if not state.registries:
        return []
    positions = string_positions(state.source)
    rows = []
    for key, registry in sorted(state.registries.items()):
        if not registry.names:
            continue
        table = ("registries", key)
        declared = []
        for index, name in enumerate(registry.names):
            at, low, _, high = positions[table + ("names", index)]
            declared.append(DeclaredName(name, index == 0, REGISTRIES_FILE, at, low, high))
        line = declared[0].line
        meaning = None
        if registry.description is not None:
            first, _, last, _ = positions[table + ("description",)]
            meaning = (first, last, registry.description)
        text = "\n".join([f"[registries.{key}]", f"title = {registry.title}",
                          *(f"names = {name}" for name in registry.names)])
        rows.append(DeclaringRow(REGISTRIES_FILE, line, tuple(declared), (), None, text, key, meaning))
    return rows


def _path_order(row: DeclaringRow) -> tuple[bytes, int]:
    return row.path.encode("utf-8", "surrogateescape"), row.line


def registry_declarations(data: bytes | None) -> list[tuple[str, str, str]]:
    """What one version of the configuration file writes for registries (ADR-23.2.6), whatever the version's schema:
    `("names", <key>, <name>)` for each name of each `[registries.<key>]` table's `names`, and `("title", <key>,
    <title>)` for its `title`, a name only where a ledger binds it to that registry's entry (`registries_seen`). A
    version that does not parse as TOML declares nothing, and a value that is no string is no name."""
    try:
        document = toml.loads(data.decode("utf-8")) if data is not None else {}
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return []
    tables = document.get("registries")
    out: list[tuple[str, str, str]] = []
    for key, table in tables.items() if isinstance(tables, dict) else ():
        if not isinstance(table, dict):
            continue
        aliases = table.get("names")
        out.extend(("names", key, name) for name in (aliases if isinstance(aliases, list) else ())
                   if isinstance(name, str))
        if isinstance(table.get("title"), str):
            out.append(("title", key, table["title"]))
    return out


def global_declarations(data: bytes | None) -> list[tuple[str, str, str, str | None]]:
    """What one version of the configuration file declares of a global registry, whatever the version's schema: `(<key>,
    <file>, <column>, <aliases column or None>)` for each declaring file of its `[global]` table. A version that does
    not parse as TOML, or whose table names no column, declares nothing."""
    try:
        table = toml.loads(data.decode("utf-8")).get("global") if data is not None else None
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return []
    rows = table.get("rows") if isinstance(table, dict) else None
    if not isinstance(rows, dict) or not isinstance(rows.get("column"), str) or not isinstance(table.get("files"), list):
        return []
    key, aliases = table.get("key", GLOBAL_KEY), rows.get("aliases")
    return [(key, path, rows["column"], aliases if isinstance(aliases, str) else None) for path in table["files"]
            if isinstance(path, str) and isinstance(key, str)]


def registry_names(data: bytes | None) -> list[str]:
    """The names one version of the configuration file declares for registries: each `[registries.<key>]` table's
    `names` (`registry_declarations`)."""
    return [name for field_name, _, name in registry_declarations(data) if field_name == "names"]


# -- the judged tree --------------------------------------------------------------------------------------------

@dataclass
class NamesJudgement:
    """The global registry judged in one tree: its declaring rows in path then line order, their form refusals, each
    ledger entry's state (bound, pending, unbound, or retired), the names the declaring files held on the tree's
    history with the file that held each last (read when an entry or an active or retired name is not declared), the
    head judged against, and the released names the tree and the default branch's tree both declare (`held`): a
    release not in effect in this tree yet, each read as a retired name the tree declares (ADR-23.2.4)."""

    registry: GlobalRegistry
    head: LedgerHead | None
    label: str
    config: bytes | None = None
    rows: list[DeclaringRow] = field(default_factory=list)
    errors: list[Diagnostic] = field(default_factory=list)
    entries: dict[int, str] = field(default_factory=dict)
    seen: dict[str, str] = field(default_factory=dict)
    held: frozenset[str] = frozenset()
    unrestored: frozenset[str] = frozenset()
    """The active names a restore returned that neither the tree nor the default branch's tree declares: a restore
    not in effect in this tree, each read in the state it was restored from (ADR-34.2.3)."""
    default_names: frozenset[str] = frozenset()
    """The active names this tree's history declared and it declares no more that the default branch's tree, as last
    fetched, declares (`default_declared`) and the merge base of the two does not: a branch behind a name the default
    branch declared again, as a restore returns it, which a merge of that branch brings back, so its `E-NAME-UNBOUND`
    names that merge first (ADR-34.2.3)."""
    landed: frozenset[int] = frozenset()
    """The unbound entries the default branch's tree, as last fetched, declares (`default_declared`): their findings
    name the restore of their declaration alone, never their retirement, which would end a record that branch holds
    (ADR-5.2)."""
    declaring: tuple[list[DeclaringRow], LedgerHead | None, frozenset[str], dict[int, DeclaringRow]] | None = field(
        default=None, repr=False, compare=False)
    """Each entry's declaring row (`row_of`), with the rows, head and held names it was read from."""
    split: dict[str, tuple[bytes, list[Any]]] = field(default_factory=dict, repr=False, compare=False)
    """Each declaring file's lines as `resolution.global_row` last split them, with the bytes they were split from:
    reused only for those very bytes, so a file is split once per judgement however many rows are read in it."""

    @property
    def counted(self) -> bool:
        """Whether its numbers only count the rows (`check.Counted`): its head is the creation's, not a Ledger's. What
        puts a name beside a number asks this first."""
        return self.head is not None and self.head.projected

    def declared(self) -> dict[str, DeclaredName]:
        """Each name the tree declares, at its first declaration."""
        out: dict[str, DeclaredName] = {}
        for row in self.rows:
            for declared in row.names:
                out.setdefault(declared.name, declared)
        return out

    def bindings(self) -> dict[str, NameBinding]:
        """The names record as this tree reads it: each name `held` read as retired, its successor kept; each name
        `unrestored` read in the state it was restored from, which it keeps as `restored_from`."""
        if self.head is None:
            return {}
        return {bound.name: replace(bound, state=RETIRED) if bound.name in self.held
                else replace(bound, state=bound.restored_from) if bound.name in self.unrestored else bound
                for bound in self.head.names}

    def unnumbered(self) -> list[DeclaringRow]:
        """The rows of the declaring files of which the ledger holds no name, in path then line order."""
        bound = self.bindings()
        return [row for row in self.rows if row.registry is None
                and not any(declared.name in bound for declared in row.names)]

    def row_of(self, number: int) -> DeclaringRow | None:
        """The row declaring entry `number` in this tree: the first, in path then line order, holding a name the ledger
        binds to it and has not released (a released name binds nothing); None when no row does. Every entry's row is
        found in one pass over the rows, the first time one is asked for, and kept with the rows and bindings it was
        read from."""
        kept = self.declaring
        if kept is None or kept[0] is not self.rows or kept[1] is not self.head or kept[2] != self.held | self.unrestored:
            bindings = self.bindings()
            found: dict[int, DeclaringRow] = {}
            for row in self.rows:
                for declared in row.names:
                    bound = bindings.get(declared.name)
                    if bound is not None and bound.state != RELEASED:
                        found.setdefault(bound.number, row)
            kept = (self.rows, self.head, self.held | self.unrestored, found)
            if not failed():
                self.declaring = kept
        return kept[3].get(number)


def _rows_as_recorded(path: str, head: LedgerHead | None, slugs: str) -> list[DeclaringRow]:
    """The rows the Ledger records in the declaring file at `path`: what stands for its rows where a reader failed on the
    file (ADR-draft-32c1f8-13.2.5), so that no name is refused for want of reading it. Each is at the file's first line,
    and holds the names the Ledger binds to its number and has not released."""
    if head is None:
        return []
    bindings = {bound.name: bound for bound in head.names}
    rows = []
    for row in head.rows:
        if row.locator.rpartition("#")[0] != path:
            continue
        primary = ledger_primary(row, bindings, slugs)
        names = [name for name, bound in bindings.items() if bound.number == row.number and bound.state != RELEASED]
        names.sort(key=lambda name: name != primary)
        if names:
            rows.append(DeclaringRow(path, 1, tuple(DeclaredName(name, at == 0, path, 1, 0, 0)
                                                    for at, name in enumerate(names)), (), None, ""))
    return rows


@leftout.of_tree(3)
def judge_names(git: Git, state: DesiredState, head: LedgerHead | None, tree: Tree,
                index: DerivedIndex) -> NamesJudgement:
    """The global registry of `state`, the configuration that judges `tree`, in `tree` against the ledger head `head`
    (None: no ledger, every name unregistered): the rows of its declaring files and the registries of `state`
    (`registry_rows`), in path then line order. A released name the tree declares is read as a retired name it
    declares while the default branch's tree declares it too (`default_declared`), and as released otherwise
    (ADR-23.2.4)."""
    registry = state.names
    judgement = NamesJudgement(registry, head, tree.label, state.source)
    contents = tree.read_many(list(registry.files))
    rows = registry_rows(state)
    for path in sorted(registry.files, key=lambda name: name.encode("utf-8", "surrogateescape")):
        found = declaring_rows(path, contents.get(path), registry)
        judgement.errors.extend(found[1])
        rows.extend(_rows_as_recorded(path, head, state.slugs) if found is UNREAD_ROWS else found[0])
    judgement.rows = sorted(rows, key=_path_order)
    declared = set(judgement.declared())
    released = {bound.name for bound in (head.names if head is not None else ()) if bound.state == RELEASED}
    if released & declared:
        judgement.held = frozenset(released & declared & default_declared(git, state, registry))
    restored = {bound.name for bound in (head.names if head is not None else ())
                if bound.state == ACTIVE and bound.restored_from} - declared
    if restored:
        judgement.unrestored = frozenset(restored - default_declared(git, state, registry))
    bindings = judgement.bindings()
    absent = {bound.number for bound in bindings.values()} - {bindings[name].number for name in declared
                                                               if name in bindings
                                                               and bindings[name].state != RELEASED}
    held_absent = [bound.name for bound in bindings.values()
                   if bound.state in (ACTIVE, RETIRED) and bound.name not in declared]
    if absent or held_absent:
        judgement.seen = names_seen(git, registry, tree, index)
        for name in _drafted_names(git, state, head, tree, [
                bound for bound in bindings.values() if bound.name in judgement.seen and bound.name not in declared]):
            del judgement.seen[name]
        judgement.seen.update(registries_seen(git, tree, index, head))
    gone = {name for name in held_absent if bindings[name].state == ACTIVE and name in judgement.seen}
    landing = gone & default_declared(git, state, registry) if gone else set()
    if landing:
        base = git.merge_base(tree.commit, state.coordinate) if tree.commit is not None else None
        judgement.default_names = frozenset(landing - declared_at(git, base, registry))
    by_number: dict[int, list[str]] = {}
    for bound in bindings.values():
        by_number.setdefault(bound.number, []).append(bound.name)
    for row in head.rows if head is not None else ():
        names = by_number.get(row.number, [])
        if row.state == RETIRED or unrestored_entry(judgement, bindings, names):
            judgement.entries[row.number] = RETIRED
        elif not names:
            judgement.entries[row.number] = UNBOUND
        elif row.number not in absent:
            judgement.entries[row.number] = BOUND
        else:
            judgement.entries[row.number] = UNBOUND if any(name in judgement.seen for name in names) else PENDING
    unbound = [number for number, held in judgement.entries.items() if held == UNBOUND]
    if unbound:
        landed = default_declared(git, state, registry)
        judgement.landed = frozenset(number for number in unbound if any(
            bindings[name].state != RELEASED and name in landed for name in by_number.get(number, ())))
    return judgement


def name_state(judgement: NamesJudgement, bound: NameBinding) -> dict[str, Any]:
    """A name's state as the judged tree reads it (ADR-34.2.8), `bound` from `bindings()`: `{"name", "state",
    "successor", "restored_from"}`, `successor` null when none is recorded; for a restore not in effect in the tree
    (`unrestored`), `state` is the ledger's, `active`, and `restored_from` the state the tree reads it in, null
    otherwise."""
    unrestored = bound.name in judgement.unrestored
    return {"name": bound.name, "state": ACTIVE if unrestored else bound.state, "successor": bound.successor or None,
            "restored_from": bound.restored_from if unrestored else None}


def unrestored_entry(judgement: NamesJudgement, bindings: dict[str, NameBinding], names: list[str]) -> bool:
    """Whether a global entry whose row is active is read retired in the judged tree, as before the restore that
    returned it with a name (ADR-34.2.3): one of its names is a restore not in effect there (`unrestored`), and none
    of them reads active."""
    return any(name in judgement.unrestored for name in names) and all(
        bindings[name].state != ACTIVE for name in names)


def changed_entries(judged: NamesJudgement, base: NamesJudgement) -> set[int]:
    """The global entries whose node a change from the tree `base` judged to the tree `judged` judged changes
    (ADR-23.2.8): each entry a row declares in one tree and none in the other, or whose rows' files or texts differ
    between them; an entry's rows are those holding a name the ledger binds to it, each tree read with the head it is
    judged against: the one recorded head in both, so a ledger act changes no node, and where the Ledger is absent each
    tree's own projection, which may give a name another number."""
    def nodes(judgement: NamesJudgement) -> dict[int, list[tuple[str, str]]]:
        bindings = judgement.bindings()
        out: dict[int, list[tuple[str, str]]] = {}
        for row in judgement.rows:
            for number in sorted({bindings[declared.name].number for declared in row.names
                                  if declared.name in bindings}):
                out.setdefault(number, []).append((row.path, row.text))
        return out

    before, after = nodes(base), nodes(judged)
    return {number for number in before.keys() | after.keys() if before.get(number) != after.get(number)}


def _drafted_names(git: Git, state: DesiredState, head: LedgerHead, tree: Tree, gone: list[NameBinding]) -> set[str]:
    """The names `gone` from `tree` that its history shows only in rows a `draft` line names, under an id the `map` does not
    give the name's Entry (ADR-34.2.9): another document's, so that Entry stays pending."""
    registry = state.names

    def rows(path: str, data: bytes) -> dict[str, str]:
        return {declared.name: name_key(row.names[0].name, state.slugs)
                for row in declaring_rows(path, data, registry)[0] for declared in row.names}

    found = drafted_places(History.of(git, tree, linear=False), {
        (path, bound.name): registry.entry_id(bound.number) for path in registry.files for bound in gone},
        head.drafts, state.as_declared, rows) if gone else {}
    return {name for _, name in found} - {name for (_, name), own in found.items() if own is not None}


def _tips(git: Git, tree: Tree) -> tuple[str, ...]:
    """The commits the judged tree's history is read from (`names_seen`)."""
    if tree.commit is None:
        return ()
    return (tree.commit, *(merge_heads(git) if tree.kind in ("index", "worktree") else ()))


def _versions(git: Git, tips: tuple[str, ...], path: str) -> list[tuple[str, bytes]]:
    """Every version of `path` a commit reachable from `tips` holds, each with a commit that wrote it. `--full-history`
    keeps git from following one parent of a merge whose file equals that parent's, the simplification that would drop
    the side a merge brought."""
    out = git.check("log", "--full-history", "--diff-merges=first-parent", "--root", "--raw",
                    "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", *tips, "--", path).stdout
    wrote = {record.new_blob: token[:end].decode("ascii") for token in out.split(b"\x01")[1:]
             for end in [token.index(b"\0")] for record in parse_raw(token[end:])
             if record.status in ("A", "M", "T") and record.new_mode.startswith("100")}
    found = git.read_objects(sorted(wrote)) if wrote else {}
    return [(wrote[blob], found[blob][1]) for blob in sorted(wrote) if found.get(blob)]


def _configurations(git: Git, tips: tuple[str, ...], index: DerivedIndex) -> dict[str, list[tuple]]:
    """What the versions of the configuration file in the history of `tips` declare: under `registries`, each name and
    title of a registry (`registry_declarations`); under `global`, each declaring file of a global registry with the
    columns its rows were read by (`global_declarations`)."""
    if not tips:
        return {"registries": [], "global": []}
    key = {"tips": list(tips), "path": REGISTRIES_FILE, "declares": ["registries", "global"]}
    cached = index.get("name-history", key)
    if cached is None:
        versions = _versions(git, tips, REGISTRIES_FILE)
        cached = {"registries": sorted({item for _, data in versions for item in registry_declarations(data)}),
                  "global": sorted({item for _, data in versions for item in global_declarations(data)},
                                   key=lambda item: (*item[:3], item[3] or ""))}
        index.put("name-history", key, {kind: [list(item) for item in items] for kind, items in cached.items()})
    return {kind: [tuple(item) for item in items] for kind, items in cached.items()}


def names_seen(git: Git, registry: GlobalRegistry, tree: Tree, index: DerivedIndex) -> dict[str, str]:
    """Every name a declaring file declared in the judged tree's history (ADR-23.2.2), with the declaring file that
    held it, the later file in path order when two did, a file `registry` still lists before one it no longer does. The
    history is every commit reachable from the judged commit, the other side of a merge as much as its first parent;
    beneath a staged or working tree, from `HEAD` and, during a merge, each `MERGE_HEAD` (AC-243), and the staged files
    count too. The declaring files are those of every version of the configuration in that history, each read by the
    columns that version named, beside those `registry` declares now: a file or a column the configuration has since
    dropped declared its names all the same, and what a commit's history declared stays declared in its descendants."""
    seen: dict[str, str] = {}
    tips = _tips(git, tree)
    read = {(path, registry.column, registry.aliases) for path in registry.files}
    read |= {(path, column, aliases) for key, path, column, aliases in _configurations(git, tips, index)["global"]
             if key == registry.key}
    for path, column, aliases in sorted(read, key=lambda item: (item[0] in registry.files,
                                                                item[0].encode("utf-8", "surrogateescape"), item[1],
                                                                item[2] or "")):
        names: set[str] = set()
        reader = replace(registry, column=column, aliases=aliases)
        if tips:
            key = {"tips": list(tips), "path": path, "column": column, "aliases": aliases}
            cached = index.get("name-history", key)
            if cached is None:
                whole = leftout.whole()
                cached = sorted({declared.name for commit, data in _versions(git, tips, path)
                                 for row in _rows_at(commit, path, data, reader) for declared in row.names})
                if whole():
                    index.put("name-history", key, cached)
            names.update(cached)
        if tree.kind in ("index", "worktree") and path in registry.files:
            staged = index_beneath(git, tree)
            with leftout.of(staged):
                names.update(declared.name for row in declaring_rows(path, staged.read_many([path]).get(path), registry)[0]
                             for declared in row.names)
        seen.update((name, path) for name in names)
    return seen


def _rows_at(commit: str, path: str, data: bytes | None, reader: GlobalRegistry) -> list[DeclaringRow]:
    """The declaring rows of the version `data` of the file at `path`, that of `commit`."""
    with leftout.older(commit):
        return declaring_rows(path, data, reader)[0]


def registries_seen(git: Git, tree: Tree, index: DerivedIndex, head: LedgerHead | None) -> dict[str, str]:
    """Every name a version of the configuration file in the judged tree's history declared for a registry, each held
    by `.tessera/registries.toml`: the same history as `names_seen`'s. A version declares each name of a table's
    `names`, and its `title` only where `head` binds that exact title to that registry's entry, the row located at
    `.tessera/registries.toml#<key>`: a title bound before the rule that made a title a display string. A title `head`
    binds to no entry, or to another, is no name in any version (ADR-23.2.6)."""
    written: set[tuple[str, str, str]] = set(_configurations(git, _tips(git, tree), index)["registries"])
    if tree.kind in ("index", "worktree"):
        staged = index_beneath(git, tree)
        written.update(registry_declarations(staged.read_many([REGISTRIES_FILE]).get(REGISTRIES_FILE)))
    entries: dict[str, set[int]] = {}
    for row in head.rows if head is not None else ():
        entries.setdefault(row.locator, set()).add(row.number)
    bound = {binding.name: binding.number for binding in head.names} if head is not None else {}
    return {name: REGISTRIES_FILE for field_name, key, name in written
            if field_name == "names" or bound.get(name) in entries.get(f"{REGISTRIES_FILE}#{key}", set())}


def entry_unbound(judgement: NamesJudgement, number: int, remedy: str | None = None) -> Diagnostic:
    """`E-ENTRY-UNBOUND` for an unbound global entry: located at the declaring file that last held one of its names,
    the first declaring file when the history names none. Its `next:` is `remedy` (a rename's act, or a bound
    title's); else to restore the entry's declaration (a registry's table or a declaring row) or to retire the entry
    (ADR-23.2.2), the restore alone when the default branch declares it (ADR-5.2). Every reader of an unbound global entry, `check`, `resolve` and `brief`, takes its refusal from
    here."""
    registry = judgement.registry
    names = sorted(bound.name for bound in judgement.bindings().values() if bound.number == number)
    where = next((judgement.seen[name] for name in names if name in judgement.seen), registry.files[0])
    entry = registry.entry_id(number)
    if remedy is None:
        remedy = _unbound_remedy(judgement, number, where)
    holder, declarer = ("registry", "registry") if where == REGISTRIES_FILE else ("row", "declaring row")
    found = ", ".join(map(literal, names)) + " declared nowhere" if names else "no name bound to it"
    return Diagnostic("E-ENTRY-UNBOUND", where, f"{entry} is unbound in the {judgement.label} tree: "
                      f"no {declarer} declares any of its names",
                      f"a {holder} declaring one of its names", found, remedy, path=where,
                      about=("E-ENTRY-UNBOUND", registry.key, number))


def _unbound_remedy(judgement: NamesJudgement, number: int, where: str) -> str:
    """How an unbound global entry is mended, its declaration last held at `where`: restored, or the entry retired; the
    restore alone when the default branch declares it (`NamesJudgement.landed`, ADR-5.2)."""
    if number in judgement.landed:
        return _restore_entry(where)
    return f"to keep it: {_restore_entry(where)}; to end it, drafted: tessr retire {judgement.registry.entry_id(number)}"


def _restore_entry(where: str) -> str:
    """How an entry's declaration is restored where it was last declared: its registry's table, or its row."""
    if where == REGISTRIES_FILE:
        return f"restore its registry in {REGISTRIES_FILE}"
    return "restore its row in a declaring file"


def bound_titles(state: DesiredState, judgement: NamesJudgement) -> dict[str, tuple[str, str]]:
    """Each name the ledger binds `active` to a registry's entry (its row located at `.tessera/registries.toml#<key>`)
    that the registry's `names` does not list, read as a title bound when a title was a name: the registry's title, or
    any such name while `names` lists none bound to that entry, so that a title changed meanwhile, a display string,
    changes no finding. For each, where its `E-NAME-UNBOUND` stands, the `title` line of `[registries.<key>]`, and its
    `next:`, to list it in `names` or to retire it (ADR-23.2.6)."""
    if judgement.head is None or not state.registries:
        return {}
    bindings = judgement.bindings()
    positions = string_positions(state.source)
    out: dict[str, tuple[str, str]] = {}
    for row in judgement.head.rows:
        path, _, key = row.locator.partition("#")
        registry = state.registries.get(key) if path == REGISTRIES_FILE else None
        if registry is None:
            continue
        listed = any(name in bindings and bindings[name].number == row.number for name in registry.names)
        line, start, _, _ = positions[("registries", key, "title")]
        for bound in bindings.values():
            if (bound.number == row.number and bound.state == ACTIVE and bound.name not in registry.names
                    and (bound.name == registry.title or not listed)):
                out[bound.name] = (f"{REGISTRIES_FILE}:{line}:{start + 1}",
                                   f"list it in names to keep it{f" (names = [{said}])" if (said := in_next(bound.name, "", quotes=True)) else ""}, or retire it: "
                                   f"tessr retire --name {quoted(bound.name)} --plan")
    return out


def _rename_act(old: str, new: str) -> str:
    """A rename's act, previewed (ADR-23.2.6): it binds the registry's new primary name to its entry and retires the
    old."""
    return f"tessr retire --name {quoted(old)} --by {quoted(new)} --plan"


# -- C2 and C3 ----------------------------------------------------------------------------------------------------

def row_findings(state: DesiredState, judgement: NamesJudgement) -> tuple[list[Diagnostic], set[tuple[str, int, str]]]:
    """C2's refusals of the names the declaring rows of one judged tree write, in row order (ADR-23.2.2):
    `E-NAME-SHAPE` for a name breaking the grammar, `E-NAME-DUPLICATE` for one colliding with a name an earlier row
    declares, a registry's among them, or binding a row to a second entry; and each refused name, `(path, line,
    name)`. A row holding a refused name is a row the tree refuses (`refused_rows`)."""
    registry = judgement.registry
    prefixes = state.prefixes()
    bindings = judgement.bindings()
    out: list[Diagnostic] = []
    refused: set[tuple[str, int, str]] = set()
    holders: dict[str, tuple[DeclaredName, DeclaringRow]] = {}
    entry_rows: dict[int, DeclaringRow] = {}
    for row in judgement.rows:
        own: dict[str, DeclaredName] = {}
        numbers: dict[int, DeclaredName] = {}
        for declared in row.names:
            why = shape_refusal(declared.name, prefixes)
            if why is not None:
                refused.add((declared.path, declared.line, declared.name))
                out.append(Diagnostic("E-NAME-SHAPE", declared.location, f'the name {literal(declared.name)} breaks the name '
                                      f"grammar: {why}", "NFC, 2 to 64 code points, a word character first and last, "
                                      "inside word characters, - . ' / + & and single spaces, and no address",
                                      literal(declared.name), "declare a form the grammar admits, as an alias if needed",
                                      path=declared.path))
                continue
            key = name_key(declared.name, state.slugs)
            bound = bindings.get(declared.name)
            if bound is not None and bound.state == RELEASED:
                bound = None
            duplicate = None
            if key in holders:
                duplicate = (held_by(*holders[key]), "a name no other row declares, under case folding")
            elif bound is not None and bound.number in entry_rows and entry_rows[bound.number] is not row:
                first = entry_rows[bound.number]
                duplicate = (f"{registry.entry_id(bound.number)}, declared by the row at {first.location}",
                             "one row per entry")
            elif bound is not None and numbers and bound.number not in numbers:
                other = next(iter(numbers))
                duplicate = (f"{registry.entry_id(other)}, whose name {literal(numbers[other].name)} this row also declares",
                             "the names of one entry in one row")
            if duplicate is not None:
                refused.add((declared.path, declared.line, declared.name))
                out.append(Diagnostic("E-NAME-DUPLICATE", declared.location,
                                      f'the name {literal(declared.name)} collides with {duplicate[0]}', duplicate[1],
                                      literal(declared.name), "remove this declaration, or declare another name",
                                      path=declared.path, hides="E-NAME-UNREGISTERED"))
                continue
            own.setdefault(key, declared)
            if bound is not None:
                numbers.setdefault(bound.number, declared)
        for key, declared in own.items():
            holders.setdefault(key, (declared, row))
        for number in numbers:
            entry_rows.setdefault(number, row)
    return out, refused


def refused_rows(refused: set[tuple[str, int, str]]) -> frozenset[tuple[str, int]]:
    """The rows, `(path, line)`, holding a name `row_findings` refused: each keeps that finding as its own, and none of
    its names is `E-NAME-UNREGISTERED` (ADR-23.2.2)."""
    return frozenset((path, line) for path, line, _ in refused)


def name_errors(state: DesiredState, judgement: NamesJudgement, lasting: bool, renames: tuple[tuple[str, str], ...] = ()
                ) -> list[Diagnostic]:
    """The global registry's findings in one judged tree: C2's `E-FORM-ROWS`, `E-NAME-SHAPE`, `E-NAME-DUPLICATE`,
    `E-NAME-UNBOUND` and `E-ENTRY-UNBOUND`, and, when `lasting` (a staged tree or a commit, never the working tree),
    C3's `E-NAME-UNREGISTERED`, whose `next:` is the row's adoption. A row the tree refuses (`refused_rows`) keeps
    that finding as its own: none of its names is `E-NAME-UNREGISTERED`. The tree declaring the global registry is
    judged against its ledger's creation, which binds every other row (`creation_rows`). An unbound entry's findings name its retirement beside
    restoring its declaration; a rename's (`renames`, each registry's primary name as the desired state and the judged
    tree declare it, the old one declared no more) name `tessr retire --name "<old>" --by "<new>" --plan` instead
    (ADR-23.2.2, ADR-23.2.6); a registry title the ledger binds and `names` does not list (`bound_titles`) stands at
    the `title` line, naming its listing in `names` or its retirement."""
    registry = judgement.registry
    bindings = judgement.bindings()
    refusals, refused = row_findings(state, judgement)
    out: list[Diagnostic] = list(judgement.errors) + refusals
    declared = judgement.declared()
    rename = {old: _rename_act(old, new) for old, new in renames if old not in declared}
    renamed = {new: rename[old] for old, new in renames if old in rename}
    titles = {name: found for name, found in bound_titles(state, judgement).items() if name not in rename}
    entries = {bindings[title].number: act for title, (_, act) in titles.items()}
    entries.update((bindings[old].number, act) for old, act in rename.items() if old in bindings)
    merged = state.default_ref
    for bound in sorted(bindings.values(), key=lambda bound: bound.name.encode("utf-8")):
        if bound.state == ACTIVE and bound.name not in declared and bound.name in judgement.seen:
            where = location = judgement.seen[bound.name]
            entry = registry.entry_id(bound.number)
            if bound.name in titles:
                location, remedy = titles[bound.name]
            elif bound.name in rename:
                remedy = rename[bound.name]
            elif bound.name in judgement.default_names:
                remedy = (f"merge {branch_in_next(merged)}, whose tree declares {name_in_next(bound.name)}: git merge "
                          f"{operand(merged)}; to remove the name on this branch, retire it: tessr retire --name {quoted(bound.name)}")
            elif judgement.entries.get(bound.number) == UNBOUND:
                remedy = _unbound_remedy(judgement, bound.number, where)
            elif where == REGISTRIES_FILE:
                remedy = (f"restore {name_in_next(bound.name)} in its registry in {REGISTRIES_FILE}; a name is removed by "
                          f"retiring it, never by deleting it: tessr retire --name {quoted(bound.name)}")
            else:
                remedy = f"restore {name_in_next(bound.name)} in its row; a name is removed by retiring it, never by deleting it"
            holder, declarer = ("registry", "registry") if where == REGISTRIES_FILE else ("row", "declaring row")
            out.append(Diagnostic("E-NAME-UNBOUND", location,
                                  f'the name {literal(bound.name)} of {entry} is bound in the ledger and no '
                                  f"{declarer} declares it any more",
                                  f"a {holder} declaring every active name",
                                  f'no {holder} declares {literal(bound.name)}', remedy,
                                  path=REGISTRIES_FILE if bound.name in titles else where))
    for number in sorted(judgement.entries):
        if judgement.entries[number] == UNBOUND:
            out.append(entry_unbound(judgement, number, entries.get(number)))
    for name, written in declared.items():
        bound = bindings.get(name)
        if bound is not None and bound.state == RELEASED and (written.path, written.line, name) not in refused:
            refused.add((written.path, written.line, name))
            out.append(Diagnostic("E-NAME-RELEASED", written.location,
                                  f'the name {literal(name)} was released: it is plain words, never declared again',
                                  "a name the ledger does not record as released", f'the released name {literal(name)}',
                                  f"if this branch has not merged the release yet: git merge {operand(merged)}; if you declared it "
                                  f'since: remove {name_in_next(name)} from the row, since a released name is never bound again',
                                  path=written.path))
    if lasting:
        rows = refused_rows(refused)
        for name, declared_at in declared.items():
            if name in bindings or (declared_at.path, declared_at.line) in rows:
                continue
            if name in renamed:
                remedy = renamed[name]
            else:
                remedy = adoption(f"{declared_at.path}#{name}")
            out.append(Diagnostic("E-NAME-UNREGISTERED", declared_at.location,
                                  f'the name {literal(name)} is declared and no ledger act binds it', "every declared name "
                                  "bound by tessr mint or tessr adopt", f'the unregistered name {literal(name)}', remedy,
                                  path=declared_at.path))
    return out



# -- the global ledger's creation --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Creation:
    """The global ledger's first commit (ADR-23.2.6): every registry the configuration declares with names bound to a
    number, in key order, from the counter it starts at (the prefix's floor, else 0); the rows it grants, the names it
    binds in its op lines' order, their grant day, the commit, computed and written nowhere until convergence writes it,
    and each name's preview (`naming.Preview`), in the order it binds them, which its message records."""

    registry: GlobalRegistry
    counter: int
    rows: tuple[Row, ...]
    names: tuple[NameBinding, ...]
    day: str | None
    built: BuiltCommit
    previews: tuple[Any, ...]

    @property
    def adopted(self) -> list[str]:
        return [self.registry.entry_id(row.number) for row in self.rows]

    def bound(self) -> list[dict[str, Any]]:
        """Each name the creation binds, in its op lines' order (ADR-23.2.6): the name, the id it is bound to, and its
        count of citations and of files citing it, as its message records them, which a plan lists."""
        return [{"name": binding.name, "id": self.registry.entry_id(binding.number), "citations": len(item.citations),
                 "files": item.files} for binding, item in zip(self.names, self.previews)]

    def head(self) -> LedgerHead:
        """The ledger head this commit will be, read as a ledger is read."""
        return LedgerHead(self.built.commit, self.counter, self.registry.key, self.rows, None,
                          prefixes=(self.registry.prefix,),
                          granted=tuple((row.number, self.day) for row in self.rows if self.day is not None),
                          projected=True, names=with_names((), list(self.names)))


def creation_bindings(git: Git, state: DesiredState, floor: int | None
                      ) -> tuple[int, tuple[Row, ...], tuple[NameBinding, ...]]:
    """What the global ledger's creation grants and binds (ADR-23.2.6): each registry of `state` that lists names, in
    key order, the next number from the prefix's `floor` (else 0), its `names` as written, in order; its row located
    at `.tessera/registries.toml#<key>`, its blob its `names` line's. A registry whose `names` is absent or empty gets
    no number: its title is a display string. Refused, before anything is built, where a name
    breaks the grammar (`E-NAME-SHAPE`) or collides with another registry's (`E-NAME-DUPLICATE`), each at the line
    that writes it: no ledger holding such a binding is ever created."""
    counter = floor if floor is not None else 0
    rows: list[Row] = []
    bound: list[NameBinding] = []
    holders: dict[str, tuple[DeclaredName, DeclaringRow]] = {}
    refusals: list[Diagnostic] = []
    lines = split_lines(state.source) if state.registries else []
    for row in registry_rows(state):
        counter += 1
        own: set[str] = set()
        for declared in row.names:
            why = shape_refusal(declared.name, state.prefixes())
            key = name_key(declared.name, state.slugs)
            if why is not None:
                refusals.append(Diagnostic("E-NAME-SHAPE", declared.location, f'the name "{declared.name}" of registry '
                                           f"{row.registry} breaks the name grammar: {why}", "NFC, 2 to 64 code points, "
                                           "a word character first and last, inside word characters, - . ' / + & and "
                                           "single spaces, and no address", literal(declared.name),
                                           "change the registry's names in a commit of its own, then declare the "
                                           "global registry", path=declared.path))
            elif key in holders:
                refusals.append(Diagnostic("E-NAME-DUPLICATE", declared.location, f'the name "{declared.name}" of '
                                           f"registry {row.registry} collides with {held_by(*holders[key])}",
                                           "a name no other registry declares, under case folding",
                                           literal(declared.name), "change the names of one of the registries in a "
                                           "commit of its own, then declare the global registry", path=declared.path))
            else:
                own.add(key)
            bound.append(NameBinding(declared.name, counter, ACTIVE))
        holders.update((key, (next(d for d in row.names if name_key(d.name, state.slugs) == key), row)) for key in own
                       if key not in holders)
        rows.append(Row(counter, ACTIVE, f"{REGISTRIES_FILE}#{row.registry}",
                        git.object_oid("blob", state.source[lines[row.line - 1].start:
                                                            lines[row.line - 1].end_with_newline])))
    if refusals:
        raise TesseraError(refusals if len(refusals) > 1 else refusals[0])
    return counter, tuple(rows), tuple(bound)


def creation_rows(git: Git, state: DesiredState, judgement: NamesJudgement, tree: Tree, counter: int
                  ) -> tuple[int, tuple[Row, ...], tuple[NameBinding, ...]]:
    """The declaring rows the global ledger's creation binds after its registries (ADR-23.2.6, RUL-178.1): every row
    the declaring files of `tree` hold, in the order of `files`, then of the rows in each file, each to the next number
    from `counter` (the last a registry took), as `tessr adopt <file>` binds a row: its names in the order the row
    writes them, each once, its ledger row located at `<file>#<primary name's key>`, its blob the row's line. A row that a
    `draft` line of `tree` names is left out, drafted as beside a Ledger (ADR-8.2), and `tessr sync` binds it. A row the
    tree refuses (`row_findings`, `judgement` read against the registries' bindings) is not bound: it keeps its own
    finding, and is bound by `tessr adopt <file>#<name>` once corrected."""
    _, refused = row_findings(state, judgement)
    skipped = refused_rows(refused)
    drafted = {member for _, _, member in moving.read(tree, state.as_declared).named_drafts}
    registry = judgement.registry
    contents = tree.read_many(list(registry.files))
    rows: list[Row] = []
    bound: list[NameBinding] = []
    for path in registry.files:
        lines = split_lines(contents[path]) if contents.get(path) is not None else []
        for row in sorted((row for row in judgement.rows if row.registry is None and row.path == path),
                          key=lambda row: row.line):
            member = f"{path}#{name_key(row.names[0].name, state.slugs)}"
            if (row.path, row.line) in skipped or member in drafted:
                continue
            counter += 1
            source = lines[row.line - 1]
            rows.append(Row(counter, ACTIVE, member,
                            git.object_oid("blob", contents[path][source.start:source.end_with_newline])))
            bound.extend(NameBinding(name, counter, ACTIVE) for name in dict.fromkeys(
                declared.name for declared in row.names))
    return counter, tuple(rows), tuple(bound)


# -- binding ----------------------------------------------------------------------------------------------------

def shape_refusals(names: list[str], prefixes: list[str], location: str) -> list[Diagnostic]:
    """`E-NAME-SHAPE` for each name a declaration would bind that breaks the grammar, at bind time; and
    `E-NAME-DUPLICATE` for a name given twice."""
    out = []
    for position, name in enumerate(names):
        why = shape_refusal(name, prefixes)
        if why is not None:
            out.append(Diagnostic("E-NAME-SHAPE", location, f'the name {literal(name)} breaks the name grammar: {why}',
                                  "NFC, 2 to 64 code points, a word character first and last, inside word characters, "
                                  "- . ' / + & and single spaces, and no address", literal(name),
                                  "declare a form the grammar admits; no number was allocated"))
        elif name in names[:position]:
            out.append(Diagnostic("E-NAME-DUPLICATE", location, f'the name {literal(name)} is given twice',
                                  "each name once", f'{literal(name)} twice', "give each name once"))
    return out


def default_declared(git: Git, state: DesiredState, registry: GlobalRegistry) -> frozenset[str]:
    """The names the default branch's tree declares, exactly as written (ADR-23.2.4): the registries of the
    configuration committed at `state`'s coordinate, the desired state's commit, which every check and act already
    reads and stamps, and the declaring rows of that configuration's declaring files in that commit's tree; none
    where `state` names no such commit."""
    return declared_at(git, state.coordinate, registry)


def declared_at(git: Git, commit: str | None, registry: GlobalRegistry) -> frozenset[str]:
    """The names the tree of `commit` declares, exactly as written (`default_declared`): its configuration's
    registries and the declaring rows of its global registry, read by the files and columns that commit's own
    configuration names, or by `registry`'s where it declares no global registry of that key; none where `commit` is
    None."""
    if commit is None:
        return frozenset()
    spec = f"{commit}:{REGISTRIES_FILE}"
    data = git.read_paths([spec])[spec]
    names = registry_names(data)
    own = [(path, replace(registry, column=column, aliases=aliases))
           for key, path, column, aliases in global_declarations(data) if key == registry.key]
    readers = own or [(path, registry) for path in registry.files]
    files = CommitTree(git, DEFAULT, commit).read_many([path for path, _ in readers])
    for path, reader in readers:
        names.extend(declared.name for row in _rows_at(commit, path, files.get(path), reader) for declared in row.names)
    return frozenset(names)


def named_by_number(named: NamesJudgement, state: DesiredState, number: int) -> tuple[str | None, str | None]:
    """What a Citation of the Global registry's number `number` stands for (ADR-23.2.10), as `(name, address)`, one of
    them or neither: the name of an active entry, its primary one, as the row that declares it in the judged tree
    writes it first; a retired entry's successor's, the one its Ledger records, or that successor's address where it is
    an entry of another registry, whose number is no number of this one; neither for a retired entry with none, a
    released one, a number never granted, an entry no row of the tree declares, and every number that only counts the
    rows (`NamesJudgement.counted`)."""
    if named.counted:
        return None, None
    status = named.entries.get(number)
    if status == RETIRED:
        successor = successors(named.head, state.as_declared).get(number)
        parsed = grammar.parse(successor) if successor is not None else None
        if parsed is not None and parsed.prefix not in named.registry.prefixes:
            return None, successor
        number = parsed.number if parsed is not None else None
        status = named.entries.get(number) if number is not None else None
    row = named.row_of(number) if status == BOUND else None
    return (row.names[0].name if row is not None else None), None


def projected_only(git: Git, state: DesiredState, judgement: NamesJudgement) -> bool:
    """Whether the judged tree declares, in a declaring row, a name its ledger head binds that the default branch's
    tree does not declare (`default_declared`): judged against the projected creation, the name reads as bound only
    because the creation is projected on this tree, which convergence, on the default branch's commit, would not bind
    (ADR-23.2.6, the window before the creation)."""
    bindings = judgement.bindings()
    names = {declared.name for row in judgement.rows if row.registry is None for declared in row.names
             if declared.name in bindings}
    return bool(names) and not names <= default_declared(git, state, judgement.registry)


def landed_global(git: Git, state: DesiredState, judgement: NamesJudgement, number: int) -> bool:
    """Whether the default branch's tree, as this clone last fetched it, declares a name the ledger binds to the
    global entry `number`, pending in the judged tree (`default_declared`): that tree, which never declared it, is
    then behind the default branch, as for a registry's entry (`entries.landed_pending`)."""
    names = {bound.name for bound in judgement.bindings().values()
             if bound.number == number and bound.state != RELEASED}
    return bool(names & default_declared(git, state, judgement.registry))


def default_declares(git: Git, desired: DesiredState, registry: GlobalRegistry) -> frozenset[str]:
    """The name keys (`name_key`) the default branch declares (`default_declared`): what `E-NAME-TAKEN` tells the
    writer (ADR-23.2.2)."""
    return frozenset(name_key(name, desired.slugs) for name in default_declared(git, desired, registry))


def taken_refusal(registry: GlobalRegistry, head: LedgerHead | None, names: list[str], number: int | None,
                  slugs: str, default: frozenset[str], active_only: bool = False) -> Diagnostic | None:
    """`E-NAME-TAKEN` (ADR-23.2.2, bind time) for the first of `names` that collides with a name the ledger binds to
    another entry than `number` (None: a new entry), in any state, retired and released included: a name is never
    granted twice. With `active_only` (a retirement's successor, ADR-23.2.4), a retired or released name of `number`
    collides too: only an active name of the same entry is not taken. It says whether the default branch declares the
    name (`default`, the name keys `default_declares` reads), and its `next:` follows from that and the name's state:
    a retired or released name is never granted again; an active one the default branch declares is cited; one it
    does not, bound on a branch not landed, is cited once that branch lands."""
    bound = head.names if head is not None else ()
    for name in names:
        key = name_key(name, slugs)
        for binding in bound:
            if name_key(binding.name, slugs) == key and (binding.number != number
                                                         or active_only and binding.state != ACTIVE):
                entry = registry.entry_id(binding.number)
                declared = key in default
                if binding.state != ACTIVE:
                    remedy = "declare another name: a retired or released name is never granted again"
                elif declared:
                    remedy = f"cite {entry} by its name, or declare another name"
                else:
                    remedy = (f"declare another name; for the same meaning, drop this declaration and cite {entry} "
                              "once the default branch declares it")
                return Diagnostic("E-NAME-TAKEN", f"{registry.key}#{name}",
                                  f'the name {literal(name)} collides with {literal(binding.name)}, bound to {entry} '
                                  f"({binding.state}), which the default branch "
                                  f"{'declares' if declared else 'does not declare'}; no number was allocated",
                                  "a name no ledger row binds to another entry, under case folding",
                                  f'{literal(binding.name)} of {entry}, {binding.state}', remedy)
    return None


def held_by(declared: DeclaredName, row: DeclaringRow) -> str:
    """What a name collides with, and where: the other row's name and its location, the registry's key for a
    registry's name (ADR-23.2.2)."""
    if row.registry is not None:
        return f'{literal(declared.name)}, a name of registry {row.registry}, at {declared.location}'
    return f'{literal(declared.name)} at {declared.location}'


def tree_refusal(state: DesiredState, judgement: NamesJudgement, names: list[str],
                 own: DeclaringRow | None) -> Diagnostic | None:
    """`E-NAME-DUPLICATE` before a binding, for the first of `names` that the judged tree would refuse once declared:
    it collides with a name another row declares (`own`, the row being adopted, aside), a registry's name among
    them."""
    for name in names:
        key = name_key(name, state.slugs)
        holder = next(((declared, row) for row in judgement.rows if row is not own for declared in row.names
                       if name_key(declared.name, state.slugs) == key), None)
        if holder is not None:
            return Diagnostic("E-NAME-DUPLICATE", f"{judgement.registry.key}#{name}",
                              f'the name {literal(name)} collides with {held_by(*holder)}', "a name nothing else in the working tree "
                              "declares, under case folding", literal(name),
                              "declare another name, or remove the other declaration first; no number was allocated")
    return None


def tables(data: bytes) -> list[tuple[list[str], int]]:
    """Every table of a file, in file order: its header cells, each as its plain text, and its count of body rows."""
    found = []
    for block in parse(data, tables=True).root.children:
        if block.kind == "table":
            header, rows = table_rows(block)
            found.append(([plain_text(cell.text, {}) for cell in header], len(rows)))
    return found


def table_header(data: bytes | None, registry: GlobalRegistry) -> tuple[list[str], int] | None:
    """The header of the last declaring table of a file and the line after which a mint inserts its row; None when
    the file holds no such table."""
    if data is None:
        return None
    found = None
    for block in parse(data, tables=True).root.children:
        if block.kind != "table":
            continue
        header, _ = table_rows(block)
        names = [plain_text(cell.text, {}) for cell in header]
        if names.count(registry.column) == 1:
            found = (names, block.lines[-1].line)
    return found


def row_bytes(registry: GlobalRegistry, header: list[str], primary: str, aliases: list[str],
              terminator: bytes = b"\n") -> bytes:
    """The row a mint writes: the primary name in the name column, the aliases in the aliases column, every other
    cell empty."""
    cells = []
    for name in header:
        if name == registry.column:
            cells.append(primary)
        elif registry.aliases is not None and name == registry.aliases:
            cells.append(ALIAS_SEPARATOR.join(aliases))
        else:
            cells.append("")
    return ("| " + " | ".join(cells) + " |").encode("utf-8") + terminator


def row_refusal(registry: GlobalRegistry, head: LedgerHead | None, judgement: NamesJudgement, row: DeclaringRow,
                location: str) -> Diagnostic | None:
    """What refuses an adoption of `row` before it binds: a binding is for ever, so a row the tree would refuse
    once bound is refused, read from the rows themselves, whichever row `check` would report. A row holding a released
    name (`E-NAME-RELEASED`), names the ledger binds to two entries, or a name of an entry another row also declares
    (`E-NAME-DUPLICATE`)."""
    bound = {binding.name: binding for binding in head.names} if head is not None else {}
    released = next((declared.name for declared in row.names if declared.name in bound
                     and bound[declared.name].state == RELEASED), None)
    if released is not None:
        return Diagnostic("E-NAME-RELEASED", location, f'the row declares {literal(released)}, a released name: plain words, '
                          "never bound again", "a row holding no released name", f'the released name {literal(released)}',
                          f"remove {name_in_next(released)} from the row, then adopt it")
    numbers = sorted({bound[declared.name].number for declared in row.names if declared.name in bound})
    if len(numbers) > 1:
        return Diagnostic("E-NAME-DUPLICATE", location, "the row declares names of two entries",
                          "the names of one entry in one row", ", ".join(registry.entry_id(number) for number in numbers),
                          "keep one entry's names in the row")
    for other in judgement.rows:
        if other is row:
            continue
        shared = next((declared for declared in other.names if declared.name in bound
                       and bound[declared.name].number in numbers), None)
        if shared is not None:
            entry = registry.entry_id(bound[shared.name].number)
            return Diagnostic("E-NAME-DUPLICATE", location,
                              f'the row declares a name of {entry}, which the row at {shared.location} also declares '
                              f"({literal(shared.name)})", "one row per entry", f"two rows declaring {entry}",
                              f"move the row's names into the row of {entry}, or remove one row")
    return None
