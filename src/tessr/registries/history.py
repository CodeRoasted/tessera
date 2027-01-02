"""Following exact moves: one forward pass over the judged tree's first-parent
history, restricted to a registry's storage path (and, across a relocation, its former ones), following every ledger row at once.

The walk is the one measured on python/peps at `018ddd7` (2026-10-24, 10 951 first-parent commits, Linux under WSL2:
about half a second for the whole history, literal folder pathspec): `git log --first-parent
--reverse --raw --no-renames --no-abbrev -r -z` over a literal folder pathspec, with
`--root` (a user's `log.showRoot = false` would hide the root
commit's additions), parsed here. Blobs are matched here, never by git's rename detection:
a row follows a step only when exactly one new candidate path is added that is the same entry under the first of two
forms that finds a copy: its canonical id, the blob id of the bytes with every CR LF and bare CR written as LF
(`documents.markdown.canonical_body`), so a move that also flips the file's line endings is followed and two copies
equal under that form end the chain; then, for a `.md` entry, its masked id, the blob id of that form with every
markdown link destination replaced by one NUL (`documents.markdown.masked_form`), so a move that also rewrites the
entry's link destinations is followed and two copies equal only under that form end the chain.

A row's walk state is (seen, current): `seen` once its locator has existed on the chain, `current` the
path it is tracked at (None once a step broke the chain). A later step that adds the locator again restarts a broken
chain from it. It takes nothing from a document that stands elsewhere (ADR-5.2)."""

from __future__ import annotations

import hashlib
import re
from contextlib import nullcontext
from dataclasses import dataclass, field
from functools import partial
from typing import Callable, Iterable

from ..documents.markdown import canonical_body, masked_form
from ..foundation import leftout
from ..foundation.gitio import Git
from .trees import holder

@dataclass
class Track:
    seen: bool = False
    current: str | None = None

    def to_json(self) -> list:
        return [self.seen, self.current]

    @staticmethod
    def from_json(value: list) -> "Track":
        return Track(bool(value[0]), value[1])


@dataclass(frozen=True)
class Step:
    """One first-parent step: paths deleted with their old blob, paths added with their new blob."""

    deleted: dict[str, str]
    added: dict[str, str]
    commit: str | None = None
    """The commit that makes it, None for a step to the index or to the working tree."""
    edited: dict[str, str] = field(default_factory=dict)
    """The paths that stay, edited, with their new blob."""


_DESTINATION = re.compile(rb"\](?=[(:])")
"""Where a link destination can start (`masked_form`)."""


class BlobForms:
    """Each blob's ids under the two forms a move is proven under, memoised by blob id: its canonical id, the
    blob id of its bytes under `canonical_body`, and its masked id, the blob id of `masked_form` (None for a blob
    that has none). The blobs one call of `ids` reads come from one `cat-file --batch`, less those that `unstored`,
    blob ids to bytes, gives: the text of the working tree, whose id no object store need hold. A blob
    holding no NUL and neither `](` nor `]:` is its own masked form, known when it is read; any other is parsed only
    when `masked_ids` asks for it, from the bytes the last `ids` call read."""

    def __init__(self, git: Git, canonical: dict[str, str] | None = None, masked: dict[str, str | None] | None = None,
                 unstored: Callable[[list[str]], dict[str, bytes]] | None = None):
        self.git = git
        self._canonical: dict[str, str] = {} if canonical is None else canonical
        self._masked: dict[str, str | None] = {} if masked is None else masked
        self._unstored = unstored
        self._held: dict[str, bytes] = {}
        self._outlines: dict[str, tuple[bytes, int]] = {}
        self._plain: dict[str, bytes | None] = {}

    def reading(self, unstored: Callable[[list[str]], dict[str, bytes]]) -> "BlobForms":
        """The same memos, reading first through `unstored`."""
        forms = BlobForms(self.git, self._canonical, self._masked, unstored)
        forms._plain = self._plain
        return forms

    def ids(self, blobs: list[str], keep: frozenset[str] = frozenset()) -> dict[str, str]:
        """The canonical ids of `blobs`. The bytes of each blob of `keep` whose masked id is not known are read in the
        same batch and held for `masked_ids` until the next call."""
        missing = sorted({blob for blob in blobs if blob not in self._canonical}
                         | {blob for blob in keep if blob not in self._masked})
        self._held = {}
        if missing:
            found = {} if self._unstored is None else dict(self._unstored(missing))
            stored = [blob for blob in missing if blob not in found]
            if stored:
                found.update((blob, item[1]) for blob, item in self.git.read_objects(stored).items())
            for blob in missing:
                data = found[blob]
                text = canonical_body(data)
                self._canonical.setdefault(blob, self.git.object_oid("blob", text))
                if blob in keep:
                    self._plain[blob] = _plain_lines(text)
                if blob in self._masked:
                    continue
                if b"\0" not in data and b"](" not in data and b"]:" not in data:
                    self._masked[blob] = self._canonical[blob] if _utf8(data) else None
                elif blob in keep:
                    self._held[blob] = data
        return {blob: self._canonical[blob] for blob in blobs}

    def outlines(self, blobs: Iterable[str]) -> dict[str, tuple[bytes, int]]:
        """What two blobs that are the same under either form have in common, told with no parse: the text before the
        first link destination, and how many lines there are."""
        missing = sorted({blob for blob in blobs if blob not in self._outlines})
        for blob, item in (self.git.read_objects(missing) if missing else {}).items():
            self._outlines[blob] = _outline(canonical_body(item[1]) if item is not None else b"")
        return {blob: self._outlines[blob] for blob in blobs}

    def by_lines(self, others: dict[str, str]) -> Callable[[str], dict[str, str]]:
        """For a blob, those of `others`, blob to path, whose lines with no destination may be its own (`under_mask`)."""
        lined: dict[bytes | None, dict[str, str]] = {}
        for other, path in others.items():
            lined.setdefault(self._plain.get(other), {})[other] = path

        def of(blob: str) -> dict[str, str]:
            mine = self._plain.get(blob)
            return others if mine is None else {**lined.get(None, {}), **lined.get(mine, {})}
        return of

    def under_mask(self, path: str, blob: str, others: dict[str, str]) -> set[str]:
        """Those of `others`, each with its path, that are `blob`, at `path`, under the masked form, each known or held by the last `ids` call that kept it:
        only blobs whose lines with no destination are the same are parsed."""
        mine = self._plain.get(blob)
        alike = [other for other in others if mine is None or self._plain.get(other) in (None, mine)]
        if not alike:
            return set()
        masked = self.masked_ids({**{other: others[other] for other in alike}, blob: path})
        return {other for other in alike if masked[blob] is not None and masked[other] == masked[blob]}

    def masked_ids(self, paths: dict[str, str]) -> dict[str, str | None]:
        """The masked ids of the blobs of `paths`, each with its path, each known or held by the last `ids` call that kept
        it; none for one that could not be read, which then shows no move."""
        for blob in paths:
            if blob not in self._masked:
                masked, self._masked[blob] = None, None
                with leftout.reading(paths[blob], self._held[blob], partial(holder, self.git, blob, paths[blob])):
                    masked = masked_form(self._held[blob])
                if masked is not None:
                    self._masked[blob] = self.git.object_oid("blob", masked)
        return {blob: self._masked[blob] for blob in paths}


def _outline(text: bytes) -> tuple[bytes, int]:
    return hashlib.sha256(_DESTINATION.split(text, maxsplit=1)[0]).digest(), text.count(b"\n")


def _plain_lines(text: bytes) -> bytes | None:
    """What two texts of one masked form have in common: their lines that no link destination can stand on, each other one
    left empty. A destination is on the line of its `](` or `]:`, or on the next one where nothing follows them. None where
    the one that nothing follows, or one on that next line, may be of a destination itself: such a text tells nothing."""
    kept, awaited = [], False
    for line in text.split(b"\n"):
        found = [each.end() for each in _DESTINATION.finditer(line)]
        ends = bool(found) and not line[found[-1] + 1:].strip()
        if found and awaited or ends and len(found) > 1:
            return None
        kept.append(b"" if found or awaited else line)
        awaited = ends
    return hashlib.sha256(b"\n".join(kept)).digest()


def _utf8(data: bytes) -> bool:
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def same_entries(moving: dict[str, tuple[str, str]], candidates: dict[str, str], forms: BlobForms
                 ) -> dict[str, list[str]]:
    """For each document of `moving`, by its key its (path, blob), the candidates (path to blob) that are the same
    entry: under the canonical form, or, when that form finds no copy and the document's path ends in `.md`, under the
    masked form. A raw blob id equal is equal under both forms, so blobs are read only when a candidate's raw id
    differs from a document's, all of them in one batch, and the masked ids are computed from the bytes that batch
    read."""
    if not moving or not candidates:
        return {key: [] for key in moving}
    ids: dict[str, str] = {}
    if any(added != blob for _, blob in moving.values() for added in candidates.values()):
        every = sorted({*(blob for _, blob in moving.values()), *candidates.values()})
        markdown = any(path.endswith(".md") for path, _ in moving.values())
        ids = forms.ids(every, frozenset(every) if markdown else frozenset())
    alike: dict[str, list[str]] = {}
    for name, added in candidates.items():
        alike.setdefault(ids.get(added, added), []).append(name)
    named: dict[str, list[str]] = {}
    out: dict[str, list[str]] = {}
    for key, (path, blob) in moving.items():
        targets = alike.get(ids.get(blob, blob), [])
        if not targets and path.endswith(".md"):
            if not named:
                for name, added in candidates.items():
                    named.setdefault(added, []).append(name)
                order = {name: at for at, name in enumerate(candidates)}
                lined = forms.by_lines({added: names[-1] for added, names in named.items()})
            masked = forms.under_mask(path, blob, lined(blob))
            targets = sorted((name for added in masked for name in named[added]), key=order.__getitem__)
        out[key] = targets
    return out


def follow_targets(moving: dict[str, tuple[str, str]], candidates: dict[str, str], forms: BlobForms
                   ) -> dict[str, str | None]:
    """The move rule for every entry one step deletes, `moving` naming each by a key, with its (path, blob) before
    the step: the one candidate (path to added blob, no row's locator) that is the same entry (`same_entries`); None
    when there is none or several."""
    return {key: targets[0] if len(targets) == 1 else None
            for key, targets in same_entries(moving, candidates, forms).items()}


def apply_step(tracks: dict[str, Track], step: Step, is_candidate: Callable[[str], bool], forms: BlobForms) -> None:
    """A row whose tracked path the step deletes follows it to the one added candidate path, no row's locator, that is the same
    entry (`follow_targets`); zero or several end its chain, and it starts again where the step adds its locator."""
    locators = set(tracks)
    candidates = {path: step.added[path] for path in step.added if is_candidate(path) and path not in locators}
    moving = {locator: (track.current, step.deleted[track.current]) for locator, track in tracks.items()
              if track.current is not None and track.current in step.deleted}
    with leftout.older(step.commit) if step.commit is not None else nullcontext():
        targets = follow_targets(moving, candidates, forms)
    for locator, track in tracks.items():
        track.seen = track.seen or locator in step.added
        if locator in targets:
            track.current = targets[locator]
        if track.current is None and locator in step.added:
            track.current = locator


def _parse_log(data: bytes) -> list[tuple[str, str | None, Step]]:
    """(commit, first parent, step) per commit of the log output, oldest first."""
    out: list[tuple[str, str | None, Step]] = []
    tokens = data.split(b"\0")
    index = 0
    deleted: dict[str, str] = {}
    added: dict[str, str] = {}
    edited: dict[str, str] = {}
    header: tuple[str, str | None] | None = None
    while index < len(tokens):
        token = tokens[index].lstrip(b"\n")
        index += 1
        if token.startswith(b"\x01"):
            if header is not None:
                out.append((header[0], header[1], Step(deleted, added, header[0], edited)))
            fields = token[1:].decode("ascii").split()
            header = (fields[0], fields[1] if len(fields) > 1 else None)
            deleted, added, edited = {}, {}, {}
        elif token.startswith(b":"):
            meta = token[1:].decode("ascii").split()
            path = tokens[index].decode("utf-8", "surrogateescape")
            index += 1
            old_mode, new_mode, old_blob, new_blob, status = meta[0], meta[1], meta[2], meta[3], meta[4]
            if status in ("D", "T") and old_mode.startswith("100"):
                deleted[path] = old_blob
            if status == "M" and new_mode.startswith("100"):
                edited[path] = new_blob
            if status in ("A", "T") and new_mode.startswith("100"):
                added[path] = new_blob
    if header is not None:
        out.append((header[0], header[1], Step(deleted, added, header[0], edited)))
    return out


def log_steps(git: Git, revision_range: str, storage_paths: tuple[str, ...]) -> list[tuple[str, str | None, Step]]:
    result = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root",
                       "--reverse", "--raw", "--no-renames", "--no-abbrev", "-r", "-z", "--format=%x01%H %P",
                       revision_range, "--", *storage_paths)
    return _parse_log(result.stdout)


def walk(git: Git, tip: str, storage_paths: tuple[str, ...], locators: list[str], is_candidate: Callable[[str], bool],
         forms: BlobForms, start: tuple[str, dict[str, Track]] | None = None) -> dict[str, Track]:
    """Every locator's track at `tip`. `start` is a cached (commit, tracks) on the same locators: when that
    commit is on `tip`'s first-parent chain only the steps after it are walked, else the whole history."""
    if start is not None:
        since, cached = start
        if since == tip:
            return {locator: Track(track.seen, track.current) for locator, track in cached.items()}
        if first_parent_reaches(git, since, tip):
            tracks = {locator: Track(track.seen, track.current) for locator, track in cached.items()}
            for _, _, step in log_steps(git, f"{since}..{tip}", storage_paths):
                apply_step(tracks, step, is_candidate, forms)
            return tracks
    tracks = {locator: Track() for locator in locators}
    for _, _, step in log_steps(git, tip, storage_paths):
        apply_step(tracks, step, is_candidate, forms)
    return tracks


def first_parent_of(git: Git, commit: str, tip: str) -> bool:
    """Whether `commit`, a full object id, is a commit of `tip`'s first-parent history, `tip` included: `tip` itself,
    or a commit `first_parent_reaches`, whose walk is the distance from `commit` to `tip`, never the history's depth
    (ADR-3.2, row D)."""
    return commit == tip or first_parent_reaches(git, commit, tip)


def first_parent_reaches(git: Git, ancestor: str, tip: str) -> bool:
    """Whether `ancestor` is on `tip`'s first-parent chain: the oldest first-parent commit after it in
    `ancestor..tip` has `ancestor` as its first parent. `ancestor` is a tip the Derived index recorded, a range's
    base: an index restored from another checkout names commits this repository may not hold, so it is first
    confirmed held, and a commit the repository does not hold reaches nothing, the record a miss, never `E-GIT`
    (ADR-6.2, AC-31)."""
    if not git.has_commit(ancestor):
        return False
    out = git.check("rev-list", "--first-parent", "--reverse", "--parents",
                    f"{ancestor}..{tip}").text.split("\n", 1)[0]
    fields = out.split()
    return len(fields) >= 2 and fields[1] == ancestor
