"""`tessr setup clear` (ADR-13.2): removes what Tessera installed in the working tree and in the clone, in one run that a
person answers for. It changes no document and keeps every Ledger, so `git revert` of its commit undoes it, and a later
installation goes on counting. What another tool or a person wrote is kept, and named."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config.config import (REGISTRIES_FILE, DesiredState, checked_out, cleared_on, recorded_head, source_ref, validate_worktree)
from ..foundation import clonefiles, hooksfolder, landing as landings, objectview
from ..foundation.errors import TesseraError, fail, operand
from ..foundation.gitio import Git
from ..foundation import ownfiles
from ..foundation.opened import beyond
from ..foundation.runtime import HIGH_WATER_FILE, remove
from ..foundation.wire import HOOK_CHECKS, hook_exec, hook_guards
from ..registries import agents, attributes, fetchlines, ledger
from ..registries.index import PRUNED_FILE

TESSERA_DIR = ".tessera"
HOOKS = tuple(HOOK_CHECKS)
ENGINE_FILES = frozenset({"engine.json", "engine.lock", "engine.log", "clone-id", "clone-id.lock", HIGH_WATER_FILE})
"""The files any engine writes in `$GIT_DIR/tessera/` when it starts, the plan's own included, beside the Derived
index's `PRUNED` file, which its age pass writes at that start (`index.PRUNED_FILE`), and the object views (`objectview.FOLDER`): no state of Tessera, so a
directory holding these alone is nothing to clear."""
COMMIT_MESSAGE = "Clear Tessera"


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
    refs: tuple[tuple[str, str], ...]
    fetch: tuple[fetchlines.Line, ...]

    @property
    def tracked(self) -> list[Edit]:
        """The files git holds that the run writes or removes, and stages."""
        return [edit for edit in self.edits if edit.tracked]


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


def refuse_second_draft(git: Git) -> None:
    """Refuse to draft a configuration where a default branch held one (ADR-13.2): its Ledgers go on from that one, and a
    draft made from the folders would miss a Registry whose folder is empty."""
    for remote, branch in default_branches(git):
        removed = cleared_on(git, remote, branch)
        if removed is not None and declaring(git) is None:
            held = git.resolve(f"{removed}^")
            raise fail("E-INIT-EXISTS", REGISTRIES_FILE, f"{branch} held a configuration until {removed[:12]}, and its "
                       "ledgers go on from it", "the configuration that the ledgers go on from", "a new one",
                       f"read it: git show {held}:{REGISTRIES_FILE}; then put the files of {TESSERA_DIR} back as that commit "
                       "held them")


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
    def __init__(self, git: Git, worktree: Path, runtime_dir: Path, state: DesiredState | None):
        """`state`, the configuration whose installation the clear removes, None where nothing locates one."""
        self.git = git
        self.worktree = worktree
        self.runtime_dir = runtime_dir
        self.state = state

    # -- reading -----------------------------------------------------------------------------------------------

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
                held = ownfiles.configured(self.worktree, path)
                if held is None:
                    continue
                if hook_script(hook).fullmatch(held.decode("utf-8", "replace")):
                    hooksfolder.writable(path.parent)
                    removed.append(path)
                else:
                    kept.append({"path": ownfiles.shown(self.worktree, path), "why": "not the hook tessr setup hooks writes"})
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

    # -- the plan ----------------------------------------------------------------------------------------------

    def _clone_refs(self) -> dict[str, str]:
        """This clone's copies under `refs/tessera/`: neither a Ledger of its own, nor a record an earlier build left, nor the
        repository's identity."""
        return {name: oid for name, oid in self.git.refs("refs/tessera/").items()
                if name not in (ledger.CLEARED_REF, ledger.IDENTITY_REF)
                and not name.startswith((ledger.REF_PREFIX, ledger.RESET_PREFIX, ledger.FLOOR_PREFIX))}

    def _kept_ledgers(self) -> list[str]:
        """The key of each Ledger this clone knows of, its own or its copy of the remote's."""
        state = self.state
        if state is None:
            return []
        views = (ledger.REF_PREFIX, *(() if state.local_mode else (f"refs/tessera/fetched/{state.remote}/",)))
        return sorted({name[len(view):] for view in views for name in self.git.refs(view)})

    def plan(self) -> Plan:
        state = self.state
        kept: list[dict[str, Any]] = []
        files = self._tessera_files()
        attribute_blocks, attribute_changes = self._attributes(kept)
        agent_blocks, whole, agent_changes = self._agents(kept)
        hooks = self._hooks(kept)
        changes = [*attribute_changes, *agent_changes]
        lines, runtime, refs = fetchlines.tesseras(self.git), self._runtime(), self._clone_refs()
        nothing = not (files or changes or hooks or lines or runtime or refs)
        body: dict[str, Any] = {
            "plan": True, "project": state.project if state is not None else self.worktree.name,
            "mode": None if state is None else ("local" if state.local_mode else "remote"),
            "remote": state.remote if state is not None else None,
            "nothing": nothing,
            "files": files,
            "blocks": [*attribute_blocks, *agent_blocks],
            "whole": whole,
            "hooks": [ownfiles.shown(self.worktree, path) for path in hooks],
            "fetch": [line.to_json() for line in lines],
            "runtime": (ownfiles.shown(self.worktree, self.runtime_dir) + "/") if runtime else None,
            "refs": [{"ref": name, "head": oid} for name, oid in sorted(refs.items())],
            "ledgers": self._kept_ledgers(),
            "kept": kept,
        }
        tracked = self._tracked([path for path, _, _ in changes])
        edits = (*(Edit(path, None, None, True) for path in files),
                 *(Edit(path, before, after, path in tracked) for path, before, after in changes))
        return Plan(body, edits, tuple(hooks), tuple(sorted(refs.items())), tuple(lines))

    # -- the apply ---------------------------------------------------------------------------------------------

    def apply(self, answered: bool, refuse: Callable[[Plan], TesseraError | None]) -> dict[str, Any]:
        """The clear that a person `answered` yes to; `refuse`, given the plan, raises before anything is written where a
        file of it may not be (ADR-26.2.24.2)."""
        plan = self.plan()
        body = plan.json
        if body["nothing"]:
            return {"plan": False, "nothing": True, "runtime": None, "next": None}
        if not answered:
            raise fail("E-CLEAR-CONFIRM", "confirm", "a clear is applied only when a person answers yes at a terminal",
                       "y", "no such answer", "read the plan: tessr setup clear --plan")
        refuse(plan)
        fetchlines.remove(self.git, list(plan.fetch))
        if plan.refs:
            self.git.check("update-ref", "--stdin", input_bytes="".join(
                f"delete {name} {oid}\n" for name, oid in plan.refs).encode("utf-8", "surrogateescape"))
        self._worktree_part(plan)
        for path in plan.hooks:
            inside = ownfiles.below(self.worktree, path)
            for name in inside:
                ownfiles.remove(self.worktree, name)
            if not inside:
                remove(path)
        return {"plan": False, "nothing": False, "project": body["project"],
                "undo": self._tree_undo(plan),
                "refs": [item["ref"] for item in body["refs"]], "files": body["files"],
                "blocks": [item["path"] for item in body["blocks"]], "whole": body["whole"], "hooks": body["hooks"],
                "fetch": body["fetch"],
                "runtime": self.runtime_dir.as_posix() if body["runtime"] is not None else None,
                "next": self._landed(plan.tracked) if plan.tracked else None}

    def _landed(self, tracked: list[Edit]) -> str:
        """The commit of the `tracked` files the clear staged, then its landing on the default branch."""
        state = self.state
        index = landings.changes(self.git)
        paths = [edit.path for edit in tracked if edit.path in index.changed]
        line = landings.commit(COMMIT_MESSAGE, [], index,
                               held=landings.Files(tuple(map(landings.literal, paths)), frozenset(paths)))
        if state is None or state.local_mode:
            return line
        if checked_out(self.git) == state.default_branch:
            return f"{line} && git push {operand(state.remote)} {operand(state.default_branch)}"
        return f"{line}; {landings.land('that commit', state.remote, state.default_branch, '', '')}"

    def _tree_undo(self, plan: Plan) -> str | None:
        """The way back before the commit lands (ADR-34.2.6): what the run wrote or removed in
        each tracked file, by its name, is applied in reverse, which git refuses over later work (`landings.undone`), then
        the hooks it removed are written again. None when it did neither."""
        steps = []
        if plan.tracked:
            tree, commit = (self.git.check(*asked).text.strip() for asked in (("write-tree",), ("rev-parse", "HEAD")))
            steps.append(landings.undone((edit.path for edit in plan.tracked), tree, commit))
        return " && ".join([*steps, *(["tessr setup hooks"] if plan.hooks else [])]) or None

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
                ownfiles.prune(self.worktree, edit.path.rpartition("/")[0])
            else:
                ownfiles.revise(self.worktree, edit.path, edit.before, edit.after)
                if edit.tracked:
                    staged.append(edit.path)
        if staged:
            self.git.stage(staged)
