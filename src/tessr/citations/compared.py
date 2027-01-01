"""What a judged tree is compared with (ADR-8.2): the configuration of the commit where it left the Default branch, and what
the tree stops judging since, its configuration, its ignore list and its directives read as one."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from ..config import judging
from ..config.changes import PLACE_KEYS, Documents
from ..config.config import (SCHEMA_VERSION, Compared, DesiredState, REGISTRIES_FILE, ROOT, as_this_schema, document_defects, format_context,
                             history_context, state_from, validate_documents)
from ..config.positions import key_line
from ..foundation import toml
from ..foundation.gitio import Git
from ..foundation.wire import DIRECTIVE_KEY, IGNORE_LIST_KEY
from ..registries.trees import CommitTree, Tree, merge_heads
from . import ignore
from .citations import TESSERA_DIR, lines_unread
from .directives import Directive

KEPT_BY_DEFAULTS = ("prefix", "title", "counter_start", "rows")
"""The keys of a Registry that have no default."""


def _read(git: Git, commit: str, path: str) -> bytes | None:
    spec = f"{commit}:{path}"
    return git.read_paths([spec])[spec]


def parsed(data: bytes | None) -> dict[str, Any]:
    """A configuration's bytes as plain TOML, empty where they are none."""
    try:
        return toml.loads((data or b"").decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return {}


def left_at(git: Git, tree: Tree, tip: str | None) -> str | None:
    """The commit where the judged tree left the Default branch, whose commit is `tip`, a merge in progress read as made;
    None where they share none."""
    head = tree.commit if tree.commit is not None else git.resolve("HEAD")
    if tip is None or head is None:
        return None
    if tip == head:
        return tip
    merged = () if tree.kind == "commit" else merge_heads(git)
    return tip if tip in merged else git.merge_base(tip, head, *merged)


def _defaults(documents: Documents) -> Documents:
    """The Registries of `documents`, each key at its default."""
    document = documents[REGISTRIES_FILE]
    registries = {key: {**{name: declared[name] for name in KEPT_BY_DEFAULTS if name in declared},
                        "storage": {name: declared["storage"][name] for name in PLACE_KEYS
                                    if name in declared["storage"]}}
                  for key, declared in document.get("registries", {}).items()}
    return {REGISTRIES_FILE: {**{name: document[name] for name in ("schema", "project", "allocator", "global")
                                 if name in document}, "registries": registries}}


def _down(git: Git, commit: str) -> Iterator[str]:
    """`commit`, then each commit of its first-parent history that changes the configuration, the newest first, listed only
    once one is asked for."""
    yield commit
    yield from git.first_parent_changes(commit, REGISTRIES_FILE)


def compared_with(git: Git, tree: Tree, now: Documents, tip: str | None, landed: DesiredState | None) -> Compared:
    """What the judged tree, which holds the configuration `now`, is compared with: the configuration at the commit where it
    left the Default branch, whose commit is `tip` and configuration `landed`, None where this build reads none; where that
    one is refused, the last one validated before it, down to the horizon; where there is none, the same Registries with each
    key at its default."""
    left = left_at(git, tree, tip)
    if landed is not None and left == tip:
        return Compared(left, {REGISTRIES_FILE: parsed(landed.source)}, landed, True, True, landed)
    horizon = landed.horizon if landed is not None else None
    data = _read(git, left, REGISTRIES_FILE) if left is not None else None
    if data is None:
        return Compared(left, {REGISTRIES_FILE: {}}, None, False, False, landed)
    context = history_context(git)
    seen: set[bytes] = set()
    for commit in _down(git, left):
        read = _read(git, commit, REGISTRIES_FILE)
        if read is not None and read not in seen:
            seen.add(read)
            documents, errors = validate_documents({REGISTRIES_FILE: read}, context)
            if not errors:
                return Compared(left, documents, state_from(documents, None, read), True, commit == left, landed)
            schema = documents.get(REGISTRIES_FILE, {}).get("schema")
            if type(schema) is int and schema < SCHEMA_VERSION:
                older, state = _older(git, documents[REGISTRIES_FILE], read)
                return Compared(left, older, state, True, state is not None and commit == left, landed)
        if commit == horizon:
            break
    defaults = _defaults(now)
    return Compared(left, defaults, state_from(defaults, None, None), True, False, landed)


def _older(git: Git, document: dict[str, Any], source: bytes) -> tuple[Documents, DesiredState | None]:
    """A configuration of an older schema as this build spells it, and as this build reads it, None where it cannot."""
    spelt = as_this_schema(document)
    documents = {REGISTRIES_FILE: spelt}
    return documents, None if document_defects(spelt, format_context(git)) else state_from(documents, None, source)


class Moved:
    """The files that a tree moves byte for byte since a commit: each new path, with the one it stood at."""

    def __init__(self, git: Git, commit: str, tree: Tree):
        self.git, self.commit, self.tree = git, commit, tree

    @cached_property
    def before(self) -> dict[str, str | None]:
        return CommitTree(self.git, "base", self.commit).files(ROOT)

    @cached_property
    def after(self) -> dict[str, str | None]:
        return self.tree.files(ROOT)

    @cached_property
    def origins(self) -> dict[str, str]:
        gone = {blob: path for path, blob in sorted(self.before.items(), reverse=True) if path not in self.after}
        added = [path for path in self.after if path not in self.before] if gone else []
        blobs = self.tree.blobs(added) if added else {}
        return {path: gone[blobs[path]] for path in added if blobs.get(path) in gone}

    def origin(self, path: str) -> str:
        return self.origins.get(path, path)

    def stood(self, path: str) -> bool:
        return self.origin(path) in self.before


@dataclass(frozen=True)
class Loosened:
    """One thing that the judged tree stops judging: the part (`judging.Less`), and the file and line that write it."""

    part: judging.Less
    at: str

    def to_json(self) -> dict[str, Any]:
        files = self.part.files
        return {"key": self.part.key, "change": self.part.change, "files": None if files is None else list(files), "at": self.at,
                "judged_before": self.part.judged_before}


def _cited(state: DesiredState, path: str) -> int:
    """How much the Citations of the file at `path` are judged: not read, told as history, counted as debt, or refused."""
    if state.citation_excluded(path):
        return 0
    return 1 if state.in_history(path) else 2 if state.in_debt(path) else 3


def _items(before: tuple[ignore.Entry, ...], after: tuple[ignore.Entry, ...], moved: Moved) -> Iterator[Loosened]:
    """The items of the ignore list that the change adds, or whose count it raises."""
    counts = {entry.finding: entry.count for entry in before}
    for entry in after:
        code, path, address = entry.finding
        was = counts.get(entry.finding, 0) or counts.get((code, moved.origin(path), address), 0)
        if entry.count > was:
            named = f"{code} of {address}" if address is not None else code
            raised = f" (count {was} to {entry.count})" if was else ""
            yield Loosened(judging.Less((IGNORE_LIST_KEY,), f"+= {named} in {path}, reason: {entry.reason}{raised}", (path,),
                                        moved.stood(path)), entry.location.removesuffix(":1"))


def _directives(git: Git, moved: Moved, tree: Tree, directives: Iterable[Directive]) -> Iterator[Loosened]:
    """The directives of the judged tree that take out a line whose text more of them take out than before, over the whole
    tree: a line that moves, in its file or to another, tells nothing."""
    counted = [item for item in directives if item.target is not None and item.same_as is None]
    if not counted:
        return
    now = tree.blobs([path for path in moved.before if path in moved.after])
    same = {path for path, blob in now.items() if blob == moved.before[path]}
    counted = [item for item in counted if item.path not in same]
    if not counted:
        return
    texts = {path: tree.shown_lines(path) or [] for path in {item.path for item in counted}}
    base = CommitTree(git, "base", moved.commit)
    left = Counter((path, line) for path, data in base.read_many([path for path in moved.before if path not in same]).items()
                   if data is not None for line in lines_unread(path, data))
    new = []
    for item in counted:
        slot = moved.origin(item.path), texts[item.path][item.target - 1]
        if left[slot]:
            left[slot] -= 1
        else:
            new.append((item, slot[1]))
    anywhere: Counter[str] = Counter()
    for (_, line), count in left.items():
        anywhere[line] += count
    for item, line in new:
        if anywhere[line]:
            anywhere[line] -= 1
            continue
        yield Loosened(judging.Less((DIRECTIVE_KEY,), f"+= {item.path}:{item.line}, reason: {item.reason}", (item.path,),
                                    moved.stood(item.path)), f"{item.path}:{item.line}")


def loosened(git: Git, tree: Tree, state: DesiredState, compared: Compared, listed: tuple[ignore.Entry, ...],
             directives: Iterable[Directive]) -> list[Loosened]:
    """What the judged tree stops judging since `compared`: `state` its configuration, `listed` its ignore list and
    `directives` its directives. None where no configuration judged it before."""
    if compared.commit is None or not compared.held or tree.kind == "commit" and tree.commit == compared.commit:
        return []
    moved, source = Moved(git, compared.commit, tree), tree.read(REGISTRIES_FILE) or b""
    now = parsed(source)
    out: list[Loosened] = []
    was = compared.documents[REGISTRIES_FILE]
    if was != now:
        files = tuple(sorted(path for path in moved.after if not path.startswith(TESSERA_DIR)))
        out += [Loosened(part, f"{REGISTRIES_FILE}:{key_line(source, part.path, part.item)}")
                for part in judging.judged_less(was, now, compared.state, state, files, moved.stood, _cited, moved.origins)]
    before = _read(git, compared.commit, ignore.IGNORE_FILE)
    if listed and before != tree.read(ignore.IGNORE_FILE):
        out += _items(ignore.read(before, format_context(git))[0], listed, moved)
    return [*out, *_directives(git, moved, tree, directives)]
