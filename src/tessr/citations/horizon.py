"""The horizon (ADR-6.2, ADR-26.2.22; RUL-158, RUL-159, RUL-169.2): the commit behind which no read of Tessera looks,
`[horizon] start`, moved only forward, by a reviewed commit that lands alone.

- **The current start** is the newest of three records, which form one chain of descendants: the Desired state's
  key, the `start` each declared Ledger head records, and the start the witness of the clears records
  (`ledger.cleared_start`). Records that are not one chain are `E-CHECK-START`, exit 2.
- **The gate** (`refusal`) judges a tree whose start differs from the current one: a tree that keeps the start at its
  merge base with the default branch inherits it and reads the current start; any other is a move, refused
  `E-CHECK-START` (exit 1, at `.tessera/registries.toml#horizon.start`) when it goes back, names no first-parent commit
  of the default branch, lies beyond the identity baseline, names a commit whose check gives a lineage verdict, lies
  beyond a move, relink or removal no Ledger records, or lands with anything else.
- **What a move frees** (`freed`): one notice per Registry, per floor and per numbered folder no Registry declares
  whose numbers the move leaves behind it, printed by `tessr setup horizon`, and by `check` and the commit hook on the
  tree that moves it (RUL-158.4)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from ..config.config import REGISTRIES_FILE, SCHEMA_VERSION, DesiredState
from ..config.declare import discover
from ..config.detect import stated_number
from ..foundation import toml
from ..foundation.errors import EXIT_ENVIRONMENT, Diagnostic, Rewrite, TesseraError, listed_in_next, operand
from ..foundation.gitio import Git
from ..registries import ledger
from ..registries.adoption import removed_ways
from ..registries.converge import documents_gone, stated_at, stated_history
from ..registries.entries import FOLLOWED, RELINKED, judge
from ..registries.history import first_parent_of
from ..registries.index import DerivedIndex
from ..registries.ledger import LedgerHead
from ..registries.trees import CommitTree, Tree

LOCATION = f"{REGISTRIES_FILE}#horizon.start"
KEY = ("horizon", "start")
MOVE_PART = "the move of the horizon"
FIX_NEXT = "tessr fix"
SYNC_NEXT = "tessr sync"
COMMIT_MESSAGE = "Move the horizon to {short}"
_START_LINE = re.compile(r'^(\s*start\s*=\s*")([0-9a-f]*)(")')


def declared(document: dict[str, Any]) -> str | None:
    table = document.get("horizon")
    start = table.get("start") if isinstance(table, dict) else None
    return start if isinstance(start, str) else None


def short(commit: str | None) -> str:
    """A start as every message names it: its first 12 hexadecimal digits, `the root` for none."""
    return commit[:12] if commit is not None else "the root"


def _chain_error(source: str, start: str, newest: str, key: str | None) -> Diagnostic:
    return Diagnostic("E-CHECK-START", LOCATION,
                      f"the records of the horizon are not one chain: {source} records {start[:12]}, which neither "
                      f"descends from {newest[:12]} nor precedes it",
                      "the configuration's key, every Ledger's start and the witness of the clears on one chain of "
                      "descendants", f"{start[:12]} beside {newest[:12]}",
                      f"tessr ledger reset {operand(key)} --plan" if key is not None else FIX_NEXT, path=REGISTRIES_FILE,
                      exit=EXIT_ENVIRONMENT)


def current(git: Git, state: DesiredState, refs: dict[str, str], view: dict[str, str]) -> str | None:
    """The current start (ADR-6.2): the newest of the Desired state's key, the `start` of every declared Ledger head
    `refs` names (by key) and the witness's, the witness read from `view`, the view's whole listing
    (`Allocator.view_refs`); None when none records one. The records are read by the request's object reader, so the
    test starts no git process when they agree. Records that are not one chain of descendants refuse `E-CHECK-START`,
    exit 2, its `next:` the reset of the first Ledger off the chain."""
    found: list[tuple[str, str, str | None]] = []
    if state.horizon is not None:
        found.append(("the configuration", state.horizon, None))
    keys = sorted(key for key in refs if state.declares_ledger(key))
    witness_ref = ledger.cleared_ref(state.remote)
    specs = [*(f"{refs[key]}:start" for key in keys),
             *([f"{view[witness_ref]}:start"] if witness_ref in view else [])]
    read = git.read_objects(specs) if specs else {}
    for key in keys:
        data = read[f"{refs[key]}:start"]
        if data is not None:
            found.append((f"the Ledger {ledger.ledger_ref(key)}", data[1].decode("ascii", "replace").strip(), key))
    if witness_ref in view and read[f"{view[witness_ref]}:start"] is not None:
        found.append((f"the witness {witness_ref}", read[f"{view[witness_ref]}:start"][1].decode("ascii", "replace").strip(),
                      None))
    if not found:
        return None
    newest = found[0][1]
    for _, start, _ in found[1:]:
        if start != newest and git.is_ancestor(newest, start):
            newest = start
    for source, start, key in found:
        if start != newest and not git.is_ancestor(start, newest):
            raise TesseraError(_chain_error(source, start, newest, key))
    return newest


def start_line(text: str) -> tuple[int, int, int, str] | None:
    """Where a configuration's text holds `[horizon] start`: its 1-based line, the columns its hexadecimal value spans
    and that value; None when the text declares none."""
    table = None
    for number, line in enumerate(text.split("\n"), start=1):
        stripped = line.strip()
        if stripped.startswith("["):
            table = stripped.strip("[]").strip()
            continue
        match = _START_LINE.match(line) if table == "horizon" else None
        if match is not None:
            return number, match.end(1), match.start(3), match.group(2)
    return None


def with_start(text: str, start: str) -> str:
    """The configuration's text declaring `[horizon] start = "<start>"`: the value replaced where the text holds one,
    else the table appended."""
    found = start_line(text)
    if found is not None:
        lines = text.split("\n")
        number, begin, end, _ = found
        lines[number - 1] = lines[number - 1][:begin] + start + lines[number - 1][end:]
        return "\n".join(lines)
    return text + ("" if text.endswith("\n") or not text else "\n") + f'\n[horizon]\nstart = "{start}"\n'


def back_rewrite(text: str, start: str | None) -> Rewrite | None:
    """The one certain rewrite of a configuration that moves the horizon back (ADR-6.2): the current start `start`
    written back into it, in place of the value it declares, or appended where it declares none; None with no current
    start, where removing the key moves nothing."""
    if start is None:
        return None
    found = start_line(text)
    if found is not None:
        number, begin, end, value = found
        return Rewrite(REGISTRIES_FILE, number, begin, end, value, start)
    lines = text.split("\n")
    last = len(lines) - 1 if len(lines) > 1 and lines[-1] == "" else len(lines)
    column = len(lines[last - 1])
    return Rewrite(REGISTRIES_FILE, last, column, column, "", f'\n\n[horizon]\nstart = "{start}"')


def back_error(proposed: str | None, start: str, text: str | None, state: DesiredState | None = None) -> Diagnostic:
    """`E-CHECK-START` for a start that does not descend from the current one, the key removed included: a horizon
    never moves back (RUL-158.3). Judging a configuration's `text`, its `next:` is `tessr fix`, which writes the current
    start back; refusing `tessr setup horizon`, which wrote nothing, it lists the commits a move may name, those of
    `state`'s default branch after the current start."""
    named = proposed[:12] if proposed is not None else "the root"
    rewrite = back_rewrite(text, start) if text is not None else None
    after = (f"name a first-parent commit after the horizon: git log --first-parent --format=%H "
             f"{operand(f'{start}..{state.default_ref}')}") if state is not None else FIX_NEXT
    return Diagnostic("E-CHECK-START", LOCATION, "a horizon never moves back",
                      f"[horizon] start at {start[:12]} or a first-parent commit of the default branch that descends "
                      "from it", f"{named}, which does not descend from the horizon {start[:12]}", after,
                      rewrites=(rewrite,) if rewrite is not None else (), path=REGISTRIES_FILE)


def unlisted_error(proposed: str, state: DesiredState) -> Diagnostic:
    """`E-CHECK-START` for a start that is no first-parent commit of the default branch."""
    return Diagnostic("E-CHECK-START", LOCATION, "the horizon must be a first-parent commit of the default branch",
                      f"a first-parent commit of {state.default_branch} at {short(state.coordinate)}",
                      f"{proposed[:12]}, no first-parent commit of {state.default_branch}",
                      f"name a commit this lists: git log --first-parent --format=%H {operand(state.default_ref)}",
                      path=REGISTRIES_FILE)


def stale_error(git: Git, state: DesiredState, proposed: str, stale: tuple[str, str],
                lineage: Callable[[str], tuple[str, str] | None]) -> Diagnostic:
    """`E-CHECK-START` for a start whose own check gives `stale`, as `lineage` reads it (`refusal`). For a start older
    than the last schema bump, whose tree this build does not judge, the `next:` names the first that passes of the
    bump's commit (`_bumped_at`) and the default branch's tip."""
    code, where = stale
    bumped = _bumped_at(git, state.coordinate, proposed)
    named = next((commit for commit in (bumped, state.coordinate) if lineage(commit) is None), None) \
        if bumped is not None else None
    return Diagnostic("E-CHECK-START", LOCATION,
                      f"the horizon {proposed[:12]} cannot be declared: tessr check --tree {proposed[:12]} gives "
                      f"{code} at {where}", "a commit whose check gives no lineage verdict", f"{code} at {where}",
                      "name a later commit whose check gives none: tessr check --tree <commit> --json"
                      if named is None else
                      f"name the schema bump's commit or a later one that passes: tessr setup horizon {named}",
                      path=REGISTRIES_FILE)


def _bumped_at(git: Git, coordinate: str, proposed: str) -> str | None:
    """The first-parent commit of the default branch's `coordinate` that raised the configuration to this build's
    schema; None when `proposed` states that schema, or none that can be read."""
    commits = git.first_parent_changes(coordinate, REGISTRIES_FILE)
    read = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in (proposed, *commits)])

    def schema(commit: str) -> Any:
        try:
            return toml.loads((read[f"{commit}:{REGISTRIES_FILE}"] or b"").decode("utf-8")).get("schema")
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            return None

    if schema(proposed) in (None, SCHEMA_VERSION):
        return None
    bumped = None
    for commit in commits:
        if schema(commit) != SCHEMA_VERSION:
            break
        bumped = commit
    return bumped


def inherited(git: Git, tree: Tree, state: DesiredState) -> str | None | bool:
    """The start the judged tree's merge base with the default branch declares, when that commit holds a configuration
    (ADR-6.2): a tree that keeps it inherits the start and is no move. False when there is no merge base, or it holds
    no configuration."""
    if tree.commit is None or state.coordinate is None:
        return False
    base = git.merge_base(tree.commit, state.coordinate)
    if base is None:
        return False
    spec = f"{base}:{REGISTRIES_FILE}"
    data = git.read_paths([spec])[spec]
    if data is None:
        return False
    try:
        return declared(toml.loads(data.decode("utf-8")))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return False


def uncaught(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
             start: str) -> list[str]:
    """Every Entry whose move, relink or removal the first-parent history of `start` proves and its Ledger does not
    record (ADR-6.2): judged at `start` against the Ledger as last fetched, a followed or relinked Entry, and a
    Temporary registry's Entry removed there while its row is active."""
    tree = CommitTree(git, "commit", start)
    tree.prepare(state.registries.values())
    out = []
    for key in sorted(state.registries):
        head = heads.get(key)
        if head is None:
            continue
        registry = state.registries[key]
        judged = judge(git, registry, head, tree, index)
        for number in sorted(judged.entries):
            entry = judged.entries[number]
            if entry.state in (FOLLOWED, RELINKED) or (registry.is_temporary and entry.state == ledger.REMOVED
                                                        and entry.row.state == ledger.ACTIVE):
                out.append(entry.entry_id)
    return out


def _flat(node: Any, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], Any]:
    if isinstance(node, dict):
        out: dict[tuple[str, ...], Any] = {}
        for name, value in node.items():
            out.update(_flat(value, (*path, name)))
        return out
    return {path: node}


def other_changes(desired: dict[str, Any], judged: dict[str, Any]) -> list[str]:
    """The dotted keys a configuration changes besides `horizon.start`, in byte order."""
    was, now = _flat(desired), _flat(judged)
    return sorted({".".join(path) for path in set(was) | set(now) if path != KEY and was.get(path) != now.get(path)})


@dataclass(frozen=True)
class Move:
    """A tree that moves the horizon: from `start`, the current one, to `to`."""

    start: str | None
    to: str


def start_refusal(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
                  judged: dict[str, Any], proposed: str, lineage: Callable[[str], tuple[str, str] | None],
                  start: str | None = None) -> list[Diagnostic]:
    """What refuses `proposed`, a first-parent commit of the default branch after the current start, as the start of the
    configuration `judged` (ADR-6.2): one beyond the identity baseline, one whose `check` gives a lineage verdict
    (`lineage`), one beyond a move no Ledger records, or one beyond a removal, after `start`, whose number nothing holds
    (`_unheld`); nothing for one the gate passes. The gate asks it of a tree that
    moves the horizon (`refusal`), and `tessr setup horizon` before it writes."""
    baseline = declared_baseline(judged)
    if baseline is not None and baseline != proposed and not git.is_ancestor(proposed, baseline):
        return [Diagnostic("E-CHECK-START", LOCATION,
                           f"the identity baseline {baseline[:12]} does not descend from the horizon {proposed[:12]}",
                           "a horizon at or behind the identity baseline", f"{proposed[:12]}, beyond {baseline[:12]}",
                           f"move the identity baseline first, declare [identity] baseline = {proposed} and land it "
                           f"alone, then move the horizon: tessr setup horizon {proposed}", path=REGISTRIES_FILE)]
    stale = lineage(proposed)
    if stale is not None:
        return [stale_error(git, state, proposed, stale, lineage)]
    behind = uncaught(git, index, state, heads, proposed)
    if behind:
        return [Diagnostic("E-CHECK-START", LOCATION,
                           f"the history of the horizon {proposed[:12]} proves a move, relink or removal no Ledger "
                           f"records: {', '.join(behind)}", "every Ledger caught up to the horizon",
                           f"{', '.join(behind)} not recorded", SYNC_NEXT, path=REGISTRIES_FILE)]
    return _unheld(git, index, state, heads, start, proposed)


def _unheld(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None], start: str | None,
            proposed: str) -> list[Diagnostic]:
    """`E-HORIZON-REMOVED` of a move from `start` to `proposed` past the removal of a document whose number no row, no
    `reused` line and no floor holds, and that no file of the default branch bears (ADR-6.2): one for all that the
    Ledgers can record, and one for each number above its counter, with its own ways out."""
    if state.coordinate is None:
        return []
    said = f"the horizon {proposed[:12]} passes the removal of {{}}, and no row and no reused line holds {{}}"
    recorded, out = [], []
    base = ledger.FLOOR_PREFIX if state.local_mode else f"{ledger.FETCHED_FLOOR_PREFIX}{state.remote}/"
    floors = ledger.read_floors(git, git.refs(base), base).held
    for key, registry in sorted(state.registries.items()):
        head = heads.get(key)
        if head is None:
            continue
        floor = floors[registry.prefix].counter if registry.prefix in floors else 0
        standing = stated_at(git, index, state, registry, state.coordinate)
        for number, commit, gone in documents_gone(git, index, registry, proposed, start):
            if number <= floor or head.row(number) is not None or number in standing or number in registry.reused_numbers:
                continue
            if number <= head.counter:
                recorded.append(registry.entry_id(number))
            elif gone is not None:
                entry = registry.entry_id(number)
                out.append(Diagnostic("E-HORIZON-REMOVED", LOCATION, said.format(entry, "it"),
                                      "a horizon behind no removed number that nothing holds", entry,
                                      removed_ways(registry, number, commit, gone), path=REGISTRIES_FILE))
    if recorded:
        listed = ", ".join(recorded)
        out.insert(0, Diagnostic("E-HORIZON-REMOVED", LOCATION, said.format(listed, "it" if len(recorded) == 1 else "them"),
                                 "a horizon behind no removed number that nothing holds", listed, "tessr setup converge",
                                 path=REGISTRIES_FILE))
    return out


def refusal(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
            refs: dict[str, str], view: dict[str, str], desired: dict[str, Any], judged: dict[str, Any], text: str | None, tree: Tree,
            changed: Callable[[], set[str] | None], split: Callable[[list[tuple[str, frozenset]]], str],
            lineage: Callable[[str], tuple[str, str] | None]) -> tuple[list[Diagnostic], str | None, Move | None]:
    """The gate's judgement of the judged tree's start (ADR-6.2), `judged` its configuration parsed, `text` its bytes
    decoded, `desired` the Desired state's: what refuses it, else the start the tree is judged with (None where it is the
    Desired state's) and the move it makes (None where it makes none). `changed`, read only for a move, the paths the
    tree changes beside the configuration; `split`, the `next:` of a configuration change split into parts; a tree that keeps the Desired
    state's start while another record holds a newer one, a default branch rewritten to an older start, is refused as a
    move back; `lineage`, the first lineage verdict
    `check --tree <commit>` gives, as its code and location, None when it gives none. `refs` and `view` are the
    Ledgers and the view as last fetched (`current`); `heads`, read only when the tree moves the horizon."""
    start = current(git, state, refs, view)
    proposed = declared(judged)
    reading = start if start != state.horizon else None
    if proposed == start:
        return [], reading, None
    if proposed == state.horizon:
        return [back_error(proposed, start, text)], None, None
    kept = inherited(git, tree, state)
    if kept is not False and proposed == kept:
        return [], reading, None
    if proposed is None or start is not None and not git.is_ancestor(start, proposed):
        return [back_error(proposed, start, text)], None, None
    others = other_changes(desired, judged)
    files = sorted(path for path in changed() or () if path != REGISTRIES_FILE)
    if others or files:
        parts = ([(f"the change to {listed_in_next(others, 'key')}", frozenset())] if others else []) + \
                ([(f"the change to {listed_in_next(files, 'file')}", frozenset())] if files else []) + \
                [(MOVE_PART, frozenset({KEY}))]
        listed = ", ".join([*others, *files])
        return [Diagnostic("E-CHECK-START", LOCATION, f"the judged tree moves the horizon and also changes {listed}",
                           "a move of the horizon alone", f"a move that also changes {listed}", split(parts),
                           path=REGISTRIES_FILE)], None, None
    if state.coordinate is None or not first_parent_of(git, proposed, state.coordinate):
        return [unlisted_error(proposed, state)], None, None
    refused = start_refusal(git, index, state, heads, judged, proposed, lineage, start)
    if refused:
        return refused, None, None
    return [], proposed, Move(start, proposed)


def aligned(judged: dict[str, Any], desired: dict[str, Any]) -> dict[str, Any]:
    """A judged configuration that makes no move of the horizon, read with the Desired state's `[horizon]` table, so
    that a start it inherits or repairs is no change the other gates of C1 compare (ADR-6.2)."""
    out = {name: value for name, value in judged.items() if name != "horizon"}
    if "horizon" in desired:
        out["horizon"] = desired["horizon"]
    return out


def declared_baseline(document: dict[str, Any]) -> str | None:
    table = document.get("identity")
    value = table.get("baseline") if isinstance(table, dict) else None
    return value if isinstance(value, str) else None


START = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
"""A `[horizon] start` as schema 12 admits it."""


def history_start(git: Git, commit: str | None) -> str | None:
    """The newest `[horizon] start` committed on the first-parent history of the default branch's `commit` (ADR-6.2),
    read by one path-limited `git log` and one batch read of those configurations, newest first, the first that
    declares a start being the newest, since starts only move forward; None when none was ever declared."""
    if commit is None:
        return None
    commits = git.first_parent_changes(commit, REGISTRIES_FILE)
    found = git.read_paths([f"{each}:{REGISTRIES_FILE}" for each in commits])
    for each in commits:
        data = found[f"{each}:{REGISTRIES_FILE}"]
        try:
            table = toml.loads(data.decode("utf-8")).get("horizon") if data is not None else None
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            continue
        start = table.get("start") if isinstance(table, dict) else None
        if isinstance(start, str) and START.fullmatch(start):
            return start
    return None


def newest_horizon(git: Git, remote: str, commit: str | None) -> str | None:
    """The horizon a reinstall's draft starts from (ADR-6.2, RUL-159.3): the start the witness records as this clone
    last saw it (`ledger.cleared_ref`: its view of the remote's, fetched with the Ledgers, or in Local mode its own),
    and then nothing is walked; the draft opens no connection to the remote, so a first draft works offline. Otherwise
    `history_start`. A draft from a stale view is refused at its commit by the gate (`reinstall_refusal`)."""
    witness = ledger.cleared_start(git, remote)
    return witness if witness is not None else history_start(git, commit)


def reinstall_refusal(git: Git, judged: dict[str, Any], text: str | None, coordinate: str | None) -> Diagnostic | None:
    """`E-CHECK-START` for a configuration the judged tree holds while the default branch, at `coordinate`, holds none,
    a branch carrying `.tessera/` merged after a clear among them (ADR-6.2, ADR-13): it installs Tessera again, so its
    start is judged against the newest of the starts the clone's Ledger heads record, the start its view of the
    witness records and `history_start`, the walk run on every such judgement, since Ledger heads fetched before a
    clear and a view of an earlier clear's witness are records of an older state. None when none records a start, or
    the tree's start descends from the newest."""
    allocator = judged.get("allocator")
    remote = allocator.get("remote") if isinstance(allocator, dict) else None
    if not isinstance(remote, str):
        return None
    held = [{name[len(prefix):]: oid for name, oid in git.refs(prefix).items()}
            for prefix in (ledger.REF_PREFIX, f"{ledger.FETCHED_PREFIX}{remote}/")]
    heads = [oid for refs in held for oid in (refs[key] for key in refs.keys() - ledger.copies(git, refs).keys())]
    read = git.read_objects([f"{oid}:start" for oid in sorted(set(heads))]) if heads else {}
    starts = [data[1].decode("ascii", "replace").strip() for data in read.values() if data is not None]
    starts += [start for start in (ledger.cleared_start(git, remote), history_start(git, coordinate))
               if start is not None]
    if not starts:
        return None
    newest = starts[0]
    for start in starts[1:]:
        if start != newest and git.is_ancestor(newest, start):
            newest = start
    proposed = declared(judged)
    if proposed == newest or proposed is not None and git.is_ancestor(newest, proposed):
        return None
    return back_error(proposed, newest, text)


def default_refusal(git: Git, state: DesiredState, refs: dict[str, str], view: dict[str, str],
                    text: str | None) -> Diagnostic | None:
    """`check --tree default`'s refusal of a Desired state whose key is older than the start another record holds,
    a default branch rewritten to an older start for instance (ADR-6.2): `E-CHECK-START`, its `next:` `tessr fix`."""
    start = current(git, state, refs, view)
    if start == state.horizon:
        return None
    return back_error(state.horizon, start, text)


# -- what a move frees -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Freed:
    """One notice of a move (RUL-158.4): `label`, a Registry's key or a folder; `prefix`, None for a folder; the numbers
    the move frees, ascending; the floor behind it, None for none; the deleted files behind it."""

    label: str
    prefix: str | None
    numbers: tuple[int, ...]
    floor: int | None
    deleted: int
    kept_rows: bool = False

    def to_json(self, start: str) -> dict[str, Any]:
        return {"label": self.label, "prefix": self.prefix, "numbers": list(self.numbers), "floor": self.floor,
                "deleted": self.deleted, "kept_rows": self.kept_rows, "start": start}


def _behind(git: Git, commit: str, start: str | None) -> bool:
    """Whether `commit` lies at or behind `start`; nothing lies behind the root."""
    return start is not None and (commit == start or git.has_commit(commit) and git.is_ancestor(commit, start))


def _folder_numbers(git: Git, folder: str, number_of: Callable[[str], int | None], old: str | None,
                    new: str) -> dict[int, str]:
    """The numbers files directly under `folder` stated in the first-parent history from `old` (the root when None) to
    `new` and `new`'s tree no longer states, each with its last path: what a move of the horizon from `old` to `new`
    leaves behind it."""
    held: dict[int, set[str]] = {}
    last: dict[int, str] = {}
    if old is not None:
        listed = git.check("ls-tree", "-z", "--name-only", old, "--", f"{folder}/").stdout
        for path in (raw.decode("utf-8", "surrogateescape") for raw in listed.split(b"\0") if raw):
            number = number_of(path)
            if number is not None:
                held.setdefault(number, set()).add(path)
    walk = ["log", "--first-parent", "--diff-merges=first-parent", "--root", "--reverse", "--no-renames",
            "--diff-filter=AD", "--name-status", "-z", "--format=%x01%H", new, *([f"^{old}"] if old else []),
            "--", f"{folder}/"]
    tokens = git.check(*walk).stdout.split(b"\0")
    position = 0
    while position < len(tokens):
        token = tokens[position].lstrip(b"\n")
        position += 1
        if not token or token.startswith(b"\x01"):
            continue
        path = tokens[position].decode("utf-8", "surrogateescape")
        position += 1
        number = number_of(path)
        if number is None:
            continue
        if token == b"D":
            held.setdefault(number, set()).discard(path)
            last[number] = path
        else:
            held.setdefault(number, set()).add(path)
    return {number: path for number, path in last.items() if not held.get(number)}


def _last_storage(git: Git, coordinate: str, key: str) -> str | None:
    """The storage path of the newest configuration on the default branch's first-parent history that declares the
    Registry `key` as a directory; None when none does."""
    commits = git.first_parent_changes(coordinate, REGISTRIES_FILE)
    read = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in commits])
    for commit in commits:
        data = read[f"{commit}:{REGISTRIES_FILE}"]
        try:
            registries = toml.loads(data.decode("utf-8")).get("registries", {}) if data is not None else {}
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            continue
        storage = registries.get(key, {}).get("storage", {}) if isinstance(registries.get(key), dict) else {}
        if isinstance(storage, dict) and storage.get("kind") == "directory" and isinstance(storage.get("path"), str):
            return storage["path"]
    return None


def freed(git: Git, index: DerivedIndex, state: DesiredState, heads: dict[str, LedgerHead | None],
          floors: dict[str, ledger.Floor], old: str | None, new: str) -> list[Freed]:
    """What a move of the horizon from `old` (the root when None) to `new` frees, every prefix (RUL-158.4), in label
    order: for each Registry the Desired state declares whose Ledger is absent, the numbers its folder's deleted files
    stated behind `new`, with its prefix's floor when that floor's purges now lie behind it; for each floor whose purges
    `new` leaves behind it, under the key of the Registry its newest such purge removed, the numbers at or below it,
    with the files its last storage path deleted; for a declared Registry whose Ledger exists, the numbers at or below
    such a floor no row holds; for each numbered folder no Registry declares (ADR-26.2.21), the numbers its deleted
    files stated. Each is its own notice, in byte order of its label, then of its prefix: a floor whose key a declared
    Registry of another prefix holds is named beside that Registry's notice, never in its place."""
    out: list[Freed] = []
    declared_paths = {registry.path for registry in state.registries.values() if not registry.is_file}
    by_prefix = {registry.prefix: key for key, registry in state.registries.items()}
    floor_behind: dict[str, tuple[int, str]] = {}
    for prefix, floor in floors.items():
        lines = [line for line in floor.purged if _behind(git, line[3], new)
                 and not _behind(git, line[3], old)]
        if not lines:
            continue
        in_force = floor.in_force(lambda commit: _behind(git, commit, new))
        top = max(line[2] for line in lines)
        if in_force is not None and in_force.counter >= top:
            continue
        floor_behind[prefix] = (top, lines[-1][0])
    for key in sorted(state.registries):
        registry = state.registries[key]
        if registry.is_file:
            continue
        head = heads.get(key)
        floor = floor_behind.get(registry.prefix)
        if head is not None:
            if floor is not None:
                held = {row.number for row in head.rows}
                numbers = tuple(number for number in range(1, floor[0] + 1) if number not in held)
                if numbers:
                    out.append(Freed(key, registry.prefix, numbers, floor[0], 0, kept_rows=True))
            continue
        removed = stated_history(git, index, registry, new, old)["removed"] if state.coordinate else {}
        numbers = sorted({*removed, *(range(1, floor[0] + 1) if floor is not None else ())})
        if numbers:
            out.append(Freed(key, registry.prefix, tuple(numbers), floor[0] if floor else None, len(removed)))
    for prefix, (top, key) in sorted(floor_behind.items()):
        if prefix in by_prefix:
            continue
        path = _last_storage(git, state.coordinate, key) if state.coordinate else None
        deleted: dict[int, str] = {}
        if path is not None and path not in declared_paths:
            declared_paths.add(path)
            deleted = _folder_numbers(git, path, lambda name, prefix=prefix: _number(prefix, name), old, new)
        numbers = sorted({*range(1, top + 1), *deleted})
        out.append(Freed(key, prefix, tuple(numbers), top, len(deleted)))
    paths = git.check("ls-tree", "-r", "-z", "--name-only", new).stdout
    folders = discover(raw.decode("utf-8", "surrogateescape") for raw in paths.split(b"\0") if raw)
    for folder in folders:
        if folder.prefix is None or folder.path in declared_paths:
            continue
        deleted = _folder_numbers(git, folder.path, lambda name, prefix=folder.prefix: _number(prefix, name), old, new)
        if deleted:
            out.append(Freed(folder.path, None, tuple(sorted(deleted)), None, len(deleted)))
    return sorted(out, key=lambda item: (item.label.encode("utf-8", "surrogateescape"), (item.prefix or "").encode("utf-8")))


def _number(prefix: str, path: str) -> int | None:
    """The number a file name directly under its folder states under `prefix`, by a candidate template of `tessr setup
    detect` (UGD-2); None for a markdown file stating none, or any other file."""
    name = path.rsplit("/", 1)[-1]
    if not name.endswith(".md"):
        return None
    found = stated_number("", prefix, name)
    return found.number if found is not None else None


def floors_in_view(git: Git, state: DesiredState, refs: dict[str, str]) -> ledger.Floors:
    """Every floor ref of the view `refs` (`Allocator.view_refs`), read (`ledger.read_floors`), each purge read: the
    clone's own in Local mode, else its view of the remote's. A ref whose name is no prefix (`declare.PREFIX`) is no
    floor, and is not read; a ref at a prefix's name holding no floor commit of it is unread (ADR-13.2)."""
    prefix = ledger.FLOOR_PREFIX if state.local_mode else f"{ledger.FETCHED_FLOOR_PREFIX}{state.remote}/"
    return ledger.read_floors(git, refs, prefix)
