"""`tessr resolve <address>`: one address, answered against one judged tree, read
only. Bound or followed: the path, byte range and line range; retired: the id, its reason and, when the ledger names
its successor, the chain of successors; released, removed (naming the removing commit), pending, unbound, never
allocated, or no such section: refused with its code; history the clone lacks: exit 2."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any, Callable

from .. import quantity
from ..config import declare as declaring
from ..config.config import ROOT, DesiredState, GlobalRegistry, Registry
from ..documents import address as grammar
from ..foundation import leftout, wire
from ..foundation.gitio import Git, failed
from ..foundation.errors import Blank, Diagnostic, TesseraError, adoption, branch_in_next, command, fail, flagged, in_next, literal, operand
from ..registries import drafts, ledger
from ..registries.changed_names import changed_names
from ..registries.entries import (DRAFT, EntryState, FOLLOWED, OTHER_KIND, PENDING, RELEASED, REMOVED, RETIRED, SHALLOW,
                                  UNBOUND, Judgement, landed_clause, landed_pending, pending_next, released_error, relink_path, removed_error, restorable, shallow_error, sole_candidate, stated_numbers,
                                  unbound_error)
from ..documents.markdown import split_lines
from ..registries.index import UNREAD_NODES, DerivedIndex
from ..registries.kept_places import LastTitles
from ..registries.names import NamesJudgement, entry_unbound, landed_global
from ..registries.trees import WORKTREE, Tree

UNKNOWN = "unknown"
Successors = Callable[[Registry], dict[int, str]]


_PADDED = re.compile(r"([^.\-]+)-(0+[0-9]+)((?:[.].+)?)\Z")
"""An argument shaped as an address but for the leading zeros of its number: its prefix, its digits, its segments."""


def without_zeros(padded: re.Match[str]) -> str | None:
    """The Address a match of `_PADDED` reads as, its number written without its leading zeros; None when that is no
    Address."""
    address = f"{padded.group(1)}-{padded.group(2).lstrip('0')}{padded.group(3)}"
    return address if grammar.parse(address) is not None else None


def unpadded(state: DesiredState, text: str) -> str | None:
    """The Address `text` reads as but for the zeros of its number, when its prefix is declared (ADR-26.2.24.2): what
    `check` reads a padded lookalike as (`E-CITE-PADDED`); None for any other text."""
    match = _PADDED.match(text)
    if match is None or match.group(1) not in state.prefixes():
        return None
    return without_zeros(match)


def relaxed_reading(state: DesiredState, text: str) -> str | None:
    """The Address an argument written with leading zeros reads as when its prefix is read under the cite policy
    `relaxed` (ADR-7.2): `DEC-005.2` is `DEC-5.2`; None for any other text, a padded one under `strict` included."""
    match = _PADDED.match(text)
    if match is None or match.group(1) not in state.relaxed():
        return None
    return without_zeros(match)


def padded_error(text: str, address: str) -> TesseraError:
    """`E-RESOLVE-ADDRESS` for an argument of `brief` or `resolve` that would be `address`, an Address of a declared
    prefix, but for the zeros of its number (ADR-26.2.24.2): read as `check` reads it, never as a term; the "did you
    mean" names the Entry it reads as, with its title or its state (`suggestions`)."""
    return fail("E-RESOLVE-ADDRESS", text, f"{text} reads as {address} but for the zeros of its number, so it names "
                "nothing", "an address without leading zeros", f'"{text}"',
                "write the address without leading zeros")


def _address_error(text: str, why: str, expected: str, next_action: str) -> TesseraError:
    return fail("E-RESOLVE-ADDRESS", text, f"the address does not resolve as written ({why})", expected,
                f'"{text}"', next_action)


@dataclass(frozen=True)
class FormerReading:
    """How a token written in a former prefix reads (ADR-1.2, ADR-2.2): its prefix, the declared ledgers it is a
    former prefix of (key, declared prefix), the undeclared ledgers that own it too, each declared owner's rewrite
    (key, rewritten token), and `one`, its one rewrite, None where it offers a choice. A Provisional id's rewrite is the
    final id a declared owner's `map` records for the draft in that owner's prefix, else the draft in it; where two
    ledgers own the prefix, the `map` files decide first: a draft exactly one of them records has its final id as its
    one rewrite."""

    prefix: str
    owners: tuple[tuple[str, str], ...]
    undeclared: tuple[str, ...]
    rewrites: tuple[tuple[str, str], ...]
    one: str | None
    mapped: bool


def former_reading(state: DesiredState, text: str, granted: Callable[[], dict[str, str]] = dict) -> FormerReading | None:
    """The reading of `text` when it is written in a former prefix, else None; `granted()` gives the declared
    registries' `map` files read in their declared prefixes (`drafts.granted`), read only for a Provisional id."""
    head = text.split(".", 1)[0]
    parsed = grammar.parse(text)
    prefix = parsed.prefix if parsed is not None else grammar.provisional_prefix(head)
    owners = state.former_prefixes().get(prefix) if prefix is not None else None
    if owners is None:
        return None
    undeclared = state.undeclared_owners.get(prefix, ())
    rewrites = tuple((key, declared + text[len(prefix):]) for key, declared in owners)
    if parsed is None:
        finals = [(key, found) for key, declared in owners
                  if (found := granted().get(declared + head[len(prefix):])) is not None]
        if len(finals) == 1:
            final = finals[0][1] + text[len(head):]
            return FormerReading(prefix, owners, undeclared, ((finals[0][0], final),), final, True)
    one = rewrites[0][1] if len(rewrites) == 1 and not undeclared else None
    return FormerReading(prefix, owners, undeclared, rewrites, one, False)


def former_refusal(state: DesiredState, text: str, verb: str,
                   granted: Callable[[], dict[str, str]] = dict, after: str = "") -> TesseraError | None:
    """`E-RESOLVE-ADDRESS` for an address written in a former prefix (ADR-1.2, AC-282), a Provisional id included
    (ADR-2.2, `former_reading`), its `next:` the whole command run again on its one rewrite, `verb` before it and
    `after`, the command's other arguments as typed, after it (ADR-5.2), or, where two ledgers own the prefix (ADR-1.2,
    two owners), on each declared owner's; None for any other text."""
    reading = former_reading(state, text, granted)
    if reading is None:
        return None
    prefix = reading.prefix
    if reading.one is not None:
        key = reading.rewrites[0][0]
        declared = dict(reading.owners)[key]
        return _address_error(text, f"{prefix} is a former prefix of registry {key}, whose prefix is {declared}",
                              reading.one, f"{prefix} is a former prefix of registry {key}: tessr {verb} "
                              f"{operand(reading.one)}{after}")
    keys = sorted([*(key for key, _ in reading.owners), *reading.undeclared])
    choices = [f"tessr {verb} {operand(rewritten)}{after} if it means that of registry {key}"
               for key, rewritten in reading.rewrites]
    choices += [f"none if it means {in_next(text, 'what was typed')} of registry {in_next(key, 'named above')}, no longer declared" for key in reading.undeclared]
    return _address_error(text, f"{prefix} is a former prefix under which the ledgers of registries "
                          f"{', '.join(keys[:-1])} and {keys[-1]} granted numbers",
                          " or ".join(rewritten for _, rewritten in reading.rewrites), "; or ".join(choices))


def _pending_error(text: str, why: str, next_action: str, found: str = "no document yet") -> TesseraError:
    return fail("E-RESOLVE-PENDING", text, f"the entry is pending in this tree ({why})",
                "an entry whose document is in the judged tree", found, next_action)


NO_DRAFT = "no draft of this tree states it"
"""`E-RESOLVE-PENDING`'s `found` for a Provisional id no draft of the judged tree states (AC-277)."""


def root_title(entry_id: str, heading: str, former: tuple[str, ...] = ()) -> str:
    """An entry document's title: its root title heading, less the `<id> — ` lead `tessr mint` writes, the id
    written in its declared prefix or in a `former` one (ADR-1.2), as a heading minted before a prefix change holds it."""
    number = entry_id.rpartition("-")[2]
    for written in (entry_id, *(f"{prefix}-{number}" for prefix in former)):
        lead = f"{written} — "
        if heading.startswith(lead):
            return heading[len(lead):]
    return heading


@leftout.of_tree(0)
def hop_title(tree: Tree, index: DerivedIndex, registry: Registry, entry: EntryState, address: str) -> str | None:
    """The title of the node at `address` in the judged tree; None when the tree holds no document or row for it, or
    no node at that address."""
    data = tree.shown(entry.path) if entry.declares else None
    if data is None:
        return None
    row = index.rows(data, registry).find(entry.key) if entry.key is not None else None
    if entry.key is not None and row is None:
        return None
    table = index.entry_addresses(registry, entry.path, data, entry.entry_id, entry.key)
    if table is UNREAD_NODES:
        return None
    if address == entry.entry_id:
        return row.title if row is not None else root_title(entry.entry_id, table["root"][6], registry.former)
    return next((node[6] for node in table["nodes"] if node[0] == address), None)


def superseded_by(state: DesiredState, tree: Tree, index: DerivedIndex, judge: Callable[[Registry], Judgement],
                  successors: Successors, registry: Registry | GlobalRegistry, number: int,
                  named: Callable[[], NamesJudgement] | None = None) -> list[dict[str, Any]]:
    """The chain of successors of the retired entry `number` (ADR-5.2), in order, each hop its address,
    title and state in the judged tree: followed while a hop is retired with a successor, ended by the first hop that
    is not (bound, retired with none, released, removed, unbound, pending, or `unknown` when its registry is no
    longer declared or never allocated its number). Empty when the ledger names no successor. A chain cannot close on
    itself, since a successor is bound when it is named; a hop already met ends it all the same, so a ledger written
    by hand never loops a read. The entry and a hop may be the global registry's (ADR-23.2.4): such a hop is judged
    by `named`, its judgement in the tree, and titled by its row's primary name as the tree declares it, with no
    title where the tree declares none of its names; such a hop with a name carries it, `name`, by which a reader is
    sent to it, never by its number (ADR-23.2.10); `successors` reads its ledger as any registry's."""
    prefixes: dict[str, Registry | GlobalRegistry] = {reg.prefix: reg for reg in state.registries.values()}
    if state.names is not None and named is not None:
        prefixes[state.names.prefix] = state.names
    hops: list[dict[str, Any]] = []
    seen = {(registry.key, number)}
    address = successors(registry).get(number)
    while address is not None:
        parsed = grammar.parse(address)
        owner = prefixes.get(parsed.prefix) if parsed is not None else None
        if owner is not None and owner is state.names:
            judgement = named()
            held = judgement.entries.get(parsed.number) if not parsed.segments else None
            row = judgement.row_of(parsed.number) if held is not None else None
            hop_state, title = held, row.names[0].name if row is not None else None
            if hop_state is not None and title is not None:
                hops.append({"address": address, "title": title, "state": hop_state, "name": title})
                if hop_state != RETIRED or (owner.key, parsed.number) in seen:
                    break
                seen.add((owner.key, parsed.number))
                address = successors(owner).get(parsed.number)
                continue
        else:
            entry = judge(owner).entries.get(parsed.number) if owner is not None else None
            hop_state = entry.state if entry is not None else None
            title = hop_title(tree, index, owner, entry, address) if entry is not None else None
        if hop_state is None:
            hops.append({"address": address, "title": None, "state": UNKNOWN})
            break
        hops.append({"address": address, "title": title, "state": hop_state})
        if hop_state != RETIRED or (owner.key, parsed.number) in seen:
            break
        seen.add((owner.key, parsed.number))
        address = successors(owner).get(parsed.number)
    return hops


def above_view(state: DesiredState, head: ledger.LedgerHead | None, number: int | None) -> int | None:
    """The counter of a registry's ledger in this clone's view when `number`, a number a file name or a row key
    states, stands above it in a clone of a remote; None in local mode, for no stated number, at
    or below the counter, and with no ledger of the registry in the view (none fetched, or one projected from its
    initialisation), whose absence is reported on its own."""
    if state.local_mode or number is None or head is None or head.projected or number <= head.counter:
        return None
    return head.counter


def above_view_found(entry_id: str, counter: int, fetched: bool = False) -> str:
    """The `found` of an unregistered candidate stating a number above the ledger view: before a fetch, that
    it may have been granted; once the ledgers were fetched, the counter alone, the message saying it was never
    granted (ADR-26.2.24.5): a finding never says both."""
    return f"{entry_id} above this clone's ledger view at counter {counter}" if fetched else \
        f"{entry_id} {wire.above_view(counter)}"


def above_view_before(entry_id: str, counter: int) -> str:
    """What the message of an unregistered candidate stating a number above the ledger view adds before a fetch
    (ADR-26.2.24.5): it may have been granted since the last fetch, and nothing about what it is after one; its
    `next:` is the refresh."""
    return f"{entry_id} stands above this clone's ledger view at counter {counter}, so it may have been granted since " \
        "the last fetch"


def above_view_fresh(entry_id: str, counter: int) -> str:
    """What the message of an unregistered candidate stating a number above the ledger view adds when no commit of this
    clone states that number (`uncommitted`): the adoption, its `next:`, settles it against the remote's ledger."""
    return f"{entry_id} stands above this clone's ledger view at counter {counter}, in no commit: tessr adopt checks " \
        "the remote's ledger before it grants it"


def above_view_after(claimed: str) -> str:
    """What the message of an unregistered candidate stating a number above the ledger view adds (ADR-26.2.21): a number
    still above after the fetch was never allocated, so it is a document to claim, by `claimed`
    (`claim`, its operand the candidate), or to rename; never a wrong id. It is said once the ledgers were fetched
    (`check --fetched`, or a lazy fetch that moved nothing); before, `above_view_before` says what the number may be."""
    return f"still above after the fetch, it was never allocated: claim it with {claimed}, or rename it"


def claim(git: Git, index: DerivedIndex, state: DesiredState, stated: dict[str, set[int]], operands: list[str],
          read: dict[tuple[str, str], set[int]] | None = None) -> str:
    """`<claim>` (ADR-26.2.21): the command that claims numbers stated above the ledger view, `stated` by registry
    key, by the plan of the adoption of `operands` (storage paths, or members), with the file made present first: an
    adoption grants for good, so a line names its plan (ADR-26.2.24.7's rule 1). `tessr adopt` adopts what the working
    tree holds, so when `HEAD` holds every file or row stating those numbers it is `tessr adopt … --plan` alone; when the default branch's commit C, as last fetched, holds them and `HEAD` does not, the fast-forward to C
    comes first, from the default branch, switched to first from any other checkout (a detached `HEAD` included). A
    number C does not state either (a candidate only a branch, the index or the working tree holds) is
    claimed by `tessr adopt` alone: C has nothing of it to bring. The merge reads the fetched C and no network, so the
    command is a function of `HEAD`, C and the view. `read`, kept by a caller that claims many numbers in one run,
    holds the numbers each commit's storage states, by (commit, registry key), so each is read once."""
    adopt = adoption(*operands)
    return adopt if state.local_mode else brought(git, index, state, stated, adopt, read)


def brought(git: Git, index: DerivedIndex, state: DesiredState, stated: dict[str, set[int]], act: str,
            read: dict[tuple[str, str], set[int]] | None = None) -> str:
    """`act`, a command on the files or rows that state the numbers `stated`, by registry key, after what brings them into
    the working tree: nothing where `HEAD` holds them, or the default branch's commit C does not; else the fast-forward
    to C, from the default branch, switched to first from any other checkout. `read` as `claim` keeps it."""
    read = {} if read is None else read
    head = git.resolve("HEAD")
    if state.coordinate is None or head is not None and _states(git, index, state, head, stated, read) \
            or not _states(git, index, state, state.coordinate, stated, read):
        return act
    if state.local_mode:
        return f"on {branch_in_next(state.default_branch)}: {act}"
    merge = f"bring {branch_in_next(state.default_branch)} up to {in_next(state.default_ref, 'the default branch')}, then: {act}"
    current = git.run("symbolic-ref", "--quiet", "--short", "HEAD")
    if current.returncode == 0 and current.name == state.default_branch:
        return merge
    return f"on {branch_in_next(state.default_branch)}: {merge}"


def uncommitted(git: Git, index: DerivedIndex, state: DesiredState, key: str, number: int,
                read: dict[tuple[str, str], set[int]] | None = None) -> bool:
    """Whether `number`, stated by a candidate of registry `key` above the ledger view, reaches this clone through no
    commit: neither `HEAD` nor the default branch's commit as last fetched states it in that storage (ADR-26.2.24.7).
    Then no other clone granted it to that candidate, a fetch cannot make it resolve, and `tessr adopt`, which reads
    the remote's ledger before it grants and refuses a number another clone took, is the one action. `read` as
    `claim` keeps it."""
    read = {} if read is None else read
    head = git.resolve("HEAD")
    return not state.local_mode and state.coordinate is not None \
        and not (head is not None and _states(git, index, state, head, {key: {number}}, read)) \
        and not _states(git, index, state, state.coordinate, {key: {number}}, read)


def _states(git: Git, index: DerivedIndex, state: DesiredState, commit: str, stated: dict[str, set[int]],
            read: dict[tuple[str, str], set[int]]) -> bool:
    """Whether `commit`'s tree states every number of `stated`, by registry key, in that registry's storage; each
    storage's numbers read once into `read`."""
    unread = [key for key in stated if (commit, key) not in read]
    specs = {key: f"{commit}:{state.registries[key].path}" for key in unread}
    found = git.object_ids(list(specs.values())) if specs else {}
    for key in unread:
        stored = found[specs[key]]
        read[commit, key] = (stated_numbers(git, index, state.registries[key], commit, *stored) if stored is not None
                             else set())
    return all(numbers <= read[commit, key] for key, numbers in stated.items())


def fetched_unknown(entry_id: str) -> str:
    """What a number above the fetched counter is once the caller states the ledgers were just fetched
    (`check --fetched`): a wrong id."""
    return f"{entry_id} was never allocated, though the ledgers were just fetched"


ABOVE_VIEW_PLAN_NEXT = wire.FETCH_NEXT
"""The `next` of an adoption plan holding an assignment stating a number above the ledger view: the fetch
alone; the plan's text says, on a line of its own, what a number still above after it is
(`wire.ABOVE_VIEW_PLAN_AFTER`)."""


def listed_paths(git: Git, state: DesiredState) -> list[str]:
    """The files `init`'s discovery reads (ADR-26.2.21): those of the default branch's commit as last fetched, or of
    the index when the default branch has no commit."""
    listed = (git.check("ls-tree", "-r", "-z", "--name-only", state.coordinate) if state.coordinate is not None
              else git.check("ls-files", "-z")).stdout
    return [record.decode("utf-8", "surrogateescape") for record in listed.split(b"\0") if record]


def discovered(git: Git, state: DesiredState) -> list[declaring.Folder]:
    """The folders of documents `init`'s discovery finds (ADR-26.2.21) among `listed_paths`."""
    return declaring.discover(listed_paths(git, state))


FOLDER = "<folder>"
"""The operand a suggested command leaves for the user when discovery finds no folder, or several (ADR-26.2.21)."""


def vacant_next(state: DesiredState, registry: Registry, judgement: Judgement) -> str | None:
    """The `next:` of an unknown id of a registry that holds no Entry (ADR-26.2.21): its Ledger holds no row and its
    storage holds no markdown file in the judged tree, so the id is likely true and the registry in the wrong place;
    the move names the one folder `init`'s discovery recognises as the registry's key, else `<folder>`. None for a
    registry that holds an Entry, whose unknown id is a wrong id (`unknown_next`), and for a Ledger this clone holds no
    view of (none fetched, or one projected from its initialisation), whose rows it cannot know: the fetch comes
    first."""
    if judgement.head is None or judgement.head.projected or judgement.entries:
        return None
    held = judgement.tree.files(registry.path)
    if registry.is_file and registry.path in held or not registry.is_file and any(
            path.endswith(declaring.MARKDOWN) for path in held):
        return None
    folders = [folder.path for folder in discovered(judgement.tree.git, state)
               if folder.recognised is not None and folder.recognised[0] == registry.key]
    return (f"registry {registry.key} holds no entry at {_storage_in_next(registry)}: if {registry.prefix} documents live in "
            f"another folder, move the registry there: tessr registry move {operand(registry.key)} "
            f"{flagged('--path', folders[0]) if len(folders) == 1 else f'--path {FOLDER}'}")


def _storage_in_next(registry: Registry) -> str:
    return in_next(registry.path, f"the {'file' if registry.is_file else 'folder'} named above")


def vacant_found(registry: Registry | GlobalRegistry, entry_id: str, vacant: str | None) -> str:
    """The `found` of an unknown id: with the storage that `vacant_next` does not repeat."""
    held = vacant is None or _storage_in_next(registry).strip('"') == registry.path
    return entry_id if held else f"{entry_id}; registry {registry.key} is stored at {literal(registry.path)}"


def undeclared_error(state: DesiredState, git: Git, text: str, prefix: str) -> TesseraError:
    """`E-RESOLVE-ADDRESS` for an Address in a prefix no registry declares (ADR-26.2.21): its `next:` is the
    declaration, naming the one numbered folder of `init`'s discovery whose names state that prefix, else, when none
    does and the numbered records at the repository root state it, the root's declaration when they state no other
    prefix (ADR-5.2), else their move into a folder and its declaration; else `<folder>`."""
    paths = listed_paths(git, state)
    folders = [folder.path for folder in declaring.discover(paths) if folder.prefix == prefix]
    roots = declaring.root_records(paths) if not folders else []
    root = next((found for found in roots if found.prefix == prefix), None)
    declared = (f"tessr setup declare {operand(ROOT)} --prefix {prefix}" if root is not None and len(roots) == 1
                else f"move the numbered documents at the repository root into a folder and declare it: "
                f"{declaring.move_command(root, True)}" if root is not None
                else f"{command('tessr setup declare', [folders[0] if len(folders) == 1 else Blank(FOLDER)], f'--prefix {prefix}')}")
    return fail("E-RESOLVE-ADDRESS", text, f"{prefix} is a prefix no registry declares",
                f"an address with a declared prefix ({', '.join(state.prefixes())})", prefix,
                f"declare the registry of {prefix} first, its key permanent and its prefix taken for good once its "
                f"ledger exists: {declared}")


CORRECT_ID = "correct the id"
"""The `next:` of a Citation of an id that is a wrong one (ADR-26.2.24.7): it names no id, since a near number that
resolves is a suggestion, never an answer."""


def unfetched_above(state: DesiredState, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None,
                    number: int, vacant: str | None = None) -> bool:
    """Whether an id with no ledger row stands above the Ledger view of a clone of a remote, the first rows of
    ADR-26.2.24.7's table: not in Local mode, not at or below the counter, not decided by a declaration's projection
    (`head.decided`, ADR-8.2), and not in a Registry that holds no Entry (`vacant`, AC-341)."""
    counter = head.counter if head is not None else registry.counter_start - 1
    return vacant is None and not (head is not None and head.decided) and not state.local_mode and number > counter


def skipped(registry: Registry | GlobalRegistry, counter: int, number: int) -> bool:
    """Whether `number`, which no row of `registry`'s Ledger holds, is one its counter, `counter`, moved past without
    granting it (ADR-5.2): an adoption's skip, which `tessr mint` never grants. A number below `counter_start` was never
    in the numbering, and one above the counter is not yet reached."""
    return registry.counter_start <= number <= counter


SKIPPED = ", whose counter skipped it"
"""What a refusal of a number no Ledger row holds adds when the counter skipped it (`skipped`, ADR-26.2.24.7): the
range up to the counter holds it, so naming that range explains nothing."""


def held_range(registry: Registry | GlobalRegistry, counter: int, number: int) -> bool:
    """Whether the range of ids up to `registry`'s counter `counter` holds `number`, so that naming that range would
    not say why the number is refused (ADR-26.2.24.7)."""
    return registry.counter_start <= counter and number <= counter


def unknown_expected(registry: Registry | GlobalRegistry, counter: int, number: int) -> str:
    """The `expected` of `E-CITE-UNKNOWN` for `number` under `registry`'s counter `counter` (ADR-26.2.24.7): an id
    the Ledger holds when the range up to the counter holds the number refused (`held_range`); else an id up to the
    counter, or none yet."""
    if held_range(registry, counter, number):
        return f"an id the {registry.key} ledger holds"
    return f"an id up to {registry.entry_id(counter)}" if counter >= registry.counter_start else "no id yet"


def unknown_message(state: DesiredState, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None,
                    number: int, fetched: bool, vacant: str | None = None) -> str:
    """The message of `E-CITE-UNKNOWN` (ADR-26.2.24.7): above the Ledger view with no fetch, the head this clone last
    fetched; above it once the ledgers were fetched, that the id was never granted; else that it was never allocated.
    A Citation reaches the first with a fetched head only (`ABOVE_UNFETCHED`); a head projected from an initialisation
    stands for a Ledger that an earlier fetch did not find, so nothing above it was ever allocated (ADR-22.2.5)."""
    entry_id = registry.entry_id(number)
    if not unfetched_above(state, registry, head, number, vacant) or not fetched and head is not None and head.projected:
        counter = head.counter if head is not None else registry.counter_start - 1
        return f"{entry_id} was never allocated in registry {registry.key}" + (
            SKIPPED if skipped(registry, counter, number) else "")
    if fetched:
        return fetched_unknown(entry_id)
    if head is None:
        raise RuntimeError(ABOVE_UNFETCHED.format(entry_id=entry_id, key=registry.key))
    return f"{entry_id} is above this clone's view of the {registry.key} ledger, last fetched at head {head.commit[:12]}"


def resolve_unknown(registry: Registry | GlobalRegistry, counter: int, number: int) -> str:
    """The message of `E-RESOLVE-UNKNOWN` for `number` under `registry`'s counter `counter`: never allocated, and,
    when the counter skipped it (`skipped`), says so."""
    return f"the id was never allocated in registry {registry.key}" + (
        SKIPPED if skipped(registry, counter, number) else "")


def resolve_expected(registry: Registry | GlobalRegistry, counter: int, number: int) -> str:
    """The `expected` of `E-RESOLVE-UNKNOWN`: an id the Ledger holds when the range up to the counter holds the
    number (`held_range`), else an allocated id with the counter, as `unknown_expected` reads it."""
    if held_range(registry, counter, number):
        return f"an id the {registry.key} ledger holds"
    return f"an allocated id of {registry.key} (counter {counter})"


ABOVE_UNFETCHED = ("{entry_id} is cited above the view of the {key} ledger, which this clone never fetched: check refuses "
                   "such a Registry E-CHECK-LEDGER at C1, before any citation verdict, so no E-CITE-UNKNOWN is built "
                   "for it; a change that judges citations first must give this case a message of its own")
"""The invariant `unknown_message` relies on (ADR-26.2.24.7): a Citation above the view of a Registry whose Ledger this
clone holds no head of, not even one projected from its initialisation, never reaches it, since C1 refuses that
Registry `E-CHECK-LEDGER` first (tests/citations/test_check.py's AC-69 ordering test). It fails loudly, never with a
message that names no head."""


def refetch(tree: str) -> str:
    """The one action of a finding above the Ledger view before a fetch (ADR-26.2.24.7): the fetch, then the check of
    the request's `tree` that states it (`--fetched`), so the route ends at the second row's answer; the working tree,
    `check`'s default, named by no `--tree`."""
    named = "" if tree == WORKTREE else f" --tree {operand(tree)}"
    return f"{wire.FETCH_NEXT} && tessr check{named} --fetched"


def listing_debt(text: str, tree: str) -> str:
    """`text`, the `next:` of a debt finding, with `refetch(tree)` in it made to list debt (ADR-26.2.24.7 as amended
    on 2026-12-07): `check --fetched` alone lists no debt finding, so the route would end on a verdict that does not
    name the number it was given for. Any other text as it is."""
    route = refetch(tree)
    return text.replace(route, f"{route} --debt")


def unknown_next(state: DesiredState, registry: Registry | GlobalRegistry, head: ledger.LedgerHead | None, number: int,
                 fetched: bool, vacant: str | None = None, tree: str = WORKTREE, asked: str | None = None,
                 verb: str = "check") -> str:
    """The one action of an id with no ledger row (ADR-26.2.24.7). `vacant`, the registry's
    `vacant_next` when it holds no Entry, is the `next:` whatever else holds (AC-341). Above the Ledger view of a
    clone of a remote (`unfetched_above`) and before any fetch, the fetch and the judgement that states it: for a
    Citation, `refetch` of the request's `tree`; for a refused read, `verb` (`resolve` or `brief`) of the Address as
    `asked`, whose read fetches (ADR-26.2.8). Otherwise, and once `fetched` (`check --fetched`, or a lazy fetch), the
    correction: `tessr mint` is never offered, nor an exemption, which `tessr explain E-CITE-UNKNOWN` names."""
    if vacant is not None:
        return vacant
    if (fetched or not unfetched_above(state, registry, head, number)
            or verb == "check" and head is not None and head.projected):
        return CORRECT_ID if verb == "check" else "correct the address"
    if verb == "check":
        return refetch(tree)
    return f"{wire.FETCH_NEXT} && tessr {verb} {operand(asked if asked is not None else registry.entry_id(number))}"


def global_row(tree: Tree, judgement: NamesJudgement, number: int) -> dict[str, Any] | None:
    """Where a global entry is declared in the judged tree (ADR-23.2.1): its row's file, line, byte range (the line,
    its line ending included), primary name, its table's header line, and its meaning: the row's line text as the
    tree shows it, on that line. A registry's entry (ADR-23.2.6) is declared at its `title` line of the configuration
    that judges the tree, and its meaning is its `description`, on the lines that write it, empty when it has none.
    None when no row declares it."""
    row = judgement.row_of(number)
    data = (judgement.config if row.registry is not None else tree.shown(row.path)) if row is not None else None
    if data is None:
        return None
    split = judgement.split.get(row.path)
    if split is None or split[0] is not data:
        split = (data, split_lines(data))
        if not failed():
            judgement.split[row.path] = split
    source = split[1][row.line - 1]
    found = {"path": row.path, "line": row.line, "bytes": [source.start, source.end_with_newline],
             "name": row.names[0].name, "header_line": row.header_line}
    if row.registry is not None:
        first, last, text = row.meaning if row.meaning is not None else (row.line, row.line, "")
        return {**found, "lines": [first, last], "text": text}
    return {**found, "lines": [row.line, row.line],
            "text": data[source.start:source.end_with_newline].decode("utf-8", "replace")}


def _resolve_global(state: DesiredState, tree: Tree, parsed: grammar.Address, judgement: NamesJudgement,
                    reasons: Callable[[Any], dict[int, str]], chain: Callable[[], list[dict[str, Any]]],
                    fetched: bool, verb: str) -> dict[str, Any]:
    """`resolve` of an address of the global registry (ADR-23.2.1): a table row, which holds no address inside it."""
    registry = judgement.registry
    entry_state = judgement.entries.get(parsed.number)
    if entry_state is None:
        counter = judgement.head.counter if judgement.head is not None else 0
        raise fail("E-RESOLVE-UNKNOWN", parsed.entry_id, resolve_unknown(registry, counter, parsed.number),
                   resolve_expected(registry, counter, parsed.number), parsed.entry_id,
                   unknown_next(state, registry, judgement.head, parsed.number, fetched, asked=str(parsed),
                                verb=verb))
    base = {"address": str(parsed), "id": parsed.entry_id, "registry": registry.key, "tree": tree.label}
    row = global_row(tree, judgement, parsed.number)
    if entry_state == RETIRED:
        found = {**base, "state": RETIRED, "reason": reasons(registry).get(parsed.number, ""),
                 "path": row["path"] if row is not None else None}
        hops = chain()
        return {**found, "superseded_by": hops} if hops else found
    if entry_state == PENDING:
        if landed_global(tree.git, state, judgement, parsed.number):
            raise _pending_error(parsed.entry_id, f"{parsed.entry_id} is allocated but no row of this tree declares "
                                 f"it; {landed_clause(state.default_ref)}", f"merge {in_next(state.default_ref, 'the default branch')} into this branch")
        raise _pending_error(parsed.entry_id, f"{parsed.entry_id} is allocated but no row of this tree declares it",
                             "merge the branch that declares its row first")
    if entry_state == UNBOUND:
        raise TesseraError(entry_unbound(judgement, parsed.number))
    if parsed.segments:
        raise fail("E-RESOLVE-SECTION", str(parsed), f"{parsed.entry_id} resolves, its section does not",
                   f"an address of {parsed.entry_id} (1 addressable node in {row['path']}: a table row holds no section)",
                   str(parsed), f"correct the address, reading the entry first: tessr brief {parsed.entry_id}")
    return {**base, "state": entry_state, "path": row["path"], "kind": "root", "lines": [row["line"], row["line"]],
            "bytes": row["bytes"], "row": row["name"]}


@leftout.of_tree(1)
def resolve(state: DesiredState, tree: Tree, address_text: str, index: DerivedIndex,
            judge: Callable[[Registry], Judgement], reasons: Callable[[Any], dict[int, str]],
            releases: Callable[[Registry], dict[int, int]],
            removal: Callable[[Registry, EntryState], str | None], successors: Successors,
            named: Callable[[], NamesJudgement],
            granted: Callable[[], dict[str, str]] = dict, fetched: bool = False, verb: str = "resolve") -> dict[str, Any]:
    """`reasons`: each retired number's reason; `releases`: the epoch of the reset that released each number;
    `removal`: the commit that removed a removed entry, None when its removal is not committed; `successors`: the
    successor each retired number's ledger row names; `named`: the global registry judged in the tree, read only for
    an address of its prefix or a successor of it, and never called when the project declares none; `granted`: the
    declared registries' `map` files (`drafts.granted_all`), read only for a Provisional id in a former prefix;
    `fetched`, that the ledgers were fetched just before (a lazy fetch, ADR-26.2.8), which turns an unknown id above
    the counter from one to fetch into a wrong id (`unknown_next`); `verb`, the read that asked, `resolve` or `brief`,
    which a refresh's `next:` repeats."""
    refused = former_refusal(state, address_text, "resolve", granted,
                             f" --tree {operand(tree.label)}" if tree.label != "worktree" else "")
    if refused is not None:
        raise refused
    prefixes = {reg.prefix: reg for reg in state.registries.values()}
    head = address_text.split(".", 1)[0]
    if grammar.provisional_prefix(head) in prefixes:
        draft = next((draft for draft in drafts.stated(state, tree, index.rows) if draft.entry_id == head), None)
        if draft is None:
            raise _pending_error(address_text, "a provisional id, final once synced",
                                 "check out the branch that holds the draft", NO_DRAFT)
        base = {"address": address_text, "id": head, "registry": draft.registry.key, "tree": tree.label}
        return _addressed(index, tree, draft.registry, base, DRAFT, draft.path,
                          draft.row.key if draft.row is not None else None, address_text != head)
    parsed = grammar.parse(address_text)
    if parsed is not None and state.names is not None and parsed.prefix == state.names.prefix:
        return _resolve_global(state, tree, parsed, named(), reasons,
                               lambda: superseded_by(state, tree, index, judge, successors, state.names, parsed.number,
                                                     named), fetched, verb)
    if parsed is not None and parsed.prefix not in prefixes:
        raise undeclared_error(state, tree.git, address_text, parsed.prefix)
    if parsed is None and unpadded(state, address_text) is not None:
        raise padded_error(address_text, unpadded(state, address_text))
    if parsed is None:
        declared = ", ".join(state.prefixes())
        raise _address_error(address_text, "it does not parse", f"<PREFIX>-<n>[.segment…] with a declared prefix ({declared})",
                             "write the id as a declared prefix, a dash and a number without leading zero")
    registry = prefixes[parsed.prefix]
    judgement = judge(registry)
    entry = judgement.entries.get(parsed.number)
    if entry is None:
        counter = judgement.head.counter if judgement.head is not None else registry.counter_start - 1
        vacant = vacant_next(state, registry, judgement)
        raise fail("E-RESOLVE-UNKNOWN", parsed.entry_id, resolve_unknown(registry, counter, parsed.number),
                   resolve_expected(registry, counter, parsed.number), vacant_found(registry, parsed.entry_id, vacant),
                   unknown_next(state, registry, judgement.head, parsed.number, fetched, vacant, asked=address_text, verb=verb))
    base = {"address": str(parsed), "id": parsed.entry_id, "registry": registry.key, "tree": tree.label}
    if entry.state == RETIRED:
        found = {**base, "state": RETIRED, "reason": reasons(registry).get(parsed.number, ""), "path": entry.path}
        chain = superseded_by(state, tree, index, judge, successors, registry, parsed.number, named)
        return {**found, "superseded_by": chain} if chain else found
    if entry.state == RELEASED:
        raise TesseraError(released_error("E-RESOLVE-RELEASED", parsed.entry_id, registry, entry,
                                          releases(registry).get(parsed.number)))
    if entry.state == REMOVED:
        raise TesseraError(removed_error("E-RESOLVE-REMOVED", parsed.entry_id, registry, entry,
                                         removal(registry, entry), tree.label))
    if entry.state == SHALLOW:
        raise TesseraError(shallow_error(parsed.entry_id, f"the state of {parsed.entry_id}", judgement.shallow_reason))
    second = judgement.second_at(parsed.number)
    if entry.state == PENDING and second is not None:
        raise TesseraError(second.error("E-RESOLVE-PENDING", parsed.entry_id, state.default_ref))
    if entry.state == PENDING:
        held = "row" if registry.is_file else "file"
        landed = landed_pending(tree.git, index, registry, entry.row, state.coordinate)
        changed = changed_names(tree.git, index, judgement, state.coordinate, state.default_ref)
        here = next((path for path in judgement.unregistered if path not in changed.inherited
                     and changed.homeless(path) == parsed.number), None) if landed else None
        raise _pending_error(parsed.entry_id, f"{parsed.entry_id} is allocated but its {held} "
                             f"{relink_path(registry, entry.row.locator)} is not in this tree"
                             + (f"; {landed_clause(state.default_ref)}" if landed else ""),
                             f"if this tree holds the document under another name: "
                             f"{command('tessr relink', [parsed.entry_id, here])}" if here is not None else
                             pending_next(registry, parsed.entry_id, state.default_ref, landed, state.local_mode),
                             f"no {held}")
    if entry.state in (UNBOUND, FOLLOWED):
        changed = changed_names(tree.git, index, judgement, state.coordinate, state.default_ref)
        if parsed.number in changed.misplaced:
            raise TesseraError(changed.error(parsed.number))
    if entry.state == UNBOUND and second is not None:
        raise TesseraError(second.error("E-ENTRY-UNBOUND", second.member, state.default_ref))
    if entry.state == UNBOUND:
        titles = LastTitles(tree.git, index, judgement, state.coordinate)
        landed = restorable(tree.git, index, judgement, entry, state.coordinate)
        refused = unbound_error(tree.git, registry, entry, tree.label, sole_candidate(registry, judgement, entry, changed.offers_alone,
                                                                            titles.admit),
                                state.default_ref if landed else None)
        remedy = changed.unbound_next(parsed.number)
        raise refused if remedy is None else TesseraError(replace(refused.diagnostics[0], next=remedy))
    result = _addressed(index, tree, registry, base, entry.state, entry.path, entry.key, bool(parsed.segments))
    if entry.state == FOLLOWED:
        result["followed_from"] = entry.followed_from
    elif entry.state == OTHER_KIND:
        result["recorded_as"] = entry.row.locator
    return result


def _addressed(index: DerivedIndex, tree: Tree, registry: Registry, base: dict[str, Any], state: str, path: str,
               key: str | None, segmented: bool) -> dict[str, Any]:
    """The answer for `base["address"]` in the document of the entry `base["id"]`, its file at `path` (a file
    registry's row `key`) in `state`: the node's kind, lines and bytes, or the refusal of a document holding form
    errors, of a wrong case, or of a section the document does not hold, whose `expected` counts every
    addressable node of the Entry, its own Address included."""
    entry_id, target = base["id"], base["address"]
    table = index.entry_addresses(registry, path, tree.shown(path), entry_id, key)
    if table is UNREAD_NODES:
        leftout.answering(path)
    if segmented and table["errors"]:
        errors = [Diagnostic(error["code"], f"{path}:{error['line']}:{error['column']}", error["message"],
                             error["expected"], error["found"], error["next"], path=path) for error in table["errors"]]
        raise TesseraError(errors if len(errors) > 1 else errors[0])
    found = table["root"] if not segmented else next((node for node in table["nodes"] if node[0] == target), None)
    if found is None:
        folded = next((node[0] for node in table["nodes"] if node[0].lower() == target.lower()), None)
        if folded is not None:
            raise _address_error(target, "wrong case: addresses are case-sensitive", folded, f"write {folded}")
        raise fail("E-RESOLVE-SECTION", target, f"{entry_id} resolves, its section does not",
                   f"an address of {entry_id} "
                   f"({quantity(1 + len(table['nodes']), 'addressable node', 'addressable nodes')} in {path})",
                   target, f"correct the address, reading the entry first: tessr brief {entry_id}")
    result = {**base, "state": state, "path": path, "kind": found[1], "lines": [found[2], found[3]],
              "bytes": [found[4], found[5]]}
    if key is not None:
        result["row"] = key
    return result
