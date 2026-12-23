"""`check`'s arm C5 (UGD-7.1, ADR-8.2): every relative markdown link of the citation scope lands.

- **Which links**: the inline links, images and reference definitions the citation table holds (`Link`: markdown
  files of the scope, outside code), less those written in history (`citations.history`) or in the files of a
  registry declaring `check_links = false` (every file under a directory registry's storage path, a file
  registry's one file); a link written elsewhere into those files is judged as usual. A destination with a URI
  scheme or starting with `//` is external and never judged.
- **A link by URL** (ADR-draft-4ba790-1): a destination that a template of `links.urls` matches is judged by the path it
  names, read from the repository root, and by no fragment; every other URL stays external.
- **A link to a built file** (ADR-8.2): a destination whose path matches a pattern of `links.untracked` and is no
  tracked path of the judged tree nor a directory holding one is not judged, target or fragment, and is listed
  (`Untracked`); one that matches and is tracked is judged as every link is.
- **The target** (`E-LINK-TARGET`): the destination's path, up to its `?` or `#`, percent-decoded and resolved
  against the file's directory (against the repository root when it starts with `/`; an empty path is the file
  itself), must be a tracked path of the judged tree, in the working tree also an untracked candidate its citation
  scope holds (ADR-26.2.17), or a directory holding one; a path above the root is none. A dead target that a
  `.gitignore` file of the judged tree excludes, existing or not, says so (`ignored_targets`, ADR-8.2).
- **The anchor** (`E-LINK-ANCHOR`): a non-empty fragment, percent-decoded, on a markdown target must be one of its
  anchors (`anchors.markdown_anchors`); on any other text file `#L<n>` and `#L<n>-L<m>` must name lines it has; any
  other fragment, and every fragment on a directory, a binary file or a path that is no regular file, is not judged.
- **`--changed`** keeps a link written in a changed file, or whose target is a changed path or a directory holding
  one, so its findings are exactly the full run's in that set.
- **The links notice** of `tessr status` (`links_notices`): for each registry declaring `check_links = false`, C5
  over its files in the default branch's commit as if the key were absent."""

from __future__ import annotations

import posixpath
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .. import quantity
from ..config.config import DesiredState, Registry
from ..documents.anchors import line_count, line_fragment, markdown_anchors
from ..documents.destinations import Resolved, resolve
from ..documents.urls import PathUrl, UrlTemplates, is_url
from ..foundation.errors import Diagnostic, operand
from ..foundation.gitio import Git, ignored_paths
from ..registries.index import DerivedIndex
from ..registries.trees import DEFAULT, CommitTree, Tree
from .citations import BINARY_PROBE, CitationTable, Link, citation_table

_REGULAR = ("100644", "100755")
GITIGNORE = ".gitignore"


class TrackedPaths:
    """The paths a link of a judged tree lands on (every entry of the commit's tree or of the index, any mode; in the
    working tree, each index entry the disk still holds, the path `check --propose` writes, and the untracked
    candidates its citation table holds, ADR-26.2.17), each with its blob id when it is a tracked regular file (None
    otherwise, or in the working tree, where the tree computes it), and every directory holding one (the root is
    `""`)."""

    def __init__(self, git: Git, tree: Tree, untracked: list[str]):
        self.tree = tree
        self.paths: dict[str, str | None] = {}
        if tree.kind == "commit":
            out = git.check("ls-tree", "-r", "-z", "--full-tree", tree.commit).stdout
            for record in out.split(b"\0"):
                if record:
                    meta, _, path = record.partition(b"\t")
                    mode, kind, oid = meta.decode("ascii").split()
                    self.paths[path.decode("utf-8", "surrogateescape")] = oid if mode in _REGULAR else None
        else:
            out = git.check("ls-files", "-s", "-z").stdout
            for record in out.split(b"\0"):
                if record:
                    meta, _, path = record.partition(b"\t")
                    mode, oid, stage = meta.decode("ascii").split()
                    name = path.decode("utf-8", "surrogateescape")
                    if stage == "0" or name not in self.paths:
                        self.paths[name] = oid if mode in _REGULAR and stage == "0" else None
            if tree.kind == "worktree":
                root = Path(git.worktree)
                self.paths = {path: None for path in self.paths
                              if (root / path).exists() or (root / path).is_symlink()}
                if tree.proposed is not None:
                    self.paths[tree.proposed] = None
                self.paths.update(dict.fromkeys(untracked))
        self.directories: set[str] = {""}
        for path in self.paths:
            parent = posixpath.dirname(path)
            while parent not in self.directories:
                self.directories.add(parent)
                parent = posixpath.dirname(parent)

    def lands(self, path: str) -> bool:
        return path in self.paths or path in self.directories


def _target_record(index: DerivedIndex, tree: Tree, tracked: TrackedPaths, table: CitationTable,
                   path: str) -> dict[str, Any] | None:
    """What a fragment on `path` is judged against, cached per content in the derived index (`anchors`): a markdown
    file's anchors, another text file's line count, or `binary`; None for a path that is no regular file."""
    oid = tracked.paths.get(path) or table.blobs.get(path)
    if oid is None and tree.kind == "worktree" and tree.read(path) is not None:
        oid = tree.blobs([path])[path]
    if oid is None:
        return None
    key = {"object": oid, "markdown": path.endswith(".md")}
    cached = index.get("anchors", key)
    if cached is not None:
        return cached
    data = tree.read(path)
    if data is None:
        return None
    if path.endswith(".md"):
        record: dict[str, Any] = {"anchors": markdown_anchors(data)}
    elif b"\0" in data[:BINARY_PROBE]:
        record = {"binary": True}
    else:
        record = {"lines": line_count(data)}
    index.put("anchors", key, record)
    return record


def _target_error(link: Link, resolved: Resolved, tree: Tree, ignored: bool = False) -> Diagnostic:
    """`E-LINK-TARGET`; for a target a `.gitignore` file of the judged tree excludes (`ignored`, ADR-8.2), the message
    says no clone holds it, and the `next:` names `links.untracked` or tracking the file."""
    if ignored:
        return Diagnostic("E-LINK-TARGET", link.location,
                          f"the link to {link.destination} resolves to {resolved.path}, which the tree's .gitignore "
                          "excludes, so no clone holds it", "a tracked path, or a directory holding one", resolved.path,
                          f"if it belongs in the repository: git add -f {operand(resolved.path)}; if every clone holds "
                          "it beside the repository: list its pattern in links.untracked; if neither: link a tracked "
                          "file", path=link.path)
    if resolved.above_root and not is_url(link.destination):
        return Diagnostic("E-LINK-TARGET", link.location,
                          f"the link to {link.destination} resolves to {resolved.path}, above the repository root",
                          "a tracked path, or a directory holding one", resolved.path, ABOVE_ROOT_NEXT, path=link.path)
    return Diagnostic("E-LINK-TARGET", link.location,
                      f"the link to {link.destination} resolves to {resolved.path or '/'}, no tracked path of the "
                      f"{tree.label} tree", "a tracked path, or a directory holding one", resolved.path or "/",
                      "correct the link's path, or add the file it names", path=link.path)


ABOVE_ROOT_NEXT = "the target lies outside this repository: link to it by URL"
"""The `next:` of `E-LINK-TARGET` for a link that climbs above the repository root (`../sibling/file.md`): no file
added to this repository is its target, so the route is a URL, which C5 judges only where `links.urls` says that it
names a file of this one."""


def ignored_targets(tree: Tree, tracked: TrackedPaths, dead: list[tuple[Link, Resolved]]) -> set[str]:
    """The targets of `dead`, links whose target is no path of the judged tree, each as `_asked` writes it, that a
    `.gitignore` file of that tree excludes (ADR-8.2): its own `.gitignore` files alone, read from the tree, never a
    clone's `info/exclude` or global excludes, so the answer is a function of the tree the stamp names; one `git
    check-ignore` for them all (`ignored_paths`). A path is asked as a directory when its link's destination ends in `/`."""
    gitignores = {}
    for path in tracked.paths:
        if posixpath.basename(path) == GITIGNORE:
            data = tree.read(path)
            if data is not None:
                gitignores[path] = data
    if not gitignores:
        return set()
    return ignored_paths(gitignores, sorted({_asked(link, resolved) for link, resolved in dead}))


def _asked(link: Link, resolved: Resolved) -> str:
    """The path `git check-ignore` is asked for a dead link's target: a directory, ending in `/`, when the link's
    destination path does."""
    written = link.destination.partition("#")[0].split("?", 1)[0]
    return resolved.path + "/" if written.endswith("/") else resolved.path


def _anchor_error(link: Link, resolved: Resolved, expected: str, fix: str) -> Diagnostic:
    return Diagnostic("E-LINK-ANCHOR", link.location,
                      f"the link to {link.destination}: {resolved.path} holds no anchor #{resolved.fragment}", expected,
                      f"#{resolved.fragment}", fix, path=link.path)


def _fragment_error(link: Link, resolved: Resolved, record: dict[str, Any] | None) -> Diagnostic | None:
    if resolved.fragment in (None, "") or record is None or "binary" in record:
        return None
    if "anchors" in record:
        if resolved.fragment in record["anchors"]:
            return None
        return _anchor_error(link, resolved, f"a heading's anchor or an HTML id or name of {resolved.path}",
                             "correct the fragment, or add the heading or the anchor it names")
    lines = line_fragment(resolved.fragment)
    if lines is None or all(1 <= line <= record["lines"] for line in lines):
        return None
    return _anchor_error(link, resolved,
                         f"a line of {resolved.path}, which has {quantity(record['lines'], 'line', 'lines')}",
                         "correct the line number")


def unjudged(state: DesiredState) -> Callable[[str], bool]:
    """Whether a path's links are left out of C5: history, or a file of a registry declaring `check_links = false`."""
    off = [registry for registry in state.registries.values() if not registry.check_links]
    return lambda path: state.in_history(path) or any(registry.holds(path) for registry in off)


@dataclass(frozen=True)
class Untracked:
    """A link C5 left unjudged under `links.untracked`: where it is written, its destination as written,
    the repository path it resolves to, without its fragment, and the first pattern that matches that path."""

    link: Link
    resolved: str
    pattern: str

    def sort_key(self) -> tuple[bytes, int, int]:
        return self.link.path.encode("utf-8", "surrogateescape"), self.link.line, self.link.start

    def to_json(self) -> dict[str, Any]:
        return {"path": self.link.path, "line": self.link.line, "column": self.link.start + 1,
                "destination": self.link.destination, "resolved": self.resolved, "pattern": self.pattern}


@dataclass(frozen=True)
class LinkVerdicts:
    """C5's outcome: its findings in table order, and the links it left unjudged under `links.untracked` in location
    order (path as UTF-8 bytes, line, column)."""

    errors: list[Diagnostic]
    untracked: list[Untracked]


def target(link: Link, urls: UrlTemplates) -> Resolved | None:
    """What C5 judges of `link`: where its relative destination points; the path a declared URL into the tree names,
    whose fragment nothing judges; None for any other destination."""
    resolved = resolve(link.path, link.destination)
    if resolved is not None or not urls.paths:
        return resolved
    read = urls.read(link.destination)
    return Resolved(read.resolved.path, None) if isinstance(read, PathUrl) else None


def judge_links(index: DerivedIndex, git: Git, tree: Tree, table: CitationTable, written: Callable[[str], bool],
                untracked: Callable[[str], str | None], urls: UrlTemplates, changed: set[str] | None = None
                ) -> LinkVerdicts:
    """C5, reading the URLs that the templates `urls` declare, over the links of `table` written in a file `written` admits; with `changed`, only the links a change can
    have affected (a changed file's, or one whose target is a changed path or a directory holding one). A link whose
    target `untracked` names a pattern for (`DesiredState.untracked_pattern`) and the tree does not track is left
    unjudged and listed."""
    links = [link for link in table.links if written(link.path)]
    if not links:
        return LinkVerdicts([], [])
    tracked = TrackedPaths(git, tree, table.untracked)
    touched: set[str] | None = None
    if changed is not None:
        touched = set(changed)
        for path in changed:
            parent = posixpath.dirname(path)
            while parent not in touched:
                touched.add(parent)
                parent = posixpath.dirname(parent)
    out: list[Diagnostic | tuple[Link, Resolved]] = []
    left: list[Untracked] = []
    for link in links:
        resolved = target(link, urls)
        if resolved is None:
            continue
        if touched is not None and link.path not in touched and resolved.path not in touched:
            continue
        if resolved.above_root:
            out.append(_target_error(link, resolved, tree))
            continue
        if not tracked.lands(resolved.path):
            pattern = untracked(resolved.path)
            if pattern is not None:
                left.append(Untracked(link, resolved.path, pattern))
            else:
                out.append((link, resolved))
            continue
        if resolved.path in tracked.directories:
            continue
        error = _fragment_error(link, resolved, _target_record(index, tree, tracked, table, resolved.path))
        if error is not None:
            out.append(error)
    dead = [item for item in out if isinstance(item, tuple)]
    ignored = ignored_targets(tree, tracked, dead) if dead else set()
    return LinkVerdicts([item if isinstance(item, Diagnostic) else _target_error(*item, tree, _asked(*item) in ignored)
                         for item in out], sorted(left, key=Untracked.sort_key))


def judge_readings(judge: Callable[[UrlTemplates], LinkVerdicts], readings: tuple[UrlTemplates, ...]
                   ) -> tuple[LinkVerdicts, frozenset[tuple[str, str]]]:
    """`judge` under each of `readings` (`DesiredState.url_readings`), the Default branch's then the judged tree's
    where it changes them: what either gives, once, and the findings the second alone gives, each its code and its
    location."""
    first = judge(readings[0] if readings else UrlTemplates())
    if len(readings) < 2:
        return first, frozenset()
    second = judge(readings[1])
    given = {(error.code, error.location) for error in first.errors}
    added = [error for error in second.errors if (error.code, error.location) not in given]
    left = sorted({*first.untracked, *second.untracked}, key=Untracked.sort_key)
    return LinkVerdicts([*first.errors, *added], left), frozenset((error.code, error.location) for error in added)


def links_notices(git: Git, index: DerivedIndex, state: DesiredState) -> list[dict[str, Any]]:
    """The links notices of `tessr status` (UGD-7.1): one per registry declaring `check_links = false`, by key, with
    the findings C5 would give the links written in its files in the default branch's commit C, as if the key were
    absent, in `check`'s order and shape, `links.untracked` read as C5 reads it. A function of C alone: no working
    tree and no ledger is read."""
    keys = [key for key in sorted(state.registries) if not state.registries[key].check_links]
    if not keys or state.coordinate is None:
        return []
    tree = CommitTree(git, DEFAULT, state.coordinate)
    table = citation_table(git, tree, state, index, {})
    notices = []
    for key in keys:
        registry: Registry = state.registries[key]
        found = judge_links(index, git, tree, table,
                            lambda path: registry.holds(path) and not state.in_history(path),
                            state.untracked_pattern, state.urls).errors
        notices.append({"kind": "links", "registry": key, "path": registry.path, "commit": state.coordinate,
                        "refused": len(found), "findings": [finding.to_json() for finding in found]})
    return notices
