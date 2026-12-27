"""`tessr setup clear` (ADR-13, ADR-26.2.22): the red button that removes what Tessera installed, in the repository and on
the remote, so that nobody uninstalls and reinstalls Tessera to reset its state. It changes no document and frees no
number: a reinstall reads the history again from the horizon in force, which the witness it leaves records (RUL-159).

What it removes, each read by the plan and listed:
- in the working tree and the git index: every tracked file under `.tessera/`, staged as deleted; the block `tessr
  setup converge` writes in `.gitattributes`; the block `tessr setup agents` writes in `AGENTS.md`, `CLAUDE.md` and
  `llms.txt`; every file `tessr setup agents` writes whole whose bytes are those this build writes for the
  configuration of the working tree or of the default branch. A file a block leaves holding white space alone is
  deleted, since the block was all it held; a block whose text is not the one this build writes is kept, as is a file
  whose bytes are not, and each is named as kept. Every change to a tracked file is staged;
- in the clone: each hook whose bytes are the fixed script `tessr setup hooks` writes, every ref under
  `refs/tessera/` but the witness and the repository's fingerprint (`ledger.IDENTITY_REF`, ADR-30.2.1: it names the
  repository, not its numbering), which only Local mode holds there, and `$GIT_DIR/tessera/` when it holds more than an engine's own files (the client deletes it once
  the engine has stopped);
- on the remote, in one atomic push judged by the `ls-remote` read-back: every `refs/tessera/alloc/*`,
  `refs/tessera/reset/*` and `refs/tessera/floor/*` ref, and the witness `refs/tessera/cleared`, created, or advanced
  without force after an earlier clear (`ledger.build_cleared`). In Local mode the remote part is one `git update-ref
  --stdin` transaction, and the witness is the clone's own ref, which the clear keeps.

The plan writes nothing; the apply needs the project's name typed and the plan's digest (`E-CLEAR-CONFIRM`,
`E-CLEAR-MOVED`), recomputes the plan, and runs the remote part before the clone's, so an apply interrupted between
them plans the clone's part alone. A run that finds nothing plans `nothing to clear` and touches nothing."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ..config.config import (REGISTRIES_FILE, DesiredState, GlobalRegistry, checked_out, cleared_on, format_context,
                             recorded_head, source_ref, state_from, validate_documents, validate_worktree)
from ..foundation import clonefiles, hooksfolder, landing as landings, objectview
from ..foundation.errors import TesseraError, adoption, fail, operand, quoted
from ..foundation.gitio import Completed, Git, push_refusal
from ..foundation import ownfiles
from ..foundation.opened import beyond
from ..foundation.runtime import remove, remove_folder
from ..foundation.wire import HOOK_CHECKS, hook_exec, hook_guards
from ..registries import agents, attributes, fetchlines, ledger, moves
from ..registries.converge import granted_nothing
from ..registries.entries import PENDING, judge, stated_numbers
from ..registries.index import PRUNED_FILE, DerivedIndex
from ..registries.names import ledger_primary, names_seen, registries_seen
from ..registries.trees import DEFAULT, CommitTree
from .reset import branch_moved, digest_of, pulling, read_back, remote_error, unmoved, verified

TESSERA_DIR = ".tessera"
HOOKS = tuple(HOOK_CHECKS)
ENGINE_FILES = frozenset({"engine.json", "engine.lock", "engine.log", "clone-id", "clone-id.lock"})
"""The files any engine writes in `$GIT_DIR/tessera/` when it starts, the plan's own included, beside the Derived
index's `PRUNED` file, which its age pass writes at that start (`index.PRUNED_FILE`), and the object views (`objectview.FOLDER`): no state of Tessera, so a
directory holding these alone is nothing to clear."""
REMOTE_PREFIXES = (ledger.REF_PREFIX, ledger.RESET_PREFIX, ledger.FLOOR_PREFIX)
"""The refs of the remote part: every Ledger, reset ref and floor."""
COMMIT_MESSAGE = "Clear Tessera"
GIT_NEEDS = ("tessr setup clear needs git 2.34.1 or later, Tessera's floor: its fetch passes --no-auto-maintenance and "
             "--no-write-fetch-head")


def hook_script(hook: str) -> re.Pattern[str]:
    """The script `tessr setup hooks` writes at `hook`, of any build's version (`service.hook_script`): with the guard
    that refuses a commit when no `tessr` is on the hook's PATH, of any install line a build wrote (`wire.hook_guards`),
    or without it, the three-line form an earlier build wrote (AC-463); its gate line its own command, or, in the
    `pre-merge-commit` hook, `tessr system pre-commit`, which an earlier build wrote there."""
    guards = "|".join(re.escape(guard) for guard in hook_guards(hook))
    lines = "|".join(re.escape(hook_exec(command)) for command in {hook, *(("pre-commit",) if hook == "pre-merge-commit" else ())})
    return re.compile(rf"#!/bin/sh\n# Tessera {re.escape(hook)} hook \(tessr [^)\n]*\); edits are replaced\.\n"
                      rf"(?:(?:{guards})\n)?(?:{lines})\n")


@dataclass(frozen=True)
class Edit:
    """One working-tree file the clear changes: `before` its text as the plan read it, `after` its new text, None to delete it; `tracked`, whether the index
    holds it, so the change is staged."""

    path: str
    before: str | None
    after: str | None
    tracked: bool


@dataclass(frozen=True)
class Plan:
    json: dict[str, Any]
    edits: tuple[Edit, ...]
    hooks: tuple[Path, ...]
    local_refs: tuple[tuple[str, str], ...]
    remote_refs: tuple[tuple[str, str], ...]
    witness: ledger.BuiltCommit | None
    witness_parent: str | None
    phase: str
    returns: tuple[Return, ...] = ()
    fetch: tuple[fetchlines.Line, ...] = ()
    """The lines of Tessera's in git's fetch configuration the clone's part removes (ADR-2.2): left in place, the next
    `git fetch` would bring the clear's witness back under `refs/tessera/`, into a clone that was cleared. They are
    removed before the remote part pushes: git's push updates the destination a configured fetch refspec maps each
    pushed ref to, so with them in place the push would delete this clone's view of each Ledger before the clone's
    part deletes it, leased to the head the plan read, and write a view of the new witness the clone's part never
    names."""

    @property
    def digest(self) -> str:
        return self.json["digest"]

    @property
    def tracked(self) -> list[Edit]:
        """The files git holds that the run writes or removes, and stages."""
        return [edit for edit in self.edits if edit.tracked]


@dataclass(frozen=True)
class Return:
    """The way back of a Ledger the second run deletes (ADR-34.2.6): `command`, the reset that joins its head above its
    recorded counter; `low`, whether the head stands below that counter, so that pushed back alone it could give a
    number twice."""

    key: str
    command: str
    low: bool


TREE = "tree"
"""The first run (ADR-13.2): the Default branch declares a Registry, so the clear removes the tree part alone."""
LEDGERS = "ledgers"
"""The second run: the Default branch declares none, so the clear deletes the ledgers, leased, and the clone's part."""
CLONE = "clone"
"""A clone whose Default branch never held, or no longer locates, a configuration: the clone's part alone."""
UNTIL = "nothing to clear until {branch} declares no registry: the commit that removes .tessera/ has not landed"
"""What a plan between the two runs prints (ADR-13.2): the tree part is done and has not landed."""


def default_branches(git: Git) -> list[tuple[str, str]]:
    """Each default branch a clear may read, as `(remote, branch)`: for each remote of the clone in name order
    (`Git.remotes`, which skips a name that fails the check), the branch it records as its HEAD; then, for Local mode,
    the branch checked out, with no remote."""
    out = []
    for remote in git.remotes():
        try:
            out.append((remote, recorded_head(git, remote)))
        except TesseraError:
            continue
    branch = checked_out(git)
    return [*out, *([("", branch)] if branch is not None else [])]


def declaring(git: Git) -> tuple[str, str] | None:
    """The first default branch (`default_branches`) whose tip holds a configuration file: one a clear's first run
    left declaring, while its commit has not landed, located with no configuration in the working tree."""
    for remote, branch in default_branches(git):
        tip = git.resolve(source_ref(branch, remote))
        spec = f"{tip}:{REGISTRIES_FILE}"
        if tip is not None and git.read_paths([spec])[spec] is not None:
            return branch, remote
    return None


def cleared_state(git: Git) -> tuple[DesiredState, str] | None:
    """The configuration a clear removed from the Default branch, and the commit K that removed it (ADR-13.2): for each
    remote of the clone in name order, the branch it records as its HEAD, then, in Local mode, the branch checked out;
    the first whose first-parent history deleted the configuration (`cleared_on`) while its parent's configuration names
    that remote and branch. The state is stamped with that branch's tip, the commit the second run reads. None when no
    branch holds such a commit."""
    return next((found for remote, branch in default_branches(git)
                 if (found := _cleared_by(git, remote, branch)) is not None), None)


def rests_on(git: Git, state: DesiredState | None) -> list[tuple[str, str]]:
    """Each remote default branch, as `(remote, branch)`, whose tip decides what a clear that read `state` deletes, and
    which the clear therefore reads on the remote and never in the clone's last fetch (ADR-13.2): the one `state`
    locates; with no configuration located, each whose ledgers this clone holds a view of. None in Local mode."""
    if state is not None:
        return [] if state.local_mode else [(state.remote, state.default_branch)]
    views = git.refs("refs/tessera/fetched/")
    return [(remote, branch) for remote, branch in default_branches(git)
            if remote and any(name.startswith(f"refs/tessera/fetched/{remote}/") for name in views)]


def _cleared_by(git: Git, remote: str, branch: str) -> tuple[DesiredState, str] | None:
    """`cleared_state` for one default branch: the configuration of the first parent of the commit that deleted it,
    when it validates, a released schema's included (`FormatContext.released`), and locates that remote and branch."""
    removed = cleared_on(git, remote, branch)
    if removed is None:
        return None
    spec = f"{removed}^:{REGISTRIES_FILE}"
    data = git.read_paths([spec])[spec]
    if data is None:
        return None
    documents, diagnostics = validate_documents({REGISTRIES_FILE: data}, replace(format_context(git), released=True))
    if diagnostics:
        return None
    state = state_from(documents, git.resolve(source_ref(branch, remote)), data, branch if remote else None)
    if state.remote != remote or state.default_branch != branch:
        return None
    return state, removed


def _without_block(text: str, start: int, end: int) -> str:
    """`text` without the bytes `start` to `end` and the line end that follows them."""
    tail = text[end:]
    if tail.startswith("\r\n"):
        tail = tail[2:]
    elif tail.startswith("\n"):
        tail = tail[1:]
    return text[:start] + tail


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


class Clear:
    def __init__(self, git: Git, index: DerivedIndex, worktree: Path, runtime_dir: Path, state: DesiredState | None,
                 removed: str | None, marks: dict[str, dict[str, Any]]):
        """`state`, the Default branch's configuration while it declares a Registry (the first run), or the one the
        commit `removed` deleted from it (`cleared_state`, the second run), else None; `marks`, the clone's High-water
        marks, whose counters the witness records (ADR-13.2)."""
        self.git = git
        self.index = index
        self.worktree = worktree
        self.runtime_dir = runtime_dir
        self.state = state
        self.removed = removed
        self.marks = ledger.ledger_marks(git, marks)
        self.phase = CLONE if state is None else TREE if removed is None else LEDGERS

    # -- reading -----------------------------------------------------------------------------------------------

    def _project(self) -> str:
        """The name `--confirm` takes: in the first run, the default branch's `project.name`; else the working tree's,
        else the working tree's folder name, the one name left once no configuration remains, which the second run
        takes as the clear of a clone left with refs does (AC-462)."""
        if self.state is not None and self.phase == TREE:
            return self.state.project
        try:
            name = tomllib.loads(self._read(REGISTRIES_FILE) or "").get("project", {}).get("name")
        except (UnicodeDecodeError, tomllib.TOMLDecodeError):
            name = None
        return name if isinstance(name, str) and name else self.worktree.name

    def _rendered(self) -> list[DesiredState]:
        """The configurations whose agent files this build would write: the working tree's when it validates, and the
        default branch's."""
        states = []
        try:
            states.append(validate_worktree(self.git))
        except TesseraError:
            pass
        if self.state is not None:
            states.append(self.state)
        return states

    def _tracked(self, paths: list[str]) -> set[str]:
        return self.git.indexed(paths) if paths else set()

    def _read(self, relative: str) -> str | None:
        return ownfiles.text(self.worktree, relative)

    def _tessera_files(self) -> list[str]:
        listed = self.git.check("ls-files", "-z", "--", TESSERA_DIR).stdout
        files = sorted(name.decode("utf-8", "surrogateescape") for name in listed.split(b"\0") if name)
        ownfiles.allow(self.worktree, *files)
        return files

    def _attributes(self, kept: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[tuple[str, str, str | None]]]:
        """The block of `.gitattributes`, removed when every line inside it is a `merge=union` line, the form `tessr
        setup converge` writes; kept otherwise."""
        text = self._read(attributes.ATTRIBUTES_FILE)
        inside = attributes.block_lines(text)
        if text is None or inside is None:
            return [], []
        if not all(line.endswith(f" {attributes.UNION}") for line in inside):
            kept.append({"path": attributes.ATTRIBUTES_FILE, "why": "its block holds a line tessr setup converge does "
                                                                    "not write"})
            return [], []
        start = next(at for at in [0, *(i + 1 for i, c in enumerate(text) if c == "\n")]
                     if text.startswith(attributes.OPENS, at))
        close = next(at for at in [i + 1 for i, c in enumerate(text) if c == "\n" and i >= start]
                     if text.startswith(attributes.CLOSES, at))
        end = text.find("\n", close)
        end = len(text) if end < 0 else end
        after = _without_block(text, start, end)
        return ([{"path": attributes.ATTRIBUTES_FILE, "first": _line_of(text, start), "last": _line_of(text, end),
                  "by": "tessr setup converge", "whole": not after.strip()}],
                [(attributes.ATTRIBUTES_FILE, text, after if after.strip() else None)])

    def _agents(self, kept: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str],
                                                           list[tuple[str, str, str | None]]]:
        """The blocks and the whole files of `tessr setup agents`: a block removed when its text is one this build
        writes, the lines outside it named as kept; a whole file deleted when its bytes are."""
        states = self._rendered()
        blocks: list[dict[str, Any]] = []
        whole: list[str] = []
        changes: list[tuple[str, str, str | None]] = []
        expected: dict[str, set[str]] = {}
        for state in states:
            for name in agents.INSTRUCTION_FILES:
                expected.setdefault(name, set()).add(agents.block(state))
            expected.setdefault(agents.LLMS_PATH, set()).add(agents.llms_block(state))
        linked = agents.linked(self.worktree)
        for name in (*agents.INSTRUCTION_FILES, agents.LLMS_PATH):
            if name in linked:
                continue
            text = self._read(name)
            span = agents._block_span(text) if text is not None else None
            if text is None or span is None:
                continue
            start, marker = span
            end = marker + len(agents.END)
            found = text[start:end] + "\n"
            if found not in expected.get(name, set()):
                kept.append({"path": name, "why": "its block holds other text than tessr setup agents writes"})
                continue
            after = _without_block(text, start, end)
            if not after.strip() or (name == agents.LLMS_PATH and any(
                    after == f"# {state.project}\n\n" for state in states)):
                whole.append(name)
                changes.append((name, text, None))
                continue
            first, last = _line_of(text, start), _line_of(text, end)
            blocks.append({"path": name, "first": first, "last": last, "by": "tessr setup agents", "whole": False})
            changes.append((name, text, after))
            kept.extend({"path": name, "line": number, "text": line}
                        for number, line in enumerate(text.splitlines(), 1)
                        if line.strip() and not first <= number <= last)
        written: dict[str, set[str]] = {}
        for state in states:
            for item in agents._planned(self.worktree, state):
                if item.path not in (*agents.INSTRUCTION_FILES, agents.LLMS_PATH):
                    written.setdefault(item.path, set()).add(item.after)
        for path in sorted(written):
            text = self._read(path)
            if text is None:
                continue
            if text in written[path]:
                whole.append(path)
                changes.append((path, text, None))
            else:
                kept.append({"path": path, "why": "edited since tessr setup agents wrote it"})
        return blocks, whole, changes

    def _hooks(self, kept: list[dict[str, Any]]) -> list[Path]:
        """The hooks to delete. Refused where the account may not read one, or not delete one from its folder
        (`hooksfolder.refusing`), so before the clear writes anything."""
        removed = []
        for hook in HOOKS:
            path = hooksfolder.hook_path(self.git, hook)
            if beyond(path):
                continue
            with hooksfolder.refusing(self.worktree, path.parent):
                held = ownfiles.configured(self.worktree, self.git.git_dir(), path)
                if held is None:
                    continue
                if hook_script(hook).fullmatch(held.decode("utf-8", "replace")):
                    hooksfolder.writable(path.parent)
                    removed.append(path)
                else:
                    kept.append({"path": hooksfolder.shown(self.worktree, path), "why": "not the hook tessr setup hooks writes"})
        return removed

    def _runtime(self) -> bool:
        """Whether `$GIT_DIR/tessera/` holds state: anything but an engine's own files."""
        if not clonefiles.is_folder(self.runtime_dir):
            return False
        return any(clonefiles.is_file(path) and not self._engine_file(path) 
                   for below, _, names in clonefiles.walk(self.runtime_dir) for path in map(below.joinpath, names))

    def _engine_file(self, path: Path) -> bool:
        parts = path.relative_to(self.runtime_dir).parts
        return ((len(parts) == 1 and parts[0] in ENGINE_FILES)
                or (len(parts) == 3 and parts[0] == "index" and parts[2] == PRUNED_FILE)
                or parts[0] == objectview.FOLDER[-1])

    def _remote(self) -> tuple[dict[str, str], str | None]:
        """The remote part's refs, by name, and the witness's head: from `ls-remote`, the objects of each this clone
        lacks fetched (no ref, no `FETCH_HEAD`), since the witness's counters read them; in Local mode, the clone's own
        refs."""
        state = self.state
        if state is None:
            return {}, None
        if state.local_mode:
            refs = self.git.refs(*REMOTE_PREFIXES)
            return refs, self.git.refs(ledger.CLEARED_REF).get(ledger.CLEARED_REF)
        listed = self.git.run("ls-remote", "--refs", state.remote, "refs/tessera/*")
        if listed.returncode != 0:
            raise remote_error(state.remote, "listing the refs under refs/tessera/ failed", listed)
        refs: dict[str, str] = {}
        witness = None
        for line in listed.lines:
            oid, _, name = line.partition("\t")
            if name == ledger.CLEARED_REF:
                witness = oid
            elif name.startswith(REMOTE_PREFIXES):
                refs[name] = oid
        listed_refs = {**refs, **({ledger.CLEARED_REF: witness} if witness is not None else {})}
        missing = ledger.unheld(self.git, listed_refs)
        if missing:
            fetched = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", state.remote,
                                   *missing)
            if fetched.returncode != 0:
                raise remote_error(state.remote, f"fetching {', '.join(missing)} failed", fetched)
        return refs, witness

    def _counters(self, refs: dict[str, str]) -> tuple[dict[str, int], dict[str, tuple[int, frozenset[str]]]]:
        """The counter each prefix reached in the refs the clear deletes (ADR-13.2): the greatest of each Ledger's
        counter, its reset refs', the counter the clone's High-water mark holds for it, for each prefix its `prefixes`
        record names, or the head the mark names does, and each floor's for its prefix, where the start in force reads it
        (ADR-6.2): recorded anew, a counter that a horizon freed would be taken again. A Ledger that granted no
        number, by the purge's test (`converge.granted_nothing`, and no mark at another head, which a Ledger rewound to
        its first commit leaves) or at counter 0, adds none. A mark whose Ledger the remote no longer holds is the last
        record of the numbers it granted, and the clear deletes the marks too, so it counts as well. Then, for each key
        that adds one, the counter its own Ledger, reset refs and mark reached, and its prefixes. A copy of a Ledger under
        another name (ADR-1.2) counts for the Ledger that its head names."""
        state = self.state
        assert state is not None
        behind = ledger.behind(self.git, state.horizon)
        found: dict[str, int] = {}
        own: dict[str, tuple[int, frozenset[str]]] = {}
        heads: dict[str, ledger.LedgerHead | None] = {}
        for name, oid in sorted(refs.items()):
            if name.startswith(ledger.FLOOR_PREFIX):
                floor = ledger.read_floor(self.git, oid)
                floor = floor.in_force(behind) if floor is not None else None
                if floor is not None:
                    found[floor.prefix] = max(found.get(floor.prefix, floor.counter), floor.counter)
            elif name.startswith(ledger.REF_PREFIX):
                heads[name[len(ledger.REF_PREFIX):]] = ledger.read_head(self.git, oid)
        copied = {copy: heads.pop(key) for key, copy in self._copies(refs).items()}
        for key in sorted(heads.keys() | self.marks.keys()):
            head, mark = heads.get(key), self.marks.get(key)
            if head is None and (key in heads or mark is None):
                continue
            if head is not None and (mark is None or mark["ledger"] == head.commit) \
                    and granted_nothing(self.git, state, key, head):
                continue
            counters = [head.counter] if head is not None else []
            counters += [reset.counter for reset_name, reset_oid in refs.items()
                         if ledger.ref_epoch(f"{ledger.RESET_PREFIX}{key}/", reset_name) is not None
                         and (reset := ledger.read_head(self.git, reset_oid)) is not None]
            prefixes = set(head.prefixes) if head is not None else set()
            if mark is not None:
                counters.append(mark["counter"])
                if head is None or mark["ledger"] != head.commit:
                    seen = ledger.read_head(self.git, mark["ledger"]) if self.git.has_commit(mark["ledger"]) else None
                    prefixes.update(seen.prefixes if seen is not None else ())
            if not prefixes and key in state.registries:
                prefixes.add(state.registries[key].prefix)
            if max(counters) <= 0:
                continue
            for prefix in prefixes:
                found[prefix] = max(found.get(prefix, 0), *counters)
            own[key] = max(counters), frozenset(prefixes)
        for copy, head in copied.items():
            if copy.counter <= 0 or granted_nothing(self.git, state, copy.key, head):
                continue
            for prefix in copy.prefixes or ([state.registries[copy.of].prefix] if copy.of in state.registries else []):
                found[prefix] = max(found.get(prefix, 0), copy.counter)
            reached, prefixes = own.get(copy.of, (0, frozenset()))
            if reached:
                own[copy.of] = max(reached, copy.counter), prefixes | set(copy.prefixes)
        return found, own

    def _copies(self, refs: dict[str, str]) -> dict[str, ledger.Copy]:
        return ledger.copies(self.git, {name[len(ledger.REF_PREFIX):]: oid for name, oid in refs.items()
                                        if name.startswith(ledger.REF_PREFIX)})

    def _returns(self, refs: dict[str, str], own: dict[str, tuple[int, frozenset[str]]],
                 earlier: ledger.Cleared | None) -> tuple[Return, ...]:
        """The way back of each Ledger of `refs` that granted a number, in key order (`Return`): its recorded counter is
        the greatest of what `own` says its refs and mark reached (`_counters`), and of each floor of `refs` and each
        line of the witness `earlier` of a prefix of it that the horizon in force reads (ADR-13.2)."""
        assert self.state is not None
        behind = ledger.behind(self.git, self.state.horizon)
        out = []
        for key, (reached, prefixes) in sorted(own.items()):
            oid = refs.get(ledger.ledger_ref(key))
            head = ledger.read_head(self.git, oid) if oid is not None else None
            if head is None:
                continue
            holding = [reached]
            for prefix in prefixes:
                held = refs.get(ledger.floor_ref(prefix))
                floor = ledger.read_floor(self.git, held) if held is not None else None
                floor = floor.in_force(behind) if floor is not None else None
                holding += [floor.counter if floor is not None else 0,
                            (earlier.in_force(prefix, behind) if earlier is not None else None) or 0]
            out.append(Return(key, ledger.way_back(key, head.commit, max(holding)), head.counter < max(holding)))
        return tuple(out)

    def _not_rebuilt(self, refs: dict[str, str]) -> list[dict[str, Any]]:
        """The rows a reinstall cannot rebuild, read from the Ledgers `refs` names, those the clear deletes: each
        retired or released row, its state and successor recorded by the Ledger alone, whether its document stands,
        which a reinstall then adopts active again, or is gone; each retired or released name of the Global registry,
        which a reinstall can bind again; and each active row whose number no commit of the Default branch's history
        states (`PENDING` there, ADR-13.2), which the witness's counter keeps taken and an adoption binds once its
        file lands, or, for a Global entry, none of whose names it declares."""
        state = self.state
        if state is None or state.coordinate is None:
            return []
        heads = {name[len(ledger.REF_PREFIX):]: oid for name, oid in refs.items() if name.startswith(ledger.REF_PREFIX)}
        copied = self._copies(refs)  # the rows of a copy are those of the Ledger it names
        heads = {key: oid for key, oid in heads.items() if key not in copied}
        found = ledger.read_heads(self.git, list(heads.values()))
        declared = [key for key in sorted(state.registries) if key in heads]
        specs = {key: f"{state.coordinate}:{state.registries[key].path}" for key in declared}
        stored = self.git.object_ids(list(specs.values()))
        out = []
        tree = CommitTree(self.git, DEFAULT, state.coordinate)
        for key in sorted(heads, key=lambda key: (key not in state.registries, key)):
            head = found[heads[key]]
            if head is None:
                continue
            registry = state.registries.get(key)
            if registry is None:
                out.extend(self._ended(key, head, tree))
                continue
            what = "row" if registry.is_file else "file"
            standing = (stated_numbers(self.git, self.index, registry, *stored[specs[key]])
                        if stored[specs[key]] is not None else set())
            for row in head.rows:
                if row.state not in (ledger.RETIRED, ledger.RELEASED):
                    continue
                after = f"its {what} stands: adopted active again" if row.number in standing else f"its {what} is gone"
                by = head.successor(row.number)
                if by is not None:
                    after += f"; its successor {by} is forgotten"
                elif row.number not in standing:
                    after += "; its number stays taken, and that it was " + row.state + " is forgotten"
                out.append({"id": registry.entry_id(row.number), "state": row.state, "after": after})
            for number, entry in sorted(judge(self.git, registry, head, tree, self.index).entries.items()):
                if entry.state == PENDING:
                    out.append({"id": registry.entry_id(number), "state": PENDING,
                                "after": f"its {what} never on {state.default_branch}: the number stays taken; once "
                                         f"its {what} lands after a reinstall: "
                                         f"{adoption(registry.repo_path(entry.row.locator))}"})
        return out

    def _ended(self, key: str, head: ledger.LedgerHead, tree: CommitTree) -> list[dict[str, Any]]:
        """`_not_rebuilt`'s rows of a Ledger no Registry of the configuration holds as documents: the Global
        registry's, each ended name, listed by itself with its `name` where its Entry stays active, then each ended
        Entry with no such name, and each active one never landed (`_unlanded`); or one no longer declared."""
        names = self.state.names if self.state is not None else None
        prefix = names.prefix if names is not None and names.key == key else head.prefixes[-1] if head.prefixes else key
        out = []
        for bound in head.names:
            if bound.state in (ledger.RETIRED, ledger.RELEASED):
                successor = quoted(bound.successor) if bound.successor else head.successor(bound.number)
                by = f"; its successor {successor} is forgotten" if successor else ""
                row = head.row(bound.number)
                alone = row is not None and row.state == ledger.ACTIVE
                out.append({"id": f"{prefix}-{bound.number}", **({"name": bound.name} if alone else {}),
                            "state": bound.state,
                            "after": f"it can be granted again{by}" if alone else
                            f"its name {quoted(bound.name)} can be granted again{by}"})
        named = {bound.number for bound in head.names if bound.state in (ledger.RETIRED, ledger.RELEASED)}
        for row in head.rows:
            if row.state in (ledger.RETIRED, ledger.RELEASED) and row.number not in named:
                by = head.successor(row.number)
                out.append({"id": f"{prefix}-{row.number}", "state": row.state,
                            "after": f"its successor {by} is forgotten" if by is not None else
                            f"its number stays taken, and that it was {row.state} is forgotten"})
        if names is not None and names.key == key:
            out.extend(self._unlanded(names, head, tree))
        return sorted(out, key=lambda item: int(item["id"].rsplit("-", 1)[1]))

    def _unlanded(self, registry: GlobalRegistry, head: ledger.LedgerHead, tree: CommitTree) -> list[dict[str, Any]]:
        """Each active Global entry none of whose names the history of `tree`, the Default branch's, declares."""
        assert self.state is not None
        held: dict[int, list[ledger.NameBinding]] = {}
        for bound in head.names:
            held.setdefault(bound.number, []).append(bound)
        seen = {*names_seen(self.git, registry, tree, self.index), *registries_seen(self.git, tree, self.index, head)}
        out = []
        for row in head.rows:
            bindings = held.get(row.number, [])
            active = {bound.name: bound for bound in bindings if bound.state == ledger.ACTIVE}
            if row.state != ledger.ACTIVE or not active or any(bound.name in seen for bound in bindings):
                continue
            name = ledger_primary(row, active, self.state.slugs) or next(iter(active))
            path = row.locator.rpartition("#")[0]
            out.append({"id": registry.entry_id(row.number), "state": PENDING,
                        "after": f"its name {quoted(name)} never on {self.state.default_branch}: the number stays taken; "
                                 "once its row lands after a reinstall, it takes a new number: "
                                 f"{adoption(f'{path}#{name}')}"})
        return out

    # -- the plan ----------------------------------------------------------------------------------------------

    def plan(self) -> Plan:
        """The clear's plan (ADR-13.2), by the run the Default branch leaves: while it declares a Registry, the tree
        part alone, every ref it leaves listed as waiting, outside the digest; once it declares none, the ledgers
        leased and the witness with its counters, then the clone's part; with no configuration located, the clone's
        part. A first run that finds nothing left in the tree answers `until`: the commit that removes `.tessera/` has
        not landed."""
        state = self.state
        kept: list[dict[str, Any]] = []
        files = self._tessera_files()
        attribute_blocks, attribute_changes = self._attributes(kept)
        agent_blocks, whole, agent_changes = self._agents(kept)
        hooks = self._hooks(kept)
        changes = [*attribute_changes, *agent_changes]
        remote_refs, witness_head = self._remote()
        waiting = remote_refs if self.phase == TREE else {}
        # Before the runtime state is looked at: this read can write the clone's first Derived index there, which the
        # plan recomputed at the apply would then find, its digest another.
        not_rebuilt = self._not_rebuilt(remote_refs) if self.phase == LEDGERS else []
        if self.phase == TREE:
            remote_refs, witness_head, runtime, local, lines = {}, None, False, {}, []
        else:
            lines = fetchlines.tesseras(self.git)
            runtime = self._runtime()
            local = {name: oid for name, oid in self.git.refs("refs/tessera/").items()
                     if name not in (ledger.CLEARED_REF, ledger.IDENTITY_REF)}
            if state is not None and state.local_mode:
                local = {name: oid for name, oid in local.items() if not name.startswith(REMOTE_PREFIXES)}
        witness = None
        built = None
        earlier = ledger.read_cleared(self.git, witness_head) if witness_head is not None else None
        start = state.horizon if state is not None and self.phase == LEDGERS else None
        recorded = earlier.start if earlier is not None else None
        reached, own = self._counters(remote_refs) if self.phase == LEDGERS else ({}, {})
        returns = self._returns(remote_refs, own, earlier) if remote_refs else ()
        held = {prefix: counter for prefix, counter, _ in (earlier.counters if earlier is not None else ())}
        outrun = any(counter > held.get(prefix, 0) for prefix, counter in reached.items())
        if self.phase == LEDGERS and (remote_refs or outrun or (start is not None and start != recorded)):
            deleted = (*(earlier.deleted if earlier is not None else ()), *sorted(remote_refs.items()))
            counters = ledger.merged_counters(earlier, reached, str(state.coordinate))
            built = ledger.build_cleared(self.git, deleted, start, witness_head, counters)
            witness = {"ref": ledger.CLEARED_REF, "parent": witness_head, "start": start, "commit": built.commit,
                       "counters": [{"prefix": prefix, "counter": counter} for prefix, counter, _ in
                                    sorted(counters, key=lambda line: line[0].encode("utf-8"))]}
        nothing = not (files or changes or hooks or lines or runtime or local or remote_refs or witness)
        body: dict[str, Any] = {
            "plan": True, "project": self._project(), "phase": self.phase,
            "mode": None if state is None else ("local" if state.local_mode else "remote"),
            "remote": state.remote if state is not None else None,
            "branch": state.default_branch if state is not None else None,
            "read": state.coordinate if state is not None else None,
            "nothing": nothing,
            "files": files,
            "blocks": [*attribute_blocks, *agent_blocks],
            "whole": whole,
            "hooks": [hooksfolder.shown(self.worktree, path) for path in hooks],
            "fetch": [line.to_json() for line in lines],
            "runtime": (hooksfolder.shown(self.worktree, self.runtime_dir) + "/") if runtime else None,
            "refs": [{"ref": name, "head": oid} for name, oid in sorted(local.items())],
            "remote_refs": [{"ref": name, "head": oid} for name, oid in sorted(remote_refs.items())],
            "witness": witness,
            "not_rebuilt": not_rebuilt,
            "kept": kept,
        }
        body["digest"] = digest_of(body)
        body["returns"] = [{"registry": item.key, "command": pulling(state) + item.command} for item in returns]
        body["waiting"] = [{"ref": name, "head": oid} for name, oid in sorted(waiting.items())]
        body["until"] = (UNTIL.format(branch=state.default_branch)
                         if self.phase == TREE and nothing and state is not None else None)
        tracked = self._tracked([path for path, _, _ in changes])
        edits = (*(Edit(path, None, None, True) for path in files),
                 *(Edit(path, before, after, path in tracked) for path, before, after in changes))
        return Plan(body, edits, tuple(hooks), tuple(sorted(local.items())), tuple(sorted(remote_refs.items())),
                    built, witness_head, self.phase, returns, tuple(lines))

    # -- the apply ---------------------------------------------------------------------------------------------

    def apply(self, confirm: str | None, digest: str | None, refuse: Callable[[Plan], Any]) -> dict[str, Any]:
        """The confirmed clear (ADR-13.2). A plan that finds nothing to clear is answered so, with nothing to confirm
        and nothing written, unless a digest is given and the default branch declares a Registry: the ledgers a plan
        listed for deletion are live again, so another plan's digest is refused `E-CLEAR-MOVED`, before the name, which
        the two runs may read apart. The first run stages the tree part and removes the hooks, its way back the restore of the
        tree and the hooks, its `next:` the landing then the second plan; the second deletes the ledgers, leased, then
        the clone's part, its way back the push that puts every ref back before the configuration lands again, then
        the move of the horizon that frees the numbers it recorded (ADR-34.2.6). `refuse`, given the confirmed plan,
        raises before anything is written where a file of it may not be (ADR-26.2.24.2)."""
        plan = self.plan()
        moved = fail("E-CLEAR-MOVED", "digest", "the plan changed since it was confirmed", f"digest {digest}",
                     plan.digest, "plan it again, read it, and confirm the new digest: tessr setup clear --plan")
        if self.phase == TREE and digest is not None and confirm is not None and digest != plan.digest:
            raise moved
        if plan.json["nothing"]:
            return {"plan": False, "nothing": True, "until": plan.json["until"], "runtime": None, "next": None,
                    "digest": plan.digest}
        project = plan.json["project"]
        again = ("read the plan: tessr setup clear --plan; then confirm it with its digest: tessr setup clear "
                 f"--confirm {operand(project)} --digest <its digest>")
        if confirm != project:
            raise fail("E-CLEAR-CONFIRM", "confirm", "a clear is applied only when the project's name is typed",
                       f'"{project}"', "no name" if confirm is None else f'"{confirm}"', again)
        if digest is None:
            raise fail("E-CLEAR-CONFIRM", "digest", "a clear is applied only with the digest of the plan it confirms",
                       "the digest tessr setup clear --plan printed", "no digest", again)
        if digest != plan.digest:
            raise moved
        refuse(plan)
        body = plan.json
        fetchlines.remove(self.git, list(plan.fetch))
        if plan.remote_refs or plan.witness is not None:
            self._remote_part(plan)
        if plan.local_refs:
            self.git.check("update-ref", "--stdin", input_bytes="".join(
                f"delete {name} {oid}\n" for name, oid in plan.local_refs).encode("utf-8", "surrogateescape"))
        self._worktree_part(plan)
        for path in plan.hooks:
            remove(path)
        state = self.state
        then = None
        tracked = plan.tracked
        if tracked:
            again = "tessr setup clear --plan" if plan.phase == TREE else ""
            then = self._landed(tracked, state, again)
        return {"plan": False, "nothing": False, "project": body["project"], "phase": plan.phase,
                "branch": body["branch"],
                "returns": body["returns"], "undo": self._tree_undo(plan) if plan.phase == TREE else self._undo(plan),
                "free": (f"to free these numbers when Tessera is installed again, once tessr init has drafted its "
                         f"configuration: tessr setup horizon {state.coordinate}"
                         if plan.phase == LEDGERS and state is not None and state.coordinate is not None else None),
                "deleted": [item["ref"] for item in body["remote_refs"]],
                "witness": ({"ref": ledger.CLEARED_REF, "commit": plan.witness.commit, "start": body["witness"]["start"]}
                            if plan.witness is not None else None),
                "refs": [item["ref"] for item in body["refs"]], "files": body["files"],
                "blocks": [item["path"] for item in body["blocks"]], "whole": body["whole"], "hooks": body["hooks"],
                "fetch": body["fetch"],
                "runtime": self.runtime_dir.as_posix() if body["runtime"] is not None else None,
                "next": then, "digest": plan.digest}

    def _landed(self, tracked: list[Edit], state: DesiredState | None, again: str) -> str:
        """The commit of the `tracked` files the clear staged, its landing on the default branch, then `again`."""
        index = landings.changes(self.git)
        paths = [edit.path for edit in tracked if edit.path in index.changed]
        line = landings.commit(COMMIT_MESSAGE, [], index,
                               held=landings.Files(tuple(map(landings.literal, paths)), frozenset(paths)))
        if state is None or state.local_mode or checked_out(self.git) == state.default_branch:
            push = f"git push {operand(state.remote)} {operand(state.default_branch)}" \
                if state is not None and not state.local_mode else ""
            return " && ".join(command for command in (line, push, again) if command)
        landing = landings.land("that commit", state.remote, state.default_branch, again, "and plan the rest")
        return f"{line}; then {landing}" if again else f"{line}; {landing}"

    def _tree_undo(self, plan: Plan) -> str | None:
        """The way back from the first run (ADR-34.2.6): nothing on the remote moved, so what the run wrote or removed in
        each tracked file, by its name, is applied in reverse, which git refuses over later work (`landings.undone`), then
        the hooks it removed are written again. None when it did neither."""
        steps = []
        if plan.tracked:
            tree, commit = (self.git.check(*asked).text.strip() for asked in (("write-tree",), ("rev-parse", "HEAD")))
            steps.append(landings.undone((edit.path for edit in plan.tracked), tree, commit))
        return " && ".join([*steps, *(["tessr setup hooks"] if plan.hooks else [])]) or None

    def _undo(self, plan: Plan) -> str | None:
        """The way back from the second run of a clear made by mistake (ADR-34.2.6): every
        Ledger, reset ref and floor it deleted is pushed back at the head the plan read, by one plain push git refuses
        for a ref that arrived meanwhile, then the commit that removed the configuration reverted and pushed, so the
        ledgers stand again before the configuration lands; in Local mode each deleted ref is created again by `git
        update-ref`, which refuses a ref that exists, then the revert. A Ledger that stands below its recorded counter
        is in neither: the line ends on its reset (`Return`), once the configuration has landed. A ref whose name
        holds a character that is not printable is in none of them, since no command would name it as printed; what
        prints the line says so. None when the run deleted no ref, or leaves nothing to run."""
        if not plan.remote_refs:
            return None
        state = self.state
        assert state is not None
        revert = f"git revert --no-edit {self.removed}" if self.removed is not None else None
        low = {ledger.ledger_ref(item.key): item.command for item in plan.returns if item.low}
        whole = [(name, oid) for name, oid in plan.remote_refs if name not in low and name.isprintable()]
        if state.local_mode:
            steps = [f"git update-ref {operand(name)} {oid} ''" for name, oid in whole]
        else:
            steps = [" ".join([f"git push {operand(state.remote)}", *(operand(f"{oid}:{name}") for name, oid in whole)])] if whole else []
        if revert:
            steps += [revert, *([] if state.local_mode else [f"git push {operand(state.remote)} {operand(state.default_branch)}"])]
        return " && ".join([*steps, *(command for command in low.values() if command.isprintable())]) or None

    def _remote_part(self, plan: Plan) -> None:
        """Every Ledger, reset ref and floor deleted, each leased to the head the plan read, and the witness written,
        a child of the one the plan read, in one transaction that lands only while the default branch stands where the
        plan read it (`unmoved`, in Local mode `verified`), judged by the read-back; refused `E-DRAFT-SHARED` in a
        drafting tree before anything is written (`moves.guard_shared`)."""
        moves.guard_shared(self.git, "tessr setup clear", self.state)
        state = self.state
        built = plan.witness
        assert state is not None and built is not None
        built.write(self.git)
        names = [name for name, _ in plan.remote_refs] + [ledger.CLEARED_REF]
        expected: dict[str, str | None] = {name: None for name, _ in plan.remote_refs}
        expected[ledger.CLEARED_REF] = built.commit
        before: dict[str, str | None] = dict(plan.remote_refs)
        before[ledger.CLEARED_REF] = plan.witness_parent
        if state.local_mode:
            lines = [verified(state), *(f"delete {name} {oid}\n" for name, oid in plan.remote_refs)]
            lines.append(f"update {ledger.CLEARED_REF} {built.commit} {plan.witness_parent}\n"
                         if plan.witness_parent else f"create {ledger.CLEARED_REF} {built.commit}\n")
            result = self.git.run("update-ref", "--stdin", input_bytes="".join(lines).encode("utf-8", "surrogateescape"))
        else:
            leases = [f"--force-with-lease={name}:{oid}" for name, oid in plan.remote_refs]
            leases.append(f"--force-with-lease={ledger.CLEARED_REF}:{plan.witness_parent or ''}")
            held, branch = unmoved(state)
            result = self.git.run("push", "--atomic", "--porcelain", *leases, held, state.remote,
                                  *(f":{name}" for name, _ in plan.remote_refs),
                                  f"{built.commit}:{ledger.CLEARED_REF}", branch)
        back = read_back(self.git, state, names, "the clear")
        if result.returncode == 0 and back == expected:
            return
        raise self._lost(names, before, expected, result, back)

    def _lost(self, names: list[str], before: dict[str, str | None], expected: dict[str, str | None],
              result: Completed, back: dict[str, str | None]) -> TesseraError:
        """What the read-back shows, never what the push's report said."""
        state = self.state
        assert state is not None
        shown = "read back: " + ", ".join(f"{name} at {back[name] or 'no ref'}" for name in names)
        landed = [name for name in names if back[name] == expected[name]]
        if landed:
            return fail("E-ALLOC-REMOTE", names[0], "the clear's push did not complete as one transaction: "
                        f"{', '.join(landed)} landed", "every ref as planned and a push that exits 0", shown,
                        "see the refs as they stand, then plan again: git ls-remote && tessr setup clear --plan")
        if any(back[name] != before[name] for name in names):
            return fail("E-CLEAR-MOVED", names[0], "the refs moved before the clear landed; nothing of this clear "
                        "landed", ", ".join(f"{name} at {before[name] or 'no ref'}" for name in names), shown,
                        "plan it again, read it, and confirm the new digest: tessr setup clear --plan")
        moved = branch_moved(self.git, state, "E-CLEAR-MOVED", "the clear",
                             "plan it again, read it, and confirm the new digest: tessr setup clear --plan")
        if moved is not None:
            return moved
        refusal = push_refusal(result, None if state.local_mode else state.remote)
        refused = "the local refs could not be updated" if state.local_mode else "the remote refused the clear's push"
        return fail(refusal.code, names[0], f"{refused}; nothing landed", "every ref updated",
                    f"{shown}; {refusal.words}", refusal.next)

    def _worktree_part(self, plan: Plan) -> None:
        """Each file deleted or rewritten, every tracked one staged, and each folder its deletion left empty removed,
        up to the working tree's root."""
        removed = [edit.path for edit in plan.edits if edit.after is None and edit.tracked]
        if removed:
            self.git.check("rm", "-q", "--cached", "--ignore-unmatch", "--", *removed)
        staged = []
        for edit in plan.edits:
            if edit.after is None:
                if ownfiles.is_file(self.worktree, edit.path):
                    ownfiles.remove(self.worktree, edit.path)
                self._prune((self.worktree / edit.path).parent)
            else:
                ownfiles.revise(self.worktree, edit.path, edit.before, edit.after)
                if edit.tracked:
                    staged.append(edit.path)
        if staged:
            self.git.stage(staged)

    def _prune(self, folder: Path) -> None:
        while folder != self.worktree and folder.is_relative_to(self.worktree) and clonefiles.is_folder(folder) \
                and not clonefiles.names(folder):
            remove_folder(folder)
            folder = folder.parent
