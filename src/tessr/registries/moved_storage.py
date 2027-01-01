"""A new storage path moves the place of an Entry, and never its document (ADR-5.2, AC-draft-2b4b1f-4). The Ledger records a
place below the storage path, so a new path gives each Entry another place, where another document may stand. The Entry is then
followed from the document that the Default branch bound under the earlier path, each landed commit read with its own
configuration, and any other document at the new place keeps no number."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from ..config.config import REGISTRIES_FILE, ROOT, Registry, check_storage_path
from ..documents.rows import LOCATOR_MARK
from ..foundation import toml
from ..foundation.gitio import Git
from .index import DerivedIndex
from .kept_places import DELETED, HELD, SecondDocument, in_index
from .ledger import ACTIVE, Row
from .states import RELINKED, RESOLVING

if TYPE_CHECKING:
    from .entries import Judgement

EARLIER_FOLDERS = "earlier-folders"
"""The derived index's record of the storage paths that the Default branch's configurations gave each Registry."""
CONFIGURED = "configured"
"""The derived index's record of the commits of the Default branch that changed the configuration, up to the last one asked of."""
STOOD = "stood"
"""The derived index's record of the document each place of a Ledger's head had under an earlier path."""


@dataclass(frozen=True)
class Earlier:
    """The document of an Entry where the Default branch last bound it, under an earlier storage path: its path, and its title.
    `standing` says whether that branch still holds it there, and `second` the title of another document at the new place,
    None where nothing stands there."""

    path: str
    title: str
    standing: str
    second: str | None


def _folders(git: Git, index: DerivedIndex, key: str, default: str) -> list[tuple[str, str]]:
    """The storage paths of the directory Registry `key` on the first-parent history of the Default branch's commit
    `default`, the newest first, each with the last commit that declared it."""
    slot = {"commit": default}
    stored = index.get(EARLIER_FOLDERS, slot)
    if stored is None:
        stored = _read_folders(git, _changes(git, index, default), default)
        index.put(EARLIER_FOLDERS, slot, stored)
    return [(folder, commit) for folder, commit in stored.get(key, ())]


def _changes(git: Git, index: DerivedIndex, default: str) -> list[str]:
    """The commits of the first-parent history of `default` that change the configuration, the newest first: those since the
    last commit asked of, where that history holds it, then what was recorded of that one."""
    last = index.get(CONFIGURED, {})
    since = [line.split() for line in git.check("rev-list", "--first-parent", "--parents", "--ignore-missing", default,
                                                f"^{last['commit']}").lines] if last is not None else []
    if since and since[-1][1:2] == [last["commit"]]:
        chain = [*(commit for commit, *_ in since), last["commit"]]
        held = git.object_ids([f"{commit}:{REGISTRIES_FILE}" for commit in chain])
        changes = [commit for commit, before in pairwise(chain)
                   if held[f"{commit}:{REGISTRIES_FILE}"] != held[f"{before}:{REGISTRIES_FILE}"]] + list(last["changes"])
    else:
        changes = git.first_parent_changes(default, REGISTRIES_FILE)
    index.put(CONFIGURED, {}, {"commit": default, "changes": changes})
    return changes


def _read_folders(git: Git, changes: list[str], default: str) -> dict[str, list[list[str]]]:
    read = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in changes])
    parsed: dict[bytes | None, dict[str, str]] = {}
    out: dict[str, list[list[str]]] = {}
    last = default
    for at, commit in enumerate(changes):
        source = read[f"{commit}:{REGISTRIES_FILE}"]
        if source not in parsed:
            parsed[source] = _paths(source)
        new = {key: folder for key, folder in parsed[source].items()
               if not out.get(key) or out[key][-1][0] != folder}
        if new and at:
            last = git.resolve(f"{changes[at - 1]}^1") or default
        for key, folder in new.items():
            out.setdefault(key, []).append([folder, last])
    return out


def _paths(source: bytes | None) -> dict[str, str]:
    """The storage path of each directory Registry that the configuration `source` declares, where a tree can hold it; none
    where it is no TOML."""
    try:
        declared = toml.loads((source or b"").decode("utf-8")).get("registries", {})
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return {}
    storages = {key: decl.get("storage") for key, decl in declared.items() if isinstance(decl, dict)} \
        if isinstance(declared, dict) else {}
    return {key: storage["path"] for key, storage in storages.items() if isinstance(storage, dict)
            and storage.get("kind", "directory") == "directory" and isinstance(storage.get("path"), str) and check_storage_path(storage["path"]) is None}


def _stood(git: Git, index: DerivedIndex, registry: Registry, head: str, rows: list[Row], folder: str, commit: str
           ) -> dict[int, tuple[str, str]]:
    """The path and the text of the file that `commit` held at the place of each of `rows` under the storage path `folder`."""
    slot = {"head": head, "registry": registry.key, "folder": folder, "commit": commit}
    stored = index.get(STOOD, slot)
    if stored is None:
        paths = {row.number: row.locator if folder == ROOT else f"{folder}/{row.locator}" for row in rows}
        found = git.object_ids([f"{commit}:{path}" for path in paths.values()])
        stored = {str(number): [path, held[0]] for number, path in paths.items()
                  if (held := found[f"{commit}:{path}"]) is not None and held[1] == "blob"}
        index.put(STOOD, slot, stored)
    return {int(number): (path, blob) for number, (path, blob) in stored.items()}


def earlier(git: Git, index: DerivedIndex, judgement: Judgement, default: str | None,
            its_own: Callable[[Row, str], bool], stated: Callable[[str], int | None],
            ever_at: Callable[[str, str], list[str]]) -> dict[int, Earlier]:
    """The active entries of `judgement` whose place a new storage path moved away from their document, by number: `its_own`
    says whether a text is one that the Ledger records for a row, by its bytes or its title, `stated` is the number that the first
    line of a file of the tree states, which makes it that Entry's, and `ever_at` lists the texts
    that a place has had down the history of a commit."""
    registry, head, tree = judgement.registry, judgement.head, judgement.tree
    if default is None or head is None or head.projected or not head.commit:
        return {}
    active = [row for row in head.rows if row.state == ACTIVE and not row.locator.startswith(LOCATOR_MARK)]
    places = {row.number: registry.repo_path(row.locator) for row in active}
    held = tree.files(registry.path)
    differing = set(tree.differing_from({places[row.number]: row.blob for row in active if places[row.number] in held}))
    edited = [place for row in active if (place := places[row.number]) in differing
              and stated(place) != row.number]
    here = {path: blob for path, blob in tree.blobs(edited).items() if blob}
    rows = [row for row in active if places[row.number] in here or places[row.number] not in held]
    recorded = judgement.recorded
    recorded.read_titles(dict.fromkeys(row.blob for row in rows if places[row.number] in here))
    seen = {row.number: recorded.title(here[place], lambda place=place: tree.read(place), place)
            for row in rows if (place := places[row.number]) in here}
    rows = [row for row in rows if row.number not in seen or not its_own(row, here[places[row.number]])]
    folders = _folders(git, index, registry.key, default) if rows else []
    if all(folder == registry.path for folder, _ in folders):
        return {}
    landed = folders[0][0] == registry.path
    out: dict[int, Earlier] = {}
    for folder, commit in folders:
        if folder == registry.path:
            continue
        stood = _stood(git, index, registry, head.commit, active, folder, commit)
        asked = [(row, *stood[row.number], here.get(places[row.number])) for row in rows
                 if row.number in stood and row.number not in out]
        asked = [(row, path, was, now) for row, path, was, now in asked if now != was]
        recorded.read_titles(dict.fromkeys(was for _, _, was, _ in asked))
        for row, path, was, now in asked:
            place, title = places[row.number], recorded.title(was)
            if now is not None and (not title or seen[row.number] in ("", title)):
                continue
            if landed and any(its_own(row, blob) for blob in ever_at(place, default)):
                continue
            if its_own(row, was) or any(its_own(row, blob) for blob in ever_at(path, commit)):
                standing = HELD if git.object_ids([f"{default}:{path}"])[f"{default}:{path}"] is not None else DELETED
                out[row.number] = Earlier(path, title, standing, seen.get(row.number))
    return out


def second_documents(git: Git, judgement: Judgement, found: dict[int, Earlier], default: str) -> None:
    """Name in `Judgement.seconds` each other document at the new place of an entry of `found`, but where a line of the tree
    says that it is the Entry's. A relink there is offered where the Entry's own document is gone, and only for a file that
    the Default branch does not hold."""
    registry, tree = judgement.registry, judgement.tree
    for number, was in found.items():
        entry = judgement.entries[number]
        if was.second is None or entry.state == RELINKED:
            continue
        place = registry.repo_path(entry.row.locator)
        new = git.object_ids([f"{default}:{place}"])[f"{default}:{place}"] is None
        judgement.seconds[place] = SecondDocument(registry, number, place, was.second, was.title, was.standing,
                                                  tracked=in_index(tree, place), moved=True,
                                                  gone=entry.state not in RESOLVING and new)


def stays(judgement: Judgement, was: Earlier) -> bool:
    """Whether an Entry's document is still where it stood, a file that the new path holds too."""
    return judgement.registry.contains(was.path) and was.path in judgement.tree.files(judgement.registry.path)

