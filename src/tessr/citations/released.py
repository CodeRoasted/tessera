"""A released id once its document is adopted again: which file is a released row's last document, and what
each Citation of the released id reads as once the moves file names the id that document was adopted under.

A `released` line of the moves file, `released<TAB><released id><TAB><id>`, maps the released id to `<id>`. A Citation
of the released id alone then reads `E-CITE-STALE` to `<id>`; a Citation with segments reads `E-CITE-STALE` to the
same segments under `<id>` when the node there has the title those segments held in the released row's blob, both
read in the registry's Document form; that title is read only from content this clone holds, and without it the
Citation takes the hand rewrite (`choice_next`). A `section` line whose `<from>` is such a Citation's Address and whose
`<from-title>` is that title states the choice made for it (`tessr fix renumber <address>=<to>`): `E-CITE-STALE` to
`<to>`, or `E-CITE-DROPPED` for `-`. Any other Citation of the released id stays `E-CITE-RELEASED`, its `next:` the
choice (`choice_next`)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Any, Callable

from ..config.config import DesiredState, Registry
from ..documents.rows import LOCATOR_MARK
from ..documents import address as grammar
from ..foundation import leftout
from ..foundation.errors import Diagnostic, adoption, fail, file_in_next, in_next, literal, operand
from ..foundation.gitio import Git
from ..registries import drafts, ledger
from ..registries import moves as moving
from ..registries.entries import RELEASED, EntryState, Judgement, proven_path
from ..registries.index import DerivedIndex
from ..registries.ledger import LedgerHead
from ..registries.trees import Tree, holder
from .citations import Citation, CitationTable, scan_bytes, token_pattern
from .identity import STALE_NEXT, NodeFacts, node_facts

STALE = "stale"
DROPPED = "dropped"
CHOICE = "choice"


@dataclass(frozen=True)
class Reading:
    """What a Citation of a released id reads as: `STALE` with its `target`, `DROPPED`, or `CHOICE` (no rewrite is
    proven; `target` is the released id's new id, which the choice names); `title` is the title the Citation's segments
    held in the released row's blob (None where that node is absent or the content unreadable, empty for the entry);
    `chosen`, whether a `section` line states it rather than the `released` line; `hand`, whether the released content
    is unreadable in this clone, so that no `renumber` of the section can be taken."""

    kind: str
    target: str
    title: str | None
    chosen: bool = False
    hand: bool = False


ADOPTED = "the id its document was adopted under"


def choice_next(address: str, new_id: str | None, hand: bool = False) -> str:
    """The choice a Citation with segments of a released id needs when no rewrite is proven: the section
    pairs `renumber` takes, or, where the released content is unreadable in this clone (`hand`), the hand rewrite,
    never a `renumber` it would refuse; `new_id` None, where no line gives it, for that rewrite alone."""
    if hand:
        return f"rewrite {address} by hand to an address of {in_next(new_id, ADOPTED) if new_id else ADOPTED}, or remove it"
    return (f"if a section holds it now: tessr fix renumber --plan {address}=<its address>; if only the Entry does: "
            f"tessr fix renumber --plan {operand(f'{address}={new_id}')}; if nothing does: tessr fix renumber --plan {address}=-")


def bound_to(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead, entry: EntryState, tree: Tree,
             path: str, blob: str | None) -> bool:
    """Whether `path` (its blob `blob`) of `tree` is the released `entry`'s last document: its last locator,
    a file holding its last blob, or a file git proves moved from it."""
    row = entry.row
    if not row.locator:
        return False
    if path == registry.repo_path(row.locator) or (blob is not None and row.blob and blob == row.blob):
        return True
    return proven_path(git, registry, head.rows, row, tree, index, free=path) == path


class Released:
    """The readings of the Citations of released ids in one judged tree, every blob and table read once."""

    def __init__(self, git: Git, index: DerivedIndex, state: DesiredState, judgements: dict[str, Judgement],
                 tree: Tree):
        self.git = git
        self.index = index
        self.state = state
        self.judgements = judgements
        self.tree = tree
        self._blobs: dict[str, bytes | None] = {}
        self._nodes: dict[str, dict[str, NodeFacts]] = {}

    def entry(self, entry_id: str) -> tuple[Registry, EntryState] | None:
        """The released entry `entry_id` names, with its registry; None for any other."""
        parsed = grammar.parse(entry_id)
        registry = next((reg for reg in self.state.registries.values() if parsed is not None
                         and reg.prefix == parsed.prefix), None)
        if registry is None:
            return None
        entry = self.judgements[registry.key].entries.get(parsed.number)
        return (registry, entry) if entry is not None and entry.state == RELEASED else None

    def unreadable(self, registry: Registry, entry: EntryState) -> str | None:
        """Why the released row's content cannot be read in this clone: a File registry's row, whose blob
        no object holds, or a blob whose object this clone lacks; None when it can."""
        if registry.is_file:
            return "a File registry's row, whose released content no object holds"
        blob = entry.row.blob
        if not blob:
            return "no blob recorded"
        if blob not in self._blobs:
            found = self.git.read_objects([blob])[blob] if self.git.obtained([blob]) else None
            self._blobs[blob] = found[1] if found is not None else None
        return f"blob {blob}, not in this clone" if self._blobs[blob] is None else None

    def released_node(self, registry: Registry, entry: EntryState, address: str) -> NodeFacts | None:
        """The node at `address` in the released row's blob, read in the registry's form, with its title and body hash
        as a `section` line keys it (`identity.node_facts`); None where the content holds no such node, or cannot be
        read (`unreadable` says which)."""
        if self.unreadable(registry, entry) is not None:
            return None
        key = entry.row.blob
        if key not in self._nodes:
            self._nodes[key] = {}
            with leftout.reading(registry.repo_path(entry.row.locator), self._blobs[key], partial(
                    holder, self.git, key, registry.path)):
                self._nodes[key] = {node.address: node for node in node_facts(self.git, self._blobs[key], entry.entry_id,
                                                                                registry) or ()}
        return self._nodes[key].get(address)

    def title(self, address: str) -> str | None:
        """The title of the node at `address` in the judged tree, a draft's Address, written with its Provisional id,
        as any other (ADR-6.2); None where it does not resolve."""
        head = address.split(".", 1)[0]
        if grammar.provisional_prefix(head) is not None:
            draft = next((draft for draft in drafts.stated(self.state, self.tree, self.index.rows)
                          if draft.entry_id == head), None)
            if draft is None:
                return None
            table = self.index.entry_addresses(draft.registry, draft.path, self.tree.read(draft.path), head,
                                               draft.row.key if draft.row is not None else None)
            return _title(table, address)
        parsed = grammar.parse(address)
        registry = next((reg for reg in self.state.registries.values() if parsed is not None
                         and reg.prefix == parsed.prefix), None)
        if registry is None:
            return None
        judgement = self.judgements[registry.key]
        entry = judgement.entries.get(parsed.number)
        if entry is None or entry.path is None:
            return None
        data = judgement.data if registry.is_file else self.tree.read(entry.path)
        if data is None:
            return None
        return _title(self.index.entry_addresses(registry, entry.path, data, entry.entry_id, entry.key), address)

    def reading(self, address: str, mapped: dict[str, str], sections: tuple[moving.SectionMove, ...]) -> Reading | None:
        """What a Citation of `address`, whose entry is released, reads as under the `released` lines `mapped` and the
        `section` lines `sections`; None when no line names its released id."""
        head = address.split(".", 1)[0]
        found = self.entry(head)
        if found is None:
            return None
        registry, entry = found
        hand = address != head and self.unreadable(registry, entry) is not None
        node = None if address == head else self.released_node(registry, entry, address)
        title = "" if address == head else node.title if node is not None else None
        if node is not None:
            move = next((move for move in sections if move.covers(address, node.title, node.body)), None)
            if move is not None:
                return Reading(DROPPED if move.target == moving.DROPPED else STALE, move.target, title, True)
        new = mapped.get(head)
        if new is None:
            return None
        if address == head:
            return Reading(STALE, new, title)
        target = new + address[len(head):]
        if title is not None and self.title(target) == title:
            return Reading(STALE, target, title)
        return Reading(CHOICE, new, title, hand=hand)

    def diagnostic(self, citation: Citation, reading: Reading, refused: Diagnostic) -> Diagnostic:
        """The refusal of `citation` under `reading`, `refused` its `E-CITE-RELEASED`."""
        address, head = citation.address, citation.address.split(".", 1)[0]
        if reading.kind == STALE:
            how = (f"the moves file records that section as {reading.target}" if reading.chosen else
                   f"the moves file records its document as adopted again under {reading.target.split('.', 1)[0]}")
            what = f"{address} is a released id" if address == head else f"{address} cites {head}, a released id"
            return Diagnostic("E-CITE-STALE", citation.location, f"{what}, and {how}",
                              reading.target, address, STALE_NEXT, rewrites=(citation.rewritten(reading.target, (moving.MOVES_FILE,)),),
                              path=citation.path)
        if reading.kind == DROPPED:
            return Diagnostic("E-CITE-DROPPED", citation.location,
                              f"{address} cites a section of a released id that the moves file records as dropped",
                              f'a section that holds {literal(reading.title)}', "none",
                              "cite the address that now holds what you meant, or remove the citation",
                              path=citation.path)
        return Diagnostic(refused.code, refused.location, refused.message, refused.expected, refused.found,
                          choice_next(address, reading.target, reading.hand), path=refused.path)


def _title(table: dict[str, Any], address: str) -> str | None:
    return next((node[6] for node in [table["root"], *table["nodes"]] if node[0] == address), None)


@dataclass
class Renumbered:
    """What `tessr fix renumber` does for its pairs whose source is a released id: the rewrites, the `section`
    lines of the section pairs, the `released` lines of the entry pairs, and each Citation left as written with the
    choice it needs."""

    rewrites: list[tuple[Citation, str]]
    sections: list[moving.SectionMove]
    released: list[tuple[str, str]]
    choices: list[tuple[Citation, str]]


def is_released(reader: Released, source: str) -> bool:
    """Whether the pair's `<from>` names a released id, alone or with segments."""
    return reader.entry(source.split(".", 1)[0]) is not None


def renumber_pairs(reader: Released, heads: dict[str, LedgerHead | None], table: CitationTable,
                   historic: Callable[[str], bool],
                   held: moving.Moves, pairs: list[tuple[str, str]]) -> Renumbered:
    """Each pair whose `<from>` is a released id, against the working tree `reader` judges, its
    citations `table`, outside history (`historic`), and its moves file `held`:

    - `<released id>=<id>`, `<id>` bound to the released row's last document (`bound_to`), else `E-RENUMBER-SOURCE`
      naming that document: every Citation of the released id refused `E-CITE-RELEASED` read as the `released` line
      would make it read, rewritten where that is `E-CITE-STALE`, listed with its choice where no rewrite is proven;
      and the line `released<TAB><released id><TAB><id>`;
    - `<released id>.<segments>=<to>`, `<to>` an Address that resolves, a draft's included, or `-` (the caller
      refused every other `<to>` `E-RENUMBER-TARGET` first): every Citation of that Address refused
      `E-CITE-RELEASED` rewritten to `<to>` (none for `-`), and the `section` line keyed by the title those segments
      held in the released row's last blob, so that a branch merging the change reads its own as `E-CITE-STALE` or
      `E-CITE-DROPPED`.

    `heads` are the ledger heads the tree is judged against. Nothing is written here."""
    out = Renumbered([], [], [], [])
    current = held.released
    for source, target in pairs:
        entry_id = source.split(".", 1)[0]
        registry, entry = reader.entry(entry_id)
        refused = [citation for citation in table.citations if citation.address.split(".", 1)[0] == entry_id
                   and not historic(citation.path) and _still_released(reader, citation, current, held)]
        if source == entry_id:
            _bound_target(reader, heads[registry.key], registry, entry, target)
            mapped = {**current, entry_id: target}
            for citation in refused:
                reading = reader.reading(citation.address, mapped, held.sections)
                if reading.kind == STALE:
                    out.rewrites.append((citation, reading.target))
                elif reading.kind == CHOICE:
                    out.choices.append((citation, choice_next(citation.address, target, reading.hand)))
            out.released.append((entry_id, target))
            continue
        cause = reader.unreadable(registry, entry)
        if cause is not None:
            raise fail("E-RENUMBER-SOURCE", source, f"{entry_id} was released, and this clone cannot read its released "
                       f"content, so the title {source} held is unknown", "released content this clone holds", cause,
                       choice_next(source, current.get(entry_id), hand=True))
        node = reader.released_node(registry, entry, source)
        if node is None:
            document = registry.repo_path(entry.row.locator) if entry.row.locator else "no document"
            raise fail("E-RENUMBER-SOURCE", source, f"{entry_id} was released, and its last document ({document}) holds "
                       f"no node at {source}", f"a node of {entry_id}'s last document", "none",
                       "cite another address, or remove the citation")
        out.rewrites += [(citation, target) for citation in refused
                         if citation.address == source and target != moving.DROPPED]
        out.sections.append(moving.SectionMove(source, node.title, target,
                                               "" if target == moving.DROPPED else reader.title(target) or "",
                                               node.body))
    out.rewrites.sort(key=_located)
    out.choices.sort(key=_located)
    return out


def _still_released(reader: Released, citation: Citation, mapped: dict[str, str], held: moving.Moves) -> bool:
    """Whether `citation`, of a released id, is refused `E-CITE-RELEASED` under the moves file `held`."""
    reading = reader.reading(citation.address, mapped, held.sections)
    return reading is None or reading.kind == CHOICE


def _located(item: tuple[Citation, str]) -> tuple[bytes, int, int]:
    return item[0].path.encode("utf-8", "surrogateescape"), item[0].line, item[0].column


def _last_document(registry: Registry, entry: EntryState) -> str:
    """The released `entry`'s last document as its refusals name it: a File registry's row, or a file."""
    if registry.is_file:
        return f"the row {entry.row.locator[len(LOCATOR_MARK):]} of {registry.path}"
    return registry.repo_path(entry.row.locator) if entry.row.locator else "no document"


def _adoption(registry: Registry, entry: EntryState) -> str:
    """The step for a released `entry`, the `next:` of both its `E-RENUMBER-TARGET` and its
    `E-RENUMBER-SOURCE`: adopting its last document, whose id is the `<to>` to write; a row whose last Row key states
    the released number can never be adopted under it again, so for it the hand rewrite."""
    if registry.is_file:
        key = entry.row.locator[len(LOCATOR_MARK):]
        if key == entry.entry_id:
            return f"rewrite each citation of {entry.entry_id} by hand, or remove it"
        return (f"adopt the row: {adoption(f'{registry.path}#{key}')}; then, once adopted, rewrite its citations "
                f"to the id it gives: tessr fix renumber {entry.entry_id}=<the id it gives> --plan")
    return (f"adopt the file of {file_in_next(_last_document(registry, entry))}: tessr adopt <that file> --plan; then, once adopted, "
            f"rewrite its citations to the id it gives: tessr fix renumber {entry.entry_id}=<the id it gives> --plan")


def adoption_next(reader: Released, source: str) -> str:
    """The `next:` of a refusal of a pair whose `<from>`, `source`, names a released id (`is_released`): the
    adoption."""
    registry, entry = reader.entry(source.split(".", 1)[0])
    return _adoption(registry, entry)


def _bound_target(reader: Released, head: LedgerHead, registry: Registry, entry: EntryState, target: str) -> None:
    """`E-RENUMBER-SOURCE` unless `target` is an entry id bound in the working tree to the released `entry`'s last
    document: in a directory registry `bound_to`; in a File registry the row at its last locator, under its last Row
    key, a row's identity. A row whose last key states the released number can never be adopted again under
    it, so its refusal names the hand rewrite, never an adoption."""
    parsed = grammar.parse(target)
    owner = next((reg for reg in reader.state.registries.values() if parsed is not None
                  and reg.prefix == parsed.prefix), None)
    found = None
    if owner is not None and not parsed.segments and owner.is_file == registry.is_file:
        found = reader.judgements[owner.key].entries.get(parsed.number)
    path = found.path if found is not None else None
    document = _last_document(registry, entry)
    if registry.is_file:
        key = entry.row.locator[len(LOCATOR_MARK):]
        if path is not None and owner.key == registry.key and found.key == key:
            return
        where = f"{target} at the row {found.key} of {path}" if path is not None and found.key else (
            f"{target}, bound to no row of the working tree")
        expected = f"an id bound to {document}, under its last Row key"
    else:
        if path is not None:
            blob = reader.tree.blobs([path]).get(path)
            if bound_to(reader.git, reader.index, registry, head, entry, reader.tree, path, blob):
                return
        where = f"{target} at {path}" if path is not None else f"{target}, bound to no file of the working tree"
        expected = (f"an id bound to {document}: its last locator, a file git proves moved from it, or a file holding "
                    "its last blob")
    then = _adoption(registry, entry)
    raise fail("E-RENUMBER-SOURCE", entry.entry_id,
               f"{entry.entry_id} was released; its last document is {document}, and {target} is not bound to it",
               expected, where, then)


def stale_rewrites(reader: Released, table: CitationTable, historic: Callable[[str], bool],
                   held: moving.Moves) -> list[tuple[Citation, str]]:
    """Each Citation of a released id, outside history, that the moves file `held` makes `E-CITE-STALE`, with its
    rewrite: what `tessr fix` and `tessr sync` rewrite."""
    mapped, sections = held.released, held.sections
    out = []
    for citation in table.citations:
        if historic(citation.path) or reader.entry(citation.address.split(".", 1)[0]) is None:
            continue
        reading = reader.reading(citation.address, mapped, sections)
        if reading is not None and reading.kind == STALE:
            out.append((citation, reading.target))
    return out


def adoption_notes(reader: Released, heads: dict[str, LedgerHead | None], adopted: list[tuple[Registry, str, str]]
                   ) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """What an adoption plan says of released ids, for each file it would adopt (`adopted`: its registry, the
    id it would give, its path) in a directory registry: each line of it citing a released id, its title heading
    included, which adoption leaves as written, with the reset that released it, and the id to rewrite it to and the
    renumber that does it when this adoption gives that id's last document one (else None); and each released id
    whose last document (`bound_to`) is a file it adopts, with the id it would give: the pairs of `tessr fix renumber`."""
    pairs: list[tuple[str, str]] = []
    files: list[tuple[str, bytes]] = []
    for registry, entry_id, path in adopted:
        if registry.is_file or reader.state.citation_excluded(path) or reader.state.in_history(path):
            continue
        data = reader.tree.read(path)
        if data is None:
            continue
        files.append((path, data))
        blob = reader.tree.blobs([path]).get(path)
        head = heads[registry.key]
        pairs += [(entry.entry_id, entry_id) for _, entry in sorted(reader.judgements[registry.key].entries.items())
                  if entry.state == RELEASED and head is not None
                  and bound_to(reader.git, reader.index, registry, head, entry, reader.tree, path, blob)]
    given = dict(pairs)
    pattern = token_pattern(reader.state.prefixes(), reader.state.relaxed())
    epochs: dict[str, dict[int, int]] = {}
    leave: list[dict[str, Any]] = []
    for path, data in sorted(files, key=lambda item: item[0].encode("utf-8", "surrogateescape")):
        cited: dict[tuple[int, str], None] = {}
        with leftout.refusing(path, data):
            found = scan_bytes(path, data, pattern)
        for citation in found:
            head_id = citation.address.split(".", 1)[0]
            if reader.entry(head_id) is not None:
                cited.setdefault((citation.line, head_id), None)
        for line, cites in cited:
            registry, entry = reader.entry(cites)
            if registry.key not in epochs:
                epochs[registry.key] = ledger.release_epochs(reader.git, heads[registry.key].commit)
            to = given.get(cites)
            leave.append({"path": path, "line": line, "cites": cites, "epoch": epochs[registry.key].get(entry.row.number),
                          "to": to, "renumber": f"tessr fix renumber {cites}={to} --plan" if to is not None else None})
    return leave, pairs
