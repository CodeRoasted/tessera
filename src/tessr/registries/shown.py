"""What a history shows at a place, the Entry the Ledger records there or a draft (ADR-34.2.9): a commit that holds the
place under a `draft` line of its Moves file shows the draft, unless the `map` gives that line's id the Entry's number."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ..foundation import leftout
from ..foundation.gitio import Git
from . import moves as moving
from .ledger import DraftPair
from .trees import Tree, index_beneath, merge_heads, parse_raw

Place = tuple[str, str | None]
"""A file's path and the key of a row in it, or the name one of its rows declares; None for the file itself."""

Rows = Callable[[str, bytes], Mapping[str, str]]
"""The rows of a version of the file at a path: each key or name a row holds, with the key a Moves line names it by."""


@dataclass(frozen=True)
class History:
    """The history a judgement reads: the commits reachable from `tips`, by first parents alone or all of them, and the
    index beneath `tree`, where a working or a staged tree is judged."""

    git: Git
    tips: tuple[str, ...]
    linear: bool = True
    beneath: Tree | None = None

    @classmethod
    def of(cls, git: Git, tree: Tree, linear: bool = True) -> "History":
        """The history beneath the judged `tree`: its commit's, and, for all of it (`linear` False), that of each side of a
        merge in progress; with the index of a working or a staged tree."""
        over_index = tree.kind in ("worktree", "index")
        merging = merge_heads(git) if over_index and not linear else ()
        return cls(git, (tree.commit, *merging) if tree.commit is not None else (), linear, tree if over_index else None)

    def commits(self, paths: list[str]) -> list[str]:
        """The commits that changed one of `paths`, oldest first."""
        return [line for line in self._log("--reverse", "--no-patch", "--format=%H", *self.tips, "--", *paths).decode("ascii").split("\n")
                if line] if self.tips else []

    def blobs(self, path: str) -> list[str]:
        """The blob of every version of the file at `path`."""
        if not self.tips:
            return []
        out = self._log("--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", *self.tips, "--", path)
        return sorted({record.new_blob for record in parse_raw(out)
                       if record.status in ("A", "M", "T") and record.new_mode.startswith("100")})

    def _log(self, *argv: str) -> bytes:
        return self.git.check("log", "--first-parent" if self.linear else "--full-history",
                              "--diff-merges=first-parent", "--root", *argv).stdout


def drafted_places(history: History, owners: Mapping[Place, str], granted: tuple[DraftPair, ...],
                   declared: Callable[[str], str], rows: Rows) -> dict[Place, str | None]:
    """Each place of `owners`, the id of the Entry recorded there, that `history` shows as a draft, with the oldest commit
    that shows the Entry itself there, None where none does. A place that no `draft` line ever held is left out. `granted`
    is the Ledger's `map`; `declared` reads an id of a former prefix in the declared one."""
    if not owners:
        return {}
    git, own_grants = history.git, {(declared(draft), declared(final)) for draft, final in granted}
    blobs = history.blobs(moving.MOVES_FILE)
    lines = {blob: _drafted(data, declared) for blob, data in git.read_paths(blobs).items()} if blobs else {}
    staged = index_beneath(git, history.beneath) if history.beneath is not None else None
    if staged is not None:
        lines[""] = _drafted(_read(staged, moving.MOVES_FILE), declared)
    drafted = {member.partition("#")[0] for named in lines.values() for member in named}
    concerned = {place: entry_id for place, entry_id in owners.items() if place[0] in drafted}
    if not concerned:
        return {}
    paths = sorted({path for path, _ in concerned})
    commits = history.commits([moving.MOVES_FILE, *paths])
    objects = git.object_ids([f"{commit}:{path}" for commit in commits for path in (moving.MOVES_FILE, *paths)])
    whole = {path for path, key in concerned if key is None}
    stored = {(path, objects[f"{commit}:{path}"][0]): commit for commit in commits for path in paths
              if path not in whole and objects[f"{commit}:{path}"] is not None}
    read = git.read_paths(sorted({blob for _, blob in stored})) if stored else {}
    versions = {}
    for (path, blob), commit in stored.items():
        with leftout.older(commit):
            versions[path, blob] = rows(path, read[blob])
    shown: set[Place] = set()
    own: dict[Place, str] = {}

    def show(at: str, named: Mapping[str, str], held: Callable[[str], Mapping[str, str] | None]) -> None:
        for (path, key), entry_id in concerned.items():
            present = held(path)
            if present is None or key is not None and key not in present:
                continue
            draft = named.get(path if key is None else f"{path}#{present[key]}")
            if draft is not None and (draft, entry_id) not in own_grants:
                shown.add((path, key))
            else:
                own.setdefault((path, key), at)

    for commit in commits:
        moves = objects[f"{commit}:{moving.MOVES_FILE}"]
        found = {path: objects[f"{commit}:{path}"] for path in paths}
        show(commit, lines.get(moves[0], {}) if moves is not None else {},
             lambda path, found=found: None if found[path] is None else {} if path in whole
             else versions[path, found[path][0]])
    if staged is not None:
        def beneath(path: str) -> Mapping[str, str] | None:
            data = _read(staged, path)
            with leftout.of(staged):
                return None if data is None else {} if path in whole else rows(path, data)

        show(history.tips[0] if history.tips else "", lines[""], beneath)
    return {place: own.get(place) for place in shown}


def _drafted(data: bytes | None, declared: Callable[[str], str]) -> dict[str, str]:
    """Each member a `draft` line of a Moves file names, with its Provisional id."""
    return {member: declared(draft) for _, draft, member in moving.parse(data).named_drafts}


def _read(tree: Tree, path: str) -> bytes | None:
    return tree.read(path) if path in tree.files(path) else None
