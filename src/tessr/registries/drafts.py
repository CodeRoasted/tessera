"""The drafts a tree states (ADR-2.2, RUL-153): the tree and the Ledger's `map` are a draft's whole state, and the
clone records nothing.

A directory registry's draft is the file `<storage>/<Provisional id>.md` (`Registry.draft_of`), whatever the file-name
template; a file registry's draft is a row carrying its Provisional id where the row's id is written (a row heading, an
id key cell). A text-keyed row states no id: its draft is the `adopt` line of the tree's moves file that names it
(`moves.Moves.adopts`), a candidate until sync adopts it. Drafts are ordered by their clone part, compared by UTF-8
bytes, then by `k` as an integer, whichever clone minted them, after the order the moves file gives."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from ..config.config import DesiredState, Registry
from ..config.template import after_lead
from ..documents import rows as rowform
from ..documents.rows import FileRow, RowTable
from ..foundation import leftout
from .ledger import LedgerHead
from .trees import Tree

_PROVISIONAL = re.compile(r"(?P<prefix>[A-Z][A-Z0-9]{0,7})-draft-(?P<clone>[0-9a-f]{6})-(?P<k>[1-9][0-9]*)")

def order(entry_id: str) -> tuple[bytes, int, str]:
    """A Provisional id's place among drafts: its clone part's UTF-8 bytes, then `k` as an integer, by its length, then
    by its digits, which hold no leading zero, since a file can write one too long to convert."""
    match = _PROVISIONAL.fullmatch(entry_id)
    return match.group("clone").encode("utf-8"), len(match.group("k")), match.group("k")


def provisional_of(prefixes: tuple[str, ...], text: str) -> str | None:
    match = _PROVISIONAL.fullmatch(text)
    return text if match is not None and match.group("prefix") in prefixes else None


def given(head: LedgerHead | None, provisional: str, member: str | None, declared: Callable[[str], str]) -> str | None:
    """The final id that `head`'s `map` gives the draft of the judged tree that states `provisional`, by its `draft` line
    where it names `member`; None where it gives none, or gives that id's numbers to other documents (ADR-2.2). `declared`
    reads an id of a former prefix in the declared one, on both sides of a line."""
    if head is None:
        return None
    stated = next((draft for draft in head.stated if (draft.draft, draft.member) == (provisional, member)), None)
    if stated is not None:
        return stated.final
    return next((declared(final) for draft, final in head.giving if declared(draft) == provisional), None)


def settled(data: bytes, finals: dict[str, str], declared: Callable[[str], str]) -> bytes:
    """`data` with every Provisional id `finals` gives a final id replaced by it, wherever it stands, one written in a
    former prefix read by `declared`: what a draft file and the final file a stopped sync wrote of it are compared as."""
    return re.sub(rb"(?<![A-Za-z0-9_-])" + _PROVISIONAL.pattern.encode("ascii") + rb"(?![A-Za-z0-9_-])",
                  lambda found: finals.get(declared(found[0].decode("ascii")), found[0].decode("ascii")).encode("ascii"),
                  data)


def granted(registry: Registry, head: LedgerHead | None) -> dict[str, str]:
    """The final id a Citation of each Provisional id of `head`'s `map` means in the judged tree, each side read with a former
    prefix of the registry as its declared one (ADR-1.2, ADR-2.2), so a prefix change orphans no recorded draft: the number
    given to the draft the tree states under it, or, where the tree states none, the only number of that id."""
    if head is None:
        return {}
    finals = _finals(registry, head)
    stated: dict[str, set[str | None]] = {}
    for draft in head.stated:
        stated.setdefault(draft.draft, set()).add(draft.final)
    meant = {draft: stated.get(draft, set(numbers)) for draft, numbers in finals.items()}
    return {draft: final for draft, one in meant.items() if len(one) == 1 for final in one if final is not None}


def choices(registry: Registry, head: LedgerHead | None) -> dict[str, tuple[str, ...]]:
    """The final ids of each Provisional id that two documents had and that the judged tree states no draft of, by number: a
    Citation of it may mean either (ADR-2.2)."""
    if head is None:
        return {}
    stated = {draft.draft for draft in head.stated}
    return {draft: tuple(sorted(numbers, key=lambda final: int(final.rpartition("-")[2])))
            for draft, numbers in _finals(registry, head).items() if len(numbers) > 1 and draft not in stated}


def _finals(registry: Registry, head: LedgerHead) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for draft, final in head.giving:
        found = out.setdefault(registry.declared_form(draft), [])
        found += [declared] if (declared := registry.declared_form(final)) not in found else []
    return out


def granted_all(state: DesiredState, heads: dict[str, LedgerHead | None]) -> dict[str, str]:
    """What a Citation of each Provisional id of every declared registry's `map` means (`granted`)."""
    return {draft: final for key, registry in state.registries.items()
            for draft, final in granted(registry, heads.get(key)).items()}


def file_title(written: str, data: bytes) -> str | None:
    """The title the first line of a file's `data` gives after the id `written`, None when that line does not carry it."""
    first, lead = data.split(b"\n", 1)[0].decode("utf-8", "replace").rstrip("\r"), f"# {written}"
    return after_lead(first[len(lead):], True) if first.startswith(lead) else None


@dataclass(frozen=True)
class Draft:
    """One draft a tree states: its Provisional id, its registry, the file that holds it (the draft's own file, or
    the registry's file), and for a row its row and title."""

    entry_id: str
    registry: Registry
    path: str
    row: FileRow | None = None
    title: str | None = None
    written: str = ""
    """The Provisional id as the draft's file name or row writes it: in a former prefix of its registry when so
    written (ADR-2.2), `entry_id` reading it in the declared one."""
    member: str | None = None
    """For a drafted adoption (ADR-34.2.9), the file or row `<file>#<key>` its `draft` line names, which its
    Provisional id cites in the tree; None for a draft that writes its own id."""


def stated(state: DesiredState, tree: Tree, rows: Callable[[bytes | None, Registry], RowTable]) -> list[Draft]:
    """Every draft `tree` states, in draft order (`order`). `rows` reads a file registry's rows (the derived index's
    cached parse)."""
    tree.prepare(state.registries.values())
    found: list[Draft] = []
    for registry in state.registries.values():
        if not registry.is_file:
            found.extend(Draft(entry_id, registry, path, written=path.rpartition("/")[2].removesuffix(".md"))
                         for path in tree.files(registry.path) if (entry_id := registry.draft_of(path)) is not None)
            continue
        data = tree.read(registry.path) if registry.path in tree.files(registry.path) else None
        if data is None:
            continue
        with leftout.reading(registry.path):
            table = rows(data, registry)
            found.extend(Draft(registry.declared_form(written), registry, registry.path, row, title, written)
                         for row in table.rows if (drafted := row_draft(registry, row)) is not None
                         for written, title in [drafted])
    found.extend(lined(state, tree, rows))
    return sorted(found, key=lambda draft: order(draft.entry_id))


def lined(state: DesiredState, tree: Tree, rows: Callable[[bytes | None, Registry], RowTable]) -> list[Draft]:
    """The drafted adoptions of `tree` (ADR-34.2.9): each `draft` line of its Moves file naming a candidate of a
    Registry of numbered documents under a Provisional id of that Registry, as a draft its id cites, the file or the
    row the line names: the tree holds it, whatever the `map` says."""
    from . import moves as movesfile
    from .adoption import owning_registry

    out: list[Draft] = []
    for _, provisional, member in movesfile.read(tree, state.as_declared).named_drafts:
        path, _, key = member.partition("#")
        registry = owning_registry(state, path)
        if registry is None or provisional_of(registry.prefixes, provisional) is None:
            continue
        if not registry.is_file:
            if path in tree.files(registry.path):
                out.append(Draft(registry.declared_form(provisional), registry, path, written=provisional,
                                 member=member))
            continue
        data = tree.read(registry.path) if registry.path in tree.files(registry.path) else None
        row = None
        with leftout.reading(registry.path):
            row = rows(data, registry).find(key) if data is not None else None
        if row is not None:
            out.append(Draft(registry.declared_form(provisional), registry, registry.path, row, row.title,
                             provisional, member))
    return out


def row_draft(registry: Registry, row: FileRow) -> tuple[str, str] | None:
    """The Provisional id, as the row writes it, and the title of a file registry's row carrying a Provisional id where
    the id is written (a row heading under the row syntax, an id-keyed table row's key cell), in the registry's
    declared prefix or a former one (ADR-2.2, `Registry.declared_form` reads it), None for any other row. Such a row is
    a draft whichever clone minted it, never a candidate."""
    form = registry.rows
    if row.number is not None:
        return None
    if form.on == rowform.HEADING:
        return rowform.draft_heading(form, registry.prefixes, row.title)
    if form.key == rowform.ID_KEY:
        entry_id = provisional_of(registry.prefixes, dict(row.fields).get(form.column, ""))
        return (entry_id, row.title) if entry_id is not None else None
    return None
